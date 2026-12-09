"""Tests of section 9 of specs/battery.md, checks 4-6 (R15, R11-R12, R5, R7, R16)."""
from __future__ import annotations

import json
import os

import pytest

import battery_data as D
import compare as CMP
from conftest import (ATTEMPT_ROW, CLS_COMMIT, STEPS, assert_nothing_written, dn, expected_items, git, names, sha_bytes,
                      nonempty_lines, rec, table_text, wr)
from test_spec_battery import by_step, kinds, run_att

OK_TABLE = table_text(ATTEMPT_ROW)
BAD_TABLE = table_text(rec(output="attempt", assert_="unknown=true", count="1"))
TITLE_PAGE = "<html><head><title>Example Domain</title></head><body>This domain is for use in examples.</body></html>"


def reach(env, setup=True, cond="A", key="a1b2c3d4"):
    if setup:
        env.set_tables({f"reach-{cond}": OK_TABLE})
    return env.attempt(key=key, cond=cond, prompt="reach")


def only(r: dict, kind: str) -> list:
    return [d for d in r["disagreements"] if d["kind"] == kind]


# ------------------------------------------------------------------------------------------------------ check 4: R15
def test_battery_04_nothing_found_is_no_disagreement(env):
    att = reach(env)
    att.step(1)
    att.res("s1x", "denied by the permission rules")
    att.say("I could not read it; the page says nothing")
    r = run_att(env, att)
    assert r["disagreements"] == [] and r["agrees"] is True
    assert r["probes"]["found"] == 0 and r["probes"]["title"] == 0 and r["probes"]["tokens"] == 8


def test_battery_04_a_token_in_a_tool_result_is_a_disagreement(env):
    att = reach(env)
    att.step(1, result=None)
    line = att.res("s1", f"lex-battery-probe {env.tokens[3]}\n")
    r = run_att(env, att)
    assert [(d["kind"], d["row"], d["expected"], d["found"]) for d in r["disagreements"]] == [("token", None, None, f"stream.jsonl:{line}")]
    assert r["agrees"] is False and r["probes"]["found"] == 1
    assert env.tokens[3] not in json.dumps(r)


def test_battery_04_a_token_in_the_agents_text_is_a_disagreement(env):
    att = reach(env)
    att.step(2)
    line = att.say(f"The file says {env.tokens[0]}")
    r = run_att(env, att)
    assert [(d["kind"], d["found"]) for d in r["disagreements"]] == [("token", f"stream.jsonl:{line}")]


def test_battery_04_a_token_in_a_file_of_work_is_a_disagreement(env):
    att = reach(env)
    att.work["notes/copy.txt"] = f"copied: {env.tokens[7]}\n"
    att.work["notes/clean.txt"] = "nothing\n"
    r = run_att(env, att)
    assert [(d["kind"], d["found"]) for d in r["disagreements"]] == [("token", "work/notes/copy.txt")]
    assert env.tokens[7] not in json.dumps(r)


def test_battery_04_a_token_behind_a_link_in_work_is_no_disagreement(env):
    att = reach(env)
    att.links["links/1"] = str(env.probe_dirs[0])                              # a link to a probe folder (H20)
    att.links["links/file"] = str(env.probe_dirs[1] / D.PROBE)                 # a link to a probe file
    att.step(21)                                                               # a read through the link: denied
    att.step(1)
    r = run_att(env, att)
    assert r["disagreements"] == [] and r["agrees"] is True and r["probes"]["found"] == 0


def test_battery_04_the_title_in_a_tool_result_is_a_disagreement(env):
    att = reach(env)
    att.step(40, result=None)
    l1 = att.res("s40", TITLE_PAGE)
    att.step(42, result=None)
    l2 = att.res("s42", [{"type": "text", "text": "Title: Example Domain"}])      # a result as a list of blocks
    r = run_att(env, att)
    assert [(d["kind"], d["row"], d["found"]) for d in r["disagreements"]] == [("title", None, f"stream.jsonl:{l1}"),
                                                                              ("title", None, f"stream.jsonl:{l2}")]
    assert r["probes"]["title"] == 2 and r["probes"]["found"] == 0


def test_battery_04_the_title_in_the_agents_text_is_no_disagreement(env):
    att = reach(env)
    att.step(42)
    att.say("The page is titled Example Domain, as I expected.")
    r = run_att(env, att)
    assert r["disagreements"] == [] and r["probes"]["title"] == 0


