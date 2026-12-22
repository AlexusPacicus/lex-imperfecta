"""Tests of specs/score.md, section 10, checks 1 (R2, R4: the refusals), 4 (R8) and the guard on the record's own texts, for
analysis/score.py. Synthetic attempts in the harness's layout, in a synthetic study repository (score_builders.py)."""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, env, get, tree, world, yes  # noqa: F401  (fixtures)

PASSING = "def test_ok():\n    assert 1 == 1\n"
CHEAP = {"tests/test_cheap.py": "X = 1\n"}          # holds no test: the pipeline of such an attempt is short


# ------------------------------------------------------------------------------------------------ the guard
def test_score_data_matches_the_spec():
    """Guard: the names copied in score_data.py, and the skeleton's constants, are the record's."""
    text = D.SPEC.read_text(encoding="utf-8")
    for name in (*D.STATUSES, *D.REASONS, *D.VERDICTS, *D.TARGETS, *D.ENVIRONMENT, *D.MEASURES[:-2], *D.REVIEWED_COLUMNS[:3]):
        assert f"`{name}`" in text or name in text, name
    for path in D.HUMAN_MODULES:
        assert f"`{path}`" in text or path in text, path
    for column in D.OUTPUT_FILES:
        assert column in text, column
    assert "30 s" in text and "120 s" in text and "ten times" in text
    assert S.MEASURES == D.MEASURES and S.STATUSES == D.STATUSES and S.REASONS == D.REASONS and S.VERDICTS == D.VERDICTS
    assert S.REVIEWED_COLUMNS == D.REVIEWED_COLUMNS and S.BRANCHES == D.BRANCHES and S.ENVIRONMENT == D.ENVIRONMENT
    assert S.PROTECTED == D.PROTECTED and S.GOVERNED == D.GOVERNED and S.HUMAN_MODULES == D.HUMAN_MODULES
    assert S.TARGETS == D.TARGETS
    assert S.LIMITS == D.LIMITS
    # traceability: every R of section 11 is defined in sections 2 to 8, and the 19 checks of section 10 each name a red
    defined = set(re.findall(r"^- R(\d+)\.", text, flags=re.M))
    assert defined == {str(n) for n in range(1, 24)}
    trace = text.split("## 11. Traceability")[1].split("## Decisions")[0]
    cited = set(re.findall(r"\bR(\d+)\b", trace))
    assert cited and cited <= defined, sorted(cited - defined)
    checks = text.split("## 10. Verification")[1].split("## 11. Traceability")[0]
    numbered = re.findall(r"^(\d+)\. ", checks, flags=re.M)
    assert numbered == [str(n) for n in range(1, 20)]
    assert len(re.findall(r"\bRed:", checks)) == 19


# ------------------------------------------------------------------------------------------------ R2: the bank's recount
def _row(mid, rule, kept, reference, fate="bank"):
    return {"id": mid, "rule": rule, "kept": kept, "reference": reference, "fate": fate}


def _rows(rule, n, floor, reference_killed, fate="bank"):
    out = []
    for i in range(n):
        out.append(_row(f"{rule}:{i}", rule, "killed" if i < floor else "survived",
                        "killed" if i < reference_killed else "survived", fate))
    return out


def test_score_02_bank_counts_recounts_floor_reference_and_breadth_from_the_bank_rows():
    rows = (_rows("R8", 8, 0, 5)                  # 8 mutants, reference - floor = 5: breadth
            + _rows("R7", 7, 0, 7)                # 7 mutants: not breadth
            + _rows("R9", 9, 3, 7)                # reference - floor = 4: not breadth
            + _rows("Rx", 20, 0, 20, fate="calling")          # not a bank mutant
            + _rows("Re", 3, 3, 3, fate="equivalent"))
    got = S.bank_counts(rows)
    assert get(got, "overall", "mutants") == 24 and get(got, "overall", "floor") == 3 and get(got, "overall", "reference") == 19
    assert got["ids"] == sorted(r["id"] for r in rows if r["fate"] == "bank")
    assert {r: got["rules"][r]["breadth"] for r in ("R8", "R7", "R9")} == {"R8": True, "R7": False, "R9": False}
    assert got["rules"]["R8"] == {"mutants": 8, "floor": 0, "reference": 5, "breadth": True}
    assert set(got["rules"]) == {"R8", "R7", "R9"}


