#!/usr/bin/env python3
"""
Compose LIKELY work addresses for named model builders, for companies whose address convention is
publicly documented and consistent. Input is public bibliographic data only (arXiv author lists).
Every row is marked unverified; collisions (several people -> one address) are flagged.
Writes to file; prints counts only.
"""
import json, re, unicodedata, collections

# style, domain, basis, confidence
CONVENTIONS = {
    "Microsoft AI":     ("first.last", "microsoft.com", "Microsoft's published corporate convention is firstname.lastname@microsoft.com", "medium"),
    "IBM":              ("first.last", "ibm.com", "IBM's published corporate convention is firstname.lastname@ibm.com", "medium"),
    "ByteDance (Seed)": ("first.last", "bytedance.com", "firstname.lastname@bytedance.com appears throughout ByteDance Seed's own publications", "medium"),
    "Meituan":          ("first.last", "meituan.com", "firstname.lastname@meituan.com is the convention in Meituan LongCat publications", "low"),
    "Anthropic":        ("first", "anthropic.com", "Anthropic uses firstname@anthropic.com", "medium"),
    "Mistral AI":       ("first", "mistral.ai", "Mistral uses firstname@mistral.ai (e.g. the published peter@mistral.ai)", "medium"),
    "Cohere":           ("first", "cohere.com", "Cohere uses firstname@cohere.com", "low"),
    "Apple":            ("flast", "apple.com", "Apple's convention is first-initial + surname (e.g. tcook@apple.com)", "medium"),
    "Fraunhofer IAIS":  ("first.last", "iais.fraunhofer.de", "Fraunhofer publishes firstname.lastname@iais.fraunhofer.de for staff", "medium"),
    "Barcelona Supercomputing Center": ("first.last", "bsc.es", "BSC publishes firstname.lastname@bsc.es for staff", "medium"),
    "Unbabel":          ("first.last", "unbabel.com", "standard European corporate convention", "low"),
}

def asc(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z]", "", s.lower())

def build(name, style):
    toks = [asc(p) for p in re.split(r"\s+", name.strip()) if asc(p)]
    if len(toks) < 2:
        return None
    f, l = toks[0], toks[-1]
    if len(f) < 2 or len(l) < 2:
        return None
    return {"first.last": f"{f}.{l}", "first": f, "flast": f"{f[0]}{l}"}.get(style)

people = json.load(open("keypeople.json"))
existing = {e.strip().lower() for e in open("existing_all.txt") if e.strip()}

groups = collections.defaultdict(list)
for org, (style, domain, basis, conf) in CONVENTIONS.items():
    for p in people.get(org, []):
        local = build(p["name"], style)
        if not local:
            continue
        groups[(f"{local}@{domain}", org)].append(p)

rows = []
for (email, org), ps in groups.items():
    if email in existing:
        continue
    style, domain, basis, conf = CONVENTIONS[org]
    ps = sorted(ps, key=lambda p: (-p["count"], p["name"]))
    ambiguous = len(ps) > 1
    rows.append({
        "email": email, "org": org,
        "name": ps[0]["name"],
        "also": [p["name"] for p in ps[1:4]],
        "models": sorted({m for p in ps for m in p["models"]})[:4],
        "papers": sorted({q for p in ps for q in p["papers"]})[:3],
        "count": ps[0]["count"],
        "style": style, "basis": basis,
        "confidence": ("low" if ambiguous else conf),
        "ambiguous": ambiguous,
    })
rows.sort(key=lambda r: (r["org"].lower(), -r["count"], r["email"]))
json.dump(rows, open("composed.json", "w"), indent=0, ensure_ascii=False)

by = collections.Counter(r["org"] for r in rows)
amb = sum(1 for r in rows if r["ambiguous"])
print(f"composed (unverified) addresses: {len(rows)}   ambiguous (shared by 2+ people): {amb}")
for o, n in by.most_common():
    print(f"   {o:34s} {n}")
