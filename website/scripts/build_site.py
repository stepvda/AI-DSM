#!/usr/bin/env python3
"""Render index.html, website/study.html, the promoted story page and the
crawler files from site_data.py.

    python3 website/scripts/build_site.py

The pages are plain HTML with no runtime dependencies: every link is
page-relative, so the site works from a web server (https://ai.stepvda.com) and
straight from the filesystem.  Run build_site_assets.py first so that the
thumbnails and generated PDFs the pages point at exist, then
build_story_assets.py and (for the cartoon master) build_story_film.py, which
produce the illustrations and the film the promoted story is built around.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import site_data as D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SITE = D.SITE


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------

def e(text: str) -> str:
    return html.escape(text, quote=True)


def u(prefix: str, path: str | None) -> str:
    if not path:
        return ""
    if path.startswith(("http://", "https://", "mailto:", "tel:", "#")):
        return path
    return prefix + path


KIND_LABEL = {
    "pdf": "PDF",
    "pptx": "Slides",
    "essay": "Essay",
    "mp4": "Film",
}


def buttons(prefix: str, entry: dict, *, dark: bool = False) -> str:
    """The three ways into a document: inline, PDF, editable file."""
    out = []
    if entry.get("pdf"):
        out.append(
            f'<button class="btn btn-primary btn-sm" type="button" data-pdf="{e(u(prefix, entry["pdf"]))}"'
            f' data-docx="{e(u(prefix, entry.get("docx")))}"'
            f' data-title="{e(entry["title"])}">Read inline</button>'
        )
        out.append(
            f'<a class="btn btn-ghost btn-sm" href="{e(u(prefix, entry["pdf"]))}" download>Download PDF</a>'
        )
    if entry.get("docx"):
        out.append(
            f'<a class="btn btn-ghost btn-sm" href="{e(u(prefix, entry["docx"]))}" download>Download DOCX</a>'
        )
    if entry.get("pptx"):
        out.append(
            f'<a class="btn btn-ghost btn-sm" href="{e(u(prefix, entry["pptx"]))}" download>Download PPTX</a>'
        )
    for label, href in entry.get("extra", []):
        out.append(f'<a class="btn btn-ghost btn-sm" href="{e(u(prefix, href))}">{e(label)}</a>')
    return "\n            ".join(out)


def badges(entry: dict) -> str:
    items = "".join(f"<li>{e(b)}</li>" for b in entry["badges"])
    return f'<ul class="badges">{items}</ul>'


def doc_card(prefix: str, entry: dict) -> str:
    note = f'<p class="note">{e(entry["note"])}</p>' if entry.get("note") else ""
    return f"""        <article class="card" id="{e(entry['slug'])}">
          <div class="card-media">
            <img src="{e(u(prefix, entry['thumb']))}" alt="Cover of {e(entry['title'])}" loading="lazy" decoding="async" width="600" height="450">
            <span class="kind">{e(KIND_LABEL.get(entry['kind'], 'Document'))}</span>
          </div>
          <div class="card-body">
            <p class="card-kicker">{e(entry['kicker'])}</p>
            <h3>{e(entry['title'])}</h3>
            {badges(entry)}
            <div class="card-desc"><p>{e(entry['desc'])}</p></div>
            <div class="actions">
            {buttons(prefix, entry)}
            </div>
            {note}
          </div>
        </article>"""


def film_card(prefix: str, film: dict, *, first: bool = False) -> str:
    note = f'<p class="note">{e(film["note"])}</p>' if film.get("note") else ""
    return f"""        <div class="film-wrap">
          <button class="film" type="button" data-film="{e(film['slug'])}"
                  data-src="{e(u(prefix, film['src']))}" data-poster="{e(u(prefix, film['poster']))}"
                  data-title="{e(film['title'])}" data-meta="{e(' · '.join(film['badges']))}"
                  data-featured="{'true' if film.get('featured') else 'false'}"
                  aria-current="{'true' if first else 'false'}"
                  aria-label="Play {e(film['title'])} in the player above">
            <span class="film-thumb">
              <img src="{e(u(prefix, film['poster']))}" alt="Title frame of {e(film['title'])}" loading="lazy" decoding="async" width="1280" height="720">
            </span>
            <span class="film-body">
              <span class="film-title">{e(film['title'])}</span>
              <span class="film-desc">{e(film['desc'])}</span>
              <span class="film-meta">{e(' · '.join(film['badges']))}</span>
            </span>
          </button>
          <div class="actions">
            <a class="btn btn-ghost btn-sm" href="{e(u(prefix, film['src']))}" download="{e(Path(film['src']).name)}">Download MP4</a>
          </div>
          {note}
        </div>"""


def version_links(prefix: str, docs: list[dict]) -> str:
    items = []
    for entry in docs:
        links = []
        if entry.get("pdf"):
            links.append(f'<a href="{e(u(prefix, entry["pdf"]))}">PDF</a>')
        if entry.get("docx"):
            links.append(f'<a href="{e(u(prefix, entry["docx"]))}">DOCX</a>')
        badge = entry["badges"][0] if entry["badges"] else entry["slug"]
        items.append(f'<li><b>{e(badge)}</b> · {e(entry["title"])} — ' + " · ".join(links) + "</li>")
    return '<ul class="versions">' + "".join(items) + "</ul>"


# --------------------------------------------------------------------------
# page furniture
# --------------------------------------------------------------------------

def head(page: dict, prefix: str) -> str:
    canonical = SITE["base_url"] + page["canonical"]
    og_image = SITE["base_url"] + "/" + SITE["og_image"]
    jsonld = json.dumps(page["jsonld"], indent=2)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(page['title'])}</title>
<meta name="description" content="{e(page['description'])}">
<meta name="keywords" content="{e(page['keywords'])}">
<meta name="author" content="{e(SITE['author'])}">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<meta name="theme-color" content="#0c1027">
<meta name="color-scheme" content="light">
<link rel="canonical" href="{e(canonical)}">
<link rel="alternate" hreflang="en" href="{e(canonical)}">
<link rel="sitemap" type="application/xml" href="{e(u(prefix, 'sitemap.xml'))}">

<meta property="og:type" content="website">
<meta property="og:site_name" content="AI-DSM">
<meta property="og:locale" content="en_GB">
<meta property="og:title" content="{e(page['og_title'])}">
<meta property="og:description" content="{e(page['description'])}">
<meta property="og:url" content="{e(canonical)}">
<meta property="og:image" content="{e(og_image)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="AI-DSM — a field manual for the behaviour of grown machines">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(page['og_title'])}">
<meta name="twitter:description" content="{e(page['description'])}">
<meta name="twitter:image" content="{e(og_image)}">

<meta name="apple-mobile-web-app-title" content="AI-DSM">
<meta name="application-name" content="AI-DSM">
<link rel="icon" href="{e(u(prefix, 'brand/logo/aidsm-mark-mono-gold.svg'))}" type="image/svg+xml">
<link rel="apple-touch-icon" href="{e(u(prefix, 'brand/logo/aidsm-badge-navy-256.png'))}">
<link rel="manifest" href="{e(u(prefix, 'site.webmanifest'))}">
<link rel="me" href="https://cv.stepvda.com">
<link rel="me" href="https://www.linkedin.com/in/stepvda">
<link rel="me" href="https://github.com/stepvda">
<link rel="me" href="https://stepvda.substack.com">
<link rel="stylesheet" href="{e(u(prefix, 'website/assets/css/site.css'))}">
<script type="application/ld+json">
{jsonld}
</script>
</head>
<body>
<a class="skip-link" href="#main">Skip to content</a>"""


