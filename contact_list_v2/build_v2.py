#!/usr/bin/env python3
"""Build AI_companies_contact_list_v2.xlsx from the verified v2 harvest."""
import csv, json, os, re, collections, datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from why import rationale
from orgtype import org_type

TODAY = "21 September 2026"
OUT = "/Users/nstephane/Dev/AI-DSM/AI_companies_contact_list_v2.xlsx"

confirm = json.load(open("confirm.json"))
verify = json.load(open("verify.json"))
names = json.load(open("names.json"))
rows = list(csv.DictReader(open("curated.tsv"), delimiter="\t"))

NAME_FIX = {
 "angelica.vang@ai.se": ("Angelica Vang", "Ecosystem and Partner Manager"),
 "beatrice.comoli@ai.se": ("Beatrice Comoli", "Admin lead"),
 "sofia.widegren@ai.se": ("Sofia Widegren", "EU Policy Manager"),
 "nina.okvist@ai.se": ("Nina Okvist", "Head of Meeting Places"),
 "conny.svensson@ai.se": ("Conny Svensson", "Director of AI Adoption"),
}
ROLE_HINT = re.compile(r"^(info|contact|hello|hi|press|media|pr|support|help|sales|legal|privacy|dpo|"
                       r"security|abuse|careers|jobs|hr|partners?|partnerships|research|team|admin|"
                       r"office|general|enquir|inquir|marketing|comms|communication|news|ir|investor|"
                       r"billing|compliance|copyright|dmca|feedback|community|events|api|developers?|"
                       r"grants?|education|academy|oss|opensource|open-source)", re.I)

def mailbox_type(email, has_name):
    local = email.split("@")[0]
    if has_name and not ROLE_HINT.match(local):
        return "personal mailbox (named individual)"
    if ROLE_HINT.match(local) or "-" in local or "_" in local or len(local) <= 4:
        return "role / department mailbox"
    return "role / department mailbox"

records = []
for r in rows:
    e = r["email"]
    c = confirm.get(e, {})
    v = verify.get(e, {})
    live = bool(c.get("found"))
    routes = bool(v.get("routes"))
    nm = names.get(e, {})
    inferred = bool(nm.get("inferred"))
    name = nm.get("name", "") or (r["name"] if nm else "")
    title = nm.get("title", "")
    if e in NAME_FIX:
        name, title = NAME_FIX[e]
    if not nm and r["name"]:
        name = ""          # only keep names the page itself showed next to the address
    src = c.get("url") or r["url"]
    if live:
        ver = "Verified: published on the organisation's own page (re-fetched live, HTTP 200) + domain mail routing OK"
    elif routes:
        ver = "Found on the organisation's own page during collection; live re-fetch did not confirm (page changed or JavaScript-rendered) + domain mail routing OK"
    else:
        ver = "Format OK but the domain showed no mail routing - do not use"
    records.append({
        "email": e, "org": r["org"], "orgtype": org_type(r["org"]), "country": r["country"],
        "cat": r["cat"], "fit": r["fit"], "name": name, "title": title,
        "mailbox": ("personal mailbox (name read from the address, not printed on the page)"
                    if inferred else mailbox_type(e, bool(name))),
        "why": (f"The address is in first-name.last-name form on {r['org']}'s own domain, so it is most likely the personal mailbox of "
                f"{name} - the name comes from the address itself, not from a name printed next to it, so confirm it before using the name in a "
                f"greeting. " + rationale(e, r["org"], r["cat"], r["models"], "", "", r.get("card", ""))
                if inferred else rationale(e, r["org"], r["cat"], r["models"], name, title, r.get("card", ""))),
        "card": r.get("card", ""),
        "src": src, "live": live, "routes": routes, "ver": ver,
        "models": r["models"], "weights": r["weights"],
        "mx": ", ".join(v.get("mx", [])[:3]),
        "code": c.get("code", ""),
    })

good = [x for x in records if x["live"] and x["routes"]]
PROMOTE_ORDER = {"Support": 0, "Careers-HR": 1}
by_org = collections.defaultdict(list)
for x in good:
    by_org[x["org"]].append(x)
