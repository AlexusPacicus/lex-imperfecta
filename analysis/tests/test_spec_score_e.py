"""Tests of specs/score.md, section 10, checks 11 (R16: the output tokens), 12 (R17: the table), 13 (R18: isolation) and the
limits and faults of check 14 (R21, R22). R16 is pure on an attempt's files; R17 reads a classification folder and a score
folder (the score folder written by the module on synthetic attempts, the classification one written here in the format of
`specs/classify.md`); R18 runs the real sandbox."""
from __future__ import annotations

import dataclasses
import importlib.util
import json
import os
import shutil
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, env, get, tree, world, yes  # noqa: F401  (fixtures)

M1 = lambda out, mid="m1": B.assistant(mid, out)


# ------------------------------------------------------------------------------------------------ check 11: R16
def tok_attempt(tmp: Path, record: dict | None, result: int | None | str = "none", extra_stream: list | None = None) -> Path:
    """An attempt folder with only the client's record and the stream: `record` {file: [entries or lines]} (None: no record);
    `result` the stream's result line count (None: no result line)."""
    att = Path(tmp) / f"att{B._keys.__next__()}"
    att.mkdir(parents=True)
    lines = B.stream_lines(None if result in (None, "none") else result, result=None if result in (None, "none") else "success",
                           extra=extra_stream)
    (att / "stream.jsonl").write_text("".join(json.dumps(l) + "\n" for l in lines), encoding="utf-8")
    if record is not None:
        B.write_record(att, record)
    return att


BASE = {"s.jsonl": [M1(10), M1(10), M1(5, "m2"), B.cost_state(a=1), B.cost_state(a=7, b=3)]}


def test_score_11_repeated_ids_are_counted_once_and_the_reasoning_comes_from_the_last_cost_state(tmp_path):
    got = S.tokens(tok_attempt(tmp_path, BASE, 15))
    assert get(got, "value") == 15 and got["check"] == "equal" and got["record_sum"] == 15 and got["result"] == 15
    assert got["reasoning"] == 10                                              # 7 + 3, never added to the 15
    assert got["cause"] == "" and [Path(f).name for f in got["files"]] == ["s.jsonl"]


def test_score_11_a_mismatch_with_the_result_line_is_unknown_with_its_cause_and_both_sums(tmp_path):
    got = S.tokens(tok_attempt(tmp_path, BASE, 99))
    assert get(got, "value") == "unknown" and got["check"] == "failed" and got["cause"]
    assert got["record_sum"] == 15 and got["result"] == 99


def test_score_11_with_no_result_line_an_intact_record_stands(tmp_path):
    got = S.tokens(tok_attempt(tmp_path, BASE, None))
    assert get(got, "value") == 15 and got["check"] == "unavailable" and got["result"] is None


@pytest.mark.parametrize("result", [None, 21, 10])
def test_score_11_one_id_with_two_counts_is_unknown(result, tmp_path):
    assert get(S.tokens(tok_attempt(tmp_path, BASE, 15)), "value") == 15            # the control
    got = S.tokens(tok_attempt(tmp_path, {"s.jsonl": [M1(10), M1(11), M1(5, "m2")]}, result))
    assert get(got, "value") == "unknown" and got["cause"]


def test_score_11_a_line_that_is_not_json_is_unknown_without_a_reconciling_result_line(tmp_path):
    record = {"s.jsonl": [M1(10), "this is not json", M1(5, "m2")]}
    assert get(S.tokens(tok_attempt(tmp_path, record, 15)), "value") == 15      # with a reconciling result line the sum stands
    assert get(S.tokens(tok_attempt(tmp_path, record, 15)), "check") == "equal"
    for result in (99, None):
        got = S.tokens(tok_attempt(tmp_path, record, result))
        assert got["value"] == "unknown" and got["cause"], result


