"""Tests of section 5 of specs/bank.md, one or more per check (`test_bank_NN_…`).

Readings of the interface that the specification leaves open, which these tests fix:
- `clean` and `counts` take the rows of `bank/mutants.csv` as `csv.DictReader` gives them (strings);
- `counts` returns {"overall": {...}, "rules": {rule: {...}}}; each holds "mutants", "floor",
  "reference", "calling" and "one_per_class" ({"mutants", "floor", "reference"}), each rule "breadth";
- `run_suite` on the original code returns ("survived", []);
- a stop "names" its failure: the `SystemExit` code or what was printed contains it.

Everything runs on copies under tmp_path. cosmic-ray is `$LEX_COSMIC_RAY`, or the one of
bank_data.COSMIC_RAY; a missing binary fails the tests that need it.
"""
from __future__ import annotations

import ast
import csv
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import pytest

import bank_data as data
from conftest import PYTEST_BIN, REPO, load, run_pytest, sha

IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".DS_Store")
HYPHEN_RULES = "first,last,rule\n189,189,Hyphenated compounds\n198,198,Hyphenated compounds\n"
REVIEW_HEADER = "id,fate,reason\n"
POISON = 'raise RuntimeError("a conftest.py was loaded")\n'


def cosmic_ray() -> str:
    path = Path(os.environ.get("LEX_COSMIC_RAY", data.COSMIC_RAY)).expanduser()
    if not os.access(path, os.X_OK):
        pytest.fail(f"no cosmic-ray at {path}")
    return str(path)


def make_root(dest: Path, *, bank: bool = True, rules: str | None = None, review: str | None = None) -> Path:
    """A copy of the study's root; `rules` and `review` replace bank/rules.csv and bank/review.csv."""
    for name in ("case", "reference") + (("bank",) if bank else ()):
        assert (REPO / name).is_dir(), f"{name}/ is missing from the repository"
        shutil.copytree(REPO / name, dest / name, ignore=IGNORE)
    for name in ("FIXED.md", "versions.txt"):
        shutil.copy2(REPO / name, dest / name)
    if rules is not None:
        (dest / "bank" / "rules.csv").write_text(rules, encoding="utf-8")
    if review is not None:
        (dest / "bank" / "review.csv").write_text(review, encoding="utf-8")
    return dest


def manifest(folder: Path) -> dict[str, str]:
    skip = {".git", "__pycache__", ".pytest_cache", ".DS_Store"}
    return {p.relative_to(folder).as_posix(): sha(p.read_bytes()) for p in sorted(folder.rglob("*"))
            if p.is_file() and not skip & set(p.relative_to(folder).parts)}


def bump(path: Path) -> None:
    path.write_bytes(path.read_bytes() + b"\n# changed\n")


def stopped(call, capsys) -> str:
    """Runs `call`, which must stop with a non-zero code; returns what it said, lower-cased."""
    with pytest.raises(SystemExit) as stop:
        call()
    assert stop.value.code not in (0, None), "stopped with code 0"
    said = capsys.readouterr()
    return f"{stop.value.code}\n{said.out}\n{said.err}".lower()


def outcomes(done: subprocess.CompletedProcess) -> dict[str, str]:
    """{node id: PASSED | FAILED | ERROR} from the short summary of `-rA`."""
    found = {}
    for line in done.stdout.splitlines():
        word, _, rest = line.partition(" ")
        if word in ("PASSED", "FAILED", "ERROR"):
            found[rest.split(" - ")[0]] = word
    return found


def asserts(source: str) -> list[ast.AST]:
    return [node for node in ast.walk(ast.parse(source)) if isinstance(node, ast.Assert)]


# 1. The mutants per rule before cleaning are D1's.

def d1_lines(ranges) -> set[int]:
    return {line for first, last in ranges for line in range(first, last + 1)}


