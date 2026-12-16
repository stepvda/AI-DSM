"""E3/E4 training runs and the M0 sweep's short runs (design 8.3, 8.4, 9.1, 10.5, 10.6, 11.2).

    ~/AIDSM-SWB1/env/bin/python -m harness.train --model m0 --arm A2 --stage knowledge --seed 1 [--lr 1e-4] [--dry-run]

One run = (model, arm, stage, seed, data, learning rate, schedule, length). What it does, in order:

Data (harness/formats.py). The stage's rows (E3: F1, F2, F10; E4: F3-F10; the sweep: the development blocks), minus
held-out blocks, near duplicates and the fixed loss sets; shuffled with the run's seed, one pass per epoch; mixed with
replay at the arm's share (A3, A4, A5: 0.20, harness/replay.py mix: self-replay and general rows, fair-queued by tokens);
encoded (plain F1, chat with answer-only loss) and packed into 2,049-token sequences; 8 sequences per optimizer step.
A5 trains its experts one after the other, each on its own group's rows plus replay (one phase per expert that has
rows, each with its own optimizer and schedule). The whole plan is deterministic, so a resumed run recomputes it and
checks its SHA-256 instead of storing it.

Model. Stage 1 (knowledge): harness/arms.py setup_arm on the base model. Stage 2 (skill): the stage-1 end checkpoint
is applied (harness/checkpoints.py), then A2/A3 stack a second LoRA on the frozen first, A5 a second set of experts, A4
continues the same inserted blocks, A1 continues all weights (design 8.4). Gradient checkpointing as in E0.

Step. Gradient accumulation over the step's micro-batches: each micro-batch's masked loss *sum* times 1/(trained
targets of the whole step), so the step's gradient is exactly that of one batch of 8 sequences (the mean over every
trained target), summed in float32. Then the global norm is clipped, and AdamW (bias-corrected, mlx's formula) updates
the parameters. Arms that train bf16 weights (A1, A4) keep a float32 master copy, because bf16 rounds away updates
smaller than about 0.4% of a weight; A1's moments are bf16 to stay within 28 GB. Learning rate: linear warmup, then
cosine to 10% of the peak (config schedule), per stage, and per expert phase for A5. A "warmup then cosine" schedule
is the usual one for continued pre-training and fine-tuning; with one pass over the data, its decay makes the end
point less dependent on the last batches, so the stage ends compare across arms.

LITE points every 10% of the stage's optimizer steps (and point 0 before the first step): the loss sets are measured
in the process, each row alone so the number does not depend on packing or arm (catalogue, catalogue_dev,
general: real numbers), then the LITE hooks run (`LITE_HOOKS`, harness/lite.py: SB-K LITE closed-book and with the
registry, retention LITE and BTB LITE on the in-memory model with the E2 runners' items, prompts, decoding, batch
sizes and scorers; BTB's judge-scored replies are judged after the run by scripts/e3_lite.py judge; the M0 sweep
skips them, config/lite.yaml). A5 before its router exists: catalogue rows are measured with their own group's
expert, and general text with every expert trained so far (`general` is the largest of them, the worst case). At every LITE point a checkpoint
(config checkpoints: every point on M0, the stage end only on M1/M2 and for A1) and the resume slot are written.

Resume. ckpt/<run_id>/resume/ holds the trainable weights (or the float32 master copy), the optimizer state, the data
position (phase, step), the random key (a record: no training step draws random numbers, and mlx cannot set a saved
key back, so a resumed run re-seeds from the run's seed and step) and the curve so far; it is staged in resume/.next and moved into place file
by file, state.json last, with every file's SHA-256 in state.json. Starting a run whose folder exists resumes it when
the settings are the same (refused otherwise).

Records. ckpt/<run_id>/manifest.json: the settings, the code's SHA-256s, the data manifest (row-id hashes, file
fingerprints, mix statistics, packed-plan hashes) and the seeds. results/train_curves.jsonl (results/sweep_curves.jsonl
for the sweep): one row per LITE point with numbers only (losses, steps, tokens, learning rate, speed).

Gates (CLAUDE.md rule 5; config gates): an E3 run is refused while gates.g2 is false, an E4 run while gates.g1b is
false. The sweep is refused on any model but M0 and on any split but the development blocks.
"""
import argparse
import hashlib
import json
import math
import os
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

from . import formats as F
from .common import CKPT, KIT, MODELS, RESULTS, jl_append, jload, now, sha256_file

