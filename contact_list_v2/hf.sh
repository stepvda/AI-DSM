#!/bin/bash
# hf.sh <hf_org> — model card READMEs + org page for a Hugging Face organization
o="$1"
UA="Mozilla/5.0 (compatible; contact-research/1.0)"
mkdir -p rawhf
curl -sSL --max-time 20 -A "$UA" "https://huggingface.co/api/models?author=${o}&sort=downloads&direction=-1&limit=40" -o "rawhf/${o}__list.json" 2>/dev/null
for m in $(python3 -c "
import json,sys
try:
    d=json.load(open('rawhf/${o}__list.json'))
    print('\n'.join(x['id'] for x in d))
except Exception: pass
"); do
  slug=$(echo "$m" | tr '/' '_')
  curl -sSL --max-time 20 -A "$UA" "https://huggingface.co/${m}/raw/main/README.md" -o "rawhf/${slug}.md" 2>/dev/null
done
curl -sSL --max-time 20 -A "$UA" "https://huggingface.co/${o}" -o "rawhf/${o}__org.html" 2>/dev/null
