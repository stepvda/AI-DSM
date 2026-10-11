#!/usr/bin/env python3
"""Turn harvested addresses into categorized draft contact rows."""
import json, re, sys, os, collections
from slugmap import url_for

CAT = [
 ("Senior-Management", "ceo founder founders exec executive board leadership officeoftheceo chairman president direccion"),
 ("Marketing-Press",   "press media pr comms communication communications newsroom news marketing brand events social presse prensa stampa publicrelations press-inquiries mediarelations advert advertise"),
 ("R&D-Research",      "research science scientific academic oss opensource open-source developers developer dev devrel api models model lab labs datasets data collaboration collaborate engineering tech innovation ai"),
 ("Partnerships-BD",   "partners partner partnerships bd business biz alliances sales enterprise solutions commercial contactsales"),
 ("Grants-Programs",   "grants grant education edu academy students student university campus scholarship credits program programs admissions outreach donate donations giving philanthropy"),
 ("Investor-Relations","ir investor investors invest shareholder"),
 ("Careers-HR",        "careers career jobs job hr talent talento recruiting recruitment recruit hiring apply joinstage globalhrops sghrpub recrops helpdesk-recruitment best-talents"),
 ("Legal-Privacy",     "legal privacy dpo gdpr rgpd rssi dataprotection datenschutz compliance copyright dmca trademark trademar ip datarequests data-requests eurep eudporep vertretung rechtliches notices contracts licensing popia inspektorochronydanych opt-out arbitration-opt-out ombuds"),
 ("Security",          "security abuse vulnerability vulnerabilities psirt secure security-reports securityreports pgp cert csirt soc secalert vdp disclosure responsible-disclosure bugbounty bug-hunters infosec cybersecops incidents rootcna-coordination"),
 ("Support",           "support help helpdesk service customer care billing accounts orders feedback complaints tousu cancellation renewal upgrade pricing deposit credit purchasing supplychain finance success ops operations online arbitration"),
 ("General",           "info contact hello hi office enquiries enquiry inquiries inquiry general admin mail team welcome ask reach kontakt contacto contatti bonjour hey"),
]
CATMAP = {}
for name, words in CAT:
    for w in words.split():
        CATMAP.setdefault(w, name)

FIT = {"General": "High", "R&D-Research": "High", "Senior-Management": "High",
       "Marketing-Press": "High", "Partnerships-BD": "Medium", "Grants-Programs": "Medium",
       "Careers-HR": "Low", "Investor-Relations": "Low", "Legal-Privacy": "Low",
       "Security": "Low", "Support": "Low", "Other": "Medium"}

def categorize(local):
    l = local.lower()
    base = re.split(r"[.\-_+]", l)
    if l in CATMAP: return CATMAP[l]
    for tok in base:
        if tok in CATMAP: return CATMAP[tok]
    for w, c in CATMAP.items():
        if len(w) > 4 and w in l: return c
    return "Other"

MODEL_MAILBOX = re.compile(r"(llm|^lm$|model|opensource|open-source|oss|benchmark|olmo|tulu|hunyuan|kanana|midm|mimo|sealion|apertus|bielik|pllum|langtech|aina|mellum|tars|vibe|music|ailab|lab)", re.I)

PERSONAL = re.compile(r"^[a-z]{2,}[._-][a-z]{2,}(?:[._-][a-z]{2,})?$")
def guess_name(local):
    if not PERSONAL.match(local): return ""
    parts = [p for p in re.split(r"[._-]", local) if p]
    if any(p in CATMAP for p in parts): return ""
    return " ".join(p.capitalize() for p in parts)

def main():
    H = json.load(open("harvest2.json"))
    hfman = json.load(open("hfmanifest.json")) if os.path.exists("hfmanifest.json") else {}
    existing = set(open("existing_all.txt").read().split())
    dom2org = {}
    hfmap = {}
    if os.path.exists("hfmap.tsv"):
        for line in open("hfmap.tsv"):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 5:
                hfmap[p[0].lower()] = (p[1], p[2], p[3], p[4], "hf")
    for f in ("top20.tsv", "newco1.tsv", "newco2.tsv", "newco3.tsv", "newco4.tsv", "newco5.tsv",
              "v2_targets.tsv", "v2_wave2.tsv",
              "v2_wave3.tsv", "v2_academic.tsv", "v2_aliases.tsv", "v2_existing_orgs.tsv"):
        if not os.path.exists(f): continue
        for line in open(f):
            p = line.rstrip("\n").split("\t")
            if len(p) >= 5 and p[1]:
                dom2org[p[1].lower()] = (p[0], p[2], p[3], p[4], f)
                dom2org.setdefault("www." + p[1].lower(), (p[0], p[2], p[3], p[4], f))
    rows = []
    for email, meta in H.items():
        if email in existing: continue
        local, edom = email.split("@")
        srcs = meta["src"]
        sitedom = srcs[0].split("|")[0]
        key = sitedom.lower()
        org = None
        if key.endswith(".md") or key.endswith(".json") or "_" in key:
            hforg = sitedom.split("_")[0].lower()
            org = hfmap.get(hforg)
        if not org:
            org = hfmap.get(key)
        if not org:
            org = dom2org.get(key)
        if not org:
            org = dom2org.get(sitedom.lower().replace("www.", ""))
        orgname, country, models, weights, src_file = org if org else (sitedom, "", "", "", "?")
        same = edom.lower() == sitedom.lower().replace("www.", "") or edom.lower().endswith("." + sitedom.lower().replace("www.", "")) or sitedom.lower().replace("www.", "").endswith("." + edom.lower())
        cat = categorize(local)
        from_card = any(s.split("|")[0].endswith(".md") for s in srcs)
        if from_card and cat in ("Other", "General", "Support"):
            cat = "R&D-Research"
        elif cat == "Other" and MODEL_MAILBOX.search(local):
            cat = "R&D-Research"
        card = ""
        for sc in srcs:
            k = sc.split("|")[0]
            if k.endswith(".md") and k in hfman:
                card = hfman[k]; break
        rows.append({
            "card": card,
            "email": email, "org": orgname, "country": country, "models": models,
            "weights": weights, "cat": cat, "fit": FIT[cat],
            "name": guess_name(local), "site": sitedom, "ondomain": "yes" if same else "NO",
            "pages": ",".join(sorted({s.split("|")[1] for s in srcs}))[:120],
            "url": url_for(sitedom, srcs[0].split("|")[1]),
            "ctx": (meta["ctx"][0].replace("\t", " ") if meta["ctx"] else "")[:300],
        })
    rows.sort(key=lambda r: (r["org"].lower(), r["cat"], r["email"]))
    cols = ["email","org","country","cat","fit","name","ondomain","site","pages","url","models","weights","card","ctx"]
    with open("draft.tsv", "w") as fh:
        fh.write("\t".join(cols) + "\n")
        for r in rows:
            fh.write("\t".join(str(r[c]) for c in cols) + "\n")
    print("rows:", len(rows))
    print(collections.Counter(r["cat"] for r in rows).most_common())
    print("off-domain:", sum(1 for r in rows if r["ondomain"] == "NO"))
    print("unmapped orgs:", len({r["site"] for r in rows if r["org"] == r["site"]}))

main()
