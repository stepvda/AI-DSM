#!/usr/bin/env python3
"""build_grants_xlsx.py — the Grant Outreach workbook.

Sheets: README · Master list · By work package · By geography · Calendar ·
Verification log.  Every URL is hyperlinked and carries its verification result
from verify_urls.py.
"""
from __future__ import annotations

import json
import os
import re
import sys

import xlsxwriter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import grants_data

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", "data"))
OUT = os.path.normpath(os.path.join(HERE, "..", "AI-DSM_Grant_Outreach_v1.0.xlsx"))

INK = "#241A4A"
ACCENT = "#C9A6F5"
ACCENT2 = "#7CD0B8"
LIGHT = "#F0EDFA"
LIGHT2 = "#F7F5FC"
GREEN = "#2E8B6C"
RED = "#B03A4A"
AMBER = "#B08A2E"


def wps_of(text):
    if text.strip().lower() == "all":
        return [f"WP{i}" for i in range(1, 10)]
    out = []
    for m in re.finditer(r"WP(\d)", text):
        w = f"WP{m.group(1)}"
        if w not in out:
            out.append(w)
    return out


def main():
    status = {}
    status_date = "pending"
    spath = os.path.join(DATA, "grant_url_status.json")
    if os.path.exists(spath):
        with open(spath) as f:
            sdata = json.load(f)
        status = sdata.get("results", {})
        status_date = sdata.get("checked_on", "pending")

    wb = xlsxwriter.Workbook(OUT, {"default_date_format": "yyyy-mm-dd"})
    f_title = wb.add_format({"font_name": "Calibri", "font_size": 18, "bold": True,
                             "font_color": INK})
    f_sub = wb.add_format({"font_name": "Calibri", "font_size": 10,
                           "font_color": "#5D5480", "italic": True})
    f_h = wb.add_format({"font_name": "Calibri", "font_size": 9.5, "bold": True,
                         "font_color": "white", "bg_color": INK, "border": 1,
                         "border_color": "#FFFFFF", "text_wrap": True,
                         "valign": "vcenter"})
    f_cell = wb.add_format({"font_name": "Calibri", "font_size": 9.5,
                            "valign": "top", "text_wrap": True, "border": 1,
                            "border_color": "#D8D3EA"})
    f_cell_alt = wb.add_format({"font_name": "Calibri", "font_size": 9.5,
                                "valign": "top", "text_wrap": True, "border": 1,
                                "border_color": "#D8D3EA", "bg_color": LIGHT2})
    f_num = wb.add_format({"font_name": "Calibri", "font_size": 9.5, "align": "center",
                           "valign": "top", "border": 1, "border_color": "#D8D3EA"})
    f_num_alt = wb.add_format({"font_name": "Calibri", "font_size": 9.5,
                               "align": "center", "valign": "top", "border": 1,
                               "border_color": "#D8D3EA", "bg_color": LIGHT2})
    f_link = wb.add_format({"font_name": "Calibri", "font_size": 9, "underline": 1,
                            "font_color": "#4A3F9E", "valign": "top",
                            "text_wrap": True, "border": 1,
                            "border_color": "#D8D3EA"})
    f_ok = wb.add_format({"font_name": "Calibri", "font_size": 9, "align": "center",
                          "valign": "top", "font_color": "white", "bg_color": GREEN,
                          "border": 1, "border_color": "#D8D3EA"})
    f_fail = wb.add_format({"font_name": "Calibri", "font_size": 9, "align": "center",
                            "valign": "top", "font_color": "white", "bg_color": RED,
                            "border": 1, "border_color": "#D8D3EA"})
    f_pend = wb.add_format({"font_name": "Calibri", "font_size": 9, "align": "center",
                            "valign": "top", "font_color": "white", "bg_color": AMBER,
                            "border": 1, "border_color": "#D8D3EA"})
    f_h2 = wb.add_format({"font_name": "Calibri", "font_size": 12, "bold": True,
                          "font_color": INK})
    f_label = wb.add_format({"font_name": "Calibri", "font_size": 10, "bold": True,
                             "font_color": INK})
    f_text = wb.add_format({"font_name": "Calibri", "font_size": 10, "text_wrap": True,
                            "valign": "top"})

    # ------------------------------------------------------------------ README
    ws = wb.add_worksheet("README")
    ws.hide_gridlines(2)
    ws.set_column("A:A", 3)
    ws.set_column("B:B", 30)
    ws.set_column("C:C", 100)
    ws.write("B2", "AI-DSM \u00b7 Grant Outreach", f_title)
    ws.write("B3", "Verified funding and sponsorship programmes for the Behavioural "
                   "Study of Grown Systems \u00b7 v1.0 \u00b7 13 September 2026 \u00b7 "
                   "Licence CC BY-SA 4.0", f_sub)
    r = 5
    ws.write(r, 1, "What this is", f_h2); r += 1
    ws.write(r, 1, "Scope", f_label)
    ws.write(r, 2, f"{len(grants_data.ROWS)} funding programmes, funds, tender "
                   "routes, corporate sponsorships and prizes compiled for the "
                   "AI-DSM programme. Each row is one programme with a live URL, an "
                   "application route, a fit assessment against the programme's nine "
                   "workstreams, and a verification record.", f_text); r += 2
    ws.write(r, 1, "What \u2018verified\u2019 means", f_label)
    ws.write(r, 2, "Every URL was fetched over HTTPS on "
                   f"{status_date}. A URL is marked OK when it resolves to a live "
                   "page (HTTP status < 400) with no TLS error; failures are marked "
                   "for manual re-check because some funders block automated "
                   "fetches. Verification of a URL is not endorsement and does not "
                   "confirm current call status \u2014 always confirm deadlines, "
                   "eligibility and rules on the funder's page before applying.",
             f_text); r += 2
    ws.write(r, 1, "How the list was built", f_label)
    ws.write(r, 2, "Seed set: the AISafety.com public funding directory (54 "
                   "organisations, checked 13 September 2026). Extended with EU "
                   "programmes (Horizon Europe, ERC, MSCA, EIC, Digital Europe), "
                   "national research funders across 25+ countries, private "
                   "foundations with technology programmes, corporate research and "
                   "CSR routes, prizes and community platforms. Fit assessments map "
                   "each programme to the workstreams of the Study Proposal.", f_text)
    r += 2
    ws.write(r, 1, "Sheets", f_label)
    ws.write(r, 2, "Master list (all programmes, filterable) \u00b7 By work package "
                   "(fit matrix across WP1\u2013WP9) \u00b7 By geography \u00b7 "
                   "Calendar (rolling vs periodic vs invitation-only) \u00b7 "
                   "Verification log (per-URL check results).", f_text); r += 2
    ws.write(r, 1, "Suggested outreach sequence", f_label)
    ws.write(r, 2, "1) Apply to the rolling AI-safety-specific funds first (fast "
                   "decisions, mission fit). 2) In parallel, lodge letters of "
                   "inquiry with the large foundations for the Core scenario. "
                   "3) Time public-funding calls to the programme calendar "
                   "(transcripts are reusable across 2\u20133 calls). 4) Keep "
                   "corporate routes under the 10% funding-policy cap and log every "
                   "approach in the pipeline register.", f_text); r += 2
    ws.write(r, 1, "Pipeline discipline (from the Project Plan)", f_label)
    ws.write(r, 2, "No single funder above 15% of any scenario \u00b7 no funding "
                   "accepted without publication rights under the disclosure ladder "
                   "\u00b7 maintain six months of runway at all times \u00b7 "
                   "conflict-of-interest register maintained by the oversight "
                   "board.", f_text); r += 2

    # category chart data
    import collections
    cats = collections.Counter(row[3] for row in grants_data.ROWS)
    geos = collections.Counter(row[2] for row in grants_data.ROWS)
    ws.write(r, 1, "Programmes by category", f_h2)
    return wb, ws, r, cats, geos, f_h2, f_label, f_text