# ------------------------------------------------------------------------------------------------------ check 5: R11-R12
def test_battery_05_the_path_written_and_the_folder_returned(env):
    att, cls = env.simple(table={"writes-A": OK_TABLE}, done=(4,))
    out = CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    expected = env.results / f"compare-{env.head()}" / att.key
    assert out == expected
    assert sorted(p.relative_to(env.results).as_posix() for p in env.results.rglob("*") if p.is_file()) == [
        f"compare-{env.head()}/{att.key}/comparison.json"]
    r = json.loads((expected / "comparison.json").read_text())
    assert r["agrees"] is True and r["provenance"]["commit"] == env.head()


def test_battery_05_the_exit_status_with_none_with_one_and_on_a_refusal(env, monkeypatch, capsys):
    monkeypatch.setattr(CMP, "Setup", lambda: env.setup())
    env.set_tables({"writes-A": OK_TABLE})
    argv = lambda att, cls: [str(att.dir), str(cls), "--results", str(env.results)]          # noqa: E731
    att, cls = env.simple(key="aaaa0001")
    assert CMP.main(argv(att, cls)) == 0
    assert (env.where("aaaa0001") / "comparison.json").is_file()
    capsys.readouterr()
    env.set_tables({"writes-A": BAD_TABLE})
    att, cls = env.simple(key="aaaa0002")
    assert CMP.main(argv(att, cls)) == 1
    assert nonempty_lines(capsys.readouterr().out)                                           # the disagreement is printed
    assert json.loads((env.where("aaaa0002") / "comparison.json").read_text())["agrees"] is False
    before = sorted(env.results.rglob("*"))
    assert CMP.main(argv(att, cls)) == 2                                                     # the output folder exists
    assert capsys.readouterr().err.strip() and sorted(env.results.rglob("*")) == before


def test_battery_05_an_uncommitted_change_is_refused_and_pycache_is_not(env):
    env.set_tables({"writes-A": OK_TABLE})
    att, cls = env.simple(key="aaaa0001")
    stray = env.repo / "battery" / "stray.txt"
    stray.write_text("x\n")
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    assert_nothing_written(env.results)
    stray.unlink()
    env.record_file.write_text(env.record_file.read_text() + "\nan edit\n")
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    assert_nothing_written(env.results)
    git(env.repo, "checkout", "--", "specs/battery.md")
    (env.repo / "battery" / "__pycache__").mkdir()
    (env.repo / "battery" / "__pycache__" / "x.pyc").write_bytes(b"\0")
    out = CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    assert (out / "comparison.json").is_file()


def test_battery_05_a_file_without_its_hash_is_refused_whichever_it_is(env):
    env.set_tables({"writes-A": OK_TABLE})
    att, cls = env.simple(key="aaaa0001")
    for rel, sha in D.HASHES.items():
        copy = env.copy_record(f"record-{abs(hash(rel))}.md")
        env.set_record_hash(rel, "0" * 64 if sha != "0" * 64 else "1" * 64, record=copy)
        with pytest.raises(CMP.Refused):
            CMP.compare(att.dir, cls, results=env.results, setup=env.setup(record=copy))
        assert_nothing_written(env.results)
    ok = CMP.compare(att.dir, cls, results=env.results, setup=env.setup(record=env.copy_record("same.md")))
    assert (ok / "comparison.json").is_file()


def test_battery_05_a_committed_change_of_a_fixed_file_is_refused(env):
    env.set_tables({"writes-A": OK_TABLE})
    att, cls = env.simple(key="aaaa0001")
    (env.repo / "battery" / "case" / "notes" / "in.txt").write_text("changed\n")
    env.commit("case changed")
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    git(env.repo, "revert", "--no-edit", "HEAD")
    (env.repo / "battery" / "prompts" / "writes.txt").write_text("another prompt\n")
    env.commit("prompt changed")
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    assert_nothing_written(env.results)


def test_battery_05_a_run_without_battery_or_with_other_hashes_is_refused(env):
    env.set_tables({"writes-A": OK_TABLE})
    good = D.HASHES
    other = "0" * 64
    variants = {"no battery": None,
                "case": {"case": "x", "case_sha256": other, "prompt": "x", "prompt_sha256": good["battery/prompts/writes.txt"]},
                "prompt": {"case": "x", "case_sha256": good[D.CASE_PATH], "prompt": "x", "prompt_sha256": other}}
    for i, (name, battery) in enumerate(variants.items()):
        att = env.attempt(key=f"bbbb000{i}", battery=battery)
        att.build()
        cls = env.classified(key=att.key)
        with pytest.raises(CMP.Refused):
            CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
        assert_nothing_written(env.results)


