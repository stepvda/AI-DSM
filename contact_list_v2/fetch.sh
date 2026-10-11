#!/bin/bash
# fetch.sh <domain> — grab likely contact-bearing pages into raw/<domain>__<slug>.html
d="$1"
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
paths=("" "/contact" "/contact-us" "/contacts" "/about" "/about-us" "/imprint" "/impressum" "/legal" "/legal-notice" "/privacy" "/privacy-policy" "/terms" "/press" "/media" "/newsroom" "/.well-known/security.txt" "/careers" "/team" "/people" "/security")
for p in "${paths[@]}"; do
  slug=$(echo "$p" | tr -c 'A-Za-z0-9' '_' | sed 's/^_*//;s/_*$//')
  [ -z "$slug" ] && slug="home"
  out="raw/${d}__${slug}.html"
  [ -s "$out" ] && continue
  curl -sSL --max-time 25 --compressed -A "$UA" "https://${d}${p}" -o "$out" 2>/dev/null
  [ -s "$out" ] || rm -f "$out"
done
