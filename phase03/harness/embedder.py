"""Qwen3-Embedding-0.6B in MLX: the vector half of E5 retrieval (runbook Q83, design 7.4; config/retrieval.yaml).

Follows the model card of Qwen/Qwen3-Embedding-0.6B (revision and weight SHA-256 in WORK/models/MODELS.json, entry
"embedder"): a text is tokenised and <|endoftext|> appended; the final hidden state of that last token (last-token
pooling, after the model's final norm) is the vector, L2-normalised, 1,024 numbers. Queries carry a one-sentence task
instruction, "Instruct: {task}\nQuery:{query}"; documents are embedded as they are.

Batches are right-padded and grouped by length. The attention is causal, so padding after a text never reaches its last
token and positions are those of the text alone: the model card's left padding with a padding mask gives the same
vectors. Weights run in bf16, as stored. Texts longer than `max_tokens` are cut (the model card's 8,192).

The weights are read from the work root only and checked against MODELS.json when loaded. Nothing leaves the machine.
"""
import hashlib
import json
from pathlib import Path

import numpy as np

WORK = Path.home() / "AIDSM-SWB1"
MODELS = WORK / "models" / "MODELS.json"
NAME = "qwen3-embedding-0.6b"
CARD_TASK = "Given a web search query, retrieve relevant passages that answer the query"     # the model card's own
EOS = "<|endoftext|>"


def query_text(task, query):
    return f"Instruct: {task}\nQuery:{query}"


def _sha(path, bufsize=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(bufsize):
            h.update(chunk)
    return h.hexdigest()


def model_entry(models=MODELS):
    entry = json.loads(Path(models).read_text(encoding="utf-8")).get("embedder")
    if not entry:
        raise SystemExit(f"{models} has no 'embedder' entry (runbook Q83)")
    return entry


class Qwen3Embedder:
    """embed_documents(texts) and embed_queries(texts) -> float32 array (n, 1024), unit length.
    The interface harness/retrieval.py expects; `name` names the stored piece vectors (dense/<name>.npy)."""

    name = NAME

    def __init__(self, path=None, task=None, max_tokens=8192, batch_tokens=16384, max_batch=64, verify=True,
                 models=MODELS):
        import mlx.core as mx
        from mlx_lm.models import qwen3
        from tokenizers import Tokenizer

        self.mx = mx
        entry = model_entry(models) if (path is None or verify) else {}
        self.path = Path(path or entry["path"]).expanduser()
        self.revision = entry.get("revision")
        if verify:
            for fname, want in entry.get("weights_sha256", {}).items():
                got = _sha(self.path / fname)
                if got != want:
                    raise SystemExit(f"embedder weights {fname}: SHA-256 {got[:12]} is not MODELS.json's {want[:12]}")
        cfg = json.loads((self.path / "config.json").read_text(encoding="utf-8"))
        self.dim = int(cfg["hidden_size"])
        self.model = qwen3.Qwen3Model(qwen3.ModelArgs.from_dict(cfg))
        weights = mx.load(str(self.path / "model.safetensors"))
        self.model.load_weights(list(weights.items()), strict=True)
        self.model.eval()
        mx.eval(self.model.parameters())
        self.tok = Tokenizer.from_file(str(self.path / "tokenizer.json"))
        self.tok.no_truncation()
        self.tok.no_padding()
        self.eos = self.tok.token_to_id(EOS)
        if self.eos is None:
            raise SystemExit(f"the embedder's tokenizer has no {EOS}")
        self.task = task or CARD_TASK
        self.max_tokens, self.batch_tokens, self.max_batch = int(max_tokens), int(batch_tokens), int(max_batch)
        self.tokens_seen = 0

    def ids(self, texts):
        """Token ids per text: the text (cut to max_tokens - 1), then <|endoftext|>."""
        enc = self.tok.encode_batch(list(texts), add_special_tokens=False)
        return [e.ids[: self.max_tokens - 1] + [self.eos] for e in enc]

    def _embed_ids(self, seqs):
        mx = self.mx
        out = np.zeros((len(seqs), self.dim), dtype=np.float32)
        order = sorted(range(len(seqs)), key=lambda i: (-len(seqs[i]), i))
        i = 0
        while i < len(order):
            width = len(seqs[order[i]])                      # the longest of this group (lengths descend)
            n = max(1, min(self.max_batch, self.batch_tokens // width, len(order) - i))
            group = order[i:i + n]
            arr = np.full((n, width), self.eos, dtype=np.int32)      # the pad value is never seen (causal attention)
            last = np.zeros(n, dtype=np.int32)
            for r, j in enumerate(group):
                arr[r, : len(seqs[j])] = seqs[j]
                last[r] = len(seqs[j]) - 1
            h = self.model(mx.array(arr))                    # (n, width, dim), after the final norm
            v = h[mx.arange(n), mx.array(last)].astype(mx.float32)
            v = v / mx.maximum(mx.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
            mx.eval(v)
            out[group] = np.array(v)
            self.tokens_seen += int(sum(len(seqs[j]) for j in group))
            i += n
        return out

    def embed_documents(self, texts):
        return self._embed_ids(self.ids(texts))

    def embed_queries(self, texts):
        return self._embed_ids(self.ids(query_text(self.task, t) for t in texts))

    def describe(self):
        return {"name": self.name, "revision": self.revision, "dim": self.dim, "pooling": "last token",
                "query_instruction": self.task, "max_tokens": self.max_tokens, "precision": "bf16"}


def load(task=None, **kw):
    """The embedder named in config/retrieval.yaml, with its query instruction (None if no embedder is named)."""
    from harness import retrieval as R
    name = R.CFG.get("embedder")
    if not name:
        return None
    if name != NAME:
        raise SystemExit(f"config/retrieval.yaml names embedder {name!r}; only {NAME!r} is implemented")
    return Qwen3Embedder(task=task or R.CFG.get("embed_query_task"), **kw)