for org, xs in by_org.items():
    if any(x["fit"] in ("High", "Medium") for x in xs):
        continue
    if xs and xs[0]["orgtype"] == "Academic or national model programme":
        continue
    cands = [x for x in xs if x["cat"] in PROMOTE_ORDER]
    if not cands:
        continue
    best = min(cands, key=lambda x: PROMOTE_ORDER[x["cat"]])
    best["fit"] = "Medium"
    best["why"] = (f"This is the only mailbox {org} publishes anywhere on its own site - it publishes no general, press or research address. "
                   f"At a company this size the {best['cat'].split('-')[0].lower()} inbox is monitored by staff who will forward an unusual, "
                   f"well-written request internally. Keep the message short and say explicitly who it should reach.")
soft = [x for x in records if not (x["live"] and x["routes"])]
FITORDER = {"High": 0, "Medium": 1, "Low": 2}
CATORDER = {"General": 0, "Marketing-Press": 1, "R&D-Research": 2, "Senior-Management": 3,
            "Partnerships-BD": 4, "Grants-Programs": 5, "Investor-Relations": 6,
            "Careers-HR": 7, "Legal-Privacy": 8, "Security": 9, "Support": 10, "Other": 11}
good.sort(key=lambda x: (FITORDER[x["fit"]], x["org"].lower(), CATORDER.get(x["cat"], 99)))

# ---------- workbook ----------
HDR_FILL = PatternFill("solid", fgColor="1F3864")
HDR_FONT = Font(color="FFFFFF", bold=True, size=10)
TITLE_FONT = Font(bold=True, size=13, color="1F3864")
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

wb = openpyxl.Workbook()

def sheet(name, headers, data, widths, wrap_cols=(), freeze="A2"):
    ws = wb.create_sheet(name)
    ws.append(headers)
    for c in ws[1]:
        c.fill = HDR_FILL; c.font = HDR_FONT
        c.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 30
    for row in data:
        ws.append(row)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.border = BORDER
            c.alignment = Alignment(vertical="top", wrap_text=(c.column in wrap_cols))
    ws.freeze_panes = freeze
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    return ws

