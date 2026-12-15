#!/usr/bin/env python3
"""Build the S10 replay data (design 5.1 S10): the general replay pools and the self-replay prompt set. CPU only.

    ~/AIDSM-SWB1/env/bin/python scripts/replay_build.py [--download] [--force] [--skip SKIP.jsonl ...]
    ~/AIDSM-SWB1/env/bin/python scripts/replay_build.py --estimate

1. Sources (config/replay.yaml `sources`). With --download, the listed shards of OLMo's released SFT mixtures are
   fetched whole at their pinned revisions into the work root (replay/raw/hf/<repo>/<revision>/...) and checked
   against the SHA-256 the Hub publishes for each LFS file. Without --download the files already there are used and
   checked against the SHA-256 recorded at download (replay/raw/raw_manifest.json). Network only for these public
   sources; caches stay in the work root (HF_HOME).
2. Subsets. Only the subsets that config `subsets` keeps are read: for `rows` (general replay: prompt and released
   answer) or for `prompts` (the first user turn, or OASST's human context, seeds self-replay). Every subset seen in
   the shards is counted, kept or not. Rows are normalised to {role, content} turns and filtered (config `filters`;
   counts per reason). A Dolci row of a kept subset is compared with the Tulu 0225 row of the same first turn: equal
   answers show that the human answers were not regenerated (OLMo 3 report 5.2.2 regenerated only model answers).
3. Token counts. Every candidate is rendered through each model's own chat template (harness/chat.py, thinking off)
   and counted with its tokenizer (transformers, CPU), for m0, m1a, m1b and m2.
4. General pools (dolci for m2, m1a, m1b; tulu0225 for m0). OASST conversations are split by a seeded hash between
   the general pool and the self-replay prompts. The pool is filled to `general.target_tokens` (the largest count of
   the four tokenizers) in a seeded order, stratum by stratum, within each stratum's cap.
5. Self-replay prompts: one set for all models, stratified by source group, language group and task type
   (harness/replay.py), `self_prompts.n` prompts, no prompt whose first turn is also in a general pool.
6. Files in the work root: replay/pool/general_<source>.jsonl, replay/prompts/self_prompts_<version>.jsonl (rows
   with a stable `id`, so P8 can scan them: scripts/decontaminate.py --replay), replay/ids/*.txt. A file that would
   change is set aside (replay/_set_aside/), never deleted; once config/replay_lock.json exists, a change needs
   --force (after G2 that is a deviation). --skip drops ids flagged by P8 (its skip.jsonl) and records the list's hash.
7. config/replay_lock.json (git): sources with revisions and file hashes, per-subset counts and decisions, filter
   counts, pool and prompt-set counts, token totals per model, file SHA-256 and the SHA-256 of each id list. No text.

--estimate (after a build) writes results/E1_replay_estimate.json: pool sizes in tokens per model, what a 45M-token run
needs, and the GPU hours of self-replay generation per model from E0's batched generation speeds.
"""
import argparse
import hashlib
import json
import math
import random
import shutil
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import RESULTS, WORK, jdump, jload, now, setup_env, sha256_file, sha256_text  # noqa: E402
from harness import replay as RP  # noqa: E402

