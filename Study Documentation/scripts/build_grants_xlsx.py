#!/usr/bin/env python3
"""build_grants_xlsx.py — the Grant Outreach workbook, v1.1.

Sheets: README · Master list · By work package · By geography · Calendar ·
Next actions · Verification log.

Every URL is hyperlinked and carries its verification result from
verify_urls.py, plus a curated link classification (live / moved / dead /
blocked) from grants_data.LINK_NOTES for the cases an HTTP status alone does
not explain.
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

import xlsxwriter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grants_data

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
OUT = os.path.normpath(os.path.join(HERE, "..", "AI-DSM_Grant_Outreach_v1.1.xlsx"))

INK = "#241A4A"
ACCENT = "#C9A6F5"
ACCENT2 = "#7CD0B8"
LIGHT2 = "#F7F5FC"
GREEN = "#2E8B6C"
RED = "#B03A4A"
AMBER = "#B08A2E"
SLATE = "#5D5480"

_FCACHE: dict = {}


# --------------------------------------------------------------------- formats
def _mk(wb, key, **props):
    if key not in _FCACHE:
        _FCACHE[key] = wb.add_format({"font_name": "Calibri", **props})
    return _FCACHE[key]


def f_title(wb):
    return _mk(wb, "title", font_size=18, bold=True, font_color=INK)


def f_sub(wb):
    return _mk(wb, "sub", font_size=10, font_color=SLATE, italic=True)


def f_h2(wb):
    return _mk(wb, "h2", font_size=12, bold=True, font_color=INK)


def f_label(wb):
    return _mk(wb, "label", font_size=10, bold=True, font_color=INK,
               valign="top", text_wrap=True)


def f_text(wb):
    return _mk(wb, "text", font_size=10, text_wrap=True, valign="top")


def f_small(wb):
    return _mk(wb, "small", font_size=9, italic=True, font_color=SLATE,
               text_wrap=True, valign="top")


def _hfmt(wb):
    return _mk(wb, "h", font_size=9.5, bold=True, font_color="white",
               bg_color=INK, text_wrap=True, valign="vcenter", align="center",
               border=1, border_color="#FFFFFF")


def _cellfmt(wb, alt):
    key = "c1" if alt else "c0"
    props = dict(font_size=9.5, text_wrap=True, valign="top", border=1,
                 border_color="#D8D3EA")
    if alt:
        props["bg_color"] = LIGHT2
    return _mk(wb, key, **props)


def _numfmt(wb, alt):
    key = "n1" if alt else "n0"
    props = dict(font_size=9.5, valign="top", align="center", border=1,
                 border_color="#D8D3EA")
    if alt:
        props["bg_color"] = LIGHT2
    return _mk(wb, key, **props)


def _linkfmt(wb):
    return _mk(wb, "link", font_size=9, underline=1, font_color="#4A3F9E",
               valign="top", text_wrap=True, border=1, border_color="#D8D3EA")


def _tagfmt(wb, colour, key):
    return _mk(wb, key, font_size=9, valign="top", align="center",
               font_color="white", bg_color=colour, border=1,
               border_color="#D8D3EA", text_wrap=True)


def _okfmt(wb):
    return _tagfmt(wb, GREEN, "ok")


def _failfmt(wb):
    return _tagfmt(wb, RED, "bad")


def _pendfmt(wb):
    return _tagfmt(wb, AMBER, "pend")


def _newfmt(wb, alt):
    key = "new1" if alt else "new0"
    props = dict(font_size=9, valign="top", text_wrap=True, border=1,
                 border_color="#D8D3EA", font_color="#2E6B8B", italic=True)
    if alt:
        props["bg_color"] = LIGHT2
    return _mk(wb, key, **props)


# ------------------------------------------------------------------- helpers
def wps_of(text):
    """Return the workstreams a fit string names. 'All' means WP1-WP9."""
    if text.strip().lower() == "all":
        return [f"WP{i}" for i in range(1, 10)]
    out = []
    for m in re.finditer(r"WP(\d)", text):
        w = f"WP{m.group(1)}"
        if w not in out:
            out.append(w)
    # ranges such as WP2-WP5 name every workstream between the ends
    for m in re.finditer(r"WP(\d)\s*[–—-]\s*WP(\d)", text):
        a, b = int(m.group(1)), int(m.group(2))
        for k in range(min(a, b), max(a, b) + 1):
            w = f"WP{k}"
            if w not in out:
                out.append(w)
    return sorted(out)


def load_status():
    spath = os.path.join(DATA, "grant_url_status.json")
    if not os.path.exists(spath):
        return {}, "not run"
    with open(spath) as f:
        sdata = json.load(f)
    return sdata.get("results", {}), sdata.get("checked_on", "not run")


def link_class(url, res):
    """(classification, note) for a URL: curated note wins over raw HTTP."""
    if url in grants_data.LINK_NOTES:
        return grants_data.LINK_NOTES[url]
    if res is None:
        return ("unchecked", "Not checked in this run.")
    if res.get("ok"):
        return ("live", "")
    return ("unresolved",
            "HTTP %s on 15 Sep 2026 and no curated note; re-check by hand."
            % (res.get("status") or res.get("error") or "error"))


# -------------------------------------------------------------------- README
def sheet_readme(wb, status, status_date):
    ws = wb.add_worksheet("README")
    ws.hide_gridlines(2)
    ws.set_column("A:A", 3)
    ws.set_column("B:B", 32)
    ws.set_column("C:C", 104)
    n = len(grants_data.ROWS)
    n_new = len(grants_data.NEW_ROWS_V11)

    ws.write("B2", "AI-DSM · Grant Outreach", f_title(wb))
    ws.write("B3", "Verified funding and sponsorship programmes for the "
                   "Behavioural Study of Grown Systems · %s · %s · "
                   "Licence CC BY-SA 4.0"
             % (grants_data.VERSION, grants_data.COMPILED), f_sub(wb))

    r = 5
    ws.write(r, 1, "Where this stands today", f_h2(wb))
    r += 1
    ws.write(r, 2, "Nothing in this workbook has been applied for. No funder "
                   "has been approached, no letter of inquiry has been lodged, "
                   "and the programme has no academic host institution — which "
                   "five of the fifteen rows on the Next actions sheet require "
                   "before an application would be honest. What exists is a "
                   "catalogue with live links, dated statuses and a stated "
                   "order of approach.", f_text(wb))
    r += 2

    ws.write(r, 1, "What this is", f_h2(wb))
    r += 1
    ws.write(r, 1, "Scope", f_label(wb))
    ws.write(r, 2, "%d funding programmes, funds, tender routes, corporate "
                   "sponsorships and prizes compiled for the AI-DSM "
                   "programme (%d added at v1.1). Each row is one programme "
                   "with a URL, an application route, a workstream mapping, a "
                   "named deliverable it would pay for, and a verification "
                   "record." % (n, n_new), f_text(wb))
    r += 2

    ws.write(r, 1, "What changed since v1.0", f_label(wb))
    ws.write(r, 2, "Field manual v1.3 took the trait catalogue from 40 entries "
                   "in seven groups to 90 in ten, adding group H (reasoning "
                   "and effort), group I (agentic and tool-use) and group J "
                   "(relational and influence). Groups I and J move the "
                   "failure surface out of the laboratory: agentic failures "
                   "are deployment failures with a public incident record, and "
                   "relational failures reach vulnerable users. The funder net "
                   "widened to match — mental-health and digital-wellbeing "
                   "foundations, consumer-protection and online-safety "
                   "funders, standards and metrology bodies, and the national "
                   "AI safety institutes.", f_text(wb))
    r += 2

    ws.write(r, 1, "What is verified", f_label(wb))
    ws.write(r, 2, "The URL, and only the URL. Every link was fetched over "
                   "HTTPS on %s with a browser user-agent, following "
                   "redirects; the HTTP status and final URL are recorded on "
                   "the Verification log. Every programme added at v1.1 was "
                   "also opened by hand before its row was written. Four URLs "
                   "that fail the automated check are still live: three hosts "
                   "reject HEAD requests and one serves an incomplete "
                   "certificate chain. Each says so on its own row."
                   % grants_data.COMPILED, f_text(wb))
    r += 2
    ws.write(r, 1, "What is inferred", f_label(wb))
    ws.write(r, 2, "Timing and status. A status sentence reports what the "
                   "funder's page said on the date given; it is not a "
                   "guarantee that a call will reopen, and where a deadline "
                   "has passed the row says so and says 'confirm dates' rather "
                   "than guessing at the next round. Typical size is a "
                   "published range where the funder publishes one and a "
                   "planning estimate otherwise.", f_text(wb))
    r += 2
    ws.write(r, 1, "What is a judgement", f_label(wb))
    ws.write(r, 2, "The workstream mapping and the 'What it would fund here' "
                   "column. Both are the compiler's reading of a funder's "
                   "published scope against the study's deliverables. A fit is "
                   "a judgement, not a measurement: there is no score behind "
                   "it, no rubric, and no second rater. Treat a mapping as an "
                   "argument to be made in the application, not as evidence "
                   "that the application will land.", f_text(wb))
    r += 2
    ws.write(r, 1, "What verification does not mean", f_label(wb))
    ws.write(r, 2, "A live URL is not an endorsement, an eligibility check or "
                   "a confirmation of call status. Some funders block "
                   "automated checks; those rows say whether the page was "
                   "opened by hand or merely could not be reached, and the two "
                   "are never conflated. Confirm deadlines, eligibility and "
                   "rules on the funder's own page before applying.",
             f_text(wb))
    r += 2

    ws.write(r, 1, "How the list was built", f_label(wb))
    ws.write(r, 2, "Seed set: the AISafety.com public funding directory "
                   "(checked 13 September 2026). Extended with EU programmes "
                   "(Horizon Europe, ERC, MSCA, EIC, Digital Europe), national "
                   "research funders across 25+ countries, private "
                   "foundations, corporate research and CSR routes, prizes and "
                   "community platforms. At v1.1, extended again into "
                   "mental-health, online-safety, standards and metrology, and "
                   "national AI safety institute routes.", f_text(wb))
    r += 2
    ws.write(r, 1, "Sheets", f_label(wb))
    ws.write(r, 2, "Master list (all programmes, filterable) · By work package "
                   "(fit matrix across WP1–WP9, with each workstream's v1.1 "
                   "scope) · By geography · Calendar (rolling, annual, "
                   "periodic, invitation-only, dead) · Next actions (the "
                   "fifteen to approach first, in order) · Verification log "
                   "(per-URL check result and link classification).",
             f_text(wb))
    r += 2
    ws.write(r, 1, "Suggested outreach sequence", f_label(wb))
    ws.write(r, 2, "Work the Next actions sheet top to bottom. The short "
                   "version: take the open calls whose deadlines fall inside "
                   "90 days first, lodge letters of inquiry with the large "
                   "funds in parallel, and treat securing an academic host "
                   "institution as a project of its own, because it gates five "
                   "of the fifteen. Keep corporate routes under the 10% "
                   "funding-policy cap and log every approach in the pipeline "
                   "register.", f_text(wb))
    r += 2
    ws.write(r, 1, "Pipeline discipline (from the Project Plan)", f_label(wb))
    ws.write(r, 2, "No single funder above 15% of any scenario · no funding "
                   "accepted without publication rights under the disclosure "
                   "ladder · maintain six months of runway at all times · "
                   "conflict-of-interest register maintained by the oversight "
                   "board.", f_text(wb))
    r += 2

    # changelog
    ws.write(r, 1, "Changelog: v1.0 → v1.1", f_h2(wb))
    r += 1
    for area, note in grants_data.CHANGELOG:
        ws.write(r, 1, area, f_label(wb))
        ws.write(r, 2, note, f_text(wb))
        r += 1
    r += 1

    # counts + charts
    cats = collections.Counter(row[3] for row in grants_data.ROWS)
    geos = collections.Counter(row[2] for row in grants_data.ROWS)

    ws.write(r, 1, "Programmes by category", f_h2(wb))
    r += 1
    cat_start = r
    for k, v in cats.most_common():
        ws.write(r, 1, k, f_text(wb))
        ws.write_number(r, 2, v, f_text(wb))
        r += 1
    chart = wb.add_chart({"type": "bar"})
    chart.add_series({"name": "Programmes",
                      "categories": ["README", cat_start, 1, r - 1, 1],
                      "values": ["README", cat_start, 2, r - 1, 2],
                      "fill": {"color": ACCENT},
                      "border": {"color": INK}})
    chart.set_title({"name": "Programmes by category"})
    chart.set_size({"width": 520, "height": 300})
    chart.set_legend({"none": True})
    ws.insert_chart(r + 1, 1, chart)
    r += 17

    ws.write(r, 1, "Programmes by geography", f_h2(wb))
    r += 1
    geo_start = r
    for k, v in geos.most_common():
        ws.write(r, 1, k, f_text(wb))
        ws.write_number(r, 2, v, f_text(wb))
        r += 1
    chart2 = wb.add_chart({"type": "bar"})
    chart2.add_series({"name": "Programmes",
                       "categories": ["README", geo_start, 1, r - 1, 1],
                       "values": ["README", geo_start, 2, r - 1, 2],
                       "fill": {"color": ACCENT2},
                       "border": {"color": INK}})
    chart2.set_title({"name": "Programmes by geography"})
    chart2.set_size({"width": 520, "height": 380})
    chart2.set_legend({"none": True})
    ws.insert_chart(r + 1, 1, chart2)


# --------------------------------------------------------------- master list
def sheet_master(wb, status, status_date):
    headers = ["#", "Programme", "Type", "Geography", "Category",
               "Typical size", "Fit (workstreams)",
               "What it would fund here", "Application route", "URL",
               "Timing", "Status note (v1.1)", "Notes",
               "URL check", "Link status", "v1.1 provenance"]
    widths = [4, 34, 12, 9, 12, 15, 13, 34, 17, 38, 10, 40, 46, 13, 11, 22]
    ws = wb.add_worksheet("Master list")
    ws.hide_gridlines(2)
    ws.freeze_panes(1, 2)
    ws.set_row(0, 32)
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.write(0, c, h, _hfmt(wb))
        ws.set_column(c, c, w)

    rn = 1
    for i, row in enumerate(grants_data.ROWS, start=1):
        name, typ, geo, cat, size, fit, route, url, notes, timing = row
        alt = i % 2 == 0
        fc = _cellfmt(wb, alt)
        fn = _numfmt(wb, alt)
        ws.write_number(rn, 0, i, fn)
        ws.write(rn, 1, name, fc)
        ws.write(rn, 2, typ, fc)
        ws.write(rn, 3, geo, fc)
        ws.write(rn, 4, cat, fc)
        ws.write(rn, 5, size, fc)
        ws.write(rn, 6, fit, fc)
        ws.write(rn, 7, grants_data.FUNDS_HERE[name], fc)
        ws.write(rn, 8, route, fc)
        ws.write_url(rn, 9, url, _linkfmt(wb), url)
        ws.write(rn, 10, timing, fc)
        ws.write(rn, 11, grants_data.STATUS_NOTE.get(name, ""), fc)
        ws.write(rn, 12, notes, fc)

        res = status.get(url)
        if res is None:
            ws.write(rn, 13, "not checked", _pendfmt(wb))
        elif res.get("ok"):
            ws.write(rn, 13, "OK %s" % res.get("status"), _okfmt(wb))
        else:
            ws.write(rn, 13, "HTTP %s" % (res.get("status")
                                          or res.get("error") or "fail"),
                     _failfmt(wb))
        cls, _note = link_class(url, res)
        fmt = {"live": _okfmt(wb), "moved": _pendfmt(wb),
               "blocked": _pendfmt(wb)}.get(cls, _failfmt(wb))
        ws.write(rn, 14, cls, fmt)
        ws.write(rn, 15, grants_data.PROVENANCE.get(name, "v1.0, unchanged"),
                 _newfmt(wb, alt) if name in grants_data.PROVENANCE else fc)
        rn += 1
    ws.autofilter(0, 0, rn - 1, len(headers) - 1)
    return rn


# ------------------------------------------------------------ by work package
def sheet_wp(wb):
    ws = wb.add_worksheet("By work package")
    ws.hide_gridlines(2)
    ws.set_column(0, 0, 40)
    ws.set_column(1, 1, 14)
    for i in range(1, 10):
        ws.set_column(1 + i, 1 + i, 5.5)
    ws.set_column(11, 11, 13)
    ws.set_column(12, 12, 34)

    ws.write(0, 0, "Workstream scope, v1.1", f_title(wb))
    ws.write(1, 0, "The mapping below is a judgement about fit, not a "
                   "measurement. WP3 is the workstream that moved: the field "
                   "manual went from 40 traits in seven groups to 90 in ten, "
                   "so the differential work grows and the funder net widens "
                   "with it.", f_small(wb))
    r = 3
    ws.write(r, 0, "WP", _hfmt(wb))
    ws.write(r, 1, "Name", _hfmt(wb))
    ws.write(r, 2, "Scope at v1.1", _hfmt(wb))
    ws.write(r, 9, "What changed since v1.0", _hfmt(wb))
    r += 1
    legend_start = r
    for idx, (wp, nm, scope, change) in enumerate(grants_data.WORKSTREAMS_V11):
        alt = idx % 2 == 1
        fc = _cellfmt(wb, alt)
        ws.set_row(r, 44)
        ws.write(r, 0, wp, _numfmt(wb, alt))
        ws.write(r, 1, nm, fc)
        ws.merge_range(r, 2, r, 8, scope, fc)
        ws.merge_range(r, 9, r, 12, change, fc)
        r += 1
    del legend_start
    r += 2

    hdr = r
    ws.write(hdr, 0, "Programme", _hfmt(wb))
    ws.write(hdr, 1, "Category", _hfmt(wb))
    for i in range(1, 10):
        ws.write(hdr, 1 + i, "WP%d" % i, _hfmt(wb))
    ws.write(hdr, 11, "Open now?", _hfmt(wb))
    ws.write(hdr, 12, "What it would fund here", _hfmt(wb))
    ws.freeze_panes(hdr + 1, 2)

    rr = hdr + 1
    counts = {f"WP{i}": 0 for i in range(1, 10)}
    for i, row in enumerate(grants_data.ROWS, start=1):
        name, typ, geo, cat, size, fit, route, url, notes, timing = row
        alt = i % 2 == 0
        fc = _cellfmt(wb, alt)
        fn = _numfmt(wb, alt)
        ws.write(rr, 0, name, fc)
        ws.write(rr, 1, cat, fc)
        hit = wps_of(fit)
        for k in range(1, 10):
            key = f"WP{k}"
            if key in hit:
                counts[key] += 1
                ws.write(rr, 1 + k, "✓", fn)
            else:
                ws.write(rr, 1 + k, "", fn)
        ws.write(rr, 11, "yes" if timing == "rolling" else timing, fc)
        ws.write(rr, 12, grants_data.FUNDS_HERE[name], fc)
        rr += 1
    ws.autofilter(hdr, 0, rr - 1, 12)

    ws.write(rr + 1, 0, "Programmes per workstream", _hfmt(wb))
    for k in range(1, 10):
        ws.write_number(rr + 1, 1 + k, counts[f"WP{k}"], _numfmt(wb, False))
    ws.write(rr + 2, 0, "A tick means the funder's published scope could "
                        "credibly carry work in that workstream. It is one "
                        "reader's judgement; nothing was scored.", f_small(wb))
    return counts


# --------------------------------------------------------------- by geography
def sheet_geo(wb):
    ws = wb.add_worksheet("By geography")
    ws.hide_gridlines(2)
    ws.write(0, 0, "Geography", _hfmt(wb))
    ws.write(0, 1, "Count", _hfmt(wb))
    ws.write(0, 2, "Programmes", _hfmt(wb))
    ws.set_column(0, 0, 12)
    ws.set_column(1, 1, 8)
    ws.set_column(2, 2, 110)
    gg: dict = {}
    for row in grants_data.ROWS:
        gg.setdefault(row[2], []).append(row[0])
    rr = 1
    for geo, names in sorted(gg.items(), key=lambda kv: -len(kv[1])):
        alt = rr % 2 == 0
        ws.write(rr, 0, geo, _cellfmt(wb, alt))
        ws.write_number(rr, 1, len(names), _numfmt(wb, alt))
        ws.write(rr, 2, " · ".join(names), _cellfmt(wb, alt))
        rr += 1
    chart = wb.add_chart({"type": "column"})
    chart.add_series({"name": "Programmes per geography",
                      "categories": ["By geography", 1, 0, rr - 1, 0],
                      "values": ["By geography", 1, 1, rr - 1, 1],
                      "fill": {"color": ACCENT}})
    chart.set_title({"name": "Programmes by geography"})
    chart.set_legend({"none": True})
    chart.set_size({"width": 720, "height": 320})
    ws.insert_chart(rr + 1, 0, chart)


# ------------------------------------------------------------------ calendar
def sheet_calendar(wb):
    ws = wb.add_worksheet("Calendar")
    ws.hide_gridlines(2)
    buckets = [("rolling", "Rolling / open now"),
               ("annual", "Annual calls"),
               ("periodic", "Periodic calls (confirm dates)"),
               ("invitation", "Invitation / relationship-first"),
               ("inactive", "Inactive / monitor")]
    ws.write(0, 0, "Timing", _hfmt(wb))
    ws.write(0, 1, "Count", _hfmt(wb))
    ws.write(0, 2, "Programmes", _hfmt(wb))
    ws.set_column(0, 0, 32)
    ws.set_column(1, 1, 8)
    ws.set_column(2, 2, 108)
    by_timing: dict = {}
    for row in grants_data.ROWS:
        by_timing.setdefault(row[9], []).append(row[0])
    rr = 1
    seen = set()
    for key, label in buckets:
        names = by_timing.get(key, [])
        if not names:
            continue
        seen.add(key)
        alt = rr % 2 == 0
        ws.write(rr, 0, label, _cellfmt(wb, alt))
        ws.write_number(rr, 1, len(names), _numfmt(wb, alt))
        ws.write(rr, 2, " · ".join(names), _cellfmt(wb, alt))
        rr += 1
    for key, names in by_timing.items():
        if key in seen:
            continue
        alt = rr % 2 == 0
        ws.write(rr, 0, key, _cellfmt(wb, alt))
        ws.write_number(rr, 1, len(names), _numfmt(wb, alt))
        ws.write(rr, 2, " · ".join(names), _cellfmt(wb, alt))
        rr += 1
    pie_end = rr - 1
    pie = wb.add_chart({"type": "pie"})
    pie.add_series({"name": "Timing mix",
                    "categories": ["Calendar", 1, 0, pie_end, 0],
                    "values": ["Calendar", 1, 1, pie_end, 1],
                    "data_labels": {"percentage": True}})
    pie.set_title({"name": "Timing mix (open-now vs periodic vs invitation)"})
    pie.set_size({"width": 560, "height": 320})
    ws.insert_chart(rr + 1, 0, pie)

    rr += 18
    ws.write(rr, 0, "Dated windows confirmed on 15 September 2026",
             f_h2(wb))
    rr += 1
    ws.write(rr, 0, "Programme", _hfmt(wb))
    ws.merge_range(rr, 1, rr, 2, "What the funder's page said", _hfmt(wb))
    rr += 1
    for name in sorted(grants_data.STATUS_NOTE):
        alt = rr % 2 == 0
        ws.write(rr, 0, name, _cellfmt(wb, alt))
        ws.merge_range(rr, 1, rr, 2, grants_data.STATUS_NOTE[name],
                       _cellfmt(wb, alt))
        rr += 1
    ws.write(rr + 1, 0, "Where a deadline has passed the row says so. Where "
                        "the next round is not announced it says 'confirm "
                        "dates' rather than inventing one.", f_small(wb))


# -------------------------------------------------------------- next actions
def sheet_actions(wb):
    ws = wb.add_worksheet("Next actions")
    ws.hide_gridlines(2)
    ws.write(0, 0, "Next actions", f_title(wb))
    ws.write(1, 0, "Fifteen programmes in the order to approach them. Ranked "
                   "by whether a window is actually open, then by fit, then by "
                   "how much has to exist before the application would be "
                   "honest. Sizes are what this programme could realistically "
                   "ask for, not the funder's ceiling.", f_small(wb))
    headers = ["#", "Programme", "Window", "Why this one", "Route",
               "Realistic size here", "What must exist before applying"]
    widths = [4, 34, 26, 52, 28, 20, 56]
    r = 3
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.write(r, c, h, _hfmt(wb))
        ws.set_column(c, c, w)
    ws.set_row(r, 30)
    ws.freeze_panes(r + 1, 2)
    rr = r + 1
    for rank, name, window, why, route, size, prereq in grants_data.NEXT_ACTIONS:
        alt = rank % 2 == 0
        fc = _cellfmt(wb, alt)
        ws.write_number(rr, 0, rank, _numfmt(wb, alt))
        ws.write(rr, 1, name, fc)
        ws.write(rr, 2, window, fc)
        ws.write(rr, 3, why, fc)
        ws.write(rr, 4, route, fc)
        ws.write(rr, 5, size, fc)
        ws.write(rr, 6, prereq, fc)
        rr += 1
    ranks = grants_data.HOST_BLOCKED_RANKS
    names = ", ".join("#%d %s" % (a[0], a[1]) for a in grants_data.NEXT_ACTIONS
                      if a[0] in ranks)
    ws.write(rr + 1, 0, "Blocking item", f_label(wb))
    ws.merge_range(rr + 1, 1, rr + 1, 6,
                   "%d of the %d rows above cannot be applied to until a host "
                   "organisation exists: an academic or non-profit host for "
                   "the UK, AISI and fellowship routes, a US 501(c)(3) lead "
                   "for Humanity AI, and a National Metrology Institute "
                   "partner for EURAMET. The programme has none of them "
                   "today. The rows affected are %s. Nothing on this sheet "
                   "assumes otherwise."
                   % (len(ranks), len(grants_data.NEXT_ACTIONS), names),
                   f_text(wb))
    ws.write(rr + 3, 0, "A note on sizes", f_label(wb))
    ws.merge_range(rr + 3, 1, rr + 3, 6,
                   "Where a funder publishes a range, the published range is "
                   "used. Where it does not, the figure is a planning estimate "
                   "and should be treated as one. No total has been struck "
                   "across this sheet, because summing hypothetical "
                   "applications would make the pipeline look more settled "
                   "than it is.", f_text(wb))


# ---------------------------------------------------------- verification log
def sheet_verification(wb, status, status_date):
    ws = wb.add_worksheet("Verification log")
    ws.hide_gridlines(2)
    cols = [("URL", 64), ("Result", 16), ("HTTP", 8), ("Final URL", 44),
            ("Checked on", 12), ("Method", 9), ("Link status", 12),
            ("Note", 62)]
    for c, (h, w) in enumerate(cols):
        ws.write(0, c, h, _hfmt(wb))
        ws.set_column(c, c, w)
    ws.freeze_panes(1, 1)
    rr = 1
    ok = fail = unchecked = 0
    live = dead = blocked = 0
    replaced = sum(1 for v in grants_data.PROVENANCE.values()
                   if "URL replaced" in v)
    for url in sorted({row[7] for row in grants_data.ROWS}):
        res = status.get(url)
        alt = rr % 2 == 0
        cls, note = link_class(url, res)
        if cls in ("live", "moved"):
            live += 1
        elif cls == "dead":
            dead += 1
        elif cls == "blocked":
            blocked += 1
        ws.write(rr, 0, url, _cellfmt(wb, alt))
        if res is None:
            unchecked += 1
            ws.write(rr, 1, "not checked", _pendfmt(wb))
            ws.write(rr, 2, "—", _numfmt(wb, alt))
            ws.write(rr, 3, "", _cellfmt(wb, alt))
            ws.write(rr, 4, status_date, _numfmt(wb, alt))
            ws.write(rr, 5, "", _numfmt(wb, alt))
        else:
            good = bool(res.get("ok"))
            ok += 1 if good else 0
            fail += 0 if good else 1
            ws.write(rr, 1, "live" if good else "not reached",
                     _okfmt(wb) if good else _failfmt(wb))
            ws.write(rr, 2, str(res.get("status") or res.get("error") or "—"),
                     _numfmt(wb, alt))
            final = res.get("final", "")
            ws.write(rr, 3, "" if final == url else final, _cellfmt(wb, alt))
            ws.write(rr, 4, status_date, _numfmt(wb, alt))
            ws.write(rr, 5, res.get("method", ""), _numfmt(wb, alt))
        fmt = {"live": _okfmt(wb), "moved": _pendfmt(wb),
               "blocked": _pendfmt(wb)}.get(cls, _failfmt(wb))
        ws.write(rr, 6, cls, fmt)
        ws.write(rr, 7, note, _cellfmt(wb, alt))
        rr += 1

    rr += 1
    ws.write(rr, 0, "Summary (%s)" % status_date, f_label(wb))
    ws.merge_range(rr, 1, rr, 7,
                   "%d distinct URLs checked. %d returned a live HTTP status "
                   "directly. Counting the link classification rather than the "
                   "raw status: %d live, %d dead, %d blocked by the host. "
                   "%d URLs were replaced since v1.0."
                   % (ok + fail + unchecked, ok, live, dead, blocked, replaced),
                   f_text(wb))
    rr += 2
    ws.write(rr, 0, "How to read this", f_label(wb))
    ws.merge_range(rr, 1, rr, 7,
                   "'live' means the URL resolves and serves the page: either "
                   "the automated check returned a status below 400, or the "
                   "check failed for a stated technical reason (a host that "
                   "rejects HEAD requests, or an incomplete certificate chain) "
                   "and the page was confirmed to serve on GET. 'dead' means "
                   "the page is gone or has been taken private, and the note "
                   "says whether a replacement was found. 'blocked' means the "
                   "host refuses automated requests; those rows say plainly "
                   "whether the page was opened by hand or merely could not be "
                   "reached. Nothing is marked verified by hand unless it was "
                   "actually opened.", f_text(wb))
    return ok, fail, unchecked, live, dead, blocked, replaced


# ---------------------------------------------------------------------- main
def main():
    _FCACHE.clear()
    grants_data.selfcheck()
    status, status_date = load_status()
    wb = xlsxwriter.Workbook(OUT, {"default_date_format": "yyyy-mm-dd"})
    wb.set_properties({
        "title": "AI-DSM Grant Outreach %s" % grants_data.VERSION,
        "subject": "Funding and sponsorship programmes for the Behavioural "
                   "Study of Grown Systems",
        "comments": "Compiled %s. Licence CC BY-SA 4.0." % grants_data.COMPILED,
    })
    sheet_readme(wb, status, status_date)
    sheet_master(wb, status, status_date)
    sheet_wp(wb)
    sheet_geo(wb)
    sheet_calendar(wb)
    sheet_actions(wb)
    ok, fail, unchecked, live, dead, blocked, replaced = sheet_verification(
        wb, status, status_date)
    wb.close()
    print("wrote %s" % OUT)
    print("  %d programmes (%d new in v1.1)"
          % (len(grants_data.ROWS), len(grants_data.NEW_ROWS_V11)))
    print("  %d distinct URLs: %d live on the raw HTTP check, "
          "%d not reached, %d not checked" % (ok + fail + unchecked, ok, fail,
                                              unchecked))
    print("  classified: %d live, %d dead, %d blocked by host, %d replaced"
          % (live, dead, blocked, replaced))


if __name__ == "__main__":
    main()
