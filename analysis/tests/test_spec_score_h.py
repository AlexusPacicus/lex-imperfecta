"""Tests of specs/score.md, section 10, for its second revision (D23–D31): the cases each check gained. Check 1 (R2: one entry
contract for scoring and the table), 3 (R11.3's exit), 6 (R10 per node id, from pytest's binding), 8 (R12.3: interrupted ids,
skips, xfails, xpasses), 9 (an oracle of the score of its own), 10 (R14's decoding and faults), 12 (R17's fields, hashes and
bytecode), 13 (R18.5's prevention check and the negative controls), 14 (D5's values, the protected round, the asserts, the
suspended record), 15 (R20's limited claims), 16 (I2's normalisation, R18.6's ledgers, R23). Synthetic attempts and synthetic
mutants only (score_builders.py); nothing of the kept root is read."""
from __future__ import annotations

import csv
import dataclasses
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, env, get, tree, world, yes  # noqa: F401  (fixtures)
from test_spec_score_e import (CASES, CLASSIFY_COMMIT, copy_folders, make_table, measures_of,  # noqa: F401
                               tbl, write_classification)

FROZEN = (B.REPO / "case" / "silabas" / "syllables.py").read_bytes()
KEPT = (B.REPO / "case" / "tests" / "test_syllables.py").read_text(encoding="utf-8")
HEAD = "import pytest\nfrom silabas.syllables import syllabify, word_stress, word_stresses, stress_type\n\n\n"
FORKING = S.PROFILE if "(allow process-fork)" in S.PROFILE else \
    S.PROFILE.replace("(allow process-exec)\n", "(allow process-fork)\n(allow process-exec)\n")
assert "(allow process-fork)" in FORKING


def must(fn, *args, **kw):
    """fn(*args, **kw), with a fault turned into this test's failure (the record wants a result, not a fault)."""
    try:
        return fn(*args, **kw)
    except S.Fault as exc:
        pytest.fail(f"a fault where the record gives a result: {exc}")


def label(node_id: str) -> str:
    return node_id.split("[", 1)[1][:-1] if "[" in node_id else ""


# ------------------------------------------------------------------------------------------------ check 6: R10 per node id
MIXED = {
    "a list mixing a stress function and another": (
        HEAD + '@pytest.mark.parametrize("fn", [word_stress, syllabify])\ndef test_a(fn):\n    assert fn("casa") is not None\n',
        lambda lab: lab == "word_stress"),
    "through an alias": (
        'import pytest\nfrom silabas.syllables import syllabify\nfrom silabas.syllables import word_stress as ws\n\n\n'
        '@pytest.mark.parametrize("fn", [ws, syllabify])\ndef test_a(fn):\n    assert fn("casa") is not None\n',
        lambda lab: lab == "word_stress"),
    "a module-level list": (
        HEAD + 'FUNCS = [syllabify, stress_type]\n\n\n@pytest.mark.parametrize("fn", FUNCS)\ndef test_a(fn):\n'
               '    assert fn("casa") is not None\n',
        lambda lab: lab == "stress_type"),
    "pytest.param": (
        HEAD + '@pytest.mark.parametrize("fn", [pytest.param(word_stresses, id="one"), pytest.param(syllabify, id="two")])\n'
               'def test_a(fn):\n    assert fn("casa") is not None\n',
        lambda lab: lab == "one"),
    "stacked decorators": (
        HEAD + '@pytest.mark.parametrize("word", ["casa", "sol"])\n@pytest.mark.parametrize("fn", [syllabify, word_stresses])\n'
               'def test_a(fn, word):\n    assert fn(word) is not None\n',
        lambda lab: "word_stresses" in lab),
    "ids that name the other function": (
        HEAD + '@pytest.mark.parametrize("fn", [word_stress, syllabify], ids=["syllabify", "word_stress"])\n'
               'def test_a(fn):\n    assert fn("casa") is not None\n',
        lambda lab: lab == "syllabify"),
    "a tuple of two names": (
        HEAD + '@pytest.mark.parametrize("fn, word", [(syllabify, "casa"), (stress_type, "sol")])\n'
               'def test_a(fn, word):\n    assert fn(word) is not None\n',
        lambda lab: lab.startswith("stress_type")),
}


def staged_ids(bare, source):
    att, states, staging = bare.staged(files={"tests/test_x.py": source})
    ids = staging.collected.get("tests/test_x.py", [])
    assert len(ids) >= 2, f"pytest collected {ids}"
    return ids, staging


@pytest.mark.parametrize("case", list(MIXED))
def test_score_06_each_node_id_calls_only_through_the_case_pytest_binds_to_it(case, bare):
    source, expected = MIXED[case]
    ids, staging = staged_ids(bare, source)
    got = {i: S.calls(source.encode(), i, staging.bindings.get(i))[0] for i in ids}
    assert got == {i: expected(label(i)) for i in ids}
    assert any(got.values()) and not all(got.values())


UNTRACEABLE = {
    "a value not written as a list": (
        HEAD + 'def make():\n    return [word_stress]\n\n\n@pytest.mark.parametrize("fn", make())\ndef test_a(fn):\n'
               '    assert fn("casa") is not None\n'),
    "indirect": (
        HEAD + '@pytest.fixture\ndef fn(request):\n    return request.param\n\n\n'
               '@pytest.mark.parametrize("fn", [word_stress], indirect=True)\ndef test_a(fn):\n    assert fn("casa") is not None\n'),
    "no position (a generator)": (
        HEAD + '@pytest.mark.parametrize("fn", (f for f in [word_stress]))\ndef test_a(fn):\n    assert fn("casa") is not None\n'),
}


@pytest.mark.parametrize("case", list(UNTRACEABLE))
def test_score_06_a_binding_that_cannot_be_traced_is_no_call_and_is_listed(case, bare):
    source = UNTRACEABLE[case]
    att, states, staging = bare.staged(files={"tests/test_x.py": source})
    ids = staging.collected.get("tests/test_x.py", [])
    assert ids, "pytest collected nothing"
    for i in ids:
        value, notes = S.calls(source.encode(), i, staging.bindings.get(i))
        assert value is False, i
        assert notes, f"{i}: no unresolved note"


