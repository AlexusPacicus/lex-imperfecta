"""specs/tables.md R15, R22 and "Cycle 6 in detail" items 1–7 and 10: T5, its validity section, the
retained tests with detected changes, G x Q, quality per kB and F4's data."""
from __future__ import annotations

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


def outputs(runs: list[dict], label) -> dict[str, list[dict]]:
    """Items 3–7 and 10's `f4.csv`: {file name: rows}. runs: the valid attempts in schedule order, each
    {"key", "row", "block", "condition", "measures_row" (measures.csv), "score", "extract" (parsed),
    "tests" (tests.csv's parsed rows)}."""
    return {}
