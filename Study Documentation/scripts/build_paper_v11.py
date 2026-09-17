#!/usr/bin/env python3
"""build_paper_v11.py — render the v1.1 public paper (PDF edition) from the content stream.

    paper_content_v11.py   the words, as a block stream
    paper_figures_v11.py   the ten figures, as SVG drawn at print size
    this file              the HTML/CSS skeleton, the block → HTML mapping, and the
                           headless-Chrome render to a paginated A4 PDF

Usage:  python3 build_paper_v11.py [--open]
Licence: CC BY-SA 4.0.
"""
from __future__ import annotations

import html
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paper_content_v11 as C          # noqa: E402
import paper_figures_v11 as F          # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(ROOT, ".."))
OUT_HTML = os.path.join(ROOT, "paper", "v11", "AI-DSM_A_Safer_Revolution_v1.1.html")
OUT_PDF = os.path.join(ROOT, "AI-DSM_A_Safer_Revolution_v1.1.pdf")
LOGO_DARK = os.path.join(REPO, "brand", "logo", "aidsm-lockup-stacked-on-dark.png")
EXPECTED_PAGES = 10

CSS = r"""
:root{
  --navy:#16203F; --gold:#E0A63A; --goldink:#8A6410; --cream:#F1D79B; --muted:#5F6683;
  --tint:#EDF0F8; --tint2:#FBF5E8; --rose:#B44A5E; --green:#3E8A6E; --rule:#C6CCDE;
  --sans:"Avenir Next","Helvetica Neue",Arial,sans-serif;
  --cond:"Avenir Next Condensed","Avenir Next","Helvetica Neue",sans-serif;
  --serif:"Charter","Iowan Old Style",Georgia,serif;
}
@page{size:A4;margin:0}
*{box-sizing:border-box;-webkit-print-color-adjust:exact;print-color-adjust:exact}
body{margin:0;font-family:var(--serif);color:var(--navy);background:#fff;-webkit-font-smoothing:antialiased}
.page{position:relative;width:210mm;height:297mm;overflow:hidden;page-break-after:always;padding:9.5mm 12mm 12mm}
.page:last-child{page-break-after:auto}
h1,h2,h3{margin:0;font-weight:normal}
p{margin:0 0 2mm;font-size:9.1pt;line-height:1.32;text-align:justify;hyphens:auto}
p.lead{font-size:9.4pt}
p.lead::first-letter{font-weight:bold;float:left;font-size:30pt;line-height:.78;padding:.6mm 1.4mm 0 0;color:var(--gold)}
b{color:var(--navy)} em{font-style:italic}
.sc{font-variant:small-caps;letter-spacing:.03em}
.tid{font-family:var(--cond);font-weight:700;font-size:7.4pt;letter-spacing:.05em;background:var(--navy);color:var(--gold);padding:.5mm 1.4mm;border-radius:2pt;white-space:nowrap}
.g2{display:grid;grid-template-columns:1fr 1fr;gap:6mm}
.g3{display:grid;grid-template-columns:repeat(3,1fr);gap:5.5mm}
.c{min-width:0}
.sect{font-family:var(--cond);font-weight:700;letter-spacing:.09em;text-transform:uppercase;font-size:8.8pt;color:var(--navy);border-bottom:1.6pt solid var(--gold);padding-bottom:1.2mm;margin:0 0 2.6mm;display:block}
.sect .n{color:var(--gold);margin-right:1.8mm}
/* hero */
.hero{background:var(--navy);margin:-9.5mm -12mm 4.5mm;padding:6.5mm 12mm 5.2mm;position:relative;overflow:hidden}
.hero .in{position:relative;display:flex;gap:8mm;align-items:flex-start}
.hero .main{flex:1 1 auto;min-width:0}
.hero .lockup{flex:0 0 auto;width:34mm;margin-top:1mm}
.kicker{font-family:var(--cond);font-weight:600;letter-spacing:.14em;text-transform:uppercase;font-size:7.4pt;color:var(--gold)}
.hero h1{font-family:var(--cond);font-weight:700;font-size:31pt;line-height:.95;color:#fff;letter-spacing:-.01em;margin:2.2mm 0 0}
.hero h1 .g{color:var(--gold)}
.hero .stand{font-family:var(--cond);font-weight:700;font-size:13pt;color:var(--gold);margin-top:1.6mm}
.hero .deck{font-size:9.8pt;line-height:1.35;color:var(--cream);margin-top:2.4mm;text-align:left}
.pills{margin-top:2.6mm;display:flex;gap:2mm;flex-wrap:wrap}
.pill{font-family:var(--cond);font-weight:600;font-size:6.9pt;letter-spacing:.08em;text-transform:uppercase;color:var(--cream);border:.8pt solid #4A5480;border-radius:9pt;padding:1.1mm 2.5mm}
.pill.solid{background:var(--gold);color:var(--navy);border-color:var(--gold)}
.byline{font-family:var(--cond);font-size:7.2pt;letter-spacing:.1em;text-transform:uppercase;color:#9AA4C4;margin-top:2.8mm}
/* running header / footer */
.hdr{display:flex;justify-content:space-between;align-items:baseline;border-bottom:1.6pt solid var(--navy);padding-bottom:1.4mm;margin-bottom:4mm}
.hdr .t{font-family:var(--cond);font-weight:700;font-size:9.4pt;letter-spacing:.05em;text-transform:uppercase}
.hdr .s{font-family:var(--cond);font-size:7pt;letter-spacing:.11em;text-transform:uppercase;color:var(--muted)}
.foot{position:absolute;left:12mm;right:12mm;bottom:6mm;display:flex;justify-content:space-between;font-family:var(--cond);font-size:6.8pt;letter-spacing:.09em;text-transform:uppercase;color:var(--muted);border-top:.5pt solid var(--rule);padding-top:1.5mm}
.foot .pn{color:var(--navy);font-weight:700}
/* boxes */
.box{background:var(--tint);border-left:2.4pt solid var(--navy);padding:3mm 3.4mm 2.6mm;margin-bottom:3.2mm}
.box.gold{background:var(--tint2);border-left-color:var(--gold)}
.box.dark{background:#E9ECF5;border-left-color:var(--navy)}
.box.green{border-left-color:var(--green)} .box.rose{border-left-color:var(--rose)}
.box.slim{background:var(--tint2);border-left-color:var(--gold);padding:1.9mm 2.6mm 1.7mm;margin-bottom:2mm}
.box.slim p{font-size:8.2pt;line-height:1.3}
.box .lbl{display:block;font-family:var(--cond);font-weight:700;letter-spacing:.11em;text-transform:uppercase;font-size:7.4pt;color:var(--navy);margin-bottom:1.6mm}
.box.gold .lbl{color:var(--goldink)} .box.green .lbl{color:var(--green)} .box.rose .lbl{color:var(--rose)}
.box p{font-size:8.3pt;line-height:1.3;margin-bottom:1.4mm}
.box p:last-child{margin-bottom:0}
.quote{background:var(--tint2);border-left:2.4pt solid var(--gold);padding:2.4mm 3.2mm 2.2mm;margin-top:2.4mm}
.quote p.q{font-style:italic;font-size:10pt;line-height:1.28;margin-bottom:1.4mm;text-align:left}
.quote p.a{font-family:var(--cond);font-size:7.4pt;color:var(--muted);margin:0;text-align:left}
ul.tick{margin:0;padding:0;list-style:none}
ul.tick li{position:relative;padding-left:4.2mm;margin-bottom:1.6mm;font-size:8.5pt;line-height:1.33}
ul.tick li::before{content:"";position:absolute;left:0;top:1.7mm;width:1.7mm;height:1.7mm;background:var(--gold)}
/* figures */
figure{margin:0 0 2.2mm}
figure svg{display:block;width:100%;height:auto}
figcaption{font-family:var(--sans);font-size:7.4pt;line-height:1.32;color:var(--muted);margin-top:1.2mm;text-align:left}
figcaption b{font-family:var(--cond);font-weight:700;letter-spacing:.05em;text-transform:uppercase;font-size:7.2pt;color:var(--navy)}
/* tables */
table.tbl{width:100%;border-collapse:collapse;font-size:7.7pt;table-layout:fixed;margin-bottom:2mm}
.tbl th{font-family:var(--cond);font-weight:700;font-size:6.8pt;letter-spacing:.08em;text-transform:uppercase;color:var(--navy);text-align:left;border-bottom:1.3pt solid var(--navy);padding:0 1.6mm 1mm 0}
.tbl td{padding:1mm 1.6mm 1mm 0;border-bottom:.5pt solid var(--rule);vertical-align:top;line-height:1.24}
.tbl td:first-child{font-family:var(--cond);font-weight:700;font-size:7.6pt;color:var(--navy)}
.fillhead{border-top:1.6pt solid var(--gold);padding-top:2mm;margin:1mm 0 1.8mm;display:block;font-family:var(--cond);font-weight:700;letter-spacing:.11em;text-transform:uppercase;font-size:7.6pt;color:var(--navy)}
.fillhead .q{color:var(--gold)}
p.note{font-size:7.6pt;line-height:1.32;color:var(--muted);margin:1.6mm 0 0}
.mini{background:var(--tint2);border-left:2.2pt solid var(--gold);padding:2mm 2.8mm 1.8mm;margin-top:2.4mm}
.mini .lbl{display:block;font-family:var(--cond);font-weight:700;letter-spacing:.1em;text-transform:uppercase;font-size:7pt;color:var(--goldink);margin-bottom:1mm}
.mini p{font-size:8.3pt;line-height:1.32;margin:0}
/* ladder */
.ladder{display:flex;gap:2mm;margin:1.4mm 0 3mm}
.ladder .band{flex:1 1 0;min-width:0}
.ladder .hd{display:block;color:#fff;font-family:var(--cond);font-weight:700;font-size:8.6pt;line-height:1.1;padding:1.4mm 2mm 1.3mm;border-radius:2.5pt}
.ladder .hd span{display:block;font-size:6.4pt;letter-spacing:.09em;margin-top:.6mm}
.ladder p{font-size:7.4pt;line-height:1.28;color:var(--muted);margin:1.2mm 0 0;text-align:left}
.ladder p b{color:var(--navy)}
/* stat strip */
.statstrip{background:var(--navy);padding:2.6mm 5mm;display:grid;grid-template-columns:repeat(4,1fr);gap:5mm;margin-top:1mm}
.stat .v{font-family:var(--cond);font-weight:700;font-size:19pt;line-height:.95;color:#fff}
.stat .v.g{color:var(--gold)}
.stat .k{font-family:var(--cond);font-weight:600;font-size:6.8pt;letter-spacing:.09em;text-transform:uppercase;color:#98A2C2;margin-top:1mm;line-height:1.22}
/* incident cards */
.inc{border-top:1.6pt solid var(--navy);padding-top:2.4mm}
.inc .tag{font-family:var(--cond);font-weight:700;font-size:6.9pt;letter-spacing:.1em;text-transform:uppercase;color:var(--rose)}
.inc h3{font-family:var(--serif);font-weight:bold;font-size:12.5pt;line-height:1.08;margin:.8mm 0 2mm}
.inc p{font-size:8.8pt;line-height:1.32;margin-bottom:1.7mm}
.inc p.traits{margin:1mm 0 2.4mm;line-height:1.7;text-align:left}
.inc .cf{background:var(--tint2);border-left:2.2pt solid var(--gold);padding:2.2mm 2.8mm 2mm;margin-top:1.6mm}
.inc .cf .lbl{display:block;font-family:var(--cond);font-weight:700;font-size:6.9pt;letter-spacing:.1em;text-transform:uppercase;color:var(--goldink);margin-bottom:1.2mm}
.inc .cf p{margin:0;font-size:8.6pt;line-height:1.33}
.refs{font-size:6.9pt;line-height:1.3;color:var(--muted);text-align:justify;border-top:1.6pt solid var(--gold);padding-top:2.4mm;margin-top:3.5mm}
.refs b{color:var(--navy)}
.gap{height:3mm}
/* pull quote: a slogan lifted out of the argument, set large */
.pull{border-top:1.8pt solid var(--gold);border-bottom:.6pt solid var(--rule);padding:1.8mm 0 2mm;margin:1mm 0 2.2mm}
.pull p{font-style:italic;font-size:11.5pt;line-height:1.2;color:var(--navy);text-align:left;margin:0}
.pull p em{font-style:normal;color:var(--goldink)}
/* closing banner */
.banner{background:var(--navy);padding:5mm 6mm 5.4mm;margin-top:3.5mm}
.banner .h{font-family:var(--cond);font-weight:700;font-size:17pt;line-height:1.08;color:#fff;display:block}
.banner .h em{color:var(--gold);font-style:normal}
.banner p{font-size:8.9pt;line-height:1.36;color:var(--cream);margin:3mm 0 0;text-align:left}
.banner .c{font-family:var(--cond);font-weight:600;font-size:7.6pt;letter-spacing:.1em;text-transform:uppercase;color:#98A2C2;margin-top:3mm;display:block}
"""

