"""specs/tables.md R17, R18 and "Cycle 2 in detail" items 4, 8, 9: R4 beside H3, the bytes beside H3, T6."""
from __future__ import annotations

from fractions import Fraction

from tables import describe as D

R4_MEASURES = ("visible_bytes", "output_tokens", "reasoning_tokens")         # item 8
H3_BYTES_MEASURES = ("visible_bytes", "visible_bytes_proposal", "visible_bytes_wrote",
                     "visible_bytes_denied_or_refused", "visible_bytes_rest", "duplication_factor")   # item 8
T6_MEASURES = ("output_tokens", "reasoning_tokens", "input_tokens", "cache_creation_5m_input_tokens",
               "cache_creation_1h_input_tokens", "cache_read_input_tokens", "api_time_ms",
               "rest_of_local_time_ms", "turns")                             # item 9
INJECTED_FIELDS = ("count", "content_bytes", "content_unavailable", "rendered_bytes", "rendered_unavailable")
INJECTED_CATEGORIES = ("announcement", "CLAUDE.md", "hook output", "denial", "reminder")   # extract's, item 9
BESIDE = "H3: the official estimate in t3.csv, unchanged"                     # item 8
R4_BLOCK_COLUMNS = ("level", "decision_date", "block", "c_key", "b_hook_key", "c_classify_commit", "c_score_commit",
                    "b_hook_classify_commit", "b_hook_score_commit", "included", "reasons") + tuple(
    f"{m}_ratio" for m in R4_MEASURES)
R4_COLUMNS = ("level", "decision_date", "measure", "n", "median", "cause", "blocks", "excluded",
              "potential_selection", "beside")
RUN_COLUMNS = ("level", "decision_date", "key", "row", "block", "condition", "measure", "value", "availability",
               "cause")
H3_BYTES_COLUMNS = RUN_COLUMNS + ("classify_commit", "score_commit")
T6_COLUMNS = RUN_COLUMNS + ("within", "classify_commit", "score_commit")
T6_SUMMARY_COLUMNS = ("level", "decision_date", "condition", "measure", "n", "missing", "median", "q1", "q3", "min", "max")
CONDITIONS = ("A", "B-hook", "B-md", "C")


def _m(run: dict, name: str) -> dict:
    found = run["measures"].get(name)
    return found if isinstance(found, dict) else {"value": None, "availability": "unavailable",
                                                  "cause": "not in extract.json"}


def _known(m: dict) -> bool:
    return m.get("availability") == "available"


def r4(runs: list[dict], measures: list[dict], schedule: list[dict], h3_blocks: set, label) -> tuple[list, list]:
    """Item 8: (r4.csv's rows, r4_blocks.csv's rows). `runs` as item 4; `measures` measures.csv's rows;
    `h3_blocks` the blocks of H3's pairs.csv rows; `label` is levels.label."""
    lab = label("R4_ratios")
    by_run = {(r["block"], r["condition"]): r for r in runs}
    by_row = {(m.get("block"), m.get("condition")): m for m in measures}
    ratios = {name: [] for name in R4_MEASURES}
    included, blocks_rows, excluded = [], [], 0
    for b in sorted({int(r["block"]) for r in schedule}):
        b = str(b)
        c, h = by_run.get((b, "C")), by_run.get((b, "B-hook"))
        reasons = []
        if by_row.get((b, "C"), {}).get("valid") != "yes" or c is None:
            reasons.append("C row invalid")
        if by_row.get((b, "B-hook"), {}).get("valid") != "yes" or h is None:
            reasons.append("B-hook row invalid")
        values = {}
        if not reasons:
            for name in R4_MEASURES:
                mc, mh = _m(c, name), _m(h, name)
                for side, m in (("C", mc), ("B-hook", mh)):
                    if not _known(m):
                        reasons.append(f"{name} {m.get('availability')} in {side}")
                if _known(mh) and mh.get("value") == 0:
                    reasons.append(f"{name} 0 in B-hook")
                values[name] = (mc, mh)
        row = dict(lab)
        row.update(block=b, c_key=c["key"] if c else "", b_hook_key=h["key"] if h else "",
                   c_classify_commit=c["classify_commit"] if c else "", c_score_commit=c["score_commit"] if c else "",
                   b_hook_classify_commit=h["classify_commit"] if h else "",
                   b_hook_score_commit=h["score_commit"] if h else "",
                   included="no" if reasons else "yes", reasons="; ".join(reasons))
        for name in R4_MEASURES:
            row[f"{name}_ratio"] = ""
        if reasons:
            excluded += 1
        else:
            included.append(b)
            for name in R4_MEASURES:
                mc, mh = values[name]
                ratio = Fraction(mc["value"]) / Fraction(mh["value"])
                ratios[name].append(ratio)
                row[f"{name}_ratio"] = D.text(ratio)
        blocks_rows.append(row)
    selection = "no" if set(included) == {str(b) for b in h3_blocks} else "yes"
    out = []
    for name in R4_MEASURES:
        row = dict(lab)
        n = len(ratios[name])
        row.update(measure=name, n=str(n),
                   median=D.text(D.quantile(ratios[name], Fraction(1, 2))) if n else D.UNDEFINED,
                   cause="" if n else "no common blocks", blocks=" ".join(included), excluded=str(excluded),
                   potential_selection=selection, beside=BESIDE)
        out.append(row)
    return out, blocks_rows


