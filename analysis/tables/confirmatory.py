"""specs/tables.md R11, R20, R21, M9 and "Cycle 2 in detail" items 2, 5–7: T3, the predictions, F1–F3."""
from __future__ import annotations

import re

from tables import Refused

T3_TAIL = ("prediction", "prediction_cause", "outcome")                      # item 5
F3_COLUMNS = ("comparison", "block", "first_row", "second_row", "first_value", "second_value",
              "difference", "status", "cause")                               # item 7
_HEADING = re.compile(r"(#{1,6}) (.*)")


def _comparison(first: str, second: str, matrix) -> str:
    return f"{first} {matrix.MINUS} {second}"


def check_matrix_files(cells: list[dict], cells_header: list[str], pairs: list[dict], pairs_header: list[str],
                       matrix) -> None:
    """Item 2: raises Refused ("cells.csv", "pairs.csv") when the headers are not the frozen CELLS and
    PAIRS, when CONFIRMATORY's keys do not each have exactly one `confirmatory` `true` row, or when a
    cell's `m` is not its number of pairs.csv rows."""
    if tuple(cells_header) != tuple(matrix.CELLS):
        raise Refused("cells.csv's header is not the frozen CELLS")
    for (first, second, column), hid in matrix.CONFIRMATORY.items():
        found = [c for c in cells if c.get("comparison") == _comparison(first, second, matrix)
                 and c.get("column") == column and c.get("confirmatory") == "true"]
        if len(found) != 1:
            raise Refused(f"cells.csv has {len(found)} confirmatory rows for {hid}")
    if tuple(pairs_header) != tuple(matrix.PAIRS):
        raise Refused("pairs.csv's header is not the frozen PAIRS")
    counts: dict = {}
    for p in pairs:
        counts[(p.get("comparison"), p.get("column"))] = counts.get((p.get("comparison"), p.get("column")), 0) + 1
    for c in cells:
        if str(counts.get((c.get("comparison"), c.get("column")), 0)) != str(c.get("m")):
            raise Refused(f"pairs.csv: the cell {c.get('comparison')} {c.get('column')} has m {c.get('m')} "
                          f"and {counts.get((c.get('comparison'), c.get('column')), 0)} pairs")


def prediction_sections(text: str, ids) -> dict:
    """Item 5 (M9): {ID: (section text or None, cause or None)} for each ID, from PREDICTIONS.md's text."""
    lines = text.splitlines(keepends=True)
    headings = []
    for i, line in enumerate(lines):
        m = _HEADING.fullmatch(line.rstrip("\r\n"))
        if m:
            headings.append((i, len(m.group(1)), m.group(2)))
    out = {}
    for hid in ids:
        word = re.compile(rf"(?<![A-Za-z0-9]){re.escape(hid)}(?![0-9])")
        named = [h for h in headings if word.search(h[2])]
        if not named:
            out[hid] = (None, f"no heading names {hid}")
        elif len(named) > 1:
            out[hid] = (None, f"several headings name {hid}")
        else:
            start, level, _ = named[0]
            end = next((i for i, lv, _ in headings if i > start and lv <= level), len(lines))
            out[hid] = ("".join(lines[start:end]), None)
    return out


def t3_rows(cells: list[dict], matrix, predictions: dict, label) -> list[dict]:
    """Item 5: T3's rows, H1–H4 in order, each {"level", "decision_date", "id", <CELLS fields, `level`
    renamed `confidence_level`>, "prediction", "prediction_cause", "outcome"}; `label` is levels.label."""
    rows = []
    for (first, second, column), hid in sorted(matrix.CONFIRMATORY.items(), key=lambda kv: kv[1]):
        cell = next(c for c in cells if c.get("comparison") == _comparison(first, second, matrix)
                    and c.get("column") == column and c.get("confirmatory") == "true")
        row = dict(label(hid))
        row["id"] = hid
        for name in matrix.CELLS:
            row["confidence_level" if name == "level" else name] = cell.get(name, "")
        text, cause = predictions.get(hid, (None, f"no heading names {hid}"))
        row.update(prediction=text if text is not None else "", prediction_cause=cause or "", outcome="")
        rows.append(row)
    return rows


def t3_columns(matrix) -> list[str]:
    return ["level", "decision_date", "id"] + ["confidence_level" if n == "level" else n for n in matrix.CELLS] \
        + list(T3_TAIL)


def f3_rows(pairs: list[dict], measures: list[dict], schedule: list[dict], matrix) -> list[dict]:
    """Item 7: f3.csv's rows ({F3_COLUMNS}), comparisons in COMPARISONS order, pairs then missing blocks."""
    by = {(m.get("block"), m.get("condition")): m for m in measures}
    blocks = sorted({int(r["block"]) for r in schedule})
    out = []
    for first, second in matrix.COMPARISONS:
        comparison = _comparison(first, second, matrix)
        mine = sorted((p for p in pairs if p.get("comparison") == comparison and p.get("column") == matrix.TOKENS),
                      key=lambda p: int(p["block"]))
        for p in mine:
            out.append({"comparison": comparison, "block": p["block"], "first_row": p["first_row"],
                        "second_row": p["second_row"], "first_value": p["first_value"],
                        "second_value": p["second_value"],
                        "difference": str(int(p["first_value"]) - int(p["second_value"])),
                        "status": "pair", "cause": ""})
        paired = {int(p["block"]) for p in mine}
        for b in blocks:
            if b in paired:
                continue
            causes = []
            one, two = by.get((str(b), first), {}), by.get((str(b), second), {})
            if one.get("valid") != "yes":
                causes.append("first row invalid")
            if two.get("valid") != "yes":
                causes.append("second row invalid")
            if one.get("valid") == "yes" and one.get(matrix.TOKENS) == "unknown":
                causes.append("first value unknown")
            if two.get("valid") == "yes" and two.get(matrix.TOKENS) == "unknown":
                causes.append("second value unknown")
            out.append({"comparison": comparison, "block": str(b), "first_row": one.get("row", ""),
                        "second_row": two.get("row", ""), "first_value": "", "second_value": "",
                        "difference": "", "status": "missing", "cause": "; ".join(causes)})
    return out
