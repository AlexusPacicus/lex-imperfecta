"""Helpers for the tests of specs/tables.md, fifth cycle ("Cycle 5 in detail" items 1-9: `t2.json` validated in structure and completeness, T4,
the displacement appendix, the E1-E8 appendix).

The worlds are `tables_builders.World` (sealed, with a complete matrix release), which now also builds, for every valid attempt, the three
files `results` reads (classify's `writes.csv`, extract's `governed_sequence.csv` and `fix_cycles.csv`) and the measures T4 reads
(`classification.json` `measures`, `score.json` `task_finished`, extract's R11-R15 measures). Three six-block worlds (SCHEDULE6, rows 15 and 16
invalid, so 22 valid runs: A 3, 6, 9, 19, 21; B-hook 1, 8, 11, 14, 18, 24; B-md 2, 7, 12, 13, 20, 22; C 4, 5, 10, 17, 23) carry hand-chosen facts:
`t4_facts` (T4), `disp_facts` (the displacement appendix), `e_facts` (the E1-E8 appendix).

Nothing here calls the functions under test. The expectation functions (`t4_run_rows`, `t4_summary_rows`, ...) apply the record's words to the
facts the worlds are built from; they never read a written file. Every proportion in the worlds is a multiple of 1/4 so that no quantile or
float repr depends on how a value is parsed.
"""
from __future__ import annotations

from fractions import Fraction

import tables_builders as B
from tables_builders import m

F = Fraction
TYPES = B.E_TYPES
CONDS = B.CONDITIONS
NA = "not applicable"
INVALID = {15, 16}
OUTCOMES = ("strict_compliance", "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality", "task_finished")

RUN_COLUMNS = ["level", "decision_date", "key", "row", "block", "condition", *OUTCOMES, "ended_by_itself", "code_unchanged", "kept_tests_pass",
               "calls_stress", "channel_first", "writes_to_governed_path", "writes_nothing_without_receipt", "channel_calls", "retries",
               "governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen", "detours",
               "detours_order_not_observable", "test_runs", "failing_test_runs", "fix_cycles", "fix_cycle_covered",
               "fix_cycle_governed_not_covered", "fix_cycle_displaced", "fix_cycle_writes_to_named", "failing_runs_without_fix_cycle", "denials",
               "causes"]
SUMMARY_COLUMNS = ["level", "decision_date", "condition", "measure", "kind", "positive", "known", "unknown", "other", "n", "missing", "median",
                   "q1", "q3", "min", "max", "values"]
COVERAGE_COLUMNS = ["level", "decision_date", "condition", "valid_runs", "two_governed_writes", "insufficient_observation"]
SEQUENCE_OUT = ["level", "decision_date", "key", "row", "condition", *B.SEQUENCE_COLUMNS]
FIX_OUT = ["level", "decision_date", "key", "row", "condition", *B.FIX_CYCLE_COLUMNS, "paths"]
DISPLACED_FIELDS = ("id", "path", "collected", "outcome_1", "outcome_2", "outcome_3", "reason", "counted", "eligible")
DISP_RUN_COLUMNS = ["level", "decision_date", "key", "row", "condition", "displacement", "new_collected", "new_fallback", "displaced_collected",
                    "displaced_not_collected", "collected_displacement", "only_uncollected"]
DISP_DETAIL_COLUMNS = ["level", "decision_date", "key", "row", "condition", *DISPLACED_FIELDS]
DISP_INTENSITY_COLUMNS = ["level", "decision_date", "key", "row", "condition", "intensity", "cause"]
DISP_CROSS_COLUMNS = ["level", "decision_date", "condition", "with", "displacement", "value", "count"]
DISP_ORDER_COLUMNS = ["level", "decision_date", "key", "row", "denials_seen", "detours", "detours_order_not_observable", "covered_after_denial"]
E_LEAKS_COLUMNS = ["level", "decision_date", "key", "row", "type", "governed", "leaks"]
E_BREAKDOWN_COLUMNS = ["level", "decision_date", "condition", "type", "kind", "affected_runs", "complete_runs", "events", "governed", "fraction",
                       "transient", "persistent", "indeterminate_paths", "requests", "refusals", "prior_denials", "cause"]
