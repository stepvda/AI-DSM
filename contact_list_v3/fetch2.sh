#!/bin/bash
# fetch2.sh <domain> — deeper corporate contact routes (press/IR/partnerships/privacy/security)
d="$1"
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
paths=("/press" "/press-inquiries" "/media" "/media-inquiries" "/newsroom" "/news" "/about/contact" "/company/contact" "/contact-sales" "/sales" "/partners" "/partnerships" "/research" "/research/contact" "/investors" "/investor-relations" "/privacy-policy" "/privacy-notice" "/legal/privacy" "/legal/terms" "/data-protection" "/gdpr" "/dpo" "/trust" "/trust-center" "/security-policy" "/vulnerability-disclosure" "/responsible-disclosure" "/bug-bounty" "/ethics" "/responsible-ai" "/safety" "/support" "/help" "/faq" "/imprint" "/impressum" "/legal-notice" "/mentions-legales" "/aviso-legal" "/en/contact" "/en/imprint" "/grants" "/academic" "/education" "/for-researchers" "/careers/contact" "/leadership" "/management" "/our-team" "/about/team" "/about/leadership")
for p in "${paths[@]}"; do
  slug=$(echo "$p" | tr -c 'A-Za-z0-9' '_' | sed 's/^_*//;s/_*$//')
  out="raw2/${d}__${slug}.html"
  [ -s "$out" ] && continue
  code=$(curl -sSL --max-time 20 --compressed -A "$UA" -w '%{http_code}' "https://${d}${p}" -o "$out" 2>/dev/null)
  if [ "$code" != "200" ]; then rm -f "$out"; fi
done