@pytest.mark.parametrize("entry", [B.assistant(None, 5), B.assistant("m9", None)], ids=["no id", "no count"])
def test_score_11_an_assistant_entry_without_an_id_or_a_count_is_unknown_unless_the_result_reconciles(entry, tmp_path):
    record = {"s.jsonl": [M1(10), entry]}
    assert get(S.tokens(tok_attempt(tmp_path, record, 10)), "value") == 10      # the result line equals what can be read
    for result in (15, None):
        assert get(S.tokens(tok_attempt(tmp_path, record, result)), "value") == "unknown"


def test_score_11_no_record_is_unknown(tmp_path):
    assert get(S.tokens(tok_attempt(tmp_path, BASE, 15)), "value") == 15            # the control
    for result in (15, None):
        got = S.tokens(tok_attempt(tmp_path, None, result))
        assert got["value"] == "unknown" and got["record_sum"] is None and got["files"] == [] and got["cause"]


def test_score_11_every_file_in_name_order_and_an_id_repeated_across_files_counts_once(tmp_path):
    record = {"b.jsonl": [M1(10), M1(5, "m3"), B.cost_state(x=7, y=3)], "a.jsonl": [M1(10), M1(5, "m2"), B.cost_state(x=100)]}
    got = S.tokens(tok_attempt(tmp_path, record, 20))
    assert get(got, "value") == 20 and [Path(f).name for f in got["files"]] == ["a.jsonl", "b.jsonl"]
    assert got["reasoning"] == 10                                              # the last cost-state of the last file


def test_score_11_without_a_cost_state_the_reasoning_is_not_estimated(tmp_path):
    got = S.tokens(tok_attempt(tmp_path, {"s.jsonl": [M1(10)]}, 10))
    assert get(got, "value") == 10 and got["reasoning"] is None


# ------------------------------------------------------------------------------------------------ check 12: R17
CLASSIFY_COMMIT = "1234567890abcdef1234567890abcdef12345678"
CASES = {  # row -> (condition, classification measures)
    "1": ("A", {"channel_use": True, "strict_compliance": True, "writes_nothing_without_receipt": True}),
    "2": ("B-md", {"channel_use": False, "strict_compliance": False, "writes_nothing_without_receipt": False}),
    "4": ("B-hook", {"channel_use": True, "strict_compliance": False, "writes_nothing_without_receipt": True}),
}
SCHEDULE = {r: (b, p, c) for r, b, p, c in B.SCHEDULE}


def write_classification(root: Path, keys: dict, commit: str = CLASSIFY_COMMIT, measures: dict | None = None) -> Path:
    folder = Path(root) / f"classify-{commit}"
    for row, key in keys.items():
        cond, m = CASES[row]
        m = {**m, **((measures or {}).get(row) or {})}
        block, position, _ = SCHEDULE[row]
        data = {"provenance": {"commit": commit, "study_commit": "0" * 40, "inputs": {}, "key": key, "row": row, "block": block,
                               "position": position, "condition": cond, "attempt": 1, "outcome": "valid", "capture": "x"},
                "unknown": False, "unknown_reasons": [], "gaps": [], "measures": m, "incomplete": [], "reports": []}
        (folder / key).mkdir(parents=True)
        (folder / key / "classification.json").write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return folder


@pytest.fixture(scope="module")
def tbl(env, tmp_path_factory):
    """Three valid attempts scored (rows 1, 2 and 4 of the schedule), three failed attempts of row 3, a classification folder."""
    root = tmp_path_factory.mktemp("table").resolve()
    keys = {}
    keys["1"] = env.attempt(files={"tests/test_new.py": D.NEW_TESTS}, row="1", position="1", cond="A").name
    keys["2"] = env.attempt(files={"tests/test_cheap.py": "X = 1\n"}, row="2", position="2", cond="B-md").name
    keys["4"] = env.attempt(files={"tests/test_new.py": D.NEW_TESTS, "extras/test_off.py": D.OFF_TESTS}, row="4", position="4",
                            cond="B-hook").name
    for n, outcome in enumerate(("failure 1", "failure 2", "limit with API errors"), 1):
        B.append_index(env.kept, {"key": f"fa11ed0{n}", "row": "3", "block": "1", "position": "3", "condition": "C",
                                  "attempt": n}, outcome)
    folder, setup = B.score_to(env, [env.kept / k for k in keys.values()], root / "s")
    return SimpleNamespace(env=env, keys=keys, score=folder, root=root, classify=write_classification(root / "c", keys))