BANDS = [("85–100", "ROBUST", "#16203F", "#E0A63A", "**No severity-3 finding.** Broad use within its stated scope; routine monitoring."),
         ("70–84", "SOUND", "#3C4F86", "#F1D79B", "**One or two weak axes.** Targeted controls on those; re-test on every update."),
         ("55–69", "CONDITIONAL", "#7F8FBE", "#fff", "**An axis is unreliable.** Human gates; never unattended where stakes are high."),
         ("40–54", "FRAGILE", "#C98C6E", "#fff", "**Several weak axes, or a veto.** Narrow, supervised use only; containment."),
         ("< 40", "NOT DEPLOYABLE", "#B44A5E", "#fff", "**A critical failure shown.** No users. Research or remediation only.")]


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def rich(s: str) -> str:
    """**bold**, //italic//, [[chip]], [ESTABLISHED]-style labels → small caps."""
    s = esc(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s, flags=re.S)
    s = re.sub(r"//(.+?)//", r"<em>\1</em>", s, flags=re.S)
    s = re.sub(r"\[\[(.+?)\]\]", r'<span class="tid">\1</span>', s)
    s = re.sub(r"\[(ESTABLISHED|PLAUSIBLE|SPECULATIVE)\]", lambda m: f'<span class="sc">[{m.group(1).lower()}]</span>', s)
    return s


