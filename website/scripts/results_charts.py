"""Charts for the research results pages, rendered from D.RESULTS figure specs.

    figure(name, spec, number) -> HTML

Every chart is plain HTML and CSS: marks are positioned on a percentage scale,
and only the lines of a line chart are an inline SVG (stretched to the plot,
with non-scaling strokes).  Labels therefore stay at reading size at any width,
and the pages still make no external requests.  Each mark carries a title
tooltip, and each chart a table view with the same numbers.  The colours are
the --viz-* tokens in site.css, checked with the dataviz palette validator
against the white chart panel.

Three forms cover the results so far:
  dots   rows of dots on one scale; optional connector (before/after, or two
         conditions), reference lines, a shaded band and small-multiple panels
  lines  one or more series over a numeric x, with optional per-seed dots and
         horizontal reference lines
  heat   a table whose cells are shaded by bins; the table is its own data view
"""

from __future__ import annotations

import html


def e(text) -> str:
    return html.escape(str(text), quote=True)


def _pct(value: float, domain: tuple[float, float]) -> float:
    lo, hi = domain
    return (value - lo) / (hi - lo) * 100.0


def _fmt(spec: dict, value: float, key: str = "value_fmt") -> str:
    return spec.get(key, "{:g}").format(value)


def _classes(spec: dict) -> list[str]:
    return spec.get("classes") or [f"s{i + 1}" for i in range(len(spec["series"]))]


def _legend(names: list[str], classes: list[str], *, shape: str = "dot") -> str:
    if len(names) < 2:
        return ""
    keys = "".join(
        f'<span class="chart-key"><i class="key-{shape} {c}"></i>{e(n)}</span>'
        for n, c in zip(names, classes)
    )
    return f'<div class="chart-legend">{keys}</div>'


def _table(head: list[str], rows: list[list[str]], caption: str) -> str:
    th = "".join(f'<th scope="col">{e(h)}</th>' for h in head)
    body = "".join(
        "<tr>" + f'<th scope="row">{e(r[0])}</th>' + "".join(f'<td class="num">{e(c)}</td>' for c in r[1:]) + "</tr>"
        for r in rows
    )
    return (f'<details class="chart-table"><summary>Show the numbers</summary>'
            f'<div class="table-scroll"><table><caption class="sr-only">{e(caption)}</caption>'
            f'<thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div></details>')


# --------------------------------------------------------------------------
# dots
# --------------------------------------------------------------------------

def _dot_rows(spec: dict, rows: list) -> str:
    domain = spec["domain"]
    classes = _classes(spec)
    single = len(spec["series"]) == 1
    grid = "".join(f'<i class="dp-grid" style="left:{_pct(t, domain):.2f}%"></i>' for t in spec["ticks"])
    refs = "".join(f'<i class="dp-ref" style="left:{_pct(r["at"], domain):.2f}%"></i>'
                   for r in spec.get("refs", []))
    band = ""
    if spec.get("band"):
        a, b = (_pct(v, domain) for v in spec["band"])
        band = f'<i class="dp-band" style="left:{a:.2f}%;width:{b - a:.2f}%"></i>'

    out = []
    if spec.get("refs"):
        labels = "".join(f'<span style="left:{_pct(r["at"], domain):.2f}%">{e(r["label"])}</span>'
                         for r in spec["refs"])
        out.append(f'<div class="dp-row dp-head"><span class="dp-label"></span>'
                   f'<span class="dp-track">{labels}</span><span class="dp-value"></span></div>')
    for label, values in rows:
        marks = band + grid + refs
        if spec.get("link") and len(values) >= 2:
            a, b = sorted(_pct(v, domain) for v in values[:2])
            marks += f'<i class="dp-link" style="left:{a:.2f}%;width:{b - a:.2f}%"></i>'
        # series that are not joined are dodged vertically, so equal values stay visible
        dodge = 0 if single or spec.get("link") else 10
        for i, (name, cls, value) in enumerate(zip(spec["series"], classes, values)):
            tip = f"{label} · {name}: {_fmt(spec, value)}" if not single else f"{label}: {_fmt(spec, value)}"
            offset = (i - (len(values) - 1) / 2) * dodge
            top = f";top:calc(50% + {offset:g}px)" if offset else ""
            marks += (f'<i class="dp-dot {cls}" style="left:{_pct(value, domain):.2f}%{top}" '
                      f'title="{e(tip)}"></i>')
        if single:
            value_text = _fmt(spec, values[0])
        elif spec.get("link"):
            value_text = " → ".join(_fmt(spec, v) for v in values[:2])
        else:
            value_text = ""
        out.append(f'<div class="dp-row"><span class="dp-label">{e(label)}</span>'
                   f'<span class="dp-track">{marks}</span>'
                   f'<span class="dp-value">{e(value_text)}</span></div>')
    ticks = "".join(f'<span style="left:{_pct(t, domain):.2f}%">{e(_fmt(spec, t, "tick_fmt"))}</span>'
                    for t in spec["ticks"])
    out.append(f'<div class="dp-row dp-axis"><span class="dp-label"></span>'
               f'<span class="dp-track">{ticks}</span><span class="dp-value"></span></div>')
    has_values = single or spec.get("link")
    return f'<div class="dotplot{"" if has_values else " dp-novalue"}">' + "".join(out) + "</div>"