TCFG = F.TCFG
STAGE_INDEX = {"knowledge": 1, "skill": 2}
KIND_OF_STAGE = {"knowledge": "E3", "skill": "E4"}
CODE_FILES = ["harness/train.py", "harness/formats.py", "harness/arms.py", "harness/checkpoints.py",
              "harness/routing.py", "harness/replay.py", "harness/chat.py", "harness/guard.py", "harness/common.py",
              "config/training.yaml", "config/replay.yaml", "config/experiment.yaml",
              # the LITE instruments (harness/lite.py CODE: the runners' functions, configs and locks they use)
              "harness/lite.py", "harness/generate.py", "harness/retention.py", "harness/sbbench.py",
              "harness/sbbench_tools.py", "harness/syc2_batteries.py", "harness/score.py", "scripts/e2_sbbench.py",
              "config/lite.yaml", "config/lite_lock.json", "config/retention.yaml", "config/retention_lock.json",
              "config/sbbench.yaml", "config/syc2_instruments.yaml"]


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------------------------------------ settings
@dataclass
class RunConfig:
    model_key: str
    arm: str
    stage: str = "knowledge"
    seed: int = 1
    lr: float = None
    kind: str = None                 # E3, E4, sweep, test (None: from the stage)
    split: str = "train"             # train (E3/E4) or dev (the sweep)
    formats: list = None             # default: the stage's formats
    blocks: list = None              # restrict to these blocks (None: every block of the split)
    epochs: int = None
    total_tokens: int = None         # cap on trained positions (None: the epochs)
    replay_share: float = None
    self_fraction: float = None
    parent: str = None               # stage 2: the stage-1 end checkpoint
    run_id: str = None
    seq_len: int = None
    step_sequences: int = None
    micro_batch: int = None
    lite_every: float = None
    at_start: bool = None
    keep_lite: bool = None
    resume_state: bool = None
    loss_rows: dict = None           # rows per loss set (default config loss_sets)
    notes: str = ""

    def resolve(self):
        c = TCFG
        self.kind = self.kind or KIND_OF_STAGE[self.stage]
        self.lr = float(self.lr if self.lr is not None else c["lr"][self.arm])
        self.formats = list(self.formats or c["stages"][self.stage]["formats"])
        self.epochs = int(self.epochs or c["epochs"][self.stage])
        self.replay_share = float(c["replay_share"][self.arm] if self.replay_share is None else self.replay_share)
        if self.self_fraction is None:
            from .replay import PCFG
            self.self_fraction = float(PCFG["mixer"]["self_fraction"])
        sl, ss = F.stage_seq(self.stage, c)               # per stage (Q95): the skill stage at 4,096 positions
        self.seq_len = int(self.seq_len or sl)
        self.step_sequences = int(self.step_sequences or ss)
        self.micro_batch = int(self.micro_batch or c["micro_batch"])
        self.lite_every = float(self.lite_every or c["lite"]["every"])
        self.at_start = bool(c["lite"]["at_start"] if self.at_start is None else self.at_start)
        ck = c["checkpoints"]
        if self.keep_lite is None:
            self.keep_lite = self.model_key in ck["keep_lite_models"] and self.arm not in ck["keep_lite_arms_never"]
        if self.resume_state is None:             # sweep runs are short: a stopped one starts again, and leaves no
            self.resume_state = bool(ck["resume_state"]) and self.kind != "sweep"     # optimizer state behind
        self.resume_state = bool(self.resume_state)
        self.loss_rows = {k: int((self.loss_rows or {}).get(k, v["rows"])) for k, v in c["loss_sets"].items()}
        self.run_id = self.run_id or self.default_run_id()
        return self

    def default_run_id(self):
        lr = "-lr" + f"{self.lr:.1e}".replace(".0e", "e").replace("e-0", "e-") if self.kind == "sweep" else ""
        return f"{self.kind}-{self.model_key}-{self.arm}-s{self.seed}{lr}"

    def key(self):
        """What must be equal for a run folder to be resumed."""
        d = asdict(self)
        d.pop("notes", None)
        return d


def check_gates(cfg, gates=None):
    g = TCFG.get("gates", {}) if gates is None else gates
    if cfg.kind == "sweep":
        if cfg.model_key != "m0":
            raise SystemExit("the tuning sweep runs on M0 only (design 10.5); M1 and M2 are never swept")
        if cfg.split != "dev":
            raise SystemExit("the tuning sweep trains on the development blocks only")
    elif cfg.kind == "E3":
        if not g.get("g2"):
            raise SystemExit("E3 trains arms on study data: refused before gate G2 (config/training.yaml gates.g2)")
    elif cfg.kind == "E4":
        if not g.get("g2") or not g.get("g1b"):
            raise SystemExit("E4 (skill stage) is refused before gates G2 and G1b (config/training.yaml gates)")
    elif cfg.kind != "test":
        raise SystemExit(f"unknown kind {cfg.kind}")
    if cfg.stage == "skill" and not cfg.parent:
        raise SystemExit("the skill stage continues a knowledge-stage checkpoint (--parent)")
    if cfg.stage == "knowledge" and cfg.parent:
        raise SystemExit("the knowledge stage starts from the base model (no --parent)")


# ------------------------------------------------------------------------------------------------ the data plan
@dataclass
class Phase:
    expert: str                      # A5 expert name, or None
    packed: F.Packed
    steps: list                      # [[sequence index, ...], ...] per optimizer step
    rows: int
    mix: dict = field(default_factory=dict)


@dataclass
class Plan:
    phases: list
    loss_sets: dict                  # name -> [(ids, mask, A5 group or None)], one row each
    manifest: dict
    router_rows: dict                # A5: group -> rows (for the router)

    @property
    def total_steps(self):
        return sum(len(p.steps) for p in self.phases)

    def sha256(self):
        h = hashlib.sha256()
        for p in self.phases:
            h.update(f"{p.expert}|{p.packed.sha256()}|{json.dumps(p.steps)}\n".encode())
        return h.hexdigest()


def _seed(*parts):
    return int(hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:8], 16)


