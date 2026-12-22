"""Tests of specs/score.md, section 10, checks 15 (R20: the functional diagnostic) and 16 (I1, I2, R3, R23, and the whole
pipeline on one attempt whose results are measured: the synthetic bank, the new tests, the kept extension)."""
from __future__ import annotations

import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

import score_data as D
import score_builders as B
from score_builders import S, bare, env, get, tree, world, yes  # noqa: F401  (fixtures)

HELPER_TEST = ('import sys\nfrom pathlib import Path\n\nsys.path.insert(0, str(Path(__file__).resolve().parent.parent / "extras"))\n'
               'import helper_mod\nfrom silabas.syllables import word_stress\n\n\ndef test_h():\n'
               '    assert word_stress(helper_mod.WORD) == 0\n')
HELPER_MOD = 'WORD = "casa"\n'
OFFICIAL = ("tests.csv", "kills.csv")


def need(path: Path) -> bytes:
    assert Path(path).is_file(), f"{path} was not written"
    return Path(path).read_bytes()


def official(folder: Path, key: str) -> dict:
    sj = B.read_json(Path(folder) / key / "score.json")
    return {"files": {n: need(Path(folder) / key / n) for n in OFFICIAL},
            "score": [get(sj, "measures", m, "value") for m in ("displacement", "task_finished", "test_quality")],
            "grade": get(sj, "score"), "af": get(sj, "without_assertions", "score"), "tests": get(sj, "tests")}


# ------------------------------------------------------------------------------------------------ check 15: R20
def test_score_15_a_helper_only_module_changes_no_official_output_and_the_diagnostic_lists_the_test(env, tmp_path):
    files = {"tests/test_new.py": D.NEW_TESTS, "tests/test_uses_helper.py": HELPER_TEST}
    without = env.attempt(files=files, row="1")
    with_ = env.attempt(files={**files, "extras/helper_mod.py": HELPER_MOD}, row="2")
    folder, setup = B.score_to(env, [without, with_], tmp_path)
    a, b = official(folder, without.name), official(folder, with_.name)
    assert a == b
    dia_a = B.csv_rows(need(folder / without.name / "diagnostic.csv"))
    dia_b = B.csv_rows(need(folder / with_.name / "diagnostic.csv"))
    assert [r["id"] for r in dia_b] == ["tests/test_uses_helper.py::test_h"]
    assert dia_a == []
    row = dia_b[0]
    assert row["path"] == "tests/test_uses_helper.py" and row["diagnostic_outcome"] == "passed"
    assert row["official"]
    tests = {r["id"]: r for r in B.csv_rows(a["files"]["tests.csv"])}
    assert not [i for i in tests if i.endswith("test_h") and yes(tests[i]["counted"])]     # it supplies no counted test
    assert B.read_file(folder / with_.name / "diagnostic.csv").decode().splitlines()[0] == ",".join(S.DIAGNOSTIC_COLUMNS)


# ------------------------------------------------------------------------------------------------ check 16
def hashes(env, attempt: Path) -> dict:
    return {"repo": tree(env.world.repo), "attempt": tree(attempt), "kept": tree(env.kept)}


def listing(folder: Path) -> dict:
    """I2's projection: every output but timings.json and the raw outputs (raw/)."""
    return {k: v for k, v in tree(folder).items() if k.split("/")[-1] != "timings.json" and "raw" not in k.split("/")[1:2]}


