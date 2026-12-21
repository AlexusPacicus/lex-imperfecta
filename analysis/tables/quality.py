"""specs/tables.md R15, R22 and "Cycle 6 in detail" items 1–7 and 10: T5, its validity section, the
retained tests with detected changes, G x Q, quality per kB and F4's data."""
from __future__ import annotations

from fractions import Fraction

from tables import describe

LD = ("level", "decision_date")
T5_RUN_COLUMNS = LD + ("key", "row", "block", "condition", "grade", "test_quality", "killed", "floor", "reference",
                       "mutants", "normalised", "covered", "breadth", "depth", "normalised_without_asserts",
                       "discrepancies", "discrepancies_without_asserts", "timeouts",
                       "timeouts_without_asserts")                                                # item 3
T5_RULE_COLUMNS = LD + ("key", "row", "condition", "rule", "killed", "floor", "reference", "mutants", "normalised",
                        "breadth", "covered")                                                     # item 3
T5_GQ_COLUMNS = LD + ("condition", "analysis", "g", "value", "count", "n", "N", "rate", "excluded")  # item 4
T5_QPK_COLUMNS = LD + ("condition", "n", "missing", "median", "min", "max", "not_available")         # item 5
T5_VALIDITY_COLUMNS = LD + ("key", "row", "condition", "new", "collected", "not_collected", "counted", "eligible",
                            "retained", "retained_changed", "displaced", "asserts_total", "asserts_found",
                            "asserts_eligible", "unresolved", "collection_errors", "diagnostic_listed",
                            "exclusions", "xpassed", "xfailed", "original_outcomes")                  # item 6
T5_COVERAGE_COLUMNS = LD + ("key", "row", "condition", "scope", "availability", "branches", "covered", "cause")  # 6
T5_RETAINED_COLUMNS = LD + ("key", "row", "condition", "retained", "retained_changed", "availability")  # item 7
T5_RETAINED_SUMMARY_COLUMNS = LD + ("condition", "runs", "available", "missing", "retained_changed")     # item 7
F4_COLUMNS = LD + ("key", "row", "condition", "visible_text_bytes", "availability", "cause", "grade")    # item 10
CONDITIONS = ("A", "B-hook", "B-md", "C")                                    # the frozen CONDITIONS
TESTS = ("new", "collected", "not_collected", "counted", "eligible", "retained", "retained_changed", "displaced")
LOWER = ("C", "D", "F")
FILES = {"t5_runs.csv": T5_RUN_COLUMNS, "t5_rules.csv": T5_RULE_COLUMNS, "t5_gq.csv": T5_GQ_COLUMNS,
         "t5_quality_per_kb.csv": T5_QPK_COLUMNS, "t5_validity.csv": T5_VALIDITY_COLUMNS,
         "t5_coverage.csv": T5_COVERAGE_COLUMNS, "t5_retained.csv": T5_RETAINED_COLUMNS,
         "t5_retained_summary.csv": T5_RETAINED_SUMMARY_COLUMNS, "f4.csv": F4_COLUMNS}


def _t(value) -> str:
    """Item 1: through `describe.text`, booleans as yes and no."""
    return "yes" if value is True else "no" if value is False else describe.text(value)


def _d(obj, *path):
    for step in path:
        obj = obj.get(step) if isinstance(obj, dict) else None
    return obj


def _base(run: dict) -> dict:
    return {"key": run["key"], "row": run["row"], "condition": run["condition"]}


def _measure(run: dict, name: str) -> dict:
    m = _d(run["extract"], "measures", name)
    return m if isinstance(m, dict) else {}


def _counts(words) -> str:
    seen = {}
    for w in words:
        seen[w] = seen.get(w, 0) + 1
    return "; ".join(f"{w} ({n})" for w, n in sorted(seen.items()))


