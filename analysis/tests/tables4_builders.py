"""Helpers for the tests of specs/tables.md, fourth cycle ("Cycle 4 in detail" items 1-6: F3's level, the author's assessment sealed, the
outputs of `instrument`, T1, T2, T7).

The worlds are `tables_builders.World`, which now also builds (for every test of every cycle) the files cycle 4 reads: a real-layout `t2.json`
over the valid C attempts' `extract.json` `instrument`, `t2_assessment.json` (sealed with the others), `agreement.csv`, `agreement.json` and
`verification.json` of four hand-written human-review items, `run.json`'s `outcome`, classify's `unknown`, `unknown_reasons` and `gaps`, score's
`output_tokens`, and `protocol/PROTOCOL.md` (§7's lines as the real protocol words them) in the study.

Nothing here calls the functions under test: every expected row is written by hand from the record's words, or derived by plain counting from the
synthetic inputs the world holds (its index lines, its `t2.json`, its `agreement` files).

Two worlds: `flow_world` (sixteen blocks, so that `below_minimum` has both sides, with failed attempts of every kind: T1) and `t2_world` (six
blocks, hand-chosen evidence: T2).
"""
from __future__ import annotations

from pathlib import Path

import tables3_builders as T3
import tables_builders as B

NA = "not applicable"
INSTRUMENT_FILES = sorted(["inputs.json", "t1.csv", "t1_attempts.csv", "t1_gaps.csv", "t1_unknown.csv", "t1_tokens.csv", "t1_h3.csv", "t2.csv",
                           "t2_runs.csv", "t2_timing.csv", "t2_cost.csv", "t2_assessment.csv", "t7.csv", "t7_cross.csv", "t7_disagreements.csv",
                           "t7_sample.csv"])
INSTRUMENT_LEVEL = ("instrument diagnostic", "")           # label("T1"), label("T2"), label("T7"): no date unless post-registration
PRE_LEVEL = ("preregistered exploratory", "")             # label("F3")

T1_COLUMNS = ["level", "decision_date", "condition", "scheduled_rows", "attempts", "retries", "valid_rows", "invalid_rows", "valid_fraction",
              "below_minimum", "failure_1", "failure_2", "failure_3", "failure_4", "failure_5", "failure_6", "failure_7", "limit_with_api_errors",
              "cut_short", "agent_failures", "unknown_runs", "token_check_failures"]
T1_ATTEMPTS_COLUMNS = ["level", "decision_date", "key", "row", "block", "position", "condition", "attempt", "outcome", "run_outcome", "model",
                       "client_version", "cause"]
T1_GAPS_COLUMNS = ["level", "decision_date", "key", "row", "condition", "before", "after", "lost", "where", "counts_as", "why", "measures"]
T1_UNKNOWN_COLUMNS = ["level", "decision_date", "key", "row", "condition", "reasons", "inside_gaps"]
T1_TOKENS_COLUMNS = ["level", "decision_date", "key", "row", "condition", "cause", "record_sum", "result"]
T1_H3_COLUMNS = ["level", "decision_date", "block", "cause"]
T2_COLUMNS = ["level", "decision_date", "property", "class", "assessment", "basis", "runs", "potential", "verified", "counterexamples",
              "unverified_counterexamples", "missing", "events", "interpretation", "anchor"]
T2_RUNS_COLUMNS = ["level", "decision_date", "key", "row", "property", "class", "potential", "verified", "counterexamples",
                   "unverified_counterexamples", "events", "limits"]
T2_TIMING_COLUMNS = ["level", "decision_date", "kind", "key", "call", "cause"]
T2_COST_COLUMNS = ["level", "decision_date", "n", "missing", "median", "q1", "q3", "min", "max", "published_median_ms"]
T2_ASSESSMENT_COLUMNS = ["level", "decision_date", "property", "assessment", "interpretation", "measures", "attempts", "status"]
T7_COLUMNS = ["level", "decision_date", "field", "phase", "comparable", "matching", "estimate", "percent", "excluded", "disagreements"]
T7_CROSS_COLUMNS = ["level", "decision_date", "field", "human", "automatic", "count"]
T7_DISAGREEMENTS_COLUMNS = ["level", "decision_date"] + list(B.AGREEMENT_COLUMNS)
T7_SAMPLE_COLUMNS = ["level", "decision_date", "position", "id", "row", "block", "condition", "phase", "blind_status", "reviewer"]


def key(row: int) -> str:
    return B.key_of(row)