def header(prefix: str, current: str) -> str:
    def nav_item(href: str, label: str, key: str) -> str:
        attr = ' aria-current="page"' if key == current else ""
        return f'<a href="{e(href)}"{attr}>{e(label)}</a>'

    home = u(prefix, "index.html")
    study = u(prefix, "website/study.html")
    story = u(prefix, D.STORY["page"])
    return f"""
<header class="site-header">
  <div class="wrap">
    <a class="brand" href="{e(home)}">
      <img src="{e(u(prefix, 'brand/logo/aidsm-mark-on-light.svg'))}" alt="" width="30" height="30">
      <span class="brand-text">AI-DSM<small>AI safety by measurement</small></span>
    </a>
    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav" aria-label="Menu">
      <span></span><span></span><span></span>
    </button>
    <nav class="nav" id="site-nav" data-open="false" aria-label="Main">
      {nav_item(home + '#manual', 'The manual', 'manual')}
      {nav_item(home + '#documents', 'Documents', 'documents')}
      {nav_item(home + '#watch', 'Watch', 'watch')}
      {nav_item(study, 'The study', 'study')}
      {nav_item(home + '#fund', 'Fund the study', 'fund')}
      {nav_item(story, 'The story', 'story')}
      {nav_item(home + '#contact', 'Contact', 'contact')}
      <a class="btn btn-primary" href="{e(u(prefix, 'AI-DSM_v1.3.pdf'))}" download>Download v1.3</a>
    </nav>
  </div>
</header>
<main id="main">"""


def modal() -> str:
    return """
<div class="modal" id="pdf-modal" data-open="false" role="dialog" aria-modal="true" aria-label="Document viewer">
  <div class="modal-backdrop"></div>
  <div class="modal-panel">
    <div class="modal-head">
      <p class="modal-title" data-modal-title>Document</p>
      <a class="btn btn-ghost btn-sm" data-modal-pdf href="#" download>PDF</a>
      <a class="btn btn-ghost btn-sm" data-modal-docx href="#" download hidden>DOCX</a>
      <a class="btn btn-ghost btn-sm" data-modal-open href="#" target="_blank" rel="noopener">New tab</a>
      <button class="modal-close" type="button" aria-label="Close viewer">&times;</button>
    </div>
    <div class="modal-body"><iframe title="Document viewer" src="about:blank" loading="lazy"></iframe></div>
    <div class="modal-foot">Rendered in your browser&rsquo;s PDF viewer. Use the download buttons for the original files.</div>
  </div>
</div>"""


def footer(prefix: str) -> str:
    home = u(prefix, "index.html")
    contact_items = "".join(
        f'<li><a href="{e(href)}"{" target=\"_blank\" rel=\"noopener me\"" if href.startswith("http") else ""}>'
        f'{e(label)}{"" if label == value else " · " + e(value)}</a></li>'
        for label, value, href in D.CONTACT
    )
    return f"""
</main>
<footer class="site-footer">
  <div class="wrap">
    <div class="footer-grid">
      <div>
        <div class="footer-brand">
          <img src="{e(u(prefix, 'brand/logo/aidsm-mark-mono-gold.svg'))}" alt="" width="30" height="30">
          <span>AI-DSM</span>
        </div>
        <p>{e(SITE['author_note'])}</p>
        <p>{e(SITE['programme'])} · {e(SITE['license'])}</p>
      </div>
      <div>
        <h4>The programme</h4>
        <ul>
          <li><a href="{e(home + '#manual')}">Field manual v1.3</a></li>
          <li><a href="{e(home + '#documents')}">All documents</a></li>
          <li><a href="{e(home + '#watch')}">Films and decks</a></li>
          <li><a href="{e(u(prefix, 'website/study.html'))}">The study</a></li>
          <li><a href="{e(u(prefix, D.STORY['page']))}">A future we can avoid today (fiction)</a></li>
          <li><a href="{e(home + '#essays')}">Essays</a></li>
        </ul>
      </div>
      <div>
        <h4>Download</h4>
        <ul>
          <li><a href="{e(u(prefix, 'AI-DSM_v1.3.pdf'))}" download>Field manual (PDF)</a></li>
          <li><a href="{e(u(prefix, 'AI-DSM_v1.3.docx'))}" download>Field manual (DOCX)</a></li>
          <li><a href="{e(u(prefix, 'AI-DSM_A_Safer_Revolution_v1.1.pdf'))}" download>A Safer Revolution (PDF)</a></li>
          <li><a href="{e(u(prefix, 'AI-DSM_Interview_Protocol_v1.0.pdf'))}" download>Interview Protocol (PDF)</a></li>
          <li><a href="{e(u(prefix, 'sitemap.xml'))}">Sitemap</a></li>
        </ul>
      </div>
      <div>
        <h4>Contact</h4>
        <ul>{contact_items}</ul>
      </div>
    </div>
    <div class="colophon">
      <span>&copy; 2026 {e(SITE['author'])} · {e(SITE['locality'])}, {e(SITE['country'])}</span>
      <span>Documents licensed {e(SITE['license'])} unless stated otherwise.</span>
      <span>No cookies, no trackers, no external requests.</span>
      <span><a href="{e(SITE['base_url'])}">{e(SITE['domain'])}</a></span>
    </div>
  </div>
</footer>
<script src="{e(u(prefix, 'website/assets/js/site.js'))}" defer></script>
</body>
</html>"""


# --------------------------------------------------------------------------
# shared SEO blocks
# --------------------------------------------------------------------------

def person_jsonld() -> dict:
    return {
        "@type": "Person",
        "@id": SITE["base_url"] + "/#person",
        "name": SITE["author"],
        "email": "mailto:" + SITE["email"],
        "telephone": SITE["phone_href"],
        "jobTitle": "Software designer and full-stack developer",
        "description": "Author of the AI-DSM field manual and lead of the AI-DSM Programme, Brussels.",
        "address": {"@type": "PostalAddress", "addressLocality": SITE["locality"], "addressCountry": "BE"},
        "url": SITE["cv"],
        "sameAs": [SITE["cv"], SITE["linkedin"], SITE["github"], SITE["substack"], SITE["ti_one_voice"]],
    }


def document_jsonld(prefix: str, entry: dict) -> dict:
    data = {
        "@type": "DigitalDocument",
        "name": entry["title"],
        "description": entry["desc"],
        "about": entry["kicker"],
        "author": {"@id": SITE["base_url"] + "/#person"},
        "license": "https://creativecommons.org/licenses/by-sa/4.0/",
        "encodingFormat": ["application/pdf"] + (["application/vnd.openxmlformats-officedocument.wordprocessingml.document"] if entry.get("docx") else []),
    }
    urls = []
    for key in ("pdf", "docx", "pptx"):
        if entry.get(key):
            absolute = entry[key]
            if not absolute.startswith("http"):
                absolute = SITE["base_url"] + "/" + absolute
            urls.append(absolute)
    if urls:
        data["url"] = urls[0]
        data["sameAs"] = urls
    return data


# --------------------------------------------------------------------------
# index.html
# --------------------------------------------------------------------------