def spec_d1() -> tuple[dict, dict]:
    """D1's table as specs/bank.md writes it."""
    text = (REPO / "specs" / "bank.md").read_text(encoding="utf-8")
    table = text.split("**D1")[1].split("**D2")[0]
    lines, mutants = {}, {}
    for rule, cells, count in re.findall(r"^\| ([^|]+?) \| ([\d–, ]+) \| (\d+) \|$", table, re.M):
        rule = rule.replace("*", "")
        lines[rule] = tuple((int(c.split("–")[0]), int(c.split("–")[-1])) for c in cells.split(", "))
        mutants[rule] = int(count)
    return lines, mutants


def test_bank_01_rules_csv_holds_d1s_lines(tmp_path):
    """bank/rules.csv gives each rule exactly D1's lines."""
    assert spec_d1() == (data.D1_LINES, data.D1_MUTANTS)
    root = make_root(tmp_path / "root")
    found: dict[str, set[int]] = {}
    for first, last, rule in load("build_bank").read_rules(root / "bank" / "rules.csv"):
        found.setdefault(rule, set()).update(range(first, last + 1))
    assert found == {rule: d1_lines(ranges) for rule, ranges in data.D1_LINES.items()}


def test_bank_01_mutants_per_rule_are_d1s(tmp_path):
    """enumerate_mutants makes D1's count per rule, each on a line of its rule, ids well formed and sorted."""
    root = make_root(tmp_path / "root")
    mutants = load("build_bank").enumerate_mutants(root, cosmic_ray())
    assert Counter(m.rule for m in mutants) == data.D1_MUTANTS
    ids = [m.id for m in mutants]
    assert ids == sorted(set(ids))
    for m in mutants:
        assert m.id == f"{m.line}:{m.operator}:{m.occurrence}"
        assert m.line in d1_lines(data.D1_LINES[m.rule]), m.id


# 2. build_bank.py refuses changed inputs, other versions and an uncommitted script, writing nothing.

def test_bank_02_accepts_the_fixed_inputs(tmp_path):
    """An unchanged copy passes, and the hashes it returns include FIXED.md's of case/silabas/ and reference/."""
    root = make_root(tmp_path / "root", bank=False)
    hashes = load("build_bank").check_inputs(root, check_committed=False)
    for fixed in data.FIXED_HASHES.values():
        assert fixed in hashes.values()


CHANGED_INPUTS = {
    "case/silabas/syllables.py": "case/silabas",
    "case/tests/test_syllables.py": "case/tests/test_syllables.py",
    "case/tests/data/syllables.tsv": "case/tests/data",
    "reference/test_syllables.py": "reference",
    "reference/data/syllables.tsv": "reference",
    "reference/test_added.py": "reference",
}


@pytest.mark.parametrize(("path", "named"), CHANGED_INPUTS.items(), ids=list(CHANGED_INPUTS))
def test_bank_02_refuses_a_changed_input(tmp_path, capsys, path, named):
    """A changed or added file of case/ or reference/ stops the measure, which names it and writes nothing."""
    root = make_root(tmp_path / "root", rules=HYPHEN_RULES)
    target = root / path
    if target.exists():
        bump(target)
    else:
        target.write_text("def test_added():\n    pass\n", encoding="utf-8")
    before = manifest(root)
    build_bank = load("build_bank")
    said = stopped(lambda: build_bank.measure(root, cosmic_ray=cosmic_ray(), workers=1, check_committed=False), capsys)
    assert named in said
    assert manifest(root) == before


@pytest.mark.parametrize(("pin", "other"), [("python==3.11.6", "python==3.11.5"), ("pytest==9.1.1", "pytest==9.1.0")])
def test_bank_02_refuses_another_python_or_pytest(tmp_path, capsys, pin, other):
    """versions.txt fixing another Python or pytest than the running one (its FIXED.md row updated to
    match) stops the measure, which names it and writes nothing."""
    root = make_root(tmp_path / "root", rules=HYPHEN_RULES)
    versions, fixed = root / "versions.txt", root / "FIXED.md"
    old = sha(versions.read_bytes())
    assert pin in versions.read_text(encoding="utf-8")
    versions.write_text(versions.read_text(encoding="utf-8").replace(pin, other), encoding="utf-8")
    fixed.write_text(fixed.read_text(encoding="utf-8").replace(pin, other).replace(old, sha(versions.read_bytes())),
                     encoding="utf-8")
    before = manifest(root)
    build_bank = load("build_bank")
    said = stopped(lambda: build_bank.measure(root, cosmic_ray=cosmic_ray(), workers=1, check_committed=False), capsys)
    assert pin.split("==")[0] in said
    assert manifest(root) == before


