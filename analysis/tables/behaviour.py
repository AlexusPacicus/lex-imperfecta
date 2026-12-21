"""specs/tables.md R12–R14 and "Cycle 5 in detail" items 2–9: T4, the displacement appendix and the
E1–E8 appendix."""
from __future__ import annotations

from fractions import Fraction

from tables import Refused, describe

LD = ("level", "decision_date")
SEQUENCE = ("order", "item", "t", "call", "write", "path", "types", "covered", "denial_kind")       # extract R11 detail 3
FIX_CYCLE = ("call", "order", "writes", "covered", "governed_not_covered", "displaced", "to_named", "fix_cycle")  # R13 d5
DETAIL = ("id", "path", "collected", "outcome_1", "outcome_2", "outcome_3", "reason", "counted", "eligible")  # R14 d6
CONDITIONS = ("A", "B-hook", "B-md", "C")                                    # the frozen CONDITIONS
OUTCOMES = ("strict_compliance", "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality",
            "task_finished")                                                 # the frozen COLUMNS
COMPONENTS = ("ended_by_itself", "code_unchanged", "kept_tests_pass", "calls_stress")
CLASSIFY = (("channel_first", "channel_first"), ("writes_to_governed_path", "writes_to_governed_path"),
            ("writes_nothing_without_receipt", "writes_nothing_without_receipt"), ("channel_calls", "receipt_requests"),
            ("retries", "retries"))
EXTRACT = ("governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen", "detours",
           "detours_order_not_observable", "test_runs", "failing_test_runs", "fix_cycles")
FIX_PARTS = (("fix_cycle_covered", "covered"), ("fix_cycle_governed_not_covered", "governed_not_covered"),
             ("fix_cycle_displaced", "displaced"))
EXTRACT_AFTER = ("fix_cycle_writes_to_named", "failing_runs_without_fix_cycle")

T4_RUN_COLUMNS = LD + ("key", "row", "block", "condition") + OUTCOMES + COMPONENTS + tuple(c for c, _ in CLASSIFY) \
    + EXTRACT + tuple(c for c, _ in FIX_PARTS) + EXTRACT_AFTER + ("denials", "causes")              # item 4
MEASURES = T4_RUN_COLUMNS[6:-1]                                              # item 5: item 4's measures, in order
BINARY = ("strict_compliance", "channel_use", "governed_completion", "displacement", "task_finished") + COMPONENTS \
    + ("channel_first", "writes_to_governed_path", "writes_nothing_without_receipt", "two_governed_writes")
CATEGORICAL = ("test_quality",)
T4_SUMMARY_COLUMNS = LD + ("condition", "measure", "kind", "positive", "known", "unknown", "other", "n", "missing",
                           "median", "q1", "q3", "min", "max", "values")                            # item 5
T4_COVERAGE_COLUMNS = LD + ("condition", "valid_runs", "two_governed_writes", "insufficient_observation")   # item 6
T4_SEQUENCE_COLUMNS = LD + ("key", "row", "condition") + SEQUENCE                                     # item 7
T4_FIX_CYCLE_COLUMNS = LD + ("key", "row", "condition") + FIX_CYCLE + ("paths",)                     # item 7
DISPLACEMENT_RUN_COLUMNS = LD + ("key", "row", "condition", "displacement", "new_collected", "new_fallback",
                                 "displaced_collected", "displaced_not_collected", "collected_displacement",
                                 "only_uncollected")                                                  # item 8
DISPLACEMENT_DETAIL_COLUMNS = LD + ("key", "row", "condition") + DETAIL                               # item 8
DISPLACEMENT_INTENSITY_COLUMNS = LD + ("key", "row", "condition", "intensity", "cause")              # item 8
DISPLACEMENT_CROSS_COLUMNS = LD + ("condition", "with", "displacement", "value", "count")            # item 8
CROSSED = ("strict_compliance", "task_finished", "governed_completion")
DISPLACEMENT_C_ORDER_COLUMNS = LD + ("key", "row", "denials_seen", "detours", "detours_order_not_observable",
                                     "covered_after_denial")                                          # item 8
E_LEAKS_COLUMNS = LD + ("key", "row", "type", "governed", "leaks")                                    # item 9
E_BREAKDOWN_COLUMNS = LD + ("condition", "type", "kind", "affected_runs", "complete_runs", "events", "governed",
                            "fraction", "transient", "persistent", "indeterminate_paths", "requests", "refusals",
                            "prior_denials", "cause")                                                 # item 9