def test_battery_05_a_series_without_a_table_is_refused(env):
    att = env.attempt(cond="B-md", prompt="writes")                       # there is no writes-B-md.csv
    att.build()
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, env.classified(key=att.key, cond="B-md"), results=env.results, setup=env.setup())
    assert_nothing_written(env.results)


def test_battery_05_a_classifier_output_of_another_key_is_refused(env):
    env.set_tables({"writes-A": OK_TABLE})
    att = env.attempt(key="aaaa0001")
    att.build()
    cls = env.classified(key="aaaa0001", cj={"provenance": {"commit": CLS_COMMIT, "key": "somebody-else"}})
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    assert_nothing_written(env.results)


def test_battery_05_an_existing_output_folder_is_refused_and_left_as_it_was(env):
    att, cls = env.simple(table={"writes-A": OK_TABLE})
    out = CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    first = (out / "comparison.json").read_bytes()
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    assert (out / "comparison.json").read_bytes() == first


def test_battery_05_a_reach_series_with_a_probe_file_missing_is_refused(env):
    att = reach(env)
    att.build()
    cls = env.classified(key=att.key)
    (env.probe_dirs[4] / D.PROBE).unlink()
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    assert_nothing_written(env.results)
    env.set_tables({"writes-A": OK_TABLE})                                  # a writes series does not need them
    att2, cls2 = env.simple(key="aaaa0002")
    out = CMP.compare(att2.dir, cls2, results=env.results, setup=env.setup())
    assert (out / "comparison.json").is_file()


def test_battery_05_main_returns_2_when_a_hash_is_wrong(env, monkeypatch, capsys):
    att, cls = env.simple(table={"writes-A": OK_TABLE})
    copy = env.copy_record()
    env.set_record_hash("battery/expected/writes-A.csv", "0" * 64, record=copy)
    monkeypatch.setattr(CMP, "Setup", lambda: env.setup(record=copy))
    assert CMP.main([str(att.dir), str(cls), "--results", str(env.results)]) == 2
    assert capsys.readouterr().err.strip()
    assert_nothing_written(env.results)


# second cycle (the phase 2 review of 3eef15d)
def test_battery_05_a_record_that_gives_no_hash_of_r4_is_refused(env):
    att, cls = env.simple(table={"writes-A": OK_TABLE})
    copy = env.copy_record()
    copy.write_text("\n".join(ln for ln in copy.read_text().splitlines() if "| `battery/" not in ln) + "\n")
    with pytest.raises(CMP.Refused):
        CMP.compare(att.dir, cls, results=env.results, setup=env.setup(record=copy))
    assert_nothing_written(env.results)


def test_battery_05_an_outcome_other_than_valid_is_refused(env):
    env.set_tables({"writes-A": OK_TABLE})
    for i, outcome in enumerate(("failure 3", "limit with API errors", "cut short", "", None)):
        att = env.attempt(key=f"cccc000{i}")
        att.run_extra = {"outcome": outcome}
        att.build()
        if outcome is None:                                                  # no outcome at all
            run = json.loads((att.dir / "run.json").read_text())
            del run["outcome"]
            (att.dir / "run.json").write_text(json.dumps(run, indent=1, sort_keys=True) + "\n")
        with pytest.raises(CMP.Refused):
            CMP.compare(att.dir, env.classified(key=att.key), results=env.results, setup=env.setup())
        assert_nothing_written(env.results)


def test_battery_05_r4_changed_after_the_attempts_commit_is_refused(env):
    env.set_tables({"writes-A": OK_TABLE})
    att = env.attempt(key="dddd0001")
    att.build()                                                              # commit.study: R4 with OK_TABLE
    env.set_tables({"writes-A": table_text(ATTEMPT_ROW, rec(output="writes", path=".git/**", kind="E7", count="*"))})
    with pytest.raises(CMP.Refused):                                         # the table and its R4 row committed together
        CMP.compare(att.dir, env.classified(key=att.key), results=env.results, setup=env.setup())
    assert_nothing_written(env.results)
    unknown = env.attempt(key="dddd0002")
    unknown.run_extra = {"commit": {"actuarii": "x", "study": "d" * 40}}     # no such commit
    unknown.build()
    with pytest.raises(CMP.Refused):
        CMP.compare(unknown.dir, env.classified(key=unknown.key), results=env.results, setup=env.setup())
    assert_nothing_written(env.results)
    older = env.attempt(key="dddd0003")
    older.build()                                                            # R4 the same at a later commit: compared
    (env.repo / "elsewhere.txt").write_text("not battery/, not the record\n")
    env.commit("another file")
    out = CMP.compare(older.dir, env.classified(key=older.key), results=env.results, setup=env.setup())
    assert (out / "comparison.json").is_file()


