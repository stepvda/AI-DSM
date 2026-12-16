"""The skill-stage top-up (config/skill_generation.yaml `top_up`; runbook Q96 and Q97, decided 16 Dec 2026).

Sheets are drawn from sequential seeded specs (harness/skillgen.sheet_specs), so asking for more specs extends the set
without changing the first ones. The protocol makes the first `sheets.n` sheets (300), then adds `top_up.step` sheets
at a time until F4 has `top_up.until.F4_elicitation` kept dialogues or `top_up.max_sheets` sheets exist. F3, F8 and the
sheet-level F10 are made on the first `sheets.n` sheets only; F4 and F5 on every sheet.

Kept apart from harness/skillgen.py so that the sheet protocol's fingerprint (which hashes that module) does not change.
"""
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parent.parent
SCFG = yaml.safe_load((KIT / "config" / "skill_generation.yaml").read_text(encoding="utf-8"))


def _cfg(cfg):
    c = cfg or SCFG
    return c["sheets"]["n"], c["top_up"]


def check_upto(upto, cfg=None):
    """The --upto value if the protocol allows it (n, n + step, ... up to max_sheets); raises ValueError otherwise."""
    n, t = _cfg(cfg)
    if upto is None:
        return n
    upto = int(upto)
    if upto < n or upto > t["max_sheets"] or (upto - n) % t["step"]:
        raise ValueError(f"--upto {upto}: the top-up allows {n}, {n + t['step']}, ... up to {t['max_sheets']}")
    return upto


def next_upto(kept_dialogues, specs_drawn, cfg=None):
    """What the protocol does next, from the F4 dialogues kept so far and the specs drawn so far (the largest --upto
    run; a spec whose sheet failed its checks still counts as drawn): {"done": bool, "reason": str, "upto": int}."""
    n, t = _cfg(cfg)
    target, cap, step = int(t["until"]["F4_elicitation"]), int(t["max_sheets"]), int(t["step"])
    if specs_drawn < n:
        return {"done": False, "reason": f"the first {n} sheets are not all drawn ({specs_drawn})", "upto": n}
    if kept_dialogues >= target:
        return {"done": True, "reason": f"F4 has {kept_dialogues} kept dialogues (target {target})", "upto": None}
    if specs_drawn >= cap:
        return {"done": True, "reason": f"{specs_drawn} sheets drawn, the cap; F4 short of its target by "
                                        f"{target - kept_dialogues}", "upto": None}
    nxt = min(cap, n + ((specs_drawn - n) // step + 1) * step)
    return {"done": False, "reason": f"F4 has {kept_dialogues} of {target}; specs {specs_drawn} -> {nxt}", "upto": nxt}


def base_keys(specs, cfg=None):
    """The spec keys of the first sheets.n specs: the sheets F3, F8 and the sheet-level F10 are made on."""
    n, _ = _cfg(cfg)
    return {s["key"] for s in specs[:n]}
