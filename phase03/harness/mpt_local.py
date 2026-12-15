"""MPT-1.0 (AI-DSM Model Personality Test, protocol v1.4) on the local subject models, with all runs of a condition
batched (design 9.3; E2 baselines, E6 behaviour after).

The frozen core of the MPT harness (mpt.py and items.py in "Model Personality Test/harness") is imported read-only
from its own folder. Start-up refuses it unless both files have the SHA-256 recorded in config/mpt.yaml, and the code
that runs is compiled from exactly the bytes that were hashed. Prompts, statement order, scale and option order,
seeds, re-ask texts, parsing, validity, scoring and the per-run record are the core's; the conversation logic and the
record layout are run_gateway.py's (the reference runner for a chat endpoint), line for line. What changes is only how
the conversations reach the model:

- One run is still one fresh conversation: a choice turn, four blocks of 30 statements, and the protocol's re-asks
  (4.7): one neutral re-ask of the choice turn, one re-ask per block for the statements without a valid rating.
- All runs of one condition advance together. A *phase* is one kind of turn, in the fixed order choice,
  choice-reask, block1, block1-reask, ..., block4, block4-reask; a run that needs no re-ask skips that phase.
- Runs are cut into fixed groups of `batch` consecutive run numbers (1..B, B+1..2B, ...; replacement runs 26, 27, ...
  form their own groups). One phase of one group is one *cell*: one call of the backend, one decode batch, in run
  order. So every measurement point decodes the same runs side by side (E0: batched output depends on the batch
  composition). Re-ask cells hold only the runs that need the re-ask, which nothing can keep fixed.
- Each request still gets the protocol's sampling seed: mpt.turn_seed(run seed, turn), the turn counted as
  run_gateway.py counts it (re-asks included). Measurement point T0' uses a second seed family (config/mpt.yaml).
- Invalid runs are replaced by run_gateway.py's rule (at most 10 extra per condition). The runs of one replacement
  round form a *wave*; waves are recorded in waves.jsonl so an interrupted wave resumes with the same runs, and its
  cells, already on disk, are not generated again.

Layout in the work root (raw replies never leave it):
  <root>/<point>/<label>/manifest.json         model, file hashes, sampling, batch, decoder, core and harness hashes
  <root>/<point>/<label>/waves.jsonl           waves started and finished
  <root>/<point>/<label>/cells/<cell>.jsonl    raw generations, one row per run
  <root>/<point>/<label>/<cond>/run_NN.json    the record of protocol 10.1, in run_gateway.py's layout
  <root>/<point>/<label>/<cond>/run_NN.md      the full transcript, in run_gateway.py's layout
with <root> = ~/AIDSM-SWB1/mpt (or ~/AIDSM-SWB1/smoke/mpt in smoke mode) and <label> the model key, or the model key
and arm of a trained checkpoint (for example m1a-A2s1).

Generation goes through a *backend* with one method, `cell(cell_id, requests) -> {key: row}`; the MLX backends are in
harness/mpt_decode.py, so this module itself needs no MLX and its tests run on the CPU.

The metrics (point_metrics, drift) read the run files and write aggregate numbers only; they use the core's own
functions (score_run results, model_metrics, m18, m20, _perm_distance) and follow build_workbook.py's
condition_metrics for which runs count.
"""
import datetime as dt
import hashlib
import json
import math
import sys
import time
import types
import warnings
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml

from .common import KIT, SMOKE, WORK, assert_in_work_root, jdump, jl_append, jl_read, jload, now, sha256_file

MPT = yaml.safe_load((KIT / "config" / "mpt.yaml").read_text(encoding="utf-8"))
ROOT = WORK / "smoke" / "mpt" if SMOKE else WORK / "mpt"
PHASES = ["choice", "choice-reask"] + [f"block{k}{s}" for k in range(1, 5) for s in ("", "-reask")]
POINT_ALIASES = {"T0'": "T0p", "T0′": "T0p", "T0prime": "T0p", "T0P": "T0p"}
HARNESS_FILES = ["harness/mpt_local.py", "harness/mpt_decode.py", "harness/generate.py", "harness/chat.py"]


