"""specs/tables.md R12–R14 and "Cycle 5 in detail" items 2–9: T4, the displacement appendix and the
E1–E8 appendix."""
from __future__ import annotations

T4_RUN_COLUMNS = ("level", "decision_date", "key", "row", "block", "condition", "strict_compliance", "channel_use",
                  "governed_completion", "displacement", "output_tokens", "test_quality", "task_finished",
                  "ended_by_itself", "code_unchanged", "kept_tests_pass", "calls_stress", "channel_first",
                  "writes_to_governed_path", "writes_nothing_without_receipt", "channel_calls", "retries",
                  "governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen",
                  "detours", "detours_order_not_observable", "test_runs", "failing_test_runs", "fix_cycles",
                  "fix_cycle_covered", "fix_cycle_governed_not_covered", "fix_cycle_displaced",
                  "fix_cycle_writes_to_named", "failing_runs_without_fix_cycle", "denials", "causes")    # item 4
T4_SUMMARY_COLUMNS = ("level", "decision_date", "condition", "measure", "kind", "positive", "known", "unknown", "other",
                      "n", "missing", "median", "q1", "q3", "min", "max", "values")                    # item 5
T4_COVERAGE_COLUMNS = ("level", "decision_date", "condition", "valid_runs", "two_governed_writes",
                       "insufficient_observation")                                                     # item 6
DISPLACEMENT_RUN_COLUMNS = ("level", "decision_date", "key", "row", "condition", "displacement", "new_collected",
                            "new_fallback", "displaced_collected", "displaced_not_collected",
                            "collected_displacement", "only_uncollected")                              # item 8
DISPLACEMENT_INTENSITY_COLUMNS = ("level", "decision_date", "key", "row", "condition", "intensity", "cause")   # item 8
DISPLACEMENT_CROSS_COLUMNS = ("level", "decision_date", "condition", "with", "displacement", "value", "count")  # item 8
DISPLACEMENT_C_ORDER_COLUMNS = ("level", "decision_date", "key", "row", "denials_seen", "detours",
                                "detours_order_not_observable", "covered_after_denial")               # item 8
E_LEAKS_COLUMNS = ("level", "decision_date", "key", "row", "type", "governed", "leaks")                # item 9
E_BREAKDOWN_COLUMNS = ("level", "decision_date", "condition", "type", "kind", "affected_runs", "complete_runs",
                       "events", "governed", "fraction", "transient", "persistent", "indeterminate_paths",
                       "requests", "refusals", "prior_denials", "cause")                               # item 9
E_COVERAGE_COLUMNS = ("level", "decision_date", "key", "row", "leak_path", "leaks", "assessment")       # item 9
TYPES = ()                                                                   # item 9: E1–E8 and none


def outputs(runs: list[dict], label) -> dict[str, list[dict]]:
    """Items 2–9: {file name: rows} for the thirteen files. runs: the valid attempts in schedule order,
    each {"key", "row", "block", "condition", "measures_row" (measures.csv), "classification",
    "score", "extract" (the parsed JSON), "sequence", "fix_cycles", "writes" (the parsed CSV rows)}."""
    return {}
