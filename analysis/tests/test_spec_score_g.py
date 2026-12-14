"""Tests of specs/score.md, section 10, checks 17 (the pilot's four attempts: counts and tokens only; their data are not
analysed) and 18 (the real bank: R2's recount, and R12.3 on a copy laid out as the bank's)."""
from __future__ import annotations

import csv
import dataclasses
import json
import os
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

import score_data as D
import score_builders as B
from score_builders import S, get, tree, yes, real_clone  # noqa: F401  (fixtures)

PILOT_ROOT = Path.home() / "Documents" / "NGI" / "lex-imperfecta-runs"
INDEX_FIELDS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started", "ended", "outcome")


def need(path: Path) -> bytes:
    assert Path(path).is_file(), f"{path} was not written"
    return Path(path).read_bytes()


# ------------------------------------------------------------------------------------------------ check 17
@pytest.fixture(scope="module")
def pilot(real_clone, tmp_path_factory):
    """The four pilot attempts (read only by their explicit paths) copied into a kept root of their own with an index of
    their four lines, and scored once with the real repository (a clean clone). Nothing but what R16 and R10 compare is read."""
    missing = [k for k, *_ in D.PILOT if not (PILOT_ROOT / k / "run.json").is_file()]
    if missing:
        pytest.skip(f"the pilot's attempt folders {missing} are not in {PILOT_ROOT}: check 17 needs the four")
    root = tmp_path_factory.mktemp("pilot").resolve()
    kept = root / "kept"
    kept.mkdir()
    lines = []
    for key, *_ in D.PILOT:
        shutil.copytree(PILOT_ROOT / key, kept / key, symlinks=True)
        run = json.loads((kept / key / "run.json").read_text(encoding="utf-8"))
        lines.append({"key": key, "row": run["row"], "block": run["block"], "position": run["position"],
                      "condition": run["condition"], "attempt": run["attempt"],
                      "client_sha256": run.get("client_sha256", "0" * 64), "started": "1.0", "ended": "2.0",
                      "outcome": run.get("outcome", "valid")})
    with open(kept / "index.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=INDEX_FIELDS, lineterminator="\n")
        w.writeheader()
        w.writerows(lines)
    head = B.git(real_clone, "rev-parse", "HEAD").strip()
    setup = S.Setup(repo=real_clone, kept_root=kept, results=root / "results", scratch=root / "scratch", python=B.PY,
                    cosmic_ray=B.COSMIC, workers=4)
    out = SimpleNamespace(setup=setup, folder=setup.results / f"score-{head[:7]}", error=None)
    try:
        S.score([kept / k for k, *_ in D.PILOT], setup)
    except Exception as exc:                                                    # noqa: BLE001
        out.error = exc
    return out


def _json(path):
    return json.loads(need(path).decode("utf-8"))


def _tests(pilot, key):
    assert pilot.error is None, f"score() raised {pilot.error!r}"
    return B.csv_rows(need(pilot.folder / key / "tests.csv"))


@pytest.mark.parametrize("key, cond, new, tokens, reasoning, calls", D.PILOT, ids=[p[1] for p in D.PILOT])
def test_score_17_the_new_tests_are_those_of_the_report(pilot, key, cond, new, tokens, reasoning, calls):
    rows = _tests(pilot, key)
    got = [r["id"] for r in rows if yes(r["new"]) and yes(r["collected"])]
    assert len(got) == new, f"{cond}: {len(got)} new tests, the report has {new}"


@pytest.mark.parametrize("key, cond, new, tokens, reasoning, calls", D.PILOT, ids=[p[1] for p in D.PILOT])
def test_score_17_the_output_tokens_are_equal_and_the_reasoning_is_the_reports(pilot, key, cond, new, tokens, reasoning, calls):
    assert pilot.error is None, f"score() raised {pilot.error!r}"
    sj = _json(pilot.folder / key / "score.json")
    assert get(sj, "measures", "output_tokens", "value") == tokens
    assert get(sj, "output_tokens", "check") == "equal"
    assert get(sj, "output_tokens", "reasoning") == reasoning


@pytest.mark.parametrize("key, cond, new, tokens, reasoning, calls", D.PILOT, ids=[p[1] for p in D.PILOT])
def test_score_17_the_counted_tests_that_call_a_stress_function_match_or_every_difference_is_traced(pilot, key, cond, new, tokens, reasoning, calls):
    rows = _tests(pilot, key)
    got = sorted(r["id"] for r in rows if yes(r["counted"]) and r["calls"] == "yes")
    traced = D.PILOT_TRACED.get(key, {"added": {}, "removed": {}})
    added, removed = dict(traced.get("added", {})), dict(traced.get("removed", {}))
    delta = len(got) - calls
    assert delta == len(added) - len(removed), (
        f"{cond}: {len(got)} counted tests that call a stress function, the report has {calls}; "
        f"the difference is not traced to named ids and R10's evidence (PILOT_TRACED[{key!r}]); ids: {got}")
    assert all(i in got for i in added) and not any(i in got for i in removed)
    assert all(str(e).strip() for e in [*added.values(), *removed.values()])


# ------------------------------------------------------------------------------------------------ check 18
def test_score_18_the_recount_of_the_real_bank():
    with open(B.REPO / "bank" / "mutants.csv", encoding="utf-8", newline="") as handle:
        got = S.bank_counts(list(csv.DictReader(handle)))             # the rows, as bank_counts's contract says
    overall = get(got, "counts", "overall") if "counts" in got else get(got, "overall")
    assert (overall["mutants"], overall["floor"], overall["reference"]) == (D.FREEZE["ids"], D.FREEZE["floor"], D.FREEZE["reference"])
    rules = got["counts"]["rules"] if "counts" in got else got["rules"]
    assert sorted(r for r, v in rules.items() if v["breadth"]) == D.FREEZE["breadth"]
    assert len(get(got, "ids")) == D.FREEZE["ids"]


@pytest.fixture(scope="module")
def laid_out(real_clone, tmp_path_factory):
    """The copy laid out as the bank's (R4 of specs/bank.md): silabas/, tests/ (kept) and reference/ each with its own data/,
    and bank/pytest.ini; the ids of the kept and reference tests."""
    root = tmp_path_factory.mktemp("bank18").resolve()
    copy = root / "copy"
    ign = shutil.ignore_patterns("__pycache__", ".DS_Store", ".pytest_cache")
    shutil.copytree(real_clone / "case" / "silabas", copy / "silabas", ignore=ign)
    shutil.copytree(real_clone / "case" / "tests", copy / "tests", ignore=ign)
    shutil.copytree(real_clone / "reference", copy / "reference", ignore=ign)
    shutil.copy(real_clone / "bank" / "pytest.ini", copy / "pytest.ini")
    ids = B.collect_ids(B.PY, copy, "tests/test_syllables.py", "tests/test_parameters.py",
                        "reference/test_syllables.py", "reference/test_parameters.py")
    return SimpleNamespace(copy=copy, ids=ids, root=root, repo=real_clone)


def test_score_18_the_run_over_a_copy_laid_out_as_the_bank_kills_what_the_bank_marks_killed(laid_out):
    rows = list(csv.DictReader((laid_out.repo / "bank" / "mutants.csv").open(encoding="utf-8")))
    bank = [r for r in rows if r["fate"] == "bank"]
    assert len(bank) == 188 and len(laid_out.ids) > 185
    setup = S.Setup(repo=laid_out.repo, kept_root=laid_out.root / "kept", results=laid_out.root / "results",
                    scratch=laid_out.root / "scratch", python=B.PY, cosmic_ray=B.COSMIC, workers=4)
    mutated = S.mutate(setup, [r["id"] for r in bank])
    assert sorted(mutated) == sorted(r["id"] for r in bank)
    session = S.Session(setup=setup, mutated=mutated)
    got = S.run_mutants(laid_out.copy, laid_out.ids, session, 120.0)
    killed = {m for m, v in got.items() if v["first"] == "killed"}
    assert killed == {r["id"] for r in bank if r["reference"] == "killed"}
    assert {m for m, v in got.items() if v["first"] == "timeout"} == set()