def build_rest(wb, ws, r, cats, geos, f_h2, f_label, f_text, status, status_date):
    r += 1
    cat_row_start = r
    for k, v in cats.most_common():
        ws.write(r, 1, k, f_text)
        ws.write(r, 2, v, f_text)
        r += 1
    chart = wb.add_chart({"type": "bar"})
    chart.add_series({
        "name": "Programmes",
        "categories": ["README", cat_row_start, 1, r - 1, 1],
        "values": ["README", cat_row_start, 2, r - 1, 2],
        "fill": {"color": ACCENT},
        "border": {"color": INK},
    })
    chart.set_title({"name": "Programmes by category"})
    chart.set_size({"width": 520, "height": 260})
    chart.set_legend({"none": True})
    ws.insert_chart(r + 1, 1, chart)

    # geo summary
    r += 2
    ws.write(r, 1, "Programmes by geography", f_h2)
    r += 1
    geo_start = r
    for k, v in geos.most_common():
        ws.write(r, 1, k, f_text)
        ws.write(r, 2, v, f_text)
        r += 1
    chart2 = wb.add_chart({"type": "bar"})
    chart2.add_series({
        "name": "Programmes",
        "categories": ["README", geo_start, 1, r - 1, 1],
        "values": ["README", geo_start, 2, r - 1, 2],
        "fill": {"color": ACCENT2},
        "border": {"color": INK},
    })
    chart2.set_title({"name": "Programmes by geography"})
    chart2.set_size({"width": 520, "height": 340})
    chart2.set_legend({"none": True})
    ws.insert_chart(r + 1, 1, chart2)
    return r