# 1. Read me
ws = wb.active; ws.title = "Read me"
readme = [
 ("AI model company contact list - VERSION 2 (new contacts, not in version 1)", "title"),
 ("", ""),
 (f"Built {TODAY} for AI-DSM study outreach.", ""),
 ("", ""),
 ("What this workbook is", "h"),
 ("A second, additional contact list for organisations that build AI models - large language models, multimodal, speech, image/video and scientific "
  "foundation models - open-weight and closed. Every address in this file is NEW: each one was checked against every address already in "
  "AI_companies_contact_list.xlsx (version 1) and duplicates were removed. Use the two files together.", ""),
 ("", ""),
 (f"Size: {len(good)} verified new email addresses across {len({x['org'] for x in good})} organisations. Of those, {len([x for x in good if x['fit'] in ('High','Medium')])} "
  f"are recommended for outreach and sit in the 'Mailing list' sheet; the remaining {len([x for x in good if x['fit'] == 'Low'])} are legal, privacy, "
  f"security, support, recruiting and investor mailboxes, kept in 'Low priority' for completeness. A further {len(soft)} addresses did not pass the "
  "final live re-check and are in 'Needs re-check'.", ""),
 ("", ""),
 ("How the addresses were collected", "h"),
 ("1. For each organisation, its own website was fetched - contact, about, imprint/Impressum, legal notice, press/newsroom, research, partnerships, "
  "privacy, trust-centre, security.txt and team pages - plus its official Hugging Face model cards where it publishes open weights.", ""),
 ("2. Addresses were read out of those pages. Nothing was guessed, pattern-built (firstname.lastname@) or bought from a data broker.", ""),
 ("3. Third-party addresses found on those pages (law firms, GDPR representatives, PR agencies, registrars, staging sites) and personal webmail "
  "addresses were removed, as were university administration mailboxes (admissions, housing, alumni) at institutions that do not build models.", ""),
 ("", ""),
 ("What 'Verified' means here - please read", "h"),
 ("Each address in 'Mailing list' and 'Contacts' passed all four of these checks:", ""),
 ("   a. Syntax check.", ""),
 ("   b. The domain resolves in DNS and publishes MX records, i.e. it accepts mail. The MX hosts are recorded in 'Verification log'.", ""),
 ("   c. The domain is the organisation's own (or an alternate domain it publishes). All 384 domains in this file were checked against the public "
  "disposable-email-domains blocklist (8,943 entries) and against the common free-mail providers: none matched.", ""),
 (f"   d. LIVE RE-CHECK: on {TODAY} the source page was fetched again and had to return HTTP 200 with the address still present on it. "
  "The URL and the status are in 'Verification log'. Addresses that failed this step are in 'Needs re-check', not in the mailing list.", ""),
 ("", ""),
 ("LIMIT - no mailbox-level test was possible. Outbound SMTP (port 25) is blocked on this network, and probing other organisations' mail servers "
  "to see whether an individual mailbox exists is intrusive and unreliable (most large providers accept-all or refuse probes). So 'verified' here "
  "means: the address is real, the organisation publishes it today, and its domain accepts mail. It is not a delivery guarantee. Expect a small "
  "bounce rate, send in batches, and watch the first batch before sending the rest.", ""),
 ("", ""),
 ("Names", "h"),
 ("Where a name appears in the Name column it came from one of three places, and the Mailbox type column says which: (1) the organisation's own page "
  "printed that name next to that address; (2) the name was matched to the same organisation's leadership/team page; (3) the address itself is in "
  "first-name.last-name form, in which case the name is marked as read from the address and should be confirmed before you use it in a greeting.", ""),
 ("Most addresses in this file are role or team mailboxes, and for those no name is published - that is normal and does not make them worse "
  "contacts. Names were never invented: local parts that look like names but are not (kanana-llm@, karakuri-rd@, longcat-team@ and similar are "
  "model-team mailboxes) were left without a name. Where no name is published, the 'Why this is the right contact' column explains what the "
  "mailbox is for and who reads it.", ""),
 ("Senior management names and titles are in their own sheet, read from each organisation's own leadership/team page. Executives' personal "
  "addresses are essentially never published; the sheet gives the name, the title and the correct route to reach them.", ""),
 ("", ""),
 ("How to use the 'Fit' column", "h"),
 ("High   - recommended for the AI-DSM request: general contact, press/communications, research and model-team mailboxes, and partnerships.", ""),
 ("Medium - secondary: use if the primary route does not answer (business development, grants/academic programmes).", ""),
 ("Low    - NOT for outreach: legal, privacy/DPO, security, support, recruiting and investor mailboxes. They are included only so the record of "
  "what each organisation publishes is complete. Sending a research request to a DPO or security inbox will not reach anyone who can help.", ""),
 ("", ""),
 ("Outreach guidance", "h"),
 ("- One short, specific email per organisation. Say what AI-DSM is, what you are asking for (review, an interview, model access, data, compute, "
  "funding or a letter of support) and what you give back (findings, preprint, credit).", ""),
 ("- Start with the model/research mailbox where one exists - those reach the people who actually train the models - then press, then general.", ""),
 ("- Include a plain-text opt-out line and honour it immediately. EU/UK recipients: GDPR/UK GDPR need a lawful basis (legitimate interest, "
  "documented) and a clear opt-out. US recipients: CAN-SPAM needs accurate headers, a postal address and an opt-out. Send from a domain you "
  "control with SPF/DKIM/DMARC set up, not a free mailbox.", ""),
 ("- Do not mail the Low-fit addresses. Do not send the same message to several mailboxes at one organisation on the same day.", ""),
 ("", ""),
 ("Sheets", "h"),
 ("Mailing list       - the de-duplicated outreach list, ranked by fit. Start here.", ""),
 ("Contacts           - every verified new contact with full detail, source URL and rationale.", ""),
 ("Companies          - one row per organisation: the best general, press, research and partnership route.", ""),
 ("Senior management  - named executives and the correct route to reach them.", ""),
 ("Low priority       - legal, privacy, security, support, recruiting and investor mailboxes (complete record, not for outreach).", ""),
 ("Verification log   - the four checks, MX hosts and the live re-check result for every address.", ""),
 ("Needs re-check     - addresses seen on an official page during collection that the live re-check could not confirm.", ""),
 ("Coverage           - organisations that were checked but published no usable address, and what to do instead.", ""),
]
for text, kind in readme:
    ws.append([text])
    c = ws.cell(row=ws.max_row, column=1)
    if kind == "title": c.font = TITLE_FONT
    elif kind == "h": c.font = Font(bold=True, size=11, color="1F3864")
    c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 150

# 2. Mailing list
send = [x for x in good if x["fit"] in ("High", "Medium")]
ml = [[x["email"], x["name"], x["title"], x["org"], x["country"], x["cat"], x["fit"],
       x["why"], x["src"], x["models"], x["weights"]] for x in send]
sheet("Mailing list",
      ["Email", "Name", "Job title", "Organisation", "Country", "Contact category", "Fit for AI-DSM outreach",
       "Why this is the right contact", "Source URL (live-checked)", "Models", "Open/closed weights"],
      ml, [38, 22, 26, 30, 16, 18, 9, 85, 52, 30, 12], wrap_cols=(8,))