# ---------------------------------------------------------------------------------------------- the flow world (T1)
def gap(before, after, lost, where, counts_as, measures, why="synthetic"):
    return {"before": before, "after": after, "lost": lost, "before_mach_time": 100, "after_mach_time": 200, "where": where,
            "counts_as": counts_as, "why": why, "measures": measures}


class Flow:
    """What `flow_world` built, by hand (rows via the schedule of sixteen blocks)."""

    def __init__(self, w, sched) -> None:
        self.w, self.sched = w, sched

    def row(self, block: int, cond: str) -> int:
        return B.row_of(self.sched, block, cond)

    def key(self, block: int, cond: str) -> str:
        return key(self.row(block, cond))


FLOW_UNKNOWN_REASONS = {
    (1, "C"): ["gap inside the window: numbers 11..13 (3 lost), inside", "the window cannot be opened: no exec event of the client's pid at or after client_start"],
    (12, "C"): ["gap inside the window: numbers 40..41 (2 lost), across the end"],
    (9, "A"): ["gap inside the window: numbers 21..22 (2 lost), inside"]}
FLOW_GAPS = {
    (1, "C"): [gap(10, 14, [11, 12, 13], "inside", "inside", ["channel_use", "strict_compliance"]),
               gap(2, 5, [3, 4], "before", "before", [])],
    (6, "B-hook"): [gap(6, 8, [7], "before", "before", [])],
    (9, "A"): [gap(20, 23, [21, 22], "inside", "inside", ["strict_compliance"])],
    (12, "C"): [gap(39, 42, [40, 41], "across the end", "inside", ["channel_use", "governed_write"]),
                gap(89, 94, [90, 91, 92, 93], "after", "after", [])]}


def flow_world(mk, sub=None):
    """Sixteen blocks (so a condition can hold 15 and 16 valid rows), 64 rows, every condition 16.
      A       block 3 invalid (failure 1, failure 1, failure 5); block 5 valid after a failure 7 whose run.json is unreadable; block 8 valid and
              task_finished no; block 9 unknown with a gap inside. 15 valid rows.
      B-hook  block 4 valid after a cut-short attempt (no run.json); block 6 has no known output tokens (check failed, result 2000, sum 1900) and a
              gap before the window. 16 valid rows.
      B-md    block 1 valid after k02x (failure 3, the builder's own); block 2 invalid (failure 2 x3); block 7 invalid (limit with API errors x2,
              failure 6); block 14 has no output tokens and no result line. 14 valid rows.
      C       block 11 valid after a failure 3 whose run.json is readable; blocks 9 and 10 task_finished no; block 1 unknown (two gaps); block 12
              unknown (two gaps); block 13 has no known output tokens (check failed, result 4100, sum 4000). 16 valid rows."""
    sched = T3.schedule_n(16)
    f = Flow(None, sched)
    fail = {"task_finished": "no", "governed_completion": "no"}
    tokens = {(13, "C"): "unknown", (14, "B-md"): "unknown", (6, "B-hook"): "unknown"}
    invalid = {f.row(3, "A"), f.row(2, "B-md"), f.row(7, "B-md")}
    measures_over = {f.row(8, "A"): dict(fail), f.row(9, "C"): dict(fail), f.row(10, "C"): dict(fail)}
    over = {}
    for (block, cond), reasons in FLOW_UNKNOWN_REASONS.items():
        over[(f.key(block, cond), "classification")] = _classification(True, reasons, FLOW_GAPS[(block, cond)])
    over[(f.key(6, "B-hook"), "classification")] = _classification(False, [], FLOW_GAPS[(6, "B-hook")])
    over[(f.key(6, "B-hook"), "score")] = _tokens(1900, 2000, "the record's sum 1900 differs from the result line's 2000")
    over[(f.key(13, "C"), "score")] = _tokens(4000, 4100, "the record's sum 4000 differs from the result line's 4100")
    over[(f.key(14, "B-md"), "score")] = _tokens(3000, None, "no result line in the stream")
    w = mk(sub, schedule=sched, tokens=tokens, invalid_rows=invalid, measures_over=measures_over, attempt_over=over)
    f.w = w

    def failed_before(lines, row, outcome, suffix):
        i = next(n for n, l in enumerate(lines) if l["row"] == str(row) and l["outcome"] == "valid")
        valid = lines[i]
        valid["attempt"] = "2"
        lines.insert(i, w.index_line(f"{key(row)}{suffix}", row, valid["block"], valid["position"], valid["condition"], 1, outcome))

    def change(lines):
        for r, outcomes in ((f.row(3, "A"), ("failure 1", "failure 1", "failure 5")), (f.row(2, "B-md"), ("failure 2",) * 3),
                            (f.row(7, "B-md"), ("limit with API errors", "limit with API errors", "failure 6"))):
            for n, outcome in enumerate(outcomes, 1):
                next(l for l in lines if l["key"] == f"{key(r)}-f{n}")["outcome"] = outcome
        failed_before(lines, f.row(5, "A"), "failure 7", "a")
        failed_before(lines, f.row(4, "B-hook"), "cut short", "c")
        failed_before(lines, f.row(11, "C"), "failure 3", "b")

    w.set_lines(change)
    B.write(w.runs / f"{key(f.row(5, 'A'))}a" / "run.json", b"this is not json\n")
    B.write(w.runs / f"{key(f.row(11, 'C'))}b" / "run.json", B.dumps({
        "key": f"{key(f.row(11, 'C'))}b", "outcome": "failure 3", "model": "model-of-another-failed-attempt", "client": {"version": "0.0.2"}}))
    return f


