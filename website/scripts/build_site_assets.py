#!/usr/bin/env python3
"""Generate every derived asset the AI-DSM website needs.

    python3 website/scripts/build_site_assets.py [--force] [--only SLUG ...]

Sources live in the repository; everything produced here lands under
``website/assets/`` and is safe to delete and rebuild.  Nothing outside
``website/assets/`` and ``website/content/`` is written.

The pipeline, per document:

* a PDF, either taken from the repository or generated with LibreOffice from a
  DOCX/PPTX that has no PDF yet;
* a thumbnail: the first page of the PDF when the document ships a designed
  cover, otherwise a generated brand card;
* for the films, a poster frame extracted from the MP4.

The two Substack essays are downloaded once into ``website/content/``, rebuilt
as DOCX (with a brand cover) and converted to PDF.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import unicodedata
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))

import site_data as D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "website" / "assets"
CONTENT = ROOT / "website" / "content"
IMG = ASSETS / "img"
THUMB_DIR = IMG / "thumbs"
POSTER_DIR = IMG / "posters"
TMP = Path("/tmp/aidsm-site-build")

# --- brand ---------------------------------------------------------------
NAVY = (21, 27, 56)
DEEP = (12, 16, 39)
PANEL = (28, 36, 80)
GOLD = (242, 184, 75)
AQUA = (143, 211, 208)
SAND = (241, 215, 155)
WHITE = (247, 248, 252)
MUTED = (150, 158, 190)

SERIF_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Georgia.ttf",
    "/System/Library/Fonts/Supplemental/Charter.ttc",
    "/Library/Fonts/Georgia.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
]
SERIF_BOLD_CANDIDATES = [
    "/System/Library/Fonts/Supplemental/Georgia Bold.ttf",
    "/System/Library/Fonts/Supplemental/Charter.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
]
SANS_CANDIDATES = [
    "/Applications/LibreOffice.app/Contents/Resources/fonts/truetype/Carlito-Regular.ttf",
    "/System/Library/Fonts/Supplemental/Verdana.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
SANS_BOLD_CANDIDATES = [
    "/Applications/LibreOffice.app/Contents/Resources/fonts/truetype/Carlito-Bold.ttf",
    "/Library/Fonts/Carlito Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

MARK = ROOT / "brand" / "logo" / "aidsm-mark-mono-gold.png"

ESSAY_POSTS = {
    "essay-malice": "malice-doesnt-scale",
    "essay-new-understanding": "ai-safety-requires-new-understanding",
}


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------

def log(msg: str) -> None:
    print(f"  {msg}", flush=True)


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, check=True, capture_output=True, text=True, **kw)


def soffice(src: Path, outdir: Path) -> Path:
    """Convert one document to PDF with LibreOffice, return the PDF path."""
    outdir.mkdir(parents=True, exist_ok=True)
    run([
        "soffice", "--headless", "--norestore", "--convert-to", "pdf",
        "--outdir", str(outdir), str(src),
    ])
    pdf = outdir / (src.stem + ".pdf")
    if not pdf.exists():  # pragma: no cover - defensive
        raise RuntimeError(f"LibreOffice produced no PDF for {src}")
    return pdf


def pick(paths: list[str]) -> str | None:
    for p in paths:
        if Path(p).exists():
            return p
    return None


def font(kind: str, size: int) -> ImageFont.FreeTypeFont:
    table = {
        "serif": SERIF_CANDIDATES,
        "serif-bold": SERIF_BOLD_CANDIDATES,
        "sans": SANS_CANDIDATES,
        "sans-bold": SANS_BOLD_CANDIDATES,
    }
    path = pick(table[kind])
    if path is None:  # pragma: no cover - defensive
        return ImageFont.load_default()
    return ImageFont.truetype(path, size)


def slugify(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    words, lines, line = text.split(), [], ""
    for word in words:
        probe = f"{line} {word}".strip()
        if draw.textlength(probe, font=fnt) <= max_w or not line:
            line = probe
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def fit_font(draw: ImageDraw.ImageDraw, text: str, kind: str, start: int,
             max_w: int, max_lines: int):
    """Largest font (down from `start`) whose wrapped text fits `max_lines`."""
    size = start
    while size > 13:
        candidate = font(kind, size)
        lines = wrap(draw, text, candidate, max_w)
        if len(lines) <= max_lines:
            return candidate, lines
        size = int(size * 0.92)
    candidate = font(kind, size)
    return candidate, wrap(draw, text, candidate, max_w)


def clamp_lines(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int,
                max_lines: int) -> list[str]:
    """Wrap text, ellipsising the last line rather than running off the card."""
    lines = wrap(draw, text, fnt, max_w)
    if len(lines) <= max_lines:
        return lines
    kept = lines[:max_lines]
    last = kept[-1]
    while last and draw.textlength(last + "\u2026", font=fnt) > max_w:
        last = last[:-1]
    kept[-1] = last.rstrip(" ,;:.") + "\u2026"
    return kept


# --------------------------------------------------------------------------
# thumbnails from PDFs and videos
# --------------------------------------------------------------------------

def image_from_pdf(pdf: Path, out: Path, size=(600, 450), top_bias=0.0,
                   mode="crop") -> None:
    """Render page 1 of a PDF into `size`: cropped, or letterboxed on navy."""
    TMP.mkdir(parents=True, exist_ok=True)
    run(["pdftoppm", "-f", "1", "-l", "1", "-r", "150", "-png",
         str(pdf), str(TMP / "page")])
    pages = sorted(TMP.glob("page*.png"))
    if not pages:  # pragma: no cover - defensive
        raise RuntimeError(f"no page rendered from {pdf}")
    src = Image.open(pages[0]).convert("RGB")
    pages[0].unlink()

    if mode == "fit":
        scale = min(size[0] / src.width, size[1] / src.height)
        fitted = src.resize((max(1, int(src.width * scale)), max(1, int(src.height * scale))),
                            Image.LANCZOS)
        canvas = Image.new("RGB", size, PANEL)
        canvas.paste(fitted, ((size[0] - fitted.width) // 2, (size[1] - fitted.height) // 2))
        out.parent.mkdir(parents=True, exist_ok=True)
        canvas.save(out, "JPEG", quality=84, optimize=True, progressive=True)
        return

    target_ratio = size[0] / size[1]
    w, h = src.size
    if w / h > target_ratio:            # too wide: crop the sides
        new_w = int(h * target_ratio)
        left = (w - new_w) // 2
        src = src.crop((left, 0, left + new_w, h))
    else:                               # too tall: crop the bottom
        new_h = int(w / target_ratio)
        top = int((h - new_h) * top_bias)
        src = src.crop((0, top, w, top + new_h))

    out.parent.mkdir(parents=True, exist_ok=True)
    src.resize(size, Image.LANCZOS).save(out, "JPEG", quality=84, optimize=True, progressive=True)


def poster_from_video(mp4: Path, out: Path, at: int, size=(1280, 720)) -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    frame = TMP / "frame.jpg"
    if frame.exists():
        frame.unlink()
    run(["ffmpeg", "-y", "-ss", str(at), "-i", str(mp4), "-frames:v", "1",
         "-vf", f"scale={size[0]}:-2", "-q:v", "3", str(frame)])
    img = Image.open(frame).convert("RGB")
    w, h = img.size
    if h > size[1]:
        img = img.crop((0, 0, w, size[1]))
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=84, optimize=True, progressive=True)
    frame.unlink()


# --------------------------------------------------------------------------
# generated brand cards
# --------------------------------------------------------------------------

def cover_card(out: Path, kicker: str, title: str, subtitle: str = "",
               footer: str = "", size=(1240, 930), accent=GOLD) -> None:
    """Draw a brand cover card: navy field, gold rule, title, mark."""
    w, h = size
    img = Image.new("RGB", size, DEEP)
    draw = ImageDraw.Draw(img)

    # vertical wash so the navy is not flat
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(DEEP[i] + (NAVY[i] - DEEP[i]) * t) for i in range(3))
        draw.line([(0, y), (w, y)], fill=c)

    # faint decagon echo, drawn from the same ten-axis idea as the mark
    import math
    cx, cy, r = int(w * 0.86), int(h * 0.30), int(min(w, h) * 0.30)
    pts = [(cx + r * math.sin(2 * math.pi * i / 10), cy - r * math.cos(2 * math.pi * i / 10))
           for i in range(10)]
    draw.polygon(pts, outline=(46, 56, 108))
    draw.line(pts + [pts[0]], fill=(46, 56, 108), width=max(2, h // 400))

    pad = int(w * 0.085)
    draw.line([(pad, pad), (pad + int(w * 0.16), pad)], fill=accent, width=max(3, h // 220))

    f_kick = font("sans-bold", max(16, int(h * 0.030)))
    draw.text((pad, pad + int(h * 0.045)), kicker.upper(), font=f_kick, fill=accent)

    max_w = int(w - 2.4 * pad)
    f_title, title_lines = fit_font(draw, title, "serif-bold", int(h * 0.082), max_w, 4)
    line_h = int(f_title.size * 1.12)
    y = pad + int(h * 0.125)
    for line in title_lines:
        draw.text((pad, y), line, font=f_title, fill=WHITE)
        y += line_h

    if subtitle:
        f_sub = font("serif", max(15, int(h * 0.038)))
        y += int(h * 0.022)
        for line in clamp_lines(draw, subtitle, f_sub, max_w, 3):
            draw.text((pad, y), line, font=f_sub, fill=AQUA)
            y += int(f_sub.size * 1.3)

    if MARK.exists():
        mark = Image.open(MARK).convert("RGBA")
        mh = int(h * 0.20)
        mark = mark.resize((int(mark.width * mh / mark.height), mh), Image.LANCZOS)
        img.paste(mark, (pad, int(h * 0.74)), mark)

    draw.line([(pad, int(h * 0.925)), (w - pad, int(h * 0.925))], fill=(58, 68, 122), width=2)
    if footer:
        f_foot = font("sans", max(14, int(h * 0.026)))
        for i, line in enumerate(wrap(draw, footer, f_foot, max_w)[:2]):
            draw.text((pad, int(h * 0.948) + i * int(h * 0.036)), line, font=f_foot, fill=MUTED)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=88, optimize=True, progressive=True)


def og_image(out: Path) -> None:
    size = (1200, 630)
    img = Image.new("RGB", size, DEEP)
    draw = ImageDraw.Draw(img)
    for y in range(size[1]):
        t = y / (size[1] - 1)
        c = tuple(int(DEEP[i] + (NAVY[i] - DEEP[i]) * t) for i in range(3))
        draw.line([(0, y), (size[0], y)], fill=c)

    import math
    cx, cy, r = 940, 300, 210
    pts = [(cx + r * math.sin(2 * math.pi * i / 10), cy - r * math.cos(2 * math.pi * i / 10))
           for i in range(10)]
    draw.line(pts + [pts[0]], fill=(46, 56, 108), width=3)

    pad = 72
    f_kick = font("sans-bold", 24)
    draw.text((pad, pad), "AI-DSM PROGRAMME · BRUSSELS", font=f_kick, fill=GOLD)
    draw.line([(pad, pad + 44), (pad + 150, pad + 44)], fill=GOLD, width=4)

    f_title = font("serif-bold", 92)
    draw.text((pad, pad + 78), "AI-DSM", font=f_title, fill=WHITE)

    f_sub = font("serif", 38)
    y = pad + 196
    for line in wrap(draw, "A Diagnostic and Statistical Manual of AI Dispositions, Traits and Pathologies",
                     f_sub, 720)[:3]:
        draw.text((pad, y), line, font=f_sub, fill=AQUA)
        y += 48

    f_meta = font("sans", 27)
    draw.text((pad, 500), "90 traits · 10 axes · 59 established · 416 sources · 7 models profiled",
              font=f_meta, fill=SAND)
    draw.line([(pad, 552), (size[0] - pad, 552)], fill=(58, 68, 122), width=2)
    draw.text((pad, 568), "ai.stepvda.com", font=f_meta, fill=MUTED)

    if MARK.exists():
        mark = Image.open(MARK).convert("RGBA")
        mh = 150
        mark = mark.resize((int(mark.width * mh / mark.height), mh), Image.LANCZOS)
        img.paste(mark, (size[0] - pad - mark.width, pad + 108), mark)

    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, "JPEG", quality=90, optimize=True, progressive=True)


# --------------------------------------------------------------------------
# essays: Substack article -> DOCX + PDF
# --------------------------------------------------------------------------

def fetch_post(slug: str) -> dict:
    CONTENT.mkdir(parents=True, exist_ok=True)
    cache = CONTENT / f"{slug}.json"
    if not cache.exists():
        req = urllib.request.Request(
            f"https://stepvda.substack.com/api/v1/posts/{slug}",
            headers={"User-Agent": "Mozilla/5.0 (compatible; ai-dsm-site-build)"},
        )
        with urllib.request.urlopen(req, timeout=60) as resp:
            cache.write_bytes(resp.read())
    return json.loads(cache.read_text())


IMG_TAG = re.compile(r"<img[^>]*?src=\"([^\"]+)\"[^>]*?>", re.I)


def localise_images(html: str, slug: str) -> str:
    """Download article images, shrink them, and point the HTML at local copies."""
    media = CONTENT / "media" / slug
    media.mkdir(parents=True, exist_ok=True)
    counter = 0

    def repl(match: re.Match) -> str:
        nonlocal counter
        url = match.group(1)
        if url.startswith("data:"):
            return match.group(0)
        counter += 1
        suffix = Path(url.split("?")[0]).suffix.lower()
        name = f"img{counter:02d}"
        dest = media / f"{name}.jpg"
        if not dest.exists():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=90) as resp:
                    raw = resp.read()
            except Exception as exc:  # pragma: no cover - network
                log(f"image {counter} failed ({exc}); keeping remote URL")
                return match.group(0)
            tmp = media / f"{name}{suffix or '.png'}"
            tmp.write_bytes(raw)
            try:
                img = Image.open(tmp).convert("RGB")
                if img.width > 1400:
                    img = img.resize((1400, int(img.height * 1400 / img.width)), Image.LANCZOS)
                img.save(dest, "JPEG", quality=86, optimize=True)
            except Exception:
                shutil.move(str(tmp), str(dest.with_suffix(suffix or ".png")))
                return match.group(0).replace(url, f"media/{slug}/{dest.with_suffix(suffix or '.png').name}")
            tmp.unlink(missing_ok=True)
        return f'<img src="media/{slug}/{dest.name}" />'

    return IMG_TAG.sub(repl, html)


def build_essay(slug: str, force: bool = False) -> tuple[Path, Path]:
    """Return (docx, pdf) for one Substack essay."""
    docx_out = ROOT / f"{_essay_name(slug)}.docx"
    pdf_out = ROOT / f"{_essay_name(slug)}.pdf"
    if docx_out.exists() and pdf_out.exists() and not force:
        return docx_out, pdf_out

    post_id = ESSAY_POSTS[slug]
    post = fetch_post(post_id)
    title = post["title"].strip()
    subtitle = (post.get("subtitle") or "").strip()
    date = (post.get("post_date") or "")[:10]
    url = post.get("canonical_url") or f"https://stepvda.substack.com/p/{post_id}"

    body = localise_images(post["body_html"], post_id)
    body = re.sub(r"<h1[^>]*>.*?</h1>", "", body, flags=re.S | re.I)

    CONTENT.mkdir(parents=True, exist_ok=True)
    html_file = CONTENT / f"{post_id}.html"
    html_file.write_text(
        "<html><head><meta charset='utf-8'></head><body>\n" + body + "\n</body></html>",
        encoding="utf-8",
    )

    raw = TMP / f"{slug}-raw.docx"
    TMP.mkdir(parents=True, exist_ok=True)
    run([
        "pandoc", "-f", "html", "-t", "docx", "--standalone",
        "-o", str(raw), str(html_file),
    ])

    restyle_essay(raw, docx_out, title, subtitle, date, url, post_id)
    soffice(docx_out, docx_out.parent)
    return docx_out, pdf_out


def _essay_name(slug: str) -> str:
    return {
        "essay-malice": "AI-DSM_Essay_Malice-Doesnt-Scale",
        "essay-new-understanding": "AI-DSM_Essay_AI-Safety-Requires-New-Understanding",
    }[slug]


def restyle_essay(src: Path, dest: Path, title: str, subtitle: str, date: str,
                  url: str, post_id: str) -> None:
    """Give the pandoc DOCX the house style and a full-bleed brand cover."""
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt, RGBColor

    doc = Document(str(src))

    def set_font(style_name: str, name: str, size: int, colour=None, bold=None, italic=None):
        try:
            style = doc.styles[style_name]
        except KeyError:  # pragma: no cover - pandoc always emits these
            return
        style.font.name = name
        style.font.size = Pt(size)
        if colour:
            style.font.color.rgb = RGBColor.from_string(colour)
        if bold is not None:
            style.font.bold = bold
        if italic is not None:
            style.font.italic = italic
        rpr = style.element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            from docx.oxml import OxmlElement
            rfonts = OxmlElement("w:rFonts")
            rpr.append(rfonts)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rfonts.set(qn(attr), name)

    set_font("Normal", "Georgia", 10.5)
    set_font("Body Text", "Georgia", 10.5)
    set_font("First Paragraph", "Georgia", 10.5)
    set_font("Title", "Georgia", 20, "151B38", bold=True)
    set_font("Heading 1", "Georgia", 15, "151B38", bold=True)
    set_font("Heading 2", "Georgia", 13, "1C2450", bold=True)
    set_font("Heading 3", "Georgia", 11.5, "28305E", bold=True)
    set_font("Heading 4", "Georgia", 10.5, "28305E", bold=True, italic=True)

    first_sentence = subtitle.split(". ")[0].strip()
    cover_line = first_sentence if len(first_sentence) < 150 else subtitle
    cover = TMP / f"cover-{post_id}.png"
    cover_card(
        cover,
        kicker="AI-DSM · SUBSTACK ESSAY",
        title=title,
        subtitle=cover_line.rstrip(".") + ".",
        footer=f"{date} · {url.replace('https://', '')}",
        size=(1240, 1754),
        accent=GOLD,
    )

    # A4 page with no margins, so the cover card is a full bleed on page 1.
    # Pandoc writes Letter by default; the cover would overflow it and leave a
    # blank page behind.
    section = doc.sections[0]
    section.page_width = Cm(21)
    section.page_height = Cm(29.7)
    section.top_margin = section.bottom_margin = Cm(0)
    section.left_margin = section.right_margin = Cm(0)

    body = doc.element.body
    cover_par = doc.add_paragraph()
    cover_par.paragraph_format.space_before = Pt(0)
    cover_par.paragraph_format.space_after = Pt(0)
    cover_par.paragraph_format.line_spacing = 1.0
    cover_par.add_run().add_picture(str(cover), width=Cm(21), height=Cm(29.4))

    # The cover paragraph goes first; the page break rides at the front of the
    # first body paragraph, so no empty page is left between the two.
    body.remove(cover_par._p)
    body.insert(0, cover_par._p)

    from docx.text.paragraph import Paragraph
    from docx.oxml import OxmlElement

    first_body_par = Paragraph(body[1], doc)
    break_run = OxmlElement("w:r")
    break_el = OxmlElement("w:br")
    break_el.set(qn("w:type"), "page")
    break_run.append(break_el)
    first_body_par._p.insert(0, break_run)

    dest.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(dest))


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

def build_document_pdf(entry: dict, force: bool) -> Path | None:
    """Make sure the entry has a PDF; return its path (None when it has none).

    Every document keeps its files in the directory it was written in: a
    generated PDF lands next to the DOCX or PPTX it came from, never in a
    site-only folder.
    """
    pdf = entry.get("pdf")
    if not pdf:
        return None
    target = ROOT / pdf.replace("%20", " ")
    if target.exists() and not force:
        return target

    src = None
    for key in ("docx", "pptx"):
        value = entry.get(key)
        if value and not value.startswith(("http", "website/")):
            candidate = ROOT / value.replace("%20", " ")
            if candidate.exists():
                src = candidate
                break
    if src is None:
        log(f"! no source to generate {pdf}")
        return None
    return soffice(src, src.parent)


def build_thumb(entry: dict, pdf: Path | None, force: bool) -> None:
    slug = entry["slug"]
    out = IMG / "thumbs" / f"{slug}.jpg"
    if out.exists() and not force:
        return
    if entry["thumb_kind"] == "cover" and pdf and pdf.exists():
        mode = "fit" if entry["kind"] == "pptx" else "crop"
        image_from_pdf(pdf, out, size=(600, 450), top_bias=0.25, mode=mode)
    else:
        card_title = entry.get("card_title") or (
            entry["title"].split("—")[-1].strip() if "—" in entry["title"] else entry["title"]
        )
        card_sub = entry.get("card_subtitle") or entry["desc"].split(".")[0] + "."
        cover_card(
            out,
            kicker=entry["kicker"] + " · AI-DSM",
            title=card_title,
            subtitle=card_sub,
            footer=f"{' · '.join(entry['badges'][:3])} · ai.stepvda.com",
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="rebuild everything")
    parser.add_argument("--only", nargs="*", help="limit to these slugs")
    args = parser.parse_args()

    for directory in (THUMB_DIR, POSTER_DIR):
        directory.mkdir(parents=True, exist_ok=True)

    entries = [*D.ROOT_DOCS, *D.STUDY_DOCS, *D.LONG_TERM_DOCS]
    resolved_pdfs: dict[str, Path | None] = {}

    print("PDFs")
    for entry in entries:
        if args.only and entry["slug"] not in args.only:
            continue
        pdf = build_document_pdf(entry, args.force)
        resolved_pdfs[entry["slug"]] = pdf
        log(f"{entry['slug']}: {pdf.relative_to(ROOT) if pdf else 'none'}")

    print("Essays")
    for slug in ESSAY_POSTS:
        if args.only and slug not in args.only:
            continue
        docx, pdf = build_essay(slug, force=args.force)
        log(f"{slug}: {docx.name} -> {pdf.name}")

    print("Thumbnails")
    for entry in entries:
        if args.only and entry["slug"] not in args.only:
            continue
        build_thumb(entry, resolved_pdfs.get(entry["slug"]), args.force)
        log((IMG / "thumbs" / f"{entry['slug']}.jpg").relative_to(ROOT))

    # a book-style cover for the position paper, used by the index promo band
    promo = IMG / "thumbs" / "safer-revolution-promo.jpg"
    if not promo.exists() or args.force:
        cover_card(
            promo,
            kicker="The programme · position paper",
            title="A Safer Revolution",
            subtitle="Will the AI revolution be safer than the industrial one?",
            footer="v1.1 · 16 September 2026 · 10 parts · ai.stepvda.com",
            size=(900, 1200),
        )
        log(promo.relative_to(ROOT))

    # a taller hero thumbnail for the featured manual
    hero = IMG / "thumbs" / "manual-v1.3-hero.jpg"
    if not hero.exists() or args.force:
        image_from_pdf(ROOT / "AI-DSM_v1.3.pdf", hero, size=(760, 1000), top_bias=0.0)
        log(hero.relative_to(ROOT))

    print("Posters")
    for film in D.FILMS:
        if args.only and film["slug"] not in args.only:
            continue
        out = POSTER_DIR / f"{film['slug']}.jpg"
        if out.exists() and not args.force:
            continue
        src = ROOT / film["src"]
        if not src.exists():
            log(f"! missing film {film['src']}")
            continue
        poster_from_video(src, out, at=8)
        log(out.relative_to(ROOT))

    print("Social card")
    og = IMG / "og-image.jpg"
    if not og.exists() or args.force:
        og_image(og)
        log(og.relative_to(ROOT))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
