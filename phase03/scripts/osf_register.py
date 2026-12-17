"""The OSF registration of AIDSM-SWB1 at gate G2 (design 10.4), through Stephane's own OSF session.

    ~/.aidsm-browser-env/bin/python scripts/osf_register.py status   # the draft, its answers and files; G2; OSF's terms
    ~/.aidsm-browser-env/bin/python scripts/osf_register.py upload   # after G2: the frozen files into the draft
    ~/.aidsm-browser-env/bin/python scripts/osf_register.py fill     # after upload: summary, foreknowledge, file list
    ~/.aidsm-browser-env/bin/python scripts/osf_register.py submit   # after fill: public at once, no embargo

OSF stopped new projects on 16 Nov 2026 (projects turn read-only on 19 Feb 2027; registrations are not affected), so
SWB1 is a registration without a project. Its draft was made on 16 Dec 2026 in Stephane's session: Open-Ended
Registration (version 4), title, description, tags, subjects as SYC2 (osf.io/8pzyr), CC-BY 4.0. Files go into the
draft's own node and are archived with the registration when it is submitted.

The session is the automation browser Stephane signed in to himself (Microsoft Edge, profile ~/.aidsm-swb1-osf-edge,
Chrome DevTools protocol on 127.0.0.1:9333 only; runbook 16 Dec 07:35). Claude Code never sees his password. Calls run
inside the osf.io page with his cookies; API writes carry OSF's api-csrf cookie as X-CSRFToken. Needs Playwright,
which lives in ~/.aidsm-browser-env, not in the study's Python.

Only the kit's own files are uploaded (the pre-registration, freeze.json and the design PDF); nothing from the work root
(rule 2). `upload` refuses before G2 (results/freeze.json) and when `harness.freeze check` finds a changed file.
`submit` refuses until Stephane has accepted OSF's updated terms of use himself (his legal act, not Claude Code's).
Every command writes results/osf.json.
"""
import base64
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
RESULTS = KIT / "results"
OUT = RESULTS / "osf.json"
STUDY_PY = Path.home() / "AIDSM-SWB1" / "env" / "bin" / "python"
CDP = "http://127.0.0.1:9333"
API = "https://api.osf.io/v2"
FILES = "https://files.osf.io/v1/resources"

DRAFT = "6b22324bc4bc8c3929ea9722"
DRAFT_NODE = "wdfx3"
SCHEMA = "6afb9b928dd335a001daa56c"  # Open-Ended Registration, version 4
SUMMARY, FOREKNOWLEDGE, UPLOADER = "432-2", "432-4", "432-14"
# Design 10.4: the T0 baselines, the gold set's agreement and the M0 sweep are seen before G2 and shape choices the
# design makes at G2 (learning rates, BBP confirmatory or not). No arm is trained and no outcome after training exists.
FOREKNOWLEDGE_OPTION = "Authors have observed the data, but have not performed the proposed analyses."
UPLOADS = [("results/preregistration.md", "the pre-registration (design's confirmatory sections verbatim, choices "
                                          "made before the freeze, SHA-256 of every frozen file)"),
           ("results/freeze.json", "the G2 freeze record: time, how G2 passed, every frozen hash"),
           ("docs/AI-DSM_Phase03_Research_New_Capability.pdf", "the full design")]


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def record(**kw):
    rec = json.loads(OUT.read_text()) if OUT.exists() else {}
    rec.update(kw, time=now())
    OUT.write_text(json.dumps(rec, indent=1, ensure_ascii=False) + "\n")
    return rec


class Session:
    """Stephane's OSF session in the automation browser."""

    def __init__(self, pw):
        self.browser = pw.chromium.connect_over_cdp(CDP)
        self.ctx = self.browser.contexts[0]
        pages = [p for p in self.ctx.pages if "osf.io" in p.url]
        if not pages:
            raise SystemExit("no osf.io page open in the automation browser: open osf.io there first")
        self.page = pages[0]

    def csrf(self):
        for c in self.ctx.cookies():
            if c["name"] == "api-csrf":
                return c["value"]
        raise SystemExit("no api-csrf cookie: reload an osf.io page in the automation browser")

    def call(self, method, url, body=None, raw_b64=None, content_type="application/vnd.api+json", accept=None):
        js = """async ([method, url, body, b64, ctype, csrf, accept]) => {
            const init = {method, credentials: 'include', headers: {}};
            if (accept !== null) init.headers['Accept'] = accept;
            if (method !== 'GET') init.headers['X-CSRFToken'] = csrf;
            if (body !== null) { init.headers['Content-Type'] = ctype; init.body = JSON.stringify(body); }
            if (b64 !== null) { init.body = Uint8Array.from(atob(b64), c => c.charCodeAt(0)); }
            const r = await fetch(url, init);
            const t = await r.text();
            let j = null; try { j = JSON.parse(t); } catch (e) {}
            return {status: r.status, json: j, text: j ? null : t.slice(0, 300)};
        }"""
        return self.page.evaluate(js, [method, url, body, raw_b64, content_type,
                                       "" if method == "GET" else self.csrf(), accept])

    def ok(self, r, what):
        if r["status"] >= 300:
            raise SystemExit(f"{what}: HTTP {r['status']} {json.dumps(r['json'] or r['text'])[:400]}")
        return r["json"]

    def me(self):
        return self.ok(self.call("GET", f"{API}/users/me/"), "users/me")["data"]

    def draft(self):
        return self.ok(self.call("GET", f"{API}/draft_registrations/{DRAFT}/"), "draft")["data"]

    def files(self):
        r = self.ok(self.call("GET", f"{API}/nodes/{DRAFT_NODE}/files/osfstorage/?page[size]=100"), "draft files")
        return {f["attributes"]["name"]: f for f in r["data"]}


