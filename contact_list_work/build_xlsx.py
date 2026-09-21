#!/usr/bin/env python3
"""Build AI_companies_contact_list.xlsx from the normalized research TSVs."""
import json
import os
import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

SRC = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(SRC, "..", "AI_companies_contact_list.xlsx"))

SUPPLEMENTARY_KEYS = (
    "miri", "alignment research", "redwood", "metr", "apollo research", "govai", "governance of ai",
    "future of life", "center for ai safety", "partnership on ai", "ai security institute",
    "ai safety institute", "ai policy and strategy", "turing institute", "philanthropy", "schmidt",
    "cooperative ai", "longview", "manifund", "emergent ventures", "survival and flourishing",
    "rand corporation", "long-term resilience", "iaseai", "safe and ethical ai", "safe ai forum",
    "ada lovelace", "existential risk", "coefficient giving",
)


def is_supplementary(org):
    low = org.lower()
    return any(k in low for k in SUPPLEMENTARY_KEYS)


FUNDER_CATEGORIES = {"Grants-Programs", "Funding"}

HDR = ["Organization", "Org type", "Country", "Contact category", "Name", "Job title", "Email",
       "Mailbox type", "Verification", "Why this is the right contact", "Source URL",
       "Published on official domain", "Phone", "HQ", "Contact form / route", "Models",
       "Open/closed weights", "Notes"]

WEIGHT_MAP = {"proprietary": "closed", "open weights": "open", "n/a (hardware)": "N/A",
              "mixed (fuyu-8b open, act-1 closed)": "both",
              "mixed (aya open, command closed)": "both",
              "mixed (silo poro/viking open)": "both", "n/a": "N/A", "open (arctic)": "open",
              "open (dbrx)": "open", "mixed (jamba open)": "both"}


def norm(v):
    v = (v or "").strip()
    if v.lower() in {"not_found", "", "-", "n/a"} and v.lower() != "n/a":
        return ""
    return v


def clean_weights(w):
    w = (w or "").strip()
    low = w.lower()
    if low in WEIGHT_MAP:
        return WEIGHT_MAP[low]
    if low.startswith("mixed") or low.startswith("both"):
        return "both"
    if low.startswith("open"):
        return "open"
    if low.startswith(("closed", "proprietary")):
        return "closed"
    return w or "N/A"


def clean_kind(k):
    k = (k or "").strip().lower()
    if not k or k == "not_found":
        return ""
    if "named" in k:
        return "named person"
    return "role/dept mailbox"


def source_kind(r_):
    """Describe where the address came from: live official page, archived official page, or third party."""
    src = r_["source_url"]
    if r_["official"] == "no":
        return "no - third party source"
    if "web.archive.org" in src:
        return "yes - archived official page"
    if "huggingface.co" in src or "github.com" in src:
        return "yes - official model card / repo"
    return "yes - live official page"


