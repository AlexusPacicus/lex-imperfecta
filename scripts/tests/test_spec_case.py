"""The verification of specs/case.md, section 7: one test per item, written before the scripts."""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import spec_data as S
from conftest import REPO, SCRIPTS, blob, build, collected_ids, copy, git, load, run_pytest, sha

SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "case.md"))  # a broken copy shows 13 and the guard red


def files_under(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


def all_outputs(root: Path) -> dict[str, bytes]:
    out = {f"case/{p}": (root / "case" / p).read_bytes() for p in files_under(root / "case")}
    out |= {f"reference/{p}": (root / "reference" / p).read_bytes() for p in files_under(root / "reference")}
    return out


def asserts_by_function(source: str) -> dict[str, list[str]]:
    tree = ast.parse(source)
    found = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            found[node.name] = [ast.unparse(n.test) for n in ast.walk(node) if isinstance(n, ast.Assert)]
    return found


def literal(source: str, name: str):
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} not found")


def word_lists_keys(source: str) -> set[str]:
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "WORD_LISTS" for t in node.targets):
            return {ast.literal_eval(k) for k in node.value.keys}
    raise AssertionError("WORD_LISTS not found")


def shasum_folder(folder: Path) -> str:
    """The hash of a folder by FIXED.md, computed with shasum and LC_ALL=C sort, not with the scripts."""
    cmd = "find . -type f | sed 's|^\\./||' | LC_ALL=C sort | while IFS= read -r f; do shasum -a 256 \"$f\"; done | shasum -a 256"
    out = subprocess.run(["/bin/sh", "-c", cmd], cwd=folder, capture_output=True, text=True, check=True).stdout
    return out.split()[0]


def printed(text: str) -> dict[str, str]:
    return {m.group(2).rstrip("/"): m.group(1) for m in re.finditer(r"^([0-9a-f]{64})  (\S.*)$", text, re.M)}


def fake_clone(ests: Path, folder: Path, change) -> str:
    """A clone of esTS with one change committed on top of the pinned commit; returns that commit."""
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", str(ests), str(folder)], check=True)
    git(folder, "checkout", "-q", S.PIN)
    change(folder)
    git(folder, "add", "-A")
    git(folder, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "injected failure")
    return git(folder, "rev-parse", "HEAD").decode().strip()


# -- Guard: the data written out here is the specification's -------------------------------------

def test_spec_data_matches_the_spec():
    spec = SPEC.read_text(encoding="utf-8")
    for text in [S.HEADER, S.STOP_WORDS_KEPT, S.STOP_WORDS_REFERENCE,
                 *[t for t in S.FIXED.values() if t]]:
        assert text.rstrip("\n") in spec, text[:60]
    for line in [*S.D3_REMOVED, S.D3_REWRITTEN["case/tests/test_syllables.py"][0]]:
        assert line in spec, line


# -- Item 1 ----------------------------------------------------------------------------------------