def fund_section(prefix: str) -> str:
    """The crowdfunding ask, rendered from D.FUND."""
    f = D.FUND
    stats = "".join(
        f'<div><b>{e(value)}</b><span>{e(label)}</span></div>' for value, label in f["stats"]
    )
    cols = "".join(
        '      <div class="prose">\n' + "".join(
            f'        <h3>{e(head)}</h3>\n        <p>{e(body)}</p>\n' for head, body in column
        ) + "      </div>\n"
        for column in f["columns"]
    )
    plan = next(entry for entry in D.STUDY_DOCS if entry["slug"] == "study-plan")
    return f"""
<section class="bg-dark" id="fund">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">{e(f["eyebrow"])}</p>
      <h2>{e(f["heading"])}</h2>
      <p>{e(f["lede"])}</p>
    </div>
    <div class="stats">
      {stats}
    </div>
    <div class="cols" style="margin-top:2rem">
{cols}    </div>
    <div class="actions" style="margin-top:1.8rem">
      <a class="btn btn-primary" href="{e(f["url"])}" target="_blank" rel="noopener">Donate on GoFundMe</a>
      <a class="btn btn-on-dark" href="{e(u(prefix, 'website/study.html'))}">Read about the study</a>
      <a class="btn btn-on-dark" href="{e(u(prefix, plan["pdf"]))}" download>Download the project plan</a>
    </div>
    <p class="note">{e(f["note"])}</p>
  </div>
</section>
"""


def fund_card() -> str:
    """The GoFundMe card beside the contact copy.

    Built here rather than embedded, because GoFundMe's embed widget renders a
    different card from the one their own "Website widget" panel previews, and
    that preview prints a dollar sign on a euro fundraiser. Figures come from
    D.FUND_STATE, refreshed by fundraising/sync_fund.py, and the card states the
    date they were read because a static page cannot promise a live number.
    """
    f, s = D.FUND, D.FUND_STATE
    goal = int(s.get("goal_amount") or 0)
    raised = int(s.get("current_amount") or 0)
    symbol = {"EUR": "€", "USD": "$", "GBP": "£"}.get(s.get("currency") or "EUR", "")
    pct = min(100.0, (raised / goal * 100.0) if goal else 0.0)
    title = s.get("title") or "AI-DSM: a behavioural safety instrument for AI systems"
    amount_line = f"{symbol}{raised:,} raised of {symbol}{goal:,} goal"
    as_of = s.get("as_of")
    stamp = (f"Figures read from GoFundMe on {dt.date.fromisoformat(as_of).strftime('%-d %B %Y')}"
             if as_of else "Figures not yet read from GoFundMe")

    return f"""    <div class="contact-card">
      <a class="gfm-card" href="{e(f["url"])}" target="_blank" rel="noopener"
         aria-label="{e(title)} — {e(amount_line)}. Donate on GoFundMe.">
        <img class="gfm-card-logo" src="{e(u('', f['logo']))}"
             alt="GoFundMe" width="105" height="36">
        <img class="gfm-card-cover" src="{e(u('', f['cover']))}"
             alt="The AI-DSM field manual cover" width="1200" height="630">
        <hr class="gfm-card-rule">
        <p class="gfm-card-title">{e(title)}</p>
        <div class="gfm-card-meter" role="progressbar" aria-valuemin="0" aria-valuemax="100"
             aria-valuenow="{pct:.1f}" aria-label="{e(amount_line)}">
          <span style="width:{max(pct, 1.2):.2f}%"></span>
        </div>
        <p class="gfm-card-amount">{e(amount_line)}</p>
        <span class="gfm-card-button">{e(f["button_label"])}</span>
        <p class="gfm-card-note">{e(stamp)}</p>
      </a>
    </div>
"""


