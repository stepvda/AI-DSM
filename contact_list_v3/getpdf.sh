#!/bin/bash
id="$1"
[ -s "pdf/$id.pdf" ] && exit 0
curl -sSL --max-time 90 --max-filesize 40000000 -A "Mozilla/5.0 (research)" "https://arxiv.org/pdf/$id" -o "pdf/$id.pdf" 2>/dev/null
[ -s "pdf/$id.pdf" ] || rm -f "pdf/$id.pdf"