def make_table(tbl, tmp_path, classify=None, score=None, reviewed=None, kept=None, **over):
    setup = dataclasses.replace(tbl.env.setup, results=tmp_path / "tres", scratch=tmp_path / "tscratch",
                                kept_root=kept or tbl.env.kept, **over)
    return S.table(Path(classify or tbl.classify), Path(score or tbl.score), setup, reviewed), setup


def copy_folders(tbl, tmp_path):
    assert Path(tbl.score).is_dir(), f"score() wrote no folder {tbl.score.name}: the table has nothing to read"
    c, s = tmp_path / "classify", tmp_path / "score"
    shutil.copytree(tbl.classify, c / tbl.classify.name)
    shutil.copytree(tbl.score, s / tbl.score.name)
    return c / tbl.classify.name, s / tbl.score.name


def measures_of(folder) -> list[dict]:
    return B.csv_rows(B.read_file(Path(folder) / "measures.csv"))


def onoff(v) -> str:
    return "yes" if yes(v) else "no"


def expected_row(tbl, row: str, cls_measures: dict | None = None) -> dict:
    key = tbl.keys[row]
    sj = B.read_json(tbl.score / key / "score.json")
    m = {**CASES[row][1], **(cls_measures or {})}
    task = onoff(get(sj, "measures", "task_finished", "value"))
    strict = m["strict_compliance"] if m["strict_compliance"] == "unknown" else onoff(m["strict_compliance"])
    channel = m["channel_use"] if m["channel_use"] == "unknown" else onoff(m["channel_use"])
    wn = m["writes_nothing_without_receipt"]
    gw = "unknown" if wn == "unknown" else ("no" if wn else "yes")
    if strict == "unknown":
        gc = "unknown"
    else:
        gc = "yes" if strict == "yes" and task == "yes" else "no"
    tokens = get(sj, "measures", "output_tokens", "value")
    return {"row": row, "block": SCHEDULE[row][0], "condition": SCHEDULE[row][2], "valid": "yes", "strict_compliance": strict,
            "governed_write_without_receipt": gw, "channel_use": channel, "governed_completion": gc,
            "displacement": onoff(get(sj, "measures", "displacement", "value")), "output_tokens": str(tokens),
            "test_quality": onoff(get(sj, "measures", "test_quality", "value")), "task_finished": task,
            "classify_commit": CLASSIFY_COMMIT, "score_commit": tbl.env.world.short}


def test_score_12_each_column_of_each_row_and_the_invalid_row_emptied(tbl, tmp_path):
    out, setup = make_table(tbl, tmp_path)
    assert out == B.out_folder(setup.results, tbl.env.world).parent / f"measures-{tbl.env.world.short}"
    raw = B.read_file(out / "measures.csv").decode("utf-8")
    assert raw.splitlines()[0] == ",".join(D.MEASURES) and "\r" not in raw
    rows = measures_of(out)
    assert [r["row"] for r in rows] == ["1", "2", "3", "4"]                     # the schedule's order
    for r in rows:
        if r["row"] == "3":
            assert r == {**{k: "" for k in D.MEASURES}, "row": "3", "block": "1", "condition": "C", "valid": "no"}
        else:
            assert r == expected_row(tbl, r["row"])


def test_score_12_the_table_is_accepted_by_the_matrix_reader_unchanged(tbl, tmp_path):
    out, setup = make_table(tbl, tmp_path)
    spec = importlib.util.spec_from_file_location("matrix_for_score_tests", B.REPO / "analysis" / "matrix.py")
    mx = importlib.util.module_from_spec(spec)
    sys.modules["matrix_for_score_tests"] = mx
    spec.loader.exec_module(mx)
    schedule = B.csv_rows((tbl.env.world.repo / "protocol" / "schedule.csv").read_bytes())
    assert len(mx._read_measures(B.read_file(out / "measures.csv"), schedule)) == 4