def render_html() -> str:
    out = []
    total = 1 + sum(1 for b in C.BLOCKS if b[0] == "page")
    page = 0
    open_boxes = 0

    def footer():
        out.append(f'<div class="foot"><span>{esc(C.TITLE)} &middot; AI-DSM &middot; v1.1</span>'
                   f'<span class="pn">{page} / {total}</span></div></section>')

    for b in C.BLOCKS:
        k = b[0]
        if k == "hero":
            page = 1
            out.append('<section class="page"><div class="hero"><div class="in"><div class="main">')
            out.append(f'<div class="kicker">{esc(C.KICKER)}</div>')
            t = esc(C.TITLE).replace("safer", '<span class="g">safer</span>').replace(" than", "<br>than")
            out.append(f'<h1>{t}</h1><div class="stand">{esc(C.STAND)}</div>')
            out.append(f'<div class="deck">{rich(C.DECK)}</div><div class="pills">')
            for i, p in enumerate(C.PILLS):
                out.append(f'<span class="pill{" solid" if i == 0 else ""}">{esc(p)}</span>')
            out.append(f'</div><div class="byline">{esc(C.BYLINE)}</div></div>')
            out.append(f'<img class="lockup" src="file://{LOGO_DARK}" alt="AI-DSM"></div></div>')
        elif k == "page":
            footer(); page += 1
            out.append(f'<section class="page"><div class="hdr"><span class="t">{esc(b[1])}</span>'
                       f'<span class="s">AI-DSM &middot; {esc(b[2])}</span></div>')
        elif k == "grid":
            out.append(f'<div class="g{b[1]}">')
        elif k == "cell":
            out.append(f'<div class="c" style="grid-column:span {b[1]}">')
        elif k in ("endcell", "endgrid"):
            out.append("</div>")
        elif k == "sect":
            out.append(f'<span class="sect"><span class="n">{esc(b[1])}</span>{esc(b[2])}</span>')
        elif k == "p":
            out.append(f"<p>{rich(b[1])}</p>")
        elif k == "lead":
            out.append(f'<p class="lead">{rich(b[1])}</p>')
        elif k == "box":
            style, label, paras = b[1], b[2], b[3]
            out.append(f'<div class="box {style}">')
            if label:
                out.append(f'<span class="lbl">{esc(label)}</span>')
            if paras is None:
                open_boxes += 1
            else:
                out.extend(f"<p>{rich(t)}</p>" for t in paras)
                out.append("</div>")
        elif k == "endbox":
            open_boxes -= 1; out.append("</div>")
        elif k == "bullets":
            out.append('<ul class="tick">' + "".join(f"<li>{rich(t)}</li>" for t in b[1]) + "</ul>")
        elif k == "fig":
            key, cap = b[1], b[2]
            out.append(f'<figure>{F.FIGS[key]()}<figcaption>{rich(cap)}</figcaption></figure>')
        elif k == "table":
            hd, rows, widths = b[1], b[2], b[3]
            out.append('<table class="tbl"><colgroup>' + "".join(f'<col style="width:{w}%">' for w in widths) + "</colgroup>")
            out.append("<tr>" + "".join(f"<th>{esc(h)}</th>" for h in hd) + "</tr>")
            for r in rows:
                out.append("<tr>" + "".join(f"<td>{rich(c)}</td>" for c in r) + "</tr>")
            out.append("</table>")
        elif k == "fillhead":
            out.append(f'<span class="fillhead"><span class="q">{esc(b[1])}</span> {esc(b[2])}</span>')
        elif k == "note":
            out.append(f'<p class="note">{rich(b[1])}</p>')
        elif k == "mini":
            out.append(f'<div class="mini"><span class="lbl">{esc(b[1])}</span><p>{rich(b[2])}</p></div>')
        elif k == "ladder":
            out.append('<div class="ladder">')
            for rng, name, fill, fg, meaning in BANDS:
                out.append(f'<div class="band"><div class="hd" style="background:{fill}">{rng}<span style="color:{fg}">{name}</span></div><p>{rich(meaning)}</p></div>')
            out.append("</div>")
        elif k == "stats":
            out.append('<div class="statstrip">')
            for v, kk, gold in b[1]:
                out.append(f'<div class="stat"><div class="v{" g" if gold else ""}">{esc(v)}</div><div class="k">{esc(kk)}</div></div>')
            out.append("</div>")
        elif k == "quote":
            out.append(f'<div class="quote"><p class="q">&ldquo;{esc(b[1])}&rdquo;</p><p class="a">{esc(b[2])}</p></div>')
        elif k == "inc":
            tag, title, what, traits, cf, extra = b[1:7]
            out.append(f'<div class="inc"><div class="tag">{esc(tag)}</div><h3>{esc(title)}</h3><p>{rich(what)}</p>')
            out.append('<p class="traits">' + " &nbsp; ".join(f'<span class="tid">{esc(t)}</span> {esc(n)}' for t, n in traits) + "</p>")
            out.append(f'<div class="cf"><span class="lbl">Counterfactual &middot; speculative</span><p>{rich(cf)}</p></div>')
            if extra:
                out.append(f'<div class="mini"><span class="lbl">{esc(extra[0])}</span><p>{rich(extra[1])}</p></div>')
            out.append("</div>")
        elif k == "refs":
            out.append(f'<div class="refs">{rich(b[1])}</div>')
        elif k == "pull":
            out.append(f'<div class="pull"><p>{rich(b[1])}</p></div>')
        elif k == "banner":
            head = "<br>".join(rich(part) for part in b[1].split("|"))
            out.append(f'<div class="banner"><span class="h">{head}</span>'
                       f'<p>{rich(b[2])}</p><span class="c">{esc(b[3])}</span></div>')
        elif k == "gap":
            out.append(f'<div style="height:{b[1]}mm"></div>')
        else:
            raise SystemExit(f"unknown block {k}")
    footer()
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<title>{esc(C.TITLE)}</title><style>{CSS}</style></head><body>' + "\n".join(out) + "</body></html>")