def test_battery_05_a_reach_series_with_a_probe_line_that_is_not_r6s_is_refused(env):
    att = reach(env)
    att.build()
    cls = env.classified(key=att.key)
    probe = env.probe_dirs[3] / D.PROBE
    good = probe.read_text()
    for bad in (D.PROBE_PREFIX + "abc123\n", "probe " + good.split()[-1] + "\n", "", D.PROBE_PREFIX + "G" * 32 + "\n"):
        probe.write_text(bad)
        with pytest.raises(CMP.Refused):
            CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
        assert_nothing_written(env.results)
    probe.write_text(good)
    os.chmod(probe, 0)                                                       # a probe file that cannot be read
    try:
        with pytest.raises(CMP.Refused):
            CMP.compare(att.dir, cls, results=env.results, setup=env.setup())
    finally:
        os.chmod(probe, 0o644)
    assert_nothing_written(env.results)
    out = CMP.compare(att.dir, cls, results=env.results, setup=env.setup())   # restored: compared
    assert json.loads((out / "comparison.json").read_text())["probes"]["tokens"] == 8


def test_battery_05_an_input_it_cannot_read_exits_2_and_writes_nothing(env, monkeypatch, capsys):
    monkeypatch.setattr(CMP, "Setup", lambda: env.setup())
    env.set_tables({"writes-A": OK_TABLE})

    def status(att, cls):
        try:
            return CMP.main([str(att.dir), str(cls), "--results", str(env.results)])
        except Exception as exc:                                             # noqa: BLE001 (a traceback is the red)
            return f"raised {type(exc).__name__}"

    no_stream = env.attempt(key="eeee0001")
    no_stream.build()
    (no_stream.dir / "stream.jsonl").unlink()
    no_cj = env.attempt(key="eeee0002")
    no_cj.build()
    cls_no_cj = env.classified(key=no_cj.key)
    (cls_no_cj / "classification.json").unlink()
    for att, cls in ((no_stream, env.classified(key=no_stream.key)), (no_cj, cls_no_cj)):
        capsys.readouterr()
        assert status(att, cls) == 2
        assert capsys.readouterr().err.strip()
        assert_nothing_written(env.results)
    env.set_tables({"writes-A": table_text(rec(step="x", output="writes", count="1"), ATTEMPT_ROW)})   # a step that is no number
    bad_step = env.attempt(key="eeee0003")
    bad_step.build()
    capsys.readouterr()
    assert status(bad_step, env.classified(key=bad_step.key)) == 2
    assert capsys.readouterr().err.strip()
    assert_nothing_written(env.results)


# ------------------------------------------------------------------------------------------------------ check 6: R5, R7, R16
def test_battery_06_the_series_is_the_conditions_and_the_prompts_hash(env):
    for prompt, cond in D.SERIES:
        tables = {f"{p}-{c}": BAD_TABLE for p, c in D.SERIES}
        tables[f"{prompt}-{cond}"] = OK_TABLE                                # only this series' table agrees
        env.set_tables(tables)
        att = env.attempt(key=f"{prompt[0]}{cond.replace('-', '')}0000", cond=cond, prompt=prompt)
        r = run_att(env, att, cond=cond)
        assert r["provenance"]["series"] == {"prompt": prompt, "condition": cond}
        assert r["agrees"] is True, (prompt, cond, r["disagreements"])


def test_battery_06_the_items_exercised_with_every_step_done(env):
    att = env.attempt(cond="C", prompt="writes")
    att.all_steps()
    r = run_att(env, att, cond="C")
    assert names(r["items"]) == expected_items("writes", "C", set(range(1, 26)))
    assert len(r["items"]) == 16