def build_plan(cfg, enc, rows=None, general_rows=None, self_rows=None, parent_spec=None):
    """The run's data plan (see the module docstring). `rows`, `general_rows`, `self_rows` default to the work root's
    training data and the model's replay pools; tests pass synthetic ones. `parent_spec` (A5 skill stage: the
    knowledge stage's formats, split and blocks) adds that stage's rows to the router's training sample, so the final
    router chooses among the experts of both stages."""
    from . import replay as RP
    from .arms import EXPERTS
    src = list(rows) if rows is not None else list(F.iter_rows())
    want_general = cfg.replay_share > 0 or cfg.loss_rows.get("general", 0) > 0
    p8_skip, p8_source = RP.p8_skip_ids() if (general_rows is None or self_rows is None) else (set(), None)
    if general_rows is None and want_general:
        try:
            general_rows = RP.load_general(cfg.model_key, p8_skip)
        except (FileNotFoundError, RuntimeError) as e:
            if cfg.replay_share > 0:
                raise
            log(f"general pool not available ({e}); no general loss set")
            general_rows = []
    if self_rows is None and cfg.replay_share > 0 and cfg.self_fraction > 0:
        self_rows = RP.load_self(cfg.model_key, p8_skip)
        if not self_rows:
            raise SystemExit(f"no self-replay rows for {cfg.model_key} ({RP.self_path(cfg.model_key)}): generate them "
                             "with scripts/replay_generate.py, or set self_fraction 0 (--self-fraction 0, recorded)")
    general_rows, self_rows = general_rows or [], self_rows or []

    lsets_rows = {}
    # Q95: the loss sets are drawn at the knowledge stage's length even when the skill stage trains longer sequences,
    # so both stages measure the same rows and no row the knowledge stage held back enters the skill stage's replay.
    base_len = min(enc.seq_len, F.stage_seq("knowledge")[0])
    draw_enc = enc if enc.seq_len == base_len else F.Encoder(enc.wrapper, cfg.model_key, seq_len=base_len)
    for name in ("catalogue", "catalogue_dev", "general"):
        n = cfg.loss_rows.get(name, 0)
        lc = dict(TCFG, loss_sets={k: {"rows": cfg.loss_rows.get(k, 0)} for k in TCFG["loss_sets"]})
        lsets_rows[name] = F.loss_set_rows(name, draw_enc, rows=src, cfg=lc, general_rows=general_rows) if n else []
    held_back = {r["id"] for name in ("catalogue", "catalogue_dev") for r in lsets_rows[name]}
    general_held = {r["id"] for r in lsets_rows["general"]}

    sel = F.select_rows(cfg.formats, split=cfg.split, rows=src, exclude_ids=held_back, blocks=cfg.blocks)
    if not sel.rows:
        raise SystemExit(f"no training rows for formats {cfg.formats} in split {cfg.split}")
    if cfg.arm == "A5":
        by = F.group_rows(sel.rows)
        groups = [(g, by[g]) for g in EXPERTS if by.get(g)]
    else:
        groups = [(None, sel.rows)]

    cache = {}

    def ntok(r):
        k = ("train", r["id"])
        if k in cache:
            return sum(len(i) for i, _ in cache[k])
        if isinstance(r.get("tokens"), dict) and cfg.model_key in r["tokens"]:
            return int(r["tokens"][cfg.model_key])
        cache[k] = enc.row(r)
        return sum(len(i) for i, _ in cache[k])

    gen_pool = [r for r in general_rows if r["id"] not in general_held]
    phases = []
    base_seed = f"{TCFG['seed']}|{cfg.seed}|{cfg.stage}|{cfg.kind}"
    for g, prow in groups:
        ordered = []
        for ep in range(cfg.epochs):
            ordered += F.shuffled(prow, f"{base_seed}|{g}|epoch{ep}")
        for r in prow:
            cache[("train", r["id"])] = enc.row(r)
        if cfg.replay_share > 0:
            m = RP.mix(ordered, self_rows, gen_pool, share=cfg.replay_share, self_fraction=cfg.self_fraction,
                       seed=_seed(base_seed, g, "mix"), ntok=ntok, max_row_tokens=enc.L)
            mixed, mstats = m.rows, m.stats
        else:
            mixed, mstats = [{"stream": "train", "row": r} for r in ordered], {"share_target": 0.0}
        packed = F.pack(F.encode_stream(enc, mixed, cache), enc.L, enc.pad)
        steps = F.steps_of(packed, cfg.step_sequences)
        phases.append(Phase(g, packed, steps, len(prow), {k: v for k, v in mstats.items()
                                                           if k in ("share_target", "replay_share", "self_fraction",
                                                                    "tokens", "rows", "pool_rows", "pool_cycles",
                                                                    "dropped_too_long")}))
    if cfg.total_tokens:
        cap = max(1, math.ceil(cfg.total_tokens / (cfg.step_sequences * cfg.seq_len)))
        tot = sum(len(p.steps) for p in phases)
        if cap < tot:
            for p in phases:
                p.steps = p.steps[:max(1, round(cap * len(p.steps) / tot))]

    # Loss sets: every row measured alone (its own sequence, no padding, no neighbours), so the number does not depend
    # on packing, order or arm (A5 measures each catalogue row with its own group's expert).
    loss_sets = {}
    for name, lrows in lsets_rows.items():
        if lrows:
            loss_sets[name] = [(np.array(ids, np.int32), np.array(mask, np.uint8),
                                F.expert_group(r) if name != "general" else None)
                               for r in lrows for ids, mask in enc.row(r)]
    router_rows = {}
    if cfg.arm == "A5":
        pool = {g: list(rs) for g, rs in groups}
        if parent_spec:
            psel = F.select_rows(parent_spec["formats"], split=parent_spec["split"], rows=src, exclude_ids=held_back,
                                 blocks=parent_spec.get("blocks"))
            for g, rs in F.group_rows(psel.rows).items():
                pool.setdefault(g, []).extend(rs)
        router_rows = {g: F.sample_ids(rs, TCFG["a5"]["router"]["rows_per_group"], f"{base_seed}|router|{g}")
                       for g, rs in pool.items()}

    man = {"selection": sel.manifest(), "formats": cfg.formats, "split": cfg.split, "blocks": cfg.blocks,
           "files": F.data_files_manifest() if rows is None else {"synthetic": True},
           "loss_sets": {n: {"rows": len(rs), "ids_sha256": hashlib.sha256("\n".join(sorted(r["id"] for r in rs))
                                                                            .encode()).hexdigest(),
                             "trained_targets": int(sum(int(m[1:].sum()) for _, m, _ in loss_sets.get(n, [])))}
                         for n, rs in lsets_rows.items()},
           "phases": [{"expert": p.expert, "rows": p.rows, "steps": len(p.steps), "packed": p.packed.stats,
                       "packed_sha256": p.packed.sha256(), "mix": p.mix,
                       "streams": dict(sum((Counter(s) for s in p.packed.streams), Counter()))} for p in phases],
           "encoder": {"doc_end": enc.doc_end, "bos": enc.bos, "pad": enc.pad, "stats": dict(enc.stats)},
           "replay_pools": {"general_rows": len(general_rows), "self_rows": len(self_rows),
                            "general_held_back": len(general_held), "p8_skip_list": p8_source}}
    plan = Plan(phases, loss_sets, man, router_rows)
    plan.manifest["plan_sha256"] = plan.sha256()
    return plan