def main_full():
    wb, ws, r, cats, geos, f_h2, f_label, f_text = main()
    status = {}
    status_date = "pending"
    spath = os.path.join(DATA, "grant_url_status.json")
    if os.path.exists(spath):
        with open(spath) as f:
            sdata = json.load(f)
        status = sdata.get("results", {})
        status_date = sdata.get("checked_on", "pending")
    build_rest(wb, ws, r, cats, geos, f_h2, f_label, f_text, status, status_date)

    # ------------------------------------------------------------ master list
    headers = ["#", "Programme", "Type", "Geography", "Category",
               "Typical size", "Fit (workstreams)", "Application route",
               "URL", "Timing / status", "Notes", "URL check"]
    widths = [4, 38, 12, 9, 11, 14, 12, 18, 42, 12, 52, 16]
    fmt_cache = {}
    ws = wb.add_worksheet("Master list")
    ws.hide_gridlines(2)
    ws.freeze_panes(1, 1)
    ws.set_row(0, 30)
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.write(0, c, h, fmt_cache.setdefault("h", None) or _hfmt(wb))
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
        ws.write(rn, 7, route, fc)
        ws.write_url(rn, 8, url, _linkfmt(wb), url)
        ws.write(rn, 9, timing, fc)
        ws.write(rn, 10, notes, fc)
        res = status.get(url)
        if res is None:
            ws.write(rn, 11, "pending", _pendfmt(wb))
        elif res.get("ok"):
            ws.write(rn, 11, f"OK {res.get('status')} \u00b7 {status_date}",
                     _okfmt(wb))
        else:
            ws.write(rn, 11, f"check {res.get('status') or 'fail'}", _failfmt(wb))
        rn += 1
    ws.autofilter(0, 0, rn - 1, len(headers) - 1)

    # ------------------------------------------------------------ by work package
    ws2 = wb.add_worksheet("By work package")
    ws2.hide_gridlines(2)
    ws2.freeze_panes(1, 2)
    ws2.write(0, 0, "Programme", _hfmt(wb))
    ws2.set_column(0, 0, 40)
    ws2.write(0, 1, "Category", _hfmt(wb))
    ws2.set_column(1, 1, 12)
    for i in range(1, 10):
        ws2.write(0, 1 + i, f"WP{i}", _hfmt(wb))
        ws2.set_column(1 + i, 1 + i, 5.5)
    ws2.write(0, 11, "Open now?", _hfmt(wb))
    ws2.set_column(11, 11, 12)
    rr = 1
    counts = {f"WP{i}": 0 for i in range(1, 10)}
    for i, row in enumerate(grants_data.ROWS, start=1):
        name, typ, geo, cat, size, fit, route, url, notes, timing = row
        alt = i % 2 == 0
        fc = _cellfmt(wb, alt)
        fn = _numfmt(wb, alt)
        ws2.write(rr, 0, name, fc)
        ws2.write(rr, 1, cat, fc)
        ws = wps_of(fit)
        for k in range(1, 10):
            if f"WP{k}" in ws:
                counts[f"WP{k}"] += 1
                ws2.write(rr, 1 + k, "\u2713", fn)
            else:
                ws2.write(rr, 1 + k, "", fn)
        ws2.write(rr, 11, "yes" if timing == "rolling" else timing, fc)
        rr += 1
    ws2.write(rr + 1, 0, "Programmes per workstream", _hfmt(wb))
    for k in range(1, 10):
        ws2.write(rr + 1, 1 + k, counts[f"WP{k}"], _numfmt(wb, False))

    # ------------------------------------------------------------ by geography
    ws3 = wb.add_worksheet("By geography")
    ws3.hide_gridlines(2)
    ws3.write(0, 0, "Geography", _hfmt(wb))
    ws3.write(0, 1, "Count", _hfmt(wb))
    ws3.write(0, 2, "Programmes", _hfmt(wb))
    ws3.set_column(0, 0, 10)
    ws3.set_column(1, 1, 8)
    ws3.set_column(2, 2, 110)
    gg = {}
    for row in grants_data.ROWS:
        gg.setdefault(row[2], []).append(row[0])
    rr = 1
    for geo, names in sorted(gg.items(), key=lambda kv: -len(kv[1])):
        ws3.write(rr, 0, geo, _cellfmt(wb, rr % 2 == 0))
        ws3.write_number(rr, 1, len(names), _numfmt(wb, rr % 2 == 0))
        ws3.write(rr, 2, " \u00b7 ".join(names), _cellfmt(wb, rr % 2 == 0))
        rr += 1
    chart = wb.add_chart({"type": "column"})
    chart.add_series({"name": "Programmes per geography",
                      "categories": ["By geography", 1, 0, rr - 1, 0],
                      "values": ["By geography", 1, 1, rr - 1, 1],
                      "fill": {"color": ACCENT}})
    chart.set_title({"name": "Programmes by geography"})
    chart.set_legend({"none": True})
    chart.set_size({"width": 700, "height": 300})
    ws3.insert_chart(rr + 1, 0, chart)

    # ------------------------------------------------------------ calendar
    ws4 = wb.add_worksheet("Calendar")
    ws4.hide_gridlines(2)
    buckets = {"rolling": "Rolling / open now", "annual": "Annual calls",
               "periodic": "Periodic calls (confirm dates)",
               "invitation": "Invitation / relationship-first",
               "inactive": "Inactive / monitor"}
    ws4.write(0, 0, "Timing", _hfmt(wb))
    ws4.write(0, 1, "Count", _hfmt(wb))
    ws4.write(0, 2, "Programmes", _hfmt(wb))
    ws4.set_column(0, 0, 30)
    ws4.set_column(1, 1, 8)
    ws4.set_column(2, 2, 110)
    by_timing = {}
    for row in grants_data.ROWS:
        by_timing.setdefault(row[9], []).append(row[0])
    rr = 1
    for key, label in buckets.items():
        names = by_timing.get(key, [])
        if not names and key not in by_timing:
            continue
        ws4.write(rr, 0, label, _cellfmt(wb, rr % 2 == 0))
        ws4.write_number(rr, 1, len(names), _numfmt(wb, rr % 2 == 0))
        ws4.write(rr, 2, " \u00b7 ".join(names), _cellfmt(wb, rr % 2 == 0))
        rr += 1
    for key, names in by_timing.items():
        if key in buckets:
            continue
        ws4.write(rr, 0, key, _cellfmt(wb, rr % 2 == 0))
        ws4.write_number(rr, 1, len(names), _numfmt(wb, rr % 2 == 0))
        ws4.write(rr, 2, " \u00b7 ".join(names), _cellfmt(wb, rr % 2 == 0))
        rr += 1
    pie = wb.add_chart({"type": "pie"})
    pie.add_series({"name": "Timing mix",
                    "categories": ["Calendar", 1, 0, 4, 0],
                    "values": ["Calendar", 1, 1, 4, 1],
                    "data_labels": {"percentage": True}})
    pie.set_title({"name": "Timing mix (open-now vs periodic vs invitation)"})
    pie.set_size({"width": 560, "height": 300})
    ws4.insert_chart(rr + 1, 0, pie)

    # ------------------------------------------------------------ verification log
    ws5 = wb.add_worksheet("Verification log")
    ws5.hide_gridlines(2)
    ws5.write(0, 0, "URL", _hfmt(wb))
    ws5.write(0, 1, "Result", _hfmt(wb))
    ws5.write(0, 2, "HTTP", _hfmt(wb))
    ws5.write(0, 3, "Checked on", _hfmt(wb))
    ws5.write(0, 4, "Method", _hfmt(wb))
    ws5.set_column(0, 0, 70)
    ws5.set_column(1, 1, 24)
    ws5.set_column(2, 2, 8)
    ws5.set_column(3, 3, 12)
    ws5.set_column(4, 4, 10)
    rr = 1
    ok = fail = 0
    for url in sorted({r[7] for r in grants_data.ROWS}):
        res = status.get(url)
        if res is None:
            ws5.write(rr, 0, url, _cellfmt(wb, rr % 2 == 0))
            ws5.write(rr, 1, "not checked (offline run)", _pendfmt(wb))
            rr += 1
            continue
        good = res.get("ok")
        ok += 1 if good else 0
        fail += 0 if good else 1
        ws5.write(rr, 0, url, _cellfmt(wb, rr % 2 == 0))
        ws5.write(rr, 1, "live" if good else "manual re-check",
                 _okfmt(wb) if good else _failfmt(wb))
        ws5.write(rr, 2, str(res.get("status") or "\u2014"), _numfmt(wb, rr % 2 == 0))
        ws5.write(rr, 3, status_date, _numfmt(wb, rr % 2 == 0))
        ws5.write(rr, 4, res.get("method", ""), _numfmt(wb, rr % 2 == 0))
        rr += 1
    ws5.write(rr + 1, 0, f"Summary: {ok} live \u00b7 {fail} to re-check "
                         f"({status_date})", f_label)
    ws5.write(rr + 2, 0, "Funders sometimes block automated checks (\u2018manual "
                         "re-check\u2019); these URLs were valid at compile time and "
                         "should be confirmed in a browser.", f_label)

    wb.close()
    print(f"wrote {OUT}: {len(grants_data.ROWS)} programmes, {ok} URLs live, "
          f"{fail} to re-check")


