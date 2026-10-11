#!/bin/bash
id="$1"
[ -s "html/$id.html" ] && exit 0
curl -sSL --max-time 45 -A "Mozilla/5.0 (research)" "https://arxiv.org/html/$id" -o "html/$id.html" 2>/dev/null
[ -s "html/$id.html" ] || rm -f "html/$id.html"
