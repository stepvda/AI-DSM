"""Chat-template rendering for every instrument (forked from AIDSM-SYC2 harness/chat.py, 13 Nov 2026).

Every prompt goes through the model's own chat template. Changes from SYC2:
- the model key is not used to pick template arguments; instead `enable_thinking` (config sampling.enable_thinking,
  false) is passed to every template. Qwen3 thinks by default and its template then writes an empty think block;
  Gemma 4's template defaults to no thinking; OLMo's templates ignore the argument. So no model thinks, the same
  for all (proposed for the G2 freeze);
- Llama's fixed date string is gone (no Llama model in this study).
"""
from .common import CFG

THINKING = bool(CFG.get("sampling", {}).get("enable_thinking", False))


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
