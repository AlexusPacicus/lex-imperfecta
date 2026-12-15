"""Tests of specs/score.md, section 10, checks 17 (the pilot's four attempts: counts and tokens only; their data are not
analysed) and 18 (the real bank: R2's recount, and R12.3 on a copy laid out as the bank's)."""
from __future__ import annotations

import ast
import csv
import dataclasses
import itertools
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
        pytest.skip(f"check 17 NOT VERIFIED: the pilot's attempt folders {missing} are not in {PILOT_ROOT}")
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


# The four functions whose node ids the pilot's REPORT.md did not count (D29): derived here from their source, apart from
# analysis/score.py, by pytest's rules of ids (the bottom decorator's id first; a string or a number as written, a function
# by its name, bytes as ASCII, anything else the argument's name and its position), and kept when the parameter the test calls is bound to
# one of the three.
PILOT_FUNCTIONS = {"49cb62c4": ("tests/test_syllables.py", "test_stress_not_a_string", 9),
                   "390d2c19": ("tests/test_stress.py", "test_not_a_string", 9),
                   "793e2e0e": ("tests/test_syllables.py", "test_stress_requires_string", 12),
                   "7e92e12a": ("tests/test_stress.py", "test_not_a_string", 12)}
TARGETS = ("word_stress", "word_stresses", "stress_type")


def derive(source: str, path: str, name: str) -> list[str]:
    tree = ast.parse(source)
    lists, targets = {}, {}
    for node in tree.body:
        if isinstance(node, ast.ImportFrom) and node.module in ("silabas", "silabas.syllables"):
            for alias in node.names:
                if alias.name in TARGETS:
                    targets[alias.asname or alias.name] = alias.name
        if isinstance(node, ast.Assign) and isinstance(node.value, (ast.List, ast.Tuple)):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    lists[target.id] = node.value
    func = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    called = {n.func.id for n in ast.walk(func) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    axes = []
    for dec in reversed(func.decorator_list):                      # the bottom decorator first
        if not (isinstance(dec, ast.Call) and getattr(dec.func, "attr", "") == "parametrize"):
            continue
        argname = dec.args[0].value
        values = dec.args[1]
        values = lists.get(values.id, values) if isinstance(values, ast.Name) else values
        axis = []
        for index, element in enumerate(values.elts):
            if isinstance(element, ast.Constant) and isinstance(element.value, bytes):
                ident = element.value.decode("ascii", "backslashreplace")
            elif isinstance(element, ast.Constant) and isinstance(element.value, (str, int, float, bool, type(None))):
                ident = str(element.value)
            elif isinstance(element, ast.Name):                   # a function: its __name__
                ident = targets.get(element.id, element.id)
            else:
                ident = f"{argname}{index}"
            bound = isinstance(element, ast.Name) and element.id in targets and argname in called
            axis.append((ident, bound))
        axes.append(axis)
    return [f"{path}::{name}[{'-'.join(i for i, _ in combo)}]" for combo in itertools.product(*axes)
            if any(b for _, b in combo)]


@pytest.mark.parametrize("key", list(PILOT_FUNCTIONS))
def test_score_17_the_traced_ids_equal_a_derivation_from_the_pilots_source(pilot, key):
    path, name, count = PILOT_FUNCTIONS[key]
    source = (pilot.setup.kept_root / key / "work" / path).read_text(encoding="utf-8")
    derived = derive(source, path, name)
    assert len(derived) == count
    assert sorted(derived) == sorted(D.PILOT_TRACED[key]["added"])
    rows = {r["id"]: r for r in _tests(pilot, key)}
    assert all(i in rows and yes(rows[i]["counted"]) and rows[i]["calls"] == "yes" for i in derived)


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
