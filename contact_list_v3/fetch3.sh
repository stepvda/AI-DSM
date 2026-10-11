#!/bin/bash
# fetch3.sh <domain> — regional / secondary contact routes
d="$1"
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
paths=("/en/contact-us" "/de/kontakt" "/kontakt" "/contact/sales" "/company" "/company/about" "/about/company" "/press-kit" "/media-kit" "/about/press" "/news/press" "/support/contact" "/help/contact" "/contact/support" "/legal/imprint" "/legal/impressum" "/site/imprint" "/policies" "/policies/privacy" "/policies/terms" "/transparency" "/about/policies" "/eu-representative" "/data-request" "/subject-access-request" "/copyright" "/report" "/abuse" "/brand" "/brand-guidelines" "/affiliates" "/resellers" "/become-a-partner" "/partners/apply" "/academic-program" "/research-program" "/researchers" "/startups" "/customers/contact" "/contact-us/sales" "/enterprise/contact" "/demo" "/request-demo" "/book-a-demo" "/jp/contact" "/ja/contact" "/kr/contact" "/ko/contact" "/cn/contact" "/zh/contact" "/fr/contact" "/es/contacto" "/it/contatti" "/pt/contato" "/security.txt")
for p in "${paths[@]}"; do
  slug=$(echo "$p" | tr -c 'A-Za-z0-9' '_' | sed 's/^_*//;s/_*$//')
  out="raw2/${d}__${slug}.html"
  [ -s "$out" ] && continue
  code=$(curl -sSL --max-time 18 --compressed -A "$UA" -w '%{http_code}' "https://${d}${p}" -o "$out" 2>/dev/null)
  [ "$code" = "200" ] || rm -f "$out"
done