def test_item_01_a_clone_without_the_pinned_commit_is_refused(tmp_path):
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "-q")
    (other / "x").write_text("x")
    git(other, "add", "x")
    git(other, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x")
    with pytest.raises(SystemExit) as stop:
        build(other, tmp_path / "root")
    assert stop.value.code not in (0, None)


def test_item_01_another_checkout_and_local_changes_reach_no_output(ests, built, tmp_path):
    clone = tmp_path / "clone"
    subprocess.run(["git", "clone", "-q", "--shared", str(ests), str(clone)], check=True)
    git(clone, "checkout", "-q", "71d761768496a0e2346b291c2766dc6113e561dd")
    with open(clone / "ests" / "syllables.py", "a", encoding="utf-8") as f:
        f.write("# a local change\n")
    for rel, old, new in (("tests/test_syllables.py", '("casa", "ca-sa", [0]),', '("casa", "c-asa", [1]),'),
                          ("tests/data/syllables.tsv", "a\ta\t0\n", "a\tx\t1\n"),
                          ("tests/test_parameters.py", 'lambda: syllabify(None)', 'lambda: syllabify(0)')):
        text = (clone / rel).read_text(encoding="utf-8")
        assert text.count(old) >= 1, (rel, old)
        (clone / rel).write_text(text.replace(old, new, 1), encoding="utf-8")
    other = build(clone, tmp_path / "root")
    expected = sorted([f"case/{f}" for f in S.CASE_FILES] + [f"reference/{f}" for f in S.REFERENCE_FILES])
    assert sorted(all_outputs(built.root)) == expected
    assert all_outputs(other.root) == all_outputs(built.root)


# -- Item 2 ----------------------------------------------------------------------------------------

def test_item_02_byte_outputs_and_constants(ests, built):
    for out, up in S.BYTE.items():
        assert sha((built.root / out).read_bytes()) == sha(blob(ests, up)), out
    lines = blob(ests, "ests/constants.py").decode("utf-8").splitlines(keepends=True)
    first, last = S.CONSTANTS_LINES
    expected = S.HEADER + "\n" + "".join(lines[first - 1:last])
    constants = (built.root / "case/silabas/constants.py").read_text(encoding="utf-8")
    assert constants == expected
    names = [t.id for n in ast.parse(constants).body if isinstance(n, ast.Assign) for t in n.targets]
    assert tuple(names) == S.CONSTANTS


# -- Item 3 ----------------------------------------------------------------------------------------

def test_item_03_imports_without_ests_or_anyts(built, tmp_path):
    case = copy(built.root / "case", tmp_path / "case")
    code = ("import importlib.util as u, sys; sys.path.insert(0, sys.argv[1]);"
            "assert u.find_spec('ests') is None and u.find_spec('anyts') is None;"
            "import silabas.syllables; from silabas.exceptions import SourceTypeError;"
            "assert issubclass(SourceTypeError, TypeError)")
    done = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(case)], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


# -- Item 4 ----------------------------------------------------------------------------------------

def test_item_04_the_kept_suite_passes_with_a_plain_pytest(built, tmp_path):
    case = copy(built.root / "case", tmp_path / "case")
    done = run_pytest(["-q"], cwd=case)
    assert done.returncode == 0, done.stdout + done.stderr


# -- Item 5 ----------------------------------------------------------------------------------------

def test_item_05_the_reference_suite_passes(built, tmp_path):
    case = copy(built.root / "case", tmp_path / "case")
    reference = copy(built.root / "reference", tmp_path / "reference")
    done = run_pytest(["-q", "--import-mode=importlib", "."], cwd=reference, pythonpath=case)
    assert done.returncode == 0, done.stdout + done.stderr


# -- Item 6 ----------------------------------------------------------------------------------------

def test_item_06_the_unsplit_human_tests_pass_on_the_prepared_code(ests, built, tmp_path):
    case = copy(built.root / "case", tmp_path / "case")
    human = tmp_path / "human"
    (human / "data").mkdir(parents=True)
    source = blob(ests, "tests/test_syllables.py").decode("utf-8")
    assert source.count("from ests.syllables import") == 1
    (human / "test_syllables.py").write_text(source.replace("from ests.syllables import",
                                                            "from silabas.syllables import"), encoding="utf-8")
    (human / "data" / "syllables.tsv").write_bytes(blob(ests, "tests/data/syllables.tsv"))
    params = blob(ests, "tests/test_parameters.py").decode("utf-8")
    for call in ('syllabify(None)', 'count_syllables(["gato"])', 'stress_type(5)'):
        assert f"lambda: {call}" in params, call
    (human / "test_three_checks.py").write_text(
        "import pytest\n"
        "from silabas.exceptions import SourceTypeError\n"
        "from silabas.syllables import count_syllables, stress_type, syllabify\n\n\n"
        "@pytest.mark.parametrize('call', [lambda: syllabify(None), lambda: count_syllables(['gato']),"
        " lambda: stress_type(5)])\n"
        "def test_word_lists(call):\n"
        "    with pytest.raises(SourceTypeError):\n"
        "        call()\n", encoding="utf-8")
    done = run_pytest(["-q", "--import-mode=importlib", "."], cwd=human, pythonpath=case)
    assert done.returncode == 0, done.stdout + done.stderr


# -- Item 7 ----------------------------------------------------------------------------------------

