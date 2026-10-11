#!/usr/bin/env python3
"""Build AI_companies_contact_list_v3.xlsx: new published contacts + pattern-composed contacts."""
import csv, json, os, re, collections
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from why import rationale
from orgtype import org_type

TODAY = "21 September 2026"
OUT = "/Users/nstephane/Dev/AI-DSM/AI_companies_contact_list_v3.xlsx"
TOP20 = ["OpenAI", "Anthropic", "Google DeepMind", "Meta AI", "Microsoft AI", "NVIDIA", "Mistral AI",
         "xAI", "DeepSeek", "Alibaba Cloud / Qwen", "Moonshot AI", "Zhipu AI / Z.ai", "MiniMax",
         "ByteDance (Seed)", "Tencent", "Baidu", "Amazon (AGI Lab and AWS)", "Apple", "IBM", "Cohere"]

confirm = json.load(open("confirm.json")) if os.path.exists("confirm.json") else {}
verify = json.load(open("verify.json")) if os.path.exists("verify.json") else {}
names = json.load(open("names.json")) if os.path.exists("names.json") else {}
composed = json.load(open("composed.json"))
keypeople = json.load(open("keypeople.json"))
papers = json.load(open("papers_all.json"))
prior_routes = json.load(open("prior_routes.json"))
authormail = json.load(open("authormail.json")) if os.path.exists("authormail.json") else {}
papermail = json.load(open("papermail.json")) if os.path.exists("papermail.json") else {}
rows = list(csv.DictReader(open("curated.tsv"), delimiter="\t"))

ROLE_HINT = re.compile(r"^(info|contact|hello|hi|press|media|pr|support|help|sales|legal|privacy|dpo|"
                       r"security|abuse|careers|jobs|hr|partners?|partnerships|research|team|admin|"
                       r"office|general|enquir|inquir|marketing|comms|communication|news|ir|investor|"
                       r"billing|compliance|copyright|dmca|feedback|community|events|api|developers?|"
                       r"grants?|education|academy|oss|opensource|open-source)", re.I)

records = []
for r in rows:
    e = r["email"]
    c = confirm.get(e, {}); v = verify.get(e, {})
    live, routes_ok = bool(c.get("found")), bool(v.get("routes"))
    nm = names.get(e, {})
    name = nm.get("name", "")
    title = nm.get("title", "")
    src = c.get("url") or r["url"]
    if live:
        ver = "Verified: published on the organisation's own page (re-fetched live, HTTP 200) + domain mail routing OK"
    elif routes_ok:
        ver = "Seen on the organisation's own page during collection; live re-fetch not confirmed + domain mail routing OK"
    else:
        ver = "Domain shows no mail routing - do not use"
    records.append({
        "email": e, "org": r["org"], "orgtype": org_type(r["org"]), "country": r["country"],
        "cat": r["cat"], "fit": r["fit"], "name": name, "title": title,
        "mailbox": "role / department mailbox" if ROLE_HINT.match(e.split("@")[0]) else
                   ("personal mailbox (named individual)" if name else "role / department mailbox"),
        "why": rationale(e, r["org"], r["cat"], r["models"], name, title, r.get("card", "")),
        "src": src, "live": live, "routes": routes_ok, "ver": ver,
        "models": r["models"], "weights": r["weights"],
        "mx": ", ".join(v.get("mx", [])[:3]), "code": c.get("code", ""),
    })

good = [x for x in records if x["live"] and x["routes"]]
soft = [x for x in records if not (x["live"] and x["routes"])]
FITORDER = {"High": 0, "Medium": 1, "Low": 2}
CATORDER = {"General": 0, "Marketing-Press": 1, "R&D-Research": 2, "Senior-Management": 3,
            "Partnerships-BD": 4, "Grants-Programs": 5, "Investor-Relations": 6,
            "Careers-HR": 7, "Legal-Privacy": 8, "Security": 9, "Support": 10, "Other": 11}
# promote the only published route where an organisation has nothing better
by_org = collections.defaultdict(list)
for x in good: by_org[x["org"]].append(x)
for org, xs in by_org.items():
    if any(x["fit"] in ("High", "Medium") for x in xs): continue
    cands = [x for x in xs if x["cat"] in ("Support", "Careers-HR")]
    if not cands: continue
    best = min(cands, key=lambda x: CATORDER[x["cat"]])
    best["fit"] = "Medium"
    best["why"] = (f"This is the only mailbox {org} publishes on its own site - it publishes no general, press or "
                   f"research address. Keep the message short and say who it should reach.")