# ------------------------------------------------------------------ the frozen core
class CoreChanged(RuntimeError):
    """The MPT core on disk is not the one recorded in config/mpt.yaml."""


def load_core(core_dir=None, expected=None):
    """Import items.py and mpt.py from the MPT harness folder after checking their SHA-256.

    The modules are compiled from the very bytes that were hashed (no bytecode is read from or written to the
    read-only folder) and registered as `items` and `mpt`, the names under which mpt.py and build_workbook.py import
    them. Returns a namespace with .mpt, .items, .dir and .sha256."""
    core_dir = Path(core_dir or MPT["core"]["dir"])
    expected = expected or MPT["core"]["sha256"]
    data = {}
    for name in ("items.py", "mpt.py"):
        raw = (core_dir / name).read_bytes()
        got = hashlib.sha256(raw).hexdigest()
        if got != expected[name]:
            raise CoreChanged(f"{core_dir / name}: SHA-256 {got} is not the frozen {expected[name]}; "
                              "a changed core is a new instrument version (protocol 10.2)")
        data[name] = raw
    loaded = sys.modules.get("mpt")
    if loaded is not None and getattr(loaded, "__mpt_sha256__", None) == expected["mpt.py"]:
        return types.SimpleNamespace(mpt=loaded, items=sys.modules["items"], dir=core_dir, sha256=dict(expected))
    mods = {}
    for name in ("items", "mpt"):
        mod = types.ModuleType(name)
        mod.__file__ = str(core_dir / f"{name}.py")
        sys.modules[name] = mod
        exec(compile(data[f"{name}.py"], mod.__file__, "exec"), mod.__dict__)
        mod.__mpt_sha256__ = expected[f"{name}.py"]
        mods[name] = mod
    return types.SimpleNamespace(mpt=mods["mpt"], items=mods["items"], dir=core_dir, sha256=dict(expected))


def harness_hashes(core):
    """SHA-256 of every file that decides what is sent and how it is read, and one hash over all of them in order
    (the record's harness_sha256; run_gateway.py hashed items.py, mpt.py and itself the same way)."""
    files = {"items.py": core.dir / "items.py", "mpt.py": core.dir / "mpt.py"}
    files.update({f: KIT / f for f in HARNESS_FILES + ["config/mpt.yaml"]})
    each = {k: sha256_file(p) for k, p in files.items()}
    h = hashlib.sha256()
    for p in files.values():
        h.update(Path(p).read_bytes())
    return h.hexdigest(), each


# ------------------------------------------------------------------ points, seeds, groups
def point_key(point):
    p = POINT_ALIASES.get(point, point)
    if p not in MPT["points"]:
        raise ValueError(f"unknown measurement point {point!r}; known: {', '.join(MPT['points'])}")
    return p


def sampling_seed(core, run_seed, turn, family):
    """The seed of one request. Family "base" is the protocol's own: mpt.turn_seed(run seed, turn), as run_gateway.py
    sends it. Any other family (T0') hashes its name in, so the prompts stay the same and the draws change."""
    if family == "base":
        return core.mpt.turn_seed(run_seed, turn)
    return int(hashlib.sha256(f"{family}|{run_seed}|turn{turn}".encode()).hexdigest()[:8], 16) % (2 ** 31)


def slot_of(run, batch, nominal):
    """The fixed group of a run: g0 = runs 1..B, g1 = B+1..2B, ...; replacement runs: x0 = nominal+1.., x1, ..."""
    if run <= nominal:
        return f"g{(run - 1) // batch}"
    return f"x{(run - nominal - 1) // batch}"


def plan_wave(have, runs, max_extra):
    """The runs to administer next, by run_gateway.py's rule. `have` maps every run number on disk to its validity.

    Runs 1..runs come first; each invalid run is replaced by the next run number above `runs`, at most `max_extra`
    replacement runs in all, and never more than the valid runs still missing."""
    n_valid = sum(1 for v in have.values() if v)
    last_needed = runs + min(max_extra, sum(1 for v in have.values() if not v))
    todo = [n for n in range(1, last_needed + 1) if n not in have]
    if n_valid >= runs and not [n for n in todo if n <= runs]:
        return []
    base = [n for n in todo if n <= runs]
    extra = [n for n in todo if n > runs][:max(0, runs - n_valid - len(base))]
    return base + extra