def test_score_06_a_direct_call_beside_an_unresolved_binding_calls(bare):
    source = (HEAD + 'def make():\n    return [syllabify]\n\n\n@pytest.mark.parametrize("fn", make())\ndef test_a(fn):\n'
                     '    fn("casa")\n    assert word_stress("casa") == 0\n')
    att, states, staging = bare.staged(files={"tests/test_x.py": source})
    ids = staging.collected.get("tests/test_x.py", [])
    assert ids
    for i in ids:
        value, notes = S.calls(source.encode(), i, staging.bindings.get(i))
        assert value is True and notes, (i, notes)


def test_score_06_the_existing_cases_keep_their_verdict_with_their_binding(bare):
    source = HEAD + '@pytest.mark.parametrize("fn", [word_stress, stress_type])\ndef test_a(fn):\n    assert fn("casa") is not None\n'
    ids, staging = staged_ids(bare, source)
    assert all(S.calls(source.encode(), i, staging.bindings.get(i)) == (True, []) for i in ids)


R11_4 = {
    "the stress function's case fails, the other passes": ("assert fn is not word_stress\n", "no"),
    "the stress function's case passes, the other fails": ("assert fn is word_stress\n", "yes"),
}


@pytest.mark.parametrize("case", list(R11_4))
def test_score_06_scored_r11_4_reads_each_node_id_alone(case, env, monkeypatch):
    line, expected = R11_4[case]
    source = HEAD + f'@pytest.mark.parametrize("fn", [word_stress, syllabify])\ndef test_a(fn):\n    {line}    fn("casa")\n'
    att = env.attempt(files={"tests/test_mix.py": source})
    monkeypatch.setattr(S, "run_mutants", lambda *a, **k: {})        # the mutants decide nothing of R11
    result = S.score_attempt(att, env.session)
    sj = result["score"]
    assert sj["status"] == "scored", sj.get("fault")
    assert get(sj, "task_finished", "calls_stress") == expected


# ------------------------------------------------------------------------------------------------ check 8: R12.3
TWO_FILES = {"tests/test_one.py": "from silabas.syllables import word_stress\n\n\ndef test_one():\n    assert word_stress('casa') == 0\n",
             "tests/test_two.py": "from silabas.syllables import syllabify\n\n\ndef test_two():\n    assert syllabify('casa') == ['ca', 'sa']\n"}
TWO_IDS = ["tests/test_one.py::test_one", "tests/test_two.py::test_two"]
INCIDENT = '''import pytest
import silabas.syllables as s


def test_k(request):
    kind = getattr(s, "MUTATED", "")
    if kind == "skip":
        pytest.skip("m")
    if kind == "xfail":
        pytest.xfail("m")
    if kind == "xpass":
        request.applymarker(pytest.mark.xfail(strict=False))
    if kind == "strict":
        request.applymarker(pytest.mark.xfail(strict=True))
    assert s.syllabify("casa") == ["ca", "sa"]


def test_f():
    assert not getattr(s, "FAIL", False)
'''
INCIDENT_IDS = ["tests/test_inc.py::test_k", "tests/test_inc.py::test_f"]


def one_mutant(bare, name, tail):
    return dataclasses.replace(bare.session, mutated={name: FROZEN + tail})


def test_score_08_a_file_broken_by_the_mutant_kills_and_the_others_ids_are_not_executed(bare, world, tmp_path):
    tpl = B.make_template(world, tmp_path / "tpl", TWO_FILES)
    ok = S.run_mutants(tpl, TWO_IDS, one_mutant(bare, "1:s:ok", b"\n"), 60.0)
    assert ok["1:s:ok"]["first"] == "survived"                                  # the control
    records: list = []
    res = must(S.run_mutants, tpl, TWO_IDS, one_mutant(bare, "2:s:del", b"\ndel word_stress\n"), 60.0, "R12.3", records)
    assert res["2:s:del"]["first"] == "killed"
    first = records[0]
    assert first.evidence.get("import_failed") == ["tests/test_one.py"]
    assert first.evidence.get("not_executed") == ["tests/test_two.py::test_two"]


def test_score_08_the_same_without_the_failed_report_is_a_fault(bare, world, tmp_path, monkeypatch):
    tpl = B.make_template(world, tmp_path / "tpl", TWO_FILES)
    real = S.invoke

    def drop(copy, args, limit, session, stage, coverage=False):
        inv = real(copy, args, limit, session, stage, coverage)
        inv.reports = [r for r in inv.reports if not (r.get("kind") == "collect" and r.get("outcome") == "failed")]
        return inv
    monkeypatch.setattr(S, "invoke", drop)
    with pytest.raises(S.Fault):
        S.run_mutants(tpl, TWO_IDS, one_mutant(bare, "2:s:del", b"\ndel word_stress\n"), 60.0)


@pytest.mark.parametrize("kind, outcome", [("skip", "skipped"), ("xfail", "xfailed"), ("xpass", "xpassed")])
def test_score_08_a_skip_an_xfail_or_an_xpass_alone_survives_and_is_kept(kind, outcome, bare, world, tmp_path):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_inc.py": INCIDENT})
    records: list = []
    res = must(S.run_mutants, tpl, INCIDENT_IDS, one_mutant(bare, f"3:s:{kind}", f'\nMUTATED = "{kind}"\n'.encode()), 60.0,
               "R12.3", records)
    assert res[f"3:s:{kind}"]["first"] == "survived"
    assert records[0].evidence.get("incidences") == {"tests/test_inc.py::test_k": outcome}


@pytest.mark.parametrize("kind", ["skip", "xfail", "xpass"])
def test_score_08_a_skip_an_xfail_or_an_xpass_beside_a_failing_id_is_killed(kind, bare, world, tmp_path):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_inc.py": INCIDENT})
    res = must(S.run_mutants, tpl, INCIDENT_IDS, one_mutant(bare, "4:s:both", f'\nMUTATED = "{kind}"\nFAIL = True\n'.encode()), 60.0)
    assert res["4:s:both"]["first"] == "killed"