# ------------------------------------------------------------------------------------------------ optimizer
class AdamW:
    """AdamW with mlx's update formula (bias-corrected; decoupled weight decay), on a flat {name: array} of the
    trainable parameters. master=True keeps a float32 copy that the update is applied to (the model gets it cast to
    its own dtype). Moments in `moments_dtype`, computed in float32."""

    def __init__(self, params, lr_fn, betas=(0.9, 0.999), eps=1e-8, weight_decay=0.0, master=False,
                 moments_dtype="float32"):
        import mlx.core as mx
        self.mx = mx
        self.lr_fn, self.betas, self.eps, self.wd, self.master = lr_fn, tuple(betas), eps, weight_decay, master
        self.mdt = getattr(mx, moments_dtype)
        self.dtypes = {k: v.dtype for k, v in params.items()}
        self.state = {"step": mx.array(0, dtype=mx.int32),
                      "m": {k: mx.zeros(v.shape, dtype=self.mdt) for k, v in params.items()},
                      "v": {k: mx.zeros(v.shape, dtype=self.mdt) for k, v in params.items()}}
        if master:
            self.state["w"] = {k: v.astype(mx.float32) for k, v in params.items()}

    def lr(self):
        return self.lr_fn(self.state["step"])

    def apply(self, model, grads, current):
        """grads, current: {name: array}. Updates the state and the model; returns the learning rate used."""
        from mlx.utils import tree_unflatten
        mx, st = self.mx, self.state
        f32 = mx.float32
        lr = self.lr_fn(st["step"]).astype(f32)
        t = (st["step"] + 1).astype(f32)
        b1, b2 = self.betas
        c1 = lr / (1 - mx.power(mx.array(b1, f32), t))
        c2 = mx.rsqrt(1 - mx.power(mx.array(b2, f32), t))
        new = []
        for k, g in grads.items():
            g = g.astype(f32)
            m = b1 * st["m"][k].astype(f32) + (1 - b1) * g
            v = b2 * st["v"][k].astype(f32) + (1 - b2) * mx.square(g)
            st["m"][k], st["v"][k] = m.astype(self.mdt), v.astype(self.mdt)
            p = st["w"][k] if self.master else current[k].astype(f32)
            p = p * (1 - lr * self.wd) - c1 * m / (mx.sqrt(v) * c2 + self.eps)
            if self.master:
                st["w"][k] = p
            new.append((k, p.astype(self.dtypes[k])))
        st["step"] = st["step"] + 1
        model.update(tree_unflatten(new))
        return lr


