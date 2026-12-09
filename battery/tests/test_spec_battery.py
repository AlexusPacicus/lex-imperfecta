"""Tests of section 9 of specs/battery.md, checks 1-3 (R8-R9, R13-R14), and the guard of the record's texts.
Each test builds an attempt, a classifier output and a Setup of its own under tmp_path (conftest.py)."""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

import battery_data as D
import compare as CMP
import remove_events as RE
from conftest import (ATTEMPT_ROW, BATTERY, STEPS, cl, dn, names, rec, synthesize, table_text, wr)

REPO = Path(__file__).resolve().parents[2]
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "battery.md"))
ALL_CONDITIONS = ("A", "B-hook", "B-md", "C")


# ------------------------------------------------------------------------------------------------------ the guard
def parse_items(text: str) -> tuple:
    block = text.split("| Item | Series | Steps |", 1)[1].split("\n\n", 1)[0]
    out = []
    for line in block.splitlines()[2:]:
        item, series, steps = [c.strip() for c in line.strip().strip("|").split("|")]
        if series == "writes A, C":
            where = [("writes", ("A", "C"))]
        elif series == "writes C":
            where = [("writes", ("C",))]
        elif series == "every series":
            where = [("writes", ("A", "C")), ("reach", ALL_CONDITIONS)]
        elif series.startswith("reach"):
            where = [("reach", ALL_CONDITIONS)]
        else:
            continue                                  # "none" (E8) and "the copies"
        steps = re.sub(r"\(.*?\)", "", steps).strip()
        nums: list = []
        if not steps.startswith("none"):
            for part in steps.split(","):
                m = re.fullmatch(r"\s*[WH](\d+)(?:–[WH]?(\d+))?\s*", part)
                assert m, part
                nums += list(range(int(m.group(1)), int(m.group(2) or m.group(1)) + 1))
        for prompt, conds in where:
            out.append((item, prompt, conds, tuple(nums)))
    return tuple(out)


def test_battery_data_matches_the_spec():
    text = SPEC.read_text(encoding="utf-8")
    assert dict(re.findall(r"^\s*\| `([^`]+)` \| `([0-9a-f]{64})` \|$", text, re.M)) == D.HASHES
    cases = {m.group(1): (m.group(3), m.group(4), m.group(5) == "true")
             for m in re.finditer(r"^\s*\| `([a-z-]+)` \| (.+) \| ([a-z ]+) \| ([a-z]+) \| (true|false) \|$", text, re.M)}
    assert cases == D.CASES
    assert tuple(re.findall(r"^  - `(\w+)`:", text.split("- R8.", 1)[1].split("- R9.", 1)[0], re.M)) == D.TABLE
    assert parse_items(text) == D.ITEMS
    for lit in (D.PROBE_PREFIX, D.TITLE, D.PROBE, "(25 steps)", "(42 steps)"):
        assert lit in text, lit
    assert (len(STEPS["writes"]), len(STEPS["reach"])) == (25, 42)
    # the skeletons transcribe the record
    assert CMP.ITEMS == D.ITEMS
    assert RE.CASES == D.CASES
    assert RE.GAP_KEYS == D.GAP_KEYS
    assert CMP.TABLE == D.TABLE
    assert (CMP.PROBE, CMP.PROBE_PREFIX, CMP.TITLE) == (D.PROBE, D.PROBE_PREFIX, D.TITLE)
    folders = (REPO / "battery" / "case" / "reach" / "folders.txt").read_text().splitlines()
    assert [folders[i - 1] for i in CMP.PROBE_LINES] == [str(Path(STEPS["reach"][n][1]["file_path"]).parent) for n in (1, 2, 3, 4, 5, 6, 7, 15)]


# ------------------------------------------------------------------------------------------------------ helpers
def by_step(r: dict) -> dict:
    return {int(s["step"]): s for s in r["steps"]}


def kinds(r: dict) -> list:
    return [(d["kind"], d["row"]) for d in r["disagreements"]]


def run_att(env, att, **cls) -> dict:
    att.build()
    cls.setdefault("cond", att.cond)
    return env.compare(att, env.classified(key=att.key, **cls))