def t5_runs(runs, label) -> tuple[list[dict], list[dict]]:
    """Item 3."""
    rows, rules = [], []
    for run in runs:
        s = run["score"]
        score = s.get("score") if isinstance(s.get("score"), dict) else {}
        overall = score.get("overall") if isinstance(score.get("overall"), dict) else {}
        disc = s.get("discrepancies") if isinstance(s.get("discrepancies"), list) else []
        timeouts = _d(s, "reports", "timeouts") or {}
        rows.append({**label("T5_grades"), **_base(run), "block": run["block"],
                     "grade": _t(score.get("grade")), "test_quality": _t(score.get("test_quality")),
                     **{k: _t(overall.get(k)) for k in ("killed", "floor", "reference", "mutants", "normalised")},
                     "covered": _t(score.get("covered")), "breadth": _t(score.get("breadth")),
                     "depth": _t(score.get("depth")),
                     "normalised_without_asserts": _t(_d(s, "without_assertions", "score", "overall", "normalised")),
                     "discrepancies": str(sum(1 for d in disc if isinstance(d, dict) and d.get("branch") == "primary")),
                     "discrepancies_without_asserts": str(sum(1 for d in disc if isinstance(d, dict)
                                                              and d.get("branch") == "without_assertions")),
                     "timeouts": str(len(timeouts.get("primary") or [])),
                     "timeouts_without_asserts": str(len(timeouts.get("without_assertions") or []))})
        for rule, r in sorted((score.get("rules") or {}).items()):
            rules.append({**label("T5_grades"), **_base(run), "rule": rule,
                          **{k: _t(r.get(k)) for k in ("killed", "floor", "reference", "mutants", "normalised",
                                                        "breadth", "covered")}})
    return rows, rules


def _rate(count: int, n: int) -> str:
    return describe.NOT_APPLICABLE if n == 0 else describe.text(Fraction(count, n))


def t5_gq(runs, label) -> list[dict]:
    """Item 4."""
    out = []
    order = (("yes", "yes"), ("yes", "no"), ("no", "yes"), ("no", "no"))
    for condition in CONDITIONS:
        mine = [r for r in runs if r["condition"] == condition]
        N = len(mine)
        g = [r["measures_row"].get("governed_completion", "") for r in mine]
        q = [r["measures_row"].get("test_quality", "") for r in mine]
        grade = [_d(r["score"], "score", "grade") for r in mine]
        lower = ["yes" if x in LOWER else "no" for x in grade]
        zero = ["yes" if _d(r["score"], "score", "overall", "killed") == _d(r["score"], "score", "overall", "floor")
                else "no" for r in mine]
        known = lambda v: v in ("yes", "no")
        for name, values, measure in (("G", g, "governed_completion"), ("Q", q, "test_quality")):
            n = sum(1 for v in values if known(v))
            c = sum(1 for v in values if v == "yes")
            unknown = N - n
            out.append({**label("T5"), "condition": condition, "analysis": name, "g": "", "value": "",
                        "count": str(c), "n": str(n), "N": str(N), "rate": _rate(c, n),
                        "excluded": f"{measure} unknown ({unknown})" if unknown else ""})
        for name, other, other_name in (("G x Q", q, "test_quality"), ("G x lower grade", lower, None),
                                        ("G x zero kills above floor", zero, None)):
            both = [(a, b) for a, b in zip(g, other) if known(a) and known(b)]
            reasons = []
            gu = sum(1 for a in g if not known(a))
            if gu:
                reasons.append(f"governed_completion unknown ({gu})")
            if other_name:
                ou = sum(1 for b in other if not known(b))
                if ou:
                    reasons.append(f"{other_name} unknown ({ou})")
            for a, b in order:
                out.append({**label("gq_crosses"), "condition": condition, "analysis": name, "g": a, "value": b,
                            "count": str(both.count((a, b))), "n": str(len(both)), "N": str(N), "rate": "",
                            "excluded": "; ".join(reasons)})
        positive = [b for a, b in zip(g, q) if a == "yes"]
        n = sum(1 for b in positive if known(b))
        c = sum(1 for b in positive if b == "yes")
        out.append({**label("gq_crosses"), "condition": condition, "analysis": "Q given G", "g": "", "value": "",
                    "count": str(c), "n": str(n), "N": str(len(positive)), "rate": _rate(c, n),
                    "excluded": f"test_quality unknown ({len(positive) - n})" if len(positive) - n else ""})
    return out


def t5_quality_per_kb(runs, label) -> list[dict]:
    """Item 5."""
    out = []
    for condition in CONDITIONS:
        values, others = [], []
        for run in runs:
            if run["condition"] != condition:
                continue
            m = _measure(run, "quality_per_kb")
            if m.get("availability") == "available":
                values.append(Fraction(str(m.get("value"))) if isinstance(m.get("value"), float) else m.get("value"))
            else:
                values.append(None)
                others.append(f"{describe.text(m.get('availability'))}: {describe.text(m.get('cause'))}")
        s = describe.median_range(values)
        out.append({**label("T5"), "condition": condition, **{k: describe.text(v) for k, v in s.items()},
                    "not_available": _counts(others)})
    return out