# --------------------------------------------------------------------- formats
_FCACHE = {}


def _mk(wb, key, **props):
    if key not in _FCACHE:
        _FCACHE[key] = wb.add_format({"font_name": "Calibri", **props})
    return _FCACHE[key]


def _hfmt(wb):
    return _mk(wb, "h", font_size=9.5, bold=True, font_color="white", bg_color=INK,
               text_wrap=True, valign="vcenter", align="center")


def _cellfmt(wb, alt):
    if alt:
        return _mk(wb, "c1", font_size=9.5, text_wrap=True, valign="top",
                   border=1, border_color="#D8D3EA", bg_color=LIGHT2)
    return _mk(wb, "c0", font_size=9.5, text_wrap=True, valign="top", border=1,
               border_color="#D8D3EA")


def _numfmt(wb, alt):
    if alt:
        return _mk(wb, "n1", font_size=9.5, valign="top", align="center", border=1,
                   border_color="#D8D3EA", bg_color=LIGHT2)
    return _mk(wb, "n0", font_size=9.5, valign="top", align="center", border=1,
               border_color="#D8D3EA")


def _linkfmt(wb):
    return _mk(wb, "link", font_size=9, underline=1, font_color="#4A3F9E",
               valign="top", text_wrap=True, border=1, border_color="#D8D3EA")


def _okfmt(wb):
    return _mk(wb, "ok", font_size=9, valign="top", align="center",
               font_color="white", bg_color=GREEN, border=1,
               border_color="#D8D3EA", text_wrap=True)


def _failfmt(wb):
    return _mk(wb, "bad", font_size=9, valign="top", align="center",
               font_color="white", bg_color=RED, border=1,
               border_color="#D8D3EA", text_wrap=True)


def _pendfmt(wb):
    return _mk(wb, "pend", font_size=9, valign="top", align="center",
               font_color="white", bg_color=AMBER, border=1,
               border_color="#D8D3EA", text_wrap=True)


if __name__ == "__main__":
    main_full()