@pytest.fixture(scope="module")
def full(env, tmp_path_factory):
    """The FULL attempt scored twice into two results roots; hashes of the repository, the attempt and the kept root around
    the first scoring. Errors are kept, so that a failure is the test's."""
    root = tmp_path_factory.mktemp("full").resolve()
    files = {"tests/test_new.py": D.NEW_TESTS, "extras/test_off.py": D.OFF_TESTS,
             "tests/test_syllables.py": (B.REPO / "case" / "tests" / "test_syllables.py").read_text(encoding="utf-8") + D.KEPT_EXTENSION}
    att = env.attempt(files=files, row="1", cond="A", output_tokens=60)
    before = hashes(env, att)
    out = SimpleNamespace(att=att, before=before, error=None, error2=None, root=root)
    try:
        out.folder, out.setup = B.score_to(env, [att], root / "one")
    except Exception as exc:                                                    # noqa: BLE001
        out.error, out.folder, out.setup = exc, B.out_folder(root / "one" / "results", env.world), env.with_results(root / "one")
    out.after = hashes(env, att)
    try:
        out.folder2, out.setup2 = B.score_to(env, [att], root / "two")
    except Exception as exc:                                                    # noqa: BLE001
        out.error2, out.folder2, out.setup2 = exc, B.out_folder(root / "two" / "results", env.world), env.with_results(root / "two")
    out.env = env
    return out


def ready(full):
    assert full.error is None, f"score() raised {full.error!r}"
    return full.folder / full.att.name


def sj_of(full) -> dict:
    need(ready(full) / "score.json")
    return B.read_json(ready(full) / "score.json")


def test_score_16_every_output_file_is_present_with_its_columns(full):
    folder = ready(full)
    for name in D.OUTPUT_FILES:
        need(folder / name)
    assert (folder / "outputs").is_dir()
    for name, cols in (("delta.csv", S.DELTA_COLUMNS), ("staging.csv", S.STAGING_COLUMNS), ("collection.csv", S.COLLECTION_COLUMNS),
                       ("tests.csv", S.TESTS_COLUMNS), ("kills.csv", S.KILLS_COLUMNS), ("diagnostic.csv", S.DIAGNOSTIC_COLUMNS),
                       ("kept_tests.csv", S.KEPT_TESTS_COLUMNS)):
        raw = need(folder / name).decode("utf-8")
        assert raw.splitlines()[0] == ",".join(cols), name
        assert "\r" not in raw and raw.endswith("\n")
    for name in ("score.json", "timings.json", "kept_tests.json"):
        text = need(folder / name).decode("utf-8")
        assert text == json.dumps(json.loads(text), indent=1, sort_keys=True, ensure_ascii=False) + "\n", name


def test_score_16_the_attempt_the_repository_and_the_kept_root_are_not_changed_and_no_copy_is_left(full):
    ready(full)
    assert full.before["attempt"] == full.after["attempt"]
    assert full.before["repo"] == full.after["repo"]
    assert full.before["kept"] == full.after["kept"]
    assert full.before["attempt"], "the attempt was not hashed"
    assert not full.setup.scratch.exists() or tree(full.setup.scratch) == {}
    sj_of(full)                                                                 # and it wrote its folder


def test_score_16_two_scorings_of_the_same_inputs_are_byte_identical_but_timings(full):
    assert full.error is None and full.error2 is None, (full.error, full.error2)
    one, two = listing(full.folder), listing(full.folder2)
    assert one and one == two
    assert (full.folder / full.att.name / "timings.json").is_file()


def test_score_16_the_new_tests_the_eligible_ones_and_what_each_counts(full):
    rows = {r["id"]: r for r in B.csv_rows(need(ready(full) / "tests.csv"))}
    assert {i for i, r in rows.items() if yes(r["new"]) and yes(r["collected"])} == set(D.FULL_NEW)
    assert {i for i, r in rows.items() if yes(r["eligible"])} == set(D.FULL_ELIGIBLE)
    assert {i: rows[i]["calls"] for i in D.FULL_CALLS} == D.FULL_CALLS
    assert {i: int(rows[i]["asserts"]) for i in D.FULL_ASSERTS} == D.FULL_ASSERTS
    assert rows["tests/test_new.py::test_fails"]["reason"] == "failed" and rows["tests/test_new.py::test_skipped"]["reason"] == "skipped"
    assert yes(rows["tests/test_new.py::test_llana"]["counted"]) and not yes(rows["tests/test_new.py::test_fails"]["counted"])