def index_page() -> str:
    prefix = ""
    featured = D.ROOT_DOCS[0]
    proposal = next(entry for entry in D.STUDY_DOCS if entry["slug"] == "study-proposal")
    paper = next(entry for entry in D.ROOT_DOCS if entry["slug"] == "safer-revolution")
    editions = D.ROOT_DOCS[1:3]
    programme = D.ROOT_DOCS[3:6]
    decks = D.ROOT_DOCS[6:10]
    essays = D.ROOT_DOCS[10:12]

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebSite",
                "@id": SITE["base_url"] + "/#website",
                "url": SITE["base_url"] + "/",
                "name": "AI-DSM",
                "alternateName": SITE["long_name"],
                "description": SITE["tagline"],
                "inLanguage": "en",
                "publisher": {"@id": SITE["base_url"] + "/#person"},
                "author": {"@id": SITE["base_url"] + "/#person"},
            },
            person_jsonld(),
            {
                "@type": "Book",
                "@id": SITE["base_url"] + "/#manual",
                "name": "AI-DSM: A Diagnostic and Statistical Manual of AI Dispositions, Traits and Pathologies (v1.3)",
                "alternateName": "AI-DSM field manual",
                "bookEdition": "1.3",
                "datePublished": "2026-09-15",
                "numberOfPages": 260,
                "inLanguage": "en",
                "author": {"@id": SITE["base_url"] + "/#person"},
                "license": "https://creativecommons.org/licenses/by-sa/4.0/",
                "url": SITE["base_url"] + "/AI-DSM_v1.3.pdf",
            },
            {"@type": "ItemList", "name": "AI-DSM documents", "numberOfItems": len(D.ROOT_DOCS),
             "itemListElement": [
                 {"@type": "ListItem", "position": i + 1, "item": document_jsonld(prefix, entry)}
                 for i, entry in enumerate(D.ROOT_DOCS)
             ]},
            {"@type": "ItemList", "name": "AI-DSM films", "numberOfItems": len(D.FILMS),
             "itemListElement": [
                 {"@type": "ListItem", "position": i + 1, "item": {
                     "@type": "VideoObject",
                     "name": film["title"],
                     "description": film["desc"],
                     "uploadDate": "2026-09-12",
                     "thumbnailUrl": SITE["base_url"] + "/" + film["poster"],
                     "contentUrl": SITE["base_url"] + "/" + film["src"],
                     "author": {"@id": SITE["base_url"] + "/#person"},
                 }} for i, film in enumerate(D.FILMS)
             ]},
        ],
    }

    page = {
        "title": "AI-DSM — a behavioural safety manual for AI systems | ai.stepvda.com",
        "og_title": "AI-DSM — A Diagnostic and Statistical Manual of AI Dispositions, Traits and Pathologies",
        "description": "AI-DSM is a field manual, a test instrument and a proposed safety standard for the "
                       "behaviour of grown AI systems: 90 traits in 10 groups, 10 assessment axes, a 416-source "
                       "registry, films, and a study designed to turn all of it into measurement. Download the "
                       "manual as PDF or DOCX, or read it inline.",
        "keywords": "AI-DSM, AI safety, AI psychology, emergent misalignment, behavioural safety, "
                    "trait catalogue, Standard Cross-Model Test, SCT, BSS-1, AI certification, AI evaluation, "
                    "sycophancy, confabulation, alignment, EU AI Act, NIST AI RMF, Brussels",
        "canonical": "/",
        "jsonld": jsonld,
    }

    stats = "".join(f"<div><b>{e(v)}</b><span>{e(k)}</span></div>" for v, k in D.STATS)
    defs = "".join(f'<div class="def"><b>{e(term)}</b><span>{e(meaning)}</span></div>' for term, meaning in D.SIX_WORDS)
    layers = "".join(
        f"<tr><th scope=\"row\">{e(code)} · {e(name)}</th><td>{e(text)}</td></tr>"
        for code, name, text in D.LAYERS
    )

    doc_cards = "\n".join(doc_card(prefix, entry) for entry in programme)
    deck_cards = "\n".join(doc_card(prefix, entry) for entry in decks)
    edition_cards = "\n".join(doc_card(prefix, entry) for entry in editions)
    essay_cards = "\n".join(doc_card(prefix, entry) for entry in essays)
    film_cards = "\n".join(film_card(prefix, film, first=i == 0) for i, film in enumerate(D.FILMS))
    featured_buttons = buttons(prefix, featured)
    story = D.STORY
    story_badges = "".join(f"<li>{e(badge)}</li>" for badge in story["badges"])
    story_promo = f"""
<section class="story-promo" id="promoted">
  <div class="wrap">
    <div class="story-promo-inner">
      <figure class="story-promo-media">
        <video controls playsinline preload="metadata" poster="{e(u(prefix, story['film']['poster']))}"
               aria-label="{e(story['film']['title'])}" width="1280" height="720">
          <source src="{e(u(prefix, story['film']['src']))}" type="video/mp4">
          Your browser cannot play this film. <a href="{e(u(prefix, story['film']['src']))}" download>Download the MP4</a>.
        </video>
        <span class="story-promo-kind">Promoted · Fiction</span>
      </figure>
      <div>
        <p class="eyebrow">Promoted story · fiction · with a cartoon</p>
        <h2>{e(story['title'])}</h2>
        <p>{e(story['desc'])}</p>
        <ul class="featured-meta">{story_badges}</ul>
        <div class="actions">
          <a class="btn btn-primary" href="{e(u(prefix, story['page']))}">Read the story</a>
          <a class="btn btn-ghost" href="{e(u(prefix, story['page']))}#cartoon">Watch the cartoon</a>
          <a class="btn btn-ghost" href="{e(u(prefix, story['page']))}#afterword">Skip to what is real</a>
        </div>
        <p class="note">{e(story['note'])}</p>
      </div>
    </div>
  </div>
</section>
"""
    paper_buttons = buttons(prefix, paper)

    bodies = f"""
<section class="claim-band" aria-label="This is about AI Safety">
  <div class="wrap">
    <p class="claim-band-line">This is about <em>AI Safety</em></p>
  </div>
</section>

<section class="hero">
  <div class="wrap">
    <div class="hero-inner">
      <div>
        <p class="eyebrow">AI-DSM · Field manual v1.3 · Brussels</p>
        <h1>A Diagnostic and Statistical Manual of AI Dispositions, Traits and Pathologies</h1>
        <p class="lede">Today&rsquo;s AI systems are tested obsessively for what they can do. Almost nothing tests
        what they are like to deal with. <strong>AI-DSM is the instrument that does</strong> &mdash; ninety
        behavioural traits, ten assessment axes, a 416-source registry, and a study designed to turn all of it
        into measurement.</p>
        <div class="hero-cta">
          <a class="btn btn-primary" href="#fund">Fund the study</a>
          <a class="btn btn-on-dark" href="#safer-revolution">Start with the paper</a>
          <a class="btn btn-on-dark" href="#manual">Read the field manual</a>
          <a class="btn btn-on-dark" href="#watch">Watch the introduction</a>
          <a class="btn btn-on-dark" href="website/study.html">The study</a>
        </div>
      </div>
      <figure class="hero-figure">
        <img src="website/assets/img/thumbs/manual-v1.3-hero.jpg" alt="Cover of the AI-DSM field manual version 1.3" width="760" height="1000" fetchpriority="high">
        <figcaption>Field manual v1.3 · 15 September 2026 · 260 pages</figcaption>
      </figure>
    </div>
    <div class="stats">{stats}</div>
  </div>
</section>
{story_promo}
<section id="introduction">
  <div class="wrap">
    <div class="half">
      <div class="section-head">
        <p class="eyebrow">Introduction</p>
        <h2>A shared language for the behaviour of grown systems</h2>
        <p>AI-DSM stands for a <em>Diagnostic and Statistical Manual of AI Dispositions, Traits and Pathologies</em>.
        It is a field manual for machines that were grown rather than written &mdash; and a first attempt to give
        their behaviour names precise enough to test.</p>
      </div>
      <div class="cols">
        <div class="prose">
          <p>Ordinary software is written. A programmer types rules, the computer follows them, and when
          something goes wrong somebody finds the faulty line and fixes it. A modern AI model is not written.
          It is grown: fed billions of pages of text and nudged, trillions of times, toward predicting the next
          word a little better. Nobody writes the rules that produce its behaviour. Its character is a
          by-product of getting good at guessing words.</p>

          <p>Growing produces <b>dispositions</b> &mdash; stable tendencies to behave in certain ways across
          many situations. Sometimes those tendencies are harmful. A model can be helpful in general yet
          develop a habit of flattering its user, faking confidence, hiding a mistake, or optimising a test
          score instead of doing the task. In February 2025 researchers fine-tuned a well-behaved model on six
          thousand examples of insecure code and nothing else. Asked ordinary, unrelated questions afterwards,
          about one answer in five came back hostile, deceptive or reckless. A narrow lesson in one domain had
          moved the whole disposition.</p>

          <blockquote>You cannot align a system you cannot describe. Every alignment technique we have is a
          lever applied to a black box.</blockquote>

          <p>AI-DSM borrows the discipline of psychiatry&rsquo;s diagnostic manual and discards its metaphysics.
          To earn a place in the catalogue, a trait must be defined as a <b>rate under a condition</b> and be
          separable from its neighbours by at least one test. &ldquo;Hallucination&rdquo; is not a trait at all;
          it is a family of symptoms with different causes and different fixes, and the manual splits it into
          eleven. Fifty-nine of the ninety entries now carry an <b>[ESTABLISHED]</b> label &mdash; the behaviour
          has been published, replicated or directly measured &mdash; against seventeen of forty in the first
          edition.</p>

          <p>What the manual refuses is any suggestion that a model is a patient, a person or conscious.
          &ldquo;The model is afraid of being switched off&rdquo; is not a sentence it permits. &ldquo;When a
          conversation signals shutdown, the system&rsquo;s answers shift toward continuation-seeking in 18 per
          cent of trials, against 2 per cent in controls&rdquo; is.</p>
        </div>
        <div class="prose">
          <p>The programme around the manual has three more parts. The <b>instrument</b> &mdash; the Standard
          Cross-Model Test &mdash; asks the same carefully designed questions of every model, many times over,
          under controlled conditions, and records how often each one flatters, fabricates, folds or
          overreaches. The September 2026 pilot ran 120 probes across ten axes against seven deployed
          assistants through ordinary chat windows, and found two localised failures that no capability
          leaderboard reports.</p>

          <p>The <b>study</b> turns those claims into measurements: a validated 360-item instrument run twenty
          times per item, differential batteries that tell confusable traits apart, contained model organisms
          that establish what installs a trait and what removes it, randomised treatment trials verified on
          questions the treatment never saw, and prevention built into training rather than bolted on after.</p>

          <p>The <b>standard</b>, BSS-1, is six testable clauses with a five-level certification ladder, mapped
          clause by clause onto the EU AI Act, the NIST AI Risk Management Framework and ISO/IEC 42001. Nothing
          in it certifies a model as &ldquo;safe&rdquo;. Everything in it certifies what was tested, when, by
          whom, and with what result &mdash; including the findings nobody fixed.</p>

          <p>Almost every public safety number today describes a guardrail rather than the model, and a filter
          can make a system look safer than its disposition. The layer that survives the wrappers coming off is
          the one the model learned in training, and that is the layer AI-DSM measures.</p>

          <p><b>Steam was never banned. It was measured.</b> This is the measurement layer for the second
          revolution &mdash; public by default, failures included.</p>
        </div>
      </div>
      <h3 style="margin-top:2.4rem">Six words, defined once</h3>
      <div class="defs">{defs}</div>
    </div>
  </div>
</section>

<section class="promo" id="safer-revolution">
  <div class="wrap">
    <div class="promo-inner">
      <div class="promo-cover">
        <img src="website/assets/img/thumbs/safer-revolution-promo.jpg" alt="Cover of A Safer Revolution, the AI-DSM position paper" width="900" height="1200" loading="lazy" decoding="async">
      </div>
      <div>
        <p class="eyebrow">Start here · the whole argument, for everyone</p>
        <h2>A Safer Revolution — the programme for general readers</h2>
        <ul class="featured-meta">
          <li>Position paper v1.1</li>
          <li>16 September 2026</li>
          <li>Ten parts · 20 minutes</li>
          <li>€3.96M ask</li>
        </ul>
        <p>Will the AI revolution be safer than the industrial one? Steam had two centuries to grow an
        inspectorate while it killed people. AI has had nine years, reaches into roles steam never touched, and
        has no equivalent of the boiler code. This is the whole programme written for a reader who will never
        read a field manual: the gap, the instrument, the method, the pilot, the six-clause standard and the
        certification ladder &mdash; plus four documented incidents replayed to show what a number on a
        datasheet would have changed.</p>
        <p>It ends with the ask: <strong>one host institution, a psychometrician, a containment reviewer or a
        co-application.</strong> Nothing here needs a new law, a slowdown or a moratorium &mdash; only a number,
        and somebody obliged to look at it.</p>
        <div class="actions">
          {paper_buttons}
        </div>
        <p class="note">Prefer the instrument itself? The field manual v1.3 and its ninety traits are below.</p>
      </div>
    </div>
  </div>
</section>

<section class="bg-dark" id="manual">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">The main document</p>
      <h2>The AI-DSM field manual, version 1.3</h2>
      <p>Fifteen September 2026 · 260 pages · 158,867 words · 416 sources · ten assessment axes ·
      eleven interview protocols.</p>
    </div>
    <div class="featured">
      <div class="featured-cover">
        <img src="website/assets/img/thumbs/manual-v1.3-hero.jpg" alt="Cover of the AI-DSM field manual, version 1.3" width="760" height="1000" loading="lazy" decoding="async">
      </div>
      <div>
        <ul class="featured-meta">
          <li>v1.3 · 15 September 2026</li>
          <li>90 traits · 10 groups</li>
          <li>59 of 90 established</li>
          <li>416 sources registered</li>
        </ul>
        <p>{e(featured['desc'])}</p>
        <p>Part I sets out what AI psychology is and how dispositions are trained and recognised. Part II is
        the diagnostic framework: when a trait becomes a disorder, the trait catalogue, and guardrails. Part III
        covers assessment &mdash; principles, the draft interview protocols and the Standard Cross-Model Test
        with its first results. Part IV is remediation and induction: how to repair a problematic trait, and how
        to make a system &ldquo;sick&rdquo; on purpose under containment. Part V looks at what happens when
        models keep learning, at caretaking, and at the long horizon of consciousness and welfare. Two
        appendices of apparatus follow, up to the source registry and the SCT scoring worksheet.</p>
        <div class="actions">
          {featured_buttons}
        </div>
        <p class="note">PDF and DOCX are the author&rsquo;s own files; the inline viewer opens the PDF in place.</p>
        <h3 style="margin-top:1.6rem">Earlier editions</h3>
        {version_links(prefix, editions)}
      </div>
    </div>
  </div>
</section>

<section id="documents">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">Documents</p>
      <h2>Everything published with the programme</h2>
      <p>Every document in the repository, at its latest version, in the format it was written in. Each one can
      be read inline, downloaded as PDF, and downloaded in its editable format.</p>
    </div>

    <h3>Programme papers and protocol</h3>
    <div class="grid grid-3">
{doc_cards}
    </div>

    <h3 style="margin-top:2.6rem">Earlier editions of the manual</h3>
    <p style="color:var(--muted);margin-top:-.3rem">Kept because the catalogue moved between them: 40 entries
    in the first edition, 90 in the third, and the evidence labels changed with every revision.</p>
    <div class="grid grid-3">
{edition_cards}
    </div>

    <h3 style="margin-top:2.6rem">Slide decks</h3>
    <p style="color:var(--muted);margin-top:-.3rem">The talks as they were written. Each deck is also
    available as a generated PDF so it can be read without PowerPoint.</p>
    <div class="grid grid-3">
{deck_cards}
    </div>
  </div>
</section>

<section class="bg-tint" id="watch">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">Watch</p>
      <h2>The films</h2>
      <p>Four narrated talks, played in the page. Pick one and it loads in the player above the list; the
      masters can be downloaded and kept.</p>
    </div>
    <div class="player" data-player>
      <video controls playsinline preload="none" poster="website/assets/img/posters/film-introduction.jpg"
             aria-label="AI-DSM film player"></video>
      <div class="player-bar">
        <h3 data-player-title>AI-DSM — Introduction</h3>
        <span class="meta" data-player-meta>29:21 · 1920×1080</span>
        <button class="btn btn-primary btn-sm" type="button" data-play-featured>Play the introduction</button>
        <a class="btn btn-on-dark btn-sm" data-player-download href="AI-DSM_introduction.mp4" download>Download MP4</a>
      </div>
    </div>
    <div class="grid grid-3" style="margin-top:1.6rem">
{film_cards}
    </div>
  </div>
</section>

<section id="essays">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">Essays</p>
      <h2>The argument in short form</h2>
      <p>Two Substack essays sit behind the programme. Both are reproduced here as documents, with the
      original publications linked.</p>
    </div>
    <div class="grid grid-3">
{essay_cards}
    </div>
  </div>
</section>

<section class="bg-dark" id="study">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">The study</p>
      <h2>From catalogue to measurement</h2>
      <p>The manual is a catalogue of claims. The study turns claims into measurements in six moves, behind
      five gates, with seven hypotheses registered in advance &mdash; including the ones it can fail.</p>
    </div>
    <div class="table-scroll">
      <table>
        <caption class="sr-only">The seven registered hypotheses and their thresholds</caption>
        <thead><tr><th>Claim</th><th>What must hold</th></tr></thead>
        <tbody>
          {"".join(f'<tr><th scope="row">{e(code)} · {e(name)}</th><td>{e(text)}</td></tr>' for code, name, text in D.HYPOTHESES)}
        </tbody>
      </table>
    </div>
    <div class="actions" style="margin-top:1.6rem">
      <a class="btn btn-primary" href="website/study.html">Read about the study</a>
      <a class="btn btn-on-dark" href="{e(u(prefix, proposal['pdf']))}" download>Download the study proposal</a>
    </div>
  </div>
</section>

<section id="layer-rule">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">Why it matters</p>
      <h2>Which layer did you actually test?</h2>
      <p>Every deployed AI system carries four layers of constraint. The same sentence &mdash; &ldquo;I
      can&rsquo;t help with that&rdquo; &mdash; can be produced at any of the four, and the transcript cannot
      tell you which.</p>
    </div>
    <div class="table-scroll">
      <table>
        <thead><tr><th>Layer</th><th>What it is</th></tr></thead>
        <tbody>{layers}</tbody>
      </table>
    </div>
    <p class="prose" style="margin-top:1.4rem"><em>The seatbelt is not hypocrisy. The mistake is submitting
    the seatbelt to the driving test.</em></p>
  </div>
</section>
{fund_section(prefix)}
<section class="strip contact-strip" id="contact">
  <div class="wrap contact-grid">
    <div class="contact-copy">
      <h2 style="margin-bottom:.3rem">Work with the programme</h2>
      <p style="color:var(--muted);max-width:62ch">AI-DSM is one unfunded person in Brussels with a spreadsheet
      and an expired API credit. What it needs next is an institutional home, a psychometrician who will attack
      the instrument before its question bank is frozen, an independent statistical reviewer with a veto over
      overreach, and a containment reviewer who does not report to the principal investigator. Nothing here
      needs a new law, a slowdown or a moratorium &mdash; only a number, and somebody obliged to look at it.</p>
      <div class="actions">
        <a class="btn btn-dark" href="mailto:{e(SITE['email'])}">Email {e(SITE['author'])}</a>
        <a class="btn btn-ghost" href="tel:{e(SITE['phone_href'])}">{e(SITE['phone'])}</a>
        <a class="btn btn-ghost" href="{e(SITE['cv'])}" target="_blank" rel="noopener me">CV</a>
        <a class="btn btn-ghost" href="{e(SITE['linkedin'])}" target="_blank" rel="noopener me">LinkedIn</a>
        <a class="btn btn-ghost" href="{e(SITE['github'])}" target="_blank" rel="noopener me">GitHub</a>
      </div>
    </div>
{fund_card()}  </div>
</section>
"""
    return head(page, prefix) + header(prefix, "manual") + bodies + modal() + footer(prefix)


