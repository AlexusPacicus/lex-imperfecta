"""specs/tables.md R21, R23 and "Cycle 2 in detail" item 7: SVGs by hand, deterministic."""
from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

PANEL_WIDTH, PANEL_HEIGHT, TOP, SPAN, MIDDLE = 300, 260, 20, 200, 120          # item 7


def _y(d: int, low: int, high: int) -> float:
    return MIDDLE if high == low else TOP + SPAN * (high - d) / (high - low)


def f3_svg(rows: list[dict], comparisons: list[str]) -> str:
    """Item 7: F3 from f3.csv's rows, one panel per comparison in the given order."""
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{PANEL_WIDTH * len(comparisons)}" '
             f'height="{PANEL_HEIGHT + 40}" font-family="sans-serif" font-size="10">']
    for i, comparison in enumerate(comparisons):
        mine = [r for r in rows if r["comparison"] == comparison]
        pairs = [r for r in mine if r["status"] == "pair"]
        missing = [r for r in mine if r["status"] == "missing"]
        values = [int(r["difference"]) for r in pairs] + [0]
        low, high = min(values), max(values)
        x0 = i * PANEL_WIDTH
        parts.append(f'<g class="panel" data-comparison={quoteattr(comparison)}>')
        parts.append(f'<text class="title" x="{x0 + 10}" y="12">{escape(comparison)}</text>')
        zero = _y(0, low, high)
        parts.append(f'<line class="zero" x1="{x0 + 10}" x2="{x0 + PANEL_WIDTH - 10}" y1="{zero:.2f}" '
                     f'y2="{zero:.2f}" stroke="#000000"/>')
        step = (PANEL_WIDTH - 40) / max(len(pairs), 1)
        for j, r in enumerate(pairs):
            x = x0 + 20 + step * (j + 0.5)
            y = _y(int(r["difference"]), low, high)
            parts.append(f'<circle class="pair" data-block={quoteattr(r["block"])} '
                         f'data-difference={quoteattr(r["difference"])} cx="{x:.2f}" cy="{y:.2f}" r="3" '
                         f'fill="#000000"/>')
            parts.append(f'<text class="label" x="{x:.2f}" y="{y - 5:.2f}">{escape(r["block"])}</text>')
        for j, r in enumerate(missing):
            parts.append(f'<text class="missing" data-block={quoteattr(r["block"])} x="{x0 + 10 + 18 * j}" '
                         f'y="{PANEL_HEIGHT + 20}">{escape(r["block"])}</text>')
        parts.append("</g>")
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


BLUES = ()                                                                   # cycle 6 item 9: ColorBrewer Blues, 9


def heatmap_svg(profiles: list[dict]) -> str:
    """Cycle 6 item 9: the heatmap of `profiles.csv`'s rows (M13)."""
    return ""


def f4_svg(rows: list[dict]) -> str:
    """Cycle 6 item 10: F4 from `f4.csv`'s rows."""
    return ""


BLUES = ("#f7fbff", "#deebf7", "#c6dbef", "#9ecae1", "#6baed6", "#4292c6", "#2171b5", "#08519c",
         "#08306b")                                                          # cycle 6 item 9: ColorBrewer Blues, 9
HEAT_CONDITIONS = ("A", "B-hook", "B-md", "C")                               # the frozen CONDITIONS
CELL, LABEL = 24, 260                                                        # item 9's layout
GRADES = ("A", "B", "C", "D", "F")                                           # item 10: no E