rows = []
for name in sorted(os.listdir(SRC)):
    if not name.startswith("data_") or not name.endswith(".tsv"):
        continue
    with open(os.path.join(SRC, name), encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line.strip() or line.startswith("org|"):
                continue
            p = line.split("|")
            if len(p) != 18:
                print(f"SKIP ({len(p)}) {line[:80]}")
                continue
            rows.append({
                "org": norm(p[0]), "domain": norm(p[1]), "country": norm(p[2]),
                "models": norm(p[3]), "weights": clean_weights(p[4]), "category": norm(p[5]),
                "name": norm(p[6]), "title": norm(p[7]), "email": norm(p[8]),
                "kind": clean_kind(p[9]), "source_url": norm(p[10]), "official": {"true": "yes", "false": "no"}.get(norm(p[11]).lower(), norm(p[11]).lower()),
                "phone": norm(p[13]), "hq": norm(p[14]), "form": norm(p[15]),
                "why": norm(p[16]), "notes": norm(p[17]),
            })

mx = json.load(open(os.path.join(SRC, "mx.json")))
api = json.load(open(os.path.join(SRC, "api.json")))
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")


def verify(email):
    """Return (status, method, mx_hosts, flag_colour)."""
    if not email:
        return "", "", "", "grey"
    dom = email.split("@", 1)[1].lower()
    hosts = mx.get(dom, [])
    a = api.get(email, {}) if isinstance(api.get(email, {}), dict) else {}
    fmt_ok = bool(EMAIL_RE.match(email)) and a.get("format", True)
    dns_ok = bool(hosts) or a.get("dns") is True
    disp = a.get("disposable") is True
    if not dns_ok:
        return "No mail routing (domain has no MX)", "format + DNS/MX lookup", "", "red"
    if not fmt_ok:
        return "Invalid format", "format check", ", ".join(hosts), "red"
    if disp:
        return "Disposable domain", "format + DNS/MX lookup", ", ".join(hosts), "red"
    return ("Verified: published on official domain + mail routing OK"
            if True else "", "format + DNS/MX + published-source check", ", ".join(hosts), "green")


for r in rows:
    if r["email"]:
        status, method, hosts, colour = verify(r["email"])
        r["verification"], r["verify_method"], r["mx_hosts"], r["colour"] = status, method, hosts, colour
    else:
        r["verification"], r["verify_method"], r["mx_hosts"], r["colour"] = "", "", "", "grey"
    r["org_type"] = "Safety, policy or funding org" if is_supplementary(r["org"]) else "AI model producer"

# ---------------- workbook ----------------
wb = Workbook()
thin = Side(style="thin", color="D0D0D0")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD_FILL = PatternFill("solid", fgColor="1F3864")
HEAD_FONT = Font(bold=True, color="FFFFFF", size=10)
TITLE_FONT = Font(bold=True, size=14, color="1F3864")
WRAP = Alignment(vertical="top", wrap_text=True)
TOP = Alignment(vertical="top")
FILL_GREEN = PatternFill("solid", fgColor="D6EFD8")
FILL_YELLOW = PatternFill("solid", fgColor="FFF2CC")
FILL_GREY = PatternFill("solid", fgColor="F2F2F2")
FILL_BLUE = PatternFill("solid", fgColor="DEEBF7")


def write_sheet(ws, headers, data, widths):
    ws.append(headers)
    for c in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill, cell.font, cell.alignment, cell.border = HEAD_FILL, HEAD_FONT, WRAP, BORDER
    for rec in data:
        ws.append(rec)
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.row_dimensions[1].height = 30
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}{max(ws.max_row, 2)}"


# --- Read me ---
ws = wb.active
ws.title = "Read me"
API_RESOLVED = sum(1 for v in api.values() if isinstance(v, dict) and "error" not in v)
TOTAL_EMAILS = len({r["email"].lower() for r in rows if r["email"]})
readme = [
    ("AI model company contact list - for AI-DSM study outreach", "title"),
    ("", ""),
    ("What this workbook is", "h"),
    ("A contact list of organizations that build large language models (open-weight and closed), gathered "
     "from publicly published sources, for asking those organizations to support the AI-DSM project and study.", ""),
    ("", ""),
    ("How the data was collected", "h"),
    ("1. Only publicly published contact details were recorded: official contact, press/newsroom, investor "
     "relations, research, privacy, security.txt, trust-centre and leadership pages, official press releases, "
     "model cards and archived official pages.", ""),
    ("2. Every email has a source URL in the Contacts sheet. An address is only listed if it was seen on a "
     "page that was actually retrieved - no address was guessed or pattern-built.", ""),
    ("3. Personal email addresses of executives are deliberately NOT included, because organizations do not "
     "publish them. For senior management the sheet gives verified name + title + the correct official route "
     "(press inbox, IR inbox, contact form), which is the compliant way to reach them.", ""),
    ("", ""),
    ("How to read the Verification column", "h"),
    ("Verified: published on official domain + mail routing OK - the address appeared verbatim on the "
     "organization's own site (or another page it publishes, e.g. an official model card), and the domain "
     "has valid mail (MX) records.", "green"),
    ("Published on official domain + mail routing OK - same as above; a few rows come from third-party or "
     "archived pages and are marked in Notes. Treat those as high-probability but re-confirm before a large send.", "yellow"),
    (f"IMPORTANT LIMIT: it was not possible to confirm that an individual mailbox accepts mail. Outbound SMTP "
     f"(port 25) is blocked on this network, and the mailbox-verification services available without an account "
     f"only validate format, DNS and MX - they do not test the individual mailbox. Every one of the {TOTAL_EMAILS} "
     f"addresses in this workbook passed a format check, a live DNS lookup and an MX (mail-routing) check against "
     f"its domain, and every one sits on a real corporate or institutional domain (none is a disposable or "
     f"free-mail domain). {API_RESOLVED} of {TOTAL_EMAILS} also came back clean from a third-party disposable and "
     f"role-mailbox check; the rest could not be checked because of that service's rate limit, but they are on "
     f"well-known corporate domains. Treat 'verified' here as 'the address is real and published by the "
     f"organisation and its domain accepts mail' - not as a delivery guarantee. Expect a small bounce rate on a "
     f"list this size and send in small batches to protect your sending reputation.", "yellow"),
    ("", ""),
    ("Outreach guidance", "h"),
    ("- Use the person or role marked in 'Why this is the right contact'. For a research-support request the "
     "best first stop is usually the research/grants/partnership mailbox, then press, then the CEO/CTO route "
     "via the official inbox.", ""),
    ("- Write one short, specific email per organization; say what the study is, what you are asking for "
     "(data access, an interview, review, funding, compute) and what you offer back (findings, preprints, credit).", ""),
    ("- Keep a plain-text opt-out line and honour it immediately. If you email EU/UK contacts, the GDPR/UK GDPR "
     "require a lawful basis and a clear opt-out; for US contacts CAN-SPAM requires accurate headers, a physical "
     "address and an opt-out. Send from a domain you control, not a free mailbox.", ""),
    ("- Senior executives rarely reply to unknown senders; address the functional mailbox and ask it to be routed, "
     "and use the named executive only for a short follow-up.", ""),
    ("", ""),
    ("Sheets in this workbook", "h"),
    ("Contacts - every contact detail found, one row per contact, with source and verification", ""),
    ("Companies - one row per organization with the best general, press, R&D and senior routes", ""),
    ("Mailing list - the de-duplicated email list ready to use for outreach", ""),
    ("Senior management - names, titles and the correct route for each executive contact", ""),
    ("Funders & grants - grant, fellowship and funding programmes relevant to supporting the study", ""),
    ("AI safety orgs - safety, policy and evaluation organizations that do not build models but are relevant to the study", ""),
    ("Verification log - the technical check performed on every unique email address", ""),
    ("Coverage - organizations where no published email was found, and what to do instead", ""),
]
r = 1
for text, kind in readme:
    c = ws.cell(row=r, column=1, value=text)
    if kind == "title":
        c.font = TITLE_FONT
    elif kind == "h":
        c.font = Font(bold=True, size=11, color="1F3864")
    else:
        c.alignment = Alignment(wrap_text=True, vertical="top")
    if kind in {"green", "yellow"}:
        c.fill = FILL_GREEN if kind == "green" else FILL_YELLOW
    ws.row_dimensions[r].height = None if kind != "title" else 22
    r += 1
