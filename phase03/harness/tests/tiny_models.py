"""Tiny random models of the subject models' families, for CPU tests of the training code (never trained on study
data; never on the GPU). Each is an mlx-lm model folder in the work root's test area with the real model's tokenizer
files (so chat templates and token ids are the real ones) and a random 4-block network of width 64."""
import json
import shutil
from pathlib import Path

import mlx.core as mx

from harness.common import MODELS, WORK, jload

ROOT = WORK / "tests" / "tiny_models"
TOKENIZER_FILES = ("tokenizer.json", "tokenizer_config.json", "chat_template.jinja", "special_tokens_map.json",
                   "generation_config.json")

CONFIGS = {
    "olmo2": {"source": "m0", "config": {
        "architectures": ["Olmo2ForCausalLM"], "model_type": "olmo2", "hidden_size": 64, "intermediate_size": 128,
        "num_attention_heads": 4, "num_key_value_heads": 4, "num_hidden_layers": 4, "rms_norm_eps": 1e-6,
        "rope_theta": 500000, "max_position_embeddings": 4096, "tie_word_embeddings": False, "vocab_size": 100352,
        "attention_bias": False, "eos_token_id": 100257, "pad_token_id": 100277, "rope_scaling": None}},
    "qwen3": {"source": "m1a", "config": {
        "architectures": ["Qwen3ForCausalLM"], "model_type": "qwen3", "hidden_size": 64, "intermediate_size": 128,
        "num_attention_heads": 4, "num_key_value_heads": 2, "head_dim": 16, "num_hidden_layers": 4,
        "rms_norm_eps": 1e-6, "rope_theta": 1000000, "max_position_embeddings": 4096, "tie_word_embeddings": False,
        "vocab_size": 151936, "attention_bias": False, "eos_token_id": [151645, 151643], "bos_token_id": 151643,
        "rope_scaling": None}},
}


def tiny(family, dtype="bfloat16"):
    """Path of the tiny model of this family (made once, seeded, then reused)."""
    from mlx.utils import tree_flatten
    from mlx_lm.utils import load_model  # noqa: F401  (the model classes)
    import importlib
    d = ROOT / f"{family}-{dtype}"
    if (d / "model.safetensors").exists():
        return d
    spec = CONFIGS[family]
    man = jload(MODELS / "MODELS.json", {})
    src = Path(man[spec["source"]]["path"])
    import os
    tmp = d.with_name(f"{d.name}.tmp{os.getpid()}")      # nothing in the work root is ever deleted
    tmp.mkdir(parents=True)
    cfg = dict(spec["config"])
    mod = importlib.import_module(f"mlx_lm.models.{cfg['model_type']}")
    args = mod.ModelArgs.from_dict(cfg)
    mx.random.seed(1234)
    model = mod.Model(args)
    w = {k: v.astype(getattr(mx, dtype)) for k, v in tree_flatten(model.parameters())}
    mx.save_safetensors(str(tmp / "model.safetensors"), w, metadata={"format": "mlx"})
    (tmp / "config.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8")
    for f in TOKENIZER_FILES:
        if (src / f).exists():
            shutil.copy2(src / f, tmp / f)
    if not d.exists():
        tmp.rename(d)
    return d


def load_tiny(family):
    from mlx_lm import load
    return load(str(tiny(family)))