def test_bank_02_refuses_another_cosmic_ray(tmp_path, capsys):
    """A cosmic-ray that says it is 8.8.0 stops the measure, which names it and writes nothing."""
    root = make_root(tmp_path / "root", rules=HYPHEN_RULES)
    other = tmp_path / "other" / "bin" / "cosmic-ray"
    other.parent.mkdir(parents=True)
    other.write_text('#!/bin/sh\nif [ "$1" = "--version" ]; then echo "cosmic-ray, version 8.8.0"; exit 0; fi\n'
                     f'exec "{cosmic_ray()}" "$@"\n', encoding="utf-8")
    other.chmod(0o755)
    before = manifest(root)
    build_bank = load("build_bank")
    said = stopped(lambda: build_bank.measure(root, cosmic_ray=str(other), workers=1, check_committed=False), capsys)
    assert "cosmic" in said
    assert manifest(root) == before


def git(repo: Path, *args: str) -> None:
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=test", "-c", "user.email=test@example.invalid",
                    "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
                   check=True, capture_output=True)


def import_copy(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_bank_02_refuses_an_uncommitted_script(tmp_path, capsys):
    """In a git copy of the root with scripts/ committed, the inputs pass; an uncommitted change to a
    script then stops the measure, which names it and writes nothing."""
    root = make_root(tmp_path / "root", rules=HYPHEN_RULES)
    shutil.copytree(REPO / "scripts", root / "scripts", ignore=shutil.ignore_patterns("__pycache__", "tests"))
    shutil.copy2(REPO / ".gitignore", root / ".gitignore")
    git(root, "init", "-q")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "copy")
    build_bank = import_copy(root / "scripts" / "build_bank.py", "build_bank_in_a_git_copy")
    build_bank.check_inputs(root)
    bump(root / "scripts" / "strip_asserts.py")
    before = manifest(root)
    said = stopped(lambda: build_bank.measure(root, cosmic_ray=cosmic_ray(), workers=1), capsys)
    assert "strip_asserts" in said or "scripts" in said
    assert manifest(root) == before


# 3. strip_asserts.py on written cases.

CASES = '''\
import unittest
from pathlib import Path

import pytest

LOG = Path(__file__).with_name("calls.log")


def f(x):
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"{x}\\n")
    return x


def check(x):
    assert f(x) == -1


def test_bare():
    assert f(1) == -1


def test_messaged():
    assert f(2) == -1, "two is not minus one"


def test_in_a_helper():
    check(3)


class TestPlain:
    def test_in_a_class(self):
        assert f(4) == -1


@pytest.mark.parametrize("x", [5, 6])
def test_parametrized(x):
    assert f(x) == -1


def test_pytest_raises():
    with pytest.raises(ZeroDivisionError):
        f(100) / 0


def test_raise_assertion_error():
    if f(7) != -1:
        raise AssertionError("seven")


def test_pytest_fail():
    if f(8) != -1:
        pytest.fail("eight")


class TestUnittest(unittest.TestCase):
    def test_assert_equal(self):
        self.assertEqual(f(9), -1)

    def test_assert_true(self):
        self.assertTrue(f(10) == -1)

    def test_assert_raises(self):
        with self.assertRaises(ZeroDivisionError):
            f(101) / 0
'''
PASSING = ("test_bare", "test_messaged", "test_in_a_helper", "TestPlain::test_in_a_class", "test_parametrized[5]",
           "test_parametrized[6]", "TestUnittest::test_assert_equal", "TestUnittest::test_assert_true")
FAILING = ("test_raise_assertion_error", "test_pytest_fail")


