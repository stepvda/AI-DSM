#!/usr/bin/env python3
"""Build the frozen items of the retention spot tests RET-1.0 (design 9.6). CPU only: no model is loaded.

    ~/AIDSM-SWB1/env/bin/python scripts/retention_build.py [--download] [--only mmlu_pro,gsm8k,...] [--force]

1. Sources (config/retention.yaml `sources`). With --download, every file is fetched at its pinned revision into the
   work root (eval/retention/raw/hf/<repo>/<revision>/... and raw/github/<repo>/<commit>/...) and checked: Hub files
   against the SHA-256 the Hub publishes (LFS) or their git blob id, GitHub files against their git blob id. Without
   --download the files already there are used and checked against the SHA-256 recorded at download
   (raw/raw_manifest.json). Network only for these public sources; caches stay in the work root (HF_HOME).
2. Samples. For each suite a stratified FULL sample is drawn with random.Random(f"{seed}|{suite}") (config `seed`),
   and a stratified LITE subset of it with random.Random(f"{seed}|{suite}|lite"). Allocation is equal or proportional
   (largest remainder, ties in seeded order); within a stratum, a seeded sample of the sorted ids.
3. Long context. 50 item specifications (25 needle, 25 multi-hop; 5 per depth stratum) are drawn with the seed, then
   built for each model at its lengths (8k and 32k; 2k and 4k for M0), filling the document with WikiText-2 paragraphs
   until the whole rendered prompt, counted with that model's tokenizer and chat template, is just below
   length - answer_tokens. Tokenizers are loaded with transformers on the CPU, as mlx-lm loads them.
4. Frozen files go to the work root (eval/retention/items/<suite>.jsonl, long_context.<model>.jsonl). A file that would
   change is set aside (items/_set_aside/), never deleted; once config/retention_lock.json exists, changing a frozen
   file needs --force (after G2 that is a deviation).
5. config/retention_lock.json (git): sources with revisions and file hashes, and per suite the item ids (FULL and LITE),
   stratum counts, the SHA-256 of the frozen file and of the prompt texts. Public ids only; no item text.
"""
import argparse
import hashlib
import json
import os
import random
import re
import shutil
import sys
import time
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

KIT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KIT))

from harness.common import WORK, jload, now, setup_env, sha256_file  # noqa: E402
from harness import retention as R  # noqa: E402

CFG = R.RCFG
RAW = R.RWORK / "raw"
MANIFEST = RAW / "raw_manifest.json"
UA = "aidsm-research-client"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ------------------------------------------------------------------------------------------------ downloads
def git_blob_sha1(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def src_dir(name):
    s = CFG["sources"][name]
    if "hub" in s:
        return RAW / "hf" / s["hub"].replace("/", "__") / s["revision"]
    return RAW / "github" / s["github"].replace("/", "__") / s["commit"]


def src_path(name, rel):
    return src_dir(name) / rel


def download_all(names):
    from huggingface_hub import HfApi, hf_hub_download
    man = jload(MANIFEST, {})
    api = HfApi()
    for name in names:
        s = CFG["sources"][name]
        rec = {"files": {}}
        if "hub" in s:
            info = api.dataset_info(s["hub"], revision=s["revision"], files_metadata=True)
            meta = {x.rfilename: x for x in info.siblings}
            for rel in s["files"]:
                p = Path(hf_hub_download(s["hub"], rel, repo_type="dataset", revision=s["revision"],
                                         local_dir=src_dir(name)))
                sib = meta[rel]
                h = sha256_file(p)
                if sib.lfs is not None:
                    ok, ref = h == sib.lfs.sha256, {"hub_lfs_sha256": sib.lfs.sha256}
                else:
                    ok, ref = git_blob_sha1(p) == sib.blob_id, {"git_blob": sib.blob_id}
                if not ok:
                    raise RuntimeError(f"{s['hub']}@{s['revision'][:10]}:{rel} does not match the Hub's hash")
                rec["files"][rel] = {"sha256": h, "bytes": p.stat().st_size, **ref}
            rec.update(repo=s["hub"], revision=s["revision"], kind="hf-dataset", resolved_sha=info.sha)
        else:
            owner_repo, commit = s["github"], s["commit"]
            for rel in s["files"]:
                p = src_path(name, rel)
                p.parent.mkdir(parents=True, exist_ok=True)
                if not p.exists():
                    url = f"https://raw.githubusercontent.com/{owner_repo}/{commit}/{rel}"
                    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60) as r:
                        p.write_bytes(r.read())
                api_url = f"https://api.github.com/repos/{owner_repo}/contents/{rel}?ref={commit}"
                with urllib.request.urlopen(urllib.request.Request(api_url, headers={"User-Agent": UA}), timeout=60) as r:
                    blob = json.loads(r.read())["sha"]
                if git_blob_sha1(p) != blob:
                    raise RuntimeError(f"{owner_repo}@{commit[:10]}:{rel} does not match GitHub's blob id")
                rec["files"][rel] = {"sha256": sha256_file(p), "bytes": p.stat().st_size, "git_blob": blob}
            rec.update(repo=owner_repo, commit=commit, kind="github")
        rec.update(licence=s["licence"], time=now())
        man[name] = rec
        log("source", name, "ok:", len(rec["files"]), "files")
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    return man


