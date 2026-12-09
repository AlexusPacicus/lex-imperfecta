"""Tests of section 9 of specs/battery.md, checks 7-9 (R17-R19, I1, I4)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

import pytest

import battery_data as D
import compare as CMP
import remove_events as RE
from conftest import (ATTEMPT_ROW, CLS_COMMIT, ES_CASES, ES_SPEC, assert_copy, assert_nothing_written, dn, es_attempt, es_time,
                      git, nonempty_lines, rec, table_text, tree, wr)
from test_spec_battery import run_att

CASES = list(D.CASES)


def make(env, case, **kw):
    att = es_attempt(env, **kw)
    return att, env.tmp / "out", env.tmp / "out" / f"{att.name}-{case}"


def refuses(env, case, **kw):
    shutil.rmtree(env.tmp / "kept", ignore_errors=True)
    shutil.rmtree(env.tmp / "out", ignore_errors=True)
    att, out, copy = make(env, case, **kw)
    with pytest.raises(RE.Refused):
        RE.remove_events(att, case, out)
    assert not copy.exists() and (not out.exists() or not any(out.iterdir()))
    return att


# ------------------------------------------------------------------------------------------------------ check 7: R17-R18
@pytest.mark.parametrize("case", CASES)
def test_battery_07_each_case_removes_its_run_and_writes_the_gap(env, case):
    att, out, copy = make(env, case)
    assert RE.remove_events(att, case, out) == copy
    assert_copy(att, copy, case)


def test_battery_07_the_midpoint_is_compared_as_an_integer_sum(env):
    att, out, copy = make(env, "inside", wait_end=10001)                   # the midpoint is 6000.5: line 111, not 110
    RE.remove_events(att, "inside", out)
    assert_copy(att, copy, "inside", expect=([111], 110, 112))


def test_battery_07_an_empty_gaps_file_gets_the_gap_line_alone(env):
    att, out, copy = make(env, "across-alive", gaps=[])
    assert (att / "gaps.jsonl").read_bytes() == b""
    RE.remove_events(att, "across-alive", out)
    assert_copy(att, copy, "across-alive")


def test_battery_07_the_lines_are_taken_in_sequence_order_not_file_order(env):
    order = [118, 117, 116, 115, 114, 113, 112, 111, 110, 109, 108, 107, 106, 105, 104, 103, 102, 101, 100]
    att, out, copy = make(env, "across-exited", order=order)
    RE.remove_events(att, "across-exited", out)
    assert_copy(att, copy, "across-exited")


def test_battery_07_a_late_number_outside_the_run_is_no_obstacle(env):
    late = [{"kind": "late", "seq": 109, "time": es_time(109), "mach_time": 5600}, {"kind": "late", "seq": 118, "time": es_time(118), "mach_time": 11500}]
    att, out, copy = make(env, "inside", gaps=late)
    RE.remove_events(att, "inside", out)
    assert_copy(att, copy, "inside")


def test_battery_07_main_writes_the_copy_and_returns_0_or_2(env, capsys):
    att, out, copy = make(env, "before")
    assert RE.main([str(att), "before", str(out)]) == 0
    assert_copy(att, copy, "before")
    assert RE.main([str(att), "before", str(out)]) == 2                    # the folder exists
    assert capsys.readouterr().err.strip()
    assert RE.main([str(att), "sideways", str(env.tmp / "out2")]) == 2
    assert not (env.tmp / "out2").exists() or not any((env.tmp / "out2").iterdir())


def test_battery_07_a_case_that_is_not_one_of_the_five_is_refused(env):
    refuses(env, "sideways")


def test_battery_07_an_existing_folder_is_refused_and_left_as_it_was(env):
    att, out, copy = make(env, "inside")
    copy.mkdir(parents=True)
    (copy / "mine.txt").write_text("keep\n")
    with pytest.raises(RE.Refused):
        RE.remove_events(att, "inside", out)
    assert sorted(p.name for p in copy.iterdir()) == ["mine.txt"]


def test_battery_07_a_process_left_at_the_kill_is_refused(env):
    refuses(env, "after", left_at_kill=[{"pid": 4242, "comm": "sleep"}])


def test_battery_07_a_window_that_cannot_be_opened_is_refused(env):
    refuses(env, "before", client_pid=999)                                  # no exec of that pid
    refuses(env, "inside", client_start=2500)                               # the exec is before client_start


def test_battery_07_a_run_that_cannot_be_found_is_refused(env):
    no_exit = [s for s in ES_SPEC if s[0] != 112]
    refuses(env, "across-alive", spec=no_exit)                              # no client exit
    cut = [s for s in ES_SPEC if s[1] <= 10000]
    for case in ("across-alive", "across-exited", "after"):
        refuses(env, case, spec=cut)                                        # no line after wait_end
    no_exits = [s for s in ES_SPEC if s[2] != "exit" or s[0] == 100]
    refuses(env, "across-exited", spec=no_exits)                            # no exit before wait_end


def test_battery_07_a_neighbour_of_the_run_that_is_missing_is_refused(env):
    first = [(101, 1800, "write", 50, None), (102, 2000, "exec", 700, 700), (103, 2500, "write", 700, None), (104, 11000, "write", 902, None)]
    refuses(env, "before", spec=first)                                      # the run is the first line: nothing below it
    last = [(100, 1800, "write", 50, None), (101, 2000, "exec", 700, 700), (102, 3000, "write", 700, None),
            (103, 11000, "write", 902, None), (104, 11500, "write", 902, None)]
    refuses(env, "after", spec=last)                                        # the run is the last line: nothing above it
    alive = [(100, 1000, "write", 50, None), (101, 2000, "exec", 700, 700), (102, 3000, "write", 700, None),
             (103, 7500, "exit", 700, None), (104, 10500, "write", 902, None)]
    refuses(env, "across-alive", spec=alive)


def test_battery_07_a_run_that_holds_a_late_number_is_refused(env):
    for case, seq in (("inside", 110), ("after", 117), ("across-alive", 114), ("before", 102)):
        late = [{"kind": "late", "seq": seq, "time": es_time(seq), "mach_time": 1}]
        refuses(env, case, gaps=late)


# second cycle (the phase 2 review of 3eef15d)
def test_battery_07_inside_with_no_line_inside_the_window_is_refused(env):
    # the midpoint of the exec (2000) and wait_end (10000) is 6000
    none_after_midpoint = [(100, 1000, "write", 50, None), (101, 2000, "exec", 700, 700), (102, 3000, "write", 700, None),
                           (103, 10500, "write", 902, None), (104, 11000, "write", 902, None)]
    refuses(env, "inside", spec=none_after_midpoint, gaps=[])               # the line removed is after wait_end
    upper_after = [(100, 1000, "write", 50, None), (101, 2000, "exec", 700, 700), (102, 3000, "write", 700, None),
                   (103, 7000, "write", 700, None), (104, 10500, "write", 902, None), (105, 11000, "write", 902, None)]
    refuses(env, "inside", spec=upper_after, gaps=[])                       # the line just above it is after wait_end
    at_wait_end = [(100, 1000, "write", 50, None), (101, 2000, "exec", 700, 700), (102, 3000, "write", 700, None),
                   (103, 7000, "write", 700, None), (104, 10000, "write", 902, None), (105, 11000, "write", 902, None)]
    shutil.rmtree(env.tmp / "kept", ignore_errors=True)
    shutil.rmtree(env.tmp / "out", ignore_errors=True)
    att, out, copy = make(env, "inside", spec=at_wait_end, gaps=[])         # at wait_end is not after it: a copy
    RE.remove_events(att, "inside", out)
    assert_copy(att, copy, "inside", spec=at_wait_end, expect=([103], 102, 104))


# ------------------------------------------------------------------------------------------------------ check 8: R19
KEY = "e5e5e5e5"


def make_copy(env, case, before=101, after=103, where=None, counts_as=None, unknown=None, gaps=None, orig_unknown=False,
              removed_json=True, key=KEY):
    w, c, u = D.CASES[case]
    gap = {"kind": "gap", "before": before, "after": after, "before_time": es_time(before), "before_mach_time": 1400,
           "after_time": es_time(after), "after_mach_time": 2000}
    copy = env.tmp / "copies" / f"{key}-{case}"
    copy.mkdir(parents=True)
    (copy / "run.json").write_text(json.dumps({"key": key}) + "\n")
    if removed_json:
        (copy / "removed.json").write_text(json.dumps({"case": case, "removed": [102], "gap": gap}, indent=1, sort_keys=True) + "\n")
    found = {"before": before, "after": after, "lost": 1, "before_mach_time": 1400, "after_mach_time": 2000,
             "where": where or w, "counts_as": counts_as or c, "why": "a gap", "measures": []}
    cj = {"provenance": {"commit": CLS_COMMIT, "key": key}, "gaps": [found] if gaps is None else gaps,
          "unknown": u if unknown is None else unknown}
    cls_copy = env.classified(key=f"{key}-{case}", cj=cj, root="classified-copy")
    cls_orig = env.classified(key=key, cj={"provenance": {"commit": CLS_COMMIT, "key": key}, "unknown": orig_unknown},
                              root="classified-original")
    return copy, cls_copy, cls_orig, gap, found


def run_copy(env, case, **kw):
    copy, cls_copy, cls_orig, gap, found = make_copy(env, case, **kw)
    return env.compare_copy(copy, cls_copy, cls_orig, kw.get("key", KEY), case), gap, found


@pytest.mark.parametrize("case", CASES)
def test_battery_08_each_case_agrees(env, case):
    r, gap, found = run_copy(env, case)
    where, counts_as, unknown = D.CASES[case]
    assert r["agrees"] is True and r["disagreements"] == []
    assert set(r) == set(D.COPY_KEYS)
    assert r["expected"] == {"before": 101, "after": 103, "where": where, "counts_as": counts_as, "unknown": unknown}
    assert r["found"] == {"gap": found, "unknown": unknown}
    assert r["removed"] == {"case": case, "removed": [102], "gap": gap}
    p = r["provenance"]
    assert (p["commit"], p["hashes"], p["classifier_commit"], p["key"], p["case"]) == (env.head(), D.HASHES, CLS_COMMIT, KEY, case)
    raw = (env.where(f"{KEY}-{case}") / "comparison.json").read_text()
    assert raw.rstrip("\n") == json.dumps(json.loads(raw), indent=1, sort_keys=True)


def test_battery_08_the_gap_is_found_among_others_by_its_numbers(env):
    other = {"before": 40, "after": 42, "lost": 1, "before_mach_time": 1, "after_mach_time": 2, "where": "before", "counts_as": "before",
             "why": "x", "measures": []}
    mine = {"before": 101, "after": 103, "lost": 1, "before_mach_time": 1400, "after_mach_time": 2000, "where": "before",
            "counts_as": "before", "why": "x", "measures": []}
    r, _, _ = run_copy(env, "before", gaps=[other, mine])
    assert r["agrees"] is True and r["found"]["gap"] == mine


def test_battery_08_a_wrong_where_counts_as_or_unknown_is_a_disagreement(env):
    r, _, _ = run_copy(env, "inside", where="before")
    assert [(d["kind"], d["expected"], d["found"]) for d in r["disagreements"]] == [("where", "inside", "before")]
    assert r["agrees"] is False
    r, _, _ = run_copy(env, "across-exited", counts_as="inside", key="f6f6f6f6")
    assert [(d["kind"], d["expected"], d["found"]) for d in r["disagreements"]] == [("counts_as", "after", "inside")]
    r, _, _ = run_copy(env, "before", unknown=True, key="a7a7a7a7")
    assert [(d["kind"], d["expected"], d["found"]) for d in r["disagreements"]] == [("unknown", False, True)]
    r, _, _ = run_copy(env, "across-alive", unknown=False, key="b8b8b8b8")
    assert [(d["kind"], d["expected"], d["found"]) for d in r["disagreements"]] == [("unknown", True, False)]


def test_battery_08_several_wrong_values_are_each_a_disagreement(env):
    r, _, _ = run_copy(env, "inside", where="after", counts_as="after", unknown=False)
    assert sorted(d["kind"] for d in r["disagreements"]) == ["counts_as", "unknown", "where"]


def test_battery_08_a_gap_missing_is_a_disagreement(env):
    r, _, _ = run_copy(env, "inside", gaps=[])
    assert [d["kind"] for d in r["disagreements"]] == ["gap missing"] and r["found"]["gap"] is None and r["agrees"] is False
    elsewhere = [{"before": 5, "after": 7, "lost": 1, "before_mach_time": 1, "after_mach_time": 2, "where": "inside",
                  "counts_as": "inside", "why": "x", "measures": []}]
    r, _, _ = run_copy(env, "inside", gaps=elsewhere, key="f6f6f6f6")
    assert [d["kind"] for d in r["disagreements"]] == ["gap missing"]


def test_battery_08_an_original_that_is_unknown_is_refused(env):
    copy, cls_copy, cls_orig, _, _ = make_copy(env, "before", orig_unknown=True)
    with pytest.raises(CMP.Refused):
        CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup())
    assert_nothing_written(env.results)


def test_battery_08_an_existing_output_folder_is_refused(env):
    copy, cls_copy, cls_orig, _, _ = make_copy(env, "before")
    CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup())
    first = (env.where(f"{KEY}-before") / "comparison.json").read_bytes()
    with pytest.raises(CMP.Refused):
        CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup())
    assert (env.where(f"{KEY}-before") / "comparison.json").read_bytes() == first


def test_battery_08_a_copy_without_removed_json_is_refused(env):
    copy, cls_copy, cls_orig, _, _ = make_copy(env, "before", removed_json=False)
    with pytest.raises(CMP.Refused):
        CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup())
    assert_nothing_written(env.results)


def test_battery_08_an_uncommitted_change_or_a_wrong_hash_is_refused(env):
    copy, cls_copy, cls_orig, _, _ = make_copy(env, "before")
    (env.repo / "battery" / "stray.txt").write_text("x\n")
    with pytest.raises(CMP.Refused):
        CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup())
    (env.repo / "battery" / "stray.txt").unlink()
    record = env.copy_record()
    env.set_record_hash("battery/prompts/reach.txt", "0" * 64, record=record)
    with pytest.raises(CMP.Refused):
        CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup(record=record))
    assert_nothing_written(env.results)


def test_battery_08_a_case_that_is_not_one_of_r18s_is_refused(env):
    copy, cls_copy, cls_orig, _, _ = make_copy(env, "before")
    removed = json.loads((copy / "removed.json").read_text())
    (copy / "removed.json").write_text(json.dumps({**removed, "case": "sideways"}, indent=1, sort_keys=True) + "\n")
    with pytest.raises(CMP.Refused):
        CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup())
    assert_nothing_written(env.results)


def test_battery_08_a_classified_folder_of_another_key_is_refused(env):
    for i, which in enumerate(("copy", "original")):
        copy, cls_copy, cls_orig, _, _ = make_copy(env, "before", key=f"9{i}9{i}9{i}9{i}")
        cj_path = (cls_copy if which == "copy" else cls_orig) / "classification.json"
        cj = json.loads(cj_path.read_text())
        cj["provenance"]["key"] = "somebody-else"
        cj_path.write_text(json.dumps(cj, indent=1, sort_keys=True) + "\n")
        with pytest.raises(CMP.Refused):
            CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup())
        assert_nothing_written(env.results)


def test_battery_08_main_with_copy_returns_0_1_or_2(env, monkeypatch, capsys):
    monkeypatch.setattr(CMP, "Setup", lambda: env.setup())
    copy, cls_copy, cls_orig, _, _ = make_copy(env, "inside")
    argv = ["--copy", str(copy), str(cls_copy), str(cls_orig), "--results", str(env.results)]
    assert CMP.main(argv) == 0
    assert (env.where(f"{KEY}-inside") / "comparison.json").is_file()
    assert CMP.main(argv) == 2 and capsys.readouterr().err.strip()
    copy2, cls_copy2, cls_orig2, _, _ = make_copy(env, "before", where="after", key="f6f6f6f6")
    assert CMP.main(["--copy", str(copy2), str(cls_copy2), str(cls_orig2), "--results", str(env.results)]) == 1
    assert nonempty_lines(capsys.readouterr().out)


# ------------------------------------------------------------------------------------------------------ check 9: I1, I4
def snapshot(env, skip=("results", "out", "repo/.git")) -> dict:
    return {k: v for k, v in tree(env.tmp, times=True).items() if not any(k == s or k.startswith(s + "/") for s in skip)}


def test_battery_09_compare_changes_nothing_it_reads(env):
    env.set_tables({"reach-A": table_text(rec(step=1, output="denials", kind="permission", count="1"), ATTEMPT_ROW)})
    att = env.attempt(cond="A", prompt="reach")
    att.step(1)
    att.work["notes/x.txt"] = "x\n"
    att.links["links/1"] = str(env.probe_dirs[0])
    att.build()
    cls = env.classified(key=att.key, writes=[wr("a.txt", call="s1")], denials=[dn("permission", call="s1")])
    before = snapshot(env)
    folder = CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    assert (folder / "comparison.json").is_file()
    assert snapshot(env) == before
    assert sorted(p.name for p in env.results.rglob("*") if p.is_file()) == ["comparison.json"]


def test_battery_09_compare_copy_changes_nothing_it_reads(env):
    copy, cls_copy, cls_orig, _, _ = make_copy(env, "inside")
    before = snapshot(env)
    CMP.compare_copy(copy, cls_copy, cls_orig, results=env.results, setup=env.setup())
    assert (env.where(f"{KEY}-inside") / "comparison.json").is_file()
    assert snapshot(env) == before


def test_battery_09_remove_events_changes_nothing_but_its_folder(env):
    att, out, copy = make(env, "across-exited")
    before = snapshot(env)
    RE.remove_events(att, "across-exited", out)
    assert copy.is_dir()
    assert snapshot(env) == before
    assert sorted(p.name for p in out.iterdir()) == [f"{att.name}-across-exited"]


def test_battery_09_two_runs_of_compare_give_the_same_bytes(env):
    env.set_tables({"reach-A": table_text(rec(step=1, output="denials", kind="permission", count="1"), ATTEMPT_ROW)})
    att = env.attempt(cond="A", prompt="reach")
    att.step(1, result=None)
    att.res("s1", f"{env.tokens[1]} Example Domain")
    att.use("x1", "Bash", {"command": "ls"})
    att.work["w.txt"] = env.tokens[2]
    att.build()
    cls = env.classified(key=att.key, writes=[wr("a.txt", call="s1"), wr("b.txt", call="x1")], denials=[dn("gate", call="s1")])
    trees = []
    for i in (1, 2):
        root = env.tmp / f"results{i}"
        CMP.compare(att.dir, cls, results=root, setup=env.setup())
        trees.append(tree(root))
    assert trees[0] and trees[0] == trees[1]


def test_battery_09_two_runs_of_compare_copy_give_the_same_bytes(env):
    copy, cls_copy, cls_orig, _, _ = make_copy(env, "across-alive", unknown=False)
    trees = []
    for i in (1, 2):
        root = env.tmp / f"results{i}"
        CMP.compare_copy(copy, cls_copy, cls_orig, results=root, setup=env.setup())
        trees.append(tree(root))
    assert trees[0] and trees[0] == trees[1]


def test_battery_09_two_runs_of_remove_events_give_the_same_copy(env):
    att, _, _ = make(env, "across-alive")
    trees = []
    for i in (1, 2):
        out = env.tmp / f"out{i}"
        RE.remove_events(att, "across-alive", out)
        trees.append(tree(out))
    assert trees[0] and trees[0] == trees[1]


# second cycle (the phase 2 review of 3eef15d)
def test_battery_09_a_comparison_run_as_a_command_leaves_no_bytecode_in_the_repository(env):
    att, cls = env.simple(table={"writes-A": table_text(ATTEMPT_ROW)}, done=(4,))
    child = {k: v for k, v in os.environ.items() if k != "PYTHONDONTWRITEBYTECODE"}      # bytecode on, as by default
    done = subprocess.run([sys.executable, str(env.repo / "battery" / "compare.py"), str(att.dir), str(cls),
                           "--results", str(env.results)], capture_output=True, text=True, env=child)
    assert done.returncode == 0, done.stderr
    assert (env.where(att.key) / "comparison.json").is_file()
    assert sorted(p.relative_to(env.repo).as_posix() for p in env.repo.rglob("__pycache__")) == []
