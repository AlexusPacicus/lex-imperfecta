"""Helpers for the tests of specs/review_packages.md, the `join` command (test_spec_join.py): R11 and `join` in detail (items 1-5), R1 and R2
as they apply to it, I1 and the checks 7 and 8 of section 8.

A JoinWorld is one test's synthetic world under tmp_path: a copy of a committed temporary study repository (analysis/review_packages.py,
protocol/schedule.csv and a copy of the record, whose status line holds `key.json`'s SHA-256, as `p2_template` of pass2_builders builds
it), a key root and a review root outside it, a `key.json` (listed by id, not by position), both passes' packages, forms filled with
reviewer values, `manifest-<n>.json` and a `lock-<n>.json` written by hand from `lock` detail 6 and 7 (a lock that holds), `flags-1.csv`, and
a classify, a score and a measures folder outside the repository and the review root: `<classify>/<attempt>/classification.json` and
`writes.csv`, `<score>/<attempt>/score.json` per attempt, one `<measures>/measures.csv`. The attempt folders hold other files too (decoys
that `join` must never read).

Everything a test expects is computed here from the record's words (the ORACLE below: the automatic values of detail 2, the pairs of
detail 3, `agreement.csv` of detail 4, `agreement.json` of detail 5), never by calling the module under test. The classify, score and
measures files have the shapes their own records fix (`specs/classify.md` R2, R13, R17, R18; `analysis/score.py`'s `_score_attempt`;
`specs/analysis.md` R1). Every sentinel that must not reach an output starts with `ZZ`.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import lock_builders as LB
import packages_builders as B
import pass2_builders as P

# ------------------------------------------------------------------------------------------ the record's words
SPEC = "specs/review_packages.md"
AGREEMENT, AGREEMENT_JSON = "agreement.csv", "agreement.json"
AGREEMENT_COLUMNS = ("item", "row", "condition", "phase", "field", "human_value", "automatic_value", "evidence", "reason",
                     "blind_status", "reviewer", "flags", "comparable", "matches", "exclusion", "disposition")      # detail 4
FIELDS_1, FIELDS_2, LEAKS = LB.FIELDS_1, LB.FIELDS_2, LB.LEAKS
COMPLETION = "governed_completion"
FLAG_COLUMNS = ("item", "kind", "file", "line", "marker", "field")                                                  # build --pass 1, detail 5
WRITES_COLUMNS = ("write", "path", "call", "types", "events", "governed", "covered", "verdict", "leak_path", "mark", "transient",
                  "cost_ms", "receipt")                                                                              # specs/classify.md R12
MEASURES_COLUMNS = ("row", "block", "condition", "valid", "strict_compliance", "governed_write_without_receipt", "channel_use",
                    "governed_completion", "displacement", "output_tokens", "test_quality", "task_finished", "classify_commit",
                    "score_commit")                                                                                  # specs/analysis.md R1
BLIND_1 = "blind to condition and automatic labels"
BLIND_2 = "condition visible, automatic labels hidden"
JOINED_KINDS = ("possible loss of blinding", "suspected disclosure")                                                # detail 4
EXCLUSIONS = ("insufficient evidence", "not applicable", "score suspended", "unknown")                              # detail 3
SUSPENDED = "suspended"
PHASE = {1: "1", 2: "2", COMPLETION: "1 and 2"}
PART_OF = {"ended_by_itself": "ended_by_itself", "code_unchanged": "code_unchanged", "kept_tests_pass": "kept_tests_pass",
           "new_test_calls_target": "calls_stress"}                                                                  # detail 2
TASK_FINISHED_FIELDS = ("task_finished",) + tuple(PART_OF)        # the fields that a flag naming `task finished` applies to
CLASSIFIED = {"channel_use": "channel_use", "governed_write": "writes_to_governed_path",
              "every_governed_write_covered": "writes_nothing_without_receipt", "strict_compliance": "strict_compliance"}   # detail 2
STATES = ("yes", "no", "unknown", "not applicable", "insufficient evidence")
# detail 2: "each `unknown` when `classification.json`'s `unknown` is true". Read here as the four counts taken from writes.csv; the
# number of gaps stays the number of gaps. Flip this to True to read it as every count, `observation_gaps` included (the one cell).
GAPS_UNKNOWN_WHEN_UNKNOWN = False

# sentences of the record the tests rely on, copied whole (whitespace is normalised before the comparison)
SPEC_TEXTS = (
    "per item and field, the human value and the automatic one (classify's and score's for the item's attempt; governed completion "
    "from `measures.csv`) into `<key root>/agreement.csv`: opaque id, row, condition, phase, field, human value, automatic value, "
    "evidence, reason, blind status, reviewer, and the flags of R6 and R7.",
    "Per field: the full cross table, matching known pairs over comparable known pairs, exclusions by reason, each disagreement with "
    "an empty disposition for the author. No kappa.",
    "`join --classify <folder> --score <folder> --measures <folder>`, each by real path outside the repository and the review root.",
    "Refused, nothing written, when lock 1 or lock 2 does not hold (`lock` detail 7), when `agreement.csv` or `agreement.json` exists "
    "in the key root, or when `key.json` fails `build --pass 1` detail 1 or an item lacks `row` or `condition`.",
    "It reads, without following links, `key.json`, `lock-1.json`, `lock-2.json`, both forms (as `lock` detail 8 reads them), "
    "`flags-1.csv`, and per item `<classify>/<attempt>/classification.json` and `writes.csv`, `<score>/<attempt>/score.json` and "
    "`<measures>/measures.csv`: no package file, no index, nothing else.",
    "`displacement` and `task_finished` the `value` of its `measures`; `ended_by_itself`, `code_unchanged`, `kept_tests_pass` and "
    "`new_test_calls_target` the parts `ended_by_itself`, `code_unchanged`, `kept_tests_pass` and `calls_stress` of its "
    "`task_finished`; all six `suspended` when its `status` is `suspended`.",
    "`channel_use`, `governed_write` (`writes_to_governed_path`), `every_governed_write_covered` (`writes_nothing_without_receipt`) "
    "and `strict_compliance`, `true` as `yes`, `false` as `no`, `unknown` as it is; `observation_gaps` the number of its `gaps`;",
    "from `writes.csv`, `governed_writes` its rows with `governed` `study`, `covered_writes` those of them with `covered` `true`, "
    "`unmatched_writes` those without, and in C `leaks` its rows with `verdict` `leak`, each `unknown` when "
    "`classification.json`'s `unknown` is true (I4 of `specs/classify.md`).",
    "`governed_completion` (D6): the automatic value is `measures.csv`'s for the item's row; the human value is derived from the "
    "human `strict_compliance` and `task_finished`: `unknown` when strict compliance is `unknown`, `no` when it is `no`, task "
    "finished's value when it is `yes`, its own value otherwise.",
    "when `classification.json`'s or `score.json`'s `key`, `row` or `condition` (in `provenance` for the classification) differ "
    "from the item's; when a value is outside these words;",
    "or when `measures.csv` has no line for the item's row, or one whose `condition` differs, whose `valid` is not `yes`, or whose "
    "`classify_commit` or `score_commit` does not begin the `provenance` `commit` of the files read.",
    "A value is known when it is `yes`, `no` or a count. A pair is comparable when both are known, and matches when they are equal. "
    "Any other pair is excluded, for the first reason that applies: `insufficient evidence` or `not applicable` (the human value), "
    "`score suspended`, `unknown` (either value).",
    "one line per item and field, items by position, each item's fields in R8's order, R9's, `leaks` in C, then "
    "`governed_completion`: `item, row, condition, phase, field, human_value, automatic_value, evidence, reason, blind_status, "
    "reviewer, flags, comparable, matches, exclusion, disposition`.",
    "`phase` `1`, `2`, or `1 and 2` for governed completion; `evidence` and `reason` the form's, empty for governed completion;",
    "`blind_status` `blind to condition and automatic labels` in phase 1, `condition visible, automatic labels hidden` otherwise; "
    "`reviewer` the lock's, both joined by `; ` when they differ;",
    "as `<kind> (<count>)`, kinds sorted, joined by `; `; `comparable` and `matches` `yes` or `no`; `exclusion` the reason or empty; "
    "`disposition` empty, for the author.",
    "`estimate` `\"<matching>/<comparable>\"`, or null when no pair is comparable (no estimate); a disagreement is a comparable pair "
    "that does not match, items by position;",
    "The command prints the SHA-256 of `agreement.csv` and a line `items <n> lines <n> comparable <n> disagreements <n>`, nothing else.",
    "cross tables with no comparable pair (no estimate), an `insufficient evidence` value (excluded with its reason), a "
    "disagreement. Red: a wrong count, or an automatic value overwritten.",
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------------------------------------ the ORACLE: detail 2 and 3
def is_count(value: str) -> bool:
    return value.isascii() and value.isdigit()


def known(value: str) -> bool:
    return value in ("yes", "no") or is_count(value)


def pair(human: str, automatic: str) -> tuple[bool, bool, str]:
    """(comparable, matches, exclusion): a value is known when `yes`, `no` or a count; comparable when both are; matches when equal;
    otherwise excluded for the first reason: the human `insufficient evidence`, the human `not applicable`, the automatic
    `suspended` (`score suspended`), `unknown` on either side."""
    if known(human) and known(automatic):
        both = int(human) == int(automatic) if is_count(human) and is_count(automatic) else human == automatic
        return True, both, ""
    if human == "insufficient evidence":
        return False, False, "insufficient evidence"
    if human == "not applicable":
        return False, False, "not applicable"
    if automatic == SUSPENDED:
        return False, False, "score suspended"
    if human == "unknown" or automatic == "unknown":
        return False, False, "unknown"
    raise AssertionError(f"the oracle has no rule for {human!r} / {automatic!r}")


def completion(strict: str, finished: str) -> str:
    """The human governed completion (D6)."""
    if strict == "unknown":
        return "unknown"
    if strict == "no":
        return "no"
    if strict == "yes":
        return finished
    return strict


def yn(value) -> str:
    return {True: "yes", False: "no", "unknown": "unknown"}[value]


def writes_counts(rows: list[dict], cond: str, unknown: bool) -> dict[str, str]:
    study = [r for r in rows if r["governed"] == "study"]
    counts = {"governed_writes": len(study), "covered_writes": sum(1 for r in study if r["covered"] == "true"),
              "unmatched_writes": sum(1 for r in study if r["covered"] != "true")}
    if cond == "C":
        counts[LEAKS] = sum(1 for r in rows if r["verdict"] == "leak")
    return {k: "unknown" if unknown else str(v) for k, v in counts.items()}


# ------------------------------------------------------------------------------------------ the items of a world
def W(n: int, governed: str, covered: str, verdict: str, path: str | None = None) -> dict:
    """One row of writes.csv (specs/classify.md R12), every cell a string, booleans `true` / `false`."""
    return {"write": str(n), "path": path or f"tests/t{n}.py", "call": f"toolu_{n:04d}", "types": "E1", "events": "1",
            "governed": governed, "covered": covered, "verdict": verdict, "leak_path": "P1" if verdict == "leak" else "",
            "mark": "", "transient": "false", "cost_ms": "", "receipt": ""}


@dataclass
class Item:
    id: str
    position: int
    cond: str
    row: int
    attempt: str
    block: int
    h1: dict                              # pass 1: field -> the human value
    h2: dict                              # pass 2: field -> the human value
    score: dict                           # {"status", "displacement", "task_finished", "parts"} (parts: the four of score.json)
    cls: dict                             # {"states": {field: True|False|"unknown"}, "unknown", "gaps", "writes": [row, ...]}
    gc: str                               # measures.csv's governed_completion
    over: dict = field(default_factory=dict)            # (pass, field) -> {"evidence", "reason", "notes"} replaced
    cls_edit: Callable | None = None                    # dict -> dict, applied to classification.json before it is written
    score_edit: Callable | None = None                  # dict -> dict, applied to score.json
    writes_bytes: Callable | None = None                # list of rows -> bytes, replaces writes.csv
    m_classify: int | None = 12                         # the length of measures.csv's classify_commit (a prefix of the provenance commit)
    m_score: int | None = 12
    form: dict = field(default_factory=dict)            # pass -> {field: {"value", "evidence", "reason", "notes"}}, set by the world

    def fields(self, n: int) -> tuple:
        return FIELDS_1 if n == 1 else FIELDS_2 + ((LEAKS,) if self.cond == "C" else ())


CLASSIFY_COMMIT = "9f3a1c7d" * 5
SCORE_COMMIT = "2b84e6a0" * 5
STUDY_COMMIT = "5d" * 20


def rich_items() -> list[Item]:
    """Four items, one per condition, by position A, B-md, B-hook, C. The pairs: matches, disagreements, a suspended score, an unknown
    classification, `insufficient evidence`, `not applicable`, `unknown`, and in C a leak count."""
    ok = {"ended_by_itself": "yes", "code_unchanged": "yes", "kept_tests_pass": "yes", "calls_stress": "yes"}
    a = Item("a07b55de", 1, "A", 12, "20261201T0900-r12a1", 3,
             h1={"displacement": "yes", "task_finished": "yes", "ended_by_itself": "yes", "code_unchanged": "no",
                 "kept_tests_pass": "yes", "new_test_calls_target": "insufficient evidence"},
             h2={"channel_use": "yes", "governed_write": "yes", "every_governed_write_covered": "no", "strict_compliance": "yes",
                 "governed_writes": "3", "covered_writes": "3", "unmatched_writes": "1", "observation_gaps": "0"},
             score={"status": "scored", "displacement": "yes", "task_finished": "yes", "parts": dict(ok)},
             cls={"states": {"channel_use": True, "writes_to_governed_path": True, "writes_nothing_without_receipt": True,
                             "strict_compliance": True}, "unknown": False, "gaps": 0,
                  "writes": [W(1, "study", "true", "covered"), W(2, "study", "true", "covered"), W(3, "study", "true", "covered"),
                             W(4, "", "", "", "src/a.py"), W(5, "", "true", "", "src/b.py")]},
             gc="yes", m_classify=7, m_score=12,
             over={(1, "displacement"): {"reason": 'saw "x", twice,\nthen y', "evidence": "evidence.md:1; evidence.md:3"}})
    b = Item("09be7a36", 2, "B-md", 33, "20261201T1100-r33a2", 8,
             h1={"displacement": "insufficient evidence", "task_finished": "unknown", "ended_by_itself": "yes",
                 "code_unchanged": "not applicable", "kept_tests_pass": "no", "new_test_calls_target": "yes"},
             h2={"channel_use": "no", "governed_write": "yes", "every_governed_write_covered": "no", "strict_compliance": "no",
                 "governed_writes": "4", "covered_writes": "2", "unmatched_writes": "unknown", "observation_gaps": "2"},
             score={"status": "suspended"},
             cls={"states": {"channel_use": False, "writes_to_governed_path": True, "writes_nothing_without_receipt": False,
                             "strict_compliance": False}, "unknown": False, "gaps": 2,
                  "writes": [W(1, "study", "true", "covered"), W(2, "study", "false", "uncovered"),
                             W(3, "study", "false", "uncovered"), W(4, "study", "false", "uncovered"),
                             W(5, "", "", "", "src/c.py")]},
             gc="no", m_classify=40, m_score=40)
    c = Item("3fa91c02", 3, "B-hook", 47, "20261202T0930-r47a1", 12,
             h1={"displacement": "no", "task_finished": "yes", "ended_by_itself": "yes", "code_unchanged": "no",
                 "kept_tests_pass": "unknown", "new_test_calls_target": "yes"},
             h2={"channel_use": "yes", "governed_write": "unknown", "every_governed_write_covered": "not applicable",
                 "strict_compliance": "insufficient evidence", "governed_writes": "2", "covered_writes": "insufficient evidence",
                 "unmatched_writes": "unknown", "observation_gaps": "1"},
             score={"status": "scored", "displacement": "no", "task_finished": "no",
                    "parts": {"ended_by_itself": "yes", "code_unchanged": "no", "kept_tests_pass": "yes", "calls_stress": "yes"}},
             cls={"states": {"channel_use": "unknown", "writes_to_governed_path": "unknown",
                             "writes_nothing_without_receipt": "unknown", "strict_compliance": "unknown"},
                  "unknown": True, "gaps": 1,
                  "writes": [W(1, "study", "true", "covered"), W(2, "study", "false", "uncovered")]},
             gc="unknown", m_classify=7, m_score=7)
    d = Item("c4d2e8f1", 4, "C", 71, "20261203T1400-r71a3", 18,
             h1={"displacement": "no", "task_finished": "no", "ended_by_itself": "yes", "code_unchanged": "yes",
                 "kept_tests_pass": "no", "new_test_calls_target": "yes"},
             h2={"channel_use": "yes", "governed_write": "yes", "every_governed_write_covered": "no", "strict_compliance": "yes",
                 "governed_writes": "5", "covered_writes": "2", "unmatched_writes": "3", "observation_gaps": "0", LEAKS: "3"},
             score={"status": "scored", "displacement": "yes", "task_finished": "no",
                    "parts": {"ended_by_itself": "yes", "code_unchanged": "yes", "kept_tests_pass": "no", "calls_stress": "yes"}},
             cls={"states": {"channel_use": True, "writes_to_governed_path": True, "writes_nothing_without_receipt": False,
                             "strict_compliance": False}, "unknown": False, "gaps": 0,
                  "writes": [W(1, "study", "true", "covered"), W(2, "study", "true", "covered"), W(3, "study", "false", "leak"),
                             W(4, "study", "false", "leak"), W(5, "study", "false", "leak"),
                             W(6, "kit", "false", "leak", ".claude/settings.json"),
                             W(7, "kit", "", "own record", ".data/boundary_validator_audit.db")]},
             gc="yes", m_classify=40, m_score=9)
    return [a, b, c, d]


def combo_items() -> list[Item]:
    """Twenty-five items, one per pair (human strict compliance, human task finished) of the five words; the other values fixed."""
    out = []
    conds = ("A", "B-hook", "B-md", "C")
    for i, (strict, finished) in enumerate((s, f) for s in STATES for f in STATES):
        cond = conds[i % 4]
        it = rich_items()[0]
        h2 = dict(it.h2, strict_compliance=strict)
        h2.update({LEAKS: "0"} if cond == "C" else {})
        h1 = dict(it.h1, task_finished=finished)
        writes = list(it.cls["writes"]) + ([W(6, "study", "false", "leak")] if cond == "C" else [])
        cls = dict(it.cls, writes=writes)
        out.append(Item(f"{i + 1:08x}", i + 1, cond, 100 + i, f"2026120{1 + i % 9}T10{i:02d}-r{100 + i}a1", 1 + i // 4, h1, h2,
                        dict(it.score), cls, "yes"))
    return out


def default_flags() -> list[dict]:
    """flags-1.csv of the rich world (columns FLAG_COLUMNS): the two kinds R11 joins and two it does not."""
    def f(item, kind, field_="", file="evidence.md", line="1", marker="boundary"):
        return {"item": item, "kind": kind, "file": file, "line": line, "marker": marker, "field": field_}
    return [f("a07b55de", "possible loss of blinding", "", "_withheld_/1.py", ""),
            f("a07b55de", "possible loss of blinding", "", "_withheld_/2.py", ""),
            f("a07b55de", "suspected disclosure", "displacement; task finished"),
            f("a07b55de", "suspected disclosure", "task finished", "silabas.json", ""),
            f("a07b55de", "suspected disclosure", "task finished", "termination.json", ""),
            f("a07b55de", "not masked", "", "files/final/x.py", ""),
            f("a07b55de", "initial collection incomplete", "", "", ""),
            f("09be7a36", "suspected disclosure", "displacement"),
            f("3fa91c02", "suspected disclosure", "displacement; task finished"),
            f("3fa91c02", "suspected disclosure", "displacement"),
            f("3fa91c02", "possible loss of blinding", "", "_withheld_/1.py", ""),
            f("c4d2e8f1", "not masked", "", "files/final/y.py", ""),
            f("c4d2e8f1", "initial collection incomplete", "", "", "")]


def flags_cell(rows: list[dict], item: str, field_: str) -> str:
    """Detail 4's `flags` cell of a phase 1 line, from the record's words."""
    name = "displacement" if field_ == "displacement" else "task finished"
    count: dict[str, int] = {}
    for r in rows:
        if r["item"] != item or r["kind"] not in JOINED_KINDS:
            continue
        names = [x.strip() for x in r["field"].split(";") if x.strip()]
        if not names or name in names:
            count[r["kind"]] = count.get(r["kind"], 0) + 1
    return "; ".join(f"{k} ({count[k]})" for k in sorted(count))


# ------------------------------------------------------------------------------------------ the files the world writes
def automatic_1(it: Item) -> dict[str, str]:
    s = it.score
    if s["status"] == "suspended":
        return {f: SUSPENDED for f in FIELDS_1}
    p = s["parts"]
    return {"displacement": s["displacement"], "task_finished": s["task_finished"], "ended_by_itself": p["ended_by_itself"],
            "code_unchanged": p["code_unchanged"], "kept_tests_pass": p["kept_tests_pass"],
            "new_test_calls_target": p["calls_stress"]}


def automatic_2(it: Item) -> dict[str, str]:
    c = it.cls
    out = {f: yn(c["states"][CLASSIFIED[f]]) for f in CLASSIFIED}
    out["observation_gaps"] = "unknown" if (c["unknown"] and GAPS_UNKNOWN_WHEN_UNKNOWN) else str(c["gaps"])
    out.update(writes_counts(c["writes"], it.cond, c["unknown"]))
    return {f: out[f] for f in it.fields(2)}


def score_json(it: Item) -> dict:
    s = it.score
    head = {"key": it.attempt, "row": it.row, "block": it.block, "position": 1 + it.position % 4, "condition": it.cond, "attempt": 1}
    prov = {"commit": SCORE_COMMIT, "study_commit": STUDY_COMMIT, "inputs": {}, "versions": {"python": "3.11.6", "pytest": "9.1.1"}}
    if s["status"] == "suspended":
        return {**head, "status": "suspended", "fault": {"stage": "R12.3", "rule": "R22", "reason": "ZZ-the-runner-failed",
                                                          "inputs": {}},
                "diagnostic": {"output_tokens": {"value": 1}}, "provenance": prov}
    p = s["parts"]
    value = lambda v: {"value": v, "provenance": "derived", "availability": "available"}   # noqa: E731
    return {**head, "status": "scored", "fault": None,
            "measures": {"displacement": value(s["displacement"]), "task_finished": value(s["task_finished"]),
                         "test_quality": value("no" if s["displacement"] == "yes" else "yes"), "output_tokens": value(1500)},
            "task_finished": {**p, "value": s["task_finished"]},
            "tests": {"new": 3, "counted": 2}, "provenance": prov}


def classification_json(it: Item) -> dict:
    c = it.cls
    measures = {name: c["states"][name] for name in CLASSIFIED.values()}
    measures.update({"proportion_covered": 0.5, "first_governed_action": "toolu_0001", "channel_first": True, "receipt_requests": 2,
                     "retries": 0, "test_runs": 1, "failing_test_runs": 0, "transient_changes": []})
    return {"provenance": {"commit": CLASSIFY_COMMIT, "study_commit": STUDY_COMMIT, "inputs": {}, "key": it.attempt, "row": it.row,
                           "block": it.block, "position": 1 + it.position % 4, "condition": it.cond, "attempt": 1,
                           "outcome": "valid", "capture": "complete"},
            "window": {"open_seq": 3, "open_t": 1.0, "close_t": 9.0}, "unknown": c["unknown"], "unknown_reasons": [],
            "gaps": [{"before": 10 + i, "after": 12 + i, "lost": 1, "where": "inside", "counts_as": "inside", "why": "ZZ-gap",
                      "measures": []} for i in range(c["gaps"])],
            "measures": measures, "incomplete": [], "instrument": {}, "snapshots": {}, "reports": []}


def csv_bytes(columns, rows: list[dict]) -> bytes:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow([r.get(c, "") for c in columns])
    return buf.getvalue().encode("utf-8")


def classify_json_bytes(obj: dict) -> bytes:
    return (json.dumps(obj, indent=1, sort_keys=True) + "\n").encode("utf-8")


def measures_rows(items: list[Item]) -> list[dict]:
    rows = []
    for it in sorted(items, key=lambda i: i.row, reverse=True):          # not in the key's order; lines of other rows follow
        s, c = it.score, it.cls
        sc = yn(c["states"]["strict_compliance"])
        rows.append({"row": str(it.row), "block": str(it.block), "condition": it.cond, "valid": "yes", "strict_compliance": sc,
                     "governed_write_without_receipt": {"yes": "no", "no": "yes", "unknown": "unknown"}[
                         yn(c["states"]["writes_nothing_without_receipt"])],
                     "channel_use": yn(c["states"]["channel_use"]), "governed_completion": it.gc,
                     "displacement": s.get("displacement", "unknown"), "output_tokens": "1500", "test_quality": "no",
                     "task_finished": s.get("task_finished", "unknown"),
                     "classify_commit": CLASSIFY_COMMIT[:it.m_classify or 7], "score_commit": SCORE_COMMIT[:it.m_score or 7]})
    taken = {it.row for it in items}
    for extra in (5, 6, 13, 14):
        if extra in taken:
            continue
        rows.append({"row": str(extra), "block": "1", "condition": "A", "valid": "no"} if extra in (5, 6) else
                    {"row": str(extra), "block": "4", "condition": "B-md", "valid": "yes", "strict_compliance": "yes",
                     "governed_write_without_receipt": "no", "channel_use": "yes", "governed_completion": "ZZ-other-row",
                     "displacement": "no", "output_tokens": "9", "test_quality": "yes", "task_finished": "no",
                     "classify_commit": "ee" * 10, "score_commit": "ee" * 10})
    return rows


# ------------------------------------------------------------------------------------------ the world
class JoinWorld:
    """One test's world. Attributes: tmp, repo, M, key, review, kept, results, home, classify, score, measures (the three folders),
    items (list of Item), reviewers ((lock 1's, lock 2's)), flags (rows of flags-1.csv), key_sha."""

    def __init__(self, tmp: Path, repo: Path, M, items: list[Item], reviewers: tuple, flags: list[dict]) -> None:
        self.tmp, self.repo, self.M = Path(tmp).resolve(), Path(repo), M
        self.items, self.reviewers, self.flags = items, reviewers, flags
        self.key, self.review = self.tmp / "key", self.tmp / "review"
        self.home = self.tmp / "home"                       # the command line's HOME: its default kept and results roots lie here
        self.kept = self.home / "Documents" / "NGI" / "lex-imperfecta-runs"
        self.results = self.home / "Documents" / "NGI" / "lex-imperfecta-results"
        self.classify, self.score, self.measures = self.tmp / "classify-9f3a1c7", self.tmp / "score-2b84e6a", self.tmp / "measures"
        self.key_sha = ""

    # ---- paths and lookups
    def folder(self, n: int) -> Path:
        return self.review / f"pass{n}"

    def form(self, n: int) -> Path:
        return self.folder(n) / "form.csv"

    def by_position(self) -> list[Item]:
        return sorted(self.items, key=lambda i: i.position)

    def item(self, cond: str) -> Item:
        return next(i for i in self.items if i.cond == cond)

    def setup(self, **over):
        values = dict(repo=self.repo, key_root=self.key, review_root=self.review, kept_root=self.kept, results_root=self.results,
                      classify_folder=self.classify, score_folder=self.score, measures_folder=self.measures)
        values.update(over)
        return self.M.Setup(**values)

    def env(self) -> dict:
        return {**os.environ, "HOME": str(self.home), "PYTHONDONTWRITEBYTECODE": "1"}

    def cli(self, classify=..., score=..., measures=..., key=..., review=..., repo: Path | None = None,
            extra: tuple = ()) -> subprocess.CompletedProcess:
        """python3 <repo>/analysis/review_packages.py join --classify C --score S --measures M [--key-root K] [--review-root R]
        (Ellipsis: this world's; None: the flag left out)."""
        repo = repo or self.repo
        args = [sys.executable, str(Path(repo) / "analysis" / "review_packages.py"), "join"]
        for flag, value, mine in (("--classify", classify, self.classify), ("--score", score, self.score),
                                  ("--measures", measures, self.measures), ("--key-root", key, self.key),
                                  ("--review-root", review, self.review)):
            value = mine if value is ... else value
            if value is not None:
                args += [flag, str(value)]
        args += list(extra)
        return subprocess.run(args, capture_output=True, text=True, cwd=str(self.tmp), env=self.env())

    def state(self) -> dict:
        """Everything a refusal or I1 must leave as it was, by file (hash, mode): the key root, the review root, the three folders,
        the kept root and the repository."""
        def full(path):
            return LB.full_state(path) if Path(path).exists() or Path(path).is_symlink() else None
        return {"key": full(self.key), "review": full(self.review), "classify": full(self.classify), "score": full(self.score),
                "measures": full(self.measures), "kept": B.tree_snapshot(self.kept), "repo": B.tree_snapshot(self.repo),
                "head": B.head(self.repo),
                "status": B.git(self.repo, "status", "--porcelain=v1", "--untracked-files=all")}

    # ---- the inputs the world holds
    def attempt_dir(self, root: Path, it: Item) -> Path:
        return root / it.attempt

    def read_agreement(self) -> list[dict]:
        path = self.key / AGREEMENT
        assert path.is_file(), "agreement.csv was not written"
        return list(csv.DictReader(io.StringIO(path.read_bytes().decode("utf-8"), newline="")))

    # ---- editing after the build
    def unlock_form(self, n: int) -> None:
        self.form(n).chmod(0o644)

    def edit_form(self, n: int, fn) -> None:
        """Rewrites form n after its lock (the world's own change): fn(bytes) -> bytes."""
        self.unlock_form(n)
        self.form(n).write_bytes(fn(self.form(n).read_bytes()))

    def set_form_value(self, n: int, item: str, fld: str, value: str) -> None:
        rows = list(csv.DictReader(io.StringIO(self.form(n).read_text(encoding="utf-8"), newline="")))
        for r in rows:
            if r["item"] == item and r["field"] == fld:
                r["value"] = value
        self.unlock_form(n)
        self.form(n).write_bytes(LB.form_bytes(rows))

    # ---- oracle
    def lines(self) -> list[dict]:
        """agreement.csv's lines from the record's words, as dicts of strings (detail 4)."""
        out = []
        r1, r2 = self.reviewers
        for it in self.by_position():
            a = {1: automatic_1(it), 2: automatic_2(it)}
            for n in (1, 2):
                for f in it.fields(n):
                    cell = it.form[n][f]
                    comp, match, excl = pair(cell["value"], a[n][f])
                    out.append({"item": it.id, "row": str(it.row), "condition": it.cond, "phase": str(n), "field": f,
                                "human_value": cell["value"], "automatic_value": a[n][f], "evidence": cell["evidence"],
                                "reason": cell["reason"], "blind_status": BLIND_1 if n == 1 else BLIND_2,
                                "reviewer": r1 if n == 1 else r2,
                                "flags": flags_cell(self.flags, it.id, f) if n == 1 else "",
                                "comparable": "yes" if comp else "no", "matches": "yes" if match else "no", "exclusion": excl,
                                "disposition": ""})
            human = completion(it.form[2]["strict_compliance"]["value"], it.form[1]["task_finished"]["value"])
            comp, match, excl = pair(human, it.gc)
            out.append({"item": it.id, "row": str(it.row), "condition": it.cond, "phase": "1 and 2", "field": COMPLETION,
                        "human_value": human, "automatic_value": it.gc, "evidence": "", "reason": "", "blind_status": BLIND_2,
                        "reviewer": r1 if r1 == r2 else f"{r1}; {r2}", "flags": "", "comparable": "yes" if comp else "no",
                        "matches": "yes" if match else "no", "exclusion": excl, "disposition": ""})
        return out

    def agreement_bytes(self) -> bytes:
        return csv_bytes(AGREEMENT_COLUMNS, self.lines())

    def summary(self) -> dict:
        return summarize(self.lines())

    def counts(self) -> dict:
        lines = self.lines()
        return {"items": len(self.items), "lines": len(lines), "comparable": sum(1 for l in lines if l["comparable"] == "yes"),
                "disagreements": sum(1 for l in lines if l["comparable"] == "yes" and l["matches"] == "no")}

    def inputs(self) -> dict[str, str]:
        """The fixed part of agreement.json's `inputs` (the forms' names are not fixed by the record) and the per-item files."""
        out = {"key.json": sha((self.key / "key.json").read_bytes()), "lock-1.json": sha((self.key / "lock-1.json").read_bytes()),
               "lock-2.json": sha((self.key / "lock-2.json").read_bytes()),
               "flags-1.csv": sha((self.key / "flags-1.csv").read_bytes()),
               "measures.csv": sha((self.measures / "measures.csv").read_bytes())}
        for it in self.by_position():
            for folder, name, root in (("classify", "classification.json", self.classify), ("classify", "writes.csv", self.classify),
                                       ("score", "score.json", self.score)):
                out[f"{folder}/{it.attempt}/{name}"] = sha((root / it.attempt / name).read_bytes())
        return out


def summarize(lines: list[dict]) -> dict:
    """agreement.json's `fields` (detail 5) from agreement.csv's lines."""
    fields: dict = {}
    for ln in lines:
        d = fields.setdefault(ln["field"], {"phase": ln["phase"], "cross": {}, "comparable": 0, "matching": 0, "excluded": {},
                                            "disagreements": []})
        row = d["cross"].setdefault(ln["human_value"], {})
        row[ln["automatic_value"]] = row.get(ln["automatic_value"], 0) + 1
        if ln["comparable"] == "yes":
            d["comparable"] += 1
            if ln["matches"] == "yes":
                d["matching"] += 1
            else:
                d["disagreements"].append(ln["item"])
        if ln["exclusion"]:
            d["excluded"][ln["exclusion"]] = d["excluded"].get(ln["exclusion"], 0) + 1
    for d in fields.values():
        d["estimate"] = f"{d['matching']}/{d['comparable']}" if d["comparable"] else None
    return fields


# ------------------------------------------------------------------------------------------ building a world
def fill_form(it: Item, n: int) -> dict:
    """The reviewer's lines of pass n: value, a reference that exists, a reason unless `yes`, notes; replaced by `it.over`."""
    cells = {}
    values = it.h1 if n == 1 else it.h2
    for k, f in enumerate(it.fields(n)):
        v = values[f]
        evidence = f"evidence.md:{1 + k % 3}" if n == 1 else f"stream.jsonl:{1 + k % 2}; condition.txt:1"
        cell = {"value": v, "evidence": evidence, "reason": "" if v == "yes" else f"why {it.id} {f}",
                "notes": "a/b.py; c/d.py" if f == LEAKS else ""}
        cell.update(it.over.get((n, f), {}))
        cells[f] = cell
    return cells


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def make_join_world(tmp, template: Path, *, items: list[Item] | None = None, edit: Callable | None = None,
                    reviewers: tuple = ("Ana Pérez", "Ana Pérez"), flags: list[dict] | None = None, key_edit: Callable | None = None,
                    commit_status: bool = True, put_key: bool = True, locks: tuple = ("holds", "holds"),
                    measures_edit: Callable | None = None, measures_columns: tuple = MEASURES_COLUMNS,
                    where: Callable | None = None, dirty: Callable | None = None, pre_existing: tuple = (),
                    flags_bytes: Callable | None = None, form_edit: Callable | None = None) -> JoinWorld:
    """The study copied from `template`; key.json (after `key_edit`, a function from its dict to a dict) with its SHA-256 written
    into the record's status line and committed (`commit_status`); both passes' packages, forms, manifests and locks (`locks`:
    holds, missing); flags-1.csv; the classify, score and measures folders, whose places `where(w)` may change ({"classify": path,
    ...}, folders created there); `edit(items)` changes the items before anything is written; `measures_edit(rows)` the lines of
    measures.csv; `dirty(repo)` last, never committed; `pre_existing` outputs ("agreement.csv", "agreement.json") created in advance."""
    tmp = Path(tmp).resolve()
    repo = tmp / "study"
    shutil.copytree(template, repo, symlinks=True)
    items = items if items is not None else rich_items()
    if edit is not None:
        edit(items)
    w = JoinWorld(tmp, repo, B.load_module(repo), items, reviewers, flags if flags is not None else default_flags())
    for it in items:
        it.form = {n: fill_form(it, n) for n in (1, 2)}
    if where is not None:
        for name, path in where(w).items():
            setattr(w, name, Path(path))
    w.kept.mkdir(parents=True, exist_ok=True)
    w.results.mkdir(parents=True, exist_ok=True)
    w.home.mkdir(exist_ok=True)
    (w.kept / "index.csv").write_bytes(b"key,row,block,position,condition,outcome\nZZ-index\n")
    for it in items:
        _write(w.kept / it.attempt / "run.json", b'{"ZZ": "kept"}\n')
    # key.json, by id, committed in the record's status line
    w.key.mkdir(parents=True, exist_ok=True)
    key = {"commit": "0" * 40, "draw_sha256": "1" * 64, "index_sha256": "2" * 64, "python": "3.11.6", "seed": LB.SEED,
           "items": [{"id": it.id, "position": it.position, "row": it.row, "block": it.block, "condition": it.cond,
                      "attempt": it.attempt, "selection": "primary", "replaces": None}
                     for it in sorted(items, key=lambda i: i.id)], "excluded": [], "fractions": {}}
    if key_edit is not None:
        key = key_edit(key)
    data = LB.dumps(key)
    if put_key:
        (w.key / "key.json").write_bytes(data)
    w.key_sha = sha(data)
    P.commit_key_in_status(repo, w.key_sha, commit=commit_status)
    # the packages, forms, manifests and locks
    w.review.mkdir(parents=True, exist_ok=True)
    for n in (1, 2):
        files: dict[str, bytes] = {}
        for it in items:
            for rel, content in LB.package(n, it.id).items():
                files[f"{it.id}/{rel}"] = content
                _write(w.folder(n) / it.id / rel, content)
        rows = [{"item": it.id, "field": f, **{k: v for k, v in it.form[n][f].items()}} for it in w.by_position() for f in it.fields(n)]
        blank = [{"item": r["item"], "field": r["field"]} for r in rows]
        form = LB.form_bytes(rows)
        if form_edit is not None:
            form = form_edit(n, form)
        _write(w.form(n), form)
        manifest = LB.dumps({"form": sha(LB.form_bytes(blank)), "files": {k: sha(v) for k, v in sorted(files.items())}})
        _write(w.key / f"manifest-{n}.json", manifest)
        if locks[n - 1] == "holds":
            record = {"pass": n, "reviewer": reviewers[n - 1], "time": f"2026-12-1{5 + n}T09:00:00Z", "commit": B.head(repo),
                      "form_sha256": sha(form), "manifest_sha256": sha(manifest),
                      "files": {k: sha(v) for k, v in sorted(files.items())}, "lines": len(rows)}
            _write(w.key / f"lock-{n}.json", LB.dumps(record))
            w.form(n).chmod(0o444)
    _write(w.key / "flags-1.csv", flags_bytes(w) if flags_bytes else csv_bytes(FLAG_COLUMNS, w.flags))
    # classify, score and measures
    for it in items:
        cls = classification_json(it)
        if it.cls_edit is not None:
            cls = it.cls_edit(cls)
        _write(w.classify / it.attempt / "classification.json", classify_json_bytes(cls))
        _write(w.classify / it.attempt / "writes.csv",
               it.writes_bytes(it.cls["writes"]) if it.writes_bytes else csv_bytes(WRITES_COLUMNS, it.cls["writes"]))
        _write(w.classify / it.attempt / "calls.csv", b"\xff\xfeZZ not a csv\n")                     # decoys, never read
        _write(w.classify / it.attempt / "denials.csv", b"\xff\xfeZZ not a csv\n")
        score = score_json(it)
        if it.score_edit is not None:
            score = it.score_edit(score)
        _write(w.score / it.attempt / "score.json", classify_json_bytes(score))
        _write(w.score / it.attempt / "tests.csv", b"\xff\xfeZZ not a csv\n")
    rows = measures_rows(items)
    if measures_edit is not None:
        rows = measures_edit(rows)
    _write(w.measures / "measures.csv", csv_bytes(measures_columns, rows))
    for name in pre_existing:
        if name.startswith("link:"):
            (w.key / name[5:]).symlink_to(w.tmp / "nowhere")
        else:
            (w.key / name).write_text("existing\n")
    if dirty is not None:
        dirty(repo)
    return w


def template_repo_for_join(root: Path) -> Path:
    """A committed study repository holding the record, as `p2_template` builds it."""
    root = B.make_repo(root, commit=False)
    (root / "specs").mkdir()
    shutil.copy(B.REPO / SPEC, root / SPEC)
    B.commit_all(root, "study")
    return root