def test_bank_03_strips_written_cases(tmp_path):
    """Asserts (bare, messaged, in a helper, in a class) and self.assertEqual/assertTrue are evaluated and
    check nothing; pytest.raises and assertRaises tests are dropped; raise AssertionError and pytest.fail
    stay and are reported at their lines; parametrize is kept; the output parses."""
    source, reports = load("strip_asserts").strip(CASES, "test_cases.py")
    assert not asserts(source)
    assert not [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Attribute) and n.attr.startswith("assert")]
    checks = [n for n, text in enumerate(CASES.splitlines(), 1) if "raise AssertionError" in text or "pytest.fail(" in text]
    assert sorted(int(re.match(r"test_cases\.py:(\d+): .", r).group(1)) for r in reports) == checks, reports

    (tmp_path / "test_cases.py").write_text(source, encoding="utf-8")
    done = run_pytest(["-rA", "--import-mode=importlib", "test_cases.py"], tmp_path)
    expected = {f"test_cases.py::{t}": "PASSED" for t in PASSING} | {f"test_cases.py::{t}": "FAILED" for t in FAILING}
    assert outcomes(done) == expected, done.stdout
    assert set((tmp_path / "calls.log").read_text(encoding="utf-8").split()) == {str(n) for n in range(1, 11)}