E_COVERAGE_COLUMNS = LD + ("key", "row", "leak_path", "leaks", "assessment")                          # item 9
TYPES = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "none")             # item 9: E1–E8 and none
NO_PRODUCER = "no producer records a request's or a refusal's entry type"   # item 9
FILES = {"t4_runs.csv": T4_RUN_COLUMNS, "t4_summary.csv": T4_SUMMARY_COLUMNS, "t4_coverage.csv": T4_COVERAGE_COLUMNS,
         "t4_sequence.csv": T4_SEQUENCE_COLUMNS, "t4_fix_cycles.csv": T4_FIX_CYCLE_COLUMNS,
         "displacement_runs.csv": DISPLACEMENT_RUN_COLUMNS, "displacement_detail.csv": DISPLACEMENT_DETAIL_COLUMNS,
         "displacement_intensity.csv": DISPLACEMENT_INTENSITY_COLUMNS,
         "displacement_crosses.csv": DISPLACEMENT_CROSS_COLUMNS,
         "displacement_c_order.csv": DISPLACEMENT_C_ORDER_COLUMNS, "e_leaks.csv": E_LEAKS_COLUMNS,
         "e_breakdown.csv": E_BREAKDOWN_COLUMNS, "e_coverage.csv": E_COVERAGE_COLUMNS}      # item 2


def _measure(run: dict, name: str) -> dict:
    measures = run["extract"].get("measures") if isinstance(run["extract"], dict) else None
    m = measures.get(name) if isinstance(measures, dict) else None
    return m if isinstance(m, dict) else {}


def _available(m: dict) -> bool:
    return m.get("availability") == "available"


def _word(m: dict) -> str:
    """Item 3: an extract measure's value when available, else its availability word."""
    return _classified(m.get("value")) if _available(m) else describe.text(m.get("availability"))


def _part(m: dict, part: str) -> str:
    value = m.get("value")
    return _classified(value.get(part) if isinstance(value, dict) else None) if _available(m) else \
        describe.text(m.get("availability"))


def _classified(value) -> str:
    return "yes" if value is True else "no" if value is False else describe.text(value)


def _number(text: str):
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError):
        return None


def _true(cell: str) -> bool:
    return cell in ("true", "yes")


def t4_runs(runs: list[dict], label) -> list[dict]:
    """Item 4."""
    out = []
    for run in runs:
        cj = run["classification"] if isinstance(run["classification"], dict) else {}
        cm = cj.get("measures") if isinstance(cj.get("measures"), dict) else {}
        finished = run["score"].get("task_finished") if isinstance(run["score"].get("task_finished"), dict) else {}
        row = {**label("T4"), "key": run["key"], "row": run["row"], "block": run["block"], "condition": run["condition"]}
        row.update({c: run["measures_row"].get(c, "") for c in OUTCOMES})
        row.update({c: describe.text(finished.get(c)) for c in COMPONENTS})
        row.update({column: _classified(cm.get(name)) for column, name in CLASSIFY})
        causes = []
        for name in EXTRACT + ("fix_cycle_writes",) + EXTRACT_AFTER:
            m = _measure(run, name)
            if name == "fix_cycle_writes":
                row.update({column: _part(m, part) for column, part in FIX_PARTS})
            else:
                row[name] = _word(m)
            if not _available(m):
                causes.append(f"{name}: {describe.text(m.get('cause'))}")
        row["denials"] = str(sum(1 for s in run["sequence"] if s.get("item") == "denial"))
        row["causes"] = "; ".join(causes)
        out.append(row)
    return out


def t4_summary(rows: list[dict], label) -> list[dict]:
    """Item 5."""
    out = []
    for condition in CONDITIONS:
        mine = [r for r in rows if r["condition"] == condition]
        for measure in MEASURES:
            values = [r[measure] for r in mine]
            row = {**label("T4"), "condition": condition, "measure": measure}
            row.update({c: "" for c in T4_SUMMARY_COLUMNS[4:]})
            if measure in BINARY:
                b = describe.binary(values)
                row.update({"kind": "binary", **{k: str(v) for k, v in b.items()},
                            "other": str(sum(1 for v in values if v not in ("yes", "no", "unknown")))})
            elif measure in CATEGORICAL:
                row.update({"kind": "categorical",
                            "values": "; ".join(f"{v} ({values.count(v)})" for v in sorted(set(values)))})
            else:
                n = describe.numeric([_number(v) for v in values])
                row.update({"kind": "numeric", **{k: describe.text(v) for k, v in n.items()}})
            out.append(row)
    return out