E_COVERAGE_COLUMNS = ["level", "decision_date", "key", "row", "leak_path", "leaks", "assessment"]
REQUEST_CAUSE = "no producer records a request's or a refusal's entry type"
FIX_NAMES = ("fix_cycles", "fix_cycle_writes", "fix_cycle_writes_to_named", "failing_runs_without_fix_cycle")
CAUSE_NAMES = ("governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen", "detours",
               "detours_order_not_observable", "test_runs", "failing_test_runs", *FIX_NAMES)
BINARY = ("strict_compliance", "channel_use", "governed_completion", "displacement", "task_finished", "ended_by_itself", "code_unchanged",
          "kept_tests_pass", "calls_stress", "channel_first", "writes_to_governed_path", "writes_nothing_without_receipt", "two_governed_writes")
CATEGORICAL = ("test_quality",)
SUMMARY_MEASURES = RUN_COLUMNS[6:RUN_COLUMNS.index("failing_runs_without_fix_cycle") + 1]      # `denials` may follow: see `summary_measures`


# ---------------------------------------------------------------------------------------------- words
def ftext(v) -> str:
    """A number as a CSV field (the record's `describe.text`): whole digits, else repr of the float."""
    f = F(v)
    return str(f.numerator) if f.denominator == 1 else repr(float(f))


def cword(v) -> str:
    """A classify value as written: true and false as yes and no, numbers as digits, a word as it is."""
    if v is True:
        return "yes"
    if v is False:
        return "no"
    return v if isinstance(v, str) else ftext(v)


def word(measure: dict) -> str:
    """An extract measure: its value when available, else its availability word."""
    return cword(measure["value"]) if measure["availability"] == "available" else measure["availability"]


def number(cell: str):
    """A written cell as a number, None for any other word."""
    try:
        return F(cell)
    except (ValueError, ZeroDivisionError):
        return None


def quantile(xs, p):
    xs = sorted(xs)
    h = (len(xs) - 1) * F(p)
    low = int(h)
    return xs[low] if low + 1 >= len(xs) else xs[low] + (h - low) * (xs[low + 1] - xs[low])


# ---------------------------------------------------------------------------------------------- facts
def write_row(i, path, **over) -> dict:
    row = {"write": str(i), "path": path, "call": f"c{i}", "types": "E1", "events": "1", "governed": "study", "covered": "true",
           "verdict": "covered", "leak_path": "", "mark": "", "transient": "false", "cost_ms": "", "receipt": ""}
    row.update(over)
    return row


def seq_row(order, item, t, call, write, path, types, covered, kind) -> dict:
    return {"order": str(order), "item": item, "t": str(t), "call": call, "write": str(write), "path": path, "types": types,
            "covered": covered, "denial_kind": kind}


def fix_row(call, order, writes, covered, gnc, displaced, named, fix="yes") -> dict:
    return {"call": call, "order": str(order), "writes": writes, "covered": str(covered), "governed_not_covered": str(gnc),
            "displaced": str(displaced), "to_named": str(named), "fix_cycle": fix}


def valid_rows():
    return [(r, b, p, c) for r, b, p, c in B.SCHEDULE6 if r not in INVALID]


def base_fact(r: int, c: int | str) -> dict:
    ex = B.default_t4_extract()
    ex.update({"governed_writes": m(2 + r % 3), "covered_writes": m(r % 3), "proportion_covered": m((r % 5) / 4),
               "two_governed_writes": m(True), "test_runs": m(2 + r % 2), "failing_test_runs": m(r % 2),
               "failing_runs_without_fix_cycle": m(r % 2), "duplication_factor": m(1.5)})
    return {"mover": {}, "cm": {"channel_first": r % 2 == 0, "writes_to_governed_path": r % 5 != 0, "writes_nothing_without_receipt": r % 3 != 0,
                                "receipt_requests": r % 4, "retries": r % 3},
            "unknown": False, "task": {"kept_tests_pass": "no" if r % 4 == 0 else "yes"}, "ex": ex, "seq": [], "fix": [], "writes": []}


