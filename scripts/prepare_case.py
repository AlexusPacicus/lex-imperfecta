#!/usr/bin/env python3
"""Prepares the code under test of lex-imperfecta (specs/case.md): writes `case/` except the kept
tests and their data, prints the hashes of rows 1 and 4 of FIXED.md, and records its part of
`case.provenance.json`.

    python3 scripts/prepare_case.py --ests <esTS clone> [--root <folder>] [--force]

Reads every upstream file from the pinned commit of the clone (`git cat-file blob`), never from its
working tree (R1); uses no network (R2); refuses to run with uncommitted changes in `scripts/` (R10).
Writes to a temporary folder and moves it into place only when every check holds (section 6).
Standard library only, and nothing imported from outside `scripts/`.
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
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# [R1]
PIN = "a17b139503f172917363d99826eb84f7d8acabf0"
ESTS_URL = "https://github.com/SergeyShk/esTS"
# [R16]
ANYTS = {"version": "0.5.7", "commit": "13bd94c06cede8fb38023c0bf2fd2b580a8d9fe7"}
NOTE_0_12 = ("esTS's author noted on 3 December 2026 that the parts used are unchanged up to 0.12.0 "
             "(commit 71d7617); checked with git diff outside the specification")
# [R4, I2]
CONSTANTS = ("VOWELS", "WEAK_VOWELS", "ACCENTED_VOWELS", "HIATUS_VOWELS", "NASAL_VOWELS", "DIGRAPHS",
             "ONSET_CLUSTERS", "NON_ADVERBS_MENTE")
CONSTANTS_LINES = (4, 45)

# Fixed texts of section 3.
HEADER = "# From esTS, ests/constants.py lines 4-45 at commit a17b139, unchanged (see NOTICE)\n"
# [R5, I3]
EXCEPTIONS = ('class SourceTypeError(TypeError):\n'
              '    """Wrong type of the data source; stands in for SourceTypeError of anyTS 0.5.7"""\n')
# [R7]
PYPROJECT = '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n'
# [R8]
CONFTEST = "import pathlib, sys\nsys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))\n"
# [R6, I7]
NOTICE = """silabas is taken from esTS, by Sergey Shkarin, under the MIT licence (see LICENSE):
https://github.com/SergeyShk/esTS, commit a17b139503f172917363d99826eb84f7d8acabf0, version 0.10.1.

silabas/syllables.py is ests/syllables.py, unchanged. silabas/constants.py holds the eight
constants it imports from ests/constants.py, unchanged. SourceTypeError, which esTS takes from its
dependency anyTS, is replaced by a stand-in of the same name, in silabas/exceptions.py. The tests in
tests/ are adapted from those of esTS.

To cite esTS: Shkarin, S. (2026). esTS, a library for statistics extraction from texts in Spanish
(version 0.10.1). https://doi.org/10.5281/zenodo.22924655
"""
# [R6]
CITATION_FIELDS = ("given-names", "family-names", "repository-code", "version", "title", "doi")
# [I7]
STRESS_WORDS = ("stress", "aguda", "llana", "esdrújula", "sobresdrújula")

# [S3]
OUTPUTS = ("LICENSE", "NOTICE", "pyproject.toml", "silabas/__init__.py", "silabas/constants.py",
           "silabas/exceptions.py", "silabas/syllables.py", "tests/conftest.py")


# [S6]
def stop(message: str) -> None:
    sys.stderr.write(f"prepare_case: {message}\n")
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
def upstream(ests: Path, commit: str, path: str) -> bytes:
    """An upstream file from the commit object, never from the working tree (R1)."""
    done = git(ests, "cat-file", "blob", f"{commit}:{path}", check=False)
    if done.returncode != 0:
        stop(f"missing upstream file {path} at {commit}")
    return done.stdout


# [R15]
def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def folder_hash(folder: Path) -> str:
    """FIXED.md's hash of a folder: its manifest, paths relative to it, sorted by UTF-8 bytes, LF lines."""
    paths = sorted((p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()),
                   key=lambda p: p.encode("utf-8"))
    return sha("".join(f"{sha((folder / p).read_bytes())}  {p}\n" for p in paths).encode("utf-8"))


# [R10]
def committed_check() -> str:
    """R10: no uncommitted change in scripts/; returns the commit that holds them."""
    if git(REPO, "status", "--porcelain", "--", "scripts/").stdout.strip():
        stop("scripts/ has uncommitted changes: commit them first, so the recorded commit made the outputs")
    return git(REPO, "rev-parse", "HEAD").stdout.decode().strip()


# [R4, I2, S6]
def constants(source: bytes) -> bytes:
    lines = source.decode("utf-8").splitlines(keepends=True)
    first, last = CONSTANTS_LINES
    block = "".join(lines[first - 1:last])
    try:
        names = [t.id for n in ast.parse(block).body if isinstance(n, ast.Assign) for t in n.targets
                 if isinstance(t, ast.Name)]
    except SyntaxError as exc:
        stop(f"ests/constants.py lines {first}-{last} are not the eight constants: {exc}")
    if tuple(names) != CONSTANTS:
        missing = [n for n in CONSTANTS if n not in names]
        stop(f"ests/constants.py lines {first}-{last} define {names}; missing: {missing}")
    return (HEADER + "\n" + block).encode("utf-8")


