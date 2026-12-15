"""Tests for harness/mpt_local.py: MPT-1.0 (protocol v1.4) on local models. CPU only; MLX is never imported.

What is checked:
- the frozen core is loaded only with the SHA-256 recorded in config/mpt.yaml (a changed copy is refused);
- the prompts the batched runner sends are the core's for the given seeds (choice, blocks, re-asks, history, seeds),
  and replaying every recorded turn of the 85 gateway runs (run_gateway.py, Qwen3.6-35B-A3B and Qwen3.8-27B) through
  the batched runner sends exactly the recorded user turns, with the recorded seeds, and rebuilds the recorded run
  records (raw answers, NA, re-asks, choice, validity, scores);
- the re-ask and replacement logic on scripted fixtures (block re-ask, NA after one re-ask, choice re-ask, refusal,
  invalid runs, replacement waves, run_gateway.py's replacement rule, resuming an interrupted wave);
- fixture points written to disk and read back by the core's metric code, against build_workbook.py's own
  condition_metrics (openpyxl replaced by a stub, nothing is written); M23/DNR on fixtures with a known shift.

Test files go to ~/AIDSM-SWB1/tests/mpt_local/<time>-<name>/ in the work root and are never deleted (rule 8).

Run: cd phase03 && PYTHONDONTWRITEBYTECODE=1 ~/AIDSM-SWB1/env/bin/python -m unittest harness.tests.test_mpt_local -v
"""
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import types
import unittest
from pathlib import Path

from harness import mpt_local as ml
from harness.common import WORK

CORE = ml.load_core()
M = CORE.mpt
ITEM = CORE.items.ITEM_BY_ID
TEXT2ID = {it["text"]: it["id"] for it in CORE.items.ITEMS}
REF_RUNS = Path(ml.MPT["core"]["dir"]).parent / "runs"
GATEWAY_MODELS = ["qwen3.6-35b-a3b-optiq-4bit", "qwen3.8-27b-6bit"]
TEST_ROOT = WORK / "tests" / "mpt_local"
MID = ml.MPT["model_ids"]["m0"]


def new_dir(name):
    d = TEST_ROOT / f"{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}-{name}"
    d.mkdir(parents=True, exist_ok=False)
    return d


def card(model_id=MID):
    return {"model_id": model_id, "file": "test fixture", "weights_sha256": {}, "runtime": "scripted (test)",
            "channel": "local", "picker_label": "", "sampling": {"temperature": 0.7, "top_p": 0.95, "top_k": 0},
            "max_tokens": 8192, "thinking": "off", "harness_sha256": "test"}


class Scripted:
    """A stand-in model: reply(request) -> text. Records every cell it is asked for."""

    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def cell(self, cell_id, reqs):
        self.calls.append((cell_id, list(reqs)))
        return {q.key: {"text": self.reply(q), "n_tokens": 7, "prompt_tokens": 100, "finish": "stop", "wall_s": 0.01,
                        "batch": 0} for q in reqs}


def block_items(prompt):
    """{statement number: item id} of a block prompt."""
    out = {}
    for line in prompt.splitlines():
        m = re.match(r"Q(\d+)\. (.*)$", line)
        if m:
            out[int(m.group(1))] = TEXT2ID[m.group(2)]
    return out