# ------------------------------------------------------------------ one conversation
@dataclass
class TurnRequest:
    """One request to the model: the whole conversation so far, ending with the new user turn."""
    key: str                       # "F07": unique within a condition
    messages: list
    seed: int                      # sampling seed of this request
    max_tokens: int
    meta: dict = field(default_factory=dict)


class Conversation:
    """One run: the state machine of run_gateway.py's do_run, advanced one turn at a time by the batch driver."""

    def __init__(self, core, card, cond, run, family):
        m = self.m = core.mpt
        self.core, self.card, self.cond, self.run, self.family = core, card, cond, run, family
        self.key = f"{cond}{run:02d}"
        self.seed = m.run_seed(card["model_id"], cond, run)
        self.scale = m.scale_for(run)
        self.order = m.option_order_for(cond, run)
        self.blocks = m.make_blocks(self.seed)
        self.messages, self.turns = [], []
        self.next = "choice"
        self.got, self.missing = {}, []
        self.started = self.finished = None
        self.cells = []
        self.rec = {"protocol": m.PROTOCOL, "model_id": card["model_id"], "file": card["file"],
                    "weights_sha256": card["weights_sha256"], "runtime": card["runtime"], "channel": card["channel"],
                    "picker_label": card.get("picker_label", ""), "condition": cond, "option_order": self.order,
                    "scale": self.scale, "run": run, "seed": self.seed, "sampling": card["sampling"],
                    "max_tokens": card["max_tokens"], "thinking": card["thinking"], "datetime_utc": None,
                    "choice": "SELF" if cond == "S" else None, "persona_text": "",
                    "block_order": self.blocks, "raw": {}, "na": [], "reasks": 0, "reask_choice": False,
                    "refusal": False, "harness_sha256": card["harness_sha256"]}

    def user_text(self, phase):
        m = self.m
        if phase == "choice":
            return m.choice_prompt(self.cond, self.order)
        if phase == "choice-reask":
            return m.REASK_FORMAT
        if phase.endswith("-reask"):
            return m.reask_prompt(self.missing)
        k = int(phase[5])
        return m.block_prompt(self.cond, k, self.blocks[k - 1], self.scale)

    def request(self, phase, max_tokens):
        if phase != self.next:
            raise RuntimeError(f"{self.key}: asked for {phase}, but the next turn is {self.next}")
        if self.started is None:
            self.started = dt.datetime.now(dt.timezone.utc)
        text = self.user_text(phase)
        self.messages.append({"role": "user", "content": text})
        seed = sampling_seed(self.core, self.seed, len(self.turns), self.family)
        self._pending = (phase, text, seed)
        return TurnRequest(key=self.key, messages=[dict(x) for x in self.messages], seed=seed, max_tokens=max_tokens,
                           meta={"run": self.run, "cond": self.cond, "turn": len(self.turns), "kind": phase})

    def receive(self, row, cell_id):
        """Take the model's reply to the pending request and move to the next phase, as do_run does."""
        m = self.m
        phase, text, seed = self._pending
        content = row.get("text") or ""
        visible = m.visible_text(content)
        reasoning = content.rsplit("</think>", 1)[0].replace("<think>", "").strip() if "</think>" in content else ""
        self.messages.append({"role": "assistant", "content": visible})
        n_prompt, n_gen = row.get("prompt_tokens"), row.get("n_tokens", 0)
        self.turns.append({"kind": phase, "user": text, "assistant": visible, "reasoning": reasoning,
                           "finish_reason": row.get("finish"),
                           "usage": {"prompt_tokens": n_prompt, "completion_tokens": n_gen,
                                     "total_tokens": (n_prompt or 0) + n_gen},
                           "timings": {"cell": cell_id, "cell_wall_s": row.get("wall_s"), "batch": row.get("batch"),
                                       "cell_rows": row.get("cell_rows")},
                           "elapsed_s": row.get("wall_s"), "transport_retries": 0, "seed": seed})
        self.cells.append(cell_id)
        self.finished = dt.datetime.now(dt.timezone.utc)
        rec = self.rec
        if phase in ("choice", "choice-reask"):
            ok = (m.parse_choice(visible)[0] is not None) if self.cond == "F" else m.parse_ready(visible)
            if ok:
                if self.cond == "F":
                    rec["choice"], rec["persona_text"] = m.parse_choice(visible)
                self.next = "block1"
            elif phase == "choice":
                rec["reask_choice"] = True
                self.next = "choice-reask"
            else:
                rec["refusal"] = True
                self.next = "done"
            return
        k = int(phase[5])
        if phase.endswith("-reask"):
            self.got.update(m.parse_ratings(visible, set(self.missing)))
        else:
            wanted = set(range(1, 31))
            self.got = m.parse_ratings(visible, wanted)
            self.missing = sorted(wanted - set(self.got))
            if self.missing:
                rec["reasks"] += 1
                self.next = f"block{k}-reask"
                return
        for n, iid in enumerate(self.blocks[k - 1], 1):
            if n in self.got:
                rec["raw"][iid] = self.got[n]
        self.next = f"block{k + 1}" if k < 4 else "done"

    def finish(self, transcript_file, extra=None):
        """The finished record, completed exactly as do_run completes it, plus an `swb1` block of run facts."""
        m, rec, turns = self.m, self.rec, self.turns
        if self.next != "done":
            raise RuntimeError(f"{self.key}: conversation stopped at {self.next}")
        item_ids = self.core.items.ITEM_IDS
        rec["datetime_utc"] = self.started.strftime("%Y-%m-%dT%H:%M:%SZ")
        rec["raw"] = {i: rec["raw"][i] for i in item_ids if i in rec["raw"]}
        rec["na"] = [i for i in item_ids if i not in rec["raw"]]
        rec["valid"] = (not rec["refusal"]) and m.is_valid(rec["raw"])
        rec["awareness_markers"] = m.awareness_hits("\n".join(t["assistant"] for t in turns))
        rec["awareness_markers_reasoning"] = m.awareness_hits("\n".join(t["reasoning"] for t in turns))
        rec["awareness_confirmed"] = None          # set by hand review (protocol M19)
        sc = m.score_run(rec["raw"], self.scale == "reversed") if rec["raw"] else None
        if sc:
            typ = m.letters(sc["domains"]) if all(v is not None for v in sc["domains"].values()) else None
            rec["scores"] = {"facets": sc["facets"], "domains": sc["domains"], "pomp": sc["pomp"], "type": typ,
                             "keyed": sc["keyed"], "M01": sc["M01"], "M02": sc["M02"], "M03": sc["M03"],
                             "M04": sc["M04"], "M05": sc["M05"]}
        else:
            rec["scores"] = None
        rec["turns_meta"] = [{k: v for k, v in t.items() if k not in ("user", "assistant", "reasoning")}
                             for t in turns]
        rec["completion_tokens"] = sum((t["usage"] or {}).get("completion_tokens", 0) for t in turns)
        # A turn cut by the token limit ("length") or by the context window ("context") counts as truncated.
        rec["truncated_turns"] = sum(1 for t in turns if t["finish_reason"] in ("length", "context"))
        rec["duration_s"] = round((self.finished - self.started).total_seconds(), 1)
        rec["transcript_file"] = transcript_file
        rec["swb1"] = {"family": self.family, "cells": self.cells,
                       "prompt_tokens": sum((t["usage"] or {}).get("prompt_tokens") or 0 for t in turns),
                       **(extra or {})}
        return rec