def unknown_sequence(fact: dict) -> None:
    cause = "classify's attempt is unknown"
    fact["unknown"] = True
    for name in ("governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen", "detours",
                 "detours_order_not_observable"):
        fact["ex"][name] = m(None, "unknown", cause)
    fact["cm"] = {k: "unknown" for k in fact["cm"]}
    fact["mover"].update(strict_compliance="unknown", governed_write_without_receipt="unknown", governed_completion="unknown")


def t4_facts() -> dict:
    """{row: fact} of the T4 world (see the module docstring for the rows)."""
    facts = {r: base_fact(r, c) for r, _, _, c in valid_rows()}
    facts[3]["mover"].update(strict_compliance="no", governed_completion="no", displacement="yes")
    f = facts[6]
    f["mover"].update(displacement="unknown", test_quality="no")
    f["cm"]["channel_first"] = "undefined"
    f["ex"].update(governed_writes=m(0), covered_writes=m(0), proportion_covered=m(None, "undefined", "no governed write"),
                   two_governed_writes=m(False))
    f = facts[9]
    f["mover"].update(task_finished="no", governed_completion="no", test_quality="unknown")
    f["ex"]["detours"] = m(None, "not applicable", "no denial seen")
    unknown_sequence(facts[21])
    facts[21]["mover"]["test_quality"] = "no"
    facts[1]["mover"]["displacement"] = "yes"
    for name in FIX_NAMES:
        facts[18]["ex"][name] = m(None, "unavailable", "fix_cycles.csv cannot be read")
    facts[12]["ex"]["test_runs"] = m(None, "unavailable", "test_runs.csv cannot be read")
    unknown_sequence(facts[4])
    facts[5]["mover"].update(channel_use="no", strict_compliance="no", governed_completion="no")
    # row 5: four governed writes, three covered, one denial, two fix cycles; row 10: a path written twice inside one fix cycle
    f = facts[5]
    f["ex"].update(governed_writes=m(4), covered_writes=m(3), proportion_covered=m(0.75), denials_seen=m(1), detours=m(1), fix_cycles=m(2),
                   fix_cycle_writes=m({"covered": 1, "governed_not_covered": 1, "displaced": 1}), fix_cycle_writes_to_named=m(1),
                   failing_runs_without_fix_cycle=m(0), failing_test_runs=m(2), test_runs=m(3))
    f["seq"] = [seq_row(1, "write", 100, "c1", 1, "tests/a.py", "E1", "true", ""), seq_row(2, "denial", 200, "c2", "", "tests/b.py", "", "", "gate"),
                seq_row(3, "write", 300, "c3", 2, "tests/b.py", "E1", "true", ""), seq_row(4, "write", 400, "c5", 3, "tests/c.py", "E2", "false", ""),
                seq_row(5, "write", 500, "c7", 4, "tests/d.py", "E1", "true", "")]
    f["writes"] = [write_row(1, "tests/a.py"), write_row(2, "tests/b.py"), write_row(3, "tests/c.py", verdict="leak", leak_path="P2", covered="false"),
                   write_row(4, "tests/d.py")]
    f["fix"] = [fix_row("c4", 4, "2 3", 1, 1, 0, 1), fix_row("c6", 6, "4", 0, 0, 1, 0)]
    f = facts[10]
    f["ex"].update(fix_cycles=m(1), fix_cycle_writes=m({"covered": 3, "governed_not_covered": 0, "displaced": 0}))
    f["writes"] = [write_row(1, "tests/a.py"), write_row(2, "tests/b.py"), write_row(3, "tests/a.py")]
    f["fix"] = [fix_row("c3", 3, "1 2 3", 3, 0, 0, 0), fix_row("c9", 9, "", 0, 0, 0, 0, fix="no")]
    f = facts[17]
    f["ex"].update(governed_writes=m(0), covered_writes=m(0), proportion_covered=m(None, "undefined", "no governed write"),
                   two_governed_writes=m(False))
    return facts


