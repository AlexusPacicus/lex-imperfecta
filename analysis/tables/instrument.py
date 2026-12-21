"""specs/tables.md R9, R10, M11 and "Cycle 4 in detail" items 3–5: T1 and T2."""
from __future__ import annotations

T1_COLUMNS = ("level", "decision_date", "condition", "scheduled_rows", "attempts", "retries", "valid_rows",
              "invalid_rows", "valid_fraction", "below_minimum", "failure_1", "failure_2", "failure_3", "failure_4",
              "failure_5", "failure_6", "failure_7", "limit_with_api_errors", "cut_short", "agent_failures",
              "unknown_runs", "token_check_failures")                       # item 4
T1_ATTEMPTS_COLUMNS = ("level", "decision_date", "key", "row", "block", "position", "condition", "attempt", "outcome",
                       "run_outcome", "model", "client_version", "cause")   # item 4
T1_GAPS_COLUMNS = ("level", "decision_date", "key", "row", "condition", "before", "after", "lost", "where",
                   "counts_as", "why", "measures")                          # item 4
T1_UNKNOWN_COLUMNS = ("level", "decision_date", "key", "row", "condition", "reasons", "inside_gaps")   # item 4
T1_TOKENS_COLUMNS = ("level", "decision_date", "key", "row", "condition", "cause", "record_sum", "result")   # item 4
T1_H3_COLUMNS = ("level", "decision_date", "block", "cause")                 # item 4
T2_COLUMNS = ("level", "decision_date", "property", "class", "assessment", "basis", "runs", "potential", "verified",
              "counterexamples", "unverified_counterexamples", "missing", "events", "interpretation", "anchor")   # item 5
T2_RUNS_COLUMNS = ("level", "decision_date", "key", "row", "property", "class", "potential", "verified",
                   "counterexamples", "unverified_counterexamples", "events", "limits")    # item 5
T2_TIMING_COLUMNS = ("level", "decision_date", "kind", "key", "call", "cause")              # item 5
T2_COST_COLUMNS = ("level", "decision_date", "n", "missing", "median", "q1", "q3", "min", "max",
                   "published_median_ms")                                   # item 5
T2_ASSESSMENT_COLUMNS = ("level", "decision_date", "property", "assessment", "interpretation", "measures", "attempts",
                         "status")                                          # item 5
ANCHORS: dict[str, str | None] = {}                                         # item 5, M11: property -> §7's line


def anchors(protocol: str) -> dict[str, str | None]:
    """Item 5: ANCHORS checked against HEAD's protocol text; raises Refused ("anchor")."""
    return {}


def t1(schedule, index, run_records, measures, runs, label) -> dict[str, list[dict]]:
    """Item 4: {"t1.csv", "t1_attempts.csv", "t1_gaps.csv", "t1_unknown.csv", "t1_tokens.csv": rows}.
    run_records: {key: run.json object or None with its cause}; runs: the valid attempts with their
    classification.json and score.json objects."""
    return {}


def t1_h3(f3_rows: list[dict], matrix, label) -> list[dict]:
    """Item 4: t1_h3.csv's rows from F3's rows of the H3 comparison."""
    return []


def t2(t2_json: dict, extracts: dict, assessment: dict, schedule, protocol: str, label) -> dict[str, list[dict]]:
    """Item 5: {"t2.csv", "t2_runs.csv", "t2_timing.csv", "t2_cost.csv", "t2_assessment.csv": rows}."""
    return {}
