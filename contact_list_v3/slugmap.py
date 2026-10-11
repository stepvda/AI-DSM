PATHS_A = ["", "/contact", "/contact-us", "/contacts", "/about", "/about-us", "/imprint", "/impressum", "/legal", "/legal-notice", "/privacy", "/privacy-policy", "/terms", "/press", "/media", "/newsroom", "/.well-known/security.txt", "/careers", "/team", "/people", "/security"]
PATHS_B = ["/press", "/press-inquiries", "/media", "/media-inquiries", "/newsroom", "/news", "/about/contact", "/company/contact", "/contact-sales", "/sales", "/partners", "/partnerships", "/research", "/research/contact", "/investors", "/investor-relations", "/privacy-policy", "/privacy-notice", "/legal/privacy", "/legal/terms", "/data-protection", "/gdpr", "/dpo", "/trust", "/trust-center", "/security-policy", "/vulnerability-disclosure", "/responsible-disclosure", "/bug-bounty", "/ethics", "/responsible-ai", "/safety", "/support", "/help", "/faq", "/imprint", "/impressum", "/legal-notice", "/mentions-legales", "/aviso-legal", "/en/contact", "/en/imprint", "/grants", "/academic", "/education", "/for-researchers", "/careers/contact", "/leadership", "/management", "/our-team", "/about/team", "/about/leadership"]

def _slug(p):
    import re
    s = re.sub(r"[^A-Za-z0-9]", "_", p).strip("_")
    return s or "home"

SLUG2PATH = {}
for p in PATHS_A + PATHS_B:
    SLUG2PATH.setdefault(_slug(p), p)

def url_for(domain, slug):
    return "https://" + domain + SLUG2PATH.get(slug, "/" + slug.replace("_", "-"))