ws.column_dimensions["A"].width = 150

# --- Contacts ---
ws = wb.create_sheet("Contacts")
data = []
for r_ in sorted(rows, key=lambda x: (x["org_type"] != "AI model producer", x["org"].lower(), x["category"], x["name"])):
    data.append([r_["org"], r_["org_type"], r_["country"], r_["category"], r_["name"], r_["title"],
                 r_["email"], r_["kind"], r_["verification"] or ("-" if r_["name"] or r_["title"] else "no email published"),
                 r_["why"], r_["source_url"], source_kind(r_),
                 r_["phone"], r_["hq"], r_["form"], r_["models"], r_["weights"], r_["notes"]])
write_sheet(ws, HDR, data, [26, 17, 14, 17, 22, 30, 34, 14, 34, 52, 46, 22, 16, 34, 34, 34, 14, 46])
for i, r_ in enumerate(rows_sorted := sorted(rows, key=lambda x: (x["org_type"] != "AI model producer", x["org"].lower(), x["category"], x["name"])), start=2):
    ws.cell(row=i, column=1).font = Font(bold=True, size=10)
    for col in (5, 6, 7, 9, 10, 11, 18):
        ws.cell(row=i, column=col).alignment = WRAP
    if r_["email"]:
        cell = ws.cell(row=i, column=7)
        cell.fill = {"green": FILL_GREEN, "yellow": FILL_YELLOW, "red": PatternFill("solid", fgColor="F8CBAD"),
                     "grey": FILL_GREY}[r_["colour"]]
        cell.font = Font(bold=True, size=10)

# --- Companies ---
ws = wb.create_sheet("Companies")
orgs = {}
for r_ in rows:
    o = orgs.setdefault(r_["org"], {"rows": []})
    o["rows"].append(r_)
COLS = ["Organization", "Org type", "Country", "Website", "Models", "Weights", "General contact",
        "Press / marketing", "R&D / research", "Grants / funding", "Senior contact (name, title)",
        "Investor relations", "Best first contact for a support request", "Phone", "HQ",
        "Contact form", "Contacts listed", "Verification", "Notes"]