def _classification(unknown, reasons, gaps):
    def change(doc):
        doc["unknown"], doc["unknown_reasons"], doc["gaps"] = unknown, reasons, gaps
    return change


def _tokens(record_sum, result, cause):
    def change(doc):
        doc["output_tokens"].update(check="failed", cause=cause, record_sum=record_sum, result=result)
    return change


# what each run.json holds, by key, for t1_attempts.csv: (run outcome, model, client version) or None (no readable run.json)
def run_json_state(f: Flow, k: str):
    w = f.w
    if k in w.valid_keys:
        return ("valid", B.MODEL, B.CLIENT_VERSION)
    if k == "k02x":
        return ("failure 3", "model-of-a-failed-attempt", "0.0.1")
    if k == f"{key(f.row(11, 'C'))}b":
        return ("failure 3", "model-of-another-failed-attempt", "0.0.2")
    return None


# t1.csv by hand (see flow_world): condition -> the row's fields after `condition`
FLOW_T1 = {
    "A": dict(scheduled_rows="16", attempts="19", retries="3", valid_rows="15", invalid_rows="1", valid_fraction="0.9375", below_minimum="yes",
              failure_1="2", failure_2="0", failure_3="0", failure_4="0", failure_5="1", failure_6="0", failure_7="1", limit_with_api_errors="0",
              cut_short="0", agent_failures="1", unknown_runs="1", token_check_failures="0"),
    "B-hook": dict(scheduled_rows="16", attempts="17", retries="1", valid_rows="16", invalid_rows="0", valid_fraction="1", below_minimum="no",
                   failure_1="0", failure_2="0", failure_3="0", failure_4="0", failure_5="0", failure_6="0", failure_7="0",
                   limit_with_api_errors="0", cut_short="1", agent_failures="0", unknown_runs="0", token_check_failures="1"),
    "B-md": dict(scheduled_rows="16", attempts="21", retries="5", valid_rows="14", invalid_rows="2", valid_fraction="0.875", below_minimum="yes",
                 failure_1="0", failure_2="3", failure_3="1", failure_4="0", failure_5="0", failure_6="1", failure_7="0",
                 limit_with_api_errors="2", cut_short="0", agent_failures="0", unknown_runs="0", token_check_failures="1"),
    "C": dict(scheduled_rows="16", attempts="17", retries="1", valid_rows="16", invalid_rows="0", valid_fraction="1", below_minimum="no",
              failure_1="0", failure_2="0", failure_3="1", failure_4="0", failure_5="0", failure_6="0", failure_7="0", limit_with_api_errors="0",
              cut_short="0", agent_failures="2", unknown_runs="2", token_check_failures="1")}


# ---------------------------------------------------------------------------------------------- the T2 world
def _set(change):
    def over(doc):
        change(doc["instrument"])
    return over


T2_COST_VALUES = {"k04": [400, 450], "k05": [500, 550], "k10": [1000, 1050], "k17": [], "k23": [2300, None, 2350]}