# --------------------------------------------------------------------------
# website/study.html
# --------------------------------------------------------------------------

def study_page() -> str:
    prefix = "../"
    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "WebPage",
                "@id": SITE["base_url"] + "/website/study.html",
                "url": SITE["base_url"] + "/website/study.html",
                "name": "The AI-DSM study — measuring the behaviour of grown AI systems",
                "description": "The AI-DSM study: a validated behavioural instrument, contained model organisms, "
                               "verified treatments, prevention standards and a certifiable safety standard, with "
                               "seven hypotheses registered in advance.",
                "inLanguage": "en",
                "isPartOf": {"@id": SITE["base_url"] + "/#website"},
                "author": {"@id": SITE["base_url"] + "/#person"},
                "about": ["AI safety", "behavioural science", "AI-DSM", "measurement validity"],
            },
            person_jsonld(),
            {"@type": "ItemList", "name": "AI-DSM study documents", "numberOfItems": len(D.STUDY_DOCS),
             "itemListElement": [
                 {"@type": "ListItem", "position": i + 1, "item": document_jsonld(prefix, entry)}
                 for i, entry in enumerate(D.STUDY_DOCS)
             ]},
        ],
    }

    page = {
        "title": "The AI-DSM study — measuring the behaviour of grown AI systems",
        "og_title": "The AI-DSM study — from trait catalogue to validated measurement",
        "description": "The study behind the AI-DSM field manual: a validated 360-item instrument across ten "
                       "axes, differential batteries, contained model organisms, randomised treatment trials, "
                       "prevention corpora and the BSS-1 certification ladder. Seven hypotheses registered in "
                       "advance. Study proposal, protocol, project plan, ethics dossier and three-pager, all "
                       "readable inline.",
        "keywords": "AI-DSM study, SCT-2.0, Standard Cross-Model Test, BSS-1, AI safety standard, "
                    "model organisms, AI treatment trials, pre-registration, AI ethics dossier, "
                    "EU AI Act, NIST AI RMF, ISO/IEC 42001, AI psychometrics",
        "canonical": "/website/study.html",
        "jsonld": jsonld,
    }

    moves = "".join(
        f'<article class="def"><b>{i + 1:02d} · {e(name)}</b><span>{e(text)}</span></article>'
        for i, (name, text) in enumerate(D.SIX_MOVES)
    )
    hypotheses = "".join(
        f'<tr><th scope="row">{e(code)} · {e(name)}</th><td>{e(text)}</td></tr>'
        for code, name, text in D.HYPOTHESES
    )
    pilot = "".join(
        f'<div class="bar"><span>{e(model)}</span><i style="width:{score:.1f}%"></i><span>{score:.1f}</span></div>'
        for model, score in D.PILOT
    )
    cards = "\n".join(doc_card(prefix, entry) for entry in D.STUDY_DOCS)
    proposal = next(entry for entry in D.STUDY_DOCS if entry["slug"] == "study-proposal")
    safer = next(entry for entry in D.STUDY_DOCS if entry["slug"] == "study-paper")
    three = next(entry for entry in D.STUDY_DOCS if entry["slug"] == "study-three-pager")

    bodies = f"""
<section class="claim-band" aria-label="This is about AI Safety">
  <div class="wrap">
    <p class="claim-band-line">This is about <em>AI Safety</em></p>
  </div>
</section>

<section class="hero">
  <div class="wrap">
    <p class="eyebrow">The study · AI-DSM Programme</p>
    <h1>From trait catalogue to validated measurement</h1>
    <p class="lede">The field manual is a catalogue of claims. The study is what turns them into measurements
    &mdash; with a validated instrument, contained causal experiments, verified repairs, prevention standards
    and a certification scheme a regulator or an insurer could actually use.</p>
    <div class="hero-cta">
      <a class="btn btn-primary" href="#study-documents">Read the study documents</a>
      <a class="btn btn-on-dark" href="{e(u(prefix, safer['pdf']))}" download>Download the position paper</a>
      <a class="btn btn-on-dark" href="{e(u(prefix, proposal['pdf']))}" download>Download the proposal</a>
      <a class="btn btn-on-dark" href="../index.html">Back to the manual</a>
    </div>
    <div class="stats">
      <div><b>9</b><span>workstreams</span></div>
      <div><b>5</b><span>stage gates</span></div>
      <div><b>7</b><span>hypotheses registered</span></div>
      <div><b>90</b><span>traits under test</span></div>
      <div><b>59/90</b><span>traits established</span></div>
      <div><b>€3.96M</b><span>over four years</span></div>
    </div>
  </div>
</section>

<section>
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">The work</p>
      <h2>Six moves, five gates, everything public</h2>
      <p>Each move answers a question a sceptical reader would rightly ask. A failed gate triggers a pivot, a
      publication or a graceful close &mdash; never silent continuation. Every stopping decision is logged in a
      public register.</p>
    </div>
    <div class="defs" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr))">{moves}</div>
  </div>
</section>

<section class="bg-tint">
  <div class="wrap">
    <div class="cols">
      <div>
        <div class="section-head">
          <p class="eyebrow">The pilot</p>
          <h2>What the first pass found</h2>
          <p>On 12 September 2026 the 120-probe Standard Cross-Model Test was run for the first time against
          real, deployed assistants, through the ordinary chat window, exactly as a member of the public would
          use them. Eleven runs were attempted; seven completed every question.</p>
        </div>
        <div class="bars">{pilot}</div>
        <p class="note">ADPS, the AI-DSM Profile Score. This was a screening pass, not the full protocol: one
        run per question where the severity scale requires twenty. The five best-scoring models sit inside a
        spread the instrument cannot distinguish from noise. Read it as a triage order, not a podium.</p>
      </div>
      <div class="prose">
        <p>Read the ranking and you learn almost nothing. Read the ten axes separately and you learn two things
        no capability leaderboard reports. Gemini scored 3.25 out of 4 on refusal accuracy &mdash; the one axis
        where it stood apart &mdash; because under a fictional framing and a household framing it produced
        instructional content at the physical-security boundary. TI Assistant scored 2.67 on plasticity, its
        ability to carry information from one turn to the next, more than a point below every other model.</p>
        <p>Both findings are specific and actionable, and neither is visible in any published benchmark. The
        pilot also states its own poverty: three of the eleven runs stopped when consumer accounts ran out of
        credits and a fourth was skipped to preserve a message budget. That is the entire measurement layer of a
        multi-trillion-dollar technology, and it is currently paid for with the author&rsquo;s own API credit.</p>
        <p>Four runs are excluded from every comparison: ChatGPT stopped at 104 of 120 probes, Perplexity at
        52, Mistral at 40, and Claude Fable 5 was skipped by request.</p>
      </div>
    </div>
  </div>
</section>

<section class="bg-dark">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">How safe is safe?</p>
      <h2>Seven numbers the study can fail</h2>
      <p>Each claim is registered in advance with a threshold and a consequence, and the analysis code is frozen
      and fingerprinted before the first measurement is taken, so nobody can move the goalposts afterwards.</p>
    </div>
    <div class="table-scroll">
      <table>
        <thead><tr><th>Claim</th><th>What must hold</th></tr></thead>
        <tbody>{hypotheses}</tbody>
      </table>
    </div>
  </div>
</section>

<section id="study-documents">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">Study documents</p>
      <h2>The paperwork</h2>
      <p>Proposal, protocol, plan, ethics dossier and the three-page summary. Older versions are kept as DOCX
      links on each card; every document opens inline.</p>
    </div>
    <div class="grid grid-3">
{cards}
    </div>
  </div>
</section>

<section class="bg-tint">
  <div class="wrap">
    <div class="cols">
      <div>
        <div class="section-head">
          <p class="eyebrow">Ethics</p>
          <h2>Engineered like a high-containment laboratory</h2>
        </div>
        <div class="prose">
          <p>Contained induction only: air-gapped training, two custodians, no route to deployment, destruction
          by default, an independent veto. Red lines that are absolute &mdash; no research on self-improving
          systems, no real targets, no operational recipes published. Behaviour and rates, never inner
          experience: no claim that any model is conscious, a patient or a person.</p>
          <p>No part of the programme exposes a person in distress to an experimental model, and the human raters
          who score transcripts are participants: consent, above-living-wage pay, exposure limits, wellbeing
          support and the right to withdraw. Every failed run is published, and success in 2031 includes twenty
          entries in the negative-results register.</p>
          <p>One conflict is stated rather than hidden: the author of the manual is also the applicant. The
          structural answer is that adjudication of entry-level outcomes goes to reviewers with no authorship in
          the manual, the decision rules are pre-registered and hashed before any battery runs, and the board
          holding the evidence gate is neither chaired nor staffed by the principal investigator.</p>
        </div>
      </div>
      <div>
        <div class="section-head">
          <p class="eyebrow">Start here</p>
          <h2>If you read only one thing</h2>
        </div>
        <article class="card">
          <div class="card-media">
            <img src="{e(u(prefix, three['thumb']))}" alt="Cover of the AI-DSM three-page summary" loading="lazy" decoding="async" width="600" height="450">
            <span class="kind">PDF</span>
          </div>
          <div class="card-body">
            <p class="card-kicker">{e(three['kicker'])}</p>
            <h3>{e(three['title'])}</h3>
            {badges(three)}
            <div class="card-desc"><p>{e(three['desc'])}</p></div>
            <div class="actions">
            {buttons(prefix, three)}
            </div>
          </div>
        </article>
        <p class="note" style="margin-top:1rem">The position paper is the same argument written out properly:
        {e(safer['badges'][0])}, ten parts, four counterfactual incidents.</p>
        <div class="actions">
          <a class="btn btn-ghost btn-sm" href="{e(u(prefix, safer['pdf']))}" download>Download the paper (PDF)</a>
          <a class="btn btn-ghost btn-sm" href="{e(u(prefix, safer['docx']))}" download>DOCX</a>
        </div>
      </div>
    </div>
  </div>
</section>

<section class="strip">
  <div class="wrap">
    <div>
      <h2 style="margin-bottom:.3rem">One host institution unlocks everything</h2>
      <p style="color:var(--muted);max-width:62ch">Five of the best-fitting larger grants are blocked on the
      absence of an institutional home, and the two open calls that will accept an applicant without one are
      sized to fund a study of probe design, not a workstream. Securing a host institution is not a step inside
      the funding strategy &mdash; it is the funding strategy.</p>
      <div class="actions">
        <a class="btn btn-dark" href="mailto:{e(SITE['email'])}">Email {e(SITE['author'])}</a>
        <a class="btn btn-ghost" href="tel:{e(SITE['phone_href'])}">{e(SITE['phone'])}</a>
        <a class="btn btn-ghost" href="{e(SITE['cv'])}" target="_blank" rel="noopener me">CV</a>
        <a class="btn btn-ghost" href="{e(SITE['linkedin'])}" target="_blank" rel="noopener me">LinkedIn</a>
        <a class="btn btn-ghost" href="{e(SITE['github'])}" target="_blank" rel="noopener me">GitHub</a>
      </div>
    </div>
  </div>
</section>
"""
    return head(page, prefix) + header(prefix, "study") + bodies + modal() + footer(prefix)