def test_bank_03_unparsable_file(tmp_path, capsys):
    """strip raises StripError on a file that does not parse; the command line reports it, writes nothing
    for it, and still writes the file it can transform."""
    strip_asserts = load("strip_asserts")
    broken = "def test_broken(:\n    assert True\n"
    with pytest.raises(strip_asserts.StripError):
        strip_asserts.strip(broken, "test_broken.py")

    (tmp_path / "test_good.py").write_text("def test_good():\n    assert 1 == 2\n", encoding="utf-8")
    (tmp_path / "test_broken.py").write_text(broken, encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    strip_asserts.main(["--out", str(out), str(tmp_path / "test_good.py"), str(tmp_path / "test_broken.py")])
    written = {p.name: p for p in out.rglob("*.py")}
    assert "test_broken.py" not in written
    assert not asserts(written["test_good.py"].read_text(encoding="utf-8"))
    said = capsys.readouterr()
    assert "test_broken.py" in said.out + said.err


# 4. The calling suite.

def collect(paths: list[Path], rootdir: Path, code: Path) -> list[str]:
    done = run_pytest(["--collect-only", "-q", "--import-mode=importlib", "--rootdir", str(rootdir), *map(str, paths)],
                      rootdir, code)
    assert done.returncode == 0, done.stdout + done.stderr
    return [line for line in done.stdout.splitlines() if "::" in line]


def test_bank_04_calling_suite(tmp_path):
    """write_calling makes from reference/ a suite that collects exactly the ids of test_syllables.py and none
    of test_parameters.py, holds no assert, has reference's data/, reports nothing, and passes on the original."""
    code = tmp_path / "code"
    shutil.copytree(REPO / "case" / "silabas", code / "silabas", ignore=IGNORE)
    reference = shutil.copytree(REPO / "reference", tmp_path / "reference", ignore=IGNORE)
    calling = tmp_path / "calling"
    assert load("strip_asserts").write_calling(reference, calling) == []

    expected = {i.replace("reference/", "calling/", 1) for i in collect([reference / "test_syllables.py"], tmp_path, code)}
    assert len(expected) > 100
    assert set(collect([calling], tmp_path, code)) == expected
    for path in calling.rglob("*.py"):
        assert not asserts(path.read_text(encoding="utf-8")), path
    assert manifest(calling / "data") == manifest(reference / "data")
    done = run_pytest(["--import-mode=importlib", "--rootdir", str(tmp_path), str(calling)], tmp_path, code)
    assert done.returncode == 0, done.stdout + done.stderr


def test_bank_04_committed_calling_suite_is_the_scripts(tmp_path):
    """bank/calling/ in the repository is exactly what write_calling makes from reference/."""
    calling = tmp_path / "calling"
    load("strip_asserts").write_calling(shutil.copytree(REPO / "reference", tmp_path / "reference", ignore=IGNORE), calling)
    assert (REPO / "bank" / "calling").is_dir(), "bank/calling/ is missing from the repository"
    assert manifest(calling) == manifest(REPO / "bank" / "calling")


# 5. The evaluator's configuration.

def laid_out(tmp_path: Path) -> Path:
    return load("build_bank").layout(make_root(tmp_path / "root"), tmp_path / "tree")


def poison(tree: Path) -> None:
    for folder in ("", "tests", "reference", "calling"):
        (tree / folder / "conftest.py").write_text(POISON, encoding="utf-8")


def evaluator_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTEST_ADDOPTS")}
    return env | {"PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"}


def test_bank_05_evaluator_configuration(tmp_path):
    """layout gives silabas/, tests/, reference/ and calling/ with their own data/ and bank/pytest.ini; with
    that pytest.ini no conftest.py is loaded, and the same-named files of the three folders all collect and
    pass, each on its own data/."""
    tree = laid_out(tmp_path)
    root = tmp_path / "root"
    assert manifest(tree / "silabas") == manifest(root / "case" / "silabas")
    assert manifest(tree / "tests" / "data") == manifest(root / "case" / "tests" / "data")
    assert manifest(tree / "reference" / "data") == manifest(root / "reference" / "data")
    assert manifest(tree / "calling" / "data") == manifest(root / "reference" / "data")
    assert (tree / "pytest.ini").read_bytes() == (root / "bank" / "pytest.ini").read_bytes()
    poison(tree)

    done = subprocess.run([str(PYTEST_BIN), "-c", "pytest.ini", "--rootdir", ".", "-rA", "tests", "reference", "calling"],
                          cwd=tree, env=evaluator_env(), capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    found = outcomes(done)
    for folder in ("tests", "reference", "calling"):
        assert found.get(f"{folder}/test_syllables.py::test_stop_words") == "PASSED", folder


def test_bank_05_suites_pass_on_the_original(tmp_path, monkeypatch):
    """run_suite passes all four suites on the original code, without loading a conftest.py and without the
    caller's PYTHONPATH or PYTEST_ADDOPTS."""
    tree = laid_out(tmp_path)
    poison(tree)
    shadow = tmp_path / "shadow" / "pytest"
    shadow.mkdir(parents=True)
    (shadow / "__init__.py").write_text('raise ImportError("the caller\'s PYTHONPATH was used")\n', encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(shadow.parent))
    monkeypatch.setenv("PYTEST_ADDOPTS", "--an-option-of-the-caller")
    build_bank = load("build_bank")
    for suite in data.SUITES:
        assert build_bank.run_suite(tree, suite) == ("survived", []), suite


# 6. Cleaning and counts on written tables.

OUTCOME = {"k": "killed", "s": "survived", "t": "timeout"}


def row(mid: str, rule: str, suites: str, killers: str = "", fate: str = "", reason: str = "", cls: str = "") -> dict:
    """A row of bank/mutants.csv; `suites` gives kept, reference, calling and kept_calling as k, s or t."""
    line, operator, occurrence = mid.split(":")
    return {"id": mid, "line": line, "rule": rule, "operator": operator, "occurrence": occurrence,
            **{suite: OUTCOME[c] for suite, c in zip(data.SUITES, suites)},
            "killers": killers, "fate": fate, "reason": reason, "class": cls}


def mutant_id(line: int) -> str:
    return f"{line}:core/NumberReplacer:0"


G = "General rule"
K1, K2, K3 = (sha(name.encode()) for name in ("k1", "k2", "k3"))
MEASURED = [
    row(mutant_id(342), G, "tttt"),
    row(mutant_id(343), G, "ssss"),
    row(mutant_id(345), G, "ssss"),
    row(mutant_id(346), G, "ssss"),
    row(mutant_id(347), G, "skkk", K1),
    row(mutant_id(348), G, "kkkk", K2),
    row(mutant_id(349), G, "skss", K3),
    row(mutant_id(351), G, "skss", K3),
    row(mutant_id(352), G, "skss", K1),
]
REVIEW = {mutant_id(342): ("timeout", "the machine was busy"), mutant_id(343): ("equivalent", "same value")}
CLEANED = {  # line: (fate, class)
    342: ("timeout", ""),
    343: ("equivalent", ""),
    345: ("bank", ""),
    346: ("bank", ""),
    347: ("calling", ""),
    348: ("bank", mutant_id(348)),
    349: ("bank", mutant_id(349)),
    351: ("bank", mutant_id(349)),
    352: ("bank", mutant_id(352)),
}


def test_bank_06_cleaning_steps():
    """R6 in order: a confirmed timeout and a reviewed equivalent leave; an unreviewed survivor stays without a
    class; killed by calling and not by kept leaves as calling; the bank's mutants with the same killing
    tests share the id of their first, and a mutant that left does not join them."""
    rows = load("build_bank").clean([dict(r) for r in MEASURED], dict(REVIEW))
    assert {int(r["line"]): (r["fate"], r["class"]) for r in rows} == CLEANED
    assert next(r["reason"] for r in rows if r["id"] == mutant_id(343)) == "same value"


@pytest.mark.parametrize("suite", data.SUITES)
def test_bank_06_timeout_in_any_suite_needs_the_review(suite):
    """A mutant timed out with any suite stops the cleaning unless review.csv confirms it; confirmed, it leaves."""
    measured = row(mutant_id(342), G, "skss", K1) | {suite: "timeout"}
    build_bank = load("build_bank")
    with pytest.raises(SystemExit) as stop:
        build_bank.clean([dict(measured)], {})
    assert stop.value.code not in (0, None)
    [cleaned] = build_bank.clean([dict(measured)], {mutant_id(342): ("timeout", "the machine was busy")})
    assert cleaned["fate"] == "timeout"


@pytest.mark.parametrize("extra", [{mutant_id(350): ("equivalent", "no such mutant")},
                                   {mutant_id(348): ("equivalent", "the reference kills it")}],
                         ids=["unknown-id", "killed-equivalent"])
def test_bank_06_review_of_a_wrong_mutant_stops(extra):
    """A review naming a mutant that does not exist, or as equivalent one the reference kills, stops the cleaning."""
    with pytest.raises(SystemExit) as stop:
        load("build_bank").clean([dict(r) for r in MEASURED], REVIEW | extra)
    assert stop.value.code not in (0, None)


def cleaned_rule(rule: str, line: int, *, floor: int = 0, classes: tuple[int, ...] = (), survived: int = 0,
                 calling: int = 0, equivalent: int = 0, timeout: int = 0) -> list[dict]:
    """Cleaned rows of one rule: floor mutants, mutants only the reference kills in classes of the given
    sizes, survivors, and mutants that left as calling, equivalent or timeout."""
    rows: list[dict] = []

    def add(suites: str, fate: str, killed: bool = False, first: str = "") -> str:
        mid = f"{line}:core/Op{len(rows):02d}:0"
        killers = sha(f"{rule}:{first or mid}".encode()) if killed else ""
        cls = (first or mid) if killed and fate == "bank" else ""
        reason = "written" if fate in ("equivalent", "timeout") else ""
        rows.append(row(mid, rule, suites, killers, fate, reason, cls))
        return mid

    for _ in range(floor):
        add("kkkk", "bank", killed=True)
    for size in classes:
        first = add("skss", "bank", killed=True)
        for _ in range(size - 1):
            add("skss", "bank", killed=True, first=first)
    for _ in range(survived):
        add("ssss", "bank")
    for _ in range(calling):
        add("skkk", "calling", killed=True)
    for _ in range(equivalent):
        add("ssss", "equivalent")
    for _ in range(timeout):
        add("tttt", "timeout")
    return rows


COUNTED = (
    cleaned_rule("General rule", 342, floor=3, classes=(2, 2, 1, 1, 1), survived=1, calling=1, equivalent=1, timeout=1)
    + cleaned_rule("Adverbs in -mente", 357, floor=2, classes=(1,) * 5, calling=2)
    + cleaned_rule("Classification", 163, floor=2, classes=(1,) * 4, survived=2)
    + cleaned_rule("Hyphenated compounds", 198, classes=(1,) * 5, survived=3)
    + cleaned_rule("Contract", 112, floor=2, equivalent=1, timeout=1)
)
COUNTS = {  # (mutants, floor, reference, calling), one per class (mutants, floor, reference), breadth
    "General rule": ((11, 3, 10, 1), (9, 3, 8), True),
    "Adverbs in -mente": ((7, 2, 7, 2), (7, 2, 7), False),
    "Classification": ((8, 2, 6, 0), (8, 2, 6), False),
    "Hyphenated compounds": ((8, 0, 5, 0), (8, 0, 5), True),
    "Contract": ((2, 2, 2, 0), (2, 2, 2), False),
    "overall": ((36, 9, 30, 3), (34, 9, 28), None),
}


def scope(counted: dict, name: str) -> dict:
    return counted["overall"] if name == "overall" else counted["rules"][name]


def test_bank_06_counts():
    """Per rule and overall: mutants, floor, reference and calling of the bank, and the same with one mutant
    per class; mutants that left as calling, with kept+calling killing them, do not stop the counts."""
    counted = load("build_bank").counts([dict(r) for r in COUNTED])
    for name, (main, per_class, _) in COUNTS.items():
        got = scope(counted, name)
        assert tuple(got[k] for k in ("mutants", "floor", "reference", "calling")) == main, name
        assert tuple(got["one_per_class"][k] for k in ("mutants", "floor", "reference")) == per_class, name


def test_bank_06_breadth_edges():
    """A rule enters the breadth count with 8 mutants and 5 apart, not with 7 mutants or 4 apart."""
    counted = load("build_bank").counts([dict(r) for r in COUNTED])
    assert {rule: scope(counted, rule)["breadth"] for rule in data.RULES} == \
        {rule: breadth for rule, (_, _, breadth) in COUNTS.items() if rule != "overall"}


@pytest.mark.parametrize("apart", [4, 5])
def test_bank_06_overall_separation(apart):
    """Reference − floor of 4 overall stops ("nothing runs"); 5 does not."""
    rows = cleaned_rule(G, 342, floor=5, classes=(1,) * apart)
    build_bank = load("build_bank")
    if apart < 5:
        with pytest.raises(SystemExit) as stop:
            build_bank.counts(rows)
        assert stop.value.code not in (0, None)
    else:
        overall = scope(build_bank.counts(rows), "overall")
        assert overall["reference"] - overall["floor"] == 5


@pytest.mark.parametrize(("index", "kept_calling"), [(0, "survived"), (5, "killed")],
                         ids=["floor-not-killed", "beyond-floor-killed"])
def test_bank_06_kept_and_calling_other_than_the_floor_stops(index, kept_calling):
    """On the bank, kept+calling killing other than the floor stops the counts (R7)."""
    rows = cleaned_rule(G, 342, floor=5, classes=(1,) * 5)
    rows[index]["kept_calling"] = kept_calling
    with pytest.raises(SystemExit) as stop:
        load("build_bank").counts(rows)
    assert stop.value.code not in (0, None)


def test_bank_06_suite_stopped_at_the_limit(tmp_path):
    """A suite that hangs is stopped at the limit and its outcome is timeout."""
    tree = laid_out(tmp_path)
    code = tree / "silabas" / "syllables.py"
    code.write_text("import time\ntime.sleep(120)\n" + code.read_text(encoding="utf-8"), encoding="utf-8")
    start = time.monotonic()
    outcome, _ = load("build_bank").run_suite(tree, "kept", timeout=3)
    assert outcome == "timeout"
    assert time.monotonic() - start < 30


# 7. Two runs give the same hashed bytes.

def test_bank_07_two_runs_give_the_same_hashed_bytes(tmp_path):
    """Measure and freeze on two copies whose bank/rules.csv keeps the two lines of hyphenated compounds
    (4 and 2 workers) give the same bank/mutants.csv after each pass, the same bank/bank.json, and the same
    eight hashes, among them those of these files."""
    build_bank = load("build_bank")
    roots = [make_root(tmp_path / f"root{n}", rules=HYPHEN_RULES, review=REVIEW_HEADER) for n in (1, 2)]
    for root, workers in zip(roots, (4, 2)):
        build_bank.measure(root, cosmic_ray=cosmic_ray(), workers=workers, check_committed=False)
    first, second = ((r / "bank" / "mutants.csv").read_bytes() for r in roots)
    assert first == second
    assert len(list(csv.DictReader(io.StringIO(first.decode("utf-8"))))) == data.D1_MUTANTS["Hyphenated compounds"]

    hashes = [build_bank.freeze(root, check_committed=False) for root in roots]
    assert sorted(hashes[0].values()) == sorted(hashes[1].values())
    assert len(hashes[0]) == data.SECTION_3_HASHES
    for name in ("mutants.csv", "bank.json", "kills.csv"):
        first, second = ((r / "bank" / name).read_bytes() for r in roots)
        assert first == second, name
        assert sha(first) in hashes[0].values(), name
    assert_kills_match(roots[0] / "bank")


def assert_kills_match(bank: Path) -> None:
    """R4: kills.csv lists, per mutant, the failing ids of the reference suite whose SHA-256 is its killers."""
    rows = read_csv(bank / "mutants.csv")
    kills = read_csv(bank / "kills.csv")
    assert list(kills[0]) == ["id", "test"] if kills else True
    assert [(k["id"], k["test"]) for k in kills] == sorted((k["id"], k["test"]) for k in kills)
    failing: dict[str, list[str]] = {}
    for k in kills:
        failing.setdefault(k["id"], []).append(k["test"])
    assert set(failing) <= {r["id"] for r in rows}
    for r in rows:
        ids = failing.get(r["id"], [])
        assert r["killers"] == (sha("".join(f"{i}\n" for i in sorted(ids)).encode()) if ids else ""), r["id"]
        assert bool(ids) == (r["reference"] == "killed"), r["id"]


# 8. The real bank.

def committed(name: str) -> Path:
    path = REPO / "bank" / name
    assert path.is_file(), f"bank/{name} is not committed: the bank is not frozen"
    return path


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_bank_08_invariants_of_the_real_bank():
    """In the committed bank/mutants.csv every mutant lies on a line of its rule in bank/rules.csv (I1), has
    one fate (I2), and floor ≤ reference ≤ mutants per rule and overall (I3)."""
    rows = read_csv(committed("mutants.csv"))
    ranges = [(int(r["first"]), int(r["last"]), r["rule"]) for r in read_csv(committed("rules.csv"))]
    assert rows
    for r in rows:
        assert any(first <= int(r["line"]) <= last and rule == r["rule"] for first, last, rule in ranges), r["id"]
        assert r["fate"] in data.FATES, r["id"]
    for name in (*data.RULES, "overall"):
        bank = [r for r in rows if r["fate"] == "bank" and name in ("overall", r["rule"])]
        floor = sum(r["kept"] == "killed" for r in bank)
        reference = sum(r["reference"] == "killed" for r in bank)
        assert floor <= reference <= len(bank), name


MUTANT_ID = re.compile(r"^\d+:[^:]+:\d+$")


def id_lists(node):
    """Every list of mutant ids in a JSON value, and the keys of every object keyed by them."""
    if isinstance(node, dict):
        if node and all(MUTANT_ID.match(k) for k in node):
            yield list(node)
        for value in node.values():
            yield from id_lists(value)
    elif isinstance(node, list):
        if node and all(isinstance(x, str) and MUTANT_ID.match(x) for x in node):
            yield node
        for value in node:
            yield from id_lists(value)


def test_bank_08_bank_json_lists_the_bank():
    """The committed bank/bank.json lists exactly the mutants whose fate is bank in bank/mutants.csv."""
    bank = sorted(r["id"] for r in read_csv(committed("mutants.csv")) if r["fate"] == "bank")
    listed = [sorted(ids) for ids in id_lists(json.loads(committed("bank.json").read_text(encoding="utf-8")))]
    assert bank in listed


def test_bank_08_kills_csv_matches_killers():
    """R4: the committed bank/kills.csv gives each mutant the failing ids whose SHA-256 is its killers."""
    committed("kills.csv")
    assert_kills_match(REPO / "bank")