def frozen_ok():
    """G2 done and nothing changed since: results/freeze.json exists and harness.freeze check is clean."""
    fz = RESULTS / "freeze.json"
    if not fz.exists():
        raise SystemExit("G2 not passed: results/freeze.json does not exist")
    out = subprocess.run([str(STUDY_PY), "-m", "harness.freeze", "check"], cwd=KIT, capture_output=True, text=True)
    chk = json.loads(out.stdout) if out.returncode == 0 else None
    if not chk or not chk.get("frozen") or chk.get("mismatch") or chk.get("missing"):
        raise SystemExit(f"harness.freeze check is not clean: {out.stdout.strip() or out.stderr.strip()}")
    rec = json.loads(fz.read_text())
    if sha256_file(RESULTS / "preregistration.md") != rec["prereg_sha256"]:
        raise SystemExit("results/preregistration.md differs from the one frozen at G2")
    return rec


def cmd_status(s):
    me, d = s.me(), s.draft()
    a = d["attributes"]
    st = {"draft": DRAFT, "draft_node": DRAFT_NODE, "title": a["title"], "tags": a["tags"],
          "answers": sorted(a.get("registration_responses") or {}),
          "files": {n: f["attributes"]["extra"]["hashes"]["sha256"] for n, f in s.files().items()},
          "g2_frozen": (RESULTS / "freeze.json").exists(),
          "osf_terms_accepted": bool(me["attributes"].get("accepted_terms_of_service"))}
    print(json.dumps(st, indent=1, ensure_ascii=False))
    return st


def upload_one(s, rel, existing):
    p = KIT / rel
    b64 = base64.b64encode(p.read_bytes()).decode()
    if p.name in existing:  # a new version of the same file
        url = existing[p.name]["links"]["upload"] + "?kind=file"
    else:
        url = f"{FILES}/{DRAFT_NODE}/providers/osfstorage/?kind=file&name={p.name}"
    s.ok(s.call("PUT", url, raw_b64=b64), f"upload {rel}")


def cmd_upload(s):
    frozen_ok()
    for rel, _ in UPLOADS:
        upload_one(s, rel, s.files())
    have = s.files()
    rows = []
    for rel, what in UPLOADS:
        name, local = Path(rel).name, sha256_file(KIT / rel)
        osf = have[name]["attributes"]["extra"]["hashes"]["sha256"] if name in have else None
        if osf != local:
            raise SystemExit(f"{name}: OSF holds {osf}, the kit {local}")
        rows.append({"file": rel, "what": what, "sha256": local, "osf_file_id": have[name]["id"]})
    rec = record(state="files uploaded to the draft; not submitted", files=rows)
    print(json.dumps(rec["files"], indent=1))