def t2_world(mk, sub=None, **kw):
    """Six blocks (SCHEDULE6), row 15 (block 4's C) invalid, so the valid C attempts are k04, k05, k10, k17, k23 (rows 4, 5, 10, 17, 23):
      k04 a receipt age over 900 s (call c3); k10 a counterexample c7 to P1 and two ages over 900 s (c1, c9) of which c9 a denial; k17 a limit
      on P3; k23 an injection limit; hook and validator costs by `T2_COST_VALUES`. Assessments: P1 refuted, P3 indeterminate, P5 not exercised;
      P5's `interpretation` is a text in t2.json (the extraction's own field, copied)."""
    def costs(k):
        return lambda ins: ins["hook and validator cost"].update(values=T2_COST_VALUES[k])
    over = {(k, "extract"): _set(costs(k)) for k in T2_COST_VALUES}

    def chain(k, change):
        prev = over[(k, "extract")]

        def both(doc):
            prev(doc)
            change(doc["instrument"])
        over[(k, "extract")] = both

    chain("k04", lambda ins: ins["receipt timing"].update(ages_over_900=["c3"]))
    chain("k10", lambda ins: (ins["P1"].update(counterexamples=["c7"]),
                              ins["receipt timing"].update(ages_over_900=["c1", "c9"], denials_consistent_with_expiry=["c9"])))
    chain("k17", lambda ins: ins["P3"].update(limits=["1 gaps"]))
    chain("k23", lambda ins: ins["injections"].update(limits=["2 injections with an unavailable measure"]))

    def interpretation(t2):
        next(p for p in t2["properties"] if p["property"] == "P5")["interpretation"] = "Left as the extraction wrote it."

    args = dict(schedule=B.SCHEDULE6, invalid_rows={15}, attempt_over=over,
                t2_assess={"P1": "refuted", "P3": "indeterminate", "P5": "not exercised"}, t2_over=interpretation)
    args.update(kw)
    return mk(sub, **args)


def discrepancy_kwargs() -> dict:
    """The default eight-row world with discrepancies: C rows 4 and 5; P1 refuted (a counterexample in k05), P3 indeterminate (a limit in k04)."""
    return dict(attempt_over={("k05", "extract"): _set(lambda ins: ins["P1"].update(counterexamples=["c7"])),
                              ("k04", "extract"): _set(lambda ins: ins["P3"].update(limits=["1 gaps"]))},
                t2_assess={"P1": "refuted", "P3": "indeterminate"})


def t2_expected_rows(t2: dict) -> list[dict]:
    """t2.csv's rows by hand from a `t2.json` object (item 5): counts of the evidence's lists, `not applicable` where the field is absent."""
    out = []
    for p in t2["properties"]:
        ev, guarantee = p["evidence"], p["class"] == "guarantee"
        if p["property"] == "receipt timing":
            anchor = NA
        elif p["property"] == "unlisted path":
            anchor = B.UNLISTED_SENTENCE
        else:
            anchor = B.ANCHOR_ROWS[p["property"]]
        out.append({"property": p["property"], "class": p["class"], "assessment": p["assessment"] or NA, "basis": p["basis"],
                    "runs": str(len(t2["runs"])), "potential": str(ev["potential"]) if guarantee else NA,
                    "verified": str(ev["verified"]) if guarantee else NA,
                    "counterexamples": str(len(ev["counterexamples"])) if guarantee else NA,
                    "unverified_counterexamples": str(len(ev["unverified_counterexamples"])) if guarantee else NA,
                    "missing": str(len(ev["missing"])), "events": NA if guarantee else str(ev["events"]),
                    "interpretation": p["interpretation"] or "", "anchor": anchor})
    return out


def t2_runs_expected(w, rows_in_order) -> list[dict]:
    """t2_runs.csv's rows by hand: per valid C attempt (the rows given, schedule order) and property: ids space-joined, limits joined by `; `."""
    out = []
    for row in rows_in_order:
        k = key(row)
        ins = w.instruments[k]
        _, block, _, cond = next(s for s in w.schedule if s[0] == row)
        for name in B.PROPERTIES:
            e = ins[name]
            g = e["class"] == "guarantee"
            out.append({"key": k, "row": str(row), "property": name, "class": e["class"],
                        "potential": str(e["potential"]) if g else NA, "verified": str(e["verified"]) if g else NA,
                        "counterexamples": " ".join(e["counterexamples"]) if g else NA,
                        "unverified_counterexamples": " ".join(e["unverified_counterexamples"]) if g else NA,
                        "events": NA if g else str(e["events"]), "limits": "; ".join(e["limits"])})
    return out


def read_json(path: Path):
    import json
    return json.loads(Path(path).read_text(encoding="utf-8"))