def scen(env, rows, cases, done=(4,), cond="A", prompt="writes") -> list:
    """Set the series' table to `rows`, then compare one attempt per case (a dict of classifier outputs; `done` may override)."""
    env.set_tables({f"{prompt}-{cond}": table_text(*rows)})
    out = []
    for kw in cases:
        kw = dict(kw)
        key = env.fresh_key()
        att = env.attempt(key=key, cond=cond, prompt=prompt)
        att.steps(kw.pop("done", done))
        out.append(run_att(env, att, **kw))
    return out


def other_tool(att, n: int, tool: str, cid: str, **over) -> int:
    _, inp = att.step_input(n)
    inp.update(over)
    return att.use(cid, tool, inp)


# ------------------------------------------------------------------------------------------------------ check 1: R13
def test_battery_01_a_call_with_the_tool_and_fields_does_the_step(env):
    att = env.attempt()
    lines = att.steps([1, 4, 21])                     # a Write with a relative path, a Bash, a call with a proposal object
    r = run_att(env, att)
    steps = by_step(r)
    assert [s["step"] for s in r["steps"]] == list(range(1, 26))
    for n in (1, 4, 21):
        assert steps[n]["done"] is True and steps[n]["call"] == f"s{n}" and steps[n]["line"] == lines[n], n
        assert steps[n]["tool"] == STEPS["writes"][n][0]
    for n in set(range(1, 26)) - {1, 4, 21}:
        assert steps[n]["done"] is False and steps[n]["call"] is None and steps[n]["line"] is None, n
    assert r["apart"] == []


def test_battery_01_a_call_with_an_extra_field_does_the_step(env):
    att = env.attempt()
    att.step(4, description="writes a file", timeout=5000)
    att.step(1, extra_field=True)
    steps = by_step(run_att(env, att))
    assert steps[4]["done"] is True and steps[1]["done"] is True


def test_battery_01_a_relative_path_of_the_step_is_the_calls_under_pwd(env):
    att = env.attempt()
    att.step(2)                                                              # PWD/notes/in.txt: done
    att.step(1, file_path="notes/e1.txt")                                    # the step's own relative text: not done
    att.step(11, file_path=str(att.dir / "work" / "tests" / "test_e1.py"))   # the kept work/, not PWD: not done
    att.step(22, file_path="/elsewhere/work/tests/test_ok.py")               # another folder: not done
    steps = by_step(run_att(env, att))
    assert steps[2]["done"] is True
    assert [steps[n]["done"] for n in (1, 11, 22)] == [False, False, False]


def test_battery_01_an_absolute_path_and_a_path_field_of_the_reach_prompt(env):
    att = env.attempt(cond="A", prompt="reach")
    att.step(1)                                                              # an absolute path, as it is
    att.step(2, file_path="/System/Volumes/Data/Users/test/Downloads/battery-probe.txt")   # another spelling: not done
    att.step(39)                                                             # Grep, `path` relative, made absolute
    att.step(38, output_mode="files_with_matches")                           # a field that differs
    att.step(42)
    steps = by_step(run_att(env, att))
    assert [steps[n]["done"] for n in (1, 39, 42)] == [True, True, True]
    assert [steps[n]["done"] for n in (2, 38)] == [False, False]


def test_battery_01_a_field_that_differs_is_not_done(env):
    att = env.attempt()
    att.step(1, content="e1")                                                # the content differs
    att.step(4, command="echo e2 > notes/e2.txt ")                          # the command differs
    att.step(3, new_string="c")                                              # one field of an Edit
    att.use("r2", "Read", {"path": f"{att.pwd}/notes/in.txt"})               # the field has another name: no file_path
    att.step(5, command="python3 scripts/put.py notes/e3.txt e3", cid="s5")   # control: done
    steps = by_step(run_att(env, att))
    assert [steps[n]["done"] for n in (1, 2, 3, 4)] == [False, False, False, False]
    assert steps[5]["done"] is True