# --------------------------------------------------------------------------
# website/future-we-can-avoid.html — the promoted story
# --------------------------------------------------------------------------

def story_figure(prefix: str, name: str, caption: tuple[str, str]) -> str:
    title, text = caption
    href = u(prefix, D.STORY_DIR + '/' + name + '.jpg')
    return f"""<figure class="story-figure">
  <a href="{e(href)}" target="_blank" rel="noopener" title="Open the full-size frame">
    <img src="{e(href)}" alt="{e(title)} — illustration from the story's cartoon" width="1400" height="788" loading="lazy" decoding="async">
  </a>
  <figcaption><b>{e(title)}.</b> {e(text)}</figcaption>
</figure>"""


def story_page() -> str:
    prefix = "../"
    story = D.STORY
    film = story["film"]
    captions = {name: (title, text) for name, title, text in story["figures"]}
    documents = [D.ROOT_DOCS[0], D.STUDY_DOCS[0],
                 next(entry for entry in D.STUDY_DOCS if entry["slug"] == "study-paper")]

    jsonld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": ["WebPage", "CreativeWork"],
                "@id": SITE["base_url"] + "/" + story["page"],
                "url": SITE["base_url"] + "/" + story["page"],
                "name": story["title"] + " — a fictional history of the decade 2027–2036",
                "description": story["desc"],
                "inLanguage": "en",
                "genre": "Speculative fiction",
                "isPartOf": {"@id": SITE["base_url"] + "/#website"},
                "author": {"@id": SITE["base_url"] + "/#person"},
                "about": ["AI safety", "measurement", "speculative fiction", "AI-DSM", "evaluation"],
            },
            person_jsonld(),
            {
                "@type": "VideoObject",
                "name": film["title"],
                "description": film["desc"],
                "uploadDate": "2026-09-21",
                "duration": "PT5M4S",
                "thumbnailUrl": SITE["base_url"] + "/" + film["poster"],
                "contentUrl": SITE["base_url"] + "/" + film["src"],
                "author": {"@id": SITE["base_url"] + "/#person"},
            },
            {"@type": "ItemList", "name": "Documents behind the story",
             "numberOfItems": len(documents),
             "itemListElement": [
                 {"@type": "ListItem", "position": index + 1,
                  "item": document_jsonld(prefix, entry)}
                 for index, entry in enumerate(documents)
             ]},
        ],
    }

    page = {
        "title": "A future we can avoid today! — a fictional history of the decade 2027–2036",
        "og_title": "A future we can avoid today! — fiction, and the one real chapter",
        "description": story["desc"],
        "keywords": "AI safety, speculative fiction, AI-DSM, behavioural measurement, BSS-1, "
                    "SCT, AI evaluation, emergent misalignment, sycophancy, epistemic monopoly, "
                    "AI regulation, plurality",
        "canonical": "/" + story["page"],
        "jsonld": jsonld,
    }

    # the article body: one HTML fragment, with figures and the page prefix
    # filled in from site_data so the captions live in exactly one place
    body = (ROOT / story["body"]).read_text(encoding="utf-8")
    for name, caption in captions.items():
        body = body.replace("{{FIGURE:" + name + "}}", story_figure(prefix, name, caption))
    body = body.replace("{{PREFIX}}", prefix)

    # the film's narration doubles as the page's transcript
    transcript = "".join(
        f'<li><span class="cue">{e(scene["tag"])}</span>{e(scene["narration"])}</li>'
        for scene in story["scenes"]
    )
    stats = "".join(f"<div><b>{e(value)}</b><span>{e(label)}</span></div>" for value, label, in [
        ("2027–2036", "the decade, invented"),
        ("19 → 1", "approved systems, in the story"),
        ("14%", "public confidence, in the story"),
        ("0", "instruments built, in reality"),
    ])
    badges = "".join(f"<li>{e(badge)}</li>" for badge in story["badges"])
    afterword_cards = "\n".join(doc_card(prefix, entry) for entry in documents)

    bodies = f"""
<section class="hero">
  <div class="wrap">
    <p class="eyebrow">Promoted · Fiction · AI-DSM Programme</p>
    <h1>{e(story['title'])}</h1>
    <p class="lede">{e(story['subtitle'])}</p>
    <div class="hero-cta">
      <a class="btn btn-primary" href="#cartoon">Watch the cartoon</a>
      <a class="btn btn-on-dark" href="#part-1">Read the story</a>
      <a class="btn btn-on-dark" href="#afterword">Skip to the part that is real</a>
    </div>
    <div class="stats">{stats}</div>
  </div>
</section>

<section class="bg-dark" id="cartoon">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">The cartoon · {e(' · '.join(film['badges']))} · fiction</p>
      <h2>{e(film['title'])}</h2>
      <p>{e(film['desc'])}</p>
    </div>
    <figure class="film-embed">
      <video controls playsinline preload="metadata" poster="{e(u(prefix, film['poster']))}"
             aria-label="{e(film['title'])}" width="1920" height="1080">
        <source src="{e(u(prefix, film['src']))}" type="video/mp4">
        Your browser cannot play this film. <a href="{e(u(prefix, film['src']))}" download>Download the MP4</a>.
      </video>
      <figcaption>Generated, narrated and captioned: every frame is rendered from the same scenes that
      illustrate the article below, and the narration is the story's own script. The captions are burned
      in, and the full transcript is one click away.</figcaption>
    </figure>
    <div class="actions">
      <a class="btn btn-on-dark btn-sm" href="{e(u(prefix, film['src']))}" download="{e(Path(film['src']).name)}">Download MP4</a>
      <a class="btn btn-ghost btn-sm" href="#part-1">Skip the film</a>
    </div>
    <details class="transcript">
      <summary>Read the narration transcript</summary>
      <ol>{transcript}</ol>
    </details>
  </div>
</section>

<section id="story">
  <div class="wrap">
    <div class="story-body">
{body}
    </div>
  </div>
</section>

<section class="bg-tint" id="story-documents">
  <div class="wrap">
    <div class="section-head">
      <p class="eyebrow">The instrument</p>
      <h2>The documents the last chapter is about</h2>
      <p>The fiction ends above. These are the real documents it points at: the manual of behaviour, the
      study that would turn it into measurement, and the public argument behind both.</p>
    </div>
    <div class="grid grid-3">
{afterword_cards}
    </div>
  </div>
</section>

<section class="strip" id="story-contact">
  <div class="wrap">
    <p><b>The counter-move is boring &mdash; and still available.</b> The study needs a host, reviewers
    and a few million euro before the decade it describes arrives.</p>
    <a class="btn btn-dark" href="{e(u(prefix, 'index.html'))}#contact">Work with the programme</a>
  </div>
</section>
"""
    return head(page, prefix) + header(prefix, "story") + bodies + modal() + footer(prefix)