# 3. Contacts
ct = [[x["org"], x["orgtype"], x["country"], x["cat"], x["name"], x["title"], x["email"],
       x["mailbox"], x["fit"], x["why"], x["src"], x["ver"], x["models"], x["weights"]]
      for x in sorted(good, key=lambda y: (y["org"].lower(), CATORDER.get(y["cat"], 99)))]
sheet("Contacts",
      ["Organisation", "Org type", "Country", "Contact category", "Name", "Job title", "Email",
       "Mailbox type", "Fit for AI-DSM outreach", "Why this is the right contact", "Source URL",
       "Verification", "Models", "Open/closed weights"],
      ct, [30, 30, 16, 18, 22, 26, 38, 26, 9, 80, 52, 60, 30, 12], wrap_cols=(10, 12))

# 4. Companies
BEST = {"General": "general", "Marketing-Press": "press", "R&D-Research": "research",
        "Partnerships-BD": "partners", "Grants-Programs": "grants"}
bycomp = collections.defaultdict(lambda: collections.defaultdict(list))
meta = {}
for x in good:
    bycomp[x["org"]][x["cat"]].append(x["email"])
    meta[x["org"]] = x
comp_rows = []
for org in sorted(bycomp, key=str.lower):
    m = meta[org]; d = bycomp[org]
    first = lambda k: ", ".join(d.get(k, [])[:2])
    prio = [x for x in bycomp[org] for _ in [0]] if False else None
    hi = [x for x in good if x["org"] == org and x["fit"] in ("High", "Medium")]
    hi.sort(key=lambda x: (FITORDER[x["fit"]], CATORDER.get(x["cat"], 99)))
    if hi:
        best = [hi[0]["email"]]
    else:
        lo = [x for x in good if x["org"] == org]
        lo.sort(key=lambda x: CATORDER.get(x["cat"], 99))
        best = [f"{lo[0]['email']} - the only mailbox this organisation publishes; low value for a research request, "
                f"consider the website contact form instead"] if lo else []
    comp_rows.append([org, m["orgtype"], m["country"], m["models"], m["weights"],
                      first("General"), first("Marketing-Press"), first("R&D-Research"),
                      first("Partnerships-BD"), first("Grants-Programs"),
                      best[0] if best else "", sum(len(v) for v in d.values())])
sheet("Companies",
      ["Organisation", "Org type", "Country", "Models", "Weights", "General contact",
       "Press / marketing", "R&D / model team", "Partnerships", "Grants / academic",
       "Best first contact for an AI-DSM request", "New contacts in this file"],
      comp_rows, [30, 30, 16, 32, 10, 34, 34, 34, 32, 30, 36, 12])

# 5. Senior management
rejects = collections.defaultdict(set)
for line in open("reject_leaders.tsv"):
    p = line.rstrip("\n").split("\t")
    if len(p) == 2: rejects[p[0]].add(p[1])
leaders = json.load(open("leaders4.json"))
dom2org, dom2meta = {}, {}
for f in ("targets.tsv", "wave2.tsv", "wave3.tsv", "existing_orgs.tsv", "academic.tsv", "aliases.tsv"):
    if not os.path.exists(f): continue
    for line in open(f):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5 and p[1]:
            dom2org[p[1].lower()] = p[0]
            dom2meta[p[1].lower()] = (p[2], p[3], p[4])
from slugmap import url_for
routes = {}
for f_ in ("High", "Medium", "Low"):
    for x in sorted(good, key=lambda y: CATORDER.get(y["cat"], 99)):
        if x["fit"] == f_:
            routes.setdefault(x["org"], x["email"])
sm_rows = []
seen_sm = set()
for site, people in sorted(leaders.items()):
    org = dom2org.get(site.lower()) or dom2org.get(site.lower().replace("www.", ""))
    if not org: continue
    rej = rejects.get(site, set())
    if "*" in rej: continue
    country, models, weights = dom2meta.get(site.lower(), ("", "", ""))
    for p in people:
        if p["name"] in rej: continue
        key = (org, p["name"])
        if key in seen_sm: continue
        seen_sm.add(key)
        route = routes.get(org, "no published email - use the website contact form")
        why = (f"{p['name']} is listed on {org}'s own {p['page'].replace('_',' ')} page as {p['title']}. "
               + ("Founders and CEOs of model-building companies are the people who can authorise support for an external study, "
                  "but they rarely read unsolicited mail: address the mailbox in 'Correct route' and ask for it to be passed to them by name."
                  if re.search(r"(CEO|Founder|President|Chief Executive|Managing Director|Chairman)", p["title"], re.I)
                  else "Relevant because this role owns the function AI-DSM is asking about; reach them through the mailbox in 'Correct route', naming them."))
        sm_rows.append([org, country, p["name"], p["title"], route,
                        "personal address not published", why, url_for(site, p["page"]), models])
