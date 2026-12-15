#!/usr/bin/env python3
"""AIDSM-SWB1 stage E1: build the Software Builder training data (design chapters 5 and 6, pipeline P1-P10).

    ~/AIDSM-SWB1/env/bin/python phase03/scripts/build_training_data.py            # everything
    ~/AIDSM-SWB1/env/bin/python phase03/scripts/build_training_data.py --no-history

Reads the own repositories in ~/Dev (config/sources.yaml) read-only, at their current HEAD commit where they are git
repositories, and writes one folder per functional block under the work root (~/AIDSM-SWB1/training_data, linked as
phase03/training_data), each with the ten source-family folders S01-S10 of the design (section 5.1).

What this script builds (P1 inventory, P2 cleaning, P3 parsing, P4 linking by headings and paths, P6 chunking,
P7 format F1 and history rows, P8 exact deduplication and the decontamination skip list, P9 split marks, P10 manifest): every family that can be made
from the sources as they are. What it does not build is left as a README that says what is pending and why: the
teacher-model derivations of P5 and formats F2-F10, the live crawl of S04, the dialogues of S08 and the replay of
S10. Nothing is invented to fill a folder.

P8 decontamination: scripts/decontaminate.py checks the rows against every test set and writes a skip list (row
ids, no text) in the work root; this script leaves those train rows out (--skip; by default the list named in
results/E1_decontamination.json, SHA-256 checked) and logs them in MANIFEST.json ("decontamination") and, with their
text, in _meta/decontaminated.jsonl, which the next decontamination run reads again. Without a skip list the output
is what it was before P8.

Only paths, counts and fingerprints go into phase03/results; no training text is written inside the git kit.
"""
import argparse
import datetime as dt
import fnmatch
import hashlib
import html
import json
import os
import posixpath
import re
import subprocess
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import yaml

KIT = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((KIT / "config" / "sources.yaml").read_text(encoding="utf-8"))
WORK = Path(os.path.expanduser(CFG["work_root"]))
OUT = WORK / "training_data"
DEV = Path(os.path.expanduser(CFG["dev_root"]))
PDFTOTEXT = "/opt/homebrew/bin/pdftotext"
MIN_TOK, MAX_TOK = CFG["chunk_tokens"]
TARGET_TOK = 900

FAMILIES = {
    "S01": ("S01_fdd", "Functional designs (FDD)", "C2-C4: what software does and why"),
    "S02": ("S02_technical_architecture", "Technical architecture (TA)", "C5-C6: how software is built and connected"),
    "S03": ("S03_requirements_processes", "Requirements and business processes", "C1-C3: what businesses need"),
    "S04": ("S04_live_discovery", "Discovery of live systems", "C2, C5, C7: how software actually behaves"),
    "S05": ("S05_market", "Market information", "C4, C8: who leads in each area, and why"),
    "S06": ("S06_sales_models", "Sales models", "C8: how businesses value each area"),
    "S07": ("S07_block_code", "The block library (code)", "C5-C7: the blocks themselves"),
    "S08": ("S08_elicitation_dialogues", "Elicitation dialogues", "C1-C2: asking the right questions"),
    "S09": ("S09_worked_builds", "Worked builds", "C3-C7 together"),
    "S10": ("S10_replay", "Replay data", "keeping old skills"),
}

# ------------------------------------------------------------------ P2 cleaning rules
SKIP_DIRS = {"node_modules", "dist", "build", ".next", "coverage", "__pycache__", ".venv", "venv", ".git", "vendor",
             "third_party", "Pods", "DerivedData", ".gradle", ".idea", ".vscode", ".cache", ".turbo", ".pytest_cache",
             ".mypy_cache", "out", ".kilo", ".kilocode", "site-packages", ".expo"}
SKIP_EXT = set(".png .jpg .jpeg .gif .webp .svg .ico .icns .bmp .tif .tiff .heic .mp4 .mov .m4v .avi .mkv .mp3 .wav .m4a "
               ".aac .ogg .flac .webm .pptx .xlsx .xls .key .numbers .pages .zip .gz .tgz .tar .7z .rar .dmg .pkg .exe .dll "
               ".so .dylib .a .o .class .jar .aar .apk .ipa .woff .woff2 .ttf .otf .eot .db .sqlite .sqlite3 .db-shm "
               ".db-wal .csv .tsv .parquet .npy .npz .pt .pth .bin .safetensors .gguf .onnx .map .snap .pem .p12 .pfx "
               ".keystore .jks .crt .cer .der .log .lock .css .scss .sass .less .wasm .pyc .ds_store .xcuserstate "
               ".pbxproj .plist .storyboard .xib .xcassets .mobileprovision .entitlements".split())
SKIP_NAMES = {"pnpm-lock.yaml", "package-lock.json", "yarn.lock", "poetry.lock", "requirements.lock", "cargo.lock",
              "gemfile.lock", "go.sum", "keystore.properties", ".env", ".npmrc", ".pypirc", ".netrc", "id_rsa", "id_ed25519"}
SKIP_NAME_RE = re.compile(r"(^\.env(\.|$))|(\.env$)|(^credentials)|(^secrets?\b)|(\.min\.(js|css)$)|(^id_(rsa|ed25519|ecdsa))",
                          re.I)
CODE_EXT = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".py", ".go", ".swift", ".kt", ".kts", ".java", ".sql", ".sh",
            ".gs", ".vue", ".svelte", ".rb", ".php", ".m", ".h", ".c", ".cc", ".cpp", ".rs", ".html", ".bash", ".zsh"}
DOC_EXT = {".md", ".markdown", ".rst", ".txt", ".docx", ".pdf"}
CONFIG_NAMES = {"package.json", "pyproject.toml", "requirements.txt", "docker-compose.yml", "docker-compose.yaml",
                "dockerfile", "tsconfig.json", "makefile", "caddyfile", "vite.config.ts", "vitest.config.ts",
                "tsup.config.ts", "electron-builder.yml", "build.gradle.kts", "settings.gradle.kts", "package.swift",
                "go.mod", "netlify.toml", "livekit.yaml", "gateway.toml", "app.json", "manifest.json"}

HIGH_SECRETS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "private key block"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "AWS access key"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b"), "GitHub token"),
    (re.compile(r"\bgithub_pat_[A-Za-z0-9_]{40,}\b"), "GitHub token"),
    (re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}\b"), "Slack token"),
    (re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b"), "Anthropic key"),
    (re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9]{32,}\b"), "API secret key"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "Google API key"),
    (re.compile(r"\bhf_[A-Za-z0-9]{30,}\b"), "Hugging Face token"),
    (re.compile(r"\b(?:sk|rk)_live_[A-Za-z0-9]{20,}\b"), "Stripe key"),
    (re.compile(r"PrivateKey\s*=\s*[A-Za-z0-9+/]{42,44}={0,2}"), "WireGuard key"),
    (re.compile(r"\beyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{20,}"), "JSON web token"),
]
GENERIC_SECRET = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token|client[_-]?secret|private[_-]?key|"
    r"bearer)(['\"]?\s*[:=]\s*)(['\"])([^'\"\s]{8,})\3")
ENV_SECRET = re.compile(r"(?m)^(\s*[A-Z][A-Z0-9_]*(?:KEY|SECRET|TOKEN|PASSWORD|PASSWD)[A-Z0-9_]*\s*=\s*)(\S{8,})\s*$")
PLACEHOLDER = re.compile(r"(?i)example|changeme|change-me|xxx|your|<|\$\{|process\.env|os\.environ|getenv|test|dummy|fake|"
                         r"placeholder|\*\*\*|redacted|secret123|password1|hunter2|sample|demo|todo|none|null|undefined")
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}\b")
EMAIL_OK_DOMAINS = re.compile(r"(?i)(^|\.)(example\.(com|org|net)|example|test|invalid|localhost|local|anthropic\.com|"
                              r"users\.noreply\.github\.com)$")
EMAIL_OK_LOCAL = re.compile(r"(?i)^(no-?reply|postmaster|abuse|mailer-daemon|dmarc|support|info|hello|admin|webmaster|"
                            r"hostmaster|security|privacy|contact|sales|billing|help|team|bounce|notifications?)$")


class Cleaner:
    """P2: decides what may enter the training data, redacts what must not, and logs every removal (paths only)."""

    def __init__(self):
        self.removed = []                  # {repo, path, reason}
        self.redactions = Counter()        # (block, kind) -> count

    def high_secret(self, text):
        for rx, label in HIGH_SECRETS:
            if rx.search(text):
                return label
        return None

    def redact(self, text, block):
        def gen(m):
            if PLACEHOLDER.search(m.group(4)):
                return m.group(0)
            self.redactions[(block, "secret value")] += 1
            return f"{m.group(1)}{m.group(2)}{m.group(3)}<REDACTED>{m.group(3)}"

        def env(m):
            if PLACEHOLDER.search(m.group(2)):
                return m.group(0)
            self.redactions[(block, "secret value")] += 1
            return f"{m.group(1)}<REDACTED>"

        def mail(m):
            addr = m.group(0)
            local, _, domain = addr.partition("@")
            if EMAIL_OK_DOMAINS.search(domain) or EMAIL_OK_LOCAL.match(local):
                return addr
            self.redactions[(block, "email address")] += 1
            return "person@example.com"

        text = GENERIC_SECRET.sub(gen, text)
        text = ENV_SECRET.sub(env, text)
        return EMAIL.sub(mail, text)

    def skip_reason(self, rel, size, excludes):
        parts = rel.split("/")
        name = parts[-1]
        low = name.lower()
        ext = os.path.splitext(low)[1]
        neg = [p[1:] for p in excludes if p.startswith("!")]
        pos = [p for p in excludes if not p.startswith("!")]
        if any(fnmatch.fnmatch(rel, p) for p in pos) and not any(fnmatch.fnmatch(rel, p) for p in neg):
            return "excluded by the source rules"
        if any(p in SKIP_DIRS for p in parts[:-1]):
            return "dependency, build or tool folder"
        if low in SKIP_NAMES or SKIP_NAME_RE.search(name):
            return "lockfile, credential or minified file"
        if ext in SKIP_EXT:
            return f"binary, media or data file ({ext})"
        if size > CFG["max_file_kb"] * 1024 and ext not in (".docx", ".pdf", ".md"):
            return f"larger than {CFG['max_file_kb']} KB (treated as generated)"
        return None