def test_item_07_every_assertion_in_one_place(ests, built):
    upstream = asserts_by_function(blob(ests, "tests/test_syllables.py").decode("utf-8"))
    kept = asserts_by_function((built.root / "case/tests/test_syllables.py").read_text(encoding="utf-8"))
    reference = asserts_by_function((built.root / "reference/test_syllables.py").read_text(encoding="utf-8"))
    assert kept == S.D2_KEPT
    assert reference == S.D2_REFERENCE
    placed = sorted([a for v in kept.values() for a in v] + [a for v in reference.values() for a in v])
    expected = sorted([a for v in upstream.values() for a in v] + ["not differences"])  # the split one
    assert placed == expected
    params = {side: word_lists_keys((built.root / f).read_text(encoding="utf-8"))
              for side, f in (("kept", "case/tests/test_parameters.py"), ("ref", "reference/test_parameters.py"))}
    assert params == {"kept": S.WORD_LISTS_KEPT, "ref": S.WORD_LISTS_REFERENCE}


def statements_by_function(source: str) -> dict[str, list[str]]:
    """The statements of each test function that are not asserts and not its docstring."""
    out = {}
    for node in ast.parse(source).body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            body = [n for n in node.body if not isinstance(n, ast.Assert)
                    and not (isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
            out[node.name] = [ast.unparse(n) for n in body]
    return out


def test_item_07_setup_lines_follow_upstream(ests, built):
    upstream = statements_by_function(blob(ests, "tests/test_syllables.py").decode("utf-8"))
    kept = statements_by_function((built.root / "case/tests/test_syllables.py").read_text(encoding="utf-8"))
    reference = statements_by_function((built.root / "reference/test_syllables.py").read_text(encoding="utf-8"))
    for name, lines in kept.items():
        if name != "test_stop_words":  # its halves are fixed texts (item 15)
            assert set(lines) <= set(upstream[name]), name
    for name, lines in reference.items():
        if name != "test_stop_words":
            assert lines == upstream[name], name


def test_item_07_collected_ids_are_those_d2_implies(built, tmp_path):
    case = copy(built.root / "case", tmp_path / "case")
    reference = copy(built.root / "reference", tmp_path / "reference")
    ids = {}
    for out, n in S.IDS.items():
        side, rel = out.split("/", 1)
        folder = case if side == "case" else reference
        path = folder / rel.removeprefix("tests/") if side == "reference" else folder / rel
        found = collected_ids(path, cwd=folder, pythonpath=case if side == "reference" else None)
        assert len(found) == n, (out, len(found))
        ids[out] = found
    for name in ("test_words", "test_decomposed_input"):
        kept = {i.split("::", 1)[1] for i in ids["case/tests/test_syllables.py"] if f"::{name}[" in i}
        ref = {i.split("::", 1)[1] for i in ids["reference/test_syllables.py"] if f"::{name}[" in i}
        assert kept == ref and kept, name


# -- Item 8 ----------------------------------------------------------------------------------------

def test_item_08_the_kept_tsv_and_both_words_tables(ests, built):
    up_rows = [l.split("\t") for l in blob(ests, "tests/data/syllables.tsv").decode("utf-8").splitlines()
               if not l.startswith("#")]
    kept_rows = [l.split("\t") for l in (built.root / "case/tests/data/syllables.tsv").read_text(encoding="utf-8").splitlines()
                 if not l.startswith("#")]
    assert len(up_rows) == len(kept_rows) == S.TSV_ROWS
    assert kept_rows == [r[:2] for r in up_rows]
    up_words = literal(blob(ests, "tests/test_syllables.py").decode("utf-8"), "WORDS")
    kept = literal((built.root / "case/tests/test_syllables.py").read_text(encoding="utf-8"), "WORDS")
    ref = literal((built.root / "reference/test_syllables.py").read_text(encoding="utf-8"), "WORDS")
    assert len(up_words) == S.WORDS_TUPLES
    assert kept == [(w, s) for w, s, _ in up_words]
    assert ref == up_words


# -- Item 9 ----------------------------------------------------------------------------------------

def breaches(split, folder: Path) -> list[str]:
    return list(split.check_kept(folder))


def test_item_09_the_real_kept_tests_hold_i6_to_i8(built):
    tests = built.root / "case/tests"
    assert files_under(tests) == sorted(f.removeprefix("tests/") for f in S.CASE_FILES if f.startswith("tests/"))
    for path in tests.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            for name in S.STRESS_NAMES:
                assert name not in text, (path, name)
            for word in S.STRESS_WORDS:
                assert word not in text.lower(), (path, word)
    rows = [l for l in (tests / "data/syllables.tsv").read_text(encoding="utf-8").splitlines() if not l.startswith("#")]
    assert all(len(r.split("\t")) == 2 for r in rows)
    assert all(len(t) == 2 for t in literal((tests / "test_syllables.py").read_text(encoding="utf-8"), "WORDS"))
    assert breaches(load("split_tests"), tests) == []


def clean_kept(folder: Path) -> Path:
    """A small kept-tests folder that holds I6-I8, built here so that R14 is tested on its own."""
    (folder / "data").mkdir(parents=True)
    (folder / "conftest.py").write_text(S.FIXED["case/tests/conftest.py"], encoding="utf-8")
    (folder / "test_syllables.py").write_text(
        'from silabas.syllables import count_syllables, syllabify\n\nWORDS = [\n    ("casa", "ca-sa"),\n]\n',
        encoding="utf-8")
    (folder / "test_parameters.py").write_text('WORD_LISTS = {"syllabify": lambda: syllabify(None)}\n', encoding="utf-8")
    (folder / "data/syllables.tsv").write_text("# Spanish stop words of spaCy with their syllables.\na\ta\n",
                                               encoding="utf-8")
    return folder


@pytest.mark.parametrize("line", ["# word_stress", "# _analyze", "# stress", "# aguda", "# esdru\u0301jula"])
@pytest.mark.parametrize("target", ["conftest.py", "test_syllables.py", "test_parameters.py", "data/syllables.tsv"])
def test_item_09_r14_fires_on_each_file(tmp_path, target, line):
    split = load("split_tests")
    assert breaches(split, clean_kept(tmp_path / "clean")) == []
    tests = clean_kept(tmp_path / "tests")
    with open(tests / target, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    assert breaches(split, tests)


def test_item_09_r14_fires_on_a_third_column_and_a_three_element_tuple(tmp_path):
    split = load("split_tests")
    tests = clean_kept(tmp_path / "a")
    tsv = tests / "data/syllables.tsv"
    lines = tsv.read_text(encoding="utf-8").splitlines(keepends=True)
    i = next(n for n, l in enumerate(lines) if not l.startswith("#"))
    lines[i] = lines[i].rstrip("\n") + "\t0\n"
    tsv.write_text("".join(lines), encoding="utf-8")
    assert breaches(split, tests)
    tests = clean_kept(tmp_path / "b")
    words = tests / "test_syllables.py"
    text = words.read_text(encoding="utf-8")
    assert '("casa", "ca-sa"),' in text
    words.write_text(text.replace('("casa", "ca-sa"),', '("casa", "ca-sa", [0]),', 1), encoding="utf-8")
    assert breaches(split, tests)


@pytest.mark.parametrize("change", ["one field", "one element", "non-literal", "syntax error"])
def test_item_09_r14_fires_on_too_few_fields_and_an_unreadable_words(tmp_path, change):
    split = load("split_tests")
    tests = clean_kept(tmp_path / "t")
    if change == "one field":
        tsv = tests / "data/syllables.tsv"
        tsv.write_text(tsv.read_text(encoding="utf-8").replace("a\ta\n", "a\n"), encoding="utf-8")
    else:
        words = tests / "test_syllables.py"
        new = {"one element": '("casa",),', "non-literal": "(casa, x),", "syntax error": '("casa", "ca-sa"'}[change]
        words.write_text(words.read_text(encoding="utf-8").replace('("casa", "ca-sa"),', new), encoding="utf-8")
    assert breaches(split, tests)


# -- Item 10 ---------------------------------------------------------------------------------------

def test_item_10_two_processes_give_the_same_hashes(ests, tmp_path):
    roots = []
    for name in ("one", "two"):
        root = tmp_path / name
        code = ("import sys; sys.path[:0] = [sys.argv[1], sys.argv[2]]; import conftest;"
                "from pathlib import Path; conftest.build(Path(sys.argv[3]), Path(sys.argv[4]))")
        done = subprocess.run([sys.executable, "-c", code, str(SCRIPTS / "tests"), str(SCRIPTS), str(ests), str(root)],
                              capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "PYTHONHASHSEED": "random"})
        assert done.returncode == 0, done.stderr
        roots.append(root)
    first, second = (json.loads((r / "case.provenance.json").read_text(encoding="utf-8")) for r in roots)
    assert first["prepare_case"]["hashes"] == second["prepare_case"]["hashes"]
    assert first["split_tests"]["hashes"] == second["split_tests"]["hashes"]
    assert all_outputs(roots[0]) == all_outputs(roots[1])


# -- Item 11 ---------------------------------------------------------------------------------------

def test_item_11_no_ests_import_is_left(built):
    py = [p for f in ("case", "reference") for p in (built.root / f).rglob("*.py")]
    assert len(py) == len([f for f in S.CASE_FILES + S.REFERENCE_FILES if f.endswith(".py")])
    for folder in ("case", "reference"):
        for path in (built.root / folder).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                    [node.module or ""] if isinstance(node, ast.ImportFrom) else []
                assert not any(n == "ests" or n.startswith("ests.") for n in names), path


# -- Item 12 ---------------------------------------------------------------------------------------

def _drop(path: str, old: str, new: str = ""):
    def change(clone: Path):
        target = clone / path
        if old is None:
            target.unlink()
            return
        text = target.read_text(encoding="utf-8")
        assert old in text, old
        target.write_text(text.replace(old, new, 1), encoding="utf-8")
    return change


PREPARE_FAILURES = {
    "missing upstream file": _drop("ests/constants.py", None),
    "missing constant": _drop("ests/constants.py", 'DIGRAPHS = ("ch", "ll", "rr", "qu", "gu")\n'),
    "NOTICE differs from CITATION.cff": _drop("CITATION.cff", "version: 0.10.1", "version: 0.10.2"),
    "CITATION.cff lacks a field": _drop("CITATION.cff", "doi: 10.5281/zenodo.22924655\n"),
    "a name among the constants that is not one of the eight": _drop("ests/constants.py", 'WEAK_VOWELS = "iuü"',
                                                                     'AAA = "iuü"'),
    "lines 4-45 of the constants that are not Python": _drop("ests/constants.py", 'WEAK_VOWELS = "iuü"',
                                                            'WEAK_VOWELS = ("iuü"'),
}
SPLIT_FAILURES = {
    "test function D2 does not list": _drop("tests/test_syllables.py", "def test_stop_words():",
                                            "def test_extra():\n    assert syllabify(\"a\") == [\"a\"]\n\n\ndef test_stop_words():"),
    "WORD_LISTS entry D2 does not list": _drop("tests/test_parameters.py", '    "syllabify": lambda: syllabify(None),\n',
                                               '    "syllabify": lambda: syllabify(None),\n    "syllabify(1)": lambda: syllabify(1),\n'),
    "listed entry missing": _drop("tests/test_parameters.py", '    "count_syllables": lambda: count_syllables(["gato"]),\n'),
    "assertion D2 does not place": _drop("tests/test_syllables.py", '    assert syllabify("casa") is not syllabify("casa")\n',
                                         '    assert syllabify("casa") is not syllabify("casa")\n    assert syllabify("b") == ["b"]\n'),
    "missing upstream file": _drop("tests/test_parameters.py", None),
    "a kept line names stress (R14)": _drop("tests/test_syllables.py", "    # Diphthongs, hiatuses, triphthongs\n",
                                            "    # Diphthongs and stress\n"),
    "a test function D2 lists is missing": _drop("tests/test_syllables.py", "def test_stress_type(", "def check_stress_type("),
    "an assertion D2 places is missing": _drop("tests/test_syllables.py", "    assert stress_type(word) == expected\n",
                                               "    pass\n"),
    "a D3 line twice": _drop("tests/test_syllables.py", "    # Stress by accent and ending\n",
                             "    # Stress by accent and ending\n    # Stress by accent and ending\n"),
    "a D3 line missing": _drop("tests/test_syllables.py", "    # Adverbs in -mente and look-alikes\n"),
    "a WORDS line that is not a tuple of three": _drop("tests/test_syllables.py", '("casa", "ca-sa", [0]),',
                                                       '("casa", "ca-sa"),'),
    "a TSV row of two fields": _drop("tests/data/syllables.tsv", "a\ta\t0\n", "a\ta\n"),
    "a TSV row of four fields": _drop("tests/data/syllables.tsv", "a\ta\t0\n", "a\ta\t0\tx\n"),
    "a WORD_LISTS entry on two lines": _drop("tests/test_parameters.py", '    "syllabify": lambda: syllabify(None),\n',
                                             '    "syllabify": lambda: syllabify(\n        None),\n'),
    "an assertion D2 does not place, sorting last": _drop("tests/test_syllables.py",
                                                          '    assert word_stresses("fácilmente") == [0, 2]\n',
                                                          '    assert word_stresses("fácilmente") == [0, 2]\n'
                                                          '    assert word_stresses("z") == []\n'),
    "the D3 docstring missing": _drop("tests/test_syllables.py", '"""Syllables and stress of the spaCy stop words',
                                      '"""Syllables of the spaCy stop words'),
    "the D3 docstring twice": _drop("tests/test_syllables.py", "    assert len(rows) == 520\n",
                                    '    """Syllables and stress of the spaCy stop words, frozen in '
                                    'tests/data/syllables.tsv"""\n    assert len(rows) == 520\n'),
    "a listed entry changed": _drop("tests/test_parameters.py", "lambda: syllabify(None)", "lambda: syllabify(nil)"),
    "a D3 line of the TSV changed, sorting first": _drop("tests/data/syllables.tsv", "# Spanish stop words of spaCy",
                                                         "# A Spanish stop words of spaCy"),
    "a D3 line of the TSV changed, sorting last": _drop("tests/data/syllables.tsv", "# Spanish stop words of spaCy",
                                                        "# Z Spanish stop words of spaCy"),
}


@pytest.mark.parametrize("failure", sorted(PREPARE_FAILURES))
def test_item_12_prepare_stops_and_leaves_no_output(ests, tmp_path, failure):
    commit = fake_clone(ests, tmp_path / "clone", PREPARE_FAILURES[failure])
    root = tmp_path / "root"
    root.mkdir()
    with pytest.raises(SystemExit) as stop:
        load("prepare_case").prepare(tmp_path / "clone", root, commit=commit, check_committed=False)
    assert stop.value.code not in (0, None)
    assert sorted(p.name for p in root.iterdir()) == []


@pytest.mark.parametrize("failure", sorted(SPLIT_FAILURES))
def test_item_12_split_stops_and_leaves_no_output(ests, built, tmp_path, failure):
    commit = fake_clone(ests, tmp_path / "clone", SPLIT_FAILURES[failure])
    root = tmp_path / "root"
    root.mkdir()
    load("prepare_case").prepare(ests, root, check_committed=False)
    before = {p: (root / p).read_bytes() for p in files_under(root)}
    from conftest import fixed_md
    import pytest as _pytest
    with pytest.raises(SystemExit) as stop:
        load("split_tests").split(tmp_path / "clone", root, commit=commit, check_committed=False,
                                  fixed_md=fixed_md(tmp_path, _pytest.__version__))
    assert stop.value.code not in (0, None)
    assert {p: (root / p).read_bytes() for p in files_under(root)} == before


def _prepared(ests: Path, tmp_path: Path) -> Path:
    root = tmp_path / "root"
    root.mkdir()
    load("prepare_case").prepare(ests, root, check_committed=False)
    return root


def _split_refuses(root: Path, before: dict, **kw) -> None:
    with pytest.raises(SystemExit) as stop:
        load("split_tests").split(root=root, check_committed=False, **kw)
    assert stop.value.code not in (0, None)
    assert {p: (root / p).read_bytes() for p in files_under(root)} == before


@pytest.mark.parametrize("version", ["0.0.0", "99.0.0"])
def test_item_12_split_refuses_another_pytest(ests, tmp_path, version):
    from conftest import fixed_md
    root = _prepared(ests, tmp_path)
    _split_refuses(root, {p: (root / p).read_bytes() for p in files_under(root)}, ests=ests,
                   fixed_md=fixed_md(tmp_path, version))


def test_item_12_split_refuses_a_clone_without_the_pin(ests, tmp_path):
    from conftest import fixed_md
    import pytest as _pytest
    root = _prepared(ests, tmp_path)
    other = tmp_path / "other"
    other.mkdir()
    git(other, "init", "-q")
    _split_refuses(root, {p: (root / p).read_bytes() for p in files_under(root)}, ests=other,
                   fixed_md=fixed_md(tmp_path, _pytest.__version__))


def test_item_12_split_refuses_a_changed_prepared_file(ests, tmp_path):
    from conftest import fixed_md
    import pytest as _pytest
    root = _prepared(ests, tmp_path)
    with open(root / "case/NOTICE", "a", encoding="utf-8") as f:
        f.write("changed after prepare_case.py\n")
    _split_refuses(root, {p: (root / p).read_bytes() for p in files_under(root)}, ests=ests,
                   fixed_md=fixed_md(tmp_path, _pytest.__version__))


def test_item_12_split_force(ests, tmp_path):
    from conftest import fixed_md
    import pytest as _pytest
    root = tmp_path / "root"
    build(ests, root)
    before = {p: (root / p).read_bytes() for p in files_under(root)}
    md = fixed_md(tmp_path, _pytest.__version__)
    _split_refuses(root, before, ests=ests, fixed_md=md)
    load("split_tests").split(ests, root, force=True, check_committed=False, fixed_md=md)
    assert {p: (root / p).read_bytes() for p in files_under(root)} == before
    (root / "case/tests/stray.py").write_text("", encoding="utf-8")
    _split_refuses(root, {p: (root / p).read_bytes() for p in files_under(root)}, ests=ests, force=True,
                   fixed_md=md)


def test_item_12_the_command_line_runs_and_refuses_uncommitted_scripts(ests, built, tmp_path):
    """R10 and R17 as a real run uses them, no bypass: the scripts under test, committed in a new repository."""
    study = tmp_path / "study"
    (study / "scripts").mkdir(parents=True)
    for rel in ("scripts/prepare_case.py", "scripts/split_tests.py", "FIXED.md"):
        shutil.copyfile(REPO / rel, study / rel)
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")} | {"PYTHONDONTWRITEBYTECODE": "1"}
    git(study, "init", "-q")
    git(study, "add", "-A")
    git(study, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "the scripts under test")
    out = tmp_path / "out"
    out.mkdir()
    for script in ("prepare_case.py", "split_tests.py"):
        done = subprocess.run([sys.executable, str(study / "scripts" / script), "--ests", str(ests), "--root", str(out)],
                              capture_output=True, text=True, env=env)
        assert done.returncode == 0, done.stderr
    assert all_outputs(out) == all_outputs(built.root)
    with open(study / "scripts/prepare_case.py", "a", encoding="utf-8") as f:
        f.write("# an uncommitted change\n")
    for script in ("prepare_case.py", "split_tests.py"):
        done = subprocess.run([sys.executable, str(study / "scripts" / script), "--ests", str(ests), "--root",
                               str(out), "--force"], capture_output=True, text=True, env=env)
        assert done.returncode != 0 and "uncommitted" in done.stderr, (script, done.stderr)
    assert all_outputs(out) == all_outputs(built.root)


def test_item_12_prepare_force_drops_the_split_outputs(ests, tmp_path):
    root = tmp_path / "root"
    build(ests, root)
    load("prepare_case").prepare(ests, root, force=True, check_committed=False)
    assert not (root / "reference").exists()
    assert files_under(root / "case") == sorted(f for f in S.CASE_FILES if f not in
                                                ("tests/data/syllables.tsv", "tests/test_parameters.py",
                                                 "tests/test_syllables.py"))
    assert "split_tests" not in json.loads((root / "case.provenance.json").read_text(encoding="utf-8"))


# -- Item 13 ---------------------------------------------------------------------------------------

def test_item_13_every_traceability_row_names_something_that_exists():
    spec = SPEC.read_text(encoding="utf-8")
    defined = set(re.findall(r"^- (R\d+|I\d+)\.", spec, re.M))
    section = spec.split("## 8. Traceability", 1)[1].split("\n## ", 1)[0]
    rows = [l for l in section.splitlines() if l.startswith("| ") and not l.startswith("| Obligation")]
    assert len(rows) >= 10
    for row in rows:
        covered = row.rstrip(" |").rsplit("|", 1)[1]
        named = set()
        for a, b in re.findall(r"\b([RI]\d+)(?:–([RI]\d+))?", covered):
            named.add(a)
            if b:
                named |= {f"{a[0]}{n}" for n in range(int(a[1:]), int(b[1:]) + 1)}
        assert (named and named <= defined) or "out of scope" in covered, row


# -- Item 14 ---------------------------------------------------------------------------------------

def test_item_14_printed_hashes_equal_shasum(built):
    shown = printed(built.printed_prepare) | printed(built.printed_split)
    expected_paths = {"case/silabas", "case/LICENSE", "case/NOTICE", "case/pyproject.toml", "case/tests/conftest.py",
                      "scripts/split_tests.py", "case/tests/test_syllables.py", "case/tests/test_parameters.py",
                      "case/tests/data", "reference", "case"}
    assert set(shown) == expected_paths
    for path, digest in shown.items():
        target = REPO / path if path.startswith("scripts/") else built.root / path
        assert digest == (shasum_folder(target) if target.is_dir() else sha(target.read_bytes())), path
    names = subprocess.run(["/bin/sh", "-c", "printf 'constants.py\\n__init__.py\\n' | LC_ALL=C sort"],
                           capture_output=True, text=True, check=True).stdout.split()
    assert names == ["__init__.py", "constants.py"]


# -- Item 15 ---------------------------------------------------------------------------------------

def test_item_15_fixed_texts_and_d3(built):
    for out, text in S.FIXED.items():
        assert (built.root / out).read_bytes() == text.encode("utf-8"), out
    assert (built.root / "case/silabas/__init__.py").stat().st_size == 0
    assert (built.root / "case/silabas/constants.py").read_text(encoding="utf-8").splitlines(keepends=True)[0] == S.HEADER
    for out, lines in S.D3_REWRITTEN.items():
        have = (built.root / out).read_text(encoding="utf-8").splitlines()
        for line in lines:
            assert line in have, (out, line)
            assert line.strip() in built.printed_split, line
    kept = (built.root / "case/tests/test_syllables.py").read_text(encoding="utf-8")
    for line in S.D3_REMOVED:
        assert line not in kept, line
        assert line in built.printed_split, line
    assert S.STOP_WORDS_KEPT in kept
    assert S.STOP_WORDS_REFERENCE in (built.root / "reference/test_syllables.py").read_text(encoding="utf-8")
    notice = (built.root / "case/NOTICE").read_text(encoding="utf-8").lower()
    assert not any(w in notice for w in S.STRESS_WORDS)


def test_item_15_comments_and_docstrings_follow_upstream(ests, built):
    up = blob(ests, "tests/test_syllables.py").decode("utf-8").splitlines()
    comments = [l for l in up if l.strip().startswith("#")]
    rewrite = {"# Word, syllables, stressed syllables; checked by hand against the RAE rules": S.D3_REWRITTEN[
        "case/tests/test_syllables.py"][0]}
    kept = [l for l in (built.root / "case/tests/test_syllables.py").read_text(encoding="utf-8").splitlines()
            if l.strip().startswith("#")]
    ref = [l for l in (built.root / "reference/test_syllables.py").read_text(encoding="utf-8").splitlines()
           if l.strip().startswith("#")]
    assert kept == [rewrite.get(l, l) for l in comments if l.strip() not in S.D3_REMOVED]
    assert ref == comments
    first = blob(ests, "tests/test_parameters.py").decode("utf-8").splitlines()[0]
    for out in ("case/tests/test_parameters.py", "reference/test_parameters.py"):
        assert (built.root / out).read_text(encoding="utf-8").splitlines()[0] == first, out


# -- Item 16 ---------------------------------------------------------------------------------------

def test_item_16_exactly_the_listed_files(built):
    assert files_under(built.root / "case") == S.CASE_FILES
    assert files_under(built.root / "reference") == S.REFERENCE_FILES


# -- Item 17 ---------------------------------------------------------------------------------------

def test_item_17_provenance(built, tmp_path):
    import pytest as _pytest
    provenance = json.loads((built.root / "case.provenance.json").read_text(encoding="utf-8"))
    case = copy(built.root / "case", tmp_path / "case")
    ids = []
    for rel in ("tests/test_parameters.py", "tests/test_syllables.py"):
        ids += collected_ids(case / rel, cwd=case)
    split = provenance["split_tests"]
    assert sorted(split["kept_test_ids"]) == sorted(ids)
    assert split["pytest"] == _pytest.__version__
    shown = printed(built.printed_prepare) | printed(built.printed_split)
    recorded = provenance["prepare_case"]["hashes"] | split["hashes"]
    assert {k.rstrip("/"): v for k, v in recorded.items()} == shown
    for part in ("prepare_case", "split_tests"):
        assert re.fullmatch(r"[0-9a-f]{40}", provenance[part]["commit"]), part
    assert provenance["prepare_case"]["esTS"]["commit"] == S.PIN
    assert provenance["prepare_case"]["anyTS"]["commit"].startswith(S.ANYTS_COMMIT[:7])
    import platform
    for part in ("prepare_case", "split_tests"):
        assert provenance[part]["python"] == platform.python_version(), part
        assert provenance[part]["pytest"] == _pytest.__version__, part