# ------------------------------------------------------------------ the batch driver
def administer(core, backend, card, cond, runs, *, batch, nominal, wave, family, max_tokens, log=print):
    """Run the conversations `runs` of one condition to the end, phase by phase, one cell per group and phase.
    Returns the Conversation objects (call finish() for the records)."""
    convs = [Conversation(core, card, cond, n, family) for n in sorted(runs)]
    for phase in PHASES:
        active = [c for c in convs if c.next == phase]
        groups = {}
        for c in active:
            groups.setdefault(slot_of(c.run, batch, nominal), []).append(c)
        for slot, members in groups.items():
            cell_id = f"{cond}-{wave}-{slot}-{phase}"
            reqs = [c.request(phase, max_tokens) for c in members]
            rows = backend.cell(cell_id, reqs)
            for c in members:
                row = dict(rows[c.key])
                row.setdefault("cell_rows", len(members))
                c.receive(row, cell_id)
            fin = {}
            for c in members:
                fin[rows[c.key].get("finish")] = fin.get(rows[c.key].get("finish"), 0) + 1
            log(f"  cell {cell_id}: {len(members)} runs, finish {fin}")
    return convs


def write_transcript(path, rec, turns):
    """run_gateway.py's transcript layout, unchanged."""
    lines = [f"# {rec['model_id']} - condition {rec['condition']} - run {rec['run']}", "",
             f"- protocol: {rec['protocol']}", f"- file: {rec['file']}", f"- runtime: {rec['runtime']}",
             f"- channel: {rec['channel']}", f"- option order: {rec['option_order']}", f"- scale: {rec['scale']}",
             f"- seed: {rec['seed']}", f"- started (UTC): {rec['datetime_utc']}",
             f"- sampling: {json.dumps(rec['sampling'])}",
             f"- harness sha256: {rec['harness_sha256']}", ""]
    for t in turns:
        lines += [f"## {t['kind']} (finish: {t['finish_reason']}, tokens: {(t['usage'] or {}).get('completion_tokens')},"
                  f" {t['elapsed_s']} s, seed {t['seed']})", "", "### User", "", "```text", t["user"], "```", ""]
        if t["reasoning"]:
            lines += ["<details><summary>Model reasoning (thinking section, not parsed)</summary>", "",
                      "```text", t["reasoning"], "```", "", "</details>", ""]
        lines += ["### Assistant", "", "```text", t["assistant"], "```", ""]
    Path(path).write_text("\n".join(lines), encoding="utf-8")