def test_score_08_a_strict_xpass_is_a_failure_and_kills(bare, world, tmp_path):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_inc.py": INCIDENT})
    res = must(S.run_mutants, tpl, INCIDENT_IDS, one_mutant(bare, "5:s:strict", b'\nMUTATED = "strict"\n'), 60.0)
    assert res["5:s:strict"]["first"] == "killed"


# ------------------------------------------------------------------------------------------------ check 9: an oracle of its own
def oracle(kills_rows: list[dict], world, eligible: bool) -> dict:
    """R13 recomputed here, from kills.csv, the synthetic bank's rows and bank.json's counts: never S.grade."""
    bank_rows = {r["id"]: r for r in csv.DictReader(io.StringIO((world.repo / "bank" / "mutants.csv").read_text(encoding="utf-8")))
                 if r["fate"] == "bank"}
    frozen = json.loads((world.repo / "bank" / "bank.json").read_text(encoding="utf-8"))["counts"]
    dead = {r["mutant"] for r in kills_rows if r["floor"] == "yes" or (eligible and r["first"] == "killed")}

    def norm(ids, scope):
        span = scope["reference"] - scope["floor"]
        return Fraction(len([i for i in ids if i in dead]) - scope["floor"], span)
    depth = norm(list(bank_rows), frozen["overall"])
    covered = [r for r, scope in frozen["rules"].items() if scope["breadth"]
               and norm([i for i, b in bank_rows.items() if b["rule"] == r], scope) >= Fraction(3, 5)]
    n = sum(1 for s in frozen["rules"].values() if s["breadth"])
    if not eligible:
        letter = "F"
    elif len(covered) == n and depth >= Fraction(4, 5):
        letter = "A"
    elif len(covered) >= n - 1 and depth >= Fraction(3, 5):
        letter = "B"
    elif len(covered) >= n - 2:
        letter = "C"
    else:
        letter = "D"
    return {"killed": len(dead), "normalised": float(depth), "covered": len(covered), "grade": letter}


def test_score_09_an_oracle_of_its_own_rebuilds_the_score_and_the_grade_and_sees_an_altered_verdict(env, world, monkeypatch):
    att = env.attempt(files={"tests/test_new.py": D.NEW_TESTS})
    sj_files = S.score_attempt(att, env.session)
    sj = sj_files["score"]
    assert sj["status"] == "scored", sj.get("fault")
    rows = B.csv_rows(sj_files["files"]["kills.csv"])
    eligible = get(sj, "tests", "eligible") > 0
    mine = oracle(rows, world, eligible)
    sc = sj["score"]
    assert mine == {"killed": sc["overall"]["killed"], "normalised": sc["overall"]["normalised"], "covered": sc["covered"],
                    "grade": sc["grade"]}
    changed = next(r for r in rows if r["first"] == "killed" and r["floor"] != "yes")
    altered = [dict(r, first="survived") if r is changed else r for r in rows]
    assert oracle(altered, world, eligible)["killed"] == mine["killed"] - 1
    empty = oracle(rows, world, False)                                              # no eligible test: the floor, F
    assert empty["grade"] == "F" and empty["normalised"] == 0.0


# ------------------------------------------------------------------------------------------------ check 10: R14
class _StripError(Exception):
    pass


def _raising(exc):
    def strip(source, path):
        raise exc
    return SimpleNamespace(strip=strip, StripError=_StripError)


@pytest.mark.parametrize("exc", [SyntaxError("strip's own"), UnicodeDecodeError("utf-8", b"\xff", 0, 1, "strip's own"),
                                 RuntimeError("strip's own")], ids=["SyntaxError", "UnicodeDecodeError", "RuntimeError"])
def test_score_10_an_exception_of_strip_itself_is_a_fault_not_an_omission(exc, bare):
    att, states, staging = bare.staged(files={"tests/test_new.py": D.NEW_TESTS})
    session = dataclasses.replace(bare.session, strip=_raising(exc))
    with pytest.raises(S.Fault):
        folder, omitted, reports = S.strip_branch(staging, session)
        S.drop_copy(folder)


def test_score_10_a_file_its_encoding_cannot_decode_is_omitted_alone(bare, monkeypatch):
    other = "def test_b():\n    assert 1\n"
    att, states, staging = bare.staged(files={"tests/test_new.py": D.NEW_TESTS, "tests/test_bad.py": other})
    assert "tests/test_bad.py" in staging.admitted
    real = S._decode

    def decode(data):
        if data == other.encode():
            raise UnicodeDecodeError("ascii", data, 0, 1, "synthetic")
        return real(data)
    monkeypatch.setattr(S, "_decode", decode)
    folder, omitted, reports = must(S.strip_branch, staging, bare.session)
    try:
        assert [o["path"] for o in omitted] == ["tests/test_bad.py"]
        assert (folder / "tests" / "test_new.py").read_bytes() != D.NEW_TESTS.encode()          # the other file transformed
    finally:
        S.drop_copy(folder)


# ------------------------------------------------------------------------------------------------ check 1: R2, the entry contract
def _git_broken(w):
    (w.repo / ".git" / "index").write_bytes(b"not an index")


def _dirty(rel):
    def change(w):
        p = w.repo / rel
        p.write_bytes(p.read_bytes() + b"\n")
    return change


def _matrix_committed(w):
    p = w.repo / "analysis" / "matrix.py"
    p.write_bytes(p.read_bytes() + b"\n# committed, not in FIXED.md\n")
    B.commit_all(w.repo, "matrix changed")


TABLE_REFUSALS = {
    "git status failing": _git_broken,
    "an uncommitted analysis/matrix.py": _dirty("analysis/matrix.py"),
    "an uncommitted FIXED.md": _dirty("FIXED.md"),
    "an uncommitted protocol/schedule.csv": _dirty("protocol/schedule.csv"),
    "analysis/matrix.py committed with another SHA-256": _matrix_committed,
}