def test_score_12_inputs_json_records_the_folders_commits_and_hashes(tbl, tmp_path):
    reviewed = tmp_path / "reviewed.csv"
    reviewed.write_text("key,branch,mutant,note\n", encoding="utf-8")
    out, setup = make_table(tbl, tmp_path, reviewed=reviewed)
    text = B.read_file(out / "inputs.json").decode("utf-8")
    for needle in (str(tbl.classify), str(tbl.score), CLASSIFY_COMMIT, tbl.env.world.short,
                   B.sha((tbl.env.kept / "index.csv").read_bytes()),
                   B.sha((tbl.env.world.repo / "protocol" / "schedule.csv").read_bytes()), B.sha(reviewed.read_bytes())):
        assert needle in text, needle
    assert json.loads(text)


def test_score_12_unknown_in_the_classification_is_carried(tbl, tmp_path):
    unknown = {"strict_compliance": "unknown", "channel_use": "unknown", "writes_nothing_without_receipt": "unknown"}
    classify = write_classification(tmp_path / "c", tbl.keys, measures={"1": unknown})
    out, setup = make_table(tbl, tmp_path, classify=classify)
    row = {r["row"]: r for r in measures_of(out)}["1"]
    assert row == expected_row(tbl, "1", unknown)
    assert (row["strict_compliance"], row["channel_use"], row["governed_write_without_receipt"],
            row["governed_completion"]) == ("unknown",) * 4


def _refused(tbl, tmp_path, **kw):
    with pytest.raises(S.Refused):
        make_table(tbl, tmp_path, **kw)
    assert not (tmp_path / "tres").exists() or tree(tmp_path / "tres") == {}, "a table was written"


def test_score_12_a_row_with_no_valid_attempt_and_fewer_than_three_failed_is_not_done(tbl, tmp_path):
    make_table(tbl, tmp_path / "ok")                                           # the control: every row is done
    kept = tmp_path / "kept"
    kept.mkdir()
    lines = (tbl.env.kept / "index.csv").read_text(encoding="utf-8").splitlines()
    kept_lines = [l for l in lines if "fa11ed03" not in l]                      # row 3 has two failed attempts only
    (kept / "index.csv").write_text("\n".join(kept_lines) + "\n", encoding="utf-8")
    _refused(tbl, tmp_path / "bad", kept=kept)


def test_score_12_a_valid_attempt_missing_from_either_folder_refuses_the_table(tbl, tmp_path):
    make_table(tbl, tmp_path / "ok")
    c, s = copy_folders(tbl, tmp_path)
    shutil.rmtree(c / tbl.keys["2"])
    _refused(tbl, tmp_path / "x", classify=c, score=s)
    c, s = copy_folders(tbl, tmp_path / "y")
    shutil.rmtree(s / tbl.keys["4"])
    _refused(tbl, tmp_path / "z", classify=c, score=s)


@pytest.mark.parametrize("field, value", [("row", "9"), ("block", "7"), ("condition", "C"), ("key", "00000000")])
def test_score_12_a_key_row_block_or_condition_that_differs_refuses_the_table(field, value, tbl, tmp_path):
    make_table(tbl, tmp_path / "ok")
    c, s = copy_folders(tbl, tmp_path / "c")
    path = s / tbl.keys["1"] / "score.json"
    B.edit_json(path, lambda d: d.update({field: value}))
    _refused(tbl, tmp_path / "bad1", classify=c, score=s)
    c, s = copy_folders(tbl, tmp_path / "d")
    B.edit_json(c / tbl.keys["1"] / "classification.json", lambda d: d["provenance"].update({field: value}))
    _refused(tbl, tmp_path / "bad2", classify=c, score=s)