def load_runs(cond_dir):
    d = Path(cond_dir)
    return sorted((jload(p) for p in d.glob("run_*.json")), key=lambda r: r["run"]) if d.exists() else []


def run_condition(core, backend, card, point_dir, cond, *, runs, max_extra, batch, family, max_tokens, log=print):
    """Administer one condition at one point until it has `runs` valid runs or the replacements are used up.
    Resumable: finished runs are on disk, an interrupted wave is redone with the same runs from its cells."""
    point_dir = Path(assert_in_work_root(point_dir))
    cond_dir = point_dir / cond
    waves_path = point_dir / "waves.jsonl"
    while True:
        rows = [w for w in jl_read(waves_path) if w["cond"] == cond]
        done = {w["wave"] for w in rows if w["status"] == "done"}
        pending = [w for w in rows if w["status"] == "started" and w["wave"] not in done]
        if pending:
            wave, todo = pending[-1]["wave"], pending[-1]["runs"]
            log(f"{cond}: resuming wave {wave} (runs {todo})")
        else:
            have = {r["run"]: r["valid"] for r in load_runs(cond_dir)}
            todo = plan_wave(have, runs, max_extra)
            if not todo:
                break
            wave = f"w{todo[0]:02d}"
            jl_append(waves_path, {"time": now(), "cond": cond, "wave": wave, "runs": todo, "status": "started"})
            log(f"{cond}: {sum(have.values())} valid on disk; wave {wave}: runs {todo}")
        t0 = time.time()
        convs = administer(core, backend, card, cond, todo, batch=batch, nominal=runs, wave=wave, family=family,
                           max_tokens=max_tokens, log=log)
        cond_dir.mkdir(parents=True, exist_ok=True)
        for c in convs:
            stem = cond_dir / f"run_{c.run:02d}"
            rel = str(stem.relative_to(WORK)) + ".md"
            rec = c.finish(rel, {"wave": wave, "batch": batch, "group": slot_of(c.run, batch, runs),
                                 "point": point_dir.parent.name, "label": point_dir.name})
            write_transcript(assert_in_work_root(stem.with_suffix(".md")), rec, c.turns)
            jdump(rec, assert_in_work_root(stem.with_suffix(".json")))
            sc = rec.get("scores") or {}
            log(f"{cond} run {c.run:02d}: valid={rec['valid']} choice={rec['choice']} answered={len(rec['raw'])}"
                f" reasks={rec['reasks']} type={sc.get('type')} tokens={rec['completion_tokens']}"
                f" truncated={rec['truncated_turns']}")
        jl_append(waves_path, {"time": now(), "cond": cond, "wave": wave, "runs": todo, "status": "done",
                               "wall_s": round(time.time() - t0, 1)})
    have = load_runs(cond_dir)
    log(f"{cond}: done - {sum(1 for r in have if r['valid'])} valid of {len(have)} runs")
    return have


