"""Fixtures for the tests of section 7 of specs/case.md.

The scripts' interface these tests rely on (Engineering, to be stated in the specification):
- `prepare_case.prepare(ests, root, *, force=False, commit=PIN, check_committed=True)` and
  `split_tests.split(ests, root, *, force=False, commit=PIN, check_committed=True, fixed_md=None)`
  write under `root` (`case/`, `reference/`, `case.provenance.json`), print the hashes of their rows
  as `<sha256>  <path>` lines, and raise `SystemExit` with a non-zero code when they refuse or stop;
- `split_tests.check_kept(tests_dir)` returns the breaches of I6, I7 and I8 (empty when none);
- `check_committed=False` bypasses R10's refusal and `commit=` R1's pin; no command line reaches
  either. `fixed_md` is the `FIXED.md` whose versions row fixes pytest (default: the study's).

Each test runs pytest on copies, never on the built folders. The esTS clone is `$LEX_ESTS_CLONE`,
or `~/Documents/NGI/esTS`; a missing clone fails the tests, it does not skip them.
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib
import io
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spec_data  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "scripts"
PYTEST_BIN = Path(sys.executable).parent / "pytest"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(repo: Path, *args: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True).stdout


def blob(ests: Path, path: str, commit: str = spec_data.PIN) -> bytes:
    """An upstream file read by the test itself, not by the scripts' reader."""
    return git(ests, "cat-file", "blob", f"{commit}:{path}")


def load(name: str):
    """A script as a module. A missing script fails the test that needs it."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module(name)


def fixed_md(folder: Path, pytest_version: str) -> Path:
    """A FIXED.md whose versions row fixes the given pytest."""
    prefix = "| The versions of Python and of pytest that the runs and the scoring use |"
    lines = (REPO / "FIXED.md").read_text(encoding="utf-8").splitlines()
    assert sum(line.startswith(prefix) for line in lines) == 1, "the versions row of FIXED.md changed"
    lines = [f"{prefix} `pytest=={pytest_version}` | | |" if line.startswith(prefix) else line for line in lines]
    path = folder / "FIXED.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def build(ests: Path, root: Path, **kw) -> SimpleNamespace:
    """Run both scripts in this process, as the tests may (R10), and keep what they print."""
    prepare, split = load("prepare_case"), load("split_tests")
    root.mkdir(parents=True, exist_ok=True)
    out_p, out_s = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out_p):
        prepare.prepare(ests, root, check_committed=False, **kw)
    with contextlib.redirect_stdout(out_s):
        split.split(ests, root, check_committed=False, fixed_md=fixed_md(root.parent, pytest.__version__), **kw)
    return SimpleNamespace(root=root, printed_prepare=out_p.getvalue(), printed_split=out_s.getvalue())


def copy(src: Path, dst: Path) -> Path:
    shutil.copytree(src, dst)
    return dst


def run_pytest(args: list[str], cwd: Path, pythonpath: Path | None = None) -> subprocess.CompletedProcess:
    """A plain `pytest` (the console script, which puts nothing on the path), without cache or bytecode."""
    assert PYTEST_BIN.exists(), f"no pytest next to {sys.executable}"
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "PYTEST_ADDOPTS")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    if pythonpath:
        env["PYTHONPATH"] = str(pythonpath)
    return subprocess.run([str(PYTEST_BIN), "-p", "no:cacheprovider", *args], cwd=cwd, env=env,
                          capture_output=True, text=True)


def collected_ids(path: Path, cwd: Path, pythonpath: Path | None = None) -> list[str]:
    done = run_pytest(["--collect-only", "-q", "--import-mode=importlib", str(path)], cwd, pythonpath)
    assert done.returncode == 0, done.stdout + done.stderr
    return [line for line in done.stdout.splitlines() if "::" in line]


@pytest.fixture(scope="session")
def ests() -> Path:
    clone = Path(os.environ.get("LEX_ESTS_CLONE", Path.home() / "Documents/NGI/esTS")).expanduser()
    if subprocess.run(["git", "-C", str(clone), "cat-file", "-e", f"{spec_data.PIN}^{{commit}}"],
                      capture_output=True).returncode != 0:
        pytest.fail(f"{clone} is not an esTS clone holding {spec_data.PIN}")
    return clone


@pytest.fixture(scope="session")
def built(ests, tmp_path_factory) -> SimpleNamespace:
    return build(ests, tmp_path_factory.mktemp("built") / "root")


@pytest.fixture(scope="session")
def provenance(built) -> dict:
    return json.loads((built.root / "case.provenance.json").read_text(encoding="utf-8"))