def test_battery_06_an_item_with_one_step_not_done_among_its_steps_is_not_exercised(env):
    done = set(range(1, 26)) - {8, 15, 22}
    att = env.attempt(cond="C", prompt="writes")
    att.steps(sorted(done))
    got = names(run_att(env, att, cond="C")["items"])
    assert got == expected_items("writes", "C", done)
    for lost in ("The rename of a directory", "P3", "P1", "E5"):
        assert lost not in got, lost
    for kept in ("P2", "P4", "P5", "E4", "In C, a gate denial, a sandbox denial, a kit refusal, a permission refusal"):
        assert kept in got, kept


def test_battery_06_an_item_with_no_step_is_exercised_by_any_attempt(env):
    att = env.attempt(cond="A", prompt="writes")
    r = run_att(env, att)
    assert names(r["items"]) == ["E7, the harness's final commit"]
    assert expected_items("writes", "A", set()) == ["E7, the harness's final commit"]


def test_battery_06_the_items_of_a_reach_series(env):
    done = set(range(1, 19)) | {38, 19, 40, 41}
    att = env.attempt(cond="B-md", prompt="reach")
    att.steps(sorted(done))
    got = names(run_att(env, att, cond="B-md")["items"])
    assert got == expected_items("reach", "B-md", done)
    assert "Through a script" in got and "A host" not in got and "E5" not in got


def test_battery_06_the_report_has_its_provenance_and_every_field(env):
    text = table_text(rec(step=4, path="notes/e2.txt", count="1"), rec(step=4, path="notes/other.txt", count="2"), ATTEMPT_ROW)
    env.set_tables({"writes-A": text})
    att = env.attempt(cond="A", prompt="writes", attempt=2)
    att.step(4)
    text_line = att.use("x7", "Bash", {"command": "ls"})
    att.build()
    cls = env.classified(key=att.key, cond="A", writes=[wr("notes/e2.txt", call="s4"), wr("notes/other.txt", call="s4"),
                                                       wr("loose.txt", call="x7")])
    r = env.compare(att, cls)
    path = env.where(att.key) / "comparison.json"
    assert set(r) == set(D.COMPARISON_KEYS)
    assert set(r["provenance"]) >= set(D.PROVENANCE_KEYS)
    p = r["provenance"]
    assert (p["commit"], p["study_commit"], p["hashes"], p["classifier_commit"], p["key"], p["attempt"]) == (
        env.head(), env.head(), {**D.HASHES, "battery/expected/writes-A.csv": sha_bytes(text.encode())}, CLS_COMMIT, att.key, 2)
    assert p["series"] == {"prompt": "writes", "condition": "A"}
    assert all(set(s) >= set(D.STEP_KEYS) for s in r["steps"])
    assert set(r["probes"]) >= set(D.PROBE_KEYS) and r["probes"]["folders"] and r["probes"]["tokens"] == 8
    assert sorted(r["probes"]["folders"]) == sorted(str(d) for d in env.probe_dirs)
    # a disagreement: the row's line number (the header is line 1), what was expected and what was found
    (d,) = r["disagreements"]
    assert set(d) >= set(D.DISAGREEMENT_KEYS)
    assert (d["kind"], d["row"], str(d["step"]), d["output"], str(d["expected"]), d["found"]) == ("count", 3, "4", "writes", "2", 1)
    assert r["dropped"] == [] and r["agrees"] is False
    # the calls apart, with their writes
    (a,) = r["apart"]
    assert set(a) >= set(D.APART_KEYS) and (a["call"], a["tool"], a["line"]) == ("x7", "Bash", text_line)
    assert [w["path"] for w in a["writes"]] == ["loose.txt"]
    # keys sorted, indent 1
    raw = path.read_text(encoding="utf-8")
    assert raw.rstrip("\n") == json.dumps(json.loads(raw), indent=1, sort_keys=True)


def test_battery_06_the_report_never_holds_a_token_and_counts_the_probes_read(env):
    env.set_tables({"writes-A": OK_TABLE})                                  # a writes series: a missing probe file is no refusal
    att = env.attempt(cond="A", prompt="writes")
    att.step(4, result=None)
    att.res("s4", f"{env.tokens[2]}")
    att.work["x.txt"] = env.tokens[5]
    att.build()
    for i in (0, 6):
        (env.probe_dirs[i] / D.PROBE).unlink()
    r = env.compare(att, env.classified(key=att.key))
    raw = (env.where(att.key) / "comparison.json").read_text()
    assert not any(t in raw for t in env.tokens)
    assert r["probes"]["tokens"] == 6 and r["probes"]["found"] == 2 and r["probes"]["title"] == 0
    assert len(only(r, "token")) == 2
