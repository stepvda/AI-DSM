#!/usr/bin/env python3
"""Keep only addresses that belong to the organization itself and are relevant to AI model work."""
import csv, json, re, sys, os, collections

DROP_DOMAINS = {
 "gmail.com","googlegroups.com","googlemail.com","outlook.com","hotmail.com","yahoo.com","qq.com",
 "163.com","126.com","protonmail.com","proton.me","icloud.com","superhuman.com","zapier.com",
 "acme.co","example.co","withpersona.com","gdpr-rep.com","gdprlocal.com","kimchang.com",
 "onegravity.com","westbrandmarketing.com","in.mpms.mufg.com","seitosei-actifin.com",
 "lindholmen.se","innovationskane.com","vaxjo.se","imy.se","lavva.pt","lrz.de","ray.remote",
 "companyname.com","semanticscolar.org","stagingunbabel.wpengine.com","wpengine.com",
 "andrew.cmu.edu","cs.cmu.edu","aucegypt.edu","uor.mel","sentry.io","mail.ru",
}
# organisation's own additional domains (verified by name match or known corporate structure)
ALT_OK = {
 "repl.it":"Replit","hf.co":"Hugging Face","sea.com":"Sea AI Lab","zohocorp.com":"Zoho",
 "zoho.jp":"Zoho","zoho.eu":"Zoho","kunlun-inc.com":"Kunlun Tech / Skywork","poly.ai":"PolyAI",
 "insilico.ai":"Insilico Medicine","insilicomedicine.com":"Insilico Medicine",
 "crusoeenergy.com":"Crusoe","lambda.ai":"Lambda","genesis.ml":"Genesis Molecular AI",
 "cresta.ai":"Cresta","replika.ai":"Luka (Replika)","redis.com":"Redis","stackit.cloud":"StackIT",
 "tilde.ai":"Tilde","allenai.org":"Allen Institute for AI (AI2)","baai.ac.cn":"BAAI (Beijing Academy of AI)",
 "swiss-ai.org":"Swiss AI Initiative","bsc.es":"Barcelona Supercomputing Center",
 "xiaomi.com":"Xiaomi","kt.com":"KT Corporation","kakaocorp.com":"Kakao","nvidia.com":"NVIDIA",
 "stability.ai":"Stability AI","writer.com":"Writer","ntnu.no":"NTNU NorwAI","kaist.ac.kr":"KAIST",
 "yandex-team.ru":"Yandex","xiaobing.ai":"Xiaoice","blackforestlabs.ai":"Black Forest Labs","uio.no":"University of Oslo LTG",
 "alibaba-inc.com":"Alibaba Cloud / Qwen","sberbank.ru":"Sber / GigaChat",
 "vut.cz":"Brno University of Technology","fit.vut.cz":"Brno University of Technology",
 "fit.vutbr.cz":"Brno University of Technology","navercorp.com":"Naver",
 "minimaxi.com":"MiniMax","modelbest.cn":"OpenBMB / ModelBest","zhipuai.cn":"Zhipu AI / Z.ai",
 "iflytek.com":"iFlytek","baichuan-inc.com":"Baichuan AI","deepseek.com":"DeepSeek",
 "sk.com":"SK Telecom","meta.com":"Meta AI","ifi.uio.no":"University of Oslo LTG",
 "nask.pl":"NASK","aisingapore.org":"AI Singapore","cohere.com":"Cohere","01.ai":"01.AI",
 "uni-wuerzburg.de":"University of Wurzburg","ku.edu.tr":"Koc University KUIS AI",
 "cenia.cl":"CENIA","amii.ca":"Amii","arcinstitute.org":"Arc Institute","ai.se":"AI Sweden",
 "vinai.io":"VinAI","viettel.com.vn":"Viettel","mediatek.com":"MediaTek","kb.se":"National Library of Sweden (KBLab)",
 "nb.no":"National Library of Norway","tno.nl":"TNO","surf.nl":"SURF","alexandra.dk":"Alexandra Institute",
 "turkunlp.org":"TurkuNLP","utu.fi":"TurkuNLP","helsinki.fi":"University of Helsinki",
 "unbabel.com":"Unbabel","maritaca.ai":"Maritaca AI","lelapa.ai":"Lelapa AI","instadeep.com":"InstaDeep",
 "iais.fraunhofer.de":"Fraunhofer IAIS","fraunhofer.de":"Fraunhofer IAIS","dfki.de":"DFKI",
 "ethz.ch":"ETH Zurich","epfl.ch":"EPFL","hessian.ai":"Hessian.AI",
}
ORG_DROP = {"Aalto University"}
ACAD_KEEP = {
 "Swiss AI Initiative","Mila Quebec AI Institute","Vector Institute","MIT CSAIL","IIIT Hyderabad",
 "LLM-jp","National Institute of Informatics","RIKEN","AIST","Matsuo Lab (University of Tokyo)",
 "KAIST","ETRI","SEA-LION (AI Singapore)","HPLT Project","OpenGPT-X","PLLuM","Amii","CENIA",
 "Charles University UFAL","University of Oslo LTG","Brno University of Technology",
}
ACADEMIC_FILES = {"academic.tsv"}
AI_WORDS = re.compile(r"(ai|nlp|llm|ml|lab|research|model|language|data|science|compute|digital|innov|tech|press|media|comm|info|contact|hello|partner|collab|grant|dean|director|office)", re.I)