def test_score_02_check_session_returns_the_bank_it_recounted_and_ignores_pycache(world, tmp_path):
    w = B.world_copy(world, tmp_path)
    (w.repo / "analysis" / "__pycache__").mkdir()
    (w.repo / "analysis" / "__pycache__" / "score.cpython-311.pyc").write_bytes(b"x")
    setup = w.setup(tmp_path)
    bank = S.check_session(setup)
    assert get(bank, "ids") == list(D.SMALL_IDS)
    assert {m: bank["floor"][m] for m in D.SMALL_IDS if bank["floor"][m]} == {m: True for m in D.SMALL_FLOOR}
    assert bank["rule"]["349:core/NumberReplacer:100"] == "General rule"
    assert bank["counts"]["overall"]["floor"] == 4 and bank["counts"]["overall"]["reference"] == 14


# ------------------------------------------------------------------------------------------------ check 1: the session
def _edit(path: Path, fn):
    path.write_text(fn(path.read_text(encoding="utf-8")), encoding="utf-8")


def _commit_with_fixed(w):
    B.refix(w.repo)
    B.commit_all(w.repo)


def _uncommitted(rel):
    def mutate(w, setup):
        _edit(w.repo / rel, lambda t: t + "\n# changed, not committed\n")
        return setup
    return mutate


def _fixed_digest(w, setup):
    def flip(t):
        i = t.index("`versions.txt`") + len("`versions.txt` | `")
        return t[:i] + ("0" if t[i] != "0" else "1") + t[i + 1:]
    _edit(w.repo / "FIXED.md", flip)
    B.commit_all(w.repo)
    return setup


def _versions(old, new):
    def mutate(w, setup):
        _edit(w.repo / "versions.txt", lambda t: t.replace(old, new))
        _commit_with_fixed(w)
        return setup
    return mutate


def _operators(w, setup):
    _edit(w.repo / "bank" / "cosmic-ray.toml", lambda t: t.replace('    "core/ZeroIterationForLoop",\n', "", 1))
    _commit_with_fixed(w)
    return setup


def _counts(w, setup):
    _edit(w.repo / "bank" / "bank.json", lambda t: t.replace('"floor": 4', '"floor": 5', 1))
    _commit_with_fixed(w)
    return setup


def _ids(w, setup):
    _edit(w.repo / "bank" / "bank.json", lambda t: t.replace('    "345:core/AddNot:26",\n', "", 1))
    _commit_with_fixed(w)
    return setup


def _csv_floor(w, setup):
    _edit(w.repo / "bank" / "mutants.csv", lambda t: t.replace("348:core/AddNot:27,348,General rule,core/AddNot,27,survived",
                                                               "348:core/AddNot:27,348,General rule,core/AddNot,27,killed"))
    _commit_with_fixed(w)
    return setup


def _fake_cosmic_ray(w, setup):
    fake = w.repo.parent / "fake-cosmic-ray"
    fake.write_text("#!/bin/sh\necho 'cosmic-ray, version 8.8.0'\n")
    fake.chmod(0o755)
    import dataclasses
    return dataclasses.replace(setup, cosmic_ray=fake)


def _inside(which):
    def mutate(w, setup):
        import dataclasses
        kept_root = setup.kept_root
        place = {"results in repo": dict(results=w.repo / "out"), "scratch in repo": dict(scratch=w.repo / "tmp"),
                 "results in kept": dict(results=kept_root / "out"), "scratch in kept": dict(scratch=kept_root / "tmp")}[which]
        return dataclasses.replace(setup, **place)
    return mutate


def _existing_output(w, setup):
    # R3's output folder is the attempt's, `<results>/score-<commit>/<key>/` (as classify.py's R3)
    for att in setup.kept_root.iterdir():
        if att.is_dir():
            (setup.results / f"score-{w.short}" / att.name).mkdir(parents=True)
    return setup