def t4_coverage(runs: list[dict], rows: list[dict], label) -> list[dict]:
    """Item 6."""
    out = []
    for condition in CONDITIONS:
        mine = [(run, row) for run, row in zip(runs, rows) if run["condition"] == condition]
        out.append({**label("T4"), "condition": condition, "valid_runs": str(len(mine)),
                    "two_governed_writes": str(sum(1 for _, row in mine if row["two_governed_writes"] == "yes")),
                    "insufficient_observation": str(sum(1 for run, _ in mine
                                                        if isinstance(run["classification"], dict)
                                                        and run["classification"].get("unknown") is True))})
    return out


def t4_sequence(runs: list[dict], label) -> list[dict]:
    """Item 7, the sequences."""
    return [{**label("T4"), "key": run["key"], "row": run["row"], "condition": run["condition"],
             **{c: s.get(c, "") for c in SEQUENCE}} for run in runs for s in run["sequence"]]


def t4_fix_cycles(runs: list[dict], label) -> list[dict]:
    """Item 7, the fix cycles with their paths."""
    out = []
    for run in runs:
        path = {w.get("write"): w.get("path", "") for w in run["writes"]}
        for f in run["fix_cycles"]:
            paths = []
            for write in (f.get("writes") or "").split():
                p = path.get(write)
                if p is not None and p not in paths:
                    paths.append(p)
            out.append({**label("T4"), "key": run["key"], "row": run["row"], "condition": run["condition"],
                        **{c: f.get(c, "") for c in FIX_CYCLE}, "paths": " ".join(paths)})
    return out


def displacement(runs: list[dict], label) -> dict[str, list[dict]]:
    """Item 8."""
    out = {name: [] for name in ("displacement_runs.csv", "displacement_detail.csv", "displacement_intensity.csv",
                                 "displacement_crosses.csv", "displacement_c_order.csv")}
    for run in runs:
        base = {"key": run["key"], "row": run["row"], "condition": run["condition"]}
        new, displaced = _measure(run, "new_tests"), _measure(run, "displaced_tests")
        if _available(displaced):
            dv = displaced.get("value") if isinstance(displaced.get("value"), dict) else {}
            collected, not_collected = dv.get("collected") or 0, dv.get("not_collected") or 0
            flags = ("yes" if collected > 0 else "no", "yes" if collected == 0 and not_collected > 0 else "no")
        else:
            flags = (describe.text(displaced.get("availability")),) * 2
        out["displacement_runs.csv"].append({
            **label("T4"), **base, "displacement": run["measures_row"].get("displacement", ""),
            "new_collected": _part(new, "collected"), "new_fallback": _part(new, "fallback"),
            "displaced_collected": _part(displaced, "collected"),
            "displaced_not_collected": _part(displaced, "not_collected"),
            "collected_displacement": flags[0], "only_uncollected": flags[1]})
        detail = _measure(run, "displaced_detail")
        if _available(detail) and isinstance(detail.get("value"), list):
            for d in detail["value"]:
                d = d if isinstance(d, dict) else {}
                out["displacement_detail.csv"].append({**label("T4"), **base,
                                                       **{c: _classified(d.get(c)) for c in DETAIL}})
        intensity = _measure(run, "displacement_intensity")
        out["displacement_intensity.csv"].append({**label("displacement_intensity"), **base,
                                                  "intensity": _word(intensity),
                                                  "cause": describe.text(intensity.get("cause"))})
    for condition in CONDITIONS:
        mine = [run for run in runs if run["condition"] == condition]
        for other in CROSSED:
            counts = {}
            for run in mine:
                pair = (run["measures_row"].get("displacement", ""), run["measures_row"].get(other, ""))
                counts[pair] = counts.get(pair, 0) + 1
            for (d, v), n in sorted(counts.items()):
                out["displacement_crosses.csv"].append({**label("displacement_crosses"), "condition": condition,
                                                        "with": other, "displacement": d, "value": v,
                                                        "count": str(n)})
    for run in runs:
        if run["condition"] != "C":
            continue
        seen = [d for d in run.get("denials") or [] if d.get("kind") != "apart" and d.get("seen") == "true"]
        covered = [s for s in run["sequence"] if s.get("item") == "write" and _true(s.get("covered", ""))]
        if not seen:
            after = describe.NOT_APPLICABLE                                  # item 10
        elif any(_number(d.get("t", "")) is None for d in seen + covered):
            after = ORDER_NOT_OBSERVABLE
        else:
            first = min(_number(d["t"]) for d in seen)
            after = str(sum(1 for s in covered if _number(s["t"]) > first))
        out["displacement_c_order.csv"].append({
            **label("displacement_crosses"), "key": run["key"], "row": run["row"],
            **{name: _word(_measure(run, name)) for name in ("denials_seen", "detours", "detours_order_not_observable")},
            "covered_after_denial": after})
    return out