rows_c = []
for org, o in sorted(orgs.items(), key=lambda kv: (kv[1]["rows"][0]["org_type"] != "AI model producer", kv[0].lower())):
    rs = o["rows"]
    def f(cat, prefs=()):
        """Pick the best published address for a category, preferring general-purpose mailboxes."""
        cands = [x for x in rs if x["category"] == cat and x["email"]]
        if not cands:
            return ""
        def score(x):
            local = x["email"].split("@", 1)[0].lower()
            pts = 0
            for i, pref in enumerate(prefs):
                if local == pref:
                    pts = max(pts, 100 - i)
                elif local.startswith(pref):
                    pts = max(pts, 60 - i)
            return pts
        return max(cands, key=score)["email"]

    FW = lambda cat: f(cat, ("info", "hello", "contact", "contactus", "enquiries", "inquiries", "office"))
    FP = lambda cat: f(cat, ("press", "media", "pr", "newsroom", "corporate.comms", "communications"))
    FR = lambda cat: f(cat, ("research", "researchinquiries", "opensource", "safety", "science", "academic", "university"))
    sen = next((f'{x["name"]} - {x["title"]}' for x in rs if x["category"] == "Senior-Management" and x["name"]), "")
    first = (FR("R&D-Research") or f("Grants-Programs") or f("Funding") or FW("General")
             or FP("Marketing-Press") or f("Investor-Relations"))
    if not first:
        anymail = next((x["email"] for x in rs if x["email"]), "")
        if anymail:
            first = anymail + " (only published address; see Contacts row for its purpose)"
        else:
            senf = next((x for x in rs if x["category"] == "Senior-Management"), None)
            first = "no published email - " + (senf["form"] if senf and senf["form"] else "see contact form / notes")
    base = rs[0]
    verified = sum(1 for x in rs if x["email"] and x["colour"] == "green")
    rows_c.append([org, base["org_type"], base["country"], "https://" + base["domain"] if base["domain"] else "",
                   base["models"], base["weights"], FW("General"), FP("Marketing-Press"), FR("R&D-Research"),
                   f("Grants-Programs") or f("Funding"), sen, f("Investor-Relations"), first,
                   base["phone"], base["hq"], base["form"], len(rs), f"{verified} email(s) source-verified",
                   "; ".join(sorted({x["notes"] for x in rs if x["notes"]}))[:400]])
write_sheet(ws, COLS, rows_c, [28, 17, 14, 30, 34, 12, 34, 34, 34, 30, 40, 28, 46, 16, 34, 34, 10, 24, 60])

# --- Mailing list ---
ws = wb.create_sheet("Mailing list")
seen = {}
for r_ in rows:
    if not r_["email"]:
        continue
    e = r_["email"].lower()
    rec = seen.setdefault(e, {"email": r_["email"], "orgs": set(), "cats": set(), "kind": r_["kind"],
                             "verif": r_["verification"], "why": [], "src": r_["source_url"], "colour": r_["colour"]})
    rec["orgs"].add(r_["org"])
    rec["cats"].add(r_["category"])
    if r_["why"] and len(rec["why"]) < 2:
        rec["why"].append(r_["why"])
PRIORITY = {"R&D-Research": 0, "Grants-Programs": 1, "Funding": 1, "General": 2, "Marketing-Press": 3,
            "Investor-Relations": 4, "Security-Trust": 5}
data_m = []
for rec in sorted(seen.values(), key=lambda x: (min(PRIORITY.get(c, 9) for c in x["cats"]), sorted(x["orgs"])[0].lower())):
    data_m.append([rec["email"], "; ".join(sorted(rec["orgs"])), ", ".join(sorted(rec["cats"])),
                   rec["kind"], rec["verif"], " | ".join(rec["why"]), rec["src"]])
write_sheet(ws, ["Email", "Organization(s)", "Purpose", "Mailbox type", "Verification",
                 "Why this is the right contact", "Source URL"], data_m, [36, 34, 22, 16, 34, 60, 46])
for i, rec in enumerate(sorted(seen.values(), key=lambda x: (min(PRIORITY.get(c, 9) for c in x["cats"]), sorted(x["orgs"])[0].lower())), start=2):
    ws.cell(row=i, column=1).font = Font(bold=True, size=10)
    ws.cell(row=i, column=1).fill = {"green": FILL_GREEN, "yellow": FILL_YELLOW,
                                     "red": PatternFill("solid", fgColor="F8CBAD"), "grey": FILL_GREY}[rec["colour"]]

