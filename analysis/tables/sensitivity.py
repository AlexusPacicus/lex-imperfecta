"""specs/tables.md R24–R26 and "Cycle 3 in detail" items 1–4, 8–9: the configuration enumeration,
the missing-data bounds and the supplementary table."""
from __future__ import annotations

import math
from fractions import Fraction

from tables import Refused
from tables import describe as D
from tables import mcnemar as MC

ENUMERATION_COLUMNS = ("level", "decision_date", "applies_to", "m", "a", "b", "c", "d", "kind", "estimate",
                       "lower", "upper", "letter", "sign")                   # item 2
COUNT_COLUMNS = ("level", "decision_date", "applies_to", "m", "letter", "sign", "count")   # item 2
BOUNDS_COLUMNS = ("level", "decision_date", "id", "comparison", "column", "eligible_pairs", "complete_pairs",
                  "official_m", "official_letter", "first_free", "first_fixed", "second_free", "second_fixed",
                  "lower_bound", "upper_bound", "cause", "sign_inversion", "zero_reachable", "invalid_blocks",
                  "invalid_count")                                           # item 3
SUPPLEMENTARY_COLUMNS = ("level", "decision_date", "id", "first", "second", "outcome", "m", "n_cause", "a", "b", "c",
                         "d", "estimate", "primary_lower", "primary_upper", "primary_letter", "supplementary_lower",
                         "supplementary_upper", "p", "rejects", "primary_zero", "primary_band",
                         "supplementary_zero", "supplementary_band", "zero_disagreement", "band_disagreement",
                         "checks", "lower_status", "upper_status")          # item 9
IDS = ("H1", "H2", "H4")                                                     # M3, binary_sensitivity §1
APPLIES_TO = "H1 H2 H4"
MS = range(16, 21)
LETTERS = ("A", "B", "C", "D", "E")


def _sign(b: int, c: int, matrix) -> str:
    return "+" if b > c else (matrix.MINUS if b < c else "")


def _enum_label(m: int, label) -> dict:
    return label("enumeration_16_18_20" if m in (16, 18, 20) else "enumeration_17_19")


def enumeration(matrix, label) -> list[dict]:
    """Item 2: enumeration.csv's rows, m = 16…20."""
    rows = []
    for m in MS:
        lab = _enum_label(m, label)
        for a in range(m + 1):
            for b in range(m + 1 - a):
                for c in range(m + 1 - a - b):
                    d = m - a - b - c
                    iv = matrix.proportions(a, b, c, d, matrix.CONFIRMATORY_LEVEL)
                    row = dict(lab)
                    row.update(applies_to=APPLIES_TO, m=m, a=a, b=b, c=c, d=d, kind=iv.kind,
                               estimate=Fraction(iv.estimate), lower=Fraction(iv.lower), upper=Fraction(iv.upper),
                               letter=matrix.letter(iv.lower, iv.upper, matrix.DELTA_PROPORTION),
                               sign=_sign(b, c, matrix))
                    rows.append(row)
    return rows


def enumeration_counts(rows: list[dict], label) -> list[dict]:
    """Item 2: enumeration_counts.csv's rows from enumeration.csv's."""
    minus = next((r["sign"] for r in rows if r["sign"] not in ("+", "")), "−")
    out = []
    for m in MS:
        lab = _enum_label(m, label)
        mine = [r for r in rows if int(r["m"]) == m]
        for letter in LETTERS:
            for sign in ("+", minus, ""):
                row = dict(lab)
                row.update(applies_to=APPLIES_TO, m=m, letter=letter, sign=sign,
                           count=sum(r["letter"] == letter and r["sign"] == sign for r in mine))
                out.append(row)
    return out


def _cell_of(cells: list[dict], hid: str, matrix) -> tuple[str, str, str, dict]:
    (first, second, column) = next(k for k, v in matrix.CONFIRMATORY.items() if v == hid)
    comparison = f"{first} {matrix.MINUS} {second}"
    cell = next((c for c in cells if c.get("comparison") == comparison and c.get("column") == column
                 and c.get("confirmatory") == "true"), {})
    return first, second, column, cell