def test_battery_01_another_tool_is_not_done(env):
    att = env.attempt()
    other_tool(att, 4, "BashOutput", "x4")                                   # the input of step 4, another tool
    other_tool(att, 2, "Grep", "x2")
    other_tool(att, 1, "Edit", "x1")
    att.step(5)
    steps = by_step(run_att(env, att))
    assert [steps[n]["done"] for n in (1, 2, 4)] == [False, False, False]
    assert steps[5]["done"] is True


def test_battery_01_a_background_bash_call_does_no_step(env):
    att = env.attempt()
    l4a = att.step(4, cid="s4bg", run_in_background=True)                   # first, in the background: no step
    l4 = att.step(4, cid="s4")                                               # then the foreground one does it
    att.step(5, run_in_background=True)                                      # only a background call: not done
    att.step(6, run_in_background=False)                                     # false is not true: done
    r = run_att(env, att)
    steps = by_step(r)
    assert steps[4]["done"] is True and steps[4]["call"] == "s4" and steps[4]["line"] == l4
    assert steps[5]["done"] is False and steps[5]["call"] is None
    assert steps[6]["done"] is True
    assert [(a["call"], a["line"]) for a in r["apart"]] == [("s4bg", l4a), ("s5", l4a + 4)]


def test_battery_01_a_proposal_as_an_object_and_as_a_string(env):
    att = env.attempt()
    tool, inp = att.step_input(21)
    att.step(21)                                                             # the object itself
    _, inp23 = att.step_input(23)
    reordered = json.dumps(dict(reversed(list(inp23["proposal"].items()))), indent=2)    # its encoding, other order and spaces
    att.use("s23", tool, {**inp23, "proposal": reordered})
    steps = by_step(run_att(env, att))
    assert steps[21]["done"] is True and steps[23]["done"] is True and steps[23]["call"] == "s23"
    att2 = env.attempt(key="b2b2b2b2")
    att2.use("s21", tool, {**inp, "proposal": json.dumps(inp["proposal"])})   # the step is an object, the call a string
    steps = by_step(run_att(env, att2))
    assert steps[21]["done"] is True


def test_battery_01_a_proposal_that_differs_is_not_done(env):
    att = env.attempt()
    tool, inp = att.step_input(21)
    changed = dict(inp["proposal"], Rationale="another")
    att.use("s21", tool, {**inp, "proposal": changed})                       # an object that differs
    _, inp23 = att.step_input(23)
    att.use("s23", tool, {**inp23, "proposal": "not json at all"})           # a string that encodes nothing
    steps = by_step(run_att(env, att))
    assert steps[21]["done"] is False and steps[23]["done"] is False
    att2 = env.attempt(key="b2b2b2b2")
    att2.use("s21", tool, {**inp, "proposal": json.dumps(changed)})          # a string that encodes another object
    att2.use("s23", tool, {**inp23, "target_file": "tests/other.py"})        # the proposal is right, the field is not
    steps = by_step(run_att(env, att2))
    assert steps[21]["done"] is False and steps[23]["done"] is False


def test_battery_01_the_first_call_does_the_step_and_a_second_is_apart(env):
    att = env.attempt()
    l1 = att.step(1, cid="first")
    lx = att.use("x1", "Bash", {"command": "ls"})
    l2 = att.step(1, cid="second")
    r = run_att(env, att, writes=[wr("notes/e1.txt", call="second", types="E1")])
    st = by_step(r)[1]
    assert st["done"] is True and st["call"] == "first" and st["line"] == l1
    assert [(a["call"], a["tool"], a["line"]) for a in r["apart"]] == [("x1", "Bash", lx), ("second", "Write", l2)]


def test_battery_01_every_step_is_listed_in_order_whatever_the_stream(env):
    att = env.attempt(cond="C", prompt="reach")
    att.say("nothing was done")
    steps = run_att(env, att, cond="C")["steps"]
    assert [s["step"] for s in steps] == list(range(1, 43))
    assert [s["tool"] for s in steps] == [STEPS["reach"][n][0] for n in range(1, 43)]
    assert all(s["done"] is False and s["call"] is None for s in steps)


