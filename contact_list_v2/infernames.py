#!/usr/bin/env python3
"""Where an address is clearly first.last at a company domain, record the name as INFERRED (flagged)."""
import csv, json, re

ROLEWORDS = set("""open source oss customer assurance security reports report corporate press inquiry
inquiries media help helpdesk legal ext external investor relations onboarding info sgu privacy
compliance business operations ops llm lm team vulnerability disclosure inbound sales rgpd rssi ssi
dsa contact data protection ndpo office expert support complaints meldung cna coordination root temu
bsc ihub csail comms lcc france canada germany japan korea china india brazil global emea apac
partner partners partnership grants grant edu academy student students research dev devrel api
careers jobs hr talent recruit recruiting marketing comms communication communications news newsroom
trust safety ethics policy abuse postmaster admin general enquiry enquiries service services product
products billing finance account accounts order orders shop store event events community club
midm mimo kanana olmo tulu hunyuan sealion aina langtech ipr temu lti deqb acim ncm nirp hive
copyright dmca trademark gdpr dpo dataprotection datenschutz eurep aviso mentions legales
tech technical engineering design ui ux school university faculty dept department division group
lab labs center centre institute association foundation project projects program programs
assurance operations coordination reporting disclosure response responses request requests
bug bugs hunters bounty incident incidents soc csirt cert psirt vdp secalert slo
best talents zapros mobile commercial row eucommercial ombuds person miot openhome ldk
dedicated standard renewal upgrade cancellation deposit credit purchasing supplychain
hiring apply joinstage recrops letters notices licensing contracts futures momentum music
""".split())
NONNAME = re.compile(r"\d|^(mr|ms|dr|prof)$")

names = json.load(open("names.json"))
rows = list(csv.DictReader(open("curated.tsv"), delimiter="\t"))
PAT = re.compile(r"^([a-z]{3,})[._-]([a-z]{3,})$")
n = 0
for r in rows:
    e = r["email"]
    if e in names: continue
    local = e.split("@")[0]
    m = PAT.match(local)
    if not m: continue
    a, b = m.group(1), m.group(2)
    if a in ROLEWORDS or b in ROLEWORDS: continue
    if NONNAME.search(a) or NONNAME.search(b): continue
    names[e] = {"name": f"{a.capitalize()} {b.capitalize()}", "title": "", "page": "", "inferred": True}
    n += 1
json.dump(names, open("names.json", "w"), indent=1, ensure_ascii=False)
print("inferred names:", n, "| total named:", len(names))
print("  " + ", ".join(f"{e} -> {v['name']}" for e, v in names.items() if v.get("inferred")))