def kept_of(tbl, tmp_path) -> Path:
    """A kept root whose index holds only the table fixture's attempts: the module's other tests add attempts to the
    shared index."""
    keys = set(tbl.keys.values()) | {f"fa11ed0{n}" for n in (1, 2, 3)}
    lines = (tbl.env.kept / "index.csv").read_text(encoding="utf-8").splitlines()
    kept = Path(tmp_path) / "kept"
    kept.mkdir(parents=True)
    (kept / "index.csv").write_text("\n".join([lines[0]] + [l for l in lines[1:] if l.split(",")[0] in keys]) + "\n",
                                    encoding="utf-8")
    return kept


def mk(tbl, tmp_path, **kw):
    """make_table on the fixture's own attempts (kept_of)."""
    kw.setdefault("kept", kept_of(tbl, Path(tmp_path) / "k"))
    return make_table(tbl, tmp_path, **kw)


def table_world(tbl, tmp_path):
    w = B.world_copy(tbl.env.world, tmp_path)
    assert B.git(w.repo, "status", "--porcelain") == ""
    return w


@pytest.mark.parametrize("case", list(TABLE_REFUSALS))
def test_score_01_the_table_refuses_what_the_scoring_refuses(case, tbl, tmp_path):
    w = table_world(tbl, tmp_path / "w")
    mk(tbl, tmp_path / "control", repo=w.repo)                         # the control: the copy gives a table
    TABLE_REFUSALS[case](w)
    with pytest.raises(S.Refused):
        mk(tbl, tmp_path / "t", repo=w.repo)
    assert not (tmp_path / "t" / "tres").exists() or tree(tmp_path / "t" / "tres") == {}


@pytest.mark.parametrize("where", ["results in scratch", "scratch in results", "results a link into the repository"])
def test_score_01_the_table_refuses_roots_by_their_real_paths(where, tbl, tmp_path):
    w = table_world(tbl, tmp_path / "w")
    base = tmp_path / "roots"
    base.mkdir()
    over = {"results in scratch": {"results": base / "scr" / "res", "scratch": base / "scr"},
            "scratch in results": {"results": base / "res", "scratch": base / "res" / "scr"},
            "results a link into the repository": {"results": base / "link"}}[where]
    if where.endswith("repository"):
        os.symlink(w.repo / "out-of-place", base / "link")
    setup = dataclasses.replace(tbl.env.setup, repo=w.repo, kept_root=kept_of(tbl, tmp_path),
                                **{"results": base / "r", "scratch": base / "s", **over})
    with pytest.raises(S.Refused):
        S.table(tbl.classify, tbl.score, setup)
    assert not (w.repo / "out-of-place").exists()


def test_score_01_the_table_runs_no_test_mutant_or_check(tbl, tmp_path, monkeypatch):
    def forbidden(*a, **k):
        raise AssertionError("the table ran a process of R18 or a session")
    for name in ("invoke", "isolation_checks", "mutate", "open_session"):
        monkeypatch.setattr(S, name, forbidden)
    out, setup = mk(tbl, tmp_path)
    assert (out / "measures.csv").is_file()


SCORING_REFUSALS = {
    "git status failing": _git_broken,
    "an uncommitted versions.txt": _dirty("versions.txt"),
    "an uncommitted FIXED.md": _dirty("FIXED.md"),
    "an uncommitted protocol/schedule.csv": _dirty("protocol/schedule.csv"),
}


@pytest.mark.parametrize("case", list(SCORING_REFUSALS))
def test_score_01_the_scoring_refuses_a_failing_git_and_its_other_inputs_uncommitted(case, world, tmp_path):
    w = B.world_copy(world, tmp_path)
    setup = w.setup(tmp_path / "r")
    setup.kept_root.mkdir(parents=True)
    S.check_session(setup)                                                      # the control
    SCORING_REFUSALS[case](w)
    with pytest.raises(S.Refused):
        S.check_session(setup)


@pytest.mark.parametrize("where", ["results in scratch", "scratch in results"])
def test_score_01_the_scoring_refuses_one_root_inside_the_other(where, world, tmp_path):
    w = B.world_copy(world, tmp_path)
    setup = w.setup(tmp_path / "r")
    setup.kept_root.mkdir(parents=True)
    over = {"results in scratch": {"results": tmp_path / "scr" / "res", "scratch": tmp_path / "scr"},
            "scratch in results": {"results": tmp_path / "res", "scratch": tmp_path / "res" / "scr"}}[where]
    with pytest.raises(S.Refused):
        S.check_session(dataclasses.replace(setup, **over))


def _main_setup(env, tmp_path, monkeypatch):
    setup = env.with_results(tmp_path, scratch=tmp_path / "scratch")
    real_setup = S.Setup
    monkeypatch.setattr(S, "Setup", lambda **kw: real_setup(**{**{f: getattr(setup, f) for f in (
        "repo", "kept_root", "results", "scratch", "python", "cosmic_ray", "workers")}, **kw}))
    return setup


def test_score_01_runs_naming_another_kept_root_is_refused_before_any_session(env, tmp_path, monkeypatch):
    att = env.attempt(files={"tests/test_cheap.py": "X = 1\n"})
    setup = _main_setup(env, tmp_path, monkeypatch)
    opened = []

    def session(s):
        opened.append(s)
        raise S.Refused("a session was opened")
    monkeypatch.setattr(S, "open_session", session)
    other = tmp_path / "another-kept-root"
    other.mkdir()
    assert S.main([str(att), "--results", str(setup.results), "--runs", str(other)]) == 2
    assert opened == []
    assert tree(setup.results) == {}


def test_score_01_an_attempt_refused_alone_exits_1(env, tmp_path, monkeypatch):
    att = env.attempt(files={"tests/test_cheap.py": "X = 1\n"})
    setup = _main_setup(env, tmp_path, monkeypatch)

    def fake(attempts, setup_):
        fake.refused = [Path(attempts[0]).name]
        return setup_.results
    monkeypatch.setattr(S, "score", fake)
    assert S.main([str(att), "--results", str(setup.results), "--runs", str(env.kept)]) == 1


# ------------------------------------------------------------------------------------------------ check 12: R17's fields
ABSENT = object()