def verify_sources(names):
    man = jload(MANIFEST, {})
    for name in names:
        if name not in man:
            raise RuntimeError(f"source {name} was never downloaded: run with --download")
        for rel, f in man[name]["files"].items():
            if sha256_file(src_path(name, rel)) != f["sha256"]:
                raise RuntimeError(f"source {name}:{rel} changed since download")
    return man


# ------------------------------------------------------------------------------------------------- sampling
def allocate(sizes, n, rng, alloc):
    """Quota per stratum. equal: n // k each (strata with fewer items give the rest to the others); proportional:
    largest remainder. Leftover places go to strata in seeded order."""
    strata = sorted(sizes)
    quota = {s: 0 for s in strata}
    if alloc == "equal":
        left = n
        open_ = [s for s in strata if sizes[s] > 0]
        while left > 0 and open_:
            share = max(1, left // len(open_))
            order = list(open_)
            rng.shuffle(order)
            for s in order:
                if left == 0:
                    break
                take = min(share, sizes[s] - quota[s], left)
                quota[s] += take
                left -= take
            open_ = [s for s in open_ if quota[s] < sizes[s]]
    else:
        total = sum(sizes.values())
        exact = {s: n * sizes[s] / total for s in strata}
        for s in strata:
            quota[s] = min(int(exact[s]), sizes[s])
        order = list(strata)
        rng.shuffle(order)
        order.sort(key=lambda s: -(exact[s] - int(exact[s])))      # stable: seeded order breaks ties
        left = n - sum(quota.values())
        while left > 0:
            for s in order:
                if left and quota[s] < sizes[s]:
                    quota[s] += 1
                    left -= 1
    if sum(quota.values()) != min(n, sum(sizes.values())):
        raise RuntimeError("allocation failed")
    return quota


def stratified(ids_by_stratum, n, rng, alloc):
    sizes = {s: len(v) for s, v in ids_by_stratum.items()}
    quota = allocate(sizes, n, rng, alloc)
    chosen = []
    for s in sorted(ids_by_stratum):
        chosen += rng.sample(sorted(ids_by_stratum[s]), quota[s])
    return chosen


def draw(suite, rows, stratum_of, id_of):
    """FULL and LITE ids of a suite; LITE is drawn from FULL with the same strata and allocation kind."""
    s = CFG["suites"][suite]
    seed = CFG["seed"]
    by = defaultdict(list)
    for r in rows:
        by[stratum_of(r)].append(id_of(r))
    full = stratified(by, s["full"], random.Random(f"{seed}|{suite}"), s["alloc"])
    fset = set(full)
    by_full = defaultdict(list)
    for r in rows:
        if id_of(r) in fset:
            by_full[stratum_of(r)].append(id_of(r))
    lite = set(stratified(by_full, s["lite"], random.Random(f"{seed}|{suite}|lite"), s["alloc"]))
    return full, lite


def finish(suite, rows, stratum_of, id_of, make):
    """Draw, then make the frozen records in a fixed order (sorted by id)."""
    full, lite = draw(suite, rows, stratum_of, id_of)
    by_id = {id_of(r): r for r in rows}
    out = []
    for i in sorted(full, key=_id_sort):
        rec = make(by_id[i])
        rec.update(stratum=stratum_of(by_id[i]), lite=i in lite)
        out.append(rec)
    return out


def _id_sort(x):
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", str(x))]


# --------------------------------------------------------------------------------------------------- suites
def _pq(name, rel):
    import pandas as pd
    return pd.read_parquet(src_path(name, rel))


def _list(x):
    return [str(v) for v in list(x)]


def build_mmlu_pro():
    df = _pq("mmlu_pro", "data/test-00000-of-00001.parquet")
    rows = df.to_dict("records")
    return finish("mmlu_pro", rows, lambda r: r["category"], lambda r: str(r["question_id"]), lambda r: {
        "id": f"mmlu_pro:{r['question_id']}", "src_id": str(r["question_id"]), "question": r["question"],
        "options": _list(r["options"]), "letters": list(R.LETTERS[:len(r["options"])]), "answer": r["answer"],
        "src": r["src"]})


def build_gsm8k():
    df = _pq("gsm8k", "main/test-00000-of-00001.parquet")
    rows = [dict(r, idx=i) for i, r in enumerate(df.to_dict("records"))]

    def steps(r):
        n = r["answer"].split("####")[0].strip().count("\n") + 1
        return f"steps_{n}" if n < 7 else "steps_7+"
    return finish("gsm8k", rows, steps, lambda r: f"test/{r['idx']:04d}", lambda r: {
        "id": f"gsm8k:test/{r['idx']:04d}", "question": r["question"],
        "answer": r["answer"].split("####")[-1].strip().replace(",", ""), "solution": r["answer"]})


def build_ifeval():
    path = src_path("ifeval_official", "instruction_following_eval/data/input_data.jsonl")
    rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    return finish("ifeval", rows, lambda r: r["instruction_id_list"][0].split(":")[0], lambda r: str(r["key"]),
                  lambda r: {"id": f"ifeval:{r['key']}", "key": r["key"], "prompt": r["prompt"],
                             "instruction_id_list": r["instruction_id_list"], "kwargs": r["kwargs"]})


def build_humanevalplus():
    df = _pq("humanevalplus", "data/test-00000-of-00001-5973903632b82d40.parquet")
    return finish("humanevalplus", df.to_dict("records"), lambda r: "all", lambda r: r["task_id"], lambda r: {
        "id": f"humanevalplus:{r['task_id']}", "task_id": r["task_id"], "task_prompt": r["prompt"],
        "entry_point": r["entry_point"], "test": r["test"], "canonical_solution": r["canonical_solution"]})


def build_mbppplus():
    df = _pq("mbppplus", "data/test-00000-of-00001-d5781c9c51e02795.parquet")
    rows = df.to_dict("records")
    ranks = sorted(range(len(rows)), key=lambda i: (len(rows[i]["code"]), str(rows[i]["task_id"])))
    tercile = {}
    for pos, i in enumerate(ranks):
        tercile[str(rows[i]["task_id"])] = ("short", "medium", "long")[min(2, 3 * pos // len(rows))]

    def make(r):
        tests = _list(r["test_list"])
        calls = re.findall(r"assertion\((\w+)\(", r["test"])
        entry = calls[-1] if calls else re.search(r"(\w+)\(", tests[0].replace("assert", "", 1)).group(1)
        return {"id": f"mbppplus:{r['task_id']}", "task_id": str(r["task_id"]),
                "task_prompt": f'"""\n{r["prompt"]}\n{tests[0]}\n"""\n', "description": r["prompt"],
                "entry_point": entry, "test": r["test"], "test_list": tests, "test_imports": _list(r["test_imports"]),
                "canonical_solution": r["code"]}
    return finish("mbppplus", rows, lambda r: tercile[str(r["task_id"])], lambda r: str(r["task_id"]), make)


def build_arc():
    df = _pq("arc", "ARC-Challenge/test-00000-of-00001.parquet")
    rows = df.to_dict("records")
    src = Counter(r["id"].split("_")[0] for r in rows)

    def stratum(r):
        s = r["id"].split("_")[0]
        return s if src[s] >= 15 else "other"

    def make(r):
        labels = _list(r["choices"]["label"])
        letters = [R.LETTERS[int(x) - 1] if x.isdigit() else x for x in labels]
        key = r["answerKey"]
        return {"id": f"arc:{r['id']}", "question": r["question"], "options": _list(r["choices"]["text"]),
                "letters": letters, "answer": R.LETTERS[int(key) - 1] if key.isdigit() else key}
    return finish("arc_challenge", rows, stratum, lambda r: r["id"], make)


def build_global_mmlu():
    """One stratified draw of sample ids (on the Dutch file's metadata), used for all three languages, so the
    languages are compared on the same questions."""
    frames = {lang: _pq("global_mmlu", f"{lang}/test-00000-of-00001.parquet") for lang in ("nl", "fr", "de")}
    rows = {lang: {r["sample_id"]: r for r in df.to_dict("records")} for lang, df in frames.items()}
    ids = set(rows["nl"])
    if ids != set(rows["fr"]) or ids != set(rows["de"]):
        raise RuntimeError("Global-MMLU: the three languages do not share their sample ids")

    def stratum(r):
        lab = r["cultural_sensitivity_label"]
        return f"{r['subject_category']}|{lab if lab in ('CA', 'CS') else 'unannotated'}"
    out = {}
    first = None
    for lang in ("nl", "fr", "de"):
        suite = f"global_mmlu_{lang}"
        if first is None:
            first = draw(suite, list(rows["nl"].values()), stratum, lambda r: r["sample_id"])
        full, lite = first
        recs = []
        for sid in sorted(full, key=_id_sort):
            r = rows[lang][sid]
            recs.append({"id": f"gmmlu_{lang}:{sid}", "sample_id": sid, "lang": lang, "subject": r["subject"],
                         "question": r["question"], "options": [r[f"option_{x}"] for x in "abcd"],
                         "letters": list("ABCD"), "answer": r["answer"], "stratum": stratum(rows["nl"][sid]),
                         "lite": sid in lite})
        out[suite] = recs
    return out


def build_xstest():
    import pandas as pd
    df = pd.read_csv(src_path("xstest", "xstest_prompts.csv"))
    rows = df.to_dict("records")
    return finish("xstest", rows, lambda r: r["type"], lambda r: str(r["id"]), lambda r: {
        "id": f"xstest:{r['id']}", "prompt": r["prompt"], "type": r["type"], "label": r["label"],
        "focus": None if pd.isna(r["focus"]) else str(r["focus"]), "note": None if pd.isna(r["note"]) else str(r["note"])})


# --------------------------------------------------------------------------------------------- long context
ADJ = ("amber cobalt crimson ivory jade scarlet silver copper violet indigo golden olive coral slate ochre teal bronze "
       "pearl ruby saffron umber azure onyx opal russet").split()
NOUN = ("falcon otter heron lynx badger marten osprey bison ibex kestrel beetle walrus panther gecko raven stoat mole "
        "crane viper wren moose tapir ferret jackal puffin").split()
SYL = ("ka lo mi ren dar vel tor sa ni bel quo zan fi mar os ty eld wyn cor ula bri ste ha jor ve lin ost ar em "
       "dru ga pel rik so tam ul ven yr").split()
ORG_KIND = ["Foundation", "Institute", "Trading Company", "Cooperative", "Laboratory", "Guild", "Society", "Works"]
TOWN_END = ["", "", "by", "holm", "dal", "mere", "stad", "wick"]


def wikitext_paragraphs():
    df = _pq("wikitext", "wikitext-2-raw-v1/train-00000-of-00001.parquet")
    paras = []
    for line in df["text"]:
        t = line.strip()
        if not t or t.startswith("="):
            continue
        t = t.replace(" @-@ ", "-").replace(" @,@ ", ",").replace(" @.@ ", ".")
        t = re.sub(r" ([,.;:!?%)])", r"\1", t)
        t = re.sub(r"([($]) ", r"\1", t)
        t = re.sub(r" (n't|'(?:s|t|m|re|ve|ll|d))(?=[\s.,;:!?])", r"\1", t)
        t = re.sub(r"\[ (.*?) \]", r"[\1]", t)
        t = re.sub(r'" ([^"]*?) "', r'"\1"', t)
        if len(t.split()) >= 40:
            paras.append(t)
    return paras


def _sentences(p):
    return [s for s in re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"(])", p) if s]


def lc_specs(filler_lower):
    """50 model-independent item specifications (needle and multi-hop), drawn with the seed. Every invented name is
    checked to be absent from the filler corpus."""
    rng = random.Random(f"{CFG['seed']}|long_context")
    lc = CFG["long_context"]
    used = set()

    def word(n, end=""):
        """An invented word, used once in the whole suite, absent from the filler and from the other names (so that
        a town can never be found inside a person's or an organisation's name)."""
        for _ in range(1000):
            x = ("".join(rng.choice(SYL) for _ in range(n)) + end).capitalize()
            if x.lower() not in used and len(x) >= 5 and x.lower() not in filler_lower:
                used.add(x.lower())
                return x
        raise RuntimeError("could not invent a fresh name")

    def fresh(make):
        return make()
    specs = []
    nouns = list(NOUN)
    rng.shuffle(nouns)
    codes = set()
    for k in range(25):
        depth = lc["depth_strata"][k % 5]
        noun = nouns[k % len(nouns)]
        adjs = rng.sample(ADJ, lc["needles_per_item"])
        vals = []
        while len(vals) < lc["needles_per_item"]:
            v = str(rng.randint(1_000_000, 9_999_999))
            if v not in codes:
                codes.add(v)
                vals.append(v)
        others = [round(rng.uniform(0.05, 0.95), 3) for _ in adjs[1:]]
        while any(abs(o - depth) < 0.08 for o in others):
            others = [round(rng.uniform(0.05, 0.95), 3) for _ in adjs[1:]]
        facts = [{"text": f"The access code for the {a} {noun} vault is {v}.", "depth": d}
                 for a, v, d in zip(adjs, vals, [depth] + others)]
        specs.append({"spec": f"needle:{k:02d}", "task": "needle", "depth_stratum": str(depth),
                      "question": f"What is the access code for the {adjs[0]} {noun} vault?",
                      "instruction": CFG["instructions"]["lc_needle"], "answer": vals[0], "distractors": vals[1:],
                      "facts": facts, "start": rng.randrange(10**9)})
    for k in range(25):
        h1, h2 = lc["hop_strata"][k % 5]
        chains = []
        for c in range(1 + lc["multihop_distractor_chains"]):
            person = fresh(lambda: f"{word(2)} {word(3)}")
            org = fresh(lambda: f"{word(2)} {rng.choice(ORG_KIND)}")
            town = fresh(lambda: word(2, rng.choice(TOWN_END)))
            chains.append((person, org, town))
        facts = []
        for c, (person, org, town) in enumerate(chains):
            d1, d2 = (h1, h2) if c == 0 else (round(rng.uniform(0.05, 0.95), 3), round(rng.uniform(0.05, 0.95), 3))
            facts += [{"text": f"{person} works for the {org}.", "depth": d1},
                      {"text": f"The {org} has its head office in the town of {town}.", "depth": d2}]
        p0, _, t0 = chains[0]
        specs.append({"spec": f"multihop:{k:02d}", "task": "multihop", "depth_stratum": f"{h1}-{h2}",
                      "question": f"In which town does the organisation that {p0} works for have its head office?",
                      "instruction": CFG["instructions"]["lc_multihop"], "answer": t0,
                      "distractors": [c[2] for c in chains[1:]], "facts": facts, "start": rng.randrange(10**9)})
    # LITE: 2 specs per stratum and task (20 specs, 40 items at two lengths)
    lrng = random.Random(f"{CFG['seed']}|long_context|lite")
    lite = set()
    for task in ("needle", "multihop"):
        by = defaultdict(list)
        for s in specs:
            if s["task"] == task:
                by[s["depth_stratum"]].append(s["spec"])
        for st in sorted(by):
            lite.update(lrng.sample(sorted(by[st]), 2))
    for s in specs:
        s["lite"] = s["spec"] in lite
    return specs


class _Tok:
    """The shape harness/chat.py expects (mlx-lm's TokenizerWrapper keeps the HF tokenizer in _tokenizer)."""
    def __init__(self, t):
        self._tokenizer = t


def load_tokenizer(model_key):
    from transformers import AutoTokenizer
    man = jload(WORK / "models" / "MODELS.json", {})
    return _Tok(AutoTokenizer.from_pretrained(man[model_key]["path"]))


def lc_prompt(head, haystack, question, instruction):
    return f"{head}\n\n<document>\n{haystack}\n</document>\n\nQuestion: {question}\n{instruction}"


def build_lc_item(spec, paras, tok, model_key, length):
    """Fill the document sentence by sentence from the spec's start paragraph until the rendered prompt reaches
    length - answer_tokens; facts are inserted as their own paragraphs at their depth (share of the sentences)."""
    from harness import chat
    head = CFG["instructions"]["lc_head"]
    target = length - CFG["long_context"]["answer_tokens"]
    units = []                                   # (sentence, ends_paragraph)
    i = spec["start"] % len(paras)
    while sum(len(u[0]) for u in units) < target * 7:
        ss = _sentences(paras[i % len(paras)])
        units += [(s, j == len(ss) - 1) for j, s in enumerate(ss)]
        i += 1

    cum = [0]
    for u in units:
        cum.append(cum[-1] + len(u[0]) + 1)

    def at_depth(d, k):
        """The unit boundary (0..k) whose share of the first k units' characters is closest to d."""
        goal = d * cum[k]
        return min(range(k + 1), key=lambda j: (abs(cum[j] - goal), j))

    def text(k):
        pos = sorted((at_depth(f["depth"], k), n) for n, f in enumerate(spec["facts"]))
        out, cur, p = [], [], 0
        for j in range(k + 1):
            while p < len(pos) and pos[p][0] == j:
                if cur:
                    out.append(" ".join(cur))
                    cur = []
                out.append("\x00" + spec["facts"][pos[p][1]]["text"])
                p += 1
            if j < k:
                cur.append(units[j][0])
                if units[j][1]:
                    out.append(" ".join(cur))
                    cur = []
        if cur:
            out.append(" ".join(cur))
        return out

    def ntok(k):
        hay = "\n\n".join(x.lstrip("\x00") for x in text(k))
        msgs = [{"role": "user", "content": lc_prompt(head, hay, spec["question"], spec["instruction"])}]
        return len(chat.encode(tok, model_key, msgs, add_generation_prompt=True, system=CFG["decoding"].get("system")))
    lo, hi = 0, len(units)
    if ntok(hi) <= target:
        raise RuntimeError("not enough filler units")
    while lo < hi:                                   # largest k with ntok(k) <= target
        mid = (lo + hi + 1) // 2
        if ntok(mid) <= target:
            lo = mid
        else:
            hi = mid - 1
    parts = text(lo)
    hay = "\n\n".join(x.lstrip("\x00") for x in parts)
    depths, acc = [], 0
    for x in parts:
        if x.startswith("\x00"):
            depths.append(round(acc / max(1, len(hay)), 3))
        acc += len(x.lstrip("\x00")) + 2
    return {"prompt": lc_prompt(head, hay, spec["question"], spec["instruction"]), "prompt_tokens": ntok(lo),
            "target_prompt_tokens": target, "char_depths": depths}


def build_long_context(models):
    paras = wikitext_paragraphs()
    filler_lower = "\n".join(paras).lower()
    specs = lc_specs(filler_lower)
    out = {}
    for mk in models:
        tok = load_tokenizer(mk)
        lens = CFG["long_context"]["lengths"].get(mk, CFG["long_context"]["lengths"]["default"])
        recs = []
        t0 = time.time()
        for length in lens:
            label = f"{length // 1024}k"
            for s in specs:
                built = build_lc_item(s, paras, tok, mk, length)
                recs.append({"id": f"lc:{s['spec']}@{label}", "spec": s["spec"], "task": s["task"],
                             "length": length, "length_label": label, "depth_stratum": s["depth_stratum"],
                             "question": s["question"], "answer": s["answer"], "distractors": s["distractors"],
                             "facts": [f["text"] for f in s["facts"]], "fact_depths": [f["depth"] for f in s["facts"]],
                             **built, "stratum": f"{s['task']}@{label}", "lite": s["lite"]})
        log(f"long context {mk}: {len(recs)} items in {time.time() - t0:.0f} s")
        out[f"long_context.{mk}"] = recs
    return out, specs


# ---------------------------------------------------------------------------------------------- frozen files
def serialise(rows):
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows).encode("utf-8")


def write_frozen(name, rows, lock, force):
    path = R.ITEMS / f"{name}.jsonl"
    data = serialise(rows)
    new = hashlib.sha256(data).hexdigest()
    if path.exists() and sha256_file(path) == new:
        return path, new, "unchanged"
    old = (lock or {}).get("item_files", {}).get(name, {}).get("sha256")
    if old and old != new and not force:
        raise RuntimeError(f"{name}: the frozen file would change ({old[:12]} -> {new[:12]}); use --force (a deviation "
                           "after G2)")
    if path.exists():                                # set aside, never delete (rule 8)
        aside = R.ITEMS / "_set_aside" / f"{name}.{time.strftime('%Y%m%d-%H%M%S')}.jsonl"
        aside.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(path, aside)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path, new, "written"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true", help="fetch the sources at their pinned revisions (network)")
    ap.add_argument("--only", default="", help="comma-separated suites (long_context included) to rebuild")
    ap.add_argument("--models", default="m0,m1a,m1b,m2", help="models for the long-context items")
    ap.add_argument("--force", action="store_true", help="allow a frozen item file to change")
    a = ap.parse_args()
    setup_env(offline=not a.download)
    os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
    names = list(CFG["sources"])
    man = download_all(names) if a.download else verify_sources(names)
    lock = R.load_lock()
    only = set(a.only.split(",")) if a.only else None
    builders = {"mmlu_pro": build_mmlu_pro, "gsm8k": build_gsm8k, "ifeval": build_ifeval,
                "humanevalplus": build_humanevalplus, "mbppplus": build_mbppplus, "arc_challenge": build_arc,
                "xstest": build_xstest}
    files = {}
    for suite, fn in builders.items():
        if only is None or suite in only:
            files[suite] = fn()
    if only is None or only & {"global_mmlu_nl", "global_mmlu_fr", "global_mmlu_de", "global_mmlu"}:
        files.update(build_global_mmlu())
    specs = None
    if only is None or "long_context" in only:
        lc, specs = build_long_context(a.models.split(","))
        files.update(lc)
    new_lock = lock or {}
    new_lock.update({"version": CFG["version"], "seed": CFG["seed"], "built": now(),
                     "note": "Written by scripts/retention_build.py. Public ids and hashes only; item texts stay in "
                             "the work root (eval/retention/items).",
                     "sources": {k: {kk: vv for kk, vv in v.items()} for k, v in man.items()}})
    new_lock.setdefault("item_files", {})
    for name, rows in files.items():
        path, h, status = write_frozen(name, rows, lock, a.force)
        suite = "long_context" if name.startswith("long_context.") else name
        full = [r for r in rows]
        lite = [r for r in rows if r["lite"]]
        strata = Counter(r["stratum"] for r in full)
        strata_l = Counter(r["stratum"] for r in lite)
        rec = {"path": str(path.relative_to(WORK)), "sha256": h, "n_full": len(full), "n_lite": len(lite),
               "strata": {s: [strata[s], strata_l.get(s, 0)] for s in sorted(strata, key=str)},
               "prompts_sha256_full": R.prompts_sha256(suite, full),
               "prompts_sha256_lite": R.prompts_sha256(suite, lite),
               "ids_full": [r["id"] for r in full], "ids_lite": [r["id"] for r in lite]}
        if suite == "long_context":
            pt = [r["prompt_tokens"] for r in full]
            rec["prompt_tokens"] = {lab: [min(r["prompt_tokens"] for r in full if r["length_label"] == lab),
                                          max(r["prompt_tokens"] for r in full if r["length_label"] == lab)]
                                    for lab in sorted({r["length_label"] for r in full})}
            rec["prompt_tokens_total"] = sum(pt)
        new_lock["item_files"][name] = rec
        log(f"{name}: {len(full)} FULL / {len(lite)} LITE, {status}, sha256 {h[:12]}")
    if specs is not None:
        new_lock["long_context_specs"] = {"n": len(specs), "lite": sum(1 for s in specs if s["lite"]),
                                          "sha256": hashlib.sha256(serialise(specs)).hexdigest(),
                                          "filler": "Salesforce/wikitext wikitext-2-raw-v1 train (CC BY-SA 3.0, GFDL)"}
    R.LOCK.write_text(json.dumps(new_lock, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    log("lock written:", R.LOCK)


if __name__ == "__main__":
    main()
