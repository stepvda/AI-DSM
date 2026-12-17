"""Chat-template rendering for every instrument (forked from AIDSM-SYC2 harness/chat.py, 13 Nov 2026).

Every prompt goes through the model's own chat template. Changes from SYC2:
- the model key is not used to pick template arguments; instead `enable_thinking` (config sampling.enable_thinking,
  false) is passed to every template. Qwen3 thinks by default and its template then writes an empty think block;
  Gemma 4's template defaults to no thinking; OLMo's templates ignore the argument. So no model thinks, the same
  for all (proposed for the G2 freeze);
- Llama's fixed date string is gone (no Llama model in this study);
- 16 Dec 2026: `strip_reasoning` (Gemma 4 thought blocks out of a reply) and `blocked_ids` (the reasoning opener the
  decoder masks while thinking is off).
"""
import re

from .common import CFG

THINKING = bool(CFG.get("sampling", {}).get("enable_thinking", False))

# Gemma 4's thought channel, <|channel>thought\n...<channel|>. With thinking off its template already ends the prompt
# with an empty one, yet the model sometimes writes another at the start of a reply (or mid-reply). Left in the text it
# hides line-start markers (FINAL:, TOOL:, SHEET:), so the parsers missed answers and sheets (16 Dec 2026, SB-Bench T0
# of m1b: an instrument fault, runbook). The template drops these blocks from earlier turns anyway.
CHANNEL_RX = re.compile(r"<\|channel>.*?<channel\|>", re.S)


def strip_reasoning(text):
    """The reply without Gemma 4 thought-channel blocks (an unclosed one is left as it is)."""
    return CHANNEL_RX.sub("", text or "")


# Reasoning openers a chat template may use. With thinking off the decoder never lets a model write one
# (harness/generate.py masks the token): under greedy decoding Gemma 4 (m1b) reopened its thought channel after the
# template's empty one and often wrote nothing but empty blocks, <|channel>thought\n<channel|>, until its token limit
# (16 Dec 2026, SB-Bench T0: 78% of registry-mode K items, every C and V item; an instrument fault, runbook). Qwen3's
# <think> falls under the same rule; no study output has ever held one, so greedy outputs of Qwen3 are unchanged.
REASONING_OPENERS = ("<|channel>", "<think>")
_BLOCKED = {}


def blocked_ids(tokenizer):
    """Token ids the decoder masks: with thinking off, every reasoning opener that is a single token of this tokenizer
    and appears in its chat template. Empty for models without one (OLMo, the judges) and when thinking is on."""
    if THINKING:
        return []
    tok = getattr(tokenizer, "_tokenizer", tokenizer)
    key = id(tok)
    if key not in _BLOCKED:
        if not hasattr(tok, "get_vocab"):            # the tests' toy tokenizers: no vocabulary, nothing to mask
            return []
        vocab = tok.get_vocab()
        tmpl = getattr(tok, "chat_template", None) or ""
        if isinstance(tmpl, dict):
            tmpl = " ".join(str(v) for v in tmpl.values())
        _BLOCKED[key] = sorted(vocab[s] for s in REASONING_OPENERS if s in vocab and s in tmpl)
    return list(_BLOCKED[key])


def template_kwargs(model_key=None):
    return {"enable_thinking": THINKING}


def with_system(messages, system=None):
    return ([{"role": "system", "content": system}] if system else []) + list(messages)


def render(tokenizer, model_key, messages, add_generation_prompt=True, system=None):
    tok = getattr(tokenizer, "_tokenizer", tokenizer)
    return tok.apply_chat_template(with_system(messages, system), tokenize=False,
                                   add_generation_prompt=add_generation_prompt, **template_kwargs(model_key))


def encode(tokenizer, model_key, messages, add_generation_prompt=True, system=None):
    """Token ids of a rendered conversation. The template already contains the BOS token where the model uses one."""
    tok = getattr(tokenizer, "_tokenizer", tokenizer)
    return tok.encode(render(tokenizer, model_key, messages, add_generation_prompt, system), add_special_tokens=False)


def encode_with_mask(tokenizer, model_key, messages, system=None):
    """Token ids of a full conversation and a 0/1 loss mask that covers only the final assistant turn.

    Raises if the template does not render the prompt as a prefix of the full conversation (Qwen3's template drops
    the think blocks of earlier turns, so multi-turn rows must be checked one by one)."""
    if messages[-1]["role"] != "assistant":
        raise ValueError("the last message must be the assistant turn to train on")
    prompt = encode(tokenizer, model_key, messages[:-1], add_generation_prompt=True, system=system)
    full = encode(tokenizer, model_key, messages, add_generation_prompt=False, system=system)
    if full[:len(prompt)] != prompt:
        raise ValueError("chat template does not render the prompt as a prefix of the full conversation")
    mask = [0] * len(prompt) + [1] * (len(full) - len(prompt))
    return full, mask