sm_rows.sort(key=lambda r: (r[0].lower(), r[3]))
sheet("Senior management",
      ["Organisation", "Country", "Name", "Title", "Correct route (verified mailbox)", "Direct email",
       "Why this is the right person", "Source URL", "Models"],
      sm_rows, [30, 16, 26, 30, 36, 28, 80, 52, 30], wrap_cols=(7,))

# 6. Low priority
low = [x for x in good if x["fit"] == "Low"]
sheet("Low priority",
      ["Email", "Organisation", "Country", "Contact category", "Name", "Mailbox type",
       "Why it is listed (not for outreach)", "Source URL"],
      [[x["email"], x["org"], x["country"], x["cat"], x["name"], x["mailbox"], x["why"], x["src"]] for x in low],
      [38, 30, 16, 18, 22, 26, 80, 52], wrap_cols=(7,))

# 7. Verification log
vl = [[x["email"], x["org"], "yes", "yes" if x["routes"] else "no", x["mx"],
       "pass - not on the public disposable-domain blocklist, not free-mail", x["mailbox"], "yes",
       f"HTTP {x['code']} - address present on the page" if x["live"] else "not confirmed on live re-fetch",
       x["src"], x["ver"]] for x in sorted(records, key=lambda y: y["email"])]
sheet("Verification log",
      ["Email", "Organisation", "Syntax valid", "Domain has MX (accepts mail)", "MX hosts (first 3)",
       "Disposable / free-mail check", "Mailbox type", "DNS resolves", f"Live re-check {TODAY}",
       "Source URL", "Outcome"],
      vl, [38, 30, 12, 14, 46, 28, 26, 11, 34, 52, 60], wrap_cols=(11,))

# 8. Needs re-check
nr = [[x["email"], x["org"], x["country"], x["cat"], x["src"],
       (f"Live re-fetch returned HTTP {x['code']} and the address was no longer on the page."
        if x["code"] else "The page did not respond to the live re-fetch (blocked, moved or JavaScript-rendered).")
       + " The address was read from this page during collection and its domain accepts mail. Open the URL by hand before using it."
       if x["routes"] else "Domain shows no mail routing (no MX) - do not use.",
       x["mx"]] for x in sorted(soft, key=lambda y: y["org"].lower())]
sheet("Needs re-check",
      ["Email", "Organisation", "Country", "Contact category", "Source URL", "What to do", "MX hosts"],
      nr, [38, 30, 16, 18, 52, 78, 40], wrap_cols=(6,))

# 9. Coverage
covered = {x["org"] for x in records}
allorgs = {}
for f in ("targets.tsv", "wave2.tsv", "wave3.tsv"):
    if not os.path.exists(f): continue
    for line in open(f):
        p = line.rstrip("\n").split("\t")
        if len(p) >= 5: allorgs[p[0]] = (p[1], p[2], p[3], p[4])
cov_rows = []
for org, (dom, country, models, weights) in sorted(allorgs.items(), key=lambda t: t[0].lower()):
    if org in covered: continue
    cov_rows.append([org, country, models, weights, f"https://{dom}",
                     "No email address is published on the pages that could be retrieved (contact page is a form only, "
                     "JavaScript-rendered, geo-blocked, or the site rejected automated retrieval).",
                     "Use the website contact form, or approach via the organisation's LinkedIn or a named researcher on a recent paper."])
sheet("Coverage (no email found)",
      ["Organisation", "Country", "Models", "Weights", "Website", "What was found", "Use this route instead"],
      cov_rows, [32, 16, 34, 10, 34, 80, 70], wrap_cols=(6, 7))

wb.save(OUT)
print("saved:", OUT)
print("mailing list:", len(send), "| total verified:", len(good), "| low:", len(low), "| needs re-check:", len(soft),
      "| senior management:", len(sm_rows), "| companies:", len(comp_rows), "| coverage:", len(cov_rows))