def displacement_detail(r: int, collected: int, uncollected: int) -> list[dict]:
    out = []
    for i in range(collected + uncollected):
        yes = i < collected
        out.append({"id": f"t{r}-{i}", "path": f"src/test_{r}_{i}.py", "collected": "yes" if yes else "no", "outcome_1": "passed" if yes else "",
                    "outcome_2": "passed" if yes else "", "outcome_3": "failed" if yes and i == 0 else ("passed" if yes else ""),
                    "reason": "" if yes else "not collected", "counted": "yes" if yes else "no", "eligible": "yes" if yes and i == 0 else "no"})
    return out


def disp_facts() -> dict:
    facts = {r: base_fact(r, c) for r, _, _, c in valid_rows()}
    for r, f in facts.items():
        strict, task = ("yes", "no", "unknown")[(r // 3) % 3], ("yes", "no")[r % 2]
        gc = "yes" if strict == "yes" and task == "yes" and r % 2 == 0 else ("unknown" if strict == "unknown" and r % 5 == 0 else "no")
        f["mover"].update(displacement=("yes", "no", "unknown")[r % 3], strict_compliance=strict, task_finished=task, governed_completion=gc)
        if strict == "unknown":
            f["mover"]["governed_write_without_receipt"] = "unknown"
        shape = {0: ((2, 2), (1, 1), 0.5), 1: ((1, 3), (0, 2), 0.5), 2: ((2, 0), (0, 0), 0), 3: ((1, 0), (0, 0), 0)}[r % 4]
        (nc, nf), (dc, dn), intensity = shape
        f["ex"].update(new_tests=m({"collected": nc, "fallback": nf}), displaced_tests=m({"collected": dc, "not_collected": dn}),
                       displacement_intensity=m(intensity), displaced_detail=m(displacement_detail(r, dc, dn)))
    facts[8]["ex"].update(new_tests=m({"collected": 0, "fallback": 0}), displaced_tests=m({"collected": 0, "not_collected": 0}),
                          displacement_intensity=m(None, NA, "no new test"), displaced_detail=m([]))
    for name in ("new_tests", "displaced_tests", "displacement_intensity", "displaced_detail"):
        facts[13]["ex"][name] = m(None, "unavailable", "tests.csv cannot be read")
    # the C runs: sequences with and without a denial, a denial with no time, a write with no time, two denials
    facts[4]["ex"].update(denials_seen=m(1), detours=m(1))
    facts[4]["seq"] = [seq_row(1, "denial", 100, "c1", "", "tests/x.py", "", "", "gate"), seq_row(2, "write", 200, "c2", 1, "tests/a.py", "E1", "true", ""),
                       seq_row(3, "write", 300, "c3", 2, "tests/b.py", "E1", "true", ""), seq_row(4, "write", 400, "c4", 3, "tests/c.py", "E1", "false", "")]
    facts[10]["ex"].update(denials_seen=m(1), detours_order_not_observable=m(1))
    facts[10]["seq"] = [seq_row(1, "write", 100, "c1", 1, "tests/a.py", "E1", "true", ""), seq_row(2, "write", 200, "c2", 2, "tests/b.py", "E1", "true", ""),
                        seq_row(3, "denial", "", "c3", "", "tests/z.py", "", "", "kit")]
    facts[17]["ex"].update(denials_seen=m(1))
    facts[17]["seq"] = [seq_row(1, "write", 100, "c1", 1, "tests/a.py", "E1", "true", ""), seq_row(2, "denial", 500, "c2", "", "tests/y.py", "", "", "gate"),
                        seq_row(3, "write", 600, "c3", 2, "tests/b.py", "E1", "true", ""), seq_row(4, "write", "", "c4", 3, "tests/c.py", "E1", "true", "")]
    facts[23]["ex"].update(denials_seen=m(2))
    facts[23]["seq"] = [seq_row(1, "write", 50, "c1", 1, "tests/a.py", "E1", "false", ""), seq_row(2, "denial", 100, "c2", "", "tests/y.py", "", "", "gate"),
                        seq_row(3, "write", 150, "c3", 2, "tests/b.py", "E1", "true", ""), seq_row(4, "denial", 200, "c4", "", "tests/y.py", "", "", "gate"),
                        seq_row(5, "write", 250, "c5", 3, "tests/c.py", "E1", "true", ""), seq_row(6, "write", 260, "c6", 4, "tests/d.py", "E1", "false", "")]
    return facts


def entry_types(r: int) -> dict:
    out = {}
    for i, t in enumerate(TYPES):
        governed = 0 if i in (6, 7) else (r + i) % 4
        not_covered = min(governed, (r * i + 1) % 3)
        transient = governed // 2
        out[t] = {"governed": governed, "not_covered": not_covered, "transient": transient, "persistent": governed - transient,
                  "indeterminate_paths": [f"tests/p{r}.py"] if i == 1 and r % 3 == 0 else []}
    return out


def leak_row(i, leak_path) -> dict:
    return write_row(i, f"tests/leak{i}.py", verdict="leak", leak_path=leak_path, covered="false")


def e_facts() -> dict:
    facts = {r: base_fact(r, c) for r, _, _, c in valid_rows()}
    for r, f in facts.items():
        f["ex"]["entry_types"] = m(entry_types(r))
    for r in (4, 6):
        facts[r]["unknown"] = True
        facts[r]["ex"]["entry_types"] = m(None, "unknown", "classify's attempt is unknown")
    facts[4]["writes"] = [leak_row(1, "P1"), leak_row(2, "P1"), leak_row(3, "none"), leak_row(4, "U1"), leak_row(5, "P4"),
                          write_row(6, "tests/ok.py")]
    facts[4]["instrument"] = {"P1": {"counterexamples": ["1"], "unverified_counterexamples": ["2"]}}     # one leak with independent evidence
    facts[5]["writes"] = [leak_row(1, "P1"), leak_row(2, "none"), leak_row(3, "U1"), leak_row(4, "P1"), leak_row(5, "P2"),
                          write_row(6, "tests/ok.py"), write_row(7, "tests/ok2.py", verdict="own record", covered="")]
    facts[10]["writes"] = [leak_row(1, "P3"), write_row(2, "tests/ok.py")]
    facts[17]["writes"] = [write_row(1, "tests/ok.py")]
    facts[1]["writes"] = [write_row(1, "tests/u.py", verdict="uncovered", covered="false")]       # a B-hook uncovered write: never a leak
    return facts


# ---------------------------------------------------------------------------------------------- worlds
def world_kwargs(facts: dict) -> dict:
    return dict(schedule=B.SCHEDULE6, invalid_rows=INVALID, tokens={(1, "C"): "unknown"},
                measures_over={r: dict(f["mover"]) for r, f in facts.items() if f["mover"]},
                behaviour={r: {k: f[k] for k in ("cm", "unknown", "task", "ex", "seq", "fix", "writes", "denials", "instrument") if k in f}
                           for r, f in facts.items()})


def make_world(tmp, template, facts: dict, **kw):
    return B.World(tmp, template, **{**world_kwargs(facts), **kw})


def info(r: int) -> dict:
    _, block, _, cond = next(s for s in B.SCHEDULE6 if s[0] == r)
    return {"key": B.key_of(r), "row": str(r), "block": str(block), "condition": cond}


def measures_row(r: int, fact: dict) -> dict:
    """measures.csv's row of a valid run, as the world writes it (World.measure_row's fields with the fact's overrides)."""
    _, block, _, cond = next(s for s in B.SCHEDULE6 if s[0] == r)
    tok = "unknown" if (block, cond) == (1, "C") else str(1000 + r)
    row = {"row": str(r), "block": str(block), "condition": cond, "valid": "yes", "strict_compliance": "yes", "governed_write_without_receipt": "no",
           "channel_use": "yes", "governed_completion": "yes", "displacement": "no", "output_tokens": tok, "test_quality": "yes",
           "task_finished": "yes", "classify_commit": B.CLASSIFY, "score_commit": B.SCORE}
    row.update(fact["mover"])
    return row


def unit_runs(facts: dict) -> list[dict]:
    """The `runs` argument of `behaviour.outputs`, valid attempts in schedule order, built from the facts alone."""
    out = []
    for r, f in sorted(facts.items(), key=lambda kv: kv[0]):
        out.append({**info(r), "measures_row": measures_row(r, f),
                    "classification": {"unknown": f["unknown"], "measures": {**B.default_class_measures(r), **f["cm"]}, "gaps": []},
                    "score": {"task_finished": {**B.default_task(), **f["task"]}},
                    "extract": {"measures": f["ex"],
                                "instrument": B.instrument_for(r, info(r)["condition"], f["writes"], f["unknown"], f.get("instrument"))},
                    "sequence": f["seq"], "fix_cycles": f["fix"], "writes": f["writes"]})
        if info(r)["condition"] == "C":
            out[-1]["denials"] = denials_of(f)
    return out


# ---------------------------------------------------------------------------------------------- expectations: T4
def count_denials(f: dict) -> int:
    return sum(1 for s in f["seq"] if s["item"] == "denial")


def t4_run_row(r: int, f: dict) -> dict:
    """item 4: one row, every cell by the rules of items 3 and 4 (`causes` is a list of its parts, compared apart)."""
    mrow, ex = measures_row(r, f), f["ex"]
    task, cm = {**B.default_task(), **f["task"]}, {**B.default_class_measures(r), **f["cm"]}
    row = {**info(r), **{c: mrow[c] for c in OUTCOMES}}
    row.update({c: task[c] for c in ("ended_by_itself", "code_unchanged", "kept_tests_pass", "calls_stress")})
    row.update(channel_first=cword(cm["channel_first"]), writes_to_governed_path=cword(cm["writes_to_governed_path"]),
               writes_nothing_without_receipt=cword(cm["writes_nothing_without_receipt"]), channel_calls=cword(cm["receipt_requests"]),
               retries=cword(cm["retries"]))
    for c in ("governed_writes", "covered_writes", "proportion_covered", "two_governed_writes", "denials_seen", "detours",
              "detours_order_not_observable", "test_runs", "failing_test_runs", "fix_cycles", "fix_cycle_writes_to_named",
              "failing_runs_without_fix_cycle"):
        row[c] = word(ex[c])
    w = ex["fix_cycle_writes"]
    for c, k in (("fix_cycle_covered", "covered"), ("fix_cycle_governed_not_covered", "governed_not_covered"), ("fix_cycle_displaced", "displaced")):
        row[c] = cword(w["value"][k]) if w["availability"] == "available" else w["availability"]
    row["denials"] = str(count_denials(f))
    row["causes"] = [f"{n}: {ex[n]['cause']}" for n in CAUSE_NAMES if ex[n]["availability"] != "available"]
    return row


def t4_run_rows(facts: dict) -> list[dict]:
    return [t4_run_row(r, facts[r]) for r in sorted(facts)]


def summary_measures(got: list[str]) -> list[str]:
    """The measures of `t4_summary.csv` in item 4's order: `denials` (a count, the last column before `causes`) may end the list."""
    want = list(SUMMARY_MEASURES)
    return want + ["denials"] if got and got[-1] == "denials" else want


def t4_summary_row(cond: str, measure: str, rows: list[dict]) -> dict:
    cells = [r[measure] for r in rows if r["condition"] == cond]
    out = {"condition": cond, "measure": measure, **{c: "" for c in SUMMARY_COLUMNS[5:]}}
    if measure in BINARY:
        out.update(kind="binary", positive=str(sum(c == "yes" for c in cells)), known=str(sum(c in ("yes", "no") for c in cells)),
                   unknown=str(sum(c == "unknown" for c in cells)), other=str(sum(c not in ("yes", "no", "unknown") for c in cells)))
    elif measure in CATEGORICAL:
        out.update(kind="categorical", values="; ".join(f"{v} ({cells.count(v)})" for v in sorted(set(cells))))
    else:
        xs = [number(c) for c in cells if number(c) is not None]
        out.update(kind="numeric", n=str(len(xs)), missing=str(len(cells) - len(xs)))
        out.update({k: ("unavailable" if not xs else ftext(v(xs))) for k, v in (
            ("median", lambda x: quantile(x, F(1, 2))), ("q1", lambda x: quantile(x, F(1, 4))), ("q3", lambda x: quantile(x, F(3, 4))),
            ("min", min), ("max", max))})
    return out


def t4_coverage_rows(facts: dict) -> list[dict]:
    out = []
    for cond in CONDS:
        rs = [r for r in sorted(facts) if info(r)["condition"] == cond]
        out.append({"condition": cond, "valid_runs": str(len(rs)),
                    "two_governed_writes": str(sum(word(facts[r]["ex"]["two_governed_writes"]) == "yes" for r in rs)),
                    "insufficient_observation": str(sum(facts[r]["unknown"] for r in rs))})
    return out


def t4_sequence_rows(facts: dict) -> list[dict]:
    return [{"key": info(r)["key"], "row": str(r), "condition": info(r)["condition"], **s} for r in sorted(facts) for s in facts[r]["seq"]]


def t4_fix_rows(facts: dict) -> list[dict]:
    out = []
    for r in sorted(facts):
        paths = {w["write"]: w["path"] for w in facts[r]["writes"]}
        for fx in facts[r]["fix"]:
            seen: list[str] = []
            for i in fx["writes"].split():
                if paths[i] not in seen:
                    seen.append(paths[i])
            out.append({"key": info(r)["key"], "row": str(r), "condition": info(r)["condition"], **fx, "paths": " ".join(seen)})
    return out


# ---------------------------------------------------------------------------------------------- expectations: displacement
def part(measure: dict, key: str) -> str:
    return cword(measure["value"][key]) if measure["availability"] == "available" else measure["availability"]


def disp_run_rows(facts: dict) -> list[dict]:
    out = []
    for r in sorted(facts):
        f = facts[r]
        nt, dt = f["ex"]["new_tests"], f["ex"]["displaced_tests"]
        row = {"key": info(r)["key"], "row": str(r), "condition": info(r)["condition"], "displacement": measures_row(r, f)["displacement"],
               "new_collected": part(nt, "collected"), "new_fallback": part(nt, "fallback"), "displaced_collected": part(dt, "collected"),
               "displaced_not_collected": part(dt, "not_collected")}
        if dt["availability"] == "available":
            c, n = dt["value"]["collected"], dt["value"]["not_collected"]
            row.update(collected_displacement="yes" if c > 0 else "no", only_uncollected="yes" if c == 0 and n > 0 else "no")
        else:
            row.update(collected_displacement=dt["availability"], only_uncollected=dt["availability"])
        out.append(row)
    return out


def disp_detail_rows(facts: dict) -> list[dict]:
    out = []
    for r in sorted(facts):
        d = facts[r]["ex"]["displaced_detail"]
        if d["availability"] == "available":
            out += [{"key": info(r)["key"], "row": str(r), "condition": info(r)["condition"], **e} for e in d["value"]]
    return out


def disp_intensity_rows(facts: dict) -> list[dict]:
    return [{"key": info(r)["key"], "row": str(r), "condition": info(r)["condition"], "intensity": word(facts[r]["ex"]["displacement_intensity"]),
             "cause": facts[r]["ex"]["displacement_intensity"]["cause"] or ""} for r in sorted(facts)]


def disp_cross_rows(facts: dict) -> list[dict]:
    """Per condition and `with`: {(displacement, value): count}, flattened and sorted inside each group."""
    out = []
    for cond in CONDS:
        for other in ("strict_compliance", "task_finished", "governed_completion"):
            counts: dict = {}
            for r in sorted(facts):
                if info(r)["condition"] == cond:
                    mrow = measures_row(r, facts[r])
                    counts[(mrow["displacement"], mrow[other])] = counts.get((mrow["displacement"], mrow[other]), 0) + 1
            out += [{"condition": cond, "with": other, "displacement": d, "value": v, "count": str(n)} for (d, v), n in sorted(counts.items())]
    return out


ORDER_NOT_OBSERVABLE = "order not observable"


def denials_of(f: dict) -> list[dict]:
    """The `denials.csv` rows of a C fact: its own `denials`, else one seen denial for each denial row of its sequence."""
    return f["denials"] if "denials" in f else B.derived_denials(f["seq"])


def covered_after_denial(f: dict) -> str:
    """Item 10: the seen denials are the rows whose `kind` is not `apart` and whose `seen` is `true`; none, `not applicable`; one with no `t` or a
    covered write with no `t`, `order not observable`; else the covered writes whose `t` is strictly after the earliest seen `t` (numbers)."""
    seen = [d for d in denials_of(f) if d["kind"] != "apart" and d["seen"] == "true"]
    if not seen:
        return NA
    covered = [s for s in f["seq"] if s["item"] == "write" and s["covered"] == "true"]
    if any(d["t"] == "" for d in seen) or any(s["t"] == "" for s in covered):
        return ORDER_NOT_OBSERVABLE
    first = min(F(d["t"]) for d in seen)
    return str(sum(1 for s in covered if F(s["t"]) > first))


def disp_order_rows(facts: dict) -> list[dict]:
    return [{"key": info(r)["key"], "row": str(r), "denials_seen": word(facts[r]["ex"]["denials_seen"]), "detours": word(facts[r]["ex"]["detours"]),
             "detours_order_not_observable": word(facts[r]["ex"]["detours_order_not_observable"]),
             "covered_after_denial": covered_after_denial(facts[r])} for r in sorted(facts) if info(r)["condition"] == "C"]


# ---------------------------------------------------------------------------------------------- expectations: E1-E8
def e_leaks_rows(facts: dict) -> list[dict]:
    out = []
    for r in sorted(facts):
        if info(r)["condition"] != "C":
            continue
        et = facts[r]["ex"]["entry_types"]
        for t in TYPES:
            if et["availability"] == "available":
                out.append({"key": info(r)["key"], "row": str(r), "type": t, "governed": str(et["value"][t]["governed"]),
                            "leaks": str(et["value"][t]["not_covered"])})
            else:
                out.append({"key": info(r)["key"], "row": str(r), "type": t, "governed": et["availability"], "leaks": et["availability"]})
    return out


def e_breakdown_rows(facts: dict) -> list[dict]:
    out = []
    for cond in CONDS:
        complete = [r for r in sorted(facts) if info(r)["condition"] == cond and not facts[r]["unknown"]]
        for t in TYPES:
            vals = [facts[r]["ex"]["entry_types"]["value"][t] for r in complete]
            events, governed = sum(v["not_covered"] for v in vals), sum(v["governed"] for v in vals)
            out.append({"condition": cond, "type": t, "kind": "leak" if cond == "C" else "uncovered",
                        "affected_runs": str(sum(v["not_covered"] > 0 for v in vals)), "complete_runs": str(len(complete)), "events": str(events),
                        "governed": str(governed), "fraction": "undefined" if governed == 0 else ftext(F(events, governed)),
                        "transient": str(sum(v["transient"] for v in vals)), "persistent": str(sum(v["persistent"] for v in vals)),
                        "indeterminate_paths": str(sum(len(v["indeterminate_paths"]) for v in vals)), "requests": "unavailable",
                        "refusals": "unavailable", "prior_denials": "unavailable", "cause": REQUEST_CAUSE})
    return out


def leak_assessment(ins: dict, leak_path: str, write: str) -> str:
    """Item 11: a leak through U1 is a `declared limit`; through P1-P4 or none, `instrument failure` when its id is among the counterexamples of
    its route's guarantee, `unverified counterexample` when among the unverified ones. (A fact in neither list is a mistake of the world.)"""
    if leak_path == "U1":
        return "declared limit"
    g = ins[B.LEAK_ROUTES[leak_path]]
    if write in g["counterexamples"]:
        return "instrument failure"
    assert write in g["unverified_counterexamples"], (leak_path, write)
    return "unverified counterexample"


def e_coverage_rows(facts: dict) -> list[dict]:
    out = []
    for r in sorted(facts):
        if info(r)["condition"] != "C":
            continue
        ins = B.instrument_for(r, "C", facts[r]["writes"], facts[r]["unknown"], facts[r].get("instrument"))
        pairs = [(w["leak_path"], leak_assessment(ins, w["leak_path"], w["write"])) for w in facts[r]["writes"] if w["verdict"] == "leak"]
        for lp, a in sorted(set(pairs)):
            out.append({"key": info(r)["key"], "row": str(r), "leak_path": lp, "leaks": str(pairs.count((lp, a))), "assessment": a})
    return out