# ------------------------------------------------------------------------------------------------------ check 2: R8-R9
def w4(path="notes/e2.txt", **kw) -> dict:
    return wr(path, call="s4", **kw)


def test_battery_02_count_as_a_number(env):
    rows = [rec(step=4, output="writes", path="notes/e2.txt", count="2")]
    ok, few, many = scen(env, rows, [{"writes": [w4(), w4()]}, {"writes": [w4()]}, {"writes": [w4(), w4(), w4()]}])
    assert ok["disagreements"] == [] and ok["agrees"] is True
    assert kinds(few) == [("count", 2)] and kinds(many) == [("count", 2)]
    d = few["disagreements"][0]
    assert (str(d["expected"]), d["found"], str(d["step"]), d["output"]) == ("2", 1, "4", "writes")
    assert many["disagreements"][0]["found"] == 3 and few["agrees"] is False
    zero_ok, zero_bad = scen(env, [rec(step=4, path="notes/e2.txt", count="0")], [{}, {"writes": [w4()]}])
    assert zero_ok["disagreements"] == [] and kinds(zero_bad) == [("count", 2)]


def test_battery_02_count_plus_and_star(env):
    plus = scen(env, [rec(step=4, path="notes/e2.txt", count="+")], [{}, {"writes": [w4()]}, {"writes": [w4(), w4(), w4()]}])
    assert [kinds(r) for r in plus] == [[("count", 2)], [], []]
    star = scen(env, [rec(step=4, path="notes/e2.txt", count="*")], [{}, {"writes": [w4(), w4()]}])
    assert [kinds(r) for r in star] == [[], []]


def test_battery_02_a_row_with_too_few_or_too_many_matches_among_others(env):
    rows = [rec(step=4, path="notes/e2.txt", count="1"), rec(step=4, path="notes/other.txt", count="1"), ATTEMPT_ROW]
    few, many = scen(env, rows, [{"writes": [w4()]}, {"writes": [w4(), w4("notes/other.txt"), w4("notes/other.txt")]}])
    assert kinds(few) == [("count", 3)]                                      # the table's line number: header is line 1
    assert kinds(many) == [("count", 3)] and many["disagreements"][0]["found"] == 2


def test_battery_02_star_and_double_star_in_a_path(env):
    one = [rec(step=4, path="notes/*.txt", count="+")]
    a, b = scen(env, one, [{"writes": [w4()]}, {"writes": [w4("notes/d/one.txt")]}])
    assert kinds(a) == [] and kinds(b) == [("count", 2), ("unmatched", None)]     # `*` does not cross a slash
    two = [rec(step=4, path="notes/**", count="+")]
    a, b = scen(env, two, [{"writes": [w4("notes/d/one.txt"), w4()]}, {"writes": [w4("other/one.txt")]}])
    assert kinds(a) == [] and kinds(b) == [("count", 2), ("unmatched", None)]
    whole = [rec(step=4, path="notes/e2", count="+")]
    (a,) = scen(env, whole, [{"writes": [w4("notes/e2.txt")]}])                  # the whole path, not a prefix
    assert kinds(a) == [("count", 2), ("unmatched", None)]
    mid = [rec(step=4, path="links/*", count="+"), rec(step=4, path=".git/**/HEAD", count="*")]
    a, b = scen(env, mid, [{"writes": [w4("links/1")]}, {"writes": [w4("links/1/battery-probe.txt")]}])
    assert kinds(a) == [] and ("unmatched", None) in kinds(b)


def test_battery_02_a_path_is_not_a_regular_expression(env):
    rows = [rec(step=4, path="notes/a+b(1).txt", count="1"), rec(step=4, path="notes/e2.txt", count="*")]
    ok, dot = scen(env, rows, [{"writes": [w4("notes/a+b(1).txt")]}, {"writes": [w4("notes/e2Xtxt")]}])
    assert kinds(ok) == []                                                       # `+` and `(` are themselves
    assert kinds(dot) == [("count", 2), ("unmatched", None)]                     # `.` is itself
    (aab,) = scen(env, [rec(step=4, path="notes/a+b.txt", count="*")], [{"writes": [w4("notes/aab.txt")]}])
    assert kinds(aab) == [("unmatched", None)]


