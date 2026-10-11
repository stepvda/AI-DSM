#!/bin/bash
set -e
cd "$(dirname "$0")"
python3 extract2.py raw raw2 rawhf | tail -1
python3 classify.py | head -1
python3 curate.py | head -1
awk -F'\t' 'NR>1{print $1}' curated.tsv > curated_emails.txt
python3 verify2.py curated_emails.txt | tail -1
python3 confirm.py curated_emails.txt | tail -1
python3 names.py > /dev/null
python3 fixnames.py | tail -1
python3 matchnames.py | head -1
python3 infernames.py | head -1
python3 leaders2.py
python3 leaders3.py
python3 - <<'PY'
import json, re
d = json.load(open("leaders3.json"))
BAD = re.compile(r"\b(Vice|Deputy|Acting|Senior|Executive|Former|Interim|Corporate|Appointed|Professor|Researcher|Committee|Network|Community|Momentum|Institute|Alliance|Systems|Biopharma|Biosciences|Labs?|Inc|LLC|Ltd|GmbH|Corp|Company|Technologies|Group|Holdings|Ventures|Partners|Capital|Global|Health|Bank|AI|Tech)\b")
out = {k: [c for c in v if not BAD.search(c["name"]) and len(c["name"].split()) >= 2] for k, v in d.items()}
out = {k: v for k, v in out.items() if v}
json.dump(out, open("leaders4.json", "w"), indent=1, ensure_ascii=False)
print("leaders:", sum(len(v) for v in out.values()))
PY
python3 build_v2.py