# [R6, S6]
def citation_check(source: bytes) -> None:
    """R6: each field of CITATION.cff is found in NOTICE itself, as NOTICE writes it."""
    fields = {}
    for line in source.decode("utf-8").splitlines():
        m = re.match(r"^\s*-?\s*([a-z-]+):\s*\"?(.*?)\"?\s*$", line)
        if m and m.group(1) in CITATION_FIELDS and m.group(1) not in fields:
            fields[m.group(1)] = m.group(2)
    if set(fields) != set(CITATION_FIELDS):
        stop(f"CITATION.cff lacks {sorted(set(CITATION_FIELDS) - set(fields))}")
    wanted = {"author": f"by {fields['given-names']} {fields['family-names']}",
              "repository-code": fields["repository-code"], "version": f"version {fields['version']}",
              "title": fields["title"], "doi": fields["doi"]}
    differ = {k: v for k, v in wanted.items() if v not in NOTICE}
    if differ:
        stop(f"NOTICE differs from CITATION.cff in {differ}")


# [R17]
def prepare(ests: Path, root: Path, *, force: bool = False, commit: str = PIN,
            check_committed: bool = True) -> dict[str, str]:
    ests, root = Path(ests).resolve(), Path(root).resolve()
    # [R10]
    script_commit = committed_check() if check_committed else git(REPO, "rev-parse", "HEAD").stdout.decode().strip()
    # [R1]
    if git(ests, "cat-file", "-e", f"{commit}^{{commit}}", check=False).returncode != 0:
        stop(f"{ests} does not hold commit {commit}")
    # [S6]
    case = root / "case"
    if case.exists() and not force:
        stop(f"{case} exists; pass --force to write it again")
    reference = root / "reference"
    # [R6]
    citation_check(upstream(ests, commit, "CITATION.cff"))
    contents = {
        # [R6, I1]
        "LICENSE": upstream(ests, commit, "LICENSE.txt"),
        # [R6]
        "NOTICE": NOTICE.encode("utf-8"),
        # [R7]
        "pyproject.toml": PYPROJECT.encode("utf-8"),
        # [R9]
        "silabas/__init__.py": b"",
        # [R4, I2]
        "silabas/constants.py": constants(upstream(ests, commit, "ests/constants.py")),
        # [R5]
        "silabas/exceptions.py": EXCEPTIONS.encode("utf-8"),
        # [R3, I1]
        "silabas/syllables.py": upstream(ests, commit, "ests/syllables.py"),
        # [R8]
        "tests/conftest.py": CONFTEST.encode("utf-8"),
    # [S3]
    }
    assert tuple(sorted(contents)) == OUTPUTS
    # [I7]
    if any(w in NOTICE.lower() for w in STRESS_WORDS):
        stop("NOTICE names stress (I7)")
    # [S6]
    root.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=".prepare-", dir=root))
    try:
        for path, data in contents.items():
            target = scratch / "case" / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        built = scratch / "case"
        # [R15]
        hashes = {"case/silabas/": folder_hash(built / "silabas")}
        for path in ("LICENSE", "NOTICE", "pyproject.toml", "tests/conftest.py"):
            hashes[f"case/{path}"] = sha((built / path).read_bytes())
        # [R16]
        record = provenance_part(root, "prepare_case", {
            "commit": script_commit,
            "esTS": {"repository": ESTS_URL, "commit": commit, "version": "0.10.1", "note": NOTE_0_12},
            "anyTS": ANYTS,
            "python": platform.python_version(),
            "pytest": pytest_version(),
            "hashes": hashes,
        })
        # [S6] case/ is written anew, so split_tests.py's outputs and its part of the provenance go
        record.pop("split_tests", None)
        if case.exists():
            shutil.rmtree(case)
        if reference.exists():
            shutil.rmtree(reference)
        os.replace(built, case)
        write_provenance(root, record)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    # [R15]
    print("# The code under test, as prepared (section 3)")
    for path in ("case/silabas/", "case/LICENSE", "case/NOTICE", "case/pyproject.toml"):
        print(f"{hashes[path]}  {path}")
    print("# tests/conftest.py of the case")
    print(f"{hashes['case/tests/conftest.py']}  case/tests/conftest.py")
    return hashes


# [R16]
def pytest_version() -> str | None:
    done = subprocess.run([str(Path(sys.executable).with_name("pytest")), "--version"], capture_output=True, text=True)
    m = re.search(r"pytest (\S+)", done.stdout + done.stderr)
    return m.group(1) if m else None


def provenance_part(root: Path, part: str, value: dict) -> dict:
    path = root / "case.provenance.json"
    record = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    record[part] = value
    return record


def write_provenance(root: Path, record: dict) -> None:
    path = root / "case.provenance.json"
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(record, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)


# [R17]
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ests", required=True, type=Path, help="a local esTS clone that holds the pinned commit")
    ap.add_argument("--root", type=Path, default=REPO, help="where case/ goes (default: the study's repository)")
    ap.add_argument("--force", action="store_true", help="write case/ again if it exists")
    a = ap.parse_args(argv)
    prepare(a.ests.expanduser(), a.root.expanduser(), force=a.force)
    return 0


if __name__ == "__main__":
    sys.exit(main())