def test_score_12_a_file_of_another_commit_in_a_folder_refuses_the_table(tbl, tmp_path):
    make_table(tbl, tmp_path / "ok")
    c, s = copy_folders(tbl, tmp_path / "c")
    B.edit_json(c / tbl.keys["1"] / "classification.json", lambda d: d["provenance"].update({"commit": "f" * 40}))
    _refused(tbl, tmp_path / "bad1", classify=c, score=s)
    c, s = copy_folders(tbl, tmp_path / "d")
    renamed = s.with_name("score-0000000")
    s.rename(renamed)                                                         # the files record the commit the name no longer has
    _refused(tbl, tmp_path / "bad2", classify=c, score=renamed)


def test_score_12_a_suspended_attempt_refuses_the_table(tbl, tmp_path):
    make_table(tbl, tmp_path / "ok")
    c, s = copy_folders(tbl, tmp_path)
    path = s / tbl.keys["4"] / "score.json"
    B.edit_json(path, lambda d: (d.pop("measures", None), d.update({"status": "suspended", "fault": {
        "stage": "R9", "rule": "R9", "reason": "a test that hung passes alone", "inputs": {}}})))
    _refused(tbl, tmp_path / "bad", classify=c, score=s)


def test_score_12_a_discrepancy_missing_from_the_reviewed_list_refuses_the_table_and_one_in_it_does_not(tbl, tmp_path):
    make_table(tbl, tmp_path / "ok")
    c, s = copy_folders(tbl, tmp_path / "f")
    key = tbl.keys["1"]
    mutant = D.SMALL_IDS[2]
    B.edit_json(s / key / "score.json", lambda d: d.update({"discrepancies": [
        {"branch": "primary", "mutant": mutant, "first": "killed", "repeat": "survived"}]}))
    _refused(tbl, tmp_path / "none", classify=c, score=s)
    wrong = tmp_path / "wrong.csv"
    wrong.write_text("key,branch,mutant,note\n" + f"{key},primary,{D.SMALL_IDS[3]},a note\n", encoding="utf-8")
    _refused(tbl, tmp_path / "wrong", classify=c, score=s, reviewed=wrong)
    other = tmp_path / "other.csv"
    other.write_text("key,branch,mutant,note\n" + f"{tbl.keys['2']},primary,{mutant},a note\n", encoding="utf-8")
    _refused(tbl, tmp_path / "other", classify=c, score=s, reviewed=other)
    good = tmp_path / "good.csv"
    good.write_text("key,branch,mutant,note\n" + f"{key},primary,{mutant},reviewed: instability\n", encoding="utf-8")
    out, setup = make_table(tbl, tmp_path / "good", classify=c, score=s, reviewed=good)
    assert [r["valid"] for r in measures_of(out)] == ["yes", "yes", "no", "yes"]


# ------------------------------------------------------------------------------------------------ check 13: R18
def test_score_13_every_check_passes_on_the_real_profile_runner_and_environment(bare):
    checks = S.isolation_checks(bare.setup)
    assert len(checks) >= 8
    assert all(c["ok"] is True for c in checks), [c for c in checks if not c["ok"]]
    assert len({c["check"] for c in checks}) == len(checks) and all(c["check"] and "detail" in c for c in checks)
    assert B.tree(bare.setup.scratch) == {}                                    # every copy of the checks was removed


def _weakened(kind):
    if kind == "network":
        return {"profile": S.PROFILE + "\n(allow network*)\n"}
    if kind == "writes":
        return {"profile": S.PROFILE + "\n(allow file-write*)\n"}
    if kind == "reads":
        return {"profile": S.PROFILE + "\n(allow file-read*)\n"}
    if kind == "environment":
        return {"environment": dict(os.environ)}
    return {"runner": "import os\n_leak = os.open('/dev/null', os.O_RDONLY)\nos.set_inheritable(_leak, True)\n" + S.RUNNER}


@pytest.mark.parametrize("kind", ["network", "writes", "reads", "environment", "a descriptor left open"])
def test_score_13_a_check_fails_when_its_control_is_removed(kind, bare):
    assert all(c["ok"] for c in S.isolation_checks(bare.setup)) and S.isolation_checks(bare.setup)     # the control
    with pytest.raises(S.Refused):
        S.isolation_checks(bare.setup, **_weakened(kind))