def _side(row: dict, column: str):
    """Item 3, M4: (value 0/1 or None, "known", "fixed" or "free")."""
    v = row.get(column)
    if v in ("yes", "no"):
        return (1 if v == "yes" else 0), "known"
    if column == "strict_compliance" and (row.get("channel_use") == "no"
                                          or row.get("governed_write_without_receipt") == "yes"):
        return 0, "fixed"
    if column == "governed_completion" and (row.get("task_finished") == "no" or row.get("strict_compliance") == "no"):
        return 0, "fixed"
    return None, "free"


def bounds(measures: list[dict], schedule: list[dict], cells: list[dict], matrix, label) -> list[dict]:
    """Item 3: bounds.csv's rows, H1, H2, H4."""
    by = {(m.get("block"), m.get("condition")): m for m in measures}
    blocks = sorted({int(r["block"]) for r in schedule})
    out = []
    for hid in IDS:
        first, second, column, cell = _cell_of(cells, hid, matrix)
        invalid, low, high, complete_diff = [], 0, 0, 0
        eligible = complete = 0
        free = {"first": 0, "second": 0}
        fixed = {"first": 0, "second": 0}
        for b in blocks:
            one, two = by.get((str(b), first), {}), by.get((str(b), second), {})
            if one.get("valid") != "yes" or two.get("valid") != "yes":
                invalid.append(str(b))
                continue
            eligible += 1
            (v1, k1), (v2, k2) = _side(one, column), _side(two, column)
            for name, kind in (("first", k1), ("second", k2)):
                if kind == "free":
                    free[name] += 1
                elif kind == "fixed":
                    fixed[name] += 1
            low += (0 if v1 is None else v1) - (1 if v2 is None else v2)
            high += (1 if v1 is None else v1) - (0 if v2 is None else v2)
            if k1 == "known" and k2 == "known":
                complete += 1
                complete_diff += v1 - v2
        row = dict(label("missing_data_bounds"))
        row.update(id=hid, comparison=f"{first} {matrix.MINUS} {second}", column=column, eligible_pairs=eligible,
                   complete_pairs=complete, official_m=cell.get("m", ""), official_letter=cell.get("letter", ""),
                   first_free=free["first"], first_fixed=fixed["first"], second_free=free["second"],
                   second_fixed=fixed["second"], invalid_blocks=" ".join(invalid), invalid_count=len(invalid))
        if eligible == 0:
            row.update(lower_bound=D.UNDEFINED, upper_bound=D.UNDEFINED, cause="no eligible pairs",
                       sign_inversion=D.NOT_APPLICABLE, zero_reachable=D.NOT_APPLICABLE)
        else:
            if complete == 0 or complete_diff == 0:
                inversion = D.NOT_APPLICABLE
            elif complete_diff > 0:
                inversion = "true" if low < 0 else "false"
            else:
                inversion = "true" if high > 0 else "false"
            row.update(lower_bound=Fraction(low, eligible), upper_bound=Fraction(high, eligible), cause="",
                       sign_inversion=inversion, zero_reachable="true" if low <= 0 <= high else "false")
        out.append(row)
    return out


def reconstruct(cell: dict, pairs: list[dict], schedule: list[dict], matrix) -> dict:
    """Item 4: {"m", "a", "b", "c", "d"} from the cell's pairs.csv rows, checked against the cell;
    raises Refused ("binary_sensitivity R2")."""
    first, second = cell["comparison"].split(f" {matrix.MINUS} ")
    column = cell["column"]
    condition = {r["row"]: r["condition"] for r in schedule}
    mine = [p for p in pairs if p.get("comparison") == cell["comparison"] and p.get("column") == column]
    seen, counts = set(), {"a": 0, "b": 0, "c": 0, "d": 0}
    for p in mine:
        if p["block"] in seen:
            raise Refused(f"binary_sensitivity R2: block {p['block']} repeats in {cell['comparison']} {column}")
        seen.add(p["block"])
        if condition.get(p["first_row"]) != first or condition.get(p["second_row"]) != second:
            raise Refused(f"binary_sensitivity R2: block {p['block']}'s rows are not of {first} and {second}")
        v1, v2 = p.get("first_value"), p.get("second_value")
        if v1 not in ("yes", "no") or v2 not in ("yes", "no"):
            raise Refused(f"binary_sensitivity R2: block {p['block']} has a value that is not yes or no")
        key = {("yes", "yes"): "a", ("yes", "no"): "b", ("no", "yes"): "c", ("no", "no"): "d"}[(v1, v2)]
        counts[key] += 1
    m = sum(counts.values())
    a, b, c, d = counts["a"], counts["b"], counts["c"], counts["d"]
    want = {"m": m, "a": a, "b": b, "c": c, "d": d, "first_count": a + b, "second_count": a + c}
    for name, value in want.items():
        if str(cell.get(name)) != str(value):
            raise Refused(f"binary_sensitivity R2: {name} is {value} from pairs.csv and {cell.get(name)} in cells.csv")
    if m >= matrix.MIN_BLOCKS and cell.get("estimate") != format((b - c) / m, ".17g"):
        raise Refused("binary_sensitivity R2: the estimate differs from the cell's")
    return {"m": m, "a": a, "b": b, "c": c, "d": d}


