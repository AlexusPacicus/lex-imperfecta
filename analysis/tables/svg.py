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