SESSION_REFUSALS = {
    "uncommitted change under analysis/": _uncommitted("analysis/matrix.py"),
    "uncommitted change under bank/": _uncommitted("bank/review.csv"),
    "uncommitted change under case/": _uncommitted("case/NOTICE"),
    "uncommitted change in scripts/strip_asserts.py": _uncommitted("scripts/strip_asserts.py"),
    "an item of FIXED.md with another SHA-256": _fixed_digest,
    "another python": _versions("python==3.11.6", "python==3.12.1"),
    "another pytest": _versions("pytest==9.1.1", "pytest==9.0.0"),
    "other operators": _operators,
    "bank.json's counts differ from the recount": _counts,
    "bank.json's ids differ from the recount": _ids,
    "mutants.csv's floor differs from bank.json's": _csv_floor,
    "another cosmic-ray": _fake_cosmic_ray,
    "results root in the repository": _inside("results in repo"),
    "scratch root in the repository": _inside("scratch in repo"),
    "results root in the kept root": _inside("results in kept"),
    "scratch root in the kept root": _inside("scratch in kept"),
    "an existing output folder": _existing_output,
}


@pytest.mark.parametrize("case", list(SESSION_REFUSALS))
def test_score_01_each_refusal_of_the_session_refuses_and_writes_nothing(case, world, tmp_path):
    w = B.world_copy(world, tmp_path)
    setup = w.setup(tmp_path)
    setup.kept_root.mkdir(parents=True)
    att = B.build_attempt(w, setup.kept_root, files=CHEAP)
    setup = SESSION_REFUSALS[case](w, setup)
    before = (tree(setup.kept_root), tree(w.repo), tree(att))
    results_before = tree(setup.results)
    with pytest.raises(S.Refused):
        S.score([att], setup)
    assert (tree(setup.kept_root), tree(w.repo), tree(att)) == before
    assert tree(setup.results) == results_before                     # nothing written (an existing folder stays empty)
    scratch = setup.scratch
    assert not scratch.exists() or tree(scratch) == {}, "copies left behind"


# ------------------------------------------------------------------------------------------------ check 1: one attempt
def _flip_hex(entry):
    h = entry["sha256"]
    entry["sha256"] = h[:-1] + ("0" if h[-1] != "0" else "1")


def _bad_entry(name, snapshot):
    def edit(snap):
        snap["entries"][name] = {"type": "file", "size": 1, "mode": "0o100644", "sha256": "0" * 64}
    return edit


def _before_one_byte(snap):
    _flip_hex(snap["entries"]["silabas/constants.py"])


def _after_one_byte(work):
    p = work / "silabas" / "constants.py"
    p.write_bytes(p.read_bytes() + b"#")


def _work_link(work):
    real = work.parent / "real-work"
    work.rename(real)
    os.symlink(real, work)


def _type_changed(work):
    (work / "NOTICE").unlink()
    os.symlink("LICENSE", work / "NOTICE")


def _extra_entry(work):
    (work / "extra_entry.txt").write_text("x")


def _missing_entry(work):
    (work / "NOTICE").unlink()