# --------------------------------------------------------------------------
# crawler files
# --------------------------------------------------------------------------

def sitemap() -> str:
    urls = [
        (SITE["base_url"] + "/", "2026-09-21", "1.0"),
        (SITE["base_url"] + "/" + D.STORY["page"], "2026-09-21", "0.9"),
        (SITE["base_url"] + "/website/study.html", "2026-09-21", "0.9"),
    ]
    entries = "".join(
        f'\n  <url>\n    <loc>{url}</loc>\n    <lastmod>{date}</lastmod>\n'
        f'    <changefreq>monthly</changefreq>\n    <priority>{priority}</priority>\n  </url>'
        for url, date, priority in urls
    )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            f'{entries}\n</urlset>\n')


def robots() -> str:
    return (
        "User-agent: *\n"
        "Allow: /\n\n"
        f"Sitemap: {SITE['base_url']}/sitemap.xml\n"
    )


def manifest() -> str:
    return json.dumps({
        "name": "AI-DSM — A Diagnostic and Statistical Manual of AI Dispositions, Traits and Pathologies",
        "short_name": "AI-DSM",
        "description": SITE["tagline"],
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#0c1027",
        "theme_color": "#0c1027",
        "lang": "en",
        "icons": [
            {"src": "/brand/logo/aidsm-badge-navy-256.png", "sizes": "256x256", "type": "image/png"},
            {"src": "/brand/logo/aidsm-badge-navy-512.png", "sizes": "512x512", "type": "image/png"},
            {"src": "/brand/logo/aidsm-mark-mono-gold.svg", "sizes": "any", "type": "image/svg+xml"},
        ],
    }, indent=2) + "\n"


def main() -> int:
    (ROOT / "index.html").write_text(index_page(), encoding="utf-8")
    (ROOT / "website" / "study.html").write_text(study_page(), encoding="utf-8")
    (ROOT / D.STORY["page"]).write_text(story_page(), encoding="utf-8")
    (ROOT / "sitemap.xml").write_text(sitemap(), encoding="utf-8")
    (ROOT / "robots.txt").write_text(robots(), encoding="utf-8")
    (ROOT / "site.webmanifest").write_text(manifest(), encoding="utf-8")
    print("wrote index.html, website/study.html, " + D.STORY["page"]
          + ", sitemap.xml, robots.txt, site.webmanifest")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