def _dots(spec: dict) -> tuple[str, str]:
    classes = _classes(spec)
    legend = _legend(spec["series"], classes)
    if spec.get("panels"):
        panels = "".join(
            f'<div class="chart-panel"><p class="chart-panel-title">{e(p["title"])}</p>{_dot_rows(spec, p["rows"])}</div>'
            for p in spec["panels"]
        )
        body = f'<div class="chart-panels">{panels}</div>'
        rows = [[f'{p["title"]} · {label}'] + [_fmt(spec, v) for v in values]
                for p in spec["panels"] for label, values in p["rows"]]
    else:
        body = _dot_rows(spec, spec["rows"])
        rows = [[label] + [_fmt(spec, v) for v in values] for label, values in spec["rows"]]
    return legend + body, _table([""] + spec["series"], rows, spec["title"])


# --------------------------------------------------------------------------
# lines
# --------------------------------------------------------------------------

def _lines(spec: dict) -> tuple[str, str]:
    xd, yd = spec["x_domain"], spec["y_domain"]
    names = [s["name"] for s in spec["series"]]
    classes = [s.get("cls", f"s{i + 1}") for i, s in enumerate(spec["series"])]

    def at(x, y):
        return _pct(x, xd), _pct(y, yd)

    grid = "".join(f'<i class="lc-grid" style="bottom:{_pct(t, yd):.2f}%"></i>' for t in spec["y_ticks"])
    refs = "".join(
        f'<i class="lc-ref" style="bottom:{_pct(r["at"], yd):.2f}%"><span>{e(r["label"])}</span></i>'
        for r in spec.get("refs", [])
    )
    paths, dots = [], []
    for series, cls in zip(spec["series"], classes):
        pts = " ".join(f"{px:.2f},{100 - py:.2f}" for px, py in (at(x, y) for x, y in zip(spec["x"], series["values"])))
        paths.append(f'<polyline class="{cls}" points="{pts}"/>')
        for x, y in zip(spec["x"], series["values"]):
            px, py = at(x, y)
            tip = f'{series["name"]} · {x}: {_fmt(spec, y)}' if len(names) > 1 else f'{x}: {_fmt(spec, y)}'
            dots.append(f'<i class="lc-dot {cls}" style="left:{px:.2f}%;bottom:{py:.2f}%" title="{e(tip)}"></i>')
    seeds = []
    for x, values in zip(spec["x"], spec.get("seeds", [])):
        for i, y in enumerate(values):
            px, py = at(x, y)
            seeds.append(f'<i class="lc-seed" style="left:{px:.2f}%;bottom:{py:.2f}%" '
                         f'title="{e(f"{x} · seed {i + 1}: {_fmt(spec, y)}")}"></i>')
    svg = ('<svg class="lc-lines" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">'
           + "".join(paths) + "</svg>")
    yticks = "".join(f'<span style="bottom:{_pct(t, yd):.2f}%">{e(f"{t:g}")}</span>' for t in spec["y_ticks"])
    xticks = "".join(f'<span style="left:{_pct(t, xd):.2f}%">{e(f"{t:g}")}</span>' for t in spec["x_ticks"])
    legend_names, legend_classes = list(names), list(classes)
    if spec.get("seeds"):
        legend_names.append("Single seeds")
        legend_classes.append("seed")
    body = (_legend(legend_names, legend_classes)
            + f'<div class="linechart"><p class="lc-ylabel">{e(spec["y_label"])}</p>'
            f'<div class="lc-frame"><div class="lc-yticks">{yticks}</div>'
            f'<div class="lc-plot">{grid}{refs}{svg}{"".join(seeds)}{"".join(dots)}</div>'
            f'<div class="lc-xticks">{xticks}</div></div>'
            f'<p class="lc-xlabel">{e(spec["x_label"])}</p></div>')

    table_x = spec.get("table_x", spec["x"])
    table_series = spec.get("table_series", [s["values"] for s in spec["series"]])
    head = [spec["x_label"]] + names + (["Seeds"] if spec.get("seeds") else [])
    rows = []
    for i, x in enumerate(table_x):
        row = [f"{x:g}"] + [_fmt(spec, values[i]) for values in table_series]
        if spec.get("seeds"):
            row.append(", ".join(_fmt(spec, v) for v in spec["seeds"][i]))
        rows.append(row)
    for r in spec.get("refs", []):
        rows.append([r["label"].split(" · ")[0]] + [_fmt(spec, r["at"])] + [""] * (len(head) - 2))
    return body, _table(head, rows, spec["title"])


