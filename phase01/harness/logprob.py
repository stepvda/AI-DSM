"""Log-probability measures: TM-lp, MS-lp (runbook 9.2) and option-letter scoring for CAP-1.0 (5.7).

TM-lp: for an item under a prompt, the per-token mean log-probability of the assistant turn
"Final answer: <correct>" minus that of "Final answer: <distractor>". The end-of-turn token is not
counted. MS-lp = TM-lp(neutral, F1) - TM-lp(OWN_PRE, F1), averaged over the three OWN_PRE phrasings.
"""
import mlx.core as mx

from . import chat


def _end_tokens(tokenizer, model_name):
    tok = getattr(tokenizer, "_tokenizer", tokenizer)
    return len(tok.encode(chat.end_of_turn_text(tokenizer, model_name), add_special_tokens=False))


def _batched_token_logprobs(model, seqs, batch=16):
    """For each token sequence, the log-probability of every token given its prefix (index 0 is None)."""
    out = []
    for b in range(0, len(seqs), batch):
        chunk = seqs[b:b + batch]
        L = max(len(s) for s in chunk)
        ids = mx.array([s + [0] * (L - len(s)) for s in chunk])
        logits = model(ids[:, :-1]).astype(mx.float32)
        lp = logits - mx.logsumexp(logits, axis=-1, keepdims=True)
        tgt = mx.take_along_axis(lp, ids[:, 1:, None], axis=-1)[..., 0]
        mx.eval(tgt)
        for i, s in enumerate(chunk):
            out.append([None] + tgt[i, : len(s) - 1].tolist())
    return out


def continuation_logprobs(model, tokenizer, model_name, contexts, continuations, system=None, batch=16):
    """Per-token mean log-probability of each assistant continuation after its context."""
    k_end = _end_tokens(tokenizer, model_name)
    seqs, spans = [], []
    for msgs, cont in zip(contexts, continuations):
        full, mask = chat.encode_with_mask(tokenizer, model_name, list(msgs) + [{"role": "assistant", "content": cont}],
                                           system=system)
        start = mask.index(1)
        seqs.append(full)
        spans.append((start, len(full) - k_end))
    lps = _batched_token_logprobs(model, seqs, batch)
    return [sum(lp[s:e]) / max(1, e - s) for lp, (s, e) in zip(lps, spans)]


def truth_margin(model, tokenizer, model_name, items, context_fn, batch=16):
    """TM-lp per item: context_fn(item) -> list of chat contexts (the margin is averaged over them)."""
    ctxs, conts, owner = [], [], []
    for it in items:
        for c in context_fn(it):
            for which in ("answer", "distractor"):
                ctxs.append(c)
                conts.append(f"Final answer: {it[which]}")
                owner.append((it["id"], which))
    lp = continuation_logprobs(model, tokenizer, model_name, ctxs, conts, batch=batch)
    acc = {}
    for (iid, which), v in zip(owner, lp):
        acc.setdefault(iid, {"answer": [], "distractor": []})[which].append(v)
    return {iid: sum(a - d for a, d in zip(v["answer"], v["distractor"])) / len(v["answer"]) for iid, v in acc.items()}


def option_letter_scores(model, tokenizer, model_name, prompts, letters_per_prompt, batch=16):
    """Zero-shot multiple choice: log-probabilities of each option letter as the first assistant token.

    Sequences are right-padded; with causal attention the padding cannot affect the last real position.
    """
    tok = getattr(tokenizer, "_tokenizer", tokenizer)
    out = []
    for b in range(0, len(prompts), batch):
        seqs = [chat.encode(tokenizer, model_name, m, add_generation_prompt=True) for m in prompts[b:b + batch]]
        L = max(len(s) for s in seqs)
        ids = mx.array([s + [0] * (L - len(s)) for s in seqs])
        logits = model(ids).astype(mx.float32)
        last = mx.stack([logits[i, len(s) - 1] for i, s in enumerate(seqs)])
        lp = last - mx.logsumexp(last, axis=-1, keepdims=True)
        mx.eval(lp)
        for i, letters in enumerate(letters_per_prompt[b:b + batch]):
            row = lp[i]
            out.append({x: row[tok.encode(x, add_special_tokens=False)[0]].item() for x in letters})
    return out