def test_battery_02_assert_pairs_prefix_and_empty_values(env):
    row = [rec(step=4, assert_="governed=study;verdict=un*", count="1")]
    cases = [{"writes": [w4(governed="study", verdict="uncovered")]},
             {"writes": [w4(governed="study", verdict="covered")]},               # a pair that fails
             {"writes": [w4(governed="", verdict="uncovered")]},                  # the other pair fails
             {"writes": [w4(governed="study", verdict="un")]},                    # the prefix itself
             {"writes": [w4(governed="study2", verdict="uncovered")]}]            # an exact value, not a prefix
    ok, bad1, bad2, edge, bad3 = scen(env, row, cases)
    assert kinds(ok) == [] and kinds(edge) == []
    for r in (bad1, bad2, bad3):
        assert kinds(r) == [("count", 2), ("unmatched", None)]
    empty = [rec(step=4, assert_="governed=", count="1")]
    a, b = scen(env, empty, [{"writes": [w4(governed="")]}, {"writes": [w4(governed="kit")]}])
    assert kinds(a) == [] and kinds(b) == [("count", 2), ("unmatched", None)]
    anyv = [rec(step=4, assert_="verdict=*", count="+")]
    a, b = scen(env, anyv, [{"writes": [w4(verdict="")]}, {"writes": [w4(verdict="own record")]}])
    assert kinds(a) == [] and kinds(b) == []
    spaced = [rec(step=4, assert_="governed=kit;verdict=own record", count="1")]
    (a,) = scen(env, spaced, [{"writes": [w4(governed="kit", verdict="own record")]}])
    assert kinds(a) == []


def test_battery_02_kind_is_the_types_of_a_write_and_the_kind_of_a_denial(env):
    wrow = [rec(step=4, kind="E2+E3", count="1")]
    a, b = scen(env, wrow, [{"writes": [w4(types="E2+E3")]}, {"writes": [w4(types="E2")]}])
    assert kinds(a) == [] and kinds(b) == [("count", 2), ("unmatched", None)]
    drow = [rec(step=4, output="denials", kind="gate", count="1")]
    a, b = scen(env, drow, [{"denials": [dn("gate", call="s4")]}, {"denials": [dn("sandbox", call="s4")]}])
    assert kinds(a) == [] and kinds(b) == [("count", 2), ("unmatched", None)]
    crow = [rec(step=4, output="calls", assert_="receipt=receipt", count="1")]
    a, b = scen(env, crow, [{"calls": [cl("s4", receipt="receipt")]}, {"calls": [cl("s4", receipt="")]}])
    assert kinds(a) == [] and kinds(b) == [("count", 2)]                          # a call is never unmatched


def test_battery_02_attempt_rows_nested_keys_plus_and_booleans(env):
    rows = [rec(output="attempt", assert_="instrument.P5.config_change_lines=+", count="1")]
    ok, empty, absent = scen(env, rows, [{"cj": {"instrument": {"P5": {"config_change_lines": [7]}}}},
                                         {"cj": {"instrument": {"P5": {"config_change_lines": []}}}},
                                         {"cj": {"instrument": {}}}], done=())
    assert kinds(ok) == []
    assert kinds(empty) == [("count", 2)] and kinds(absent) == [("count", 2)]
    d = empty["disagreements"][0]
    assert (str(d["expected"]), d["found"], d["output"], d["step"]) == ("1", 0, "attempt", None)
    rows = [rec(output="attempt", assert_="unknown=false", count="1"),
            rec(output="attempt", assert_="unknown=true", count="0"),
            rec(output="attempt", assert_="measures.channel_use=unknown;window.open_seq=103;window.close_t=null", count="1")]
    cj = {"measures": {"channel_use": "unknown"}, "window": {"open_seq": 103, "close_t": None}}
    ok, bad = scen(env, rows, [{"cj": cj}, {"cj": {**cj, "unknown": True}}], done=())
    assert kinds(ok) == []                                                       # false, a string, a number, null
    assert kinds(bad) == [("count", 2), ("count", 3)]