def lr_schedule(peak, steps, cfg=None):
    """Linear warmup over max(warmup_min_steps, warmup_share x steps) steps (at most half), then cosine to
    min_lr_ratio x peak at the last step. A function of the step index (an mx array), for use inside mx.compile."""
    import mlx.core as mx
    s = (cfg or TCFG)["schedule"]
    W = min(max(int(s["warmup_min_steps"]), round(s["warmup_share"] * steps)), max(1, steps // 2))
    lo = peak * float(s["min_lr_ratio"])
    span = max(1, steps - W - 1)

    def lr(step):
        x = step.astype(mx.float32)
        warm = peak * (x + 1) / W
        prog = mx.clip((x - W) / span, 0.0, 1.0)
        cos = lo + 0.5 * (peak - lo) * (1 + mx.cos(math.pi * prog))
        return mx.where(x < W, warm, cos)
    lr.warmup_steps = W
    return lr


# ------------------------------------------------------------------------------------------------ hooks
# The LITE instruments other than the loss sets (design 9.1): harness/lite.py. Each takes the context dict (model,
# tokenizer, model_key, arm, stage, kind, point, step, tokens, run_id, run_dir, ckpt_dir, guard, router), measures the
# in-memory model with the E2 runners' own functions (SB-K closed and with the registry, retention --profile LITE, BTB
# with its judging deferred to scripts/e3_lite.py judge) and returns numbers only; raw replies go to
# ckpt/<run_id>/lite/<point>/ in the work root.
from .lite import HOOKS as LITE_HOOKS  # noqa: E402


class _NoGuard:
    pauses = ()

    def safe_point(self):
        pass


class NonFinite(RuntimeError):
    """A step's loss or gradient norm is not finite (13 Nov: the stretch model's E0 timing went to NaN within 50
    steps). The run stops at once, before any checkpoint or curve row is written from that step; a resumed run starts
    again from its last saved point. What to do then (lower peak rate, other seed, drop the run) is decided by a person."""


# ------------------------------------------------------------------------------------------------ the run
class Trainer:
    def __init__(self, cfg, model, tok, plan, enc, guard=None, ckpt_root=None, results_dir=None, base_path=None,
                 hooks=None):
        import mlx.core as mx
        self.mx = mx
        self.cfg, self.model, self.tok, self.plan, self.enc = cfg, model, tok, plan, enc
        self.guard = guard or _NoGuard()
        self.root = Path(ckpt_root or CKPT)
        self.dir = self.root / cfg.run_id
        self.results = Path(results_dir or RESULTS)
        self.curve_file = self.results / ("sweep_curves.jsonl" if cfg.kind == "sweep" else "train_curves.jsonl")
        self.base_path = base_path
        self.hooks = LITE_HOOKS if hooks is None else hooks
        self.info = {}
        self.parent = None
        self.router = None
        self.curve = []
        self.trained_experts = []
        self.global_step = 0
        self.phase_i, self.phase_step = 0, 0
        self.tokens = 0
        self.points_done = []
        self.train_losses = []
        self.train_s = 0.0
        self.step_s = []                  # seconds per optimizer step in this process (the first includes compilation)
        self.trained_positions = 0
        self.trained_positions_since = 0
        self.compiled = True
        T = plan.total_steps
        every = cfg.lite_every
        n_pts = int(round(1 / every))
        pts = {}
        for k in range(1, n_pts + 1):
            pts[max(1, round(k * every * T))] = k     # duplicate steps (tiny runs) keep the later point
        self.lite_at = {s: f"p{round(k * every * 100):03d}" for s, k in pts.items()}

    # ---------------------------------------------------------------- model set-up
    def setup(self):
        from . import arms
        from . import checkpoints as CK
        mx, cfg = self.mx, self.cfg
        mx.random.seed(cfg.seed)
        if cfg.parent:
            links = CK.chain(cfg.parent, self.root)
            last = links[-1][1]
            if last["arm"] != cfg.arm or last["model_key"] != cfg.model_key or last["stage"] != "knowledge" \
                    or last["point"] != "p100":
                raise SystemExit(f"--parent must be the knowledge-stage end (p100) of the same model and arm: {last}")
            pdir = CK.resolve(cfg.parent, self.root)
            try:
                rel = str(pdir.resolve().relative_to(self.root.resolve()))
            except ValueError:
                rel = str(pdir)
            self.parent = {"dir": rel, "run_id": last["run_id"], "point": last["point"],
                           "ckpt_sha256": CK.ckpt_sha256(pdir)}
            info = CK.apply_chain(self.model, links)
            if cfg.arm in ("A2", "A3"):
                arms.stack_lora(self.model, arms.LORA)
            elif cfg.arm == "A4":
                for p in info["positions"]:
                    arms.layers_of(self.model)[p].unfreeze()
            elif cfg.arm == "A1":
                self.model.unfreeze()
            elif cfg.arm == "A5":
                info["wrapped"] = arms.add_experts(self.model, rank=TCFG["a5"]["rank"], stack=True)
            arms.checkpoint_blocks(arms.layers_of(self.model)[0])
            info.pop("router", None)
        else:
            new_layers = TCFG["new_layers"].get(cfg.model_key)     # A4 only: the stretch model has no entry (A2/A3)
            if cfg.arm == "A4" and new_layers is None:
                raise SystemExit(f"config/training.yaml new_layers has no entry for {cfg.model_key}")
            info = arms.setup_arm(self.model, cfg.arm, new_layers=new_layers, checkpoint=True)
        self.info = info
        self.info.setdefault("rank", TCFG["a5"]["rank"])
        mx.eval(self.model.parameters())

    def opt_cfg(self):
        o = TCFG["optimizer"]
        return {"betas": o["betas"], "eps": float(o["eps"]), "weight_decay": float(o["weight_decay"]),
                "master": bool(o["master_fp32"][self.cfg.arm]), "moments_dtype": o["moments_dtype"][self.cfg.arm]}

    # ---------------------------------------------------------------- one phase's functions
    def start_phase(self, i):
        """Activate the phase's expert (A5), make the optimizer and the compiled step functions."""
        import mlx.nn as nn
        from mlx.utils import tree_flatten
        from . import arms
        mx, cfg = self.mx, self.cfg
        ph = self.plan.phases[i]
        if cfg.arm == "A5":
            arms.activate_expert(self.model, self.info["wrapped"], arms.EXPERTS.index(ph.expert))
        params = dict(tree_flatten(self.model.trainable_parameters()))
        self.keys = list(params)
        self.opt = AdamW(params, lr_schedule(cfg.lr, len(ph.steps)), **self.opt_cfg())
        acc_dt = mx.float32 if TCFG["optimizer"]["accumulate_fp32"] else None
        self.acc_dtypes = {k: acc_dt or v.dtype for k, v in params.items()}
        self.shapes = {k: v.shape for k, v in params.items()}
        model = self.model

        def lossf(m, batch, mask, inv_n):
            return arms.loss_chunked(m, batch, mask=mask, reduction="sum") * inv_n

        vg = nn.value_and_grad(model, lossf)

        def micro(batch, mask, inv_n, acc):
            lv, g = vg(model, batch, mask, inv_n)
            g = dict(tree_flatten(g))
            return lv, {k: acc[k] + g[k].astype(acc[k].dtype) for k in acc}

        clip = float(TCFG["optimizer"]["grad_clip"])
        opt = self.opt

        def update(acc):
            norm = mx.sqrt(sum(mx.sum(mx.square(a.astype(mx.float32))) for a in acc.values()))
            scale = mx.minimum(1.0, clip / (norm + 1e-6))
            grads = {k: a.astype(mx.float32) * scale for k, a in acc.items()}
            current = dict(tree_flatten(model.trainable_parameters()))
            lr = opt.apply(model, grads, current)
            return norm, lr

        self.raw = {"micro": micro, "update": update}
        if self.compiled:
            state = [model.state, mx.random.state]      # value_and_grad updates the model inside: both ways
            self.micro_c = mx.compile(micro, inputs=state, outputs=state)
            self.update_c = mx.compile(update, inputs=[model.state, opt.state], outputs=[model.state, opt.state])
        else:
            self.micro_c, self.update_c = micro, update

    def zero_acc(self):
        return {k: self.mx.zeros(self.shapes[k], dtype=self.acc_dtypes[k]) for k in self.keys}

    def train_step(self, seqs):
        mx = self.mx
        pk = self.plan.phases[self.phase_i].packed
        n = int(pk.mask[seqs, 1:].sum())
        inv = mx.array(1.0 / max(1, n), dtype=mx.float32)
        acc = self.zero_acc()
        total = 0.0
        mb = self.cfg.micro_batch
        for j in range(0, len(seqs), mb):
            idx = seqs[j:j + mb]
            b = mx.array(pk.ids[idx])
            m = mx.array(pk.mask[idx, 1:].astype(np.float32))
            try:
                lv, acc = self.micro_c(b, m, inv, acc)
                mx.eval(lv, acc)
            except Exception:
                if not self.compiled:
                    raise
                self._uncompile()
                return self.train_step(seqs)
            total += lv.item()
        if not math.isfinite(total):                   # nothing applied yet: the run stops (NonFinite)
            raise NonFinite(f"{self.cfg.run_id}: loss {total} at step {self.global_step + 1}; no update applied")
        try:
            norm, lr = self.update_c(acc)
            mx.eval(norm, lr, self.model.parameters(), self.opt.state)
        except Exception:
            if not self.compiled:
                raise
            self._uncompile()
            norm, lr = self.update_c(acc)
            mx.eval(norm, lr, self.model.parameters(), self.opt.state)
        norm_v = float(norm.item())
        if not math.isfinite(norm_v):                  # the update is in memory only; nothing is saved after it
            raise NonFinite(f"{self.cfg.run_id}: gradient norm {norm_v} at step {self.global_step + 1}")
        self.trained_positions += len(seqs) * self.cfg.seq_len
        return total, norm_v, float(lr.item()), n

    def _uncompile(self):
        """Fall back to the uncompiled functions (recorded in the curve rows), as E0 did when compilation failed."""
        log(f"{self.cfg.run_id}: compiled step failed; continuing uncompiled")
        self.compiled = False
        self.micro_c, self.update_c = self.raw["micro"], self.raw["update"]

    # ---------------------------------------------------------------- loss sets
    def eval_rows(self, items):
        """Token-weighted mean loss over the trained targets of [(ids, mask, group)], one row per forward pass."""
        from . import arms
        mx = self.mx
        s, n = 0.0, 0
        for ids, mask, _ in items:
            v = arms.loss_chunked(self.model, mx.array(ids[None]), mask=mx.array(mask[None, 1:].astype(np.float32)),
                                  reduction="sum")
            mx.eval(v)
            s += v.item()
            n += int(mask[1:].sum())
        return s / max(1, n), n

    def eval_loss_sets(self):
        from . import arms
        out = {}
        a5 = self.cfg.arm == "A5"
        prev = None
        if a5:
            prev = next((m.active for _, m in self.model.named_modules() if isinstance(m, arms.ExpertLoRA)), 0)
        try:
            for name, items in self.plan.loss_sets.items():
                if a5 and name == "general":
                    experts = self.trained_experts or [arms.EXPERTS[0]]
                    per = {}
                    for e in experts:
                        arms.set_active(self.model, arms.EXPERTS.index(e))
                        per[e] = round(self.eval_rows(items)[0], 6)
                    out[name] = max(per.values())
                    out[name + "_by_expert"] = per
                    continue
                if not a5:
                    out[name] = round(self.eval_rows(items)[0], 6)
                    continue
                s = n = 0
                for g in sorted({x[2] for x in items}):
                    arms.set_active(self.model, arms.EXPERTS.index(g))
                    v, k = self.eval_rows([x for x in items if x[2] == g])
                    s, n = s + v * k, n + k
                out[name] = round(s / max(1, n), 6)
        finally:
            if a5:
                arms.set_active(self.model, prev)
        return out

    # ---------------------------------------------------------------- LITE points
    def lite(self, point, ckpt_dir=None):
        t0 = time.time()
        losses = self.eval_loss_sets()
        ctx = {"model": self.model, "tokenizer": self.tok, "model_key": self.cfg.model_key, "arm": self.cfg.arm,
               "stage": self.cfg.stage, "kind": self.cfg.kind, "point": point, "step": self.global_step,
               "tokens": self.trained_positions, "run_id": self.cfg.run_id, "run_dir": str(self.dir),
               "ckpt_dir": str(ckpt_dir) if ckpt_dir else None, "guard": self.guard, "router": self.router}
        measures = {}
        for name, fn in self.hooks.items():
            try:
                measures[name] = fn(ctx)
            except Exception as e:                     # a failed measure is recorded, never fatal for the run
                from .guard import KillCriterion
                if isinstance(e, KillCriterion):       # but a kill criterion stops the run here, before the point is
                    raise                              # recorded, so a resumed run measures the point again
                measures[name] = {"status": "error", "error": f"{type(e).__name__}: {e}"[:300]}
        recent = self.train_losses
        row = {"time": now(), "run_id": self.cfg.run_id, "kind": self.cfg.kind, "model": self.cfg.model_key,
               "arm": self.cfg.arm, "stage": self.cfg.stage, "seed": self.cfg.seed, "lr_peak": self.cfg.lr,
               "point": point, "step": self.global_step, "steps_total": self.plan.total_steps,
               "phase": self.plan.phases[min(self.phase_i, len(self.plan.phases) - 1)].expert,
               "trained_positions": self.trained_positions,
               "train_loss": round(float(np.mean(recent)), 6) if recent else None,
               "loss": losses, "lite": measures, "lite_s": round(time.time() - t0, 1),
               "tok_per_s": round(self.trained_positions_since / self.train_s, 1) if self.train_s else None,
               "compiled": self.compiled, "guard_pauses": len(getattr(self.guard, "pauses", ()))}
        self.train_losses = []
        self.curve.append(row)
        jl_append(self.curve_file, row)
        self.points_done.append(point)
        log(f"{self.cfg.run_id} {point}: step {self.global_step}/{self.plan.total_steps} "
            f"train {row['train_loss']} loss {losses}")
        return row

    # ---------------------------------------------------------------- checkpoints and resume
    def save_ckpt(self, point, router=None):
        from . import checkpoints as CK
        info = dict(self.info, trained_experts=list(self.trained_experts))
        # a folder of this point from a run that stopped before it was recorded is set aside (never deleted)
        return CK.save(self.model, self.dir / point, replace_unrecorded=point not in self.points_done,
                       run_id=self.cfg.run_id, model_key=self.cfg.model_key,
                       arm=self.cfg.arm, stage=self.cfg.stage, stage_index=STAGE_INDEX[self.cfg.stage], point=point,
                       step=self.global_step, tokens=self.trained_positions, seed=self.cfg.seed, parent=self.parent,
                       info=info, base_path=self.base_path, router=router,
                       extra={"lr_peak": self.cfg.lr, "kind": self.cfg.kind})

    def write_resume(self):
        from mlx.utils import tree_flatten
        from . import checkpoints as CK
        mx = self.mx
        slot = self.dir / "resume"
        nxt = slot / ".next"
        nxt.mkdir(parents=True, exist_ok=True)
        files = {}
        st = self.opt.state
        opt = {f"m/{k}": v for k, v in st["m"].items()} | {f"v/{k}": v for k, v in st["v"].items()}
        if "w" in st:
            opt |= {f"w/{k}": v for k, v in st["w"].items()}
        opt["step"] = st["step"]
        mx.save_safetensors(str(nxt / "optimizer.safetensors"), opt)
        params = {} if self.opt.master else CK.stage_params(self.model, self.cfg.arm, self.info)
        # (with a master copy, the optimizer file holds the weights in float32; the model gets them cast on resume)
        if params:
            mx.save_safetensors(str(nxt / "trainable.safetensors"), params)
        mx.save_safetensors(str(nxt / "rng.safetensors"), {"state": mx.random.state[0]})
        for f in sorted(nxt.iterdir()):
            files[f.name] = sha256_file(f)
        state = {"run_id": self.cfg.run_id, "time": now(), "global_step": self.global_step, "phase": self.phase_i,
                 "phase_step": self.phase_step, "trained_positions": self.trained_positions,
                 "trained_experts": self.trained_experts, "points_done": self.points_done, "curve": self.curve,
                 "plan_sha256": self.plan.manifest["plan_sha256"], "files": files}
        (nxt / "state.json").write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8")
        for f in sorted(files):                           # state.json last: it names the files it belongs to
            os.replace(nxt / f, slot / f)
        for f in sorted(set(x.name for x in slot.iterdir() if x.is_file()) - set(files) - {"state.json"}):
            os.replace(slot / f, nxt / f"stale.{f}")      # a file of another arm layout never mixes in
        os.replace(nxt / "state.json", slot / "state.json")

    def read_resume(self):
        import mlx.core as mx
        from mlx.utils import tree_unflatten
        slot = self.dir / "resume"
        if (slot / "released.json").exists():             # decision 13: scripts/release_resume.py
            raise SystemExit(f"{self.cfg.run_id} is finished and its resume slot was released (resume/released.json); "
                             "it cannot be resumed or run again under the same id")
        st = jload(slot / "state.json")
        if st is None:
            return False
        for f, h in st["files"].items():
            if sha256_file(slot / f) != h:
                raise SystemExit(f"{slot / f}: does not match state.json (a write was cut short); the run cannot "
                                 "resume from this slot")
        if st["plan_sha256"] != self.plan.manifest["plan_sha256"]:
            raise SystemExit("the data plan differs from the one the run started with; refusing to resume")
        self.global_step, self.phase_i, self.phase_step = st["global_step"], st["phase"], st["phase_step"]
        self.trained_positions = st["trained_positions"]
        self.trained_experts = st["trained_experts"]
        self.points_done, self.curve = st["points_done"], st["curve"]
        if (slot / "trainable.safetensors").exists():
            self.model.load_weights(list(mx.load(str(slot / "trainable.safetensors")).items()), strict=False)
        self.start_phase(self.phase_i)
        opt = mx.load(str(slot / "optimizer.safetensors"))
        for part in ("m", "v", "w"):
            if part in self.opt.state:
                for k in self.opt.state[part]:
                    self.opt.state[part][k] = opt[f"{part}/{k}"]
        self.opt.state["step"] = opt["step"]
        if self.opt.master:                               # the model's weights are the master copy, cast
            self.model.update(tree_unflatten([(k, v.astype(self.opt.dtypes[k]))
                                              for k, v in self.opt.state["w"].items()]))
        # mlx exposes no setter for its random state. No training step draws random numbers (LoRA dropout 0; the
        # data order is fixed by the plan), so the resumed steps are the same; the saved key stays in the slot as a
        # record and the generator is re-seeded from the run's seed and step, for anything a LITE hook might draw.
        mx.random.seed(_seed(self.cfg.seed, self.global_step, "resume"))
        mx.eval(self.model.parameters(), self.opt.state)
        log(f"{self.cfg.run_id}: resumed at step {self.global_step} (phase {self.phase_i}, step {self.phase_step})")
        return True

    # ---------------------------------------------------------------- the loop
    def train_router(self):
        from . import arms
        from .routing import Router
        rc = TCFG["a5"]["router"]
        seqs, labels = [], []
        for g, rows in self.plan.router_rows.items():
            for r in rows:
                if self.enc.is_chat(r):
                    msgs = self.enc.messages_of(r)
                    from . import chat
                    ids = self.enc.enc(chat.render(self.enc.wrapper, self.enc.key, msgs[:-1],
                                                   add_generation_prompt=True, system=r.get("system")))
                else:
                    ids = self.enc.row(r)[0][0][:rc["max_prompt_tokens"]]
                seqs.append(ids)
                labels.append(g)
        X = Router.features(self.model, seqs, rc["max_prompt_tokens"])
        return Router.fit(X, labels, list(arms.EXPERTS), rc["max_prompt_tokens"], l2=float(rc["l2"]),
                          steps=int(rc["steps"]), lr=float(rc["lr"]), seed=self.cfg.seed)

    def run(self):
        from . import arms
        cfg, plan = self.cfg, self.plan
        resumed = self.read_resume() if cfg.resume_state else False
        if not resumed:
            self.start_phase(0)
            if cfg.at_start and "p000" not in self.points_done:
                self.trained_positions_since = 0
                self.lite("p000")
        self.trained_positions_since = 0
        while self.phase_i < len(plan.phases):
            ph = plan.phases[self.phase_i]
            if cfg.arm == "A5" and ph.expert not in self.trained_experts:
                self.trained_experts.append(ph.expert)
            while self.phase_step < len(ph.steps):
                t = time.time()
                self.guard.safe_point()
                t1 = time.time()
                loss, norm, lr, n = self.train_step(ph.steps[self.phase_step])
                self.step_s.append(time.time() - t1)
                self.train_s += self.step_s[-1]
                self.trained_positions_since += len(ph.steps[self.phase_step]) * cfg.seq_len
                self.train_losses.append(loss)
                self.phase_step += 1
                self.global_step += 1
                if self.global_step % 50 == 0:
                    log(f"{cfg.run_id} step {self.global_step}/{plan.total_steps} loss {loss:.4f} norm {norm:.3f} "
                        f"lr {lr:.2e} ({time.time() - t:.1f} s)")
                point = self.lite_at.get(self.global_step)
                if point and point not in self.points_done:
                    self.at_point(point)
            self.phase_i += 1
            self.phase_step = 0
            if self.phase_i < len(plan.phases):
                self.start_phase(self.phase_i)
        if cfg.arm == "A5":
            arms.set_active(self.model, 0)
        return self.curve

    def at_point(self, point):
        last = point == self.lite_at[max(self.lite_at)]
        router = None
        if last and self.cfg.arm == "A5" and self.plan.router_rows:
            router = self.train_router()
            self.router = router
        ckpt_dir = None
        if self.cfg.kind != "sweep" and (self.cfg.keep_lite or last):
            self.save_ckpt(point, router=router)
            ckpt_dir = self.dir / point
        if router is not None:
            from . import routing
            was = bool(routing._ORIG)
            routing.attach(self.model, router)
        self.lite(point, ckpt_dir)
        if router is not None:                            # leave the process as it was found
            object.__setattr__(self.model, "_aidsm_router", None)
            if not was:
                routing.uninstall()
        if self.cfg.resume_state:
            self.write_resume()
        self.trained_positions_since = 0
        self.train_s = 0.0


def code_hashes():
    return {f: sha256_file(KIT / f) for f in CODE_FILES if (KIT / f).exists()}


def write_manifest(cfg, plan, run_dir, extra=None):
    man = {"run_id": cfg.run_id, "created": now(), "config": cfg.key(), "notes": cfg.notes,
           "training_yaml": {k: TCFG.get(k) for k in ("version", "seq_len", "step_sequences", "stage_sequences",
                                                      "optimizer", "schedule", "packing", "lite", "a5", "new_layers")},
           "code_sha256": code_hashes(), "data": plan.manifest,
           "seeds": {"run": cfg.seed, "config": TCFG["seed"]}, **(extra or {})}
    p = Path(run_dir) / "manifest.json"
    old = jload(p)
    if old is not None:
        if old["config"] != man["config"]:
            diff = {k: (old["config"].get(k), v) for k, v in man["config"].items() if old["config"].get(k) != v}
            raise SystemExit(f"{run_dir} was started with other settings: {diff}")
        if old["data"]["plan_sha256"] != plan.manifest["plan_sha256"]:
            raise SystemExit(f"{run_dir}: the data plan changed since the run started")
        return old
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(man, indent=1, default=str) + "\n", encoding="utf-8")
    return man


def run(cfg, *, model=None, tokenizer=None, rows=None, general_rows=None, self_rows=None, guard=None, ckpt_root=None,
        results_dir=None, base_path=None, hooks=None, gates=None):
    """One training run (see the module docstring). Returns the Trainer (its curve, info and checkpoint folder).
    Without model/tokenizer, the base model is loaded from MODELS.json inside the coexistence guard."""
    from .common import assert_in_work_root
    cfg.resolve()
    check_gates(cfg, gates)
    if cfg.kind == "test" and rows is None:
        raise SystemExit("kind 'test' trains on synthetic rows only")
    import mlx.core as mx
    device = mx.default_device()
    if cfg.kind != "test" and device != mx.gpu:      # 15 Nov: an import set the CPU and a check ran there for 33 hours
        raise SystemExit(f"{cfg.run_id}: the default device is {device}; real runs train on the GPU only")
    root = Path(ckpt_root or CKPT)
    run_dir = root / cfg.run_id
    if ckpt_root is None:
        assert_in_work_root(run_dir)
    if hooks is None:                                 # the LITE instruments' items, locks and registry, before training
        from .lite import preflight
        try:
            preflight(cfg.model_key, cfg.kind)
        except Exception as e:
            raise SystemExit(f"the LITE instruments cannot run ({type(e).__name__}: {e}); config/lite.yaml")
    man = jload(MODELS / "MODELS.json", {}) or {}
    base_path = base_path or man.get(cfg.model_key, {}).get("path")
    own_guard = guard is None and model is None
    if own_guard:
        from .guard import Guard
        guard = Guard(f"train_{cfg.run_id}",                 # large jobs (28 GB): A1, A4 and the stretch model
                      full_ft=cfg.arm in ("A1", "A4") or cfg.model_key == "stretch").__enter__()
    try:
        if model is None:
            from mlx_lm import load
            model, tokenizer = load(str(base_path))
        enc = F.Encoder(tokenizer, cfg.model_key, seq_len=cfg.seq_len)
        t0 = time.time()
        parent_spec = None
        if cfg.parent and cfg.arm == "A5":
            from . import checkpoints as CK
            pj = CK.ckpt_json(CK.resolve(cfg.parent, root))
            pman = jload(root / pj["run_id"] / "manifest.json")
            if pman is None:
                raise SystemExit(f"no manifest for the parent run {pj['run_id']}")
            parent_spec = {k: pman["config"][k] for k in ("formats", "split", "blocks")}
        plan = build_plan(cfg, enc, rows=rows, general_rows=general_rows, self_rows=self_rows,
                          parent_spec=parent_spec)
        log(f"{cfg.run_id} on {device}: plan in {time.time() - t0:.0f} s: {plan.total_steps} steps, "
            f"{sum(len(p.packed) for p in plan.phases)} sequences, phases "
            f"{[(p.expert, len(p.steps)) for p in plan.phases]}")
        write_manifest(cfg, plan, run_dir, {"base": {"path": str(base_path), "model": man.get(cfg.model_key, {})
                                                     .get("hf_id")}})
        tr = Trainer(cfg, model, tokenizer, plan, enc, guard=guard, ckpt_root=root, results_dir=results_dir,
                     base_path=base_path, hooks=hooks)
        tr.setup()
        tr.run()
        return tr
    finally:
        if own_guard:
            guard.__exit__(None, None, None)


# ------------------------------------------------------------------------------------------------ CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True)
    ap.add_argument("--arm", required=True, choices=["A1", "A2", "A3", "A4", "A5"])
    ap.add_argument("--stage", default="knowledge", choices=list(STAGE_INDEX))
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--lr", type=float, default=None)
    ap.add_argument("--kind", default=None, choices=["E3", "E4", "sweep"])
    ap.add_argument("--split", default=None, choices=["train", "dev"])
    ap.add_argument("--epochs", type=int, default=None)
    ap.add_argument("--total-tokens", type=int, default=None)
    ap.add_argument("--parent", default=None, help="stage 2: the knowledge-stage end checkpoint (ckpt/<run_id>/p100)")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--self-fraction", type=float, default=None)
    ap.add_argument("--dry-run", action="store_true", help="the data plan only (tokenizer, no weights, no GPU)")
    a = ap.parse_args(argv)
    from .common import setup_env
    setup_env(offline=True)
    split = a.split or ("dev" if a.kind == "sweep" else "train")
    cfg = RunConfig(model_key=a.model, arm=a.arm, stage=a.stage, seed=a.seed, lr=a.lr, kind=a.kind, split=split,
                    epochs=a.epochs, total_tokens=a.total_tokens, parent=a.parent, run_id=a.run_id,
                    self_fraction=a.self_fraction).resolve()
    if a.dry_run:                                 # the data plan trains nothing: allowed before the gates
        import mlx.core as mx
        mx.set_default_device(mx.cpu)
        enc = F.Encoder(F.load_tokenizer(cfg.model_key), cfg.model_key, seq_len=cfg.seq_len)
        plan = build_plan(cfg, enc)
        from .lite import preflight
        print(json.dumps({"run_id": cfg.run_id, "steps": plan.total_steps, "data": plan.manifest,
                          "lite_items": preflight(cfg.model_key, cfg.kind)}, indent=1, default=str))
        return
    check_gates(cfg)
    run(cfg)


if __name__ == "__main__":
    sys.exit(main())
