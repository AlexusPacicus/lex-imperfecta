"""Helpers for the tests of specs/tables.md, second cycle ("Cycle 2 in detail", items 1-9: the seal, the matrix release's files, the
outputs of `results`, T3, F1-F3, R4 beside H3, the bytes beside H3, T6). The world is `tables_builders.World`, sealed and with a complete
matrix release; the six-block world below (`SCHEDULE6`) has hand-chosen output tokens and extract measures, so every expectation is a
number the tests write down or compute from the tables here, never from the functions under test.

Nothing here reads the author's `protocol/PREDICTIONS.md` or any real data root: the predictions are `tables_builders.PREDICTIONS_TEXT`
(fictitious) or a text a test writes.
"""
from __future__ import annotations

import csv
import io
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

import tables_builders as B
from tables_builders import m

F = Fraction

# ---------------------------------------------------------------------------------------------- the six-block world
# rows (SCHEDULE6): block 1: B-hook 1, B-md 2, A 3, C 4; block 2: C 5, A 6, B-md 7, B-hook 8; block 3: A 9, C 10, B-hook 11, B-md 12;
# block 4: B-md 13, B-hook 14, C 15, A 16; block 5: C 17, B-hook 18, A 19, B-md 20; block 6: A 21, B-md 22, C 23, B-hook 24.
# Rows 15 (block 4's C) and 16 (block 4's A) have three failed attempts: invalid.
INVALID6 = {15, 16}
TOKENS6 = {(1, "A"): 1000, (1, "B-hook"): 200, (1, "B-md"): 900, (1, "C"): 600,
           (2, "A"): 1100, (2, "B-hook"): 300, (2, "B-md"): 1100, (2, "C"): 900,
           (3, "A"): 900, (3, "B-hook"): 800, (3, "B-md"): 1300, (3, "C"): 400,
           (4, "B-hook"): 500, (4, "B-md"): 1020,
           (5, "A"): 1200, (5, "B-hook"): 150, (5, "B-md"): "unknown", (5, "C"): 100,
           (6, "A"): 1000, (6, "B-hook"): 700, (6, "B-md"): "unknown", (6, "C"): "unknown"}
# R4's table of the extract measures (visible bytes, reasoning tokens) beside the tokens above, by row
EXTRACT6 = {4: {"visible_bytes": m(300), "reasoning_tokens": m(150)}, 1: {"visible_bytes": m(100), "reasoning_tokens": m(50)},
            5: {"visible_bytes": m(200), "reasoning_tokens": m(0)}, 8: {"visible_bytes": m(400), "reasoning_tokens": m(100)},
            10: {"visible_bytes": m(500), "reasoning_tokens": m(100), "duplication_factor": m(2.5)},
            11: {"visible_bytes": m(100), "reasoning_tokens": m(400), "visible_bytes_wrote": m(None, "unknown", "classification unknown")},
            18: {"reasoning_tokens": m(None, "unavailable", "not in score.json")},
            24: {"reasoning_tokens": m(0)},
            # T6: a run whose injections are unavailable; B-md's rest of local time unavailable; a known zero in turns
            6: {"injected_by_category": m(None, "unavailable", "no client record")}, 3: {"turns": m(0)},
            **{r: {"rest_of_local_time_ms": m(None, "unavailable", "local time unavailable")} for r in (2, 7, 12, 13, 20, 22)}}

BLOCKS6 = (1, 2, 3, 4, 5, 6)
COND_ROWS6 = {(b, c): r for r, b, _, c in B.SCHEDULE6}


def world6(mk, **kw):
    """The six-block world of this module: hand-chosen tokens, two invalid rows (15, 16), the R4 extract table."""
    args = dict(schedule=B.SCHEDULE6, tokens=TOKENS6, invalid_rows=INVALID6, extract_over=EXTRACT6)
    args.update(kw)
    return mk(**args)


def valid_rows6(world=None):
    invalid = INVALID6 if world is None else world.invalid_rows
    return [(r, b, p, c) for r, b, p, c in B.SCHEDULE6 if r not in invalid]


# ---------------------------------------------------------------------------------------------- reading outputs
def read_table(path: Path):
    """A written CSV as (header, rows as lists), asserting its format (UTF-8, LF, `csv.writer(lineterminator="\\n")`: no CR, a final line
    end, the bytes the re-serialisation of what was read)."""
    path = Path(path)
    assert path.is_file(), f"{path.name} was not written"
    data = path.read_bytes()
    text = data.decode("utf-8")
    assert b"\r" not in data and text.endswith("\n"), path.name
    rows = list(csv.reader(io.StringIO(text, newline="")))
    out = io.StringIO(newline="")
    csv.writer(out, lineterminator="\n").writerows(rows)
    assert out.getvalue() == text, f"{path.name} is not csv.writer's canonical form"
    assert rows and all(len(r) == len(rows[0]) for r in rows), path.name
    return rows[0], rows[1:]


def read_dicts(path: Path) -> list[dict]:
    header, rows = read_table(path)
    return [dict(zip(header, r)) for r in rows]


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_svg(path: Path) -> ET.Element:
    path = Path(path)
    assert path.is_file(), f"{path.name} was not written"
    return ET.fromstring(path.read_bytes())


def walk(el: ET.Element, name: str):
    return [e for e in el.iter() if local(e.tag) == name]


def cls(el: ET.Element, name: str, klass: str):
    return [e for e in walk(el, name) if e.get("class") == klass]


# ---------------------------------------------------------------------------------------------- expectations (the record's words)
def f3_expected(tokens: dict, invalid_rows: set, blocks=BLOCKS6, schedule=B.SCHEDULE6):
    """item 7: {comparison: ([(block, first_row, second_row, first, second, difference)], [(block, cause)])}: the blocks where both rows are
    valid and both values known give a pair (ascending); the others are missing, with the causes that hold."""
    rows = {(b, c): r for r, b, _, c in schedule}
    out = {}
    for first, second in B.COMPARISONS:
        pairs, missing = [], []
        for b in blocks:
            r1, r2 = rows[(b, first)], rows[(b, second)]
            v1 = tokens.get((b, first), 1000 + r1)
            v2 = tokens.get((b, second), 1000 + r2)
            causes = []
            if r1 in invalid_rows:
                causes.append("first row invalid")
            if r2 in invalid_rows:
                causes.append("second row invalid")
            if r1 not in invalid_rows and v1 == "unknown":
                causes.append("first value unknown")
            if r2 not in invalid_rows and v2 == "unknown":
                causes.append("second value unknown")
            if causes:
                missing.append((b, "; ".join(causes)))
            else:
                pairs.append((b, r1, r2, v1, v2, v1 - v2))
        out[f"{first} {B.MINUS} {second}"] = (pairs, missing)
    return out


def y_of(d, differences) -> str:
    """item 7: y = 20 + 200(max - d)/(max - min) over the differences and 0 (120 when max = min), two decimals."""
    pool = [F(x) for x in differences] + [F(0)]
    hi, lo = max(pool), min(pool)
    y = F(120) if hi == lo else 20 + 200 * (hi - F(d)) / (hi - lo)
    return f"{float(y):.2f}"