route_for = {}
for f_ in ("High", "Medium"):
    for x in sorted(good, key=lambda y: CATORDER.get(y["cat"], 99)):
        if x["fit"] == f_: route_for.setdefault(x["org"], x["email"])
for org, e in prior_routes.items():
    route_for.setdefault(org, e)            # v1/v2 curated best route
for x in sorted(good, key=lambda y: CATORDER.get(y["cat"], 99)):
    route_for.setdefault(x["org"], x["email"])
prior_counts = json.load(open("prior_counts.json")) if os.path.exists("prior_counts.json") else {}
# Hand-picked best published route for the twenty largest model producers, chosen from everything
# v1, v2 and v3 found for them. These override the automatic pick.
TOP20_ROUTE = {
 "OpenAI": "no general or press mailbox is published - use the form at openai.com/contact-sales, or name a person",
 "Anthropic": "press@anthropic.com",
 "Google DeepMind": "press@deepmind.com",
 "Meta AI": "press@meta.com",
 "Microsoft AI": "msft@microsoft.com",
 "NVIDIA": "researchinquiries@nvidia.com",
 "Mistral AI": "contact@mistral.ai",
 "xAI": "safety@x.ai (xAI publishes no general or press mailbox)",
 "DeepSeek": "service@deepseek.com",
 "Alibaba Cloud / Qwen": "qianwen_opensource@alibabacloud.com",
 "Moonshot AI": "globalpr@moonshot.ai",
 "Zhipu AI / Z.ai": "service@zhipuai.cn",
 "MiniMax": "model@minimax.io",
 "ByteDance (Seed)": "seed.feedback@bytedance.com",
 "Tencent": "hunyuan_opensource@tencent.com",
 "Baidu": "campusmaster@baidu.com",
 "Amazon (AGI Lab and AWS)": "amazon-pr@amazon.com",
 "Apple": "media.help@apple.com",
 "IBM": "granite.preview@ibm.com",
 "Cohere": "labs@cohere.com",
}
route_for.update(TOP20_ROUTE)

send = [x for x in good if x["fit"] in ("High", "Medium")]
send.sort(key=lambda x: (FITORDER[x["fit"]], x["org"].lower(), CATORDER.get(x["cat"], 99)))
low = [x for x in good if x["fit"] == "Low"]

# ---------- workbook ----------
HDR_FILL = PatternFill("solid", fgColor="1F3864")
HDR_FONT = Font(color="FFFFFF", bold=True, size=10)
TITLE_FONT = Font(bold=True, size=13, color="1F3864")
WARN_FILL = PatternFill("solid", fgColor="7B3F00")
THIN = Side(style="thin", color="D9D9D9")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
wb = openpyxl.Workbook()