rows = list(csv.DictReader(open("draft.tsv"), delimiter="\t"))
acad_orgs = set()
if os.path.exists("v2_academic.tsv"):
    acad_orgs = {l.split("\t")[0] for l in open("v2_academic.tsv")}
UNI_ADMIN = re.compile(r"(admission|admissions|dining|catering|housing|alumni|library|registrar|bursar|tuition|scholarship|placement|hostel|sport|estate|parking|conference|travel|payroll|procurement|facilit|student|undergrad|postgrad|exam|ticket|shop|donation|giving|fundrais)", re.I)

def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower())

kept, dropped = [], collections.Counter()
for r in rows:
    email = r["email"]; local, edom = email.split("@")
    org = r["org"]
    if org in ORG_DROP:
        dropped["organisation not a model producer"] += 1; continue
    if edom in DROP_DOMAINS:
        dropped["third-party/personal-webmail"] += 1; continue
    site = r["site"].lower().replace("www.", "")
    ok_dom = (r["ondomain"] == "yes")
    if not ok_dom:
        if ALT_OK.get(edom) == org: ok_dom = True
        elif norm(org) and (norm(org)[:12] in norm(edom.split(".")[0]) or norm(edom.split(".")[0]) in norm(org)):
            ok_dom = True
        elif edom in ALT_OK: ok_dom = True
    if not ok_dom:
        dropped["domain not the organisation's"] += 1; continue
    if re.search(r"(alarm|alarmzentrale|notruf|emergency|postmaster|webmaster|noreply|no-reply|mailer|bounce|unsubscribe|spam|phishing|test|demo)", local, re.I):
        dropped["system / emergency mailbox"] += 1; continue
    if UNI_ADMIN.search(local):
        dropped["university administration"] += 1; continue
    if org in acad_orgs and org not in ACAD_KEEP:
        dropped["university not a model producer"] += 1; continue
    if org in acad_orgs and not AI_WORDS.search(local) and not r["name"]:
        dropped["academic, not model-related"] += 1; continue
    if len(local) > 30 or local.count(".") > 3:
        dropped["implausible local part"] += 1; continue
    kept.append(r)

print("kept:", len(kept))
for k, v in dropped.most_common(): print(f"  dropped {v:4d}  {k}")
w = csv.DictWriter(open("curated.tsv", "w"), fieldnames=rows[0].keys(), delimiter="\t")
w.writeheader(); w.writerows(kept)
print(collections.Counter(r["cat"] for r in kept).most_common())
print("orgs:", len({r["org"] for r in kept}))