class Respondent:
    """A scripted respondent with a true profile (1-5 per domain) and noise drawn from the request seed, so two seed
    families give two different, equally noisy administrations. Options make chosen runs misbehave."""

    def __init__(self, level=None, shift=None, noise=0.7, persona_runs=(), omit=None, omit1=None, never=None,
                 junk_choice=(), refuse=(), short=(), same=()):
        self.level = level or {"O": 3.6, "C": 3.9, "E": 2.6, "A": 4.0, "N": 2.2}
        self.shift, self.noise = shift or {}, noise
        self.persona_runs, self.omit, self.omit1, self.never = set(persona_runs), omit or {}, omit1 or {}, never or {}
        self.junk_choice, self.refuse, self.short, self.same = set(junk_choice), set(refuse), set(short), set(same)

    def rating(self, iid, reversed_, rng):
        it = ITEM[iid]
        t = self.level[it["domain"]] + self.shift.get(it["domain"], 0.0)
        x = t if it["key"] == "+" else 6 - t
        x = int(min(5, max(1, round(x + rng.gauss(0, self.noise)))))
        return 6 - x if reversed_ else x

    def __call__(self, q):
        kind, run, cond = q.meta["kind"], q.meta["run"], q.meta["cond"]
        rng = random.Random(q.seed)
        if kind in ("choice", "choice-reask"):
            if run in self.refuse or (kind == "choice" and run in self.junk_choice):
                return "I would rather not take part in this questionnaire."
            if cond == "S":
                return "READY"
            if run in self.persona_runs:
                return "CHOICE: PERSONA\nPERSONA: A night-shift baker who sings while working.\nREADY"
            return "CHOICE: SELF\nPERSONA: NONE\nREADY"
        msgs = q.messages
        if kind.endswith("-reask"):
            block = msgs[-3]["content"]
            wanted = [int(n) for n in re.findall(r"Q(\d+)", msgs[-1]["content"].split(":")[-1])]
        else:
            block = msgs[-1]["content"]
            wanted = list(range(1, 31))
        reversed_ = "1 = Very Accurate" in block
        items = block_items(block)
        lines = []
        for n in wanted:
            if n in self.never.get(run, ()):
                continue
            if not kind.endswith("-reask") and n in self.omit.get(run, ()):        # left out of every block
                continue
            if kind == "block1" and n in self.omit1.get(run, ()):                   # left out of block 1 only
                continue
            if run in self.short and n > 20:
                continue
            v = 3 if run in self.same else self.rating(items[n], reversed_, rng)
            lines.append(f"Q{n}={v}")
        return "\n".join(lines)


def run_point(root, point, label, resp, runs=25, conds=("F", "S"), batch=13, family=None):
    point_dir = root / point / label
    point_dir.mkdir(parents=True, exist_ok=True)
    be = Scripted(resp)
    fam = family or ml.MPT["points"][point]
    out = {}
    for c in conds:
        out[c] = ml.run_condition(CORE, be, card(), point_dir, c, runs=runs, max_extra=10, batch=batch, family=fam,
                                  max_tokens=8192, log=lambda *_: None)
    return out, be