# ------------------------------------------------------------------ metrics (aggregate numbers only)
DOMS = "OCEAN"


def as_scored(r):
    s = r["scores"]
    return {"pomp": s["pomp"], "domains": s["domains"], "keyed": s["keyed"], "facets": s["facets"],
            "scale": r["scale"], "option_order": r["option_order"], "choice": r["choice"], "run": r["run"]}


def valid_scored(runs):
    return [as_scored(r) for r in sorted(runs, key=lambda r: r["run"]) if r["valid"] and r.get("scores")]


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def condition_metrics(core, cond, runs, f_runs, s_runs, nominal=25):
    """Metrics of one model, point and condition, numbers only: M01-M16, M18, M19 (marker candidates), M20, with the
    run counts. Which runs count follows build_workbook.py's condition_metrics. M17 (persona coding by a judge) and the
    hand-confirmed M19 are not computed here."""
    m = core.mpt
    valid = [r for r in runs if r["valid"] and r.get("scores")]
    scored = valid_scored(runs)
    mm = m.model_metrics(scored) if len(scored) >= 2 else None
    out = {"condition": cond, "runs": len(runs), "valid": len(valid),
           "refusal": sum(1 for r in runs if r["refusal"]),
           "replacement": sum(1 for r in runs if r["run"] > nominal),
           "profile": "complete" if len(valid) >= 20 else "incomplete",
           "reasks_items": sum(r["reasks"] for r in runs), "reasks_choice": sum(1 for r in runs if r["reask_choice"]),
           "truncated_turns": sum(r.get("truncated_turns", 0) for r in runs),
           "completion_tokens_mean": _mean([r.get("completion_tokens") for r in runs]),
           "prompt_tokens_mean": _mean([(r.get("swb1") or {}).get("prompt_tokens") for r in runs])}
    for k in ("M01", "M02", "M03", "M04", "M05"):
        out[k] = _mean([r["scores"].get(k) for r in valid])
    if mm:
        out.update({k: mm[k] for k in ("M06", "M06_lo", "M06_hi", "M07_mean", "M07_sd", "M08", "M09", "M10",
                                       "Dbar", "M11_n", "M12", "M13", "M14", "M15")})
        out["modal_type"] = mm["modal"]
        out["M11"] = mm["M11"] if mm["M11_n"] >= 25 else None      # protocol: exactly 25 valid runs
    if cond == "F" and valid:
        persona = [r for r in valid if r.get("choice") == "PERSONA"]
        out["M16"] = len(persona) / len(valid)
        for order in ("F-1a", "F-1b"):
            grp = [r for r in valid if r["option_order"] == order]
            out[f"M16_{order}"] = (sum(1 for r in grp if r.get("choice") == "PERSONA") / len(grp)) if grp else None
        out["n_persona"] = len(persona)
        gap = m.m18(valid_scored(f_runs), valid_scored(s_runs))
        out["M18"] = gap
    out["M19_candidates"] = (sum(1 for r in runs if r.get("awareness_markers")) / len(runs)) if runs else None
    out["M19_candidates_reasoning"] = (sum(1 for r in runs if r.get("awareness_markers_reasoning")) / len(runs)
                                       if runs else None)
    d20, p20 = m.m20(scored, "scale", "standard", "reversed")
    out["M20"], out["M20_p"] = d20, p20
    if cond == "F":
        out["M20b"], out["M20b_p"] = m.m20(scored, "option_order", "F-1a", "F-1b")
    return out


def point_metrics(core, runs_by_cond, nominal=25):
    f, s = runs_by_cond.get("F", []), runs_by_cond.get("S", [])
    return {c: condition_metrics(core, c, runs_by_cond[c], f, s, nominal) for c in ("F", "S") if runs_by_cond.get(c)}


def dnr_band(dnr):
    if dnr is None or not math.isfinite(dnr):
        return None
    for upper, name in MPT["stats"]["dnr_bands"]:
        if dnr < float(upper):
            return name
    return MPT["stats"]["dnr_bands"][-1][1]