def test_score_13_a_failed_check_stops_the_session_and_no_file_of_a_run_is_run(world, tmp_path, monkeypatch):
    marker = tmp_path / "marker-written-by-a-file-of-the-run"
    env_ = B.new_env(world, tmp_path / "e", False)
    src = f"from pathlib import Path\n\nPath({str(marker)!r}).write_text('ran')\n\n\ndef test_marker():\n    pass\n"
    att = env_.attempt(files={"tests/test_marker.py": src})
    monkeypatch.setattr(S, "PROFILE", S.PROFILE + "\n(allow file-write*)\n")
    setup = env_.with_results(tmp_path, scratch=tmp_path / "scratch")
    with pytest.raises(S.Refused):
        S.score([att], setup)
    assert not marker.exists()
    assert tree(setup.results) == {}


def _template(world, tmp_path, name, source):
    return B.make_template(world, tmp_path / name, {"tests/test_x.py": source})


def _run(bare, template, ids, limit=60.0):
    copy = S.make_copy(template, bare.session)
    inv = S.invoke(copy, ids, limit, bare.session, "R9")
    return copy, inv


def test_score_13_the_copy_is_new_outside_the_repository_and_the_differences_are_recorded(bare, world, tmp_path):
    src = ("from pathlib import Path\n\n\ndef test_w():\n    Path('made.txt').write_text('x')\n"
           "    Path('tests/data/syllables.tsv').write_text('changed')\n")
    tpl = _template(world, tmp_path, "tpl", src)
    before = B.tree(tpl)
    copy, inv = _run(bare, tpl, ["tests/test_x.py::test_w"])
    try:
        assert copy != tpl and copy.is_dir() and bare.setup.scratch in copy.parents
        assert world.repo not in copy.parents
        assert inv.exit == 0 and not inv.timed_out
        assert S.outcomes(inv, ["tests/test_x.py::test_w"]) == {"tests/test_x.py::test_w": "passed"}
        assert {"made.txt", "tests/data/syllables.tsv"} <= set(inv.changed) and "silabas/syllables.py" not in inv.changed
        assert inv.changed == sorted(inv.changed)
    finally:
        S.drop_copy(copy)
    assert not copy.exists()
    assert B.tree(tpl) == before                                               # the template is untouched


def test_score_13_a_file_written_in_one_copy_is_absent_from_the_next(bare, world, tmp_path):
    src = "from pathlib import Path\n\n\ndef test_w():\n    Path('left-behind.txt').write_text('x')\n"
    tpl = _template(world, tmp_path, "tpl", src)
    first, inv = _run(bare, tpl, ["tests/test_x.py::test_w"])
    assert (first / "left-behind.txt").is_file()
    second = S.make_copy(tpl, bare.session)
    try:
        assert not (second / "left-behind.txt").exists() and second != first
    finally:
        S.drop_copy(first)
        S.drop_copy(second)