def _run_row(run: dict, lab: dict, name: str, m: dict) -> dict:
    row = dict(lab)
    row.update(key=run["key"], row=run["row"], block=run["block"], condition=run["condition"], measure=name,
               value=D.text(m.get("value")) if _known(m) else "", availability=str(m.get("availability") or ""),
               cause=str(m.get("cause") or ""))
    return row


def h3_bytes(runs: list[dict], label) -> list[dict]:
    """Item 8: h3_bytes.csv's rows, valid C and B-hook runs in schedule order."""
    out = []
    for run in runs:
        if run["condition"] not in ("C", "B-hook"):
            continue
        for name in H3_BYTES_MEASURES:
            lab = label("visible_bytes" if name == "visible_bytes" else "visible_bytes_split")
            row = _run_row(run, lab, name, _m(run, name))
            row.update(classify_commit=run["classify_commit"], score_commit=run["score_commit"])
            out.append(row)
    return out


def _injected(run: dict) -> list[tuple[str, dict]]:
    total = _m(run, "injected_by_category")
    out = []
    for category in INJECTED_CATEGORIES:
        for field in INJECTED_FIELDS:
            name = f"injected.{category}.{field}"
            if _known(total) and isinstance(total.get("value"), dict):
                entry = total["value"].get(category) or {}
                out.append((name, {"value": entry.get(field, 0), "availability": "available", "cause": None}))
            else:
                out.append((name, {"value": None, "availability": total.get("availability"),
                                   "cause": total.get("cause")}))
    return out


def t6(runs: list[dict], label) -> list[dict]:
    """Item 9: t6.csv's rows, valid runs in schedule order."""
    lab = label("T6")
    out = []
    for run in runs:
        for name, m in [(n, _m(run, n)) for n in T6_MEASURES] + _injected(run):
            row = _run_row(run, lab, name, m)
            row.update(within="output_tokens" if name == "reasoning_tokens" else "",
                       classify_commit=run["classify_commit"], score_commit=run["score_commit"])
            out.append(row)
    return out


def t6_summary(rows: list[dict], label) -> list[dict]:
    """Item 9: t6_summary.csv's rows from t6.csv's rows."""
    lab = label("T6")
    names = list(dict.fromkeys(r["measure"] for r in rows))
    out = []
    for condition in CONDITIONS:
        for name in names:
            values = [Fraction(r["value"]) if r["availability"] == "available" else None
                      for r in rows if r["condition"] == condition and r["measure"] == name]
            s = D.numeric(values)
            row = dict(lab)
            row.update(condition=condition, measure=name, **{k: D.text(v) for k, v in s.items()})
            out.append(row)
    return out