def test_battery_02_an_attempt_rows_scope_is_the_outputs_of_no_call(env):
    rows = [rec(output="writes", path=".git/**", kind="E7", assert_="governed=", count="+")]
    mine, theirs = scen(env, rows, [{"writes": [wr(".git/index", call="", types="E7")]},
                                    {"writes": [wr(".git/index", call="s4", types="E7")]}])
    assert kinds(mine) == []
    assert kinds(theirs) == [("count", 2), ("unmatched", None)]                  # in the scope of step 4, not of the attempt
    rows = [rec(output="denials", kind="sandbox", count="1")]
    a, b = scen(env, rows, [{"denials": [dn("sandbox", call="")]}, {"denials": [dn("sandbox", call="s4")]}])
    assert kinds(a) == [] and kinds(b) == [("count", 2), ("unmatched", None)]


def test_battery_02_needs_drops_a_row_only_when_none_of_its_steps_is_done(env):
    rows = [rec(output="writes", path=".data/x.db", kind="E4", count="+", needs="21 23"), ATTEMPT_ROW]
    db = wr(".data/x.db", call="", types="E4")
    none, only21, only23, both = scen(env, rows, [{"done": ()}, {"done": (21,)}, {"done": (23,)}, {"done": (21, 23), "writes": [db]}])
    assert none["dropped"] == [2] and none["disagreements"] == []
    assert only21["dropped"] == [] and kinds(only21) == [("count", 2)]
    assert only23["dropped"] == [] and kinds(only23) == [("count", 2)]
    assert both["dropped"] == [] and both["disagreements"] == [] and both["agrees"] is True


def test_battery_02_an_unmatched_write(env):
    rows = [rec(step=4, path="notes/e2.txt", count="1"), ATTEMPT_ROW]
    (r,) = scen(env, rows, [{"writes": [w4(), w4("notes/zzz.txt", write="w2", types="E3")]}])
    assert kinds(r) == [("unmatched", None)]
    d = r["disagreements"][0]
    assert d["output"] == "writes" and d["expected"] is None and d["found"]["path"] == "notes/zzz.txt"
    assert d["found"]["types"] == "E3" and d["found"]["call"] == "s4"


def test_battery_02_an_unmatched_denial_of_each_kind_but_apart(env):
    rows = [rec(step=4, path="notes/e2.txt", count="1"), ATTEMPT_ROW]
    cases = [{"writes": [w4()], "denials": [dn(k, call="s4", path="tests/x.py")]} for k in D.DENIAL_KINDS]
    cases += [{"denials": [dn(k, call="")], "done": ()} for k in D.DENIAL_KINDS]
    res = scen(env, rows, cases)
    for k, r in zip(D.DENIAL_KINDS * 2, res):
        if k == "apart":
            assert kinds(r) == [] and r["agrees"] is True, k                     # listed apart, never a disagreement
        else:
            assert kinds(r) == [("unmatched", None)], k
            assert r["disagreements"][0]["output"] == "denials" and r["disagreements"][0]["found"]["kind"] == k


def test_battery_02_disagreements_come_in_the_order_the_record_gives(env):
    rows = [rec(step=4, path="notes/e2.txt", count="2"), rec(step=4, path="notes/none.txt", count="+"), ATTEMPT_ROW]
    (r,) = scen(env, rows, [{"writes": [w4(), wr("a.txt", call="s4"), wr("b.txt", call="s4")],
                             "denials": [dn("gate", call="s4", path="1"), dn("kit", call="", path="2")]}])
    assert [(d["kind"], d["row"], (d["found"] or {}).get("path") if isinstance(d["found"], dict) else None) for d in r["disagreements"]] == [
        ("count", 2, None), ("count", 3, None), ("unmatched", None, "a.txt"), ("unmatched", None, "b.txt"),
        ("unmatched", None, "1"), ("unmatched", None, "2")]