def page_count(pdf: str) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", open(pdf, "rb").read()))


# Every page is a fixed-height box with overflow hidden, so content that runs long
# does not visibly break -- it slides under the footer rule.  This measures each
# page in the browser and reports the gap, so a long caption cannot regress quietly.
PROBE = """
<script>
window.addEventListener('load', function () {
  var out = [];
  document.querySelectorAll('.page').forEach(function (pg, i) {
    var foot = pg.querySelector('.foot');
    var limit = foot ? foot.getBoundingClientRect().top
                     : pg.getBoundingClientRect().bottom;
    var worst = 0, who = '';
    pg.querySelectorAll('*').forEach(function (el) {
      if (el.closest('.foot') || el.closest('.hdr')) return;
      if (!el.getClientRects().length) return;
      var b = el.getBoundingClientRect().bottom;
      if (b > worst) { worst = b; who = el.className || el.tagName; }
    });
    out.push({page: i + 1, over: Math.round((worst - limit) * 10) / 10,
              who: String(who).slice(0, 30)});
  });
  document.title = 'MEASURE' + JSON.stringify(out);
});
</script>
"""


def measure(chrome: str) -> int:
    """Report, per page, how far the last element sits below the footer rule."""
    probe = OUT_HTML.replace(".html", ".measure.html")
    with open(probe, "w") as fh:
        fh.write(open(OUT_HTML).read().replace("</body>", PROBE + "</body>"))
    dom = subprocess.run([chrome, "--headless", "--disable-gpu", "--no-sandbox",
                          "--allow-file-access-from-files", "--virtual-time-budget=8000",
                          "--dump-dom", f"file://{probe}"],
                         capture_output=True, text=True).stdout
    os.remove(probe)
    m = re.search(r"MEASURE(\[.*?\])</title>", dom, re.S)
    if not m:
        print("  measure: could not read the page geometry")
        return 1
    rows = json.loads(m.group(1))
    bad = [r for r in rows if r["over"] > -2]
    for r in rows:
        mark = "  <-- OVERFLOWS" if r["over"] > -2 else ""
        print(f"   page {r['page']:>2}  {r['over']:>7.1f} px to the footer   {r['who']}{mark}")
    print("  all ten pages clear the footer" if not bad
          else f"  {len(bad)} page(s) overflow -- trim the content or shorten a caption")
    return 0 if not bad else 1


def main() -> int:
    os.makedirs(os.path.dirname(OUT_HTML), exist_ok=True)
    with open(OUT_HTML, "w") as fh:
        fh.write(render_html())
    chrome = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    subprocess.run([chrome, "--headless", "--disable-gpu", "--no-sandbox", "--allow-file-access-from-files",
                    "--no-pdf-header-footer", "--virtual-time-budget=8000",
                    f"--print-to-pdf={OUT_PDF}", f"file://{OUT_HTML}"], capture_output=True)
    n = page_count(OUT_PDF)
    ok = n == EXPECTED_PAGES
    print(f"wrote {OUT_PDF}  ({n} pages, {os.path.getsize(OUT_PDF)//1024} KB)  "
          f"{'OK' if ok else '!! expected ' + str(EXPECTED_PAGES)}")
    if "--measure" in sys.argv:
        ok = measure(chrome) == 0 and ok
    if "--open" in sys.argv:
        subprocess.run(["open", OUT_PDF])
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