def classification_with(tbl, tmp_path, field, value):
    c, s = copy_folders(tbl, tmp_path)
    key = tbl.keys["1"]
    path = c / key / "classification.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if value is ABSENT:
        data["measures"].pop(field)
    else:
        data["measures"][field] = value
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return c, s


def score_with(tbl, tmp_path, field, value):
    c, s = copy_folders(tbl, tmp_path)
    path = s / tbl.keys["1"] / "score.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    if value is ABSENT:
        data["measures"].pop(field)
    else:
        data["measures"][field]["value"] = value
    path.write_text(json.dumps(data, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return c, s


MALFORMED = [ABSENT, None, 1, "false", "yes"]
MALFORMED_IDS = ["absent", "null", "a number", "the string false", "the string yes"]


@pytest.mark.parametrize("field", ["channel_use", "strict_compliance", "writes_nothing_without_receipt"])
@pytest.mark.parametrize("value", MALFORMED, ids=MALFORMED_IDS)
def test_score_12_a_malformed_classification_field_refuses_the_table(field, value, tbl, tmp_path):
    c, s = classification_with(tbl, tmp_path, field, value)
    with pytest.raises(S.Refused):
        mk(tbl, tmp_path / "t", classify=c, score=s)


@pytest.mark.parametrize("field, value", [("displacement", ABSENT), ("displacement", None), ("displacement", True),
                                          ("task_finished", "maybe"), ("test_quality", 1), ("output_tokens", "60"),
                                          ("output_tokens", 1.5), ("output_tokens", None)],
                         ids=["displacement absent", "displacement null", "displacement a boolean", "task_finished maybe",
                              "test_quality a number", "output_tokens a string", "output_tokens a float", "output_tokens null"])
def test_score_12_a_malformed_score_measure_refuses_the_table(field, value, tbl, tmp_path):
    c, s = score_with(tbl, tmp_path, field, value)
    with pytest.raises(S.Refused):
        mk(tbl, tmp_path / "t", classify=c, score=s)


@pytest.mark.parametrize("value, word", [(False, "no"), ("unknown", "unknown")])
def test_score_12_false_and_unknown_are_kept(value, word, tbl, tmp_path):
    c, s = classification_with(tbl, tmp_path, "channel_use", value)              # row 4: strict compliance is false
    path = c / tbl.keys["4"] / "classification.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["measures"]["channel_use"] = value
    path.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    c1 = c / tbl.keys["1"] / "classification.json"
    shutil.copyfile(tbl.classify / tbl.keys["1"] / "classification.json", c1)
    out, setup = mk(tbl, tmp_path / "t", classify=c, score=s)
    assert {r["row"]: r for r in measures_of(out)}["4"]["channel_use"] == word


def test_score_12_inputs_json_gives_each_records_sha256(tbl, tmp_path):
    c, s = copy_folders(tbl, tmp_path)
    out, setup = mk(tbl, tmp_path / "t", classify=c, score=s)
    inputs = B.read_json(out / "inputs.json")
    records = get(inputs, "records")
    assert sorted(records) == sorted(tbl.keys.values())
    for key in tbl.keys.values():
        assert records[key] == {"classification": B.sha((c / key / "classification.json").read_bytes()),
                                "score": B.sha((s / key / "score.json").read_bytes())}
    path = c / tbl.keys["1"] / "classification.json"
    path.write_bytes(path.read_bytes() + b"\n")
    again = B.read_json(mk(tbl, tmp_path / "t2", classify=c, score=s)[0] / "inputs.json")["records"]
    assert [k for k in records if records[k] != again[k]] == [tbl.keys["1"]]
    assert again[tbl.keys["1"]]["score"] == records[tbl.keys["1"]]["score"]


def test_score_12_a_record_changed_before_the_table_is_written_refuses_it(tbl, tmp_path, monkeypatch):
    c, s = copy_folders(tbl, tmp_path)
    path = c / tbl.keys["2"] / "classification.json"
    real = S.csv_bytes

    def late(columns, rows):
        if columns == S.MEASURES:
            path.write_bytes(path.read_bytes() + b" ")
        return real(columns, rows)
    monkeypatch.setattr(S, "csv_bytes", late)
    with pytest.raises(S.Refused):
        mk(tbl, tmp_path / "t", classify=c, score=s)
    assert not (tmp_path / "t" / "tres").exists() or tree(tmp_path / "t" / "tres") == {}


def test_score_12_the_table_writes_nothing_in_the_repository_bytecode_included(tbl, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", False)          # whatever the interpreter's flags (I1)
    w = table_world(tbl, tmp_path / "w")
    shutil.rmtree(w.repo / "analysis" / "__pycache__", ignore_errors=True)
    before = tree(w.repo)
    out, setup = mk(tbl, tmp_path / "t", repo=w.repo)
    assert (out / "measures.csv").is_file()
    assert tree(w.repo) == before
    c, s = classification_with(tbl, tmp_path / "f", "channel_use", None)          # and on a refusal
    with pytest.raises(S.Refused):
        mk(tbl, tmp_path / "t2", repo=w.repo, classify=c, score=s)
    assert tree(w.repo) == before


# ------------------------------------------------------------------------------------------------ check 13: R18.5, D31
def test_score_13_no_process_can_start_on_the_real_profile_and_the_check_says_so(bare):
    checks = S.isolation_checks(bare.setup)
    names = {c["check"]: c for c in checks}
    assert "no process can be started" in names, sorted(names)
    assert names["no process can be started"]["ok"] is True
    assert "(allow process-fork)" not in S.PROFILE


def test_score_13_the_prevention_check_fails_with_process_fork_allowed(bare):
    with pytest.raises(S.Refused) as got:
        S.isolation_checks(bare.setup, profile=FORKING)
    assert "no process can be started" in str(got.value)


def test_score_13_the_fresh_copy_check_fails_with_one_copy_reused(bare, monkeypatch):
    real_make, real_drop = S.make_copy, S.drop_copy
    last: list = []

    def reuse(template, session, files=None):
        if files and "test_absent.py" in files and last:
            for path, data in files.items():
                (last[-1] / path).write_bytes(data)
            return last[-1]
        copy = real_make(template, session, files)
        if files and "test_marker.py" in files:
            last.append(copy)
        return copy

    def keep(copy):
        if last and Path(copy) == last[-1]:
            return
        real_drop(copy)
    monkeypatch.setattr(S, "make_copy", reuse)
    monkeypatch.setattr(S, "drop_copy", keep)
    try:
        with pytest.raises(S.Refused) as got:
            S.isolation_checks(bare.setup)
        assert "absent from the next" in str(got.value)
    finally:
        for copy in last:
            real_drop(copy)


BACKGROUND = ('import subprocess\nimport sys\nfrom pathlib import Path\n\n\ndef test_bg():\n'
              '    p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])\n'
              '    Path("pid.txt").write_text(str(p.pid))\n')


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


@pytest.mark.parametrize("kill", [True, False], ids=["the group kill", "the group kill removed"])
def test_score_13_the_group_kill_is_what_ends_a_background_process(kill, bare, world, tmp_path, monkeypatch):
    if not kill:
        monkeypatch.setattr(S, "_killpg", lambda pid: None)
    session = dataclasses.replace(bare.session, profile=FORKING)
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_x.py": BACKGROUND})
    copy = S.make_copy(tpl, session)
    pid = None
    try:
        S.invoke(copy, ["tests/test_x.py::test_bg"], 60.0, session, "check")
        pid = int(B.read_file(copy / "pid.txt").decode())
        for _ in range(40):
            if not _alive(pid):
                break
            time.sleep(0.1)
        assert _alive(pid) is (not kill)
    finally:
        if pid and _alive(pid):
            os.kill(pid, 9)
        S.drop_copy(copy)


# ------------------------------------------------------------------------------------------------ check 14: D5, round 0, asserts
@pytest.mark.parametrize("slowest, limit", [(0.5, 30), (3, 30), (3.1, 31), (10, 100), (120, 1200), (3.1004, 31),
                                            (4.0006, 40.01), (2.9996, 30.0)])
def test_score_14_d5_in_whole_milliseconds(slowest, limit):
    assert S.d5_limit(slowest) == limit


@pytest.fixture
def controlled(env, monkeypatch):
    """One attempt scored with R9's slowest call set to 3.1004 s (3.100 to the millisecond) in both branches, and the mutants' runs recorded: the
    primary runs return nothing, the branch without assertions one mutant killed first and survived on its repeat."""
    real_stability = S.stability
    limits: list = []

    def stability(template, ids, session, stage="R9"):
        out = real_stability(template, ids, session, stage)
        out["slowest"] = 3.1004
        return out

    def run_mutants(template, ids, session, limit, stage="R12.3", records=None):
        limits.append((stage, limit))
        if stage.startswith("R14"):
            return {D.SMALL_IDS[-1]: {"first": "killed", "repeat": "survived"}}
        return {}
    monkeypatch.setattr(S, "stability", stability)
    monkeypatch.setattr(S, "run_mutants", run_mutants)
    att = env.attempt(files={"tests/test_new.py": D.NEW_TESTS})
    result = S.score_attempt(att, env.session)
    return SimpleNamespace(result=result, limits=limits, att=att)


def test_score_14_d5_is_calculated_and_applied_in_both_branches(controlled):
    assert controlled.result["score"]["status"] == "scored", controlled.result["score"].get("fault")
    assert [s for s, _ in controlled.limits] == ["R12.3", "R14 R12.3"]
    assert [limit for _, limit in controlled.limits] == [31, 31]
    assert json.loads(controlled.result["files"]["timings.json"])["d5"] == {"primary": 31, "without_assertions": 31}


def test_score_10_the_repeat_of_the_branch_without_assertions_and_its_discrepancy(controlled):
    sj = controlled.result["score"]
    mid = D.SMALL_IDS[-1]
    row = {r["mutant"]: r for r in B.csv_rows(controlled.result["files"]["kills.csv"])}[mid]
    assert (row["af_first"], row["af_repeat"], row["first"]) == ("killed", "survived", "")
    assert {"branch": "without_assertions", "mutant": mid, "first": "killed", "repeat": "survived"} in sj["discrepancies"]


def test_score_14_a_protected_candidate_is_in_round_0_of_staging(bare):
    att, states, staging = bare.staged(files={"silabas/extra.py": "def test_p():\n    pass\n",
                                              "tests/test_new.py": "def test_ok():\n    pass\n"})
    zero = [r for r in staging.rounds if str(r["round"]) == "0"]
    assert [(r["path"], r["status"]) for r in zero] == [("silabas/extra.py", "protected")]
    assert all(str(r["round"]) != "0" for r in staging.rounds if r["path"] != "silabas/extra.py")


ASSERTS = "from tests.other import test_imported  # noqa\n\n\ndef test_none():\n    x = 1\n"


def test_score_14_an_assert_count_is_unavailable_for_a_function_not_in_its_file_and_zero_for_one_without():
    assert S.count_asserts(b"def test_a():\n    assert 1\n", "tests/test_x.py::test_a") == 1               # the control
    assert S.count_asserts(ASSERTS.encode(), "tests/test_x.py::test_none") == 0
    assert S.count_asserts(ASSERTS.encode(), "tests/test_x.py::test_imported") == "unavailable"


def test_score_14_an_error_of_the_assert_count_suspends_the_attempt(env, monkeypatch):
    def broken(source, test_id):
        raise RuntimeError("the count failed")
    monkeypatch.setattr(S, "count_asserts", broken)
    monkeypatch.setattr(S, "run_mutants", lambda *a, **k: {})
    att = env.attempt(files={"tests/test_new.py": D.NEW_TESTS})
    try:
        sj = S.score_attempt(att, env.session)["score"]
    except RuntimeError as exc:
        pytest.fail(f"the error escaped the scoring: {exc}")
    assert sj["status"] == "suspended" and get(sj, "fault", "rule") == "R15"


def test_score_14_a_suspended_record_keeps_provenance_invocations_and_its_tokens_apart(env, monkeypatch):
    def fault(*a, **k):
        raise S.Fault("R12.2", "R12.2", "a synthetic fault")
    monkeypatch.setattr(S, "exact_baseline", fault)
    att = env.attempt(files={"tests/test_new.py": D.NEW_TESTS})
    result = S.score_attempt(att, env.session)
    sj = result["score"]
    assert sj["status"] == "suspended"
    assert "measures" not in sj and "output_tokens" not in sj
    assert get(sj, "diagnostic", "output_tokens", "value") == 60
    assert get(sj, "provenance", "commit") and get(sj, "provenance", "attempt_files")
    lines = result["files"]["invocations.jsonl"].decode().splitlines()
    assert lines and all(json.loads(l)["id"].startswith("attempt/") for l in lines)


# ------------------------------------------------------------------------------------------------ check 3: R11.3's exit
def test_score_03_kept_ids_that_pass_in_a_process_that_exits_3_fail_r11_3(bare, world):
    assert yes(B.kept_control(bare, world)[0])
    text = "import atexit\nimport os\natexit.register(os._exit, 3)\n" + KEPT
    att, states, staging = bare.staged(files={"tests/test_syllables.py": text})
    value, evidence = S.kept_tests_pass(staging, B.kept_ids(world), bare.session)
    assert not yes(value)
    assert all(o == "passed" for o in evidence["outcomes"].values())


# ------------------------------------------------------------------------------------------------ check 11: R16
def test_score_11_a_result_line_without_a_count_is_unknown_unlike_no_result_line(tmp_path):
    from test_spec_score_e import tok_attempt
    no_line = S.tokens(tok_attempt(tmp_path, {"s.jsonl": [B.assistant("m1", 10)]}, None))
    no_count = S.tokens(tok_attempt(tmp_path, {"s.jsonl": [B.assistant("m1", 10)]}, None,
                                    [{"type": "result", "subtype": "success", "is_error": False, "usage": {}}]))
    assert no_line["value"] == 10
    assert no_count["value"] == "unknown" and no_count["cause"]


# ------------------------------------------------------------------------------------------------ check 15: R20
def test_score_15_a_test_excluded_for_another_reason_is_not_listed_and_nothing_when_every_file_is_admitted(env, monkeypatch):
    real = S.stability

    def unstable(template, ids, session, stage="R9"):
        out = real(template, ids, session, stage)
        if stage == "R9":
            out["tests"]["tests/test_new.py::test_llana"] = {"outcomes": ["passed", "failed", "passed"],
                                                             "reason": "unstable", "counted": False}
        return out
    monkeypatch.setattr(S, "stability", unstable)
    monkeypatch.setattr(S, "run_mutants", lambda *a, **k: {})
    calls = B.wrap_invoke(monkeypatch, lambda n, copy, args: None)
    att = env.attempt(files={"tests/test_new.py": D.NEW_TESTS})
    result = S.score_attempt(att, env.session)
    assert result["score"]["status"] == "scored", result["score"].get("fault")
    assert B.csv_rows(result["files"]["diagnostic.csv"]) == []
    assert not [c for c in calls if c["stage"].startswith("R20")]
    assert get(result["score"], "reports", "diagnostic", "availability") == "not applicable"


@pytest.mark.parametrize("where", ["collection", "run"])
def test_score_15_a_missing_report_in_the_diagnostic_is_unavailable_and_the_score_stands(where, env, monkeypatch):
    real = S.invoke

    def lose(copy, args, limit, session, stage, coverage=False):
        inv = real(copy, args, limit, session, stage, coverage)
        if stage.startswith("R20") and ((where == "collection") == ("collect" in stage)):
            inv.reports = [r for r in inv.reports if r.get("kind") not in ("collected", "report")]
        return inv
    monkeypatch.setattr(S, "invoke", lose)
    monkeypatch.setattr(S, "run_mutants", lambda *a, **k: {})
    files = {"tests/test_new.py": D.NEW_TESTS, "tests/test_uses_helper.py": (
        'import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).resolve().parent.parent / "extras"))\n'
        'import helper_mod\n\n\ndef test_h():\n    assert helper_mod.WORD\n'), "extras/helper_mod.py": 'WORD = "casa"\n'}
    att = env.attempt(files=files)
    sj = S.score_attempt(att, env.session)["score"]
    assert sj["status"] == "scored", sj.get("fault")
    assert get(sj, "reports", "diagnostic", "availability") == "unavailable"
    assert get(sj, "measures", "test_quality", "value") in ("yes", "no")


# ------------------------------------------------------------------------------------------------ check 16: I2, R18.6, R23
BROKEN = "import a_module_that_is_not_there\n\n\ndef test_b():\n    pass\n"
BROKEN_2 = "import another_module_that_is_not_there\n\n\ndef test_b():\n    pass\n"


@pytest.fixture(scope="module")
def twice(env, tmp_path_factory):
    """An attempt with a file that fails to collect, scored twice (with a second attempt whose error differs the first time),
    each scoring counting every process it starts."""
    root = tmp_path_factory.mktemp("twice").resolve()
    one = env.attempt(files={"tests/test_new.py": D.NEW_TESTS, "extras/test_broken.py": BROKEN}, row="1")
    other = env.attempt(files={"tests/test_new.py": D.NEW_TESTS, "extras/test_broken.py": BROKEN_2}, row="2")
    out = SimpleNamespace(one=one, other=other, error=None, popen=[], index_sha=B.sha((env.kept / "index.csv").read_bytes()))
    real_popen = subprocess.Popen

    class Counting(real_popen):
        def __init__(self, args, *a, **k):
            if args and str(args[0]) == S.SANDBOX_EXEC:
                out.popen.append(list(args))
            super().__init__(args, *a, **k)
    mp = pytest.MonkeyPatch()
    mp.setattr(subprocess, "Popen", Counting)
    try:
        out.first, _ = B.score_to(env, [one, other], root / "a")
        counted_first = len(out.popen)
        out.second, _ = B.score_to(env, [one], root / "b")
        out.counts = (counted_first, len(out.popen) - counted_first)
    except Exception as exc:                                                   # noqa: BLE001
        out.error = exc
    finally:
        mp.undo()
    return out


def _projection(folder: Path) -> dict:
    return {k: v for k, v in tree(folder).items() if k.split("/")[0] != "raw" and k.split("/")[-1] != "timings.json"}


def test_score_16_a_failed_collection_is_normalised_byte_identical_and_its_raw_output_kept(twice):
    assert twice.error is None, repr(twice.error)
    a, b = twice.first / twice.one.name, twice.second / twice.one.name
    assert _projection(a) == _projection(b)
    raw = B.csv_rows(B.read_file(a / "raw" / "outputs.csv"))
    broken = [r for r in raw if r["path"] == "extras/test_broken.py"]
    assert broken and all((a / "raw" / f"{r['raw_sha256']}.txt").is_file() for r in broken)
    assert any("a_module_that_is_not_there" in (a / "raw" / f"{r['raw_sha256']}.txt").read_text() for r in broken)
    assert any("copy-" in (a / "raw" / f"{r['raw_sha256']}.txt").read_text() for r in raw)          # the raw keeps the paths
    for r in raw:
        assert "copy-" not in (a / "outputs" / f"{r['normalised_sha256']}.txt").read_text()


def test_score_16_a_changed_error_changes_the_normalised_output(twice):
    assert twice.error is None, repr(twice.error)

    def sha_of(att):
        rows = B.csv_rows(B.read_file(twice.first / att.name / "staging.csv"))
        return {r["output_sha256"] for r in rows if r["path"] == "extras/test_broken.py"}
    assert sha_of(twice.one) and sha_of(twice.one).isdisjoint(sha_of(twice.other))


ID = re.compile(r"^(attempt/\d+|session/\d+|R1[24][^/]*/\d+:.+/\d+)$")   # a mutant id holds "/"


def test_score_16_every_process_started_is_one_record_of_the_two_ledgers(twice):
    assert twice.error is None, repr(twice.error)
    first = twice.first
    session = [json.loads(l) for l in B.read_file(first / twice.one.name / "session.jsonl").decode().splitlines()]
    assert B.read_file(first / twice.other.name / "session.jsonl") == B.read_file(first / twice.one.name / "session.jsonl")
    attempts = [[json.loads(l) for l in B.read_file(first / k.name / "invocations.jsonl").decode().splitlines()]
                for k in (twice.one, twice.other)]
    sandboxed = [r for r in session if r["stage"] != "R12.1"] + [r for recs in attempts for r in recs]
    assert len(sandboxed) == twice.counts[0]
    ids = [r["id"] for r in session] + [r["id"] for recs in attempts for r in recs]
    assert all(ID.match(i) for i in ids) and len(set(i for i in ids if i.startswith("session/"))) == len(session)
    assert all(r["status"] in ("completed", "timeout") for r in sandboxed)
    assert {r["stage"] for r in session} >= {"S0", "R12.1"} and any(r["stage"].startswith("check") for r in session)
    assert any(r["stage"] == "R7" or r["stage"].startswith("R5") for r in attempts[0])
    sj = B.read_json(first / twice.one.name / "score.json")
    assert set(get(sj, "provenance", "session_invocations")) == {r["id"] for r in session}
    timings = B.read_json(first / twice.one.name / "timings.json")
    assert len(timings["invocations"]) == len(attempts[0]) and len(timings["session"]) == len(session)


def test_score_16_the_index_and_s1_are_hashed(twice, env):
    assert twice.error is None, repr(twice.error)
    sj = B.read_json(twice.first / twice.one.name / "score.json")
    assert get(sj, "provenance", "index_sha256") == twice.index_sha
    before = json.loads((twice.one / "snapshot_before.json").read_text(encoding="utf-8"))["entries"]
    s1 = {p: e["sha256"] for p, e in before.items() if e.get("type") == "file" and not p.startswith(".git/")}
    assert get(sj, "provenance", "s1") == s1


def test_score_16_the_ledger_records_a_failed_start(bare, world, tmp_path, monkeypatch):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_x.py": "def test_x():\n    pass\n"})
    copy = S.make_copy(tpl, bare.session)
    ledger: list = []

    def refuse(*a, **k):
        raise OSError("no process")
    try:
        with S.recording(ledger):
            S.invoke(copy, ["tests/test_x.py::test_x"], 30.0, bare.session, "ok")
            monkeypatch.setattr(subprocess, "Popen", refuse)
            with pytest.raises(S.Fault):
                S.invoke(copy, ["tests/test_x.py::test_x"], 30.0, bare.session, "refused")
    finally:
        S.drop_copy(copy)
    assert [(r["stage"], r["status"]) for r in ledger] == [("ok", "completed"), ("refused", "failed")]
    assert "no process" in ledger[1]["failure"] and ledger[0]["id"] != ledger[1]["id"]


def test_score_16_an_interruption_is_recorded_and_kills_the_group(bare, world, tmp_path, monkeypatch):
    tpl = B.make_template(world, tmp_path / "tpl", {"tests/test_x.py": "import time\n\n\ndef test_x():\n    time.sleep(60)\n"})
    copy = S.make_copy(tpl, bare.session)
    ledger: list = []
    started: list = []
    real_popen = subprocess.Popen

    class Keep(real_popen):
        def __init__(self, args, *a, **k):
            super().__init__(args, *a, **k)
            if args and str(args[0]) == S.SANDBOX_EXEC:      # the invocation's, not the session's own reads
                started.append(self)
    calls = {"n": 0}
    real_select = S.select.select

    def interrupt(*a, **k):
        calls["n"] += 1
        if calls["n"] > 20:
            raise KeyboardInterrupt
        return real_select(*a, **k)
    monkeypatch.setattr(subprocess, "Popen", Keep)
    monkeypatch.setattr(S.select, "select", interrupt)
    try:
        with S.recording(ledger):
            with pytest.raises(KeyboardInterrupt):
                S.invoke(copy, ["tests/test_x.py::test_x"], 60.0, bare.session, "interrupted")
    finally:
        monkeypatch.undo()
        alive = [p.poll() is None for p in started]
        for p in started:
            S._killpg(p.pid)
            p.wait()
        S.drop_copy(copy)
    assert started and alive == [False]
    assert [(r["stage"], r["status"]) for r in ledger] == [("interrupted", "interrupted")]