def heatmap_svg(profiles: list[dict]) -> str:
    """Cycle 6 item 9: the heatmap of `profiles.csv`'s rows (M13)."""
    rules, mutants = [], {}
    for r in profiles:
        if r["rule"] not in rules:
            rules.append(r["rule"])
        mutants.setdefault((r["rule"], r["mutant"]), {})[r["condition"]] = r
    count = len(mutants) + 2 * len(rules) + 4
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{LABEL + CELL * 4 + 20}" '
             f'height="{CELL * count + 60}" font-family="sans-serif" font-size="9">']
    for i, c in enumerate(HEAT_CONDITIONS):
        parts.append(f'<text class="condition" x="{LABEL + CELL * i + CELL // 2}" y="12">{escape(c)}</text>')
    y = 20
    for rule in rules:
        parts.append(f'<g class="rule" data-rule={quoteattr(rule)}>')
        parts.append(f'<text class="rule-name" x="0" y="{y + 12}">{escape(rule)}</text>')
        y += CELL
        for (r_rule, mutant), by in mutants.items():
            if r_rule != rule:
                continue
            parts.append(f'<g class="mutant" data-mutant={quoteattr(mutant)}>')
            parts.append(f'<text class="mutant-id" x="0" y="{y + 15}">{escape(mutant)}</text>')
            for i, c in enumerate(HEAT_CONDITIONS):
                row = by.get(c, {})
                k, n = int(row.get("killed", 0) or 0), int(row.get("evaluable", 0) or 0)
                x = LABEL + CELL * i
                if n == 0:
                    parts.append(f'<rect class="cell missing" data-condition={quoteattr(c)} data-k="{k}" data-n="{n}" '
                                 f'x="{x}" y="{y}" width="{CELL}" height="{CELL}" fill="#ffffff" stroke="#999999"/>')
                    parts.append(f'<path class="cross" d="M{x},{y} L{x + CELL},{y + CELL} M{x + CELL},{y} '
                                 f'L{x},{y + CELL}" stroke="#999999"/>')
                else:
                    step = min(8, (9 * k) // n)
                    parts.append(f'<rect class="cell" data-condition={quoteattr(c)} data-k="{k}" data-n="{n}" '
                                 f'data-step="{step}" x="{x}" y="{y}" width="{CELL}" height="{CELL}" '
                                 f'fill="{BLUES[step]}"/>')
                colour = "#ffffff" if n and (9 * k) // n >= 5 else "#000000"
                parts.append(f'<text class="n" x="{x + CELL // 2}" y="{y + 15}" fill="{colour}">{n}</text>')
            parts.append('</g>')
            y += CELL
        parts.append('</g>')
        y += CELL
    parts.append(f'<g class="scale">')
    for s, colour in enumerate(BLUES):
        parts.append(f'<rect class="step" data-step="{s}" x="{LABEL + 12 * s}" y="{y}" width="12" height="12" '
                     f'fill="{colour}"/>')
    parts.append(f'<text x="{LABEL}" y="{y + 24}">0</text><text x="{LABEL + 12 * 9}" y="{y + 24}">1</text>')
    parts.append('</g>')
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def f4_svg(rows: list[dict]) -> str:
    """Cycle 6 item 10: F4 from `f4.csv`'s rows."""
    known = [int(r["visible_text_bytes"]) for r in rows if r["availability"] == "available"
             and r["visible_text_bytes"] != ""]
    high = max(known) if known else 0
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{PANEL_WIDTH * len(HEAT_CONDITIONS)}" '
             f'height="{PANEL_HEIGHT + 60}" font-family="sans-serif" font-size="10">']
    for p, condition in enumerate(HEAT_CONDITIONS):
        mine = [r for r in rows if r["condition"] == condition]
        parts.append(f'<g class="panel" data-condition={quoteattr(condition)} '
                     f'transform="translate({PANEL_WIDTH * p},0)">')
        parts.append(f'<text class="title" x="10" y="12">{escape(condition)}</text>')
        for i, g in enumerate(GRADES):
            parts.append(f'<text class="grade" x="{40 + 40 * i}" y="{TOP + SPAN + 16}">{g}</text>')
        points = {}
        for r in mine:
            if r["availability"] == "available" and r["visible_text_bytes"] != "" and r["grade"] in GRADES:
                key = (r["grade"], int(r["visible_text_bytes"]))
                points[key] = points.get(key, 0) + 1
        for (g, v), n in sorted(points.items(), key=lambda kv: (GRADES.index(kv[0][0]), kv[0][1])):
            x = 40 + 40 * GRADES.index(g)
            y = MIDDLE if high == 0 else TOP + SPAN * (high - v) / high
            parts.append(f'<circle class="point" data-grade="{g}" data-bytes="{v}" data-n="{n}" cx="{x}" '
                         f'cy="{y:.2f}" r="3"/>')
            if n > 1:
                parts.append(f'<text class="multiplicity" x="{x + 5}" y="{y:.2f}">{n}</text>')
        apart = [r for r in mine if not (r["availability"] == "available" and r["visible_text_bytes"] != ""
                                         and r["grade"] in GRADES)]
        for j, r in enumerate(apart):
            parts.append(f'<text class="unknown" data-key={quoteattr(r["key"])} x="10" '
                         f'y="{TOP + SPAN + 32 + 10 * j}">{escape(r["key"])}</text>')
        parts.append('</g>')
    parts.append('</svg>')
    return "\n".join(parts) + "\n"