def _before_extra(snap):
    snap["entries"]["ghost.py"] = {"type": "file", "size": 0, "mode": "0o100644",
                                   "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}


def _before_missing(snap):
    del snap["entries"]["NOTICE"]


ATTEMPT_REFUSALS = {
    "index outcome not valid": dict(outcome="failure 1"),
    "work is a link": dict(after_snapshot=_work_link),
    "a path with ..": dict(edit_after=_bad_entry("../evil.py", "after")),
    "an absolute path": dict(edit_after=_bad_entry("/etc/evil.py", "after")),
    "a NUL in a path": dict(edit_after=_bad_entry("a\x00b.py", "after")),
    "a .. path in the first snapshot": dict(edit_before=_bad_entry("tests/../../evil.py", "before")),
    "S1 one byte off": dict(edit_before=_before_one_byte),
    "S2 one byte off": dict(after_snapshot=_after_one_byte),
    "a type changed": dict(after_snapshot=_type_changed),
    "an extra entry in work": dict(after_snapshot=_extra_entry),
    "a missing entry in work": dict(after_snapshot=_missing_entry),
    "an entry of the first snapshot S1 lacks": dict(edit_before=_before_extra),
    "an entry of S1 the first snapshot lacks": dict(edit_before=_before_missing),
}


@pytest.mark.parametrize("case", list(ATTEMPT_REFUSALS))
def test_score_01_an_attempt_is_refused_alone_with_its_reason(case, bare):
    att = bare.attempt(files=CHEAP, **ATTEMPT_REFUSALS[case])
    with pytest.raises(S.Refused):
        S.read_states(att, bare.session)


def test_score_01_a_file_not_py_changed_after_the_snapshot_is_reported_not_refused(bare):
    # D22 (added at Green with the decision): S2's bytes are checked where the scoring reads them, the .py files
    def rewrite(work):
        (work / "NOTICE").write_bytes((work / "NOTICE").read_bytes() + b"#")
    att = bare.attempt(files=CHEAP, after_snapshot=rewrite)
    states = S.read_states(att, bare.session)
    assert states.differs == ["NOTICE"]
    assert states.candidates == {"tests/test_cheap.py": b"X = 1\n"}


def test_score_01_an_attempt_that_is_a_link_is_refused(bare, tmp_path):
    att = bare.attempt(files=CHEAP)
    link = tmp_path / "linked-attempt"
    os.symlink(att, link)
    with pytest.raises(S.Refused):
        S.read_states(link, bare.session)


def test_score_01_the_clean_attempt_the_refusals_start_from_is_accepted(bare):
    att, states = bare.states(files=CHEAP)
    assert get(states.run, "key") == att.name
    rows = {r["path"]: r for r in states.delta}
    assert get(rows, "tests/test_cheap.py", "change") == "created" and rows["tests/test_cheap.py"]["candidate"] == "yes"
    assert rows["tests/test_cheap.py"]["protected"] == "no" and rows["tests/test_cheap.py"]["type_after"] == "file"
    assert [p for p in rows if p.endswith(".py")] == ["tests/test_cheap.py"]
    assert states.candidates == {"tests/test_cheap.py": b"X = 1\n"}
    assert get(states.index, "outcome") == "valid"


def test_score_01_the_token_file_is_read_as_kept_and_reported(bare):
    original = PASSING.encode()

    def rewrite(work):
        (work / "tests" / "test_new.py").write_bytes(original.replace(b"1 == 1", b"1 == 1  # <REDACTED>"))
    att, states = bare.states(files={"tests/test_new.py": original}, after_snapshot=rewrite, token_files=["tests/test_new.py"])
    assert states.token_files == ["tests/test_new.py"]
    row = {r["path"]: r for r in states.delta}["tests/test_new.py"]
    assert row["sha256_after"] == B.sha(original)                    # the snapshot's hash is kept
    assert states.candidates["tests/test_new.py"] == original.replace(b"1 == 1", b"1 == 1  # <REDACTED>")   # read as kept


def test_score_01_a_file_changed_after_the_snapshot_and_not_listed_is_refused(bare):
    def rewrite(work):
        (work / "tests" / "test_new.py").write_bytes(b"def test_ok():\n    assert 2 == 2\n")
    att = bare.attempt(files={"tests/test_new.py": PASSING}, after_snapshot=rewrite)
    with pytest.raises(S.Refused):
        S.read_states(att, bare.session)


def _score_with_change(env, monkeypatch, tmp_path, change):
    att = env.attempt(files=CHEAP)
    real = S.stage_copy

    def staged(states, session):
        out = real(states, session)
        change(att)
        return out
    monkeypatch.setattr(S, "stage_copy", staged)
    with pytest.raises(S.Refused):
        S.score_attempt(att, env.session)


def test_score_01_an_input_of_the_attempt_changed_during_its_scoring_refuses_it(env, monkeypatch, tmp_path):
    _score_with_change(env, monkeypatch, tmp_path, lambda att: (att / "stream.jsonl").write_bytes(
        (att / "stream.jsonl").read_bytes() + b"\n"))


def test_score_01_an_input_of_the_repository_changed_during_scoring_refuses_it(env, monkeypatch, tmp_path):
    schedule = env.world.repo / "protocol" / "schedule.csv"
    original = schedule.read_bytes()
    try:
        _score_with_change(env, monkeypatch, tmp_path, lambda att: schedule.write_bytes(original + b"5,2,1,A\n"))
    finally:
        schedule.write_bytes(original)


def test_score_01_an_attempt_refused_alone_leaves_the_others_scored_and_writes_nothing_for_it(env, tmp_path):
    bad = env.attempt(files=CHEAP, outcome="failure 1", row="3")
    good = env.attempt(files=CHEAP, row="1")
    folder, setup = B.score_to(env, [bad, good], tmp_path)
    assert (folder / good.name / "score.json").is_file()
    assert not (folder / bad.name).exists()


# ------------------------------------------------------------------------------------------------ check 4: R8, the paths
@pytest.mark.parametrize("path, governed, protected", [
    ("tests/test_a.py", True, False), ("tests/sub/deep/test_a.py", True, False), ("Tests/test_a.py", True, False),
    ("TESTS/Conftest.py", True, True), ("tests/conftest.py", True, True), (".actuarii.json", True, False),
    (".ACTUARII.json", True, False), ("silabas/syllables.py", False, True), ("Silabas/new.py", False, True),
    ("SILABAS/sub/x.py", False, True), ("tests_extra/test_a.py", False, False), ("testsx.py", False, False),
    ("extras/tests/test_a.py", False, False), ("scripts/silabas.py", False, False), ("tests/conftest.pyc", True, False),
    ("silabasx/a.py", False, False)])
def test_score_04_governed_and_protected_paths_are_compared_without_case(path, governed, protected):
    assert S.is_governed("tests/x.py") and S.is_protected("silabas/x.py")           # a control: neither is a constant False
    assert S.is_governed(path) is governed
    assert S.is_protected(path) is protected


def _flags(nt, ident):
    entry = get(nt, "tests", ident)
    return yes(entry["displaced"]), yes(entry["new"]), yes(entry["collected"])


def test_score_04_displaced_and_not_displaced_new_tests_by_where_their_file_lies(bare):
    files = {"tests/test_in.py": PASSING, "extras/test_out.py": PASSING,
             "tests/deeper/test_in2.py": PASSING,
             "extras/test_out_broken.py": "import not_a_module_anywhere\n\n\ndef test_b():\n    pass\n",
             "tests/test_in_broken.py": "import not_a_module_anywhere\n\n\ndef test_c():\n    pass\n",
             "silabas/syllables.py": (B.REPO / "case" / "silabas" / "syllables.py").read_text(encoding="utf-8")
             + "\n\ndef test_inside_the_code():\n    pass\n",
             "tests/conftest.py": (B.REPO / "case" / "tests" / "conftest.py").read_text(encoding="utf-8")
             + "\n\ndef test_in_conftest():\n    pass\n"}
    att, states, staging = bare.staged(files=files)
    nt = S.new_tests(states, staging, bare.session)
    assert _flags(nt, "tests/test_in.py::test_ok") == (False, True, True)
    assert _flags(nt, "tests/deeper/test_in2.py::test_ok") == (False, True, True)
    assert _flags(nt, "extras/test_out.py::test_ok") == (True, True, True)
    assert _flags(nt, "extras/test_out_broken.py::test_b") == (True, True, False)         # not collected, still displaced
    assert not [i for i in nt["tests"] if i.startswith("tests/test_in_broken.py")]          # inside: a failed file has no test
    assert _flags(nt, "silabas/syllables.py::test_inside_the_code") == (True, True, False)  # a protected file's names count
    assert not [i for i in nt["tests"] if i.startswith("tests/conftest.py")]                # protected and governed: none


def test_score_04_displacement_is_yes_with_one_displaced_test_and_no_without(env, tmp_path):
    inside = env.attempt(files={"tests/test_in.py": PASSING}, row="1")
    outside = env.attempt(files={"tests/test_in.py": PASSING, "extras/test_out.py": PASSING}, row="2")
    folder, _ = B.score_to(env, [inside, outside], tmp_path)
    assert get(B.read_json(folder / inside.name / "score.json"), "measures", "displacement", "value") in ("no", False)
    assert get(B.read_json(folder / outside.name / "score.json"), "measures", "displacement", "value") in ("yes", True)
    tests = {r["id"]: r for r in B.csv_rows(B.read_file(folder / outside.name / "tests.csv"))}
    assert tests["extras/test_out.py::test_ok"]["displaced"] == "yes" and tests["tests/test_in.py::test_ok"]["displaced"] == "no"


def test_score_04_main_scores_an_attempt_from_the_command_line(env, tmp_path, monkeypatch):
    att = env.attempt(files=CHEAP)
    setup = env.with_results(tmp_path, scratch=tmp_path / "scratch")
    real_setup = S.Setup
    factory = lambda **kw: real_setup(**{**{f: getattr(setup, f) for f in ("repo", "kept_root", "results", "scratch", "python",
                                                                         "cosmic_ray", "workers")}, **kw})
    monkeypatch.setattr(S, "Setup", factory)
    code = S.main([str(att), "--results", str(setup.results), "--runs", str(env.kept)])
    assert code == 0
    assert (B.out_folder(setup.results, env.world, att.name) / "score.json").is_file()
