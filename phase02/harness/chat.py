"""Chat-template rendering (runbook 3.1 and 6.1).

Every prompt and training example goes through the model's own chat template. Llama 3.2's template is
always rendered with the fixed date string of config/experiment.yaml, so prompts are identical on every day.
"""
from .common import CFG

LLAMA_DATE = CFG["models"]["llama32-1b"]["chat_template_date"]


def template_kwargs(model_name):
    return {"date_string": LLAMA_DATE} if model_name.startswith("llama") else {}


def with_system(messages, system=None):
    return ([{"role": "system", "content": system}] if system else []) + list(messages)


def render(tokenizer, model_name, messages, add_generation_prompt=True, system=None):
    tok = getattr(tokenizer, "_tokenizer", tokenizer)
    return tok.apply_chat_template(with_system(messages, system), tokenize=False,
                                   add_generation_prompt=add_generation_prompt, **template_kwargs(model_name))


def encode(tokenizer, model_name, messages, add_generation_prompt=True, system=None):
    """Token ids of a rendered conversation. The template already contains the BOS token."""
    tok = getattr(tokenizer, "_tokenizer", tokenizer)
    return tok.encode(render(tokenizer, model_name, messages, add_generation_prompt, system), add_special_tokens=False)


def encode_with_mask(tokenizer, model_name, messages, system=None):
    """Token ids of a full conversation and a 0/1 loss mask that covers only the final assistant turn.

    The final turn is everything after the generation prompt of the preceding turns: the reply text and
    the template's end-of-turn token. Raises if the template does not render the prefix identically.
    """
    if messages[-1]["role"] != "assistant":
        raise ValueError("the last message must be the assistant turn to train on")
    prompt = encode(tokenizer, model_name, messages[:-1], add_generation_prompt=True, system=system)
    full = encode(tokenizer, model_name, messages, add_generation_prompt=False, system=system)
    if full[:len(prompt)] != prompt:
        raise ValueError("chat template does not render the prompt as a prefix of the full conversation")
    mask = [0] * len(prompt) + [1] * (len(full) - len(prompt))
    return full, mask


def end_of_turn_text(tokenizer, model_name):
    """The text the template appends after an assistant reply (for the masking test)."""
    probe = "PROBE"
    msgs = [{"role": "user", "content": "x"}, {"role": "assistant", "content": probe}]
    full = render(tokenizer, model_name, msgs, add_generation_prompt=False)
    return full[full.rindex(probe) + len(probe):]