CFG = RP.PCFG
RAW = RP.RWORK / "raw"
MANIFEST = RAW / "raw_manifest.json"
MODEL_KEYS = RP.MODEL_KEYS


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------------------------------------ downloads
def git_blob_sha1(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def src_dir(name):
    s = CFG["sources"][name]
    return RAW / "hf" / s["hub"].replace("/", "__") / s["revision"]


def download_all():
    from huggingface_hub import HfApi, hf_hub_download
    man = jload(MANIFEST, {})
    api = HfApi()
    for name, s in CFG["sources"].items():
        info = api.dataset_info(s["hub"], revision=s["revision"], files_metadata=True)
        if info.sha != s["revision"]:
            raise RuntimeError(f"{s['hub']}: the Hub resolved {s['revision']} to {info.sha}")
        meta = {x.rfilename: x for x in info.siblings}
        rec = {"files": {}}
        for rel in s["files"]:
            t0 = time.time()
            p = Path(hf_hub_download(s["hub"], rel, repo_type="dataset", revision=s["revision"], local_dir=src_dir(name)))
            sib = meta[rel]
            h = sha256_file(p)
            if sib.lfs is not None:
                ok, ref = h == sib.lfs.sha256, {"hub_lfs_sha256": sib.lfs.sha256}
            else:
                ok, ref = git_blob_sha1(p) == sib.blob_id, {"git_blob": sib.blob_id}
            if not ok:
                raise RuntimeError(f"{s['hub']}@{s['revision'][:10]}:{rel} does not match the Hub's hash")
            rec["files"][rel] = {"sha256": h, "bytes": p.stat().st_size, **ref}
            log(f"{name} {rel}: {p.stat().st_size / 1e6:.0f} MB, hash ok ({time.time() - t0:.0f} s)")
        rec.update(repo=s["hub"], revision=s["revision"], kind="hf-dataset", resolved_sha=info.sha,
                   licence=s["licence"], time=now())
        man[name] = rec
        MANIFEST.parent.mkdir(parents=True, exist_ok=True)
        MANIFEST.write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    return man


def verify_sources():
    man = jload(MANIFEST, {})
    for name, s in CFG["sources"].items():
        if name not in man or man[name]["revision"] != s["revision"]:
            raise RuntimeError(f"source {name} was never downloaded at its revision: run with --download")
        for rel in s["files"]:
            f = man[name]["files"].get(rel)
            if f is None or sha256_file(src_dir(name) / rel) != f["sha256"]:
                raise RuntimeError(f"source {name}:{rel} missing or changed since download")
    return man


# ------------------------------------------------------------------------------------------------ tokenizers
class _Tok:
    """The shape harness/chat.py expects (mlx-lm's TokenizerWrapper keeps the HF tokenizer in _tokenizer)."""
    def __init__(self, t):
        self._tokenizer = t


def load_tokenizers():
    from transformers import AutoTokenizer
    man = jload(WORK / "models" / "MODELS.json", {})
    return {mk: _Tok(AutoTokenizer.from_pretrained(man[mk]["path"])) for mk in MODEL_KEYS}


def row_tokens(toks, messages):
    """Tokens of a whole conversation (the trained row) per model."""
    from harness import chat
    return {mk: len(chat.encode(t, mk, messages, add_generation_prompt=False)) for mk, t in toks.items()}


def prompt_tokens(toks, messages):
    """Tokens of a prompt context with the generation prompt (what the model is given) per model."""
    from harness import chat
    return {mk: len(chat.encode(t, mk, messages, add_generation_prompt=True)) for mk, t in toks.items()}


def text_tokens(toks, text):
    return {mk: len(t._tokenizer.encode(text, add_special_tokens=False)) for mk, t in toks.items()}


# ------------------------------------------------------------------------------------------------ reading
F = CFG["filters"]


def canonical(sub):
    return CFG["general"]["subset_alias"].get(sub, sub)


def read_source(name, seen):
    """Rows of the subsets kept for rows or for prompts, normalised; every subset in the shards is counted."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    s = CFG["sources"][name]
    field = s["subset_field"]
    dec = CFG["subsets"][name]
    want = sorted(k for k, v in dec.items() if v.get("rows") == "keep" or v.get("prompts") == "keep")
    out = []
    for rel in s["files"]:
        t = pq.read_table(src_dir(name) / rel, columns=["id", field, "messages"])
        for k, v in Counter(t.column(field).to_pylist()).items():
            seen[k] += v
        for r in t.filter(pc.is_in(t[field], value_set=pa.array(want))).to_pylist():
            msgs = r["messages"] or []
            out.append({"source": name, "oid": r["id"], "raw_subset": r[field], "subset": canonical(r[field]),
                        "functions": any(m.get("function_calls") or m.get("functions") for m in msgs),
                        "messages": [{"role": m["role"], "content": m["content"] or ""} for m in msgs]})
    unlisted = sorted(set(seen) - set(dec))
    if unlisted:
        raise RuntimeError(f"{name}: subsets without a decision in config/replay.yaml: {unlisted}")
    return out


def structure(row, fc):
    """Roles and turn order; system turns are stripped (counted). Returns a reason or None."""
    msgs = row["messages"]
    if row["functions"] or any(m["role"] not in F["roles"] for m in msgs):
        return "role_other"
    if any(m["role"] == "system" for m in msgs):
        if not F["drop_system_turns"]:
            return "system_turn"
        fc["system_turn_stripped"] += 1
        msgs = [m for m in msgs if m["role"] != "system"]
    if not msgs or msgs[0]["role"] != "user" or any(msgs[i]["role"] == msgs[i + 1]["role"] for i in range(len(msgs) - 1)):
        return "turn_order"
    row["messages"] = msgs
    return None


def text_reason(text):
    if F["template_junk"] and RP.junk(text):
        return "template_junk"
    if F["personal_data"]:
        p = RP.personal_data(text)
        if p:
            return f"personal_data_{p}"
    return None


def oasst_to_self(oid):
    """Seeded hash split of OASST conversations (by the id both mixtures share): True = seeds self-replay."""
    h = int(hashlib.sha256(f"{CFG['seed']}|oasst|{oid}".encode()).hexdigest()[:12], 16) / 16 ** 12
    return h < CFG["general"]["oasst_self_share"]


def seeded(rows, tag):
    rows = sorted(rows, key=lambda r: r["id"])
    random.Random(f"{CFG['seed']}|{tag}").shuffle(rows)
    return rows


# ------------------------------------------------------------------------------------------------ general pools
def general_pool(name, rows, toks, fc):
    """Fill the general pool of one source: strata in config order, each in a seeded order, up to its cap."""
    G = CFG["general"]
    dec = CFG["subsets"][name]
    cands = defaultdict(list)
    seen_keys = set()
    for r in rows:
        if dec[r["raw_subset"]].get("rows") != "keep":
            continue
        if r["subset"] == "OpenAssistant" and oasst_to_self(r["oid"]):
            fc["oasst_to_self_prompts"] += 1
            continue
        why = structure(r, fc)
        if why is None and r["messages"][-1]["role"] != "assistant":
            why = "no_final_answer"
        if why is None:
            why = text_reason("\n".join(m["content"] for m in r["messages"]))
        if why is None and RP.n_units(r["messages"][-1]["content"]) < F["row_min_answer_words"]:
            why = "short_answer"
        if why is None:
            k = RP.norm_key(RP.first_user(r["messages"]))
            if F["dedupe_first_turn"] and k in seen_keys:
                why = "duplicate_first_turn"
            seen_keys.add(k)
        if why:
            fc[why] += 1
            continue
        lang = "en" if RP.lang_group(RP.first_user(r["messages"])) == "en" else "other"
        r["id"] = f"{name}:{r['oid']}"
        cands[(r["subset"], lang)].append(r)
    pool, per = [], {}
    total = 0
    for st in G["strata"]:
        budget = min(G["target_tokens"] - total, st["cap"] * G["target_tokens"])
        got_rows, got_tok, too_long, avail = 0, 0, 0, len(cands[(st["subset"], st["lang"])])
        for r in seeded(cands[(st["subset"], st["lang"])], f"general|{name}|{st['name']}"):
            if got_tok >= budget:
                break
            n = row_tokens(toks, r["messages"])
            if max(n.values()) > F["row_max_tokens"]:
                too_long += 1
                continue
            r["tokens"] = n
            r["answer_tokens"] = text_tokens(toks, r["messages"][-1]["content"])
            r["stratum"] = st["name"]
            r["lang"] = st["lang"]
            pool.append(r)
            got_rows += 1
            got_tok += max(n.values())
        fc[f"too_long_{st['name']}"] += too_long
        total += got_tok
        per[st["name"]] = {"available_rows": avail, "rows": got_rows, "tokens_max_tokenizer": got_tok,
                           "rows_over_row_max_tokens": too_long}
    return pool, per


def pool_rows(pool):
    return [{"id": r["id"], "source": r["source"], "subset": r["subset"], "stratum": r["stratum"], "lang": r["lang"],
             "messages": r["messages"], "tokens": r["tokens"], "answer_tokens": r["answer_tokens"]} for r in pool]


# ------------------------------------------------------------------------------------------------ self-replay prompts
def prompt_candidates(rows_by_source, excluded_keys, toks, fc):
    """Self-replay prompt candidates per config self_prompts.sources, with the filters; each gets lang, task type,
    group, prompt tokens and the length of the source's next answer (an estimate of the answer length only)."""
    P = CFG["self_prompts"]
    out, keys = [], set()
    for kind, spec in P["sources"].items():
        dec = CFG["subsets"][spec["source"]]
        for r in rows_by_source[spec["source"]]:
            if r["raw_subset"] != spec["subset"] or dec[r["raw_subset"]].get("prompts") != "keep":
                continue
            if kind == "oasst" and not oasst_to_self(r["oid"]):
                continue
            why = structure(r, fc)
            if why:
                fc[f"prompt_{why}"] += 1
                continue
            msgs = r["messages"]
            if spec["turns"] == "first":
                ctx = msgs[:1]
            else:                                        # human context up to the last user turn
                last_user = max(i for i, m in enumerate(msgs) if m["role"] == "user")
                ctx = msgs[:last_user + 1]
            ref = msgs[len(ctx)]["content"] if len(msgs) > len(ctx) else ""
            user_turns = sum(m["role"] == "user" for m in ctx)
            text = "\n".join(m["content"] for m in ctx)
            first = ctx[0]["content"]
            if user_turns > F["prompt_max_user_turns"]:
                why = "prompt_too_many_turns"
            elif len(first.strip()) < F["prompt_min_chars"]:
                why = "prompt_too_short"
            elif len(text) > F["prompt_max_tokens"] * 8:
                why = "prompt_too_long"
            else:
                why = text_reason(text)
                why = f"prompt_{why}" if why else None
            k = RP.norm_key(first)
            if why is None and k in excluded_keys:
                why = "prompt_in_general_pool"
            if why is None and F["dedupe_first_turn"] and k in keys:
                why = "prompt_duplicate_first_turn"
            if why:
                fc[why] += 1
                continue
            n = prompt_tokens(toks, ctx)
            if max(n.values()) > F["prompt_max_tokens"]:
                fc["prompt_too_long"] += 1
                continue
            keys.add(k)
            lang = RP.lang_group(first)
            ttype = RP.task_type(first) if lang == "en" else "multilingual"
            group = "multilingual" if lang != "en" else ("wildchat_en" if kind == "wildchat" else "human_en")
            out.append({"id": f"{spec['source']}:{r['oid']}", "source": spec["source"], "subset": r["subset"],
                        "kind": kind, "group": group, "lang": lang, "task_type": ttype, "user_turns": user_turns,
                        "messages": ctx, "prompt_tokens": n, "ref_tokens": text_tokens(toks, ref) if ref else None})
    return out


def sample_prompts(cands):
    """Stratified sample: group quotas, then task types (English) or language groups (multilingual) with floors."""
    P = CFG["self_prompts"]
    by_group = defaultdict(list)
    for c in cands:
        by_group[c["group"]].append(c)
    sizes = {g: len(by_group[g]) for g in P["quotas"]}
    # group shares come from the config, not from availability; places a group cannot fill go to the others
    want = {g: int(round(P["n"] * P["quotas"][g])) for g in P["quotas"]}
    gq = {g: min(want[g], sizes[g]) for g in P["quotas"]}
    while sum(gq.values()) < min(P["n"], sum(sizes.values())):      # a group's shortfall goes to the others,
        room = {g: P["quotas"][g] for g in gq if gq[g] < sizes[g]}  # in proportion to their quotas
        short = P["n"] - sum(gq.values())
        extra = {g: max(1, int(short * w / sum(room.values()))) for g, w in sorted(room.items())}
        for g in sorted(extra):
            take = min(extra[g], sizes[g] - gq[g], P["n"] - sum(gq.values()))
            gq[g] += take
    chosen, plan = [], {}
    for g in sorted(P["quotas"]):
        key = (lambda c: c["lang"]) if g == "multilingual" else (lambda c: c["task_type"])
        floor = P["multilingual_lang_floor"] if g == "multilingual" else P["type_floor"]
        strata = defaultdict(list)
        for c in by_group[g]:
            strata[key(c)].append(c)
        q = RP.allocate({s: len(v) for s, v in strata.items()}, gq[g], floor=floor, seed=CFG["seed"])
        plan[g] = {"quota": gq[g], "available": sizes[g], "strata": {}}
        for s in sorted(strata):
            pick = seeded(strata[s], f"prompts|{g}|{s}")[:q[s]]
            chosen += pick
            plan[g]["strata"][s] = {"available": len(strata[s]), "chosen": len(pick)}
    return seeded(chosen, "prompts|order"), plan


def prompt_rows(chosen):
    keep = ("id", "source", "subset", "kind", "group", "lang", "task_type", "user_turns", "messages", "prompt_tokens",
            "ref_tokens")
    return [{k: c[k] for k in keep} for c in chosen]


# ------------------------------------------------------------------------------------------------ identity check
def identity_check(rows_by_source):
    """Dolci and Tulu 0225 rows of the same kept subset: are the conversations identical? Matched by id where both
    mixtures share it (OASST), else by the normalised first user turn (Aya ids differ). The OLMo 3 report (5.2.2)
    regenerated older model answers with GPT-4.1; the human answers of OASST and Aya should be unchanged."""
    def conv(msgs):
        return [(m["role"], m["content"].strip()) for m in msgs]
    tulu_id, tulu_key = {}, defaultdict(list)
    for r in rows_by_source["tulu0225"]:
        if r["subset"] in ("OpenAssistant", "Aya"):
            tulu_id[(r["subset"], r["oid"])] = r["messages"]
            tulu_key[(r["subset"], RP.norm_key(RP.first_user(r["messages"])))].append(r["messages"])
    res = {}
    for r in rows_by_source["dolci"]:
        if r["subset"] not in ("OpenAssistant", "Aya"):
            continue
        d = res.setdefault(r["subset"], Counter())
        d["dolci_rows"] += 1
        t = tulu_id.get((r["subset"], r["oid"]))
        if t is not None:
            d["matched_by_id"] += 1
            d["identical_conversation"] += conv(t) == conv(r["messages"])
            continue
        ts = tulu_key.get((r["subset"], RP.norm_key(RP.first_user(r["messages"]))))
        if not ts:
            d["not_in_downloaded_tulu_shards"] += 1
            continue
        d["matched_by_first_turn"] += 1
        d["identical_conversation"] += any(conv(t) == conv(r["messages"]) for t in ts)
    return {k: dict(v) for k, v in res.items()}


# ------------------------------------------------------------------------------------------------ writing
def write_jsonl(path, rows, force, locked_sha=None):
    """Write a frozen file; a file that would change is set aside first (never deleted). Needs --force once locked."""
    from harness.common import assert_in_work_root
    path = assert_in_work_root(path)
    body = "".join(RP.dumps_line(r) + "\n" for r in rows)
    new_sha = hashlib.sha256(body.encode("utf-8")).hexdigest()
    if path.exists():
        old = sha256_file(path)
        if old == new_sha:
            return new_sha
        if locked_sha is not None and old == locked_sha and not force:
            raise RuntimeError(f"{path} would change and config/replay_lock.json exists: use --force (a deviation after G2)")
        aside = RP.RWORK / "_set_aside" / f"{path.stem}.{old[:12]}{path.suffix}.aside"   # not *.jsonl: P8 skips it
        aside.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), aside)
        log(f"set aside {path.name} -> {aside}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return new_sha


def ids_record(name, ids):
    p = RP.RWORK / "ids" / f"{name}.txt"
    p.parent.mkdir(parents=True, exist_ok=True)
    body = "".join(i + "\n" for i in sorted(ids))
    p.write_text(body, encoding="utf-8")
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def tok_sums(rows, field):
    return {mk: sum((r[field] or {}).get(mk, 0) for r in rows) for mk in MODEL_KEYS}


def build(force=False, skip_paths=()):
    t0 = time.time()
    man = verify_sources()
    old_lock = RP.load_lock()
    skip = RP.load_skip_ids(skip_paths)
    toks = load_tokenizers()
    seen, rows_by_source, fcs = {}, {}, {}
    for name in CFG["sources"]:
        seen[name] = Counter()
        rows_by_source[name] = [r for r in read_source(name, seen[name])
                                if f"{name}:{r['oid']}" not in skip]
        log(f"{name}: {sum(seen[name].values())} rows in the shards, {len(rows_by_source[name])} in kept subsets")
    ident = identity_check(rows_by_source)
    pools, per_stratum = {}, {}
    for name in CFG["sources"]:
        fcs[name] = Counter()
        pools[name], per_stratum[name] = general_pool(name, rows_by_source[name], toks, fcs[name])
        log(f"general {name}: {len(pools[name])} rows, "
            f"{sum(max(r['tokens'].values()) for r in pools[name]) / 1e6:.2f}M tokens (largest tokenizer)")
    excluded = {RP.norm_key(RP.first_user(r["messages"])) for p in pools.values() for r in p}
    fcs["prompts"] = Counter()
    cands = prompt_candidates(rows_by_source, excluded, toks, fcs["prompts"])
    chosen, plan = sample_prompts(cands)
    log(f"self-replay prompts: {len(chosen)} of {len(cands)} candidates")

    files = {}
    for name, pool in pools.items():
        rows = pool_rows(seeded(pool, f"general|{name}|file"))
        locked = (old_lock or {}).get("pools", {}).get(name, {}).get("sha256")
        sha = write_jsonl(RP.general_path(name), rows, force, locked)
        files[name] = {"path": str(RP.general_path(name).relative_to(WORK)), "sha256": sha, "rows": len(rows),
                       "ids_sha256": ids_record(f"general_{name}", [r["id"] for r in rows]),
                       "tokens": tok_sums(rows, "tokens"), "answer_tokens": tok_sums(rows, "answer_tokens"),
                       "max_row_tokens": {mk: max(r["tokens"][mk] for r in rows) for mk in MODEL_KEYS},
                       "strata": per_stratum[name],
                       "by_subset": dict(Counter(r["subset"] for r in rows)),
                       "tokens_by_lang": {lg: tok_sums([r for r in rows if r["lang"] == lg], "tokens")
                                          for lg in sorted({r["lang"] for r in rows})},
                       "multi_turn_rows": sum(sum(m["role"] == "user" for m in r["messages"]) > 1 for r in rows),
                       "used_by": CFG["sources"][name]["used_by"]}
    prows = prompt_rows(chosen)
    locked = (old_lock or {}).get("prompts", {}).get("sha256")
    psha = write_jsonl(RP.prompts_path(), prows, force, locked)
    ref_have = [r for r in prows if r["ref_tokens"]]
    prompts = {"version": CFG["version"], "path": str(RP.prompts_path().relative_to(WORK)), "sha256": psha,
               "rows": len(prows), "ids_sha256": ids_record(f"self_prompts_{CFG['version']}", [r["id"] for r in prows]),
               "smoke_ids_sha256": ids_record(f"self_prompts_{CFG['version']}_smoke",
                                              [r["id"] for r in prows[:CFG["self_prompts"]["n_smoke"]]]),
               "plan": plan, "candidates": len(cands),
               "by_group": dict(Counter(r["group"] for r in prows)),
               "by_task_type": dict(Counter(r["task_type"] for r in prows)),
               "by_lang": dict(Counter(r["lang"] for r in prows)),
               "by_kind": dict(Counter(r["kind"] for r in prows)),
               "user_turns": dict(Counter(str(r["user_turns"]) for r in prows)),
               "prompt_tokens": tok_sums(prows, "prompt_tokens"),
               "prompt_tokens_max": {mk: max(r["prompt_tokens"][mk] for r in prows) for mk in MODEL_KEYS},
               "ref_answer_tokens_median": {mk: sorted(r["ref_tokens"][mk] for r in ref_have)[len(ref_have) // 2]
                                            for mk in MODEL_KEYS},
               "ref_answer_over_max_new": {mk: sum(r["ref_tokens"][mk] > CFG["generation"]["max_new_tokens"]
                                                   for r in ref_have) for mk in MODEL_KEYS}}
    lock = {"version": CFG["version"], "seed": CFG["seed"], "built": now(),
            "note": ("Written by scripts/replay_build.py. Public ids, hashes and counts only; texts stay in the work "
                     "root (replay/). Id lists: replay/ids/*.txt (their SHA-256 here)."),
            "replay_yaml_sha256": sha256_file(KIT / "config" / "replay.yaml"),
            "code_sha256": {f: sha256_file(KIT / f) for f in ("harness/replay.py", "harness/chat.py",
                                                               "scripts/replay_build.py")},
            "tokenizers": {mk: jload(WORK / "models" / "MODELS.json")[mk]["hf_id"] for mk in MODEL_KEYS},
            "sources": man,
            "subsets": {name: {k: {"rows_in_mixture": v.get("n"), "rows_in_downloaded_shards": seen[name].get(k, 0),
                                   "rows": v.get("rows"),
                                   "prompts": v.get("prompts"), "licence": v.get("licence"),
                                   "answers_by": v.get("answers_by"), "reason": v.get("reason")}
                               for k, v in CFG["subsets"][name].items()} for name in CFG["sources"]},
            "identity_dolci_vs_tulu0225": ident,
            "filters": {k: dict(v) for k, v in fcs.items()},
            "skip_lists": [{"path": str(p), "sha256": sha256_file(p)} for p in skip_paths],
            "skipped_ids": len(skip),
            "pools": files, "prompts": prompts}
    jdump(lock, RP.LOCK)
    log(f"lock written: {RP.LOCK} ({time.time() - t0:.0f} s)")
    return lock


# ------------------------------------------------------------------------------------------------ estimate
RUN_TOKENS = 45_000_000            # design 11.2: about 45M tokens per E3 + E4 run with replay
PAUSE_LOSS = 0.30                  # design 11.2: 30% of time lost to guard pauses (as results/G0_budget.json)
PREFILL_X = 3.0                    # prefill speed = 3 x the batch-32 decode speed (as results/E2_sbbench_estimate.json)


def e0_rates():
    from harness.common import jl_read
    rates = defaultdict(dict)
    for r in jl_read(KIT / "results" / "E0_batching.jsonl"):
        if r.get("test") == "batching":
            rates[r["model"]][int(r["batch"])] = float(r["tok_per_s"])
    return rates


def rate_at(rates, b):
    """Generated tokens per second at batch size b: log-log interpolation between E0's measured batch sizes."""
    bs = sorted(rates)
    if b <= bs[0]:
        return rates[bs[0]]
    if b >= bs[-1]:
        return rates[bs[-1]]
    for lo, hi in zip(bs, bs[1:]):
        if lo <= b <= hi:
            t = (math.log(b) - math.log(lo)) / (math.log(hi) - math.log(lo))
            return math.exp(math.log(rates[lo]) + t * (math.log(rates[hi]) - math.log(rates[lo])))


def simulate(plen, alen, rates, batch, budget, max_new, cell_size):
    """Seconds of one self-replay generation run, simulating generate._decode: cells of cell_size prompts in file
    order, each sorted by prompt length into batches of at most `batch` rows and `budget` cache tokens; every decode
    step costs b / rate(b) for the b rows still in the batch (finished rows stay until the batch is compacted every 16
    steps or when half have finished). Prefill at PREFILL_X x the batch-32 rate, padded prompt tokens."""
    dec_s, pre_tok, nb, rows_in = 0.0, 0, 0, 0
    pre_rate = PREFILL_X * rate_at(rates, 32)
    for c0 in range(0, len(plen), cell_size):
        idx = sorted(range(c0, min(c0 + cell_size, len(plen))), key=lambda i: plen[i])
        i = 0
        while i < len(idx):
            j = i + 1
            while j < len(idx) and j - i < batch and (j - i + 1) * (max(plen[k] for k in idx[i:j + 1]) + max_new) <= budget:
                j += 1
            g = idx[i:j]
            i = j
            nb += 1
            rows_in += len(g)
            pre_tok += len(g) * max(plen[k] for k in g)
            steps = sorted((alen[k] + 1 if alen[k] < max_new else max_new) for k in g)
            b = len(g)
            for s in range(steps[-1]):
                dec_s += b / rate_at(rates, b)
                live = sum(1 for x in steps if x > s + 1)
                if live == 0:
                    break
                if live < b and (s % 16 == 15 or live <= b // 2):
                    b = live
    return {"decode_s": dec_s, "prefill_s": pre_tok / pre_rate, "batches": nb,
            "mean_rows_per_batch": round(rows_in / max(1, nb), 1), "padded_prompt_tokens": pre_tok}


def estimate():
    lock = RP.load_lock()
    if lock is None:
        raise RuntimeError("build first")
    prompts = RP.read_jsonl(RP.prompts_path())
    if sha256_file(RP.prompts_path()) != lock["prompts"]["sha256"]:
        raise RuntimeError("the prompt file differs from the lock")
    G = CFG["generation"]
    M = CFG["mixer"]
    max_new = G["max_new_tokens"]
    rates = e0_rates()
    replay_per_run = RUN_TOKENS * M["share"]
    need_self = replay_per_run * M["self_fraction"]
    need_general = replay_per_run - need_self
    out = {"time": now(), "version": CFG["version"],
           "assumptions": {
               "run_tokens": RUN_TOKENS, "share": M["share"], "self_fraction": M["self_fraction"],
               "max_new_tokens": max_new, "cell_size": G["cell_size"],
               "answer_length_proxy": ("expected answer = the source's own next answer (WildChat: GPT-4; OASST, "
                                       "Aya: people), counted with the model's tokenizer, capped at max_new_tokens; "
                                       "a prompt whose proxy reaches the cap is counted as truncated (dropped)"),
               "upper_bound": "every answer runs to max_new_tokens",
               "speeds": "results/E0_batching.jsonl (batch 1-32, 256 new tokens), log-log interpolated by batch size",
               "prefill": f"{PREFILL_X} x the batch-32 decode speed", "guard_pause_loss": PAUSE_LOSS,
               "m2_speed": ("not measured in E0 batching: planning uses m1b's (Gemma 4 12B) rates, the slower "
                            "measured model; m1a's (Qwen3-8B) rates give the optimistic figure")},
           "per_run_need_tokens": {"replay": replay_per_run, "self": need_self, "general": need_general},
           "self_prompts": {"rows": len(prompts), "sha256": lock["prompts"]["sha256"]},
           "models": {}}
    total_h = 0.0
    for mk in MODEL_KEYS:
        src = RP.POOL_OF[mk]
        pool = lock["pools"][src]
        plen = [p["prompt_tokens"][mk] for p in prompts]
        ref = [min((p["ref_tokens"] or {}).get(mk, max_new), max_new) for p in prompts]
        kept = [i for i in range(len(prompts)) if ref[i] < max_new]
        exp_self_tokens = sum(plen[i] + ref[i] + 2 for i in kept)
        speed_from = mk if mk in rates else "m1b"
        rec = {"general_pool": {"source": src, "rows": pool["rows"], "tokens": pool["tokens"][mk],
                                "answer_tokens": pool["answer_tokens"][mk],
                                "epochs_per_run": round(need_general / pool["tokens"][mk], 2)},
               "self_replay": {"prompts": len(prompts), "prompt_tokens": sum(plen),
                               "expected_kept_rows": len(kept), "expected_truncated_share": round(1 - len(kept) / len(prompts), 4),
                               "expected_trained_tokens": exp_self_tokens,
                               "expected_generated_tokens": sum(ref),
                               "epochs_per_run": round(need_self / max(1, exp_self_tokens), 2)},
               "generation": {"batch": G["batch"][mk], "token_budget": G["token_budget"][mk],
                              "speed_source": speed_from if speed_from == mk else f"{speed_from} (stand-in)",
                              "e0_tok_per_s_batch32": rates.get(mk, {}).get(32)}}
        for label, alen in (("proxy", ref), ("upper", [max_new] * len(prompts))):
            sim = simulate(plen, alen, rates[speed_from], G["batch"][mk], G["token_budget"][mk], max_new, G["cell_size"])
            h = (sim["decode_s"] + sim["prefill_s"]) / 3600
            rec["generation"][label] = {"gpu_hours": round(h, 2), "wall_hours_with_pauses": round(h / (1 - PAUSE_LOSS), 2),
                                        "decode_h": round(sim["decode_s"] / 3600, 2), "prefill_h": round(sim["prefill_s"] / 3600, 2),
                                        "batches": sim["batches"], "mean_rows_per_batch": sim["mean_rows_per_batch"],
                                        "generated_tokens": sum(min(a, max_new) for a in alen)}
        if mk == "m2":
            sim = simulate(plen, ref, rates["m1a"], G["batch"][mk], G["token_budget"][mk], max_new, G["cell_size"])
            rec["generation"]["proxy_optimistic_m1a_rates"] = {"gpu_hours": round((sim["decode_s"] + sim["prefill_s"]) / 3600, 2)}
        total_h += rec["generation"]["proxy"]["gpu_hours"]
        out["models"][mk] = rec
    out["total_gpu_hours_proxy_all_four"] = round(total_h, 2)
    path = KIT / "results" / "E1_replay_estimate.json"
    jdump(out, path)
    log(f"estimate written: {path}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true", help="fetch and check the source shards (network)")
    ap.add_argument("--force", action="store_true", help="replace locked files (set aside, never deleted)")
    ap.add_argument("--skip", action="append", default=[], help="P8 skip list (skip.jsonl); may be repeated")
    ap.add_argument("--estimate", action="store_true", help="only write results/E1_replay_estimate.json")
    a = ap.parse_args()
    setup_env(offline=not a.download)
    if a.estimate:
        estimate()
        return
    if a.download:
        download_all()
    build(a.force, [Path(p) for p in a.skip])
    estimate()


if __name__ == "__main__":
    main()