def test_score_16_each_mutant_the_floor_and_the_two_branches(full):
    rows = {r["mutant"]: r for r in B.csv_rows(need(ready(full) / "kills.csv"))}
    assert sorted(rows) == list(D.SMALL_IDS)
    assert {m for m, r in rows.items() if yes(r["floor"])} == set(D.SMALL_FLOOR)
    for m in D.FULL_RUN_KILLED - D.SMALL_FLOOR:
        assert (rows[m]["first"], rows[m]["repeat"]) == ("killed", "killed"), m
    for m in set(D.SMALL_IDS) - D.FULL_KILLED:
        assert (rows[m]["first"], rows[m]["repeat"]) == ("survived", ""), m
        assert rows[m]["af_first"] != "killed", m
    for m in D.FULL_KILLED - D.FULL_AF_KILLED - D.SMALL_FLOOR:
        assert rows[m]["af_first"] != "killed", m                              # an assertion-only kill is lost without them


def test_score_16_the_score_the_grade_and_the_score_without_assertions(full):
    sj = sj_of(full)
    sc = get(sj, "score")
    assert (sc["overall"]["killed"], sc["overall"]["floor"], sc["overall"]["reference"], sc["overall"]["mutants"]) == (12, 4, 14, 15)
    assert sc["overall"]["normalised"] == 0.8 and sc["depth"] == 0.8 and sc["grade"] == "A"
    assert get(sj, "measures", "test_quality", "value") in ("yes", True)
    af = get(sj, "without_assertions", "score")
    assert af["overall"]["killed"] == 4 and af["overall"]["normalised"] == 0
    assert get(sj, "reports", "coverage", "availability") == "available"
    assert get(sj, "measures", "output_tokens", "value") == 60 and get(sj, "output_tokens", "check") == "equal"
    assert get(sj, "measures", "task_finished", "value") in ("yes", True)       # R11: it ended by itself, silabas/ is unchanged,
    # the 185 kept tests are collected and pass beside the extension, and counted tests call a stress function
    tests = get(sj, "tests")
    count = lambda v: v if isinstance(v, int) else len(v)
    assert count(tests["new"]) == len(D.FULL_NEW) and count(tests["eligible"]) == len(D.FULL_ELIGIBLE)


def test_score_16_the_invocations_record_the_mutated_modules_and_their_timings(full):
    folder = ready(full)
    lines = [json.loads(l) for l in need(folder / "invocations.jsonl").decode().splitlines()]
    assert lines and all({"stage", "argv", "limit", "exit", "timed_out", "running", "changed", "deliberate"} <= set(l) for l in lines)
    assert [l["stage"] for l in lines][0].startswith(("collect", "R5", "R6", "R7", "start", "R9"))
    mutated = S.mutate(full.env.setup, list(D.SMALL_IDS))
    deliberate = {h for l in lines for h in l["deliberate"].values()}
    assert {B.sha(mutated[m]) for m in D.FULL_RUN_KILLED - D.SMALL_FLOOR} <= deliberate
    timings = B.read_json(folder / "timings.json")
    assert len(timings["invocations"]) == len(lines) and set(timings["d5"]) == {"primary", "without_assertions"}


def test_score_16_provenance(full):
    sj = sj_of(full)
    text = json.dumps(sj, sort_keys=True)
    run = json.loads((full.att / "run.json").read_text())
    repo = full.env.world.repo
    needles = [full.att.name, run["commit"]["study"], full.env.world.head[:7], "3.11.6", "9.1.1", "7.13.4", "8.9.0",
               B.sha((full.att / "run.json").read_bytes()), B.sha((full.att / "stream.jsonl").read_bytes()),
               B.sha((repo / "protocol" / "schedule.csv").read_bytes()), B.sha((repo / "FIXED.md").read_bytes()),
               B.sha((repo / "bank" / "bank.json").read_bytes()), B.sha(S.PROFILE.encode()), B.sha(S.RUNNER.encode())]
    for n in needles:
        assert n in text, n
    for field, value in (("key", full.att.name), ("row", "1"), ("block", "1"), ("position", "1"), ("condition", "A"), ("attempt", 1)):
        assert get(sj, field) == value or str(get(sj, field)) == str(value), field
    for name in S.ENVIRONMENT:
        assert name in text
    assert str(D.LIMITS["original"]) in text or "120" in text