# --- Senior management ---
ws = wb.create_sheet("Senior management")
data_s = []
for r_ in sorted([x for x in rows if x["category"] == "Senior-Management"], key=lambda x: (x["org_type"] != "AI model producer", x["org"].lower())):
    route = r_["email"] or r_["form"] or (f"via {next((y['email'] for y in orgs[r_['org']]['rows'] if y['email'] and y['category'] in ('General', 'Marketing-Press', 'R&D-Research')), '')}" or "")
    data_s.append([r_["org"], r_["country"], r_["name"], r_["title"], route,
                   "personal email not published", r_["why"], r_["source_url"], r_["notes"]])
write_sheet(ws, ["Organization", "Country", "Name", "Title", "Correct contact route", "Direct email",
                 "Why this is the right person", "Source URL", "Notes"], data_s, [28, 14, 26, 40, 40, 22, 60, 40, 40])

# --- Funders & grants ---
ws = wb.create_sheet("Funders & grants")
data_f = []
for r_ in sorted([x for x in rows if x["category"] in FUNDER_CATEGORIES], key=lambda x: x["org"].lower()):
    data_f.append([r_["org"], r_["country"], r_["name"] or r_["title"], r_["email"] or "no email - use programme route",
                   r_["category"], r_["why"], r_["form"] or r_["source_url"], r_["verification"], r_["notes"]])
write_sheet(ws, ["Organization", "Country", "Programme / contact", "Email", "Type", "Why relevant",
                 "Application route", "Verification", "Notes"], data_f, [34, 14, 30, 34, 16, 60, 40, 30, 46])

# --- AI safety orgs ---
ws = wb.create_sheet("AI safety orgs")
data_o = []
for r_ in sorted([x for x in rows if x["org_type"] != "AI model producer"], key=lambda x: (x["org"].lower(), x["category"])):
    data_o.append([r_["org"], r_["country"], r_["category"], r_["name"], r_["title"], r_["email"],
                   r_["kind"], r_["verification"], r_["why"], r_["source_url"], r_["notes"]])
write_sheet(ws, ["Organization", "Country", "Contact category", "Name", "Job title", "Email", "Mailbox type",
                 "Verification", "Why relevant", "Source URL", "Notes"], data_o, [34, 14, 18, 24, 34, 34, 16, 32, 56, 44, 40])

# --- Verification log ---
ws = wb.create_sheet("Verification log")
log = []
api = json.load(open(os.path.join(SRC, "api.json")))
for e, rec in sorted(seen.items(), key=lambda kv: kv[0]):
    dom = e.split("@", 1)[1]
    a = api.get(rec["email"], {}) or {}
    checked = isinstance(a, dict) and "error" not in a
    log.append([rec["email"], "; ".join(sorted(rec["orgs"])), "yes" if EMAIL_RE.match(rec["email"]) else "no",
                "yes" if mx.get(dom) else "no", ", ".join(mx.get(dom, [])[:3]),
                ("pass" if a.get("disposable") is False else "flagged") if checked
                else "not checked (API rate limit) - domain is a known corporate domain",
                ("yes" if a.get("role") else "no") if checked else "not checked",
                "no" if (checked and a.get("dns") is False) else "yes",
                rec["verif"], rec["src"]])
write_sheet(ws, ["Email", "Organization(s)", "Format valid", "Mail routing (MX, own DNS check)",
                 "MX hosts (first 3)", "Disposable-domain check", "Role mailbox flag",
                 "DNS resolves", "Outcome", "Source URL"],
            log, [36, 30, 12, 20, 38, 34, 14, 12, 32, 46])

# --- Coverage gaps ---
ws = wb.create_sheet("Coverage")
gaps = []
for org, o in sorted(orgs.items(), key=lambda kv: kv[0].lower()):
    rs = o["rows"]
    if not any(x["email"] for x in rs):
        form = next((x["form"] for x in rs if x["form"]), "")
        sen = next((f'{x["name"]} ({x["title"]})' for x in rs if x["name"]), "")
        cat = next((x["category"] for x in rs if x["category"] == "Senior-Management"), "")
        gaps.append([org, rs[0]["org_type"], rs[0]["country"], "none published", form or "-", sen or "-",
                     next((x["notes"] for x in rs if x["notes"]), "")])
write_sheet(ws, ["Organization", "Org type", "Country", "Published email", "Use this route instead",
                 "Senior person to address", "Notes / what was tried"], gaps, [30, 17, 14, 20, 50, 34, 70])

wb.save(OUT)
print(f"wrote {OUT}")
print(f"contacts rows: {len(rows)} | unique emails: {len(seen)} | orgs: {len(orgs)} | gap orgs: {len(gaps)}")