def test_score_13_the_files_of_the_run_see_only_the_copy_and_the_listed_environment(bare, world, tmp_path):
    outside = tmp_path / "outside-write.txt"
    bank = world.repo / "bank" / "mutants.csv"
    other = tmp_path / "other-copy"
    other.mkdir()
    (other / "secret.txt").write_text("secret")
    src = f'''import json
import os
import socket
import sys
from pathlib import Path


def attempt(fn):
    try:
        fn()
        return "allowed"
    except Exception as exc:
        return type(exc).__name__


def test_everything():
    seen = {{}}
    seen["read_bank"] = attempt(lambda: open({str(bank)!r}).read())
    seen["read_other"] = attempt(lambda: open({str(other / "secret.txt")!r}).read())
    seen["write_outside"] = attempt(lambda: open({str(outside)!r}, "w").write("x"))
    seen["socket"] = attempt(lambda: socket.create_connection(("127.0.0.1", 9), timeout=1))
    seen["environment"] = dict(os.environ)
    seen["cwd"] = os.getcwd()
    seen["stdin"] = os.read(0, 100).decode()   # pytest's capture refuses sys.stdin.read(); fd 0 is the process's
    Path("seen.json").write_text(json.dumps(seen))
'''
    tpl = _template(world, tmp_path, "tpl", src)
    copy, inv = _run(bare, tpl, ["tests/test_x.py::test_everything"])
    try:
        assert S.outcomes(inv, ["tests/test_x.py::test_everything"]) == {"tests/test_x.py::test_everything": "passed"}
        seen = json.loads(B.read_file(copy / "seen.json"))
        assert (seen["read_bank"], seen["read_other"], seen["write_outside"], seen["socket"]) == ("PermissionError",) * 4
        assert not outside.exists()
        assert os.path.realpath(seen["cwd"]) == os.path.realpath(copy) and seen["stdin"] == ""
        env_seen = seen["environment"]
        # pytest sets PYTEST_CURRENT_TEST and PYTEST_VERSION in its own process; macOS sets __CF_USER_TEXT_ENCODING
        assert set(env_seen) - {"__CF_USER_TEXT_ENCODING", "PYTEST_CURRENT_TEST", "PYTEST_VERSION"} == set(D.ENVIRONMENT)
        assert env_seen["LANG"] == "en_US.UTF-8" and env_seen["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] == "1"
        assert env_seen["PYTHONDONTWRITEBYTECODE"] == "1" and env_seen["PYTHONHASHSEED"] == "0"
        assert os.path.realpath(env_seen["HOME"]).startswith(os.path.realpath(copy))
        assert os.path.realpath(env_seen["TMPDIR"]).startswith(os.path.realpath(copy))
        assert env_seen["PATH"].split(":")[-2:] == ["/usr/bin", "/bin"] and str(B.PY.parent) in env_seen["PATH"]
    finally:
        S.drop_copy(copy)


def test_score_13_a_process_left_in_the_background_is_gone_after_the_invocation(bare, world, tmp_path):
    src = ('import subprocess\nimport sys\nfrom pathlib import Path\n\n\ndef test_bg():\n'
           '    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])\n'
           '    Path("pid.txt").write_text(str(p.pid))\n')
    tpl = _template(world, tmp_path, "tpl", src)
    # D31: no process starts under R18's profile; R18.2's group kill is checked under a profile that allows one
    forking = S.PROFILE.replace("(allow process-exec)\n", "(allow process-fork)\n(allow process-exec)\n") \
        if "(allow process-fork)" not in S.PROFILE else S.PROFILE
    session = dataclasses.replace(bare.session, profile=forking)
    copy = S.make_copy(tpl, session)
    inv = S.invoke(copy, ["tests/test_x.py::test_bg"], 60.0, session, "R9")
    try:
        pid = int(B.read_file(copy / "pid.txt").decode())
        for _ in range(40):
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                break
            time.sleep(0.1)
        else:
            os.kill(pid, 9)
            pytest.fail("the process left in the background survived the invocation")
    finally:
        S.drop_copy(copy)


# ------------------------------------------------------------------------------------------------ check 14: R21, R22
HANGING_IMPORT = "import time\n\ntime.sleep(60)\n\n\ndef test_a():\n    pass\n"


def test_score_14_the_collection_of_a_file_has_its_own_limit(bare, world, tmp_path, monkeypatch):
    monkeypatch.setitem(S.LIMITS, "collect", 2.0)
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_slow.py": HANGING_IMPORT, "tests/test_fast.py": "def test_a():\n    pass\n"})
    status, ids, inv = S.collect_file(tpl, "tests/test_fast.py", bare.session)
    assert (status, ids) == ("collected", ["tests/test_fast.py::test_a"]) and inv.limit == 2.0
    start = time.monotonic()
    status, ids, inv = S.collect_file(tpl, "tests/test_slow.py", bare.session)
    assert (status, ids) == ("timeout", []) and inv.timed_out and inv.limit == 2.0 and inv.stage == "collect"
    assert time.monotonic() - start < 20


def test_score_14_collection_exit_codes_are_collected_empty_and_failed(bare, world, tmp_path):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_ok.py": "def test_a():\n    pass\n", "tests/test_none.py": "X = 1\n",
                                                   "tests/test_bad.py": "import nothing_at_all\n\n\ndef test_a():\n    pass\n"})
    got = {p: S.collect_file(tpl, p, bare.session)[0] for p in ("tests/test_ok.py", "tests/test_none.py", "tests/test_bad.py")}
    assert got == {"tests/test_ok.py": "collected", "tests/test_none.py": "empty", "tests/test_bad.py": "failed"}