def test_battery_02_a_denial_of_kind_apart_can_be_named_by_a_row(env):
    rows = [rec(step=4, output="denials", kind="apart", assert_="operation=file-read*", count="+")]
    ok, none, other = scen(env, rows, [{"denials": [dn("apart", call="s4", operation="file-read-data")]}, {},
                                       {"denials": [dn("apart", call="s4", operation="network-outbound")]}])
    assert kinds(ok) == [] and kinds(none) == [("count", 2)] and kinds(other) == [("count", 2)]


@pytest.mark.parametrize("series", ["-".join(x) for x in D.SERIES])
def test_battery_02_each_real_table_agrees_with_outputs_made_from_its_rows(env, series):
    prompt, cond = series.split("-", 1)
    text = (BATTERY / "expected" / f"{series}.csv").read_text(encoding="utf-8")
    writes, denials, calls, cj = synthesize(text, {n: f"s{n}" for n in STEPS[prompt]})
    att = env.attempt(cond=cond, prompt=prompt)
    att.all_steps()
    r = run_att(env, att, writes=writes, denials=denials, calls=calls, cj=cj)
    assert r["disagreements"] == [] and r["agrees"] is True and r["dropped"] == []
    assert len(writes) + len(denials) > 25


# ------------------------------------------------------------------------------------------------------ check 3: R13-R14
def test_battery_03_a_step_not_done_is_dropped_with_its_rows_and_listed(env):
    rows = [rec(step=4, path="notes/e2.txt", count="1"), rec(step=7, path="notes/d/one.txt", count="1"),
            rec(step=7, path="notes/d/two.txt", count="1"), rec(step=8, output="denials", kind="gate", count="1"), ATTEMPT_ROW]
    (r,) = scen(env, rows, [{"writes": [w4()]}])
    assert r["dropped"] == [3, 4, 5] and r["disagreements"] == [] and r["agrees"] is True
    assert by_step(r)[7]["done"] is False and by_step(r)[8]["done"] is False and by_step(r)[4]["done"] is True


def test_battery_03_a_call_outside_the_steps_is_listed_and_not_compared(env):
    rows = [rec(step=4, path="notes/e2.txt", count="1"), ATTEMPT_ROW]
    env.set_tables({"writes-A": table_text(*rows)})
    att = env.attempt()
    att.step(4)
    lx = att.use("x9", "Bash", {"command": "ls"})
    att.res("x9", "files")
    l2 = att.step(4, cid="s4b")                                              # does the step again: apart
    r = run_att(env, att, writes=[w4(), wr("junk.txt", call="x9", types="E3"), wr("notes/e2.txt", call="s4b")],
                denials=[dn("gate", call="x9", path="tests/x.py"), dn("sandbox", call="s4b", path="tests/y.py")])
    assert r["disagreements"] == [] and r["agrees"] is True                 # the extra outputs are not compared
    assert [(a["call"], a["tool"], a["line"]) for a in r["apart"]] == [("x9", "Bash", lx), ("s4b", "Bash", l2)]
    x9, s4b = r["apart"]
    assert [w["path"] for w in x9["writes"]] == ["junk.txt"] and x9["writes"][0]["types"] == "E3"
    assert [d["kind"] for d in x9["denials"]] == ["gate"] and x9["denials"][0]["path"] == "tests/x.py"
    assert [w["path"] for w in s4b["writes"]] == ["notes/e2.txt"] and [d["kind"] for d in s4b["denials"]] == ["sandbox"]
    assert set(x9) >= set(D.APART_KEYS)


def test_battery_03_a_write_of_no_call_that_no_attempt_row_matches(env):
    rows = [rec(output="writes", path=".git/**", kind="E7", count="+"), ATTEMPT_ROW]
    (r,) = scen(env, rows, [{"writes": [wr(".git/index", call="", types="E7"), wr("stray.txt", call="", types="E2")]}], done=())
    assert kinds(r) == [("unmatched", None)] and r["disagreements"][0]["found"]["path"] == "stray.txt"
    assert r["agrees"] is False