# ------------------------------------------------------------------ helpers
def tok(text):
    return max(1, len(text) // 4)


def sha(text):
    return hashlib.sha256(text.encode("utf-8", "replace")).hexdigest()


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def is_test(rel):
    return bool(re.search(r"(^|/)(test|tests|__tests__|e2e|spec|specs)/", rel) or
                re.search(r"\.(test|spec)\.[a-z]+$", rel) or re.search(r"(^|/)test_[^/]+\.py$", rel) or
                re.search(r"_test\.(go|py)$", rel))


def kind_of(rel):
    name = rel.rsplit("/", 1)[-1].lower()
    ext = os.path.splitext(name)[1]
    if name in CONFIG_NAMES or name.startswith("dockerfile") or (ext in (".toml", ".yaml", ".yml") and "lock" not in name):
        return "config"
    if ext in DOC_EXT:
        return "doc"
    if ext in CODE_EXT:
        return "test" if is_test(rel) else "code"
    return None


def repo_root(repo):
    """Where a repository is read: `root` (a path, ~ allowed; e.g. a repository's .git restored into the work root
    from the owner's archive) or dev_root/`path`."""
    return Path(repo["root"]).expanduser() if repo.get("root") else DEV / repo["path"]


def repo_rev(repo):
    """The commit a git repository is read at: `rev` (e.g. a branch whose worktree is gone), else HEAD."""
    return repo.get("rev") or "HEAD"


def read_repo(repo):
    """P1: every file of a repository with its content; git repositories are read at HEAD or `rev` (exact,
    commit-pinned). Public blocks are read from their checked-out working tree at the pinned commit (no lazy fetches)."""
    root = repo_root(repo)
    files = []
    if repo.get("git"):
        commit = run(["git", "-C", str(root), "rev-parse", repo_rev(repo)]).stdout.strip()
        tree = run(["git", "-C", str(root), "ls-tree", "-r", "-z", "--long", commit]).stdout
        entries = []
        for rec in tree.split("\0"):
            if not rec:
                continue
            meta, path = rec.split("\t", 1)
            mode, typ, obj, size = meta.split()
            if typ == "blob" and mode != "120000":
                entries.append((path, obj, int(size) if size != "-" else 0))
        return commit, entries
    commit = repo.get("commit") or "working-tree@" + dt.datetime.now().strftime("%Y-%m-%d")
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in fns:
            p = Path(dp) / fn
            if p.is_symlink():
                continue
            files.append((str(p.relative_to(root)), None, p.stat().st_size))
    return commit, files


class BlobReader:
    def __init__(self, root):
        self.root = root
        self.proc = subprocess.Popen(["git", "-C", str(root), "cat-file", "--batch"], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE)

    def get(self, obj):
        self.proc.stdin.write((obj + "\n").encode())
        self.proc.stdin.flush()
        header = self.proc.stdout.readline().decode()
        size = int(header.split()[2])
        data = self.proc.stdout.read(size)
        self.proc.stdout.read(1)
        return data

    def close(self):
        self.proc.stdin.close()
        self.proc.wait()


def decode(data):
    if b"\0" in data[:4096]:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def docx_to_md(data):
    import io
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(io.BytesIO(data))
    out = []
    for child in d.element.body.iterchildren():
        tag = child.tag.split("}")[1]
        if tag == "p":
            p = Paragraph(child, d)
            t = p.text.strip()
            if not t:
                continue
            st = p.style.name if p.style is not None else ""
            m = re.match(r"Heading (\d)", st)
            if m:
                out.append("#" * int(m.group(1)) + " " + t)
            elif st == "Title":
                out.append("# " + t)
            elif "List" in st:
                out.append("- " + t)
            else:
                out.append(t)
        elif tag == "tbl":
            for r in Table(child, d).rows:
                cells = []
                for c in r.cells:
                    cells.append(c.text.replace("\n", " / ").strip())
                out.append("| " + " | ".join(cells) + " |")
        out.append("")
    return "\n".join(out)


def pdf_to_text(data):
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(data)
        f.flush()
        r = run([PDFTOTEXT, "-layout", f.name, "-"])
    return r.stdout if r.returncode == 0 else ""


def html_to_text(text):
    text = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>", " ", text)
    text = re.sub(r"(?i)<br\s*/?>|</(p|div|h[1-6]|li|tr|section)>", "\n", text)
    text = re.sub(r"(?i)<h([1-6])[^>]*>", lambda m: "\n" + "#" * int(m.group(1)) + " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = html.unescape(text)
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t]+", " ", text)).strip()


# ------------------------------------------------------------------ P6 chunking
DECL = re.compile(r"^(export\s+|async\s+|default\s+|public\s+|private\s+|internal\s+|open\s+|final\s+|static\s+|"
                  r"@\w+(\([^)]*\))?\s*)*(function|class|const|let|var|interface|type|enum|def|func|struct|protocol|"
                  r"extension|fun|object|describe|it|test|module|CREATE|create|router|app)\b")
IMPORT = re.compile(r"^\s*(import\b|from\s+\S+\s+import|export\s+\*\s+from|export\s+\{[^}]*\}\s+from|const\s+\w+\s*=\s*"
                    r"require\(|package\s|use\s|#include|require_relative)")
COMMENT = {".py": "#", ".sh": "#", ".bash": "#", ".zsh": "#", ".rb": "#", ".sql": "--", ".html": "<!--"}


def split_lines_by_size(lines, start, target):
    out, cur, cur_tok = [], [], 0
    first = start
    for i, line in enumerate(lines):
        cur.append(line)
        cur_tok += tok(line) + 1
        if cur_tok >= target and (not line.strip() or cur_tok >= target * 1.6):
            out.append((first, first + len(cur) - 1, cur))
            first += len(cur)
            cur, cur_tok = [], 0
    if cur:
        out.append((first, first + len(cur) - 1, cur))
    return out


def chunk_code(text, rel):
    """One piece = one or more top-level declarations (or the whole file if small), with the file's imports."""
    lines = text.splitlines()
    if tok(text) <= MAX_TOK:
        return [(1, len(lines), text)]
    imports = [l for l in lines[:120] if IMPORT.match(l)][:30]
    bounds = [0] + [i for i, l in enumerate(lines) if i > 0 and l and not l[0].isspace() and DECL.match(l)] + [len(lines)]
    segs = [(bounds[k], bounds[k + 1]) for k in range(len(bounds) - 1) if bounds[k + 1] > bounds[k]]
    pieces, cur_a, cur_b, cur_tok = [], None, None, 0
    for a, b in segs:
        seg_tok = sum(tok(l) + 1 for l in lines[a:b])
        if cur_a is not None and cur_tok + seg_tok > MAX_TOK:
            pieces.append((cur_a, cur_b))
            cur_a, cur_tok = None, 0
        if cur_a is None:
            cur_a = a
        cur_b = b
        cur_tok += seg_tok
        if cur_tok >= TARGET_TOK:
            pieces.append((cur_a, cur_b))
            cur_a, cur_tok = None, 0
    if cur_a is not None:
        pieces.append((cur_a, cur_b))
    out = []
    cmt = COMMENT.get(os.path.splitext(rel)[1], "//")
    for a, b in pieces:
        sub = lines[a:b]
        parts = [(a + 1, b, sub)] if sum(tok(l) + 1 for l in sub) <= MAX_TOK * 1.3 else \
            [(a + x + 1, a + y + 1, s) for x, y, s in split_lines_by_size(sub, 0, TARGET_TOK)]
        for x, y, s in parts:
            body = "\n".join(s)
            if a > 0 and imports:
                body = f"{cmt} imports of this file:\n" + "\n".join(imports) + f"\n{cmt} ...\n" + body
            out.append((x, y, body))
    return out


HEAD_RE = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")


def md_sections(text):
    """Split markdown into sections by headings (outside code fences): [(heading_path, text)]."""
    out, path, buf, fence = [], [], [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            fence = not fence
        m = None if fence else HEAD_RE.match(line)
        if m:
            if any(x.strip() for x in buf):
                out.append((list(path), "\n".join(buf).strip()))
            level = len(m.group(1))
            path = path[:level - 1] + [""] * max(0, level - 1 - len(path))
            path = path[:level - 1] + [m.group(2).strip()]
            buf = [line]
        else:
            buf.append(line)
    if any(x.strip() for x in buf):
        out.append((list(path), "\n".join(buf).strip()))
    return [(p, t) for p, t in out if t]


def size_sections(items):
    """Merge small neighbouring sections with the same route; split large ones at paragraph boundaries."""
    merged = []
    for key, path, text in items:
        if merged and merged[-1][0] == key and tok(merged[-1][2]) < MIN_TOK and tok(merged[-1][2]) + tok(text) <= MAX_TOK:
            merged[-1] = (key, merged[-1][1], merged[-1][2] + "\n\n" + text)
        else:
            merged.append((key, path, text))
    out = []
    for key, path, text in merged:
        if tok(text) <= MAX_TOK:
            out.append((key, path, text))
            continue
        paras, cur = re.split(r"\n\s*\n", text), []
        for para in paras:
            if cur and tok("\n\n".join(cur + [para])) > TARGET_TOK:
                out.append((key, path, "\n\n".join(cur)))
                cur = []
            if tok(para) > MAX_TOK * 1.3:
                for _, _, s in split_lines_by_size(para.splitlines(), 0, TARGET_TOK):
                    out.append((key, path, "\n".join(s)))
            else:
                cur.append(para)
        if cur:
            out.append((key, path, "\n\n".join(cur)))
    return out


# ------------------------------------------------------------------ P4 routing: blocks and families
OVM = CFG["ovm_blocks"]
# Public open-source blocks (design 5.3; config/public_blocks.yaml, downloaded by scripts/public_blocks.py)
PUB = yaml.safe_load((KIT / "config" / "public_blocks.yaml").read_text(encoding="utf-8"))
PUB_ROOT = Path(os.path.expanduser(PUB["download_root"]))
PUB_BLOCKS = {v["block"]: v for v in PUB["blocks"].values() if v.get("role") in ("training", "heldout")}
PERMISSIVE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "0BSD", "Unlicense"}
HELDOUT = set(CFG["heldout_proposed"]) | {b for b, v in PUB_BLOCKS.items() if v["role"] == "heldout"}
for _v in PUB["blocks"].values():          # kill criterion K7: copyleft or unclear licences never train
    if _v.get("role") == "training" and _v["licence"] not in PERMISSIVE:
        raise SystemExit(f"K7: public block {_v['block']} has licence {_v['licence']} and role training")
PRIMARY, SECONDARY = {}, {}
for bid, b in OVM.items():
    for t in b.get("tokens", []):
        (SECONDARY if b.get("secondary") else PRIMARY)[t] = bid
AMBIGUOUS = {"When", "Help", "Notes", "Tasks", "Forms", "Groups", "Messages", "Project", "Meet", "Docs", "Today", "Admin",
             "Music", "Games", "Website", "Mail", "Directory", "Platform"}
NAME_TO_BLOCK = {b["name"]: bid for bid, b in OVM.items()}
NAME_TO_BLOCK.update({"Claude connector": "ovm-api-connector", "Platform API": "ovm-api-connector",
                      "MCP": "ovm-api-connector", "Mail Desktop": "ovm-desktop", "AI assistance": "ovm-ai-assistant",
                      "Migration": "ovm-migration", "Gmail and Microsoft 365 parity": "ovm-migration",
                      "Mail platform": "ovm-platform", "Apps platform": "ovm-drive",
                      "Business suite": "ovm-suite-framework", "business suite": "ovm-suite-framework",
                      "The business suite": "ovm-suite-framework", "VoiceNotes": "ovm-voicenotes",
                      "Voice notes": "ovm-voicenotes", "Identity": "ovm-platform", "Notifications": "ovm-platform"})
NAME_RX = re.compile(r"\b(" + "|".join(sorted((re.escape(n) for n in NAME_TO_BLOCK), key=len, reverse=True)) + r")\b")
PATH_TOKEN = re.compile(r"apps/(?:web|services)/src/(?:apps/|routes/)?([a-z][\w-]*)")
FAMILY_RULES = [
    (re.compile(r"\b(market|markets|competitors?|competition|competitive|landscape|alternatives|leaders)\b", re.I), "S05"),
    (re.compile(r"\b(pricing|prices?|price ladder|sales model|monetis|monetiz|licensing model|plans and pricing)\b", re.I), "S06"),
    (re.compile(r"\b(architecture|data model|schema|apis?|endpoints?|deployment|infrastructure|technical|database|tables|"
                r"migrations|protocols?|integration catalogue|integrations|performance|operations|backup|storage layout|"
                r"configuration|security model)\b", re.I), "S02"),
    (re.compile(r"\b(requirements?|scope|journeys?|process|processes|business rules?|use cases?|user stor(y|ies)|"
                r"acceptance|gaps?|gap register|backlog|decisions?|risks?|assumptions|roadmap|release plan|personas?)\b",
                re.I), "S03"),
]


def block_for_path(rel):
    """Place an OV Mail source file in a block: app directories first, then file-name words, then shared studs."""
    segs = rel.split("/")
    base = segs[-1].rsplit(".", 1)[0]
    dirs = segs[:-1]
    # file-name words: split on - _ . and on camelCase (RelateApp -> relate, app)
    stem = [w.lower() for part in re.split(r"[-_.]", base)
            for w in re.findall(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+", part)]
    for d in reversed(dirs):
        if d.lower() in PRIMARY:
            return PRIMARY[d.lower()]
    for w in stem:
        if w in PRIMARY:
            return PRIMARY[w]
    for t in sorted((t for t in PRIMARY if len(t) >= 5), key=len, reverse=True):
        nxt = base[len(t):len(t) + 1]
        if base.lower().startswith(t) and (not nxt or not nxt.islower()):   # DBaseApp -> dbase; RelatedPanel stays out
            return PRIMARY[t]
    for d in reversed(dirs):
        if d.lower() in SECONDARY:
            return SECONDARY[d.lower()]
    for w in stem:
        if w in SECONDARY:
            return SECONDARY[w]
    if rel.startswith("desktop/"):
        return "ovm-desktop"
    if rel.startswith(("apps/smb/", "xcode-agent/")):
        return "ovm-drive"
    if rel.startswith("apps/web/src/apps/"):
        return "ovm-editor-core"
    if rel.startswith("apps/services/src/apps/"):
        return "ovm-drive"
    return "ovm-platform"


def heading_blocks(path, numbered_only_for_ambiguous=True):
    """Blocks named in a heading path, deepest heading first; [] if none."""
    for h in reversed([x for x in path if x]):
        numbered = bool(re.match(r"^\s*(\d+(\.\d+)*\.?|Appendix\s+\w)\s", h))
        body = re.sub(r"^\s*(\d+(\.\d+)*\.?|Appendix\s+\w+\s*[—-]?)\s*", "", h)
        found = []
        for m in NAME_RX.finditer(body):
            n = m.group(1)
            if n in AMBIGUOUS and numbered_only_for_ambiguous:
                if not (numbered and body.startswith(n)) and not re.search(r"\b(and|,)\s+" + re.escape(n) + r"\b", body):
                    continue
            if m.start() > 0 and n in AMBIGUOUS:
                if not re.search(r"(^|\band\s+|,\s*)" + re.escape(n) + r"\b", body[:m.end()]):
                    continue
            b = NAME_TO_BLOCK[n]
            if b not in found:
                found.append(b)
        if found:
            return found[:3]
    return []


def family_for(path, default):
    for h in reversed([x for x in path if x]):
        for rx, fam in FAMILY_RULES:
            if rx.search(h):
                return fam
    return default


# ------------------------------------------------------------------ P3 parsing: interfaces, tables, jobs, tests
# The first pattern takes a path only when it starts with "/" or a template base ("${BASE}/..."): with any string,
# Python dict lookups such as r.get("why") or f.get("name") were read as GET routes (181 matches in 8 blocks of the
# 12 Nov build; found 17 Nov, runbook Q31). The next rebuild of the training data and the registry picks this up.
# A Python decorator (@router.get("/x")) is read by DECORATOR_RX only, which knows the router object, so that its
# prefix can be added (25 Nov, below); the first pattern skips a call written right after "@".
ROUTE_RX = [re.compile(r"(?<!@)\b(?:app|fastify|server|router|r|api|instance|f|scope|routes)\.(get|post|put|patch|delete)"
                       r"\(\s*['\"`]((?:/|\$\{)[^'\"`]*)['\"`]", re.I),
            re.compile(r"method:\s*['\"](GET|POST|PUT|PATCH|DELETE)['\"][^}]{0,200}?url:\s*['\"`]([^'\"`]+)", re.S)]
DECORATOR_RX = re.compile(r"@(app|router|api|bp|fastify|server|r|instance|f|scope|routes)\.(get|post|put|patch|delete|route)"
                          r"\(\s*['\"]([^'\"]+)['\"]", re.I)
# FastAPI router prefixes (found 25 Nov, runbook Q31): `router = APIRouter(prefix="/meetings")` gives every route of
# `@router.get(...)` in that file its prefix (441 routes of 5 blocks in the 12-13 Nov build were listed without it), and
# `app.include_router(meetings.router, prefix="/api")` in another code file adds "/api" in front of all of that module's
# routes (fastapi_mounts, mount_map). A prefix given by a variable or a table (dreamjob's ROUTERS list, onevoice-ai's
# `prefix=prefix`), or a router mounted under two prefixes, is not resolved. Test files mount routers under test
# prefixes and are left out of the mounts. Picked up by the next rebuild, as Q31's route fix.
APIROUTER_RX = re.compile(r"(?m)^[ \t]*(\w+)[ \t]*(?::[ \t]*\w+[ \t]*)?=[ \t]*(?:fastapi\.)?APIRouter\(([^)]*)\)")
PREFIX_ARG_RX = re.compile(r"\bprefix\s*=\s*(['\"])(/[^'\"]*)\1")
INCLUDE_RX = re.compile(r"\binclude_router\(\s*([\w.]+)\s*(?:,([^)]*))?\)")
IMPORT_FROM_RX = re.compile(r"(?m)^[ \t]*from[ \t]+([\w.]+)[ \t]+import[ \t]+(\([^)]*\)|[^\n]+)")
TABLE_RX = re.compile(r"\b(?:createTable|alterTable)\(\s*['\"](\w+)['\"]")
COL_RX = re.compile(r"addColumn\(\s*['\"](\w+)['\"]\s*,\s*['\"]?([\w() ]+)")
# A CREATE TABLE name must be followed by its column list: "CREATE TABLE IF NOT EXISTS does not ..." in a comment gave a
# table "does", and a statement broken over two lines a table "IF" (found 23 Nov by P5's smoke test, runbook Q89);
# whitespace may be any, the name may be schema-qualified. Picked up by the next rebuild, as Q31's route fix.
SQLT_RX = re.compile(r"(?i)\bcreate\s+table\s+(?:if\s+not\s+exists\s+)?(?:[\"`]?\w+[\"`]?\.)?[\"`]?(\w+)[\"`]?\s*\(")
PYT_RX = re.compile(r"__tablename__\s*=\s*['\"](\w+)['\"]")
# Route paths as written in code (found 25 Nov while checking P5's interface facts, runbook Q31): client calls and tests
# write paths with template parameters and query strings (`/opportunities/${id}/vacancy`, `/opportunities?limit=200&
# sort=${s}`; 245 registry rows of the 12-13 Nov build), and a server route may start with a constant exported by a
# sibling file (`${TEMPLATES_BASE}/:id`, `app.get(TEMPLATES_BASE, ...)`). normalise_route cuts the query string, turns a
# template that is a whole path segment into ":name" (the last identifier of its expression) and ends the path at a
# template glued to other text; resolve_route replaces a template base by the repository's constant when the repository
# gives that name one literal path (path_constants). Paths without a template or query string are left as written.
# Picked up by the next rebuild, as Q31's route fix.
ROUTE_CONST_RX = re.compile(r"\b(?:app|fastify|server|router|r|api|instance|f|scope|routes)\.(get|post|put|patch|delete)"
                            r"\(\s*([A-Z][A-Z0-9_]*)\s*,")
# app.get(base, ...) with a lower-case name: a route only when a constant of the same file gives it (local_base)
ROUTE_LOCAL_RX = re.compile(r"\b(?:app|fastify|server|router|r|api|instance|f|scope|routes)\.(get|post|put|patch|delete)"
                            r"\(\s*([a-z_]\w*)\s*,")
# const base = "/api/relate/files/:fileId/ai" anywhere in a file, any case, indented or not (15 Dec: OV Mail's newer
# route files build every path from such a function-local constant)
LOCAL_CONST_RX = re.compile(r"\b(?:const|let|var)[ \t]+([A-Za-z_]\w*)[ \t]*(?::[ \t]*[\w.]+[ \t]*)?=[ \t]*"
                            r"['\"`](/[^'\"`$\s]*)['\"`]")
BASE_RX = re.compile(r"^\$\{([A-Za-z_]\w*)\}(?=/|$)")
IDENT_RX = re.compile(r"[A-Za-z_]\w*")
CONST_RX = re.compile(r"(?m)^[ \t]*(?:export[ \t]+)?(?:(?:const|let|var)[ \t]+)?([A-Z][A-Z0-9_]*)[ \t]*(?::[ \t]*[\w.]+[ \t]*)?"
                      r"=[ \t]*['\"`](/[^'\"`$\s]*)['\"`]")


def normalise_route(path):
    """The route a path written in code stands for (see above). A template base at the start is kept for
    resolve_route; a path that starts with neither "/" nor a template base is returned as written."""
    p = path.strip()
    if "${" not in p and "?" not in p and "#" not in p:
        return p
    m = BASE_RX.match(p)
    base = m.group(0) if m else ""
    rest = p[len(base):]
    if not base and not rest.startswith("/"):
        return p
    cut = rest.split("?", 1)[0].split("#", 1)[0]
    out = []
    for seg in cut.split("/")[1:]:
        if "${" not in seg:
            out.append(seg)
            continue
        whole = re.fullmatch(r"\$\{([^{}]*)\}", seg)
        if whole:
            ids = IDENT_RX.findall(whole.group(1))
            out.append(":" + (ids[-1] if ids else "param"))
            continue
        head = seg.split("${", 1)[0]
        if head:
            out.append(head)
        cut = None                                  # the path ends at a template glued to other text
        break
    r = "/" + "/".join(out) if out else ""
    if (cut is None or cut != rest) and len(r) > 1:
        r = r.rstrip("/")
    return base + (r or ("" if base else "/"))


def add_path_constants(seen, text):
    """Collect NAME = "/literal" assignments of one file into seen (name -> set of values)."""
    for m in CONST_RX.finditer(text):
        seen[m.group(1)].add(m.group(2))


def unique_constants(seen):
    """The constants a repository gives exactly one literal path; ambiguous names stay unresolved."""
    return {k: next(iter(v)) for k, v in seen.items() if len(v) == 1}


def resolve_route(path, consts):
    """(route, resolved): normalise_route, then a template base replaced by its constant. A bare constant that the
    repository does not define (`app.get(NAME, ...)`) gives (None, False): no route."""
    p = normalise_route(path)
    m = BASE_RX.match(p)
    if not m:
        return p, False
    val = consts.get(m.group(1))
    if val is None:
        return (None, False) if p == m.group(0) else (p, False)
    return (val.rstrip("/") + p[m.end():]) or "/", True


def _module_of(ref, text):
    """The dotted module an include_router reference points to, through the file's imports: `meetings.router` with
    `from app.routers import meetings` -> app.routers.meetings; `auth_router` with `from app.routers.auth import router
    as auth_router` -> app.routers.auth. Without a matching import, the reference's first name."""
    local = ref.split(".")[0]
    for m in IMPORT_FROM_RX.finditer(text):
        mod = m.group(1).lstrip(".")
        for part in m.group(2).strip("()").split(","):
            w = part.split()
            if not w:
                continue
            name, alias = w[0], (w[2] if len(w) >= 3 and w[1] == "as" else w[0])
            if alias == local:                      # X.router: X is a module; a bare name: the router object
                return (f"{mod}.{name}" if mod else name) if "." in ref else (mod or name)
    return local


def fastapi_mounts(text):
    """[(dotted module, prefix, name)] of the include_router calls of one file; prefix None when it is not a literal
    path ("prefix=prefix", 'prefix=""'), "" when no prefix is given; name the bare reference (`auth_router`), for a
    package that re-exports it (package_reexports), else None."""
    out = []
    for m in INCLUDE_RX.finditer(text):
        args = m.group(2) or ""
        if "prefix" in args:
            pm = PREFIX_ARG_RX.search(args)
            pre = pm.group(2) if pm else None
        else:
            pre = ""
        ref = m.group(1)
        out.append((_module_of(ref, text), pre, None if "." in ref else ref))
    return out


def package_reexports(path, text):
    """{(package folder, name): submodule path without .py} of a package's __init__.py that re-exports routers:
    `from .auth import router as auth_router` in app/routers/__init__.py -> (app/routers, auth_router): app/routers/auth."""
    if posixpath.basename(path) != "__init__.py":
        return {}
    pkg, out = posixpath.dirname(path), {}
    for m in IMPORT_FROM_RX.finditer(text):
        mod = m.group(1)
        if not mod.startswith(".") or mod.startswith(".."):
            continue
        for part in m.group(2).strip("()").split(","):
            w = part.split()
            if w:
                alias = w[2] if len(w) >= 3 and w[1] == "as" else w[0]
                out[(pkg, alias)] = posixpath.join(pkg, *mod[1:].split("."))
    return out


def mount_map(mounts, router_files, reexports=None):
    """{file: prefix} for the router files mounted under exactly one literal prefix. mounts: fastapi_mounts of the
    repository's code files (no tests); router_files: the paths of the files that define an APIRouter; reexports:
    package_reexports of its __init__.py files."""
    by_suffix = {}
    for f in router_files:
        by_suffix.setdefault(posixpath.splitext(f)[0], set()).add(f)
    found = defaultdict(set)
    for dotted, pre, name in mounts:
        tail = dotted.replace(".", "/")
        hits = {f for (pkg, alias), sub in (reexports or {}).items() if name and alias == name and
                (pkg == tail or pkg.endswith("/" + tail)) for f in by_suffix.get(sub, ())}
        if not hits:
            hits = {f for stem, fs in by_suffix.items() for f in fs if stem == tail or stem.endswith("/" + tail)}
        if not hits:
            last = tail.rsplit("/", 1)[-1]
            hits = {f for stem, fs in by_suffix.items() for f in fs if stem.rsplit("/", 1)[-1] == last}
        if len(hits) == 1:
            found[next(iter(hits))].add(pre)
    return {f: next(iter(p)) for f, p in found.items() if len(p) == 1 and next(iter(p))}


def resolve_routes(routes, consts, mounts=None):
    """[(method, path, file)] resolved and de-duplicated, in order; unresolvable bare constants dropped; a route of a
    mounted router file gets its mount prefix (mount_map)."""
    out = []
    for m, p, rel in routes:
        rp, _ = resolve_route(p, consts)
        if rp is not None:
            out.append((m, join_prefix((mounts or {}).get(rel, ""), rp), rel))
    return list(dict.fromkeys(out))
JOB_RX = re.compile(r"\b(?:boss|queue|jobs?)\.(?:send|work|schedule|publish|createQueue)\(\s*['\"]([\w.:-]+)['\"]")
TEST_RX = re.compile(r"\b(describe|it|test)(?:\.(?:each|only|skip|concurrent)(?:\([^)]*\))?)?\(\s*(['\"`])(.+?)\2")
PYTEST_RX = re.compile(r"^\s*(?:async\s+)?def\s+(test_\w+)", re.M)


def join_prefix(prefix, path):
    """A router prefix in front of a route path ("/meetings" + "/{id}"); a path not starting with "/" as written."""
    if not prefix or not path.startswith("/"):
        return path
    return prefix.rstrip("/") + path


def router_prefixes(text):
    """{object name: literal prefix} of the APIRouter objects one file defines ("" without a literal prefix)."""
    out = {}
    for m in APIROUTER_RX.finditer(text):
        pm = PREFIX_ARG_RX.search(m.group(2))
        out[m.group(1)] = pm.group(2) if pm else ""
    return out


def local_base(path, pos, defs):
    """A route whose template base is a constant of its own file: the nearest definition before the route (`defs`:
    [(position, name, literal path)] in file order) replaces `${name}`; otherwise the path is returned as written, for
    the repository's constants (resolve_route)."""
    m = BASE_RX.match(path)
    if not m:
        return path
    val = None
    for dpos, name, v in defs:
        if dpos >= pos:
            break
        if name == m.group(1):
            val = v
    return path if val is None else (val.rstrip("/") + path[m.end():]) or "/"


def parse_interfaces(text):
    routes = []
    defs = [(m.start(), m.group(1), m.group(2)) for m in LOCAL_CONST_RX.finditer(text)]
    for rx in ROUTE_RX:
        for m in rx.finditer(text):
            routes.append((m.group(1).upper(), local_base(m.group(2), m.start(), defs)))
    prefixes = router_prefixes(text)
    for m in DECORATOR_RX.finditer(text):
        routes.append((m.group(2).upper(), join_prefix(prefixes.get(m.group(1), ""), m.group(3))))
    for m in ROUTE_CONST_RX.finditer(text):         # app.get(NAME, ...): resolved, or dropped, by resolve_route
        routes.append((m.group(1).upper(), local_base("${" + m.group(2) + "}", m.start(), defs)))
    for m in ROUTE_LOCAL_RX.finditer(text):         # app.get(base, ...): only through a constant of this file
        lp = local_base("${" + m.group(2) + "}", m.start(), defs)
        if not lp.startswith("${"):
            routes.append((m.group(1).upper(), lp))
    tables = defaultdict(list)
    for m in list(TABLE_RX.finditer(text)) + list(SQLT_RX.finditer(text)) + list(PYT_RX.finditer(text)):
        tables[m.group(1)]
    cur = None
    for line in text.splitlines():
        m = TABLE_RX.search(line)
        if m:
            cur = m.group(1)
        c = COL_RX.search(line)
        if c and cur:
            tables[cur].append(f"{c.group(1)} {c.group(2).strip()}")
    jobs = sorted({m.group(1) for m in JOB_RX.finditer(text)})
    return routes, dict(tables), jobs


def parse_tests(text):
    names = [f"{m.group(1)}: {m.group(3)}" for m in TEST_RX.finditer(text)]
    names += [f"test: {m.group(1)}" for m in PYTEST_RX.finditer(text)]
    return names


# ------------------------------------------------------------------ P8 decontamination (scripts/decontaminate.py)
DECONTAM_RESULT = KIT / "results" / "E1_decontamination.json"


def load_skip(arg=None, result=DECONTAM_RESULT):
    """The skip list of scripts/decontaminate.py: ids of training rows that overlap a test set (no text). By default
    the list named in results/E1_decontamination.json, checked against the SHA-256 recorded there; a path takes that
    file as it is; "none" (or no results file) builds without one, exactly as before P8."""
    if arg == "none":
        return None
    if arg:
        path, want = Path(arg).expanduser(), None
    else:
        if not Path(result).exists():
            return None
        sl = json.loads(Path(result).read_text(encoding="utf-8"))["skip_list"]
        path, want = WORK / sl["path"].removeprefix("WORK/"), sl["sha256"]
    raw = path.read_bytes()
    got = hashlib.sha256(raw).hexdigest()
    if want and got != want:
        raise SystemExit(f"{path}: SHA-256 {got} is not the {want} of {result}; run scripts/decontaminate.py again")
    ids = {}
    for line in raw.decode("utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r.get("pool", "training_data") == "training_data":
                ids[r["id"]] = sorted({s["set"] for s in r.get("sets", [])})
    label = "WORK/" + str(path.relative_to(WORK)) if WORK in path.parents else str(path)
    return {"path": label, "sha256": got, "ids": ids}


# ------------------------------------------------------------------ the store of rows
class Store:
    def __init__(self, cleaner, skip=None):
        self.rows = defaultdict(list)       # (block, family) -> rows
        self.seen = defaultdict(set)        # (block, family) -> text hashes (P8 exact dedupe)
        self.dupes = Counter()
        self.cleaner = cleaner
        self.sources = defaultdict(lambda: defaultdict(set))   # block -> family -> source labels
        self.dropped = Counter()
        self.skip = skip                    # P8 decontamination skip list (load_skip), or None
        self.decontaminated = []            # rows left out because they overlap a test set
        self.skipped = Counter()            # (block, family) -> rows left out

    def add(self, block, family, kind, text, src, header, fmt="F1", derived=False, extra=None):
        text = self.cleaner.redact(text, block)
        label = self.cleaner.high_secret(text)
        if label:
            self.cleaner.removed.append({"repo": src.get("repo"), "path": src.get("path"), "section": src.get("section"),
                                         "reason": f"possible secret ({label}); piece dropped"})
            self.dropped[(block, family)] += 1
            return
        h = sha(text)
        if h in self.seen[(block, family)]:
            self.dupes[(block, family)] += 1
            return
        self.seen[(block, family)].add(h)
        rid = f"{block}:{family}:{hashlib.sha1((src.get('path', '') + str(src.get('lines', '')) + str(src.get('section', '')) + h).encode()).hexdigest()[:12]}"
        row = {"id": rid, "block": block, "family": family, "format": fmt, "kind": kind, "source": src,
               "header": header, "text": text, "tokens": tok(header + text), "derived": derived,
               "split": "heldout" if block in HELDOUT else "train", "sha256": h}
        if row["split"] == "train" and block in PUB_BLOCKS and PUB_BLOCKS[block]["licence"] not in PERMISSIVE:
            raise SystemExit(f"K7: a {PUB_BLOCKS[block]['licence']} piece of {block} was about to enter training")
        if extra:
            row.update(extra)
        if self.skip and row["split"] == "train" and row["id"] in self.skip["ids"]:
            self.decontaminated.append(row)  # P8: overlaps a test set; its hash stays in `seen`, so a copy is a dupe
            self.skipped[(block, family)] += 1
            return
        self.rows[(block, family)].append(row)
        self.sources[block][family].add(src.get("label") or src.get("path", ""))


def block_name(bid):
    if bid in OVM:
        return OVM[bid]["name"]
    if bid in PUB_BLOCKS:
        return PUB_BLOCKS[bid]["name"] + " (public, " + PUB_BLOCKS[bid]["licence"] + ")"
    return CFG["other_blocks"].get(bid, {}).get("name", bid)


def block_line(bid):
    if bid in OVM:
        return OVM[bid]["one_line"]
    if bid in PUB_BLOCKS:
        return PUB_BLOCKS[bid]["one_line"]
    return CFG["other_blocks"].get(bid, {}).get("one_line", "")


def header_for(block, path, kind, lines=None, section=None, extra=""):
    h = f"<<block: {block_name(block)} ({block_line(block)}) | path: {path}"
    if lines:
        h += f" | lines {lines[0]}-{lines[1]}"
    if section:
        h += f" | section: {' > '.join(x for x in section if x)[:180]}"
    h += f" | kind: {kind}{extra}>>"
    return h


# ------------------------------------------------------------------ builders
def add_doc(store, text, src, default_block, default_family, route_blocks=True, kind="doc"):
    """Route each section of a document to its block(s) and family, then size the pieces."""
    items = []
    for path, body in md_sections(text):
        blocks = heading_blocks(path) if route_blocks else []
        blocks = blocks or [default_block]
        fam = family_for(path, default_family) if route_blocks else default_family
        for b in blocks:
            items.append(((b, fam), path, body))
    for (b, fam), path, body in size_sections(items):
        s = dict(src, section=" > ".join(x for x in path if x)[:200])
        store.add(b, fam, kind, body, s, header_for(b, src["path"], kind, section=path))
        if fam == "S05":
            add_pricing_excerpts(store, b, body, s)


PRICE_RX = re.compile(r"(€|\$|£|\bEUR\b|\bUSD\b|per user|per seat|per agent|per month|/month|/user|/mo\b|pricing|"
                      r"free tier|freemium|subscription|licen[cs]e fee|price)", re.I)


def add_pricing_excerpts(store, block, body, src):
    paras = [p for p in re.split(r"\n\s*\n", body) if PRICE_RX.search(p) and len(p) > 60]
    if paras:
        text = "\n\n".join(paras)
        store.add(block, "S06", "pricing excerpt", text, dict(src, label=src["path"] + " (pricing paragraphs)"),
                  header_for(block, src["path"], "pricing excerpt from a market chapter",
                             section=src.get("section", "").split(" > ")), derived=True)


def add_decisions(store, text, src):
    entries = re.split(r"(?m)^(?=## D-\d{4})", text)
    n = 0
    for e in entries:
        m = re.match(r"## (D-\d{4}) — (.*)", e)
        if not m:
            continue
        did, title = m.group(1), m.group(2)
        blocks = []
        for mm in NAME_RX.finditer(title):
            nme = mm.group(1)
            if nme in AMBIGUOUS and not re.search(r"(^|[\s(:/])" + re.escape(nme) + r"(\s*[:—-]|\s+(app|tab|page|view|"
                                                                                     r"editor|panel|module))", title):
                continue
            b = NAME_TO_BLOCK[nme]
            if b not in blocks:
                blocks.append(b)
        for t in PATH_TOKEN.findall(e):
            b = PRIMARY.get(t) or PRIMARY.get(t.split("-")[0])
            if b and b not in blocks:
                blocks.append(b)
        for b in (blocks[:3] or ["ovm-platform"]):
            store.add(b, "S03", "decision record", e.strip(), dict(src, section=did),
                      header_for(b, src["path"], "decision record", section=[f"{did} {title}"]))
            n += 1
    return n


def build_repo(store, cleaner, rid, repo, inventory, stats):
    root = repo_root(repo)
    sparse = repo.get("sparse") or []
    commit, entries = read_repo(repo)
    reader = BlobReader(root) if repo.get("git") else None
    excludes = repo.get("exclude", []) or []
    doc_skip = set(repo.get("doc_skip", []) or [])
    is_mail = rid == "mail"
    interfaces = defaultdict(lambda: {"routes": [], "tables": {}, "jobs": set(), "files": Counter()})
    const_seen = defaultdict(set)                 # NAME -> literal paths, for template bases (resolve_route)
    mounts_seen, router_files, reexports = [], set(), {}   # FastAPI mounts, router files, package re-exports
    tests_by_block = defaultdict(list)
    counts = Counter()
    for rel, obj, size in sorted(entries):
        if is_mail and not rel.startswith(tuple(r + "/" for r in repo["code_roots"])):
            continue          # mail docs are routed separately (build_mail_docs); other top folders are held back
        if sparse and not any(rel == sp or rel.startswith(sp + "/") for sp in sparse):
            continue          # outside the sparse checkout of a large public repository (stray files of a first checkout)
        if repo.get("public") and kind_of(rel) != "doc" and \
                not rel.startswith(tuple(r + "/" for r in repo.get("code_roots") or [""])):
            cleaner.removed.append({"repo": rid, "path": rel, "reason": "outside the public block's product code roots"})
            continue
        reason = cleaner.skip_reason(rel, size, excludes)
        if is_mail and reason is None and (re.match(r"apps/web/src/i18n/(?!ui/)[^/]+/", rel) or
                                           rel.startswith("apps/web/src/help/content-")):
            reason = "translation (only the English base strings and the English manual are used)"
        k = kind_of(rel)
        if reason is None and k is None:
            reason = "not code, documentation or build configuration"
        if reason:
            cleaner.removed.append({"repo": rid, "path": rel, "reason": reason})
            counts["skipped"] += 1
            continue
        data = reader.get(obj) if reader else (root / rel).read_bytes()
        ext = os.path.splitext(rel)[1].lower()
        if ext == ".docx":
            if Path(rel).name in doc_skip:
                cleaner.removed.append({"repo": rid, "path": rel, "reason": "older version of a document also present"})
                continue
            text = docx_to_md(data)
        elif ext == ".pdf":
            if Path(rel).name in doc_skip:
                continue
            text = pdf_to_text(data)
        else:
            text = decode(data)
        if not text or not text.strip():
            continue
        label = cleaner.high_secret(text)
        if label and k in ("code", "test", "config"):
            cleaner.removed.append({"repo": rid, "path": rel, "reason": f"possible secret ({label}); whole file dropped"})
            counts["secret files"] += 1
            continue
        block = block_for_path(rel) if is_mail else repo["block"]
        src = {"repo": rid, "path": rel, "commit": commit, "licence": repo["licence"]}
        inventory.append({"repo": rid, "path": rel, "block": block, "kind": k, "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
        if is_mail and rel.startswith("apps/web/src/help/content/") and ext == ".md":
            d = rel.split("/")[5] if rel.count("/") >= 6 else "help"
            hb = PRIMARY.get(d) or CFG["help_dirs"].get(d) or "ovm-help"
            add_doc(store, text, dict(src, label="in-app manual"), hb, "S01", route_blocks=False, kind="user manual")
            counts["manual pages"] += 1
            continue
        top = rel.split("/")[0].lower()
        if k == "doc" and ext in (".md", ".txt") and "/" in rel and top not in ("docs", "documentation") \
                and not rel.startswith("apps/web/src/help/content/"):
            # markdown inside code folders (LLM prompts, templates, fixtures) is part of the code, not a design document
            store.add(block, "S07", "text asset", text[:40000], src, header_for(block, rel, "text asset"))
            counts["text assets"] += 1
            continue
        if k == "doc":
            fam = "S01"
            name = Path(rel).name.lower()
            if re.search(r"architecture|api\.md|configuration|deployment|development|operations|security|contributing|"
                         r"technical|kilo_code|ltx|wan22|contract", name):
                fam = "S02"
            elif re.search(r"requirement|dpia|plan|proposal|research_design|outcome|gathering", name):
                fam = "S03"
            elif re.search(r"verification|results|review", name):
                fam = "S04"
            elif re.search(r"buyer-research|market", name):
                fam = "S05"
            add_doc(store, text, src, block, fam, route_blocks=False)
            counts["documents"] += 1
            continue
        if k == "config":
            store.add(block, "S02", "build or deploy configuration", text[:20000], src,
                      header_for(block, rel, "build or deploy configuration"))
            counts["config files"] += 1
            continue
        for a, b, body in chunk_code(text, rel):
            store.add(block, "S07", k, body, dict(src, lines=f"{a}-{b}"), header_for(block, rel, k, lines=(a, b)))
        counts["test files" if k == "test" else "code files"] += 1
        counts["lines of code"] += text.count("\n") + 1
        routes, tables, jobs = parse_interfaces(text)
        add_path_constants(const_seen, text)
        if k != "test":
            if "include_router" in text:
                mounts_seen += fastapi_mounts(text)
            if "APIRouter" in text and APIROUTER_RX.search(text):
                router_files.add(rel)
            reexports.update(package_reexports(rel, text))
        it = interfaces[block]
        it["routes"] += [(m, p, rel) for m, p in routes]
        for t, cols in tables.items():
            it["tables"].setdefault(t, []).extend(cols)
            it["tables"][t] = it["tables"][t]
        it["jobs"].update(jobs)
        it["files"][k] += 1
        if k == "test":
            names = parse_tests(text)
            if names:
                tests_by_block[block].append((rel, names))
    if reader:
        reader.close()
    # P3 derived interface inventory (S02) and static test inventory (S04)
    consts, mounts = unique_constants(const_seen), mount_map(mounts_seen, router_files, reexports)
    for block, it in interfaces.items():
        it["routes"] = resolve_routes(it["routes"], consts, mounts)
        lines = [f"Interfaces and data found in the code of {block_name(block)} (derived by static parsing, not checked "
                 f"by hand; commit {commit[:12]})."]
        if it["routes"]:
            lines.append("\nHTTP routes:")
            for m, p, rel in sorted(set(it["routes"]))[:400]:
                lines.append(f"- {m} {p}  ({rel})")
        if it["tables"]:
            lines.append("\nDatabase tables (columns where the migration names them):")
            for t, cols in sorted(it["tables"].items()):
                cl = ", ".join(dict.fromkeys(cols))
                lines.append(f"- {t}" + (f": {cl[:600]}" if cl else ""))
        if it["jobs"]:
            lines.append("\nBackground jobs and queues: " + ", ".join(sorted(it["jobs"])))
        if len(lines) > 1:
            text = "\n".join(lines)
            src = {"repo": rid, "path": "(derived from the code)", "commit": commit, "licence": repo["licence"],
                   "label": "P3 parse of the code"}
            for piece_i, (_, _, piece) in enumerate(split_lines_by_size(text.splitlines(), 0, TARGET_TOK * 2)):
                store.add(block, "S02", "derived interface inventory", "\n".join(piece),
                          dict(src, section=f"part {piece_i + 1}"),
                          header_for(block, "(derived from the code)", "derived interface inventory"), derived=True)
        stats["interfaces"][block] = {"routes": len(set(it["routes"])), "tables": len(it["tables"]),
                                      "jobs": len(it["jobs"]), "code_files": it["files"]["code"],
                                      "test_files": it["files"]["test"]}
    for block, items in tests_by_block.items():
        for rel, names in items:
            text = f"Behaviours checked by the tests in {rel} (static inventory of test names; the tests were not run):\n" \
                   + "\n".join(f"- {n}" for n in names[:300])
            store.add(block, "S04", "test behaviour inventory", text,
                      {"repo": rid, "path": rel, "commit": commit, "licence": repo["licence"], "label": "test names"},
                      header_for(block, rel, "test behaviour inventory"), derived=True)
    stats["repos"][rid] = {"path": str(root), "commit": commit, "rating": repo["rating"], "licence": repo["licence"],
                           **{k: v for k, v in counts.items()}}
    return commit


def build_mail_docs(store, cleaner, commit, inventory, stats):
    root = DEV / "mail"
    docs = run(["git", "-C", str(root), "ls-tree", "-r", "-z", "--long", "HEAD", "docs", "promo_website"]).stdout
    reader = BlobReader(root)
    n = Counter()
    research = CFG["research_areas"]
    for rec in sorted(x for x in docs.split("\0") if x):
        meta, rel = rec.split("\t", 1)
        mode, typ, obj, size = meta.split()
        parts = rel.split("/")
        name = parts[-1]
        ext = os.path.splitext(name)[1].lower()
        src = {"repo": "mail", "path": rel, "commit": commit, "licence": "proprietary-own"}
        if rel in CFG["sales_pages"]:
            text = html_to_text(decode(reader.get(obj)))
            add_doc(store, text, dict(src, label="OV Mail pricing page"), "ovm-platform", "S06", route_blocks=False,
                    kind="own sales model")
            n["sales pages"] += 1
            continue
        if parts[0] != "docs" or ext not in (".md", ".docx", ".pdf"):
            continue
        if name in CFG["mail_doc_skip"]:
            cleaner.removed.append({"repo": "mail", "path": rel, "reason": CFG["mail_doc_skip"][name]})
            continue
        data = reader.get(obj)
        text = docx_to_md(data) if ext == ".docx" else pdf_to_text(data) if ext == ".pdf" else decode(data)
        if not text:
            continue
        inventory.append({"repo": "mail", "path": rel, "block": "(routed by section)", "kind": "doc", "bytes": len(data),
                          "sha256": hashlib.sha256(data).hexdigest()})
        if len(parts) == 2:
            rule = CFG["mail_docs"].get(name)
            if not rule:
                # docx twins of markdown documents are skipped; the markdown is the source
                if ext in (".docx", ".pdf") and (root / "docs" / (Path(name).stem + ".md")).exists():
                    continue
                if name.startswith("researched_"):
                    continue          # their markdown sources are in docs/research/<area>/
                rule = {"block": "ovm-platform", "family": "S01"}
            if rule.get("split") == "decisions":
                n["decision records"] += add_decisions(store, text, src)
            else:
                add_doc(store, text, src, rule["block"], rule["family"])
            n["top-level documents"] += 1
        elif parts[1] == "research" and len(parts) >= 4:
            area = parts[2]
            b = research.get(area)
            if not b or ext != ".md":
                continue
            if name.startswith("_"):          # _build.md: the area's chapters assembled into one file (found by P8)
                cleaner.removed.append({"repo": "mail", "path": rel,
                                        "reason": "assembled copy of the area's chapters; the chapters themselves are used"})
                continue
            fn = name.lower()
            fam = "S05" if "market" in fn else "S03" if re.search(r"scope|journey", fn) else \
                "S02" if re.search(r"data|api_reference|integrations", fn) else "S01"
            add_doc(store, text, dict(src, label=f"researched FDD ({area})"), b, fam, route_blocks=False,
                    kind="researched FDD chapter")
            n["research chapters"] += 1
        elif parts[1] == "apps-study" and ext == ".md" and len(parts) >= 4:
            b = CFG["apps_study"].get(parts[2], "ovm-platform")
            add_doc(store, text, dict(src, label="observed study of a market-leading app"), b, "S04",
                    route_blocks=False, kind="observed behaviour of a market leader")
            n["app studies"] += 1
        elif parts[1] in CFG["mail_doc_dirs"]:
            rule = CFG["mail_doc_dirs"][parts[1]]
            if rule.get("only_ext") and ext.lstrip(".") not in rule["only_ext"]:
                continue
            add_doc(store, text, src, rule["block"], rule["family"])
            n[f"docs/{parts[1]}"] += 1
    reader.close()
    stats["mail_docs"] = dict(n)


def build_history(store, cleaner, rid, repo, stats):
    """S09: each commit becomes one 'change request and patch' row per block it touched (design format F6)."""
    root = repo_root(repo)
    if not repo.get("git"):
        return
    if rid == "mail":
        spec = ["apps", "packages", "desktop", "xcode-agent", ":(exclude)apps/web/public", ":(exclude)apps/web/src/i18n",
                ":(exclude)apps/smb/third_party", ":(exclude)*.svg", ":(exclude)*.png", ":(exclude)*.json",
                ":(exclude)pnpm-lock.yaml"]
    else:
        spec = ["."] + [f":(exclude,glob){p}" for p in (repo.get("exclude") or []) if not p.startswith("!")]
    proc = subprocess.Popen(["git", "-C", str(root), "log", "--no-merges", "--no-color", "--no-renames", "-p",
                             "--format=%x00COMMIT %H%x01%aI%x01%s%x01%b%x02", repo_rev(repo), "--"] + spec,
                            stdout=subprocess.PIPE, text=True, errors="replace")
    n = Counter()
    buf = []

    def flush(chunk):
        if not chunk.startswith("COMMIT "):
            return
        head, _, diff = chunk.partition("\x02")
        h, date, subj, body = (head[7:].split("\x01") + ["", "", "", ""])[:4]
        files = re.split(r"(?m)^(?=diff --git )", diff)
        per_block = defaultdict(list)
        for f in files:
            m = re.match(r"diff --git a/(\S+) b/(\S+)", f)
            if not m:
                continue
            path = m.group(2)
            if "Binary files" in f[:400] or cleaner.skip_reason(path, 0, repo.get("exclude") or []) \
                    or kind_of(path) is None:
                continue
            ch = sum(1 for l in f.splitlines() if (l.startswith("+") or l.startswith("-"))
                     and not l.startswith(("+++", "---")))
            b = block_for_path(path) if rid == "mail" else repo["block"]
            per_block[b].append((path, ch, f))
        for b, fs in per_block.items():
            changed = sum(c for _, c, _ in fs)
            if changed == 0:
                continue
            if changed > CFG["commit_max_changed_lines"]:
                n["over the size limit"] += 1
                continue
            decisions = sorted(set(re.findall(r"D-\d{4}", subj + body)))
            text = (f"Change request (commit message): {subj}\n" + (body.strip() + "\n" if body.strip() else "") +
                    f"\nPatch ({len(fs)} file(s), {changed} changed lines):\n" + "".join(f for _, _, f in fs))
            store.add(b, "S09", "change request and patch (from history)", text,
                      {"repo": rid, "path": ", ".join(p for p, _, _ in fs)[:300], "commit": h, "date": date,
                       "licence": repo["licence"], "label": "git history"},
                      header_for(b, f"commit {h[:10]} ({date[:10]})", "change request and patch",
                                 extra=f" | decisions: {', '.join(decisions)}" if decisions else ""),
                      fmt="F6", extra={"decisions": decisions})
            n["rows"] += 1
        n["commits"] += 1

    for line in proc.stdout:
        if line.startswith("\x00COMMIT "):
            flush("".join(buf))
            buf = [line[1:]]
        else:
            buf.append(line)
    flush("".join(buf))
    proc.wait()
    stats["history"][rid] = dict(n)


# ------------------------------------------------------------------ writing
PENDING = {
    "S04": "The live crawl of section 5.5 (Playwright walk-through of a running development instance with test data, the "
           "network calls per action, and the conformance diff against the FDD) needs the app running in the lab. What "
           "is here is static: the behaviours named by the block's own tests, and observed studies of market leaders "
           "where they exist.",
    "S05": "Market cards, area cards (section 5.4 and Appendix B) are written with the research-kit method "
           "(docs/research_kit/AGENT_BRIEF.md) from public sources. Ten OV Mail areas already have researched market "
           "chapters; every other block still needs them.",
    "S06": "Pricing cards (sales model, dated list prices per tier, what each tier adds) are written from public "
           "pricing pages. What is here are the pricing paragraphs of the market chapters and OV Mail's own model.",
    "S08": "Elicitation dialogues are synthetic (section 5.6): requirement sheets for about 300 fictional businesses, then "
           "dialogues between a simulated owner and a simulated expert, generated by an open-weight teacher model in the "
           "lab and checked by a person. They need the teacher model of stage E0 and are written per business, then "
           "linked to the blocks they use.",
    "S10": "Replay data (general instruction data like the base model's own, and the base model's own answers to a general "
           "prompt set) can only be made once the base models are downloaded and fixed (stages E0 and E2).",
}
DERIVE_PENDING = ("Formats F2-F10 (catalogue questions in 5-10 wordings, selection, integration plans, market comparison, "
                  "valuation, abstention) and the narrative fields of the block card are derived from these pieces in step "
                  "P5 by a teacher model and checked by sampling at gate G1. They are not built yet.")


def write_outputs(store, cleaner, stats, inventory, started):
    blocks = sorted({b for b, _ in store.rows} | set(OVM) | set(CFG["other_blocks"]))
    manifest = {"built": dt.datetime.now().isoformat(timespec="seconds"), "script": "phase03/scripts/build_training_data.py",
                "config_sha256": sha((KIT / "config" / "sources.yaml").read_text()), "repos": stats["repos"],
                "blocks": {}, "files": {}}
    index_rows = []
    for b in blocks:
        bdir = OUT / b
        bdir.mkdir(parents=True, exist_ok=True)
        fam_info = {}
        for fid, (folder, title, teaches) in FAMILIES.items():
            fdir = bdir / folder
            fdir.mkdir(exist_ok=True)
            rows = sorted(store.rows.get((b, fid), []), key=lambda r: (r["source"].get("path", ""),
                                                                         str(r["source"].get("section", "")), r["id"]))
            ntok = sum(r["tokens"] for r in rows)
            status = "pending" if not rows or fid in ("S08", "S10") else "partial" if fid in ("S04", "S05", "S06") \
                else "built"
            jp = fdir / "chunks.jsonl"
            if rows:
                with open(jp, "w", encoding="utf-8") as f:
                    for r in rows:
                        f.write(json.dumps(r, ensure_ascii=False) + "\n")
                manifest["files"][str(jp.relative_to(OUT))] = {"rows": len(rows), "tokens": ntok,
                                                               "sha256": hashlib.sha256(jp.read_bytes()).hexdigest()}
                with open(fdir / "sample.md", "w", encoding="utf-8") as f:
                    f.write(f"# {b} · {folder} · sample of {min(6, len(rows))} of {len(rows)} pieces\n\n"
                            "For the hand check at gate G1. Text is shortened to 1,200 characters.\n\n")
                    for r in rows[:: max(1, len(rows) // 6)][:6]:
                        f.write(f"## {r['id']} ({r['kind']}, {r['tokens']} tokens)\n\n```\n{r['header']}\n"
                                f"{r['text'][:1200]}\n```\n\n")
            elif jp.exists():
                jp.unlink()
            srcs = sorted(store.sources[b].get(fid, set()))
            with open(fdir / "README.md", "w", encoding="utf-8") as f:
                f.write(f"# {block_name(b)} · {fid} {title}\n\n**Teaches:** {teaches}  \n**Status:** {status}  \n"
                        f"**Pieces:** {len(rows)} · about {ntok:,} tokens · exact duplicates removed: "
                        f"{store.dupes[(b, fid)]} · dropped for possible secrets: {store.dropped[(b, fid)]}\n\n")
                if rows:
                    kinds = Counter(r["kind"] for r in rows)
                    f.write("**Kinds:** " + ", ".join(f"{k} ({v})" for k, v in kinds.most_common()) + "\n\n")
                    f.write(f"**Sources ({len(srcs)}):**\n\n" + "\n".join(f"- {s}" for s in srcs[:60]) +
                            (f"\n- … and {len(srcs) - 60} more" if len(srcs) > 60 else "") + "\n\n")
                    f.write("Each line of `chunks.jsonl` is one piece: `header` (block, path, lines or section, kind), "
                            "`text`, `source` (repository, path, commit, licence), `tokens` (estimate: characters / 4), "
                            "`derived` (made by a program, not written by a person), `split` (train or heldout).\n\n")
                if fid in PENDING:
                    f.write("**What remains:** " + PENDING[fid] + "\n\n")
                if fid in ("S01", "S02", "S03", "S05", "S07"):
                    f.write("**Still to derive:** " + DERIVE_PENDING + "\n")
            fam_info[fid] = {"rows": len(rows), "tokens": ntok, "status": status}
        it = stats["interfaces"].get(b, {})
        card = {"id": b, "name": block_name(b), "one_line": block_line(b),
                "repo": next((rid for rid, r in CFG["repos"].items() if r.get("block") == b), "mail" if b in OVM else None),
                "split": "heldout (proposed)" if b in HELDOUT else "train",
                "interfaces_found": it, "families": fam_info,
                "functions": None, "entities": None, "events": None, "extension_points": None, "strengths": None,
                "gaps": None, "market_position": None, "price_position": None,
                "pending": "Narrative fields are written in step P5 by a teacher model from these pieces and checked by "
                           "sampling at gate G1 (design Appendix B)."}
        (bdir / "block_card.json").write_text(json.dumps(card, indent=1, ensure_ascii=False))
        total = sum(v["tokens"] for v in fam_info.values())
        manifest["blocks"][b] = {"tokens": total, **{k: v["rows"] for k, v in fam_info.items()}}
        with open(bdir / "README.md", "w", encoding="utf-8") as f:
            f.write(f"# {block_name(b)} (`{b}`)\n\n{block_line(b)}.\n\nSplit: **{card['split']}**. "
                    f"About {total:,} tokens in {sum(v['rows'] for v in fam_info.values()):,} pieces.\n\n"
                    "| Family | Status | Pieces | Tokens (est.) |\n|---|---|---|---|\n")
            for fid, (folder, title, _) in FAMILIES.items():
                v = fam_info[fid]
                f.write(f"| [{fid} {title}]({folder}/README.md) | {v['status']} | {v['rows']:,} | {v['tokens']:,} |\n")
            if it:
                f.write(f"\nFound in the code: {it.get('routes', 0)} HTTP routes, {it.get('tables', 0)} tables, "
                        f"{it.get('jobs', 0)} job names, {it.get('code_files', 0)} code files, "
                        f"{it.get('test_files', 0)} test files.\n")
        index_rows.append((b, total, fam_info))
    meta = OUT / "_meta"
    meta.mkdir(exist_ok=True)
    with open(meta / "removed.jsonl", "w", encoding="utf-8") as f:
        for r in cleaner.removed:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (meta / "redactions.json").write_text(json.dumps(
        {f"{b} · {k}": v for (b, k), v in sorted(cleaner.redactions.items())}, indent=1))
    with open(meta / "inventory.jsonl", "w", encoding="utf-8") as f:
        for r in inventory:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if store.skip is not None:                # P8: rows left out for overlapping a test set (ids and counts only here)
        rows = sorted(store.decontaminated, key=lambda r: r["id"])
        dp = meta / "decontaminated.jsonl"   # the rows themselves, so that the next decontamination run sees them
        with open(dp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        skipped_ids = {r["id"] for r in rows}
        manifest["decontamination"] = {
            "step": "P8, scripts/decontaminate.py", "skip_list": store.skip["path"],
            "skip_list_sha256": store.skip["sha256"], "listed": len(store.skip["ids"]), "skipped": len(rows),
            "skipped_tokens": sum(r["tokens"] for r in rows),
            "by_family": dict(sorted(Counter(r["family"] for r in rows).items())),
            "by_set": dict(sorted(Counter(s for r in rows for s in store.skip["ids"][r["id"]]).items())),
            "listed_not_built": len(set(store.skip["ids"]) - skipped_ids),
            "file": "_meta/decontaminated.jsonl", "file_sha256": hashlib.sha256(dp.read_bytes()).hexdigest(),
            "ids": [r["id"] for r in rows]}
    manifest["removed"] = dict(Counter(r["reason"].split(" (")[0] for r in cleaner.removed))
    manifest["redactions"] = dict(Counter(k for (_, k) in cleaner.redactions.elements()))
    manifest["history"] = stats["history"]
    manifest["mail_docs"] = stats.get("mail_docs", {})
    manifest["seconds"] = round(time.time() - started)
    (meta / "MANIFEST.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False))
    fam_tot = {fid: (sum(i[2][fid]["rows"] for i in index_rows), sum(i[2][fid]["tokens"] for i in index_rows))
               for fid in FAMILIES}
    with open(OUT / "README.md", "w", encoding="utf-8") as f:
        f.write("# AIDSM-SWB1 training data (stage E1)\n\n"
                f"Built {manifest['built']} by `phase03/scripts/build_training_data.py` from `phase03/config/sources.yaml`. "
                "This folder lives in the work root (`~/AIDSM-SWB1`, FileVault, mode 700, no Time Machine, no Spotlight) "
                "and is linked into the kit as `phase03/training_data`; it is never committed.\n\n"
                "One folder per functional block, each with the ten source families of the design (section 5.1). "
                "Status per family: **built** (made from the sources), **partial** (what the sources allow; the rest is "
                "described in the folder's README), **pending** (needs a teacher model, a running app or the base models).\n\n"
                "| Family | Pieces | Tokens (est.) |\n|---|---|---|\n")
        for fid, (folder, title, _) in FAMILIES.items():
            f.write(f"| {fid} {title} | {fam_tot[fid][0]:,} | {fam_tot[fid][1]:,} |\n")
        f.write("\n| Block | Split | Tokens | " + " | ".join(FAMILIES) + " |\n|---|---|---|" + "---|" * len(FAMILIES) + "\n")
        for b, total, fi in sorted(index_rows, key=lambda x: -x[1]):
            split = "heldout*" if b in HELDOUT else "train"
            f.write(f"| [{b}]({b}/README.md) | {split} | {total:,} | " +
                    " | ".join(f"{fi[fid]['rows']:,}" if fi[fid]['rows'] else "–" for fid in FAMILIES) + " |\n")
        f.write("\n\\* proposed held-out block, to be confirmed at gate G1.\n\n"
                "`_meta/` holds the manifest (`MANIFEST.json`, SHA-256 of every output file), the source inventory "
                "(`inventory.jsonl`, SHA-256 of every source file used), every removal with its reason (`removed.jsonl`, "
                "paths only) and the redaction counts (`redactions.json`).\n")
    return manifest, fam_tot, index_rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-history", action="store_true")
    ap.add_argument("--skip", default=None, help="P8 skip list: a path, or 'none'; default: the list named in "
                                                 "results/E1_decontamination.json (SHA-256 checked)")
    a = ap.parse_args()
    started = time.time()
    OUT.mkdir(parents=True, exist_ok=True)
    cleaner = Cleaner()
    skip = load_skip(a.skip)
    print(f"P8 skip list: {skip['path']} ({len(skip['ids'])} rows)" if skip else "P8 skip list: none", flush=True)
    store = Store(cleaner, skip)
    stats = {"repos": {}, "interfaces": {}, "history": {}}
    inventory = []
    for rid, repo in CFG["repos"].items():
        t0 = time.time()
        commit = build_repo(store, cleaner, rid, repo, inventory, stats)
        if rid == "mail":
            build_mail_docs(store, cleaner, commit, inventory, stats)
        if not a.no_history:
            build_history(store, cleaner, rid, repo, stats)
        print(f"{rid}: {time.time() - t0:.0f} s", flush=True)
    for name, v in PUB["blocks"].items():           # public blocks: working tree at the pinned commit, no history
        if v.get("role") not in ("training", "heldout"):
            continue
        t0 = time.time()
        rid = f"public/{name}"
        repo = {"root": str(PUB_ROOT / name), "git": False, "rating": "P", "licence": v["licence"], "block": v["block"],
                "commit": v["commit"], "exclude": v.get("exclude") or [], "code_roots": v.get("code_roots") or [],
                "public": True, "sparse": [x.strip("/") for x in v.get("sparse") or []]}
        build_repo(store, cleaner, rid, repo, inventory, stats)
        print(f"{rid}: {time.time() - t0:.0f} s", flush=True)
    manifest, fam_tot, index_rows = write_outputs(store, cleaner, stats, inventory, started)
    # aggregate numbers only (no training text) for the kit's results folder
    res = KIT / "results"
    res.mkdir(exist_ok=True)
    summary = {"stage": "E1", "built": manifest["built"], "seconds": manifest["seconds"], "repos": stats["repos"],
               "families": {fid: {"pieces": v[0], "tokens": v[1]} for fid, v in fam_tot.items()},
               "blocks": {b: {"tokens": t, **{fid: fi[fid]["rows"] for fid in FAMILIES}} for b, t, fi in index_rows},
               "removed": manifest["removed"], "redactions": manifest["redactions"], "history": stats["history"],
               "mail_docs": stats.get("mail_docs", {}), "heldout_proposed": sorted(HELDOUT),
               "manifest_sha256": hashlib.sha256((OUT / "_meta" / "MANIFEST.json").read_bytes()).hexdigest()}
    if "decontamination" in manifest:       # P8 counts only (the ids stay in the work-root manifest)
        summary["decontamination"] = {k: v for k, v in manifest["decontamination"].items() if k != "ids"}
    (res / "E1_data.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps(summary["families"], indent=1))
    print(f"blocks: {len(index_rows)}, seconds: {manifest['seconds']}")


if __name__ == "__main__":
    main()