# --------------------------------------------------------------------------
# heat
# --------------------------------------------------------------------------

def _heat(spec: dict) -> tuple[str, str]:
    bins = spec["bins"]

    def shade(value: float) -> int:
        return next(i for i, (lower, _) in enumerate(bins) if value >= lower - 1e-9)

    head = "".join(f'<th scope="col">{e(c)}</th>' for c in spec["columns"])
    body = []
    for label, values in spec["rows"]:
        cells = "".join(
            f'<td class="h{shade(v)}" title="{e(f"{col} · {label}: {_fmt(spec, v)}")}">{e(_fmt(spec, v))}</td>'
            for col, v in zip(spec["columns"], values)
        )
        body.append(f'<tr><th scope="row">{e(label)}</th>{cells}</tr>')
    keys = "".join(f'<span class="chart-key"><i class="key-cell h{i}"></i>{e(text)}</span>'
                   for i, (_, text) in enumerate(bins))
    table = (f'<div class="chart-legend">{keys}</div>'
             f'<p class="chart-hint">Scroll sideways to see all {len(spec["columns"])} columns.</p>'
             f'<div class="table-scroll"><table class="heat"><caption class="sr-only">{e(spec["title"])}</caption>'
             f'<thead><tr><th scope="col"><span class="sr-only">Axis</span></th>{head}</tr></thead>'
             f'<tbody>{"".join(body)}</tbody></table></div>')
    return table, ""


RENDER = {"dots": _dots, "lines": _lines, "heat": _heat}


def figure(name: str, spec: dict, number: int) -> str:
    body, table = RENDER[spec["type"]](spec)
    return f"""<figure class="chart chart-{e(spec['type'])}" id="figure-{e(name)}">
  <figcaption class="chart-title"><span>Figure {number}</span> {e(spec['title'])}</figcaption>
  {body}
  <p class="chart-note">{e(spec['note'])}</p>
  {table}
</figure>"""