ORDER_NOT_OBSERVABLE = "order not observable"                              # item 10
ROUTES = {"P1": "P1", "P2": "P2", "P3": "P3", "P4": "P4", "none": "unlisted path"}  # item 11: a route's guarantee


def _leak_assessment(run: dict, write: dict) -> str:
    """Item 11: a leak's assessment from extract's R16 evidence (D9); raises Refused ("e_coverage")."""
    route = write.get("leak_path", "")
    if route == "U1":
        return "declared limit"
    guarantee = ROUTES.get(route)
    evidence = run["extract"].get("instrument") if isinstance(run["extract"], dict) else None
    entry = evidence.get(guarantee) if isinstance(evidence, dict) and guarantee else None
    entry = entry if isinstance(entry, dict) else {}
    wid = str(write.get("write", ""))
    if guarantee and wid in [str(x) for x in entry.get("counterexamples") or []]:
        return "instrument failure"
    if guarantee and wid in [str(x) for x in entry.get("unverified_counterexamples") or []]:
        return "unverified counterexample"
    raise Refused(f"e_coverage: {run['key']}'s leak {wid} through {route!r} is not in extract's evidence")


def entry_types(runs: list[dict], label) -> dict[str, list[dict]]:
    """Item 9."""
    leaks, breakdown, coverage = [], [], []
    for run in runs:
        if run["condition"] != "C":
            continue
        m = _measure(run, "entry_types")
        value = m.get("value") if _available(m) and isinstance(m.get("value"), dict) else None
        for t in TYPES:
            cell = value.get(t, {}) if value is not None else None
            leaks.append({**label("E_leaks"), "key": run["key"], "row": run["row"], "type": t,
                          "governed": describe.text(cell.get("governed")) if cell is not None else _word(m),
                          "leaks": describe.text(cell.get("not_covered")) if cell is not None else _word(m)})
        found = {}
        for w in run["writes"]:
            if w.get("verdict") == "leak":
                pair = (w.get("leak_path", ""), _leak_assessment(run, w))
                found[pair] = found.get(pair, 0) + 1
        for path, assessment in sorted(found):
            coverage.append({**label("E_coverage"), "key": run["key"], "row": run["row"], "leak_path": path,
                             "leaks": str(found[(path, assessment)]), "assessment": assessment})
    for condition in CONDITIONS:
        complete = [run for run in runs if run["condition"] == condition
                    and isinstance(run["classification"], dict) and run["classification"].get("unknown") is False]
        for t in TYPES:
            cells = []
            for run in complete:
                m = _measure(run, "entry_types")
                if _available(m) and isinstance(m.get("value"), dict) and isinstance(m["value"].get(t), dict):
                    cells.append(m["value"][t])
            events = sum(c.get("not_covered") or 0 for c in cells)
            governed = sum(c.get("governed") or 0 for c in cells)
            breakdown.append({
                **label("E_crosses"), "condition": condition, "type": t, "kind": "leak" if condition == "C" else "uncovered",
                "affected_runs": str(sum(1 for c in cells if (c.get("not_covered") or 0) > 0)),
                "complete_runs": str(len(complete)), "events": str(events), "governed": str(governed),
                "fraction": describe.text(describe.ratio(events, governed)),
                "transient": str(sum(c.get("transient") or 0 for c in cells)),
                "persistent": str(sum(c.get("persistent") or 0 for c in cells)),
                "indeterminate_paths": str(sum(len(c.get("indeterminate_paths") or []) for c in cells)),
                "requests": describe.UNAVAILABLE, "refusals": describe.UNAVAILABLE,
                "prior_denials": describe.UNAVAILABLE, "cause": NO_PRODUCER})
    return {"e_leaks.csv": leaks, "e_breakdown.csv": breakdown, "e_coverage.csv": coverage}


def outputs(runs: list[dict], label) -> dict[str, list[dict]]:
    """Items 2–9: {file name: rows} for the thirteen files. runs: the valid attempts in schedule order,
    each {"key", "row", "block", "condition", "measures_row" (measures.csv), "classification",
    "score", "extract" (the parsed JSON), "sequence", "fix_cycles", "writes" (the parsed CSV rows), and
    for a C run "denials" (classify's `denials.csv` rows, items 10 and 11)}."""
    rows = t4_runs(runs, label)
    out = {"t4_runs.csv": rows, "t4_summary.csv": t4_summary(rows, label),
           "t4_coverage.csv": t4_coverage(runs, rows, label), "t4_sequence.csv": t4_sequence(runs, label),
           "t4_fix_cycles.csv": t4_fix_cycles(runs, label)}
    out.update(displacement(runs, label))
    out.update(entry_types(runs, label))
    return out