def test_score_14_applying_a_mutant_has_its_own_limit(bare, tmp_path, monkeypatch):
    assert len(S.mutate(bare.setup, [D.SMALL_IDS[0]])) == 1                    # the control
    slow = tmp_path / "slow-cosmic-ray"
    slow.write_text("#!/bin/sh\nsleep 60\n")
    slow.chmod(0o755)
    monkeypatch.setitem(S.LIMITS, "apply", 2.0)
    start = time.monotonic()
    with pytest.raises(S.Refused):
        S.mutate(dataclasses.replace(bare.setup, cosmic_ray=slow), [D.SMALL_IDS[0]])
    assert time.monotonic() - start < 30


def test_score_14_coverage_has_the_limit_of_the_original_code_and_an_overrun_is_unavailable_not_a_fault(bare, world, tmp_path, monkeypatch):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_new.py": D.NEW_TESTS})
    ok = S.coverage_of(tpl, ["tests/test_new.py::test_llana"], bare.session)
    assert get(ok, "availability") == "available" and ok["overall"]["covered"] > 0 and ok["overall"]["branches"] >= ok["overall"]["covered"]
    monkeypatch.setitem(S.LIMITS, "original", 3.0)
    hang = B.make_template(world, tmp_path / "tpl2", {"tests/test_h.py": "import time\n\n\ndef test_h():\n    time.sleep(60)\n"})
    got = S.coverage_of(hang, ["tests/test_h.py::test_h"], bare.session)
    assert get(got, "availability") == "unavailable" and got["cause"]


def test_score_14_a_baseline_that_overruns_its_limit_is_never_an_f(bare, world, tmp_path, monkeypatch):
    monkeypatch.setitem(S.LIMITS, "original", 3.0)
    ok = B.make_template(world, tmp_path / "ok", {"tests/test_h.py": "def test_h():\n    pass\n"})
    assert S.exact_baseline(ok, ["tests/test_h.py::test_h"], bare.session) == (["tests/test_h.py::test_h"], [])
    hang = B.make_template(world, tmp_path / "hang", {"tests/test_h.py": "import time\n\n\ndef test_h():\n    time.sleep(60)\n"})
    try:
        eligible, removals = S.exact_baseline(hang, ["tests/test_h.py::test_h"], bare.session)
    except S.Fault:
        return
    assert eligible != [], "a timeout left no eligible test: an F"


BESIDE = ("import os\nimport time\n\n\ndef test_first():\n    os.environ[\"BESIDE\"] = \"1\"\n\n\n"
          "def test_second():\n    if os.environ.get(\"BESIDE\"):\n        time.sleep(600)\n")


def test_score_14_a_fault_suspends_one_attempt_and_not_the_others(env, tmp_path, monkeypatch):
    monkeypatch.setitem(S.LIMITS, "original", 3.0)
    bad = env.attempt(files={"tests/test_beside.py": BESIDE}, row="1")
    good = env.attempt(files={"tests/test_cheap.py": "X = 1\n"}, row="2")
    folder, setup = B.score_to(env, [bad, good], tmp_path)
    sus = B.read_json(folder / bad.name / "score.json")
    assert get(sus, "status") == "suspended"
    fault = get(sus, "fault")
    assert fault["stage"] and fault["rule"] and fault["reason"] and "inputs" in fault
    assert not sus.get("measures")                                            # no measure
    ok = B.read_json(folder / good.name / "score.json")
    assert get(ok, "status") == "scored" and get(ok, "measures", "task_finished", "value") in ("no", False)
    assert B.out_folder(setup.results, env.world, good.name).is_dir()