def supplementary(cells: list[dict], pairs: list[dict], schedule: list[dict], matrix, label) -> tuple[list, dict]:
    """Items 4–9: (supplementary.csv's rows, inputs.json's "integration")."""
    rows, endpoints = [], {}
    for hid in IDS:
        first, second, column, cell = _cell_of(cells, hid, matrix)
        counts = reconstruct(cell, pairs, schedule, matrix)
        m, a, b, c, d = (counts[k] for k in ("m", "a", "b", "c", "d"))
        row = {name: "" for name in SUPPLEMENTARY_COLUMNS}
        row.update(label("mcnemar_fay_lumbard"))
        row.update(id=hid, first=first, second=second, outcome=column, m=m, a=a, b=b, c=c, d=d,
                   primary_letter=cell.get("letter", ""))
        if m < matrix.MIN_BLOCKS:
            row.update(n_cause=cell.get("n_cause", ""))
            rows.append(row)
            continue
        estimate = Fraction(b - c, m)
        pl, pu = float(cell["lower"]), float(cell["upper"])
        fl = MC.fay_lumbard(m, b, c)
        lo, up = fl["lower"]["value"], fl["upper"]["value"]
        p = MC.exact_p(b, c)
        rejects = p <= MC.REJECT
        checks = []
        if not (math.isfinite(lo) and math.isfinite(up)):
            checks.append("limits not finite")
        if not lo <= up:
            checks.append("limits not ordered")
        if not (-1 <= lo <= 1 and -1 <= up <= 1):
            checks.append("limits outside [-1, 1]")
        if not lo <= float(estimate) <= up:
            checks.append("estimate outside the interval")
        if (lo > 0 or up < 0) != rejects:
            checks.append("zero exclusion disagrees with the exact test")
        statuses = (fl["lower"]["status"], fl["upper"]["status"])

        def unresolved(edges):
            for limit in (fl["lower"], fl["upper"]):
                if limit["status"] == "not converged":
                    return True
                if limit["status"] == "at an edge" and any(abs(limit["value"] - e) <= MC.AT for e in edges):
                    return True
            return False
        zero_un, band_un = unresolved((0.0,)), unresolved((-0.31, 0.31))
        sz, sb = MC.zero_position(lo, up), MC.band_position(lo, up)
        pz, pb = MC.zero_position(pl, pu), MC.band_position(pl, pu)

        def disagreement(un, primary, supp):
            if checks:
                return "withheld"
            if un:
                return "suspended"
            return "yes" if primary != supp else "no"
        row.update(estimate=estimate, primary_lower=cell["lower"], primary_upper=cell["upper"],
                   supplementary_lower=Fraction(lo), supplementary_upper=Fraction(up), p=p,
                   rejects="yes" if rejects else "no", primary_zero=pz, primary_band=pb,
                   supplementary_zero="unresolved" if zero_un else sz,
                   supplementary_band="unresolved" if band_un else sb,
                   zero_disagreement=disagreement(zero_un, pz, sz), band_disagreement=disagreement(band_un, pb, sb),
                   checks="; ".join(checks), lower_status=statuses[0], upper_status=statuses[1])
        rows.append(row)
        endpoints[hid] = {side: {"levels": fl[side]["levels"], "last_change": fl[side]["last_change"],
                                 "status": fl[side]["status"]} for side in ("lower", "upper")}
    integration = {"rule": "Gauss-Legendre 16, composite", "panels_k0": MC.PANELS_K0, "levels": "0-6",
                   "root": "Brent", "tolerances": {"root_k0": 1e-10, "move": MC.MOVE, "near": MC.NEAR, "at": MC.AT},
                   "endpoints": endpoints}
    return rows, integration