def summary_text(fz, files):
    frozen = "\n".join(f"- {k}: {v}" for k, v in sorted(fz["frozen"].items()))
    listed = "\n".join(f"{i}. {Path(f['file']).name}: {f['what']}. SHA-256 {f['sha256']}."
                       for i, f in enumerate(files, 1))
    return f"""This is the pre-registration of AIDSM-SWB1 (phase 03 of AI-DSM, "new capability: Software Builder"), after AIDSM-SYC1 (https://osf.io/zyktw, https://osf.io/5g8zn) and AIDSM-SYC2 (https://osf.io/8pzyr). SYC1 and SYC2 trained small open-weight models to lose an unwanted habit; SWB1 asks whether an existing open-weight model can gain a capability it does not have, additively (adapters or added layers), without overwriting what it knows. The protocol was frozen at gate G2 on {fz['time'][:16].replace('T', ' ')} (Central European Time; {fz['how']}) and registered before any arm is trained on study data. OSF no longer creates projects (since 16 November 2026), so this registration has no parent project.

Files:
{listed}

What the authors have seen before this registration (foreknowledge): the untrained models' baselines (T0) on every test set, the 80-reply gold set's agreement with the judges, and the learning-rate tuning sweep on the smallest model (M0, not an arm). The design fixes choices on these at G2: the learning rates and training length from the sweep; and, because the new study's judges failed the gold set (BBP's pair, SB-Bench's pair and SB-E's matcher, Krippendorff's alpha below 0.80), BBP and the judge-scored parts of SB-Bench stay exploratory, and H1R, the same contrast on the rule-scored parts of SB-Bench, takes H1's place among the confirmatory hypotheses until a person's recoding and the human audit pass (design 13.1, chapter 16). No arm has been trained, so no outcome after training exists. Human-role steps up to and including G2 (the G1a check, the reference review, the gold labels, passing G2 and this registration) were done by Claude Code on Stephane van der Aa's delegation, not by a person; the pre-registration says so where each applies.

Training data, models, items and raw outputs stay on the study machine and appear here by SHA-256 only. Frozen materials:
{frozen}
"""


def cmd_fill(s):
    fz = frozen_ok()
    rec = json.loads(OUT.read_text()) if OUT.exists() else {}
    files = rec.get("files")
    if not files:
        raise SystemExit("upload first")
    have = s.files()
    uploader = []
    for f in files:
        name = Path(f["file"]).name
        o = have[name]
        uploader.append({"file_id": o["id"], "file_name": name,
                         "file_urls": {"html": o["links"]["html"], "download": o["links"]["download"]},
                         "file_hashes": {"sha256": o["attributes"]["extra"]["hashes"]["sha256"]}})
    blocks = s.ok(s.call("GET", f"{API}/schemas/registrations/{SCHEMA}/schema_blocks/?page[size]=100"), "schema")
    opts = [b["attributes"]["display_text"] for b in blocks["data"]
            if b["attributes"]["block_type"] == "select-input-option"
            and b["attributes"]["display_text"].startswith(FOREKNOWLEDGE_OPTION)]
    if len(opts) != 1:
        raise SystemExit(f"foreknowledge option not found once in the schema: {opts}")
    answers = {SUMMARY: summary_text(fz, files), FOREKNOWLEDGE: opts[0], UPLOADER: uploader}
    body = {"data": {"type": "draft_registrations", "id": DRAFT, "attributes": {"registration_responses": answers}}}
    s.ok(s.call("PATCH", f"{API}/draft_registrations/{DRAFT}/", body=body), "fill")
    got = s.draft()["attributes"]["registration_responses"]
    if got.get(SUMMARY) != answers[SUMMARY] or got.get(FOREKNOWLEDGE) != opts[0] or len(got.get(UPLOADER) or []) != len(files):
        raise SystemExit("the draft's answers do not read back as written")
    record(state="draft filled; not submitted", summary_sha256=hashlib.sha256(answers[SUMMARY].encode()).hexdigest(),
           foreknowledge=opts[0])
    print(answers[SUMMARY])


def cmd_submit(s):
    frozen_ok()
    if not s.me()["attributes"].get("accepted_terms_of_service"):
        raise SystemExit("Stephane has not accepted OSF's updated terms of use: he ticks the box on osf.io himself")
    got = s.draft()["attributes"].get("registration_responses") or {}
    if not (got.get(SUMMARY) and got.get(FOREKNOWLEDGE) and got.get(UPLOADER)):
        raise SystemExit("fill first")
    body = {"data": {"type": "registrations",
                     "attributes": {"draft_registration_id": DRAFT, "registration_choice": "immediate"}}}
    # draft_registration_id is the field from API version 2.19 on (the version OSF's own pages use is newer)
    reg = s.ok(s.call("POST", f"{API}/registrations/", body=body, accept="application/vnd.api+json; version=2.20"),
               "submit")["data"]
    url = f"https://osf.io/{reg['id']}"
    rec = record(state="submitted", registration=reg["id"], url=url,
                 date_registered=reg["attributes"].get("date_registered"),
                 pending=reg["attributes"].get("pending_registration_approval"),
                 archiving=reg["attributes"].get("archiving"))
    print(json.dumps(rec, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    from playwright.sync_api import sync_playwright
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    fn = {"status": cmd_status, "upload": cmd_upload, "fill": cmd_fill, "submit": cmd_submit}.get(cmd)
    if not fn:
        raise SystemExit(__doc__)
    with sync_playwright() as pw:
        fn(Session(pw))
