#!/usr/bin/env python3
"""Splits the human tests of esTS (specs/case.md): writes the kept tests to `case/tests/` and the
reference tests to `reference/`, prints the hashes of rows 2 and 3 of FIXED.md and the case's hash,
and records its part of `case.provenance.json`.

    python3 scripts/split_tests.py --ests <esTS clone> [--root <folder>] [--force]

Runs after prepare_case.py. Reads every upstream file from the pinned commit (R1); uses no network
(R2); refuses to run with uncommitted changes in `scripts/` (R10), or unless FIXED.md fixes the
pytest that runs (section 4). Places every assertion as D2 says and stops on anything D2 does not
list (section 6); rewrites the lines of D3 and prints each; exits non-zero if a kept file breaks
I6, I7 or I8 (R14). Writes to a temporary folder and moves the outputs into place only at the end.
Standard library only, and nothing imported from the study's repository: this file is row 2.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# [R1]
PIN = "a17b139503f172917363d99826eb84f7d8acabf0"
# [S4]
PYTEST = Path(sys.executable).with_name("pytest")
VERSIONS_ROW = "| The versions of Python and of pytest that the runs and the scoring use |"
# [I6]
STRESS_NAMES = ("word_stress", "word_stresses", "stress_type", "_analyze")
# [I7]
STRESS_WORDS = ("stress", "aguda", "llana", "esdrújula", "sobresdrújula")
# [I4, S6]
FUNCTIONS = ("syllabify", "count_syllables", "stress_type")

# D2: the assert statements of each upstream test function (ast.unparse), and the side of each.
# [I4, S6]
UPSTREAM = {
    "test_words": {"syllabify(word) == (syllables.split('-') if syllables else [])": "kept",
                   "word_stresses(word) == stresses": "reference",
                   "word_stress(word) == (stresses[-1] if stresses else None)": "reference",
                   "count_syllables(word) == (len(syllables.split('-')) if syllables else 0)": "kept"},
    "test_stress_type": {"stress_type(word) == expected": "reference"},
    "test_results_are_copies": {"syllabify('casa') is not syllabify('casa')": "kept",
                                "word_stresses('fácilmente') == [0, 2]": "reference"},
    "test_decomposed_input": {"decomposed != word": "kept", "syllabify(decomposed) == syllabify(word)": "kept",
                              "word_stresses(decomposed) == word_stresses(word)": "reference",
                              "stress_type(decomposed) == stress_type(word)": "reference"},
    "test_single_analysis_cache": {"_analyze.cache_info().misses == 1": "reference",
                                   "_analyze.cache_info().hits == 3": "reference"},
    "test_stop_words": {"len(rows) == 520": "kept", "not differences": "both halves"},
}
# [I4, S6]
WORD_LISTS = {"syllabify": ("syllabify(None)", "kept"), "count_syllables": ('count_syllables(["gato"])', "kept"),
              "stress_type": ("stress_type(5)", "reference")}

# D3, as (upstream line, kept line or None for removed).
# [R13]
D3_TESTS = [
    ("# Word, syllables, stressed syllables; checked by hand against the RAE rules",
     "# Word and syllables; checked by hand against the RAE rules"),
    ("    # Stress by accent and ending", None),
    ("    # Adverbs in -mente and look-alikes", None),
    ("    # The diaeresis of verse: a hiatus that leaves the stress to the rules of the word", None),
]
D3_DOCSTRING = ('    """Syllables and stress of the spaCy stop words, frozen in tests/data/syllables.tsv"""',
                '    """Syllables of the spaCy stop words, frozen in tests/data/syllables.tsv"""')
D3_TSV = {1: ("# Spanish stop words of spaCy with syllables and the stressed syllable (from zero).",
              "# Spanish stop words of spaCy with their syllables."),
          3: ("# spaCy list with a grave accent) is left out. Columns: word, syllables, stress",
              "# spaCy list with a grave accent) is left out. Columns: word, syllables")}

# The two halves of test_stop_words: fixed texts of section 3.
# [R11]
STOP_WORDS_KEPT = '''def test_stop_words():
    """Syllables of the spaCy stop words, frozen in tests/data/syllables.tsv"""
    rows = [
        line.split("\\t")
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if not line.startswith("#")
    ]
    assert len(rows) == 520
    differences = [
        (word, syllabify(word), syllables)
        for word, syllables in rows
        if syllabify(word) != syllables.split("-")
    ]
    assert not differences, differences
'''
# [R12]
STOP_WORDS_REFERENCE = '''def test_stop_words():
    """Syllables and stress of the spaCy stop words, frozen in tests/data/syllables.tsv"""
    rows = [
        line.split("\\t")
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if not line.startswith("#")
    ]
    differences = [
        (word, word_stress(word), int(stress))
        for word, syllables, stress in rows
        if word_stress(word) != int(stress)
    ]
    assert not differences, differences
'''

# [S3, S6]
PREPARED = ("LICENSE", "NOTICE", "pyproject.toml", "silabas/__init__.py", "silabas/constants.py",
            "silabas/exceptions.py", "silabas/syllables.py", "tests/conftest.py")
KEPT = ("tests/data/syllables.tsv", "tests/test_parameters.py", "tests/test_syllables.py")
REFERENCE = ("data/syllables.tsv", "test_parameters.py", "test_syllables.py")


# [S6]
def stop(message: str) -> None:
    sys.stderr.write(f"split_tests: {message}\n")
    raise SystemExit(1)


def git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    # [R2] a partial clone would fetch missing objects from its remote
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          env={**os.environ, "GIT_NO_LAZY_FETCH": "1"})
    # [S6]
    if check and done.returncode != 0:
        stop(f"git {' '.join(args)} failed in {repo}: {done.stderr.decode(errors='replace').strip()}")
    return done


# [R1, S6]
def upstream(ests: Path, commit: str, path: str) -> str:
    done = git(ests, "cat-file", "blob", f"{commit}:{path}", check=False)
    if done.returncode != 0:
        stop(f"missing upstream file {path} at {commit}")
    return done.stdout.decode("utf-8")


# [R15]
def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def folder_hash(folder: Path) -> str:
    paths = sorted((p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()),
                   key=lambda p: p.encode("utf-8"))
    return sha("".join(f"{sha((folder / p).read_bytes())}  {p}\n" for p in paths).encode("utf-8"))


# [S3]
def files_under(folder: Path) -> list[str]:
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file())


# -- Checks -----------------------------------------------------------------------------------------

# [R14]
def check_kept(tests_dir: Path) -> list[str]:
    """The breaches of I6, I7 and I8 in a folder of kept tests (R14)."""
    tests_dir = Path(tests_dir)
    found = []
    for path in sorted(p for p in tests_dir.rglob("*") if p.is_file()):
        text = unicodedata.normalize("NFC", path.read_text(encoding="utf-8"))
        rel = path.relative_to(tests_dir).as_posix()
        # [I6]
        found += [f"{rel}: names {name} (I6)" for name in STRESS_NAMES if name in text]
        # [I7]
        found += [f"{rel}: contains {word!r} (I7)" for word in STRESS_WORDS if word in text.lower()]
        # [I8]
        if path.suffix == ".tsv":
            found += [f"{rel}: a data row of {len(r.split(chr(9)))} fields (I8)"
                      for r in text.splitlines() if not r.startswith("#") and len(r.split("\t")) != 2]
        if path.name == "test_syllables.py":
            try:
                words = assigned(text, "WORDS")
            except (SyntaxError, ValueError, KeyError) as exc:
                found.append(f"{rel}: WORDS cannot be read ({exc})")
            else:
                found += [f"{rel}: a WORDS tuple of {len(t)} elements (I8)" for t in words if len(t) != 2]
    return found


# [I8, I11]
def assigned(source: str, name: str):
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            return ast.literal_eval(node.value)
    raise KeyError(name)


# [I4]
def functions(tree: ast.Module) -> dict[str, ast.FunctionDef]:
    return {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test_")}


# [I4, S6]
def check_d2(source: str) -> None:
    found = functions(ast.parse(source))
    if set(found) != set(UPSTREAM):
        stop(f"test functions D2 does not list: {sorted(set(found) - set(UPSTREAM))}; "
             f"missing: {sorted(set(UPSTREAM) - set(found))}")
    for name, node in found.items():
        asserts = [ast.unparse(n.test) for n in ast.walk(node) if isinstance(n, ast.Assert)]
        if sorted(asserts) != sorted(UPSTREAM[name]):
            stop(f"{name}: assertions D2 does not place: {sorted(set(asserts) ^ set(UPSTREAM[name]))}")


# [I4, S6]
def word_lists(source: str) -> dict[str, str]:
    """The entries of WORD_LISTS that call one of the three functions, as their upstream lines."""
    lines = source.splitlines()
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "WORD_LISTS" for t in node.targets):
            entries = {}
            for key, value in zip(node.value.keys, node.value.values):
                calls = {n.func.id for n in ast.walk(value) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
                if calls & set(FUNCTIONS):
                    if key.lineno != value.end_lineno:
                        stop(f"WORD_LISTS entry {ast.literal_eval(key)!r} spans several lines")
                    entries[ast.literal_eval(key)] = lines[key.lineno - 1]
            return entries
    stop("upstream tests/test_parameters.py has no WORD_LISTS")


# [R12]
def segment(source: str, node: ast.AST) -> str:
    start = min([d.lineno for d in getattr(node, "decorator_list", [])] + [node.lineno])
    return "\n".join(source.splitlines()[start - 1:node.end_lineno]) + "\n"


# -- The split --------------------------------------------------------------------------------------

def split_syllables(source: str, printed: list[str]) -> tuple[str, str]:
    # [I4]
    check_d2(source)
    tree = ast.parse(source)
    lines = source.splitlines()
    # [R13]
    for old, _ in D3_TESTS:
        if lines.count(old) != 1:
            stop(f"D3 line not found once in tests/test_syllables.py: {old.strip()!r}")
    if lines.count(D3_DOCSTRING[0]) != 1:
        stop("D3 docstring of test_stop_words not found once")
    words = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "WORDS")
    comment = lines[words.lineno - 2]
    if comment != D3_TESTS[0][0]:
        stop(f"the line above WORDS is not D3's: {comment!r}")
    # [R11, R12, I11]
    kept_words, ref_words = ["WORDS = ["], ["WORDS = ["]
    pattern = re.compile(r'^(\s*)\(("(?:[^"\\]|\\.)*"), ("(?:[^"\\]|\\.)*"), \[[^\]]*\]\),$')
    for number in range(words.lineno, words.end_lineno - 1):
        line = lines[number]
        ref_words.append(line)
        # [R13]
        if line.lstrip().startswith("#"):
            removed = next((new is None for old, new in D3_TESTS if old == line), False)
            if removed:
                printed.append(f"D3: tests/test_syllables.py:{number + 1}: removed {line.strip()!r}")
            else:
                kept_words.append(line)
            continue
        # [R11, I8, I11]
        m = pattern.match(line)
        if not m:
            stop(f"tests/test_syllables.py:{number + 1}: a WORDS line that is neither a comment nor a tuple")
        kept_words.append(f"{m.group(1)}({m.group(2)}, {m.group(3)}),")
    # [S6]
    kept_words.append("]")
    ref_words.append("]")
    if lines[words.end_lineno - 1] != "]":
        stop("WORDS does not end on a line of its own")
    # [R13]
    printed.append(f"D3: tests/test_syllables.py:{words.lineno - 1}: {D3_TESTS[0][1]!r}")
    printed.append(f"D3: tests/test_syllables.py: test_stop_words docstring: {D3_DOCSTRING[1].strip()!r}")
    # [R11, R12]
    found = functions(tree)
    decomposed_decorator = segment(source, found["test_decomposed_input"]).splitlines()[0]
    data_line = next(l for l in lines if l.startswith("DATA = "))

    # [R11]
    kept = "\n".join([
        "import unicodedata", "from pathlib import Path", "", "import pytest", "",
        "from silabas.syllables import (", "    count_syllables,", "    syllabify,", ")", "",
        data_line, "", D3_TESTS[0][1], *kept_words[0:1], *kept_words[1:], "", "",
        '@pytest.mark.parametrize(("word", "syllables"), WORDS, ids=[w[0] for w in WORDS])',
        "def test_words(word, syllables):",
        '    assert syllabify(word) == (syllables.split("-") if syllables else [])',
        '    assert count_syllables(word) == (len(syllables.split("-")) if syllables else 0)', "", "",
        "def test_results_are_copies():",
        '    assert syllabify("casa") is not syllabify("casa")', "", "",
        decomposed_decorator,
        "def test_decomposed_input(word):",
        '    decomposed = unicodedata.normalize("NFD", word)',
        "    assert decomposed != word",
        "    assert syllabify(decomposed) == syllabify(word)", "", "",
    ]) + "\n" + STOP_WORDS_KEPT
    # [R12]
    reference = "\n".join([
        "import unicodedata", "from pathlib import Path", "", "import pytest", "",
        "from silabas.syllables import (", "    _analyze,", "    count_syllables,", "    stress_type,",
        "    word_stress,", "    word_stresses,", ")", "",
        data_line, "", D3_TESTS[0][0], *ref_words, "", "",
        '@pytest.mark.parametrize(("word", "syllables", "stresses"), WORDS, ids=[w[0] for w in WORDS])',
        "def test_words(word, syllables, stresses):",
        "    assert word_stresses(word) == stresses",
        "    assert word_stress(word) == (stresses[-1] if stresses else None)", "", "",
    ]) + "\n" + segment(source, found["test_stress_type"]) + "\n\n" + "\n".join([
        "def test_results_are_copies():",
        '    first = word_stresses("fácilmente")',
        "    first.append(9)",
        '    assert word_stresses("fácilmente") == [0, 2]', "", "",
        decomposed_decorator,
        "def test_decomposed_input(word):",
        '    decomposed = unicodedata.normalize("NFD", word)',
        "    assert word_stresses(decomposed) == word_stresses(word)",
        "    assert stress_type(decomposed) == stress_type(word)", "", "",
    ]) + "\n" + segment(source, found["test_single_analysis_cache"]) + "\n\n" + STOP_WORDS_REFERENCE
    return kept, reference


def split_parameters(source: str) -> tuple[str, str]:
    # [I4, S6]
    entries = word_lists(source)
    extra = sorted(set(entries) - set(WORD_LISTS))
    missing = sorted(k for k, (call, _) in WORD_LISTS.items() if entries.get(k, "").strip()
                     != f'"{k}": lambda: {call},')
    if extra:
        stop(f"WORD_LISTS entries that call {FUNCTIONS} and that D2 does not list: {extra}")
    if missing:
        stop(f"WORD_LISTS entries D2 lists that are missing or changed: {missing}")
    if "def test_word_lists(call):\n    with pytest.raises(SourceTypeError):\n        call()" not in source:
        stop("upstream test_word_lists is not the one D2 splits")
    # [R11, R12]
    docstring = source.splitlines()[0]

    def text(side: str) -> str:
        keys = [k for k, (_, s) in WORD_LISTS.items() if s == side]
        names = sorted(k for k in keys)
        return "\n".join([
            docstring, "", "import pytest", "", "from silabas.exceptions import SourceTypeError",
            f"from silabas.syllables import {', '.join(names)}", "", "WORD_LISTS = {",
            *[entries[k] for k in keys], "}", "", "",
            '@pytest.mark.parametrize("call", WORD_LISTS.values(), ids=WORD_LISTS)',
            "def test_word_lists(call):", "    with pytest.raises(SourceTypeError):", "        call()",
        ]) + "\n"
    return text("kept"), text("reference")


# [R13]
def split_tsv(source: str, printed: list[str]) -> str:
    lines = source.splitlines()
    for number, (old, new) in D3_TSV.items():
        if lines[number - 1] != old:
            stop(f"tests/data/syllables.tsv:{number} is not D3's: {lines[number - 1]!r}")
        lines[number - 1] = new
        printed.append(f"D3: tests/data/syllables.tsv:{number}: {new!r}")
    # [I5, I8, S6]
    out = []
    for number, line in enumerate(lines, 1):
        if line.startswith("#"):
            out.append(line)
            continue
        fields = line.split("\t")
        if len(fields) != 3:
            stop(f"tests/data/syllables.tsv:{number}: {len(fields)} fields, not 3")
        out.append("\t".join(fields[:2]))
    return "\n".join(out) + "\n"


# [S4]
def pytest_version() -> str:
    done = subprocess.run([str(PYTEST), "--version"], capture_output=True, text=True)
    m = re.search(r"pytest (\S+)", done.stdout + done.stderr)
    if not m:
        stop(f"{PYTEST} does not report its version")
    return m.group(1)


def fixed_pytest(fixed_md: Path) -> str:
    for line in Path(fixed_md).read_text(encoding="utf-8").splitlines():
        if line.startswith(VERSIONS_ROW):
            m = re.search(r"pytest==([0-9][0-9A-Za-z.+-]*)", line)
            if m:
                return m.group(1)
            stop(f"{fixed_md} does not fix the version of pytest yet")
    stop(f"{fixed_md} has no row for the versions")


# [R16]
def collect(case: Path) -> list[str]:
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTEST_ADDOPTS")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    done = subprocess.run([str(PYTEST), "--collect-only", "-q", "-p", "no:cacheprovider"], cwd=case, env=env,
                          capture_output=True, text=True)
    if done.returncode != 0:
        stop(f"the kept tests cannot be collected:\n{done.stdout}{done.stderr}")
    return [line for line in done.stdout.splitlines() if "::" in line]


# [R17]
def split(ests: Path, root: Path, *, force: bool = False, commit: str = PIN, check_committed: bool = True,
          fixed_md: Path | None = None) -> dict[str, str]:
    ests, root = Path(ests).resolve(), Path(root).resolve()
    # [R10]
    if check_committed and git(REPO, "status", "--porcelain", "--", "scripts/").stdout.strip():
        stop("scripts/ has uncommitted changes: commit them first, so the recorded commit made the outputs")
    # [R16]
    script_commit = git(REPO, "rev-parse", "HEAD").stdout.decode().strip()
    # [S4]
    version = pytest_version()
    wanted = fixed_pytest(fixed_md or REPO / "FIXED.md")
    if wanted != version:
        stop(f"FIXED.md fixes pytest {wanted}; this is {version}")
    # [R1]
    if git(ests, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode != 0:
        stop(f"{ests} does not hold commit {commit}")
    # [S6]
    case, reference = root / "case", root / "reference"
    if files_under(case) != sorted(PREPARED) and not (force and set(PREPARED) <= set(files_under(case))):
        stop(f"{case} is not what prepare_case.py writes (run it first); it holds {files_under(case)}")
    if (reference.exists() or any((case / p).exists() for p in KEPT)) and not force:
        stop("the kept or reference tests exist; pass --force to write them again")
    if force and set(files_under(case)) - set(PREPARED) - set(KEPT):
        stop(f"{case} holds files section 3 does not list")
    # [S6] what prepare_case.py wrote is still what it recorded
    record_path = root / "case.provenance.json"
    prepared = json.loads(record_path.read_text(encoding="utf-8")).get("prepare_case", {}).get("hashes", {}) \
        if record_path.exists() else {}
    now = {"case/silabas/": folder_hash(case / "silabas"),
           **{f"case/{p}": sha((case / p).read_bytes()) for p in ("LICENSE", "NOTICE", "pyproject.toml",
                                                                 "tests/conftest.py") if (case / p).exists()}}
    if not prepared or prepared != now:
        stop("case/ is not what prepare_case.py recorded in case.provenance.json; run it again")

    # [R11, R12]
    printed: list[str] = []
    kept_syl, ref_syl = split_syllables(upstream(ests, commit, "tests/test_syllables.py"), printed)
    kept_par, ref_par = split_parameters(upstream(ests, commit, "tests/test_parameters.py"))
    tsv = upstream(ests, commit, "tests/data/syllables.tsv")
    kept_tsv = split_tsv(tsv, printed)

    # [S6]
    scratch = Path(tempfile.mkdtemp(prefix=".split-", dir=root))
    try:
        built_case = scratch / "case"
        shutil.copytree(case, built_case, ignore=shutil.ignore_patterns(*[Path(p).name for p in KEPT]))
        if (built_case / "tests/data").exists():
            shutil.rmtree(built_case / "tests/data")
        for rel, text in (("tests/test_syllables.py", kept_syl), ("tests/test_parameters.py", kept_par),
                          ("tests/data/syllables.tsv", kept_tsv)):
            (built_case / rel).parent.mkdir(parents=True, exist_ok=True)
            (built_case / rel).write_text(text, encoding="utf-8")
        # [R12]
        built_ref = scratch / "reference"
        (built_ref / "data").mkdir(parents=True)
        (built_ref / "test_syllables.py").write_text(ref_syl, encoding="utf-8")
        (built_ref / "test_parameters.py").write_text(ref_par, encoding="utf-8")
        # [I1]
        (built_ref / "data/syllables.tsv").write_bytes(git(ests, "cat-file", "blob",
                                                           f"{commit}:tests/data/syllables.tsv").stdout)
        # [R14]
        breaches = check_kept(built_case / "tests")
        if breaches:
            stop("the kept tests break I6-I8:\n" + "\n".join(breaches))
        # [S3]
        if files_under(built_case) != sorted(PREPARED + KEPT) or files_under(built_ref) != sorted(REFERENCE):
            stop("the outputs are not the files section 3 lists")
        # [R16]
        probe = scratch / "probe"
        shutil.copytree(built_case, probe)
        ids = collect(probe)
        # [R15]
        hashes = {"scripts/split_tests.py": sha(Path(__file__).read_bytes())}
        for rel in ("tests/test_syllables.py", "tests/test_parameters.py"):
            hashes[f"case/{rel}"] = sha((built_case / rel).read_bytes())
        hashes["case/tests/data/"] = folder_hash(built_case / "tests/data")
        hashes["reference/"] = folder_hash(built_ref)
        hashes["case/"] = folder_hash(built_case)
        # [R16]
        path = root / "case.provenance.json"
        record = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        record["split_tests"] = {"commit": script_commit, "python": platform.python_version(),
                                 "pytest": version, "kept_test_ids": ids,
                                 "hashes": hashes}
        # [S6]
        for rel in KEPT:
            (case / rel).parent.mkdir(parents=True, exist_ok=True)
            os.replace(built_case / rel, case / rel)
        if reference.exists():
            shutil.rmtree(reference)
        os.replace(built_ref, reference)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    # [R13]
    for line in printed:
        print(line)
    # [R15]
    print("# The script that splits the human tests")
    print(f"{hashes['scripts/split_tests.py']}  scripts/split_tests.py")
    print("# The kept tests and the reference tests it produces")
    for key in ("case/tests/test_syllables.py", "case/tests/test_parameters.py", "case/tests/data/", "reference/"):
        print(f"{hashes[key]}  {key}")
    print("# The case's hash")
    print(f"{hashes['case/']}  case/")
    return hashes


# [R17]
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ests", required=True, type=Path, help="a local esTS clone that holds the pinned commit")
    ap.add_argument("--root", type=Path, default=REPO, help="where case/ and reference/ are (default: the repository)")
    ap.add_argument("--force", action="store_true", help="write the kept and reference tests again")
    a = ap.parse_args(argv)
    split(a.ests.expanduser(), a.root.expanduser(), force=a.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