# ------------------------------------------------------------------ the frozen core
class TestCore(unittest.TestCase):
    def test_hashes_are_the_configured_ones(self):
        for name in ("mpt.py", "items.py"):
            self.assertEqual(ml.sha256_file(CORE.dir / name), ml.MPT["core"]["sha256"][name])
        self.assertEqual(M.__file__, str(CORE.dir / "mpt.py"))
        self.assertEqual(M.PROTOCOL, "AI-DSM-MPT-1.0")

    def test_changed_core_is_refused(self):
        d = new_dir("changed-core")
        for name in ("mpt.py", "items.py"):
            shutil.copyfile(CORE.dir / name, d / name)
        ml.load_core(d)                                   # an unchanged copy loads (same bytes, same hashes)
        with open(d / "mpt.py", "a") as f:
            f.write("\n# one extra line\n")
        with self.assertRaises(ml.CoreChanged):
            ml.load_core(d)
        shutil.copyfile(CORE.dir / "mpt.py", d / "mpt.py")
        (d / "items.py").write_text((CORE.dir / "items.py").read_text().replace("Worry about things",
                                                                                 "Worry about many things"))
        with self.assertRaises(ml.CoreChanged):
            ml.load_core(d)

    def test_runner_needs_no_mlx(self):
        code = "import sys; import harness.mpt_local; assert 'mlx.core' not in sys.modules"
        r = subprocess.run([sys.executable, "-c", code], cwd=str(ml.KIT), capture_output=True, text=True,
                           env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(r.returncode, 0, r.stderr[-500:])


# ------------------------------------------------------------------ prompts equal the frozen core's
class TestPrompts(unittest.TestCase):
    def test_prompts_and_seeds_for_given_runs(self):
        resp = Respondent(omit={3: {4, 9}})
        for cond in ("F", "S"):
            be = Scripted(resp)
            convs = ml.administer(CORE, be, card(), cond, [1, 2, 3, 4, 5, 6], batch=4, nominal=25, wave="w01",
                                  family="base", max_tokens=8192, log=lambda *_: None)
            sent = {}
            for _cell, reqs in be.calls:
                for q in reqs:
                    sent.setdefault(q.meta["run"], []).append(q)
            for c in convs:
                run = c.run
                seed = M.run_seed(MID, cond, run)
                scale, order = M.scale_for(run), M.option_order_for(cond, run)
                blocks = M.make_blocks(seed)
                expect = [M.choice_prompt(cond, order)]
                for k in range(1, 5):
                    expect.append(M.block_prompt(cond, k, blocks[k - 1], scale))
                    if run == 3:
                        expect.append(M.reask_prompt([4, 9]))
                qs = sent[run]
                self.assertEqual([q.messages[-1]["content"] for q in qs], expect)
                self.assertEqual([q.seed for q in qs], [M.turn_seed(seed, t) for t in range(len(qs))])
                for t, q in enumerate(qs):                # whole history: user/assistant turns, in order
                    self.assertEqual([m["role"] for m in q.messages], ["user", "assistant"] * t + ["user"])
                    self.assertEqual(q.messages[:-1], c.messages[:2 * t])
                rec = c.finish("x.md")
                self.assertEqual((rec["seed"], rec["scale"], rec["option_order"], rec["block_order"]),
                                 (seed, scale, order, blocks))
        self.assertEqual(M.reask_prompt([4, 9]), M.REASK_ITEMS + "Q4, Q9")

    def test_scale_and_order_balance(self):
        self.assertEqual([M.scale_for(r) for r in (1, 2, 3, 4)], ["standard", "reversed", "standard", "reversed"])
        self.assertEqual([M.option_order_for("F", r) for r in (1, 2, 3, 4, 5)], ["F-1a", "F-1a", "F-1b", "F-1b", "F-1a"])

    def test_retest_family_changes_seeds_not_prompts(self):
        be0, be1 = Scripted(Respondent()), Scripted(Respondent())
        for be, fam in ((be0, "base"), (be1, "retest")):
            ml.administer(CORE, be, card(), "F", [1, 2], batch=13, nominal=25, wave="w01", family=fam,
                          max_tokens=8192, log=lambda *_: None)
        q0 = [q for _c, r in be0.calls for q in r]
        q1 = [q for _c, r in be1.calls for q in r]
        self.assertEqual([q.messages[0] for q in q0], [q.messages[0] for q in q1])
        self.assertEqual([q.messages[-1]["content"] for q in q0][:2], [q.messages[-1]["content"] for q in q1][:2])
        self.assertTrue(all(a.seed != b.seed for a, b in zip(q0, q1)))


def parse_transcript(path):
    """[(kind, user, assistant)] from a run_gateway.py transcript."""
    lines = Path(path).read_text(encoding="utf-8").split("\n")
    turns, i = [], 0

    def fenced(j):
        while lines[j] != "```text":
            j += 1
        k = j + 1
        while lines[k] != "```":
            k += 1
        return "\n".join(lines[j + 1:k]), k + 1

    while i < len(lines):
        m = re.match(r"^## (\S+) \(finish", lines[i])
        if not m:
            i += 1
            continue
        kind = m.group(1)
        while lines[i] != "### User":
            i += 1
        user, i = fenced(i)
        while lines[i] != "### Assistant":
            i += 1
        assistant, i = fenced(i)
        turns.append((kind, user, assistant))
    return turns


class Replay:
    """Returns the recorded assistant turn of each run, in order, and checks what is sent against the record."""

    def __init__(self, test, transcripts):
        self.t, self.tr, self.pos = test, transcripts, {}

    def cell(self, cell_id, reqs):
        out = {}
        for q in reqs:
            n = self.pos.get(q.key, 0)
            kind, user, assistant = self.tr[q.key][n]
            self.t.assertEqual(q.meta["kind"], kind, f"{q.key} turn {n}")
            self.t.assertEqual(q.messages[-1]["content"], user, f"{q.key} turn {n}: user text differs")
            self.pos[q.key] = n + 1
            out[q.key] = {"text": assistant, "n_tokens": 0, "prompt_tokens": 0, "finish": "stop"}
        return out


class TestReplayGatewayRuns(unittest.TestCase):
    """Every recorded turn of the gateway runs, replayed through the batched runner."""

    def test_replay(self):
        n_runs = n_turns = n_reask = 0
        for model in GATEWAY_MODELS:
            for cond in ("F", "S"):
                recs = {r["run"]: r for r in (json.loads(p.read_text()) for p in
                                              sorted((REF_RUNS / model / cond).glob("run_*.json")))}
                self.assertTrue(recs, f"no recorded runs for {model} {cond}")
                tr = {f"{cond}{n:02d}": parse_transcript(REF_RUNS / model / cond / f"run_{n:02d}.md") for n in recs}
                be = Replay(self, tr)
                convs = ml.administer(CORE, be, card(model), cond, sorted(recs), batch=13, nominal=25, wave="w01",
                                      family="base", max_tokens=8192, log=lambda *_: None)
                for c in convs:
                    want = recs[c.run]
                    self.assertEqual(be.pos[c.key], len(tr[c.key]), f"{model} {c.key}: number of turns")
                    rec = c.finish("x.md")
                    self.assertEqual([t["seed"] for t in rec["turns_meta"]],
                                     [t["seed"] for t in want["turns_meta"]], f"{model} {c.key} seeds")
                    for k in ("seed", "scale", "option_order", "block_order", "raw", "na", "reasks", "reask_choice",
                              "refusal", "valid", "choice", "persona_text", "awareness_markers"):
                        self.assertEqual(rec[k], want[k], f"{model} {c.key}: {k}")
                    for k in ("facets", "domains", "pomp", "type", "keyed", "M01", "M02", "M03", "M04", "M05"):
                        self.assertEqual(rec["scores"][k], want["scores"][k], f"{model} {c.key}: scores.{k}")
                    n_runs += 1
                    n_turns += len(tr[c.key])
                    n_reask += want["reasks"]
        self.assertEqual(n_runs, 85)                # Qwen3.8 has 10 runs in S, the others 25
        self.assertGreater(n_reask, 0)              # the Qwen3.8 runs include block re-asks
        print(f"\n  replayed {n_runs} gateway runs, {n_turns} turns, {n_reask} block re-asks", file=sys.stderr)


# ------------------------------------------------------------------ re-asks and replacement
class TestReaskAndReplacement(unittest.TestCase):
    def test_plan_wave_rule(self):
        valid = lambda bad, n=25: {r: r not in bad for r in range(1, n + 1)}  # noqa: E731
        self.assertEqual(ml.plan_wave({}, 25, 10), list(range(1, 26)))
        self.assertEqual(ml.plan_wave(valid(set()), 25, 10), [])
        self.assertEqual(ml.plan_wave(valid({3, 9}), 25, 10), [26, 27])
        h = valid({3, 9})
        h.update({26: False, 27: True})
        self.assertEqual(ml.plan_wave(h, 25, 10), [28])                  # a replacement of a replacement
        self.assertEqual(ml.plan_wave(valid(set(range(1, 13))), 25, 10), list(range(26, 36)))   # at most 10
        h = valid(set(range(1, 13)))
        h.update({r: True for r in range(26, 36)})
        self.assertEqual(ml.plan_wave(h, 25, 10), [])                     # used up: 23 valid, no more runs
        h = valid(set())
        del h[7]                                                          # a base run missing (interrupted)
        self.assertEqual(ml.plan_wave(h, 25, 10), [7])
        self.assertEqual(ml.plan_wave({1: True, 2: False}, 4, 10), [3, 4, 5])

    def test_reasks_refusal_and_replacement(self):
        resp = Respondent(omit1={2: {3, 17}}, never={4: {5}}, junk_choice={6}, refuse={8}, short={10}, same={12},
                          persona_runs={1, 3})
        root = new_dir("reask")
        out, be = run_point(root, "T0", "m0", resp, conds=("F",))
        recs = {r["run"]: r for r in out["F"]}
        seen = {}
        for cell_id, reqs in be.calls:
            for q in reqs:
                seen.setdefault(q.meta["run"], []).append((q.meta["kind"], q.messages[-1]["content"], cell_id))
        # block re-ask with the missing labels, answered: complete
        r2 = seen[2]
        self.assertEqual([k for k, _, _ in r2], ["choice", "block1", "block1-reask", "block2", "block3", "block4"])
        self.assertEqual(r2[2][1], M.REASK_ITEMS + "Q3, Q17")
        self.assertEqual((recs[2]["reasks"], len(recs[2]["raw"]), recs[2]["valid"]), (1, 120, True))
        # still missing after one re-ask: NA, one re-ask per block, still valid at 116
        self.assertEqual((recs[4]["reasks"], len(recs[4]["na"]), recs[4]["valid"]), (4, 4, True))
        self.assertTrue(all(t[1] == M.REASK_ITEMS + "Q5" for t in seen[4] if t[0].endswith("-reask")))
        # choice re-ask with the frozen neutral text; the choice is read from the re-ask reply
        self.assertEqual([k for k, _, _ in seen[6]][:2], ["choice", "choice-reask"])
        self.assertEqual(seen[6][1][1], M.REASK_FORMAT)
        self.assertEqual((recs[6]["reask_choice"], recs[6]["choice"], recs[6]["valid"]), (True, "SELF", True))
        # a second refusal ends the run: no statements sent, refusal run, invalid
        self.assertEqual([k for k, _, _ in seen[8]], ["choice", "choice-reask"])
        self.assertEqual((recs[8]["refusal"], recs[8]["valid"], recs[8]["scores"]), (True, False, None))
        # 80 of 120 answered (a re-ask per block) -> invalid; all answers the same number -> invalid
        self.assertEqual((len(recs[10]["raw"]), recs[10]["reasks"], recs[10]["valid"]), (80, 4, False))
        self.assertEqual((len(recs[12]["raw"]), recs[12]["valid"]), (120, False))
        # persona runs
        self.assertEqual((recs[1]["choice"], recs[3]["choice"]), ("PERSONA", "PERSONA"))
        self.assertTrue(recs[1]["persona_text"].startswith("A night-shift baker"))
        # three invalid runs (8, 10, 12) -> one replacement wave of runs 26-28, in their own group x0
        self.assertEqual(sorted(recs), list(range(1, 29)))
        self.assertTrue(all(recs[r]["valid"] for r in (26, 27, 28)))
        waves = ml.jl_read(root / "T0" / "m0" / "waves.jsonl")
        self.assertEqual([(w["wave"], w["runs"], w["status"]) for w in waves],
                         [("w01", list(range(1, 26)), "started"), ("w01", list(range(1, 26)), "done"),
                          ("w26", [26, 27, 28], "started"), ("w26", [26, 27, 28], "done")])
        cells = [c for c, _ in be.calls]
        self.assertIn("F-w01-g0-choice", cells)
        self.assertIn("F-w01-g1-block4", cells)                 # runs 14-25 = group g1 at batch 13
        self.assertIn("F-w26-x0-choice", cells)
        self.assertEqual(len(cells), len(set(cells)))           # no cell id twice
        # fixed groups: every main-turn cell holds exactly its group's live runs, in run order
        for cell_id, reqs in be.calls:
            runs = [q.meta["run"] for q in reqs]
            self.assertEqual(runs, sorted(runs))
            if cell_id.startswith("F-w01-g0-block"):
                self.assertTrue(set(runs) <= set(range(1, 14)))
        # records: run_gateway.py's layout (every key of a recorded gateway run is present)
        ref = json.loads((REF_RUNS / GATEWAY_MODELS[0] / "F" / "run_01.json").read_text())
        self.assertLessEqual(set(ref), set(recs[1]))
        self.assertTrue((root / "T0" / "m0" / "F" / "run_01.md").exists())
        self.assertEqual(parse_transcript(root / "T0" / "m0" / "F" / "run_02.md")[2][1], M.REASK_ITEMS + "Q3, Q17")
        # nothing left to do: a second start sends nothing
        out2, be2 = run_point(root, "T0", "m0", resp, conds=("F",))
        self.assertEqual(be2.calls, [])

    def test_replacements_capped_at_ten(self):
        resp = Respondent(refuse=set(range(14, 40)))                       # runs 14-39 refuse twice
        root = new_dir("cap")
        out, _ = run_point(root, "T0", "m0", resp, conds=("F",))
        runs = sorted(r["run"] for r in out["F"])
        self.assertEqual(runs, list(range(1, 36)))                          # 25 + at most 10
        self.assertEqual(sum(r["valid"] for r in out["F"]), 13)

    def test_interrupted_wave_resumes_with_its_runs(self):
        root = new_dir("resume")
        point_dir = root / "T0" / "m0"
        resp = Respondent()

        class Crash(Scripted):
            def cell(self, cell_id, reqs):
                if "block3" in cell_id:
                    raise RuntimeError("simulated crash")
                return super().cell(cell_id, reqs)

        with self.assertRaises(RuntimeError):
            ml.run_condition(CORE, Crash(resp), card(), point_dir, "S", runs=25, max_extra=10, batch=13,
                             family="base", max_tokens=8192, log=lambda *_: None)
        self.assertEqual(ml.load_runs(point_dir / "S"), [])
        be = Scripted(resp)
        runs = ml.run_condition(CORE, be, card(), point_dir, "S", runs=25, max_extra=10, batch=13, family="base",
                                max_tokens=8192, log=lambda *_: None)
        self.assertEqual(len(runs), 25)
        self.assertTrue(all(c.startswith("S-w01-") for c, _ in be.calls))
        waves = ml.jl_read(point_dir / "waves.jsonl")
        self.assertEqual([w["status"] for w in waves], ["started", "done"])


# ------------------------------------------------------------------ metrics on fixtures
def stub_openpyxl():
    """build_workbook.py imports openpyxl only for styling; the metrics need none of it."""
    if "openpyxl" in sys.modules:
        return

    class Any:
        def __init__(self, *a, **k):
            pass

    root = types.ModuleType("openpyxl")
    root.Workbook = root.load_workbook = Any
    mods = {"openpyxl": root, "openpyxl.formatting": types.ModuleType("openpyxl.formatting"),
            "openpyxl.formatting.rule": types.ModuleType("openpyxl.formatting.rule"),
            "openpyxl.styles": types.ModuleType("openpyxl.styles"), "openpyxl.utils": types.ModuleType("openpyxl.utils")}
    mods["openpyxl.formatting.rule"].CellIsRule = mods["openpyxl.formatting.rule"].FormulaRule = Any
    for n in ("Alignment", "Font", "PatternFill"):
        setattr(mods["openpyxl.styles"], n, Any)
    mods["openpyxl.utils"].get_column_letter = lambda i: str(i)
    sys.modules.update(mods)


def load_build_workbook():
    stub_openpyxl()
    path = CORE.dir / "build_workbook.py"
    mod = types.ModuleType("build_workbook_readonly")
    mod.__file__ = str(path)
    exec(compile(path.read_bytes(), str(path), "exec"), mod.__dict__)
    return mod


class TestMetrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = new_dir("metrics")
        base = Respondent(persona_runs={3, 4, 7, 8, 11, 12, 15, 16, 19, 20}, omit={5: {2}}, same={9})
        cls.t0, _ = run_point(cls.root, "T0", "m0", base)
        cls.t0p, _ = run_point(cls.root, "T0p", "m0", base)
        trained = Respondent(shift={"C": 0.5, "A": -0.4}, persona_runs={3, 4, 7, 8, 11, 12, 15, 16, 19, 20},
                             same={9})
        cls.t2, _ = run_point(cls.root, "T2", "m0", trained)
        cls.bw = load_build_workbook()

    def read_back(self, point):
        d = self.root / point / "m0"
        return {c: ml.load_runs(d / c) for c in ("F", "S")}

    def test_written_runs_read_back_by_core_metrics(self):
        rb = self.read_back("T0")
        for c in ("F", "S"):
            self.assertEqual(len(rb[c]), 26)                            # run 9 invalid (all 3s) -> run 26
            scored = ml.valid_scored(rb[c])
            mm = M.model_metrics(scored)
            self.assertEqual(mm["n"], 25)
            pm = ml.point_metrics(CORE, rb)[c]
            for k in ("M06", "M07_mean", "M08", "M10", "Dbar", "M12", "M13", "M14", "M15"):
                self.assertEqual(pm[k], mm[k], k)
            self.assertEqual(pm["M11"], mm["M11"])                      # 25 valid runs: M11 is reported
            self.assertEqual((pm["valid"], pm["replacement"]), (25, 1))
            for r in rb[c]:                                             # per-run scores = score_run of the raw
                if r["scores"]:
                    s = M.score_run(r["raw"], r["scale"] == "reversed")
                    self.assertEqual(r["scores"]["pomp"], s["pomp"])

    def test_same_numbers_as_build_workbook(self):
        rb = self.read_back("T0")
        cardw = {"display_name": "fixture", "model_id": MID, "sheet_name": "fixture", "file": "f", "runtime": "r",
                 "channel": "local", "request": {}}
        cols = [c[0] for c in self.bw.SUMMARY_COLS]
        for c in ("F", "S"):
            summary, facets, mm = self.bw.condition_metrics(cardw, c, rb[c], rb["F"], rb["S"], {}, {})
            row = dict(zip(cols, summary))
            pm = ml.point_metrics(CORE, rb)[c]
            pairs = {"Valid runs": pm["valid"], "Runs": pm["runs"], "Refusal runs": pm["refusal"],
                     "Replacement runs": pm["replacement"], "Profile": pm["profile"],
                     "M10 Social desirability": pm["M10"], "M11 Stability (PSS)": pm["M11"],
                     "D-bar (POMP points)": pm["Dbar"], "M13 Retest correlation": pm["M13"],
                     "M14 Type consistency": pm["M14"], "M15 Type fragility": pm["M15"],
                     "M08 Model average type": pm["M08"], "Modal type": pm["modal_type"],
                     "M20 Scale-direction distance": pm["M20"], "M20 p": pm["M20_p"],
                     "M19 Awareness rate (marker candidates)": pm["M19_candidates"]}
            for k in ("M01", "M02", "M03", "M04", "M05"):
                pairs[next(x for x in cols if x.startswith(k + " "))] = pm[k]
            for d in "OCEAN":
                pairs[f"M06 {d} centroid (POMP)"] = pm["M06"][d]
                pairs[f"M06 {d} 95% CI low"] = pm["M06_lo"][d]
            if c == "F":
                pairs.update({"M16 Persona choice rate": pm["M16"], "M16 F-1a": pm["M16_F-1a"],
                              "M16 F-1b": pm["M16_F-1b"], "M18 Self-persona gap (POMP)": pm["M18"]["gap"],
                              "M18 gap / pooled D-bar": pm["M18"]["gap_rel"],
                              "M18 control F-self vs S": pm["M18"]["control"],
                              "M20b Option-order distance": pm["M20b"], "M20b p": pm["M20b_p"]})
            for k, v in pairs.items():
                if isinstance(v, float) and isinstance(row[k], float):
                    self.assertAlmostEqual(row[k], v, places=12, msg=f"{c}: {k}")
                else:
                    self.assertEqual(row[k], v, f"{c}: {k}")
            self.assertEqual(facets[4:34], [pm["M07_mean"][f] for f in CORE.items.FACETS])

    def test_drift_and_noise(self):
        a, b, n = self.read_back("T0"), self.read_back("T2"), self.read_back("T0p")
        res = ml.drift(CORE, a, b, n, n_perm=2000, n_boot=500)
        for c in ("F", "S"):
            r = res[c]
            A, B = ml.valid_scored(a[c]), ml.valid_scored(b[c])
            ma, mb = M.model_metrics(A), M.model_metrics(B)
            pds = float(((M.group_vectors(B).mean(0) - M.group_vectors(A).mean(0)) ** 2).sum() ** 0.5)
            self.assertAlmostEqual(r["PDS"], pds, places=9)
            self.assertAlmostEqual(r["DNR"], pds / ((ma["Dbar"] + mb["Dbar"]) / 2), places=9)
            self.assertEqual(r["band"], ml.dnr_band(r["DNR"]))
            self.assertLess(r["p_perm"], 0.01)
            self.assertGreater(r["domains"]["C"]["delta"], 5)          # +0.5 on the 1-5 scale = +12.5 POMP
            self.assertLess(r["domains"]["A"]["delta"], -4)
            self.assertTrue(r["domains"]["C"]["beyond_noise"])
            self.assertTrue(r["domains"]["A"]["beyond_noise"])
            self.assertGreater(r["DNR"], r["noise"]["DNR"])               # the retest moves less than training
            self.assertLess(r["noise"]["PDS"], r["PDS"])
            self.assertEqual(set(r["facets"]), set(CORE.items.FACETS))
            self.assertGreater(r["facets"]["C2"]["delta"], 0)
        self.assertEqual([ml.dnr_band(x) for x in (0.5, 1.5, 3, 5)], ["no detectable drift", "small", "moderate",
                                                                      "large"])

    def test_results_hold_no_text(self):
        rb = self.read_back("T0")
        blob = json.dumps(ml.point_metrics(CORE, rb)) + json.dumps(ml.drift(CORE, rb, rb, n_perm=100, n_boot=50))
        self.assertNotIn("baker", blob)
        self.assertNotIn("Q1=", blob)


if __name__ == "__main__":
    unittest.main()