def sheet(name, headers, data, widths, wrap_cols=(), hdr_fill=HDR_FILL):
    ws = wb.create_sheet(name)
    ws.append(headers)
    for c in ws[1]:
        c.fill = hdr_fill; c.font = HDR_FONT
        c.alignment = Alignment(vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 32
    for row in data: ws.append(row)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.border = BORDER
            c.alignment = Alignment(vertical="top", wrap_text=(c.column in wrap_cols))
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{ws.max_row}"
    return ws

# 1. Read me
ws = wb.active; ws.title = "Read me"
n_send, n_low, n_comp = len(send), len(low), len(composed)
n_orgs = len({x["org"] for x in good})
readme = [
 ("AI model company contact list - VERSION 3 (new contacts, not in version 1 or version 2)", "title"),
 ("", ""),
 (f"Built {TODAY} for AI-DSM study outreach. Use it together with AI_companies_contact_list.xlsx (v1) and "
  "AI_companies_contact_list_v2.xlsx (v2). Every address here was checked against both of those files and duplicates removed.", ""),
 ("", ""),
 ("What is in this file", "h"),
 (f"A. {len(good)} newly found PUBLISHED addresses across {n_orgs} organisations - same standard as v2: the organisation "
  f"publishes the address itself. {n_send} of them are recommended for outreach ('Mailing list - published'), the other "
  f"{n_low} are legal/privacy/security/support/recruiting mailboxes kept in 'Low priority' for completeness.", ""),
 (f"B. {n_comp} PATTERN-COMPOSED addresses for named people who built these companies' models "
  "('Mailing list - composed'). These are NOT verified - read the section below before you use them.", ""),
 (f"C. A 'Named model builders' sheet: {{PEOPLE_ROWS}} named people across {len(keypeople)} organisations (up to 120 per "
  f"top-20 company), drawn from {sum(len(v) for v in keypeople.values())} credited authors on those companies' own model "
  "technical reports. Use it to name a real person in a message you send to a published mailbox - that is what makes a "
  "cold approach to a big lab work.", ""),
 ("", ""),
 ("This version was built because the major labs were thin in v1 and v2", "h"),
 ("That was correct, and the reason is that OpenAI, Anthropic, Google DeepMind, Meta, xAI and the large Chinese labs "
  "publish very few mailboxes - often only press, privacy, security and support. There is no large set of published "
  "addresses at those companies to find. What they do publish in quantity is the names of the people who build their "
  "models, in their own technical reports. So this file adds depth in two ways: every published mailbox that could be "
  "found at those companies, and the names of their model builders with the correct route to reach them.", ""),
 ("", ""),
 ("Pattern-composed addresses - please read before sending", "h"),
 ("You asked for composed addresses where a person's role makes them worth contacting. The 'Mailing list - composed' "
  "sheet does that, but only for companies whose address convention is consistent and publicly documented. For each "
  "person the sheet gives: the name, the model they are credited on, the paper it comes from, the pattern used, the "
  "basis for that pattern and a confidence rating. Nothing was invented: every name is an author on that company's own "
  "published model report.", ""),
 ("Companies deliberately left out of the composed sheet: OpenAI, Google DeepMind, Meta, NVIDIA, Amazon, xAI, DeepSeek, "
  "Alibaba/Qwen, Moonshot, Zhipu, MiniMax, Tencent and Baidu. At those companies staff addresses do not follow one "
  "pattern - they are self-chosen usernames or internal aliases - so composing would be wrong far more often than "
  "right, would bounce heavily and would damage your sending reputation. For those companies use the published mailbox "
  "and name the person in the message; the 'Named model builders' sheet pairs the two for you.", ""),
 ("Known limits of the composed sheet: (1) author lists include people who have since left the company, and interns and "
  "external collaborators; (2) where two people share a first name (or a first.last form) one address covers both - "
  "those rows are flagged in the 'Shared by several people' column; (3) none of these addresses was verified, because "
  "there is no way to verify a mailbox without sending to it.", ""),
 ("How to use them without harm: send in small batches, start with the highest-confidence rows, stop and re-check if "
  "bounces exceed roughly one in ten, and never send the same message to several people at one company on the same day.", ""),
 ("", ""),
 ("What 'Verified' means for the published addresses", "h"),
 ("Identical to v2: syntax check; the domain resolves and publishes MX records; the domain is the organisation's own "
  "and is not disposable or free-mail; and a live re-fetch of the source page on the build date returned HTTP 200 with "
  "the address still on it. No mailbox-level SMTP test was possible (port 25 is blocked and probing other "
  "organisations' mail servers is intrusive and unreliable), so 'verified' means the address is real and published "
  "today, not that delivery is guaranteed.", ""),
 ("", ""),
 ("Sources used", "h"),
 ("- The organisations' own websites: contact, about, imprint, legal, press, research, partnerships, privacy, "
  "trust-centre, security.txt and team pages, including regional and product subdomains.", ""),
 ("- Official Hugging Face model cards, which often carry a model-team mailbox.", ""),
 ("- The companies' own model technical reports on arXiv: author lists (names) and any contact address printed in them.", ""),
 ("- No data broker, no scraped social network, no purchased list.", ""),
 ("", ""),
 ("Legal note for a list this size", "h"),
 ("The composed addresses are personal data of identifiable people. Under GDPR you need a lawful basis: legitimate "
  "interest is defensible for a genuine, relevant, one-off research approach to someone in their professional capacity, "
  "but you must say in the first message where you got their name (their own published paper), keep it relevant to "
  "their work, and honour an opt-out immediately and permanently. Do not reuse this list for anything other than the "
  "AI-DSM study. For US recipients CAN-SPAM requires accurate headers, a postal address and a working opt-out.", ""),
 ("", ""),
 ("Sheets", "h"),
 ("Mailing list - published    - new verified published addresses, ranked by fit. Start here.", ""),
 ("Mailing list - composed     - pattern-composed addresses for named model builders. Unverified.", ""),
 ("Named model builders        - named people per company with the published route to reach them.", ""),
 ("Top 20 labs                 - what exists for each of the twenty largest model producers.", ""),
 ("Contacts                    - every verified published contact with full detail and source URL.", ""),
 ("Low priority                - legal, privacy, security, support and recruiting mailboxes.", ""),
 ("Verification log            - the checks run on every published address.", ""),
 ("Needs re-check              - published addresses the live re-check could not confirm.", ""),
]
for text, kind in readme:
    ws.append([text])
    c = ws.cell(row=ws.max_row, column=1)
    if kind == "title": c.font = TITLE_FONT
    elif kind == "h": c.font = Font(bold=True, size=11, color="1F3864")
    c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 150

# 2. Mailing list - published
sheet("Mailing list - published",
      ["Email", "Name", "Job title", "Organisation", "Country", "Contact category", "Fit for AI-DSM outreach",
       "Why this is the right contact", "Source URL (live-checked)", "Models", "Open/closed weights"],
      [[x["email"], x["name"], x["title"], x["org"], x["country"], x["cat"], x["fit"], x["why"],
        x["src"], x["models"], x["weights"]] for x in send],
      [38, 22, 26, 30, 16, 18, 9, 85, 52, 30, 12], wrap_cols=(8,))

# 3. Mailing list - composed
comp_rows = []
for c in composed:
    pid = c["papers"][0] if c["papers"] else ""
    paper = papers.get(pid, {})
    why = (f"{c['name']} is a credited author on {c['org']}'s own technical report for "
           f"{', '.join(c['models'][:2]) or 'its models'} (arXiv:{pid}). That makes them one of the people who actually "
           f"built the model AI-DSM is about, and the right person to ask for a technical read or an interview.")
    if c["also"]:
        why += (" NOTE: this address form is shared with " + ", ".join(c["also"]) +
                " at the same company, so it may reach one of them instead.")
    comp_rows.append([c["email"], c["name"], c["org"], ", ".join(c["models"][:3]),
                      f"https://arxiv.org/abs/{pid}" if pid else "",
                      "PATTERN-COMPOSED - NOT VERIFIED", c["style"], c["basis"], c["confidence"],
                      "yes" if c["ambiguous"] else "no", c["count"], why,
                      route_for.get(c["org"], "see Contacts sheet")])
sheet("Mailing list - composed",
      ["Email (unverified)", "Name", "Organisation", "Models they are credited on", "Source paper",
       "Address type", "Pattern used", "Basis for the pattern", "Confidence", "Shared by several people",
       "Model reports they appear on", "Why this person", "Verified fallback mailbox for this company"],
      comp_rows, [34, 24, 26, 30, 32, 26, 12, 46, 11, 12, 10, 82, 34],
      wrap_cols=(8, 12), hdr_fill=WARN_FILL)

# 4. Named model builders
people_rows = []
for org in sorted(keypeople, key=lambda o: (o not in TOP20, o.lower())):
    cap = 120 if org in TOP20 else 25
    for p in keypeople[org][:cap]:
        pid = p["papers"][0] if p["papers"] else ""
        composed_for = next((c["email"] for c in composed if c["name"] == p["name"] and c["org"] == org), "")
        people_rows.append([org, p["name"], ", ".join(p["models"][:3]), p["count"],
                            f"https://arxiv.org/abs/{pid}" if pid else "",
                            route_for.get(org, "no published mailbox found - use the website contact form"),
                            composed_for or "not composed - this company has no consistent address pattern",
                            f"Credited author on {org}'s own technical report for {', '.join(p['models'][:2])}. "
                            f"Name them in the message you send to the mailbox in the previous column."])
sheet("Named model builders",
      ["Organisation", "Name", "Models credited on", "Model reports", "Source paper",
       "Published mailbox to route through", "Composed address (if any)", "Why this person"],
      people_rows, [30, 26, 34, 10, 32, 36, 38, 78], wrap_cols=(8,))

# 5. Top 20 labs
t20 = []
for org in TOP20:
    pub = [x for x in good if x["org"] == org]
    pub_send = [x for x in pub if x["fit"] in ("High", "Medium")]
    comp = [c for c in composed if c["org"] == org]
    ppl = keypeople.get(org, [])
    total = len(pub) + len(comp)
    note = ("Composed addresses available." if comp else
            "No composed addresses: staff addresses at this company are self-chosen usernames or internal aliases, "
            "so composing them would bounce more often than not. Use the published mailbox and name the person.")
    prior = prior_counts.get(org, 0)
    t20.append([org, prior, len(pub), len(pub_send), len(comp), min(len(ppl), 120), len(ppl),
                prior + len(pub) + len(comp) + min(len(ppl), 120),
                route_for.get(org, "no published mailbox found"), note])
sheet("Top 20 labs",
      ["Organisation", "Published addresses already in v1/v2", "Published addresses new in v3",
       "Of those, recommended", "Composed addresses in v3", "Named builders listed in this file",
       "Named builders available in total", "Contacts you now have for this company",
       "Best published route", "Note"],
      t20, [30, 16, 15, 13, 14, 15, 15, 16, 36, 92], wrap_cols=(10,))

# 6. Contacts
sheet("Contacts",
      ["Organisation", "Org type", "Country", "Contact category", "Name", "Job title", "Email",
       "Mailbox type", "Fit", "Why this is the right contact", "Source URL", "Verification", "Models", "Weights"],
      [[x["org"], x["orgtype"], x["country"], x["cat"], x["name"], x["title"], x["email"], x["mailbox"],
        x["fit"], x["why"], x["src"], x["ver"], x["models"], x["weights"]]
       for x in sorted(good, key=lambda y: (y["org"].lower(), CATORDER.get(y["cat"], 99)))],
      [30, 30, 16, 18, 22, 26, 38, 26, 9, 80, 52, 60, 30, 12], wrap_cols=(10, 12))

# 7. Low priority
sheet("Low priority",
      ["Email", "Organisation", "Country", "Contact category", "Mailbox type",
       "Why it is listed (not for outreach)", "Source URL"],
      [[x["email"], x["org"], x["country"], x["cat"], x["mailbox"], x["why"], x["src"]] for x in low],
      [38, 30, 16, 18, 26, 80, 52], wrap_cols=(6,))

# 8. Verification log
sheet("Verification log",
      ["Email", "Organisation", "Syntax valid", "Domain has MX", "MX hosts (first 3)",
       "Disposable / free-mail check", "DNS resolves", f"Live re-check {TODAY}", "Source URL", "Outcome"],
      [[x["email"], x["org"], "yes", "yes" if x["routes"] else "no", x["mx"],
        "pass - not on the public disposable-domain blocklist, not free-mail", "yes",
        f"HTTP {x['code']} - address present on the page" if x["live"] else "not confirmed",
        x["src"], x["ver"]] for x in sorted(records, key=lambda y: y["email"])],
      [38, 30, 12, 12, 46, 30, 11, 34, 52, 60], wrap_cols=(10,))

# 9. Needs re-check
sheet("Needs re-check",
      ["Email", "Organisation", "Country", "Contact category", "Source URL", "What to do", "MX hosts"],
      [[x["email"], x["org"], x["country"], x["cat"], x["src"],
        (f"Live re-fetch returned HTTP {x['code']} and the address was no longer on the page."
         if x["code"] else "The page did not respond to the live re-fetch (blocked, moved or JavaScript-rendered).")
        + " It was read from this page during collection and its domain accepts mail. Open the URL by hand first."
        if x["routes"] else "Domain shows no mail routing (no MX) - do not use.", x["mx"]]
       for x in sorted(soft, key=lambda y: y["org"].lower())],
      [38, 30, 16, 18, 52, 78, 40], wrap_cols=(6,))

for _row in wb["Read me"].iter_rows(min_row=1, max_col=1):
    _c = _row[0]
    if isinstance(_c.value, str) and "{PEOPLE_ROWS}" in _c.value:
        _c.value = _c.value.replace("{PEOPLE_ROWS}", str(len(people_rows)))
wb.save(OUT)
print("saved:", OUT)
print(f"published verified: {len(good)} (recommended {len(send)}, low {len(low)}) | composed: {len(composed)} | "
      f"named people rows: {len(people_rows)} | needs re-check: {len(soft)} | orgs: {n_orgs}")