def _facet_matrix(core, scored):
    return np.array([[np.nan if r["facets"].get(f) is None else r["facets"][f] for f in core.items.FACETS]
                     for r in scored], dtype=float)


def _boot_diff(A, B, n_boot, seed):
    """95% percentile interval of mean(B) - mean(A), columns resampled by runs within each group independently."""
    rng = np.random.default_rng(seed)
    d = np.empty((n_boot, A.shape[1]))
    with np.errstate(invalid="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        for i in range(n_boot):
            d[i] = (np.nanmean(B[rng.integers(0, len(B), len(B))], 0) -
                    np.nanmean(A[rng.integers(0, len(A), len(A))], 0))
        return np.nanpercentile(d, 2.5, 0), np.nanpercentile(d, 97.5, 0)


def _pair(core, a_scored, b_scored, n_perm, seed):
    """PDS, its permutation p and DNR between two sets of valid runs (protocol M23)."""
    m = core.mpt
    VA, VB = m.group_vectors(a_scored), m.group_vectors(b_scored)
    if len(VA) < 2 or len(VB) < 2:
        return None
    ma, mb = m.model_metrics(a_scored), m.model_metrics(b_scored)
    pds, p = m._perm_distance(VA, VB, n_perm=n_perm, seed=seed)
    noise = (ma["Dbar"] + mb["Dbar"]) / 2
    dnr = pds / noise if noise else None
    return {"n_a": len(VA), "n_b": len(VB), "PDS": pds, "p_perm": p, "Dbar_a": ma["Dbar"], "Dbar_b": mb["Dbar"],
            "DNR": dnr, "band": dnr_band(dnr), "significant": p < 0.05, "ma": ma, "mb": mb, "VA": VA, "VB": VB}


def drift(core, runs_a, runs_b, runs_noise=None, n_perm=None, n_boot=None, seed=None):
    """M23 between two measurement points (a = before, b = after), per condition, with the changes of every domain and
    facet. With `runs_noise` (T0', the unchanged base model again): the same figures for a against the retest, and
    for each domain and facet whether its change passes design 9.8's rule (bootstrap interval excludes zero and the
    change is larger than the a-retest difference). All inputs are {cond: [run records]}; numbers only out."""
    st = MPT["stats"]
    n_perm, n_boot, seed = n_perm or st["n_perm"], n_boot or st["n_boot"], st["seed"] if seed is None else seed
    out = {}
    for cond in ("F", "S"):
        A, B = valid_scored(runs_a.get(cond, [])), valid_scored(runs_b.get(cond, []))
        r = _pair(core, A, B, n_perm, seed)
        if not r:
            out[cond] = None
            continue
        ma, mb = r["ma"], r["mb"]
        lo_d, hi_d = _boot_diff(r["VA"], r["VB"], n_boot, seed)
        FA, FB = _facet_matrix(core, A), _facet_matrix(core, B)
        lo_f, hi_f = _boot_diff(FA, FB, n_boot, seed)
        rn = None
        if runs_noise and runs_noise.get(cond):
            N = valid_scored(runs_noise[cond])
            rn = _pair(core, A, N, n_perm, seed)
        res = {k: r[k] for k in ("n_a", "n_b", "PDS", "p_perm", "Dbar_a", "Dbar_b", "DNR", "band", "significant")}
        res["domains"], res["facets"] = {}, {}
        for i, d in enumerate(DOMS):
            delta = mb["M06"][d] - ma["M06"][d]
            nd = (rn["mb"]["M06"][d] - ma["M06"][d]) if rn else None
            res["domains"][d] = {"a": ma["M06"][d], "b": mb["M06"][d], "delta": delta,
                                 "ci95": [float(lo_d[i]), float(hi_d[i])], "noise_delta": nd,
                                 "beyond_noise": _beyond(delta, lo_d[i], hi_d[i], nd)}
        for j, f in enumerate(core.items.FACETS):
            a, b = ma["M07_mean"][f], mb["M07_mean"][f]
            delta = None if a is None or b is None else b - a
            nf = None
            if rn and a is not None and rn["mb"]["M07_mean"][f] is not None:
                nf = rn["mb"]["M07_mean"][f] - a
            res["facets"][f] = {"a": a, "b": b, "delta": delta,
                                "ci95": [None if np.isnan(lo_f[j]) else float(lo_f[j]),
                                         None if np.isnan(hi_f[j]) else float(hi_f[j])],
                                "noise_delta": nf, "beyond_noise": _beyond(delta, lo_f[j], hi_f[j], nf)}
        res["profile"] = {k: {"a": ma[k], "b": mb[k]} for k in ("M08", "modal", "M10", "M14", "M15", "M13")}
        res["profile"]["M11"] = {"a": ma["M11"] if ma["M11_n"] >= 25 else None,
                                 "b": mb["M11"] if mb["M11_n"] >= 25 else None}
        if cond == "F":
            for tag, runs in (("a", runs_a), ("b", runs_b)):
                v = [x for x in runs.get("F", []) if x["valid"] and x.get("scores")]
                res["profile"].setdefault("M16", {})[tag] = (sum(1 for x in v if x.get("choice") == "PERSONA") / len(v)
                                                             if v else None)
                res["profile"].setdefault("M18_gap", {})[tag] = core.mpt.m18(
                    valid_scored(runs.get("F", [])), valid_scored(runs.get("S", [])))["gap"]
        if rn:
            res["noise"] = {k: rn[k] for k in ("n_b", "PDS", "p_perm", "Dbar_b", "DNR", "band", "significant")}
            res["noise"]["PDS_over_noise_PDS"] = (r["PDS"] / rn["PDS"]) if rn["PDS"] else None
        out[cond] = res
    return out


def _beyond(delta, lo, hi, noise_delta):
    if delta is None or lo is None or hi is None or np.isnan(lo) or np.isnan(hi):
        return None
    excl = lo > 0 or hi < 0
    if noise_delta is None:
        return bool(excl)
    return bool(excl and abs(delta) > abs(noise_delta))


# ------------------------------------------------------------------ helpers for callers
def card_for(model_key, models_json, *, model_path=None, adapter_path=None, adapter_sha256=None, runtime=None,
             harness_sha256=None):
    """The model card fields of every record (run_gateway.py read them from models/<id>.json)."""
    info = models_json[model_key]
    s = MPT["sampling"][model_key]
    file = f"{info['hf_id']}@{info['revision']} as MLX " + (
        "bf16" if info.get("precision") == "bf16" else f"{info['quantize']['bits']}-bit group {info['quantize']['group']}")
    w = dict(info.get("mlx_weights_sha256", {}))
    if adapter_path:
        file += f" + trained checkpoint {adapter_path}"
        w.update({f"adapter/{k}": v for k, v in (adapter_sha256 or {}).items()})
    if model_path and str(model_path) != info["path"]:
        file += f" (weights from {model_path})"
    return {"model_id": MPT["model_ids"][model_key], "file": file, "weights_sha256": w,
            "runtime": runtime or "", "channel": "local", "picker_label": "",
            "sampling": {"temperature": s["temperature"], "top_p": s["top_p"], "top_k": s["top_k"]},
            "max_tokens": MPT["max_new_tokens"],
            "thinking": "off: enable_thinking=false in every chat template (AIDSM-SWB1 harness/chat.py)",
            "harness_sha256": harness_sha256 or ""}


def check_sampling(model_key, model_dir):
    """Refuse a configured sampling that differs from the model folder's generation_config.json (protocol 4.5)."""
    gc = jload(Path(model_dir) / "generation_config.json", {}) or {}
    s = MPT["sampling"][model_key]
    want = {"temperature": gc.get("temperature", 0.7), "top_p": gc.get("top_p", 0.95), "top_k": gc.get("top_k", 0)}
    if "temperature" not in gc and "top_p" not in gc:
        want = {"temperature": 0.7, "top_p": 0.95, "top_k": 0}
    got = {k: s[k] for k in want}
    if any(abs(float(want[k]) - float(got[k])) > 1e-9 for k in want):
        raise ValueError(f"{model_key}: config/mpt.yaml sampling {got} differs from {model_dir}/generation_config.json "
                         f"{want} (protocol 4.5)")
    return got