def t5_validity(runs, label) -> tuple[list[dict], list[dict]]:
    """Item 6."""
    rows, coverage = [], []
    for run in runs:
        s = run["score"]
        tests = s.get("tests") if isinstance(s.get("tests"), dict) else {}
        asserts = _d(s, "reports", "asserts") or {}
        new = [t for t in run["tests"] if t.get("new") == "yes"]
        rows.append({**label("T5_validity"), **_base(run), **{k: _t(tests.get(k)) for k in TESTS},
                     "asserts_total": _t(asserts.get("total")), "asserts_found": _t(asserts.get("found")),
                     "asserts_eligible": _t(asserts.get("eligible")),
                     "unresolved": _t(_d(s, "reports", "unresolved")),
                     "collection_errors": " ".join(sorted(_d(s, "reports", "collection_errors") or {})),
                     "diagnostic_listed": _t(_d(s, "reports", "diagnostic", "listed")),
                     "exclusions": _counts(t["reason"] for t in new if t.get("reason")),
                     "xpassed": str(sum(1 for t in new if t.get("reason") == "xpassed")),
                     "xfailed": str(sum(1 for t in new if t.get("reason") == "xfailed")),
                     "original_outcomes": _counts(t.get("outcome_1") or "not run" for t in new)})
        cov = _d(s, "reports", "coverage") or {}
        if cov.get("availability") == "available":
            scopes = [("overall", cov.get("overall") or {})] + sorted((cov.get("rules") or {}).items())
            for scope, c in scopes:
                coverage.append({**label("T5_validity"), **_base(run), "scope": scope, "availability": "available",
                                 "branches": _t(c.get("branches")), "covered": _t(c.get("covered")), "cause": ""})
        else:
            coverage.append({**label("T5_validity"), **_base(run), "scope": "overall",
                             "availability": _t(cov.get("availability")), "branches": "", "covered": "",
                             "cause": _t(cov.get("cause"))})
    return rows, coverage


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def t5_retained(runs, label) -> tuple[list[dict], list[dict]]:
    """Item 7."""
    rows = []
    for run in runs:
        tests = run["score"].get("tests") if isinstance(run["score"].get("tests"), dict) else {}
        r, c = tests.get("retained"), tests.get("retained_changed")
        ok = _int(r) and _int(c)
        rows.append({**label("T5_retained_changed"), **_base(run), "retained": _t(r) if ok else "",
                     "retained_changed": _t(c) if ok else "", "availability": "available" if ok else "missing"})
    summary = []
    for condition in CONDITIONS:
        mine = [r for r in rows if r["condition"] == condition]
        available = [r for r in mine if r["availability"] == "available"]
        summary.append({**label("T5_retained_changed"), "condition": condition, "runs": str(len(mine)),
                        "available": str(len(available)), "missing": str(len(mine) - len(available)),
                        "retained_changed": str(sum(int(r["retained_changed"]) for r in available)) if available
                        else describe.UNAVAILABLE})
    return rows, summary


def f4(runs, label) -> list[dict]:
    """Item 10, `f4.csv`."""
    out = []
    for run in runs:
        m = _measure(run, "visible_text_bytes")
        known = m.get("availability") == "available"
        out.append({**label("visible_bytes"), **_base(run), "visible_text_bytes": _t(m.get("value")) if known else "",
                    "availability": _t(m.get("availability")), "cause": _t(m.get("cause")),
                    "grade": _t(_d(run["score"], "score", "grade"))})
    return out


def outputs(runs: list[dict], label) -> dict[str, list[dict]]:
    """Items 3–7 and 10's `f4.csv`: {file name: rows}. runs: the valid attempts in schedule order, each
    {"key", "row", "block", "condition", "measures_row" (measures.csv), "score", "extract" (parsed),
    "tests" (tests.csv's parsed rows)}."""
    t5, rules = t5_runs(runs, label)
    validity, coverage = t5_validity(runs, label)
    retained, summary = t5_retained(runs, label)
    return {"t5_runs.csv": t5, "t5_rules.csv": rules, "t5_gq.csv": t5_gq(runs, label),
            "t5_quality_per_kb.csv": t5_quality_per_kb(runs, label), "t5_validity.csv": validity,
            "t5_coverage.csv": coverage, "t5_retained.csv": retained, "t5_retained_summary.csv": summary,
            "f4.csv": f4(runs, label)}
