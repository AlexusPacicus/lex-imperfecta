"""Fixtures for the tests of section 8 of specs/classify.md (D4): a Setup of the test's own (a temporary git repository
holding a copy of analysis/classify.py and of conditions/, committed), attempt folders built under tmp_path from the lines
a test gives, and the outputs read through the columns and keys the skeleton fixes.

The classifier is imported from this repository; its Setup points at the temporary repository, so that its provenance, its
reading of conditions/ at run.json's commit.study and its refusals (R3) are all testable. The proof of concept's traces
($LEX_POC_RUNS or ~/lex-imperfecta-poc/runs) are read in place by check 13 only.
"""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "analysis"))

import builders as B  # noqa: E402
import classify_data as D  # noqa: E402

POC_RUNS = Path(os.environ.get("LEX_POC_RUNS", Path.home() / "lex-imperfecta-poc" / "runs")).expanduser()


def load_classify():
    spec = importlib.util.spec_from_file_location("classify_under_test", REPO / "analysis" / "classify.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["classify_under_test"] = mod
    spec.loader.exec_module(mod)
    return mod


C = load_classify()


def kit_files() -> dict:
    out = {}
    root = REPO / "conditions" / "kit"
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d != "__pycache__"]
        for f in fns:
            if f == ".DS_Store":
                continue
            p = Path(dp) / f
            out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


def case_files(cond: str) -> dict:
    files = {"silabas/__init__.py": b"", "silabas/syllables.py": b"def syllabify(w):\n    return [w]\n",
             "tests/test_x.py": b"def test_x():\n    assert 1 == 1\n", "pyproject.toml": b"[project]\nname = \"silabas\"\n",
             ".actuarii.json": json.dumps({"schema": "actuarii-config/1", "governed_paths": ["tests/**"], "python_script_dirs": ["."],
                                           "contract_registry": None, "review": None, "receipt_window_seconds": 900}, indent=2).encode()}
    if cond == "C":
        files.update(kit_files())
    return files


@pytest.fixture(scope="session", autouse=True)
def _template_root(tmp_path_factory):
    B.TEMPLATE_ROOT = tmp_path_factory.mktemp("worktemplates").resolve()


def make_study(root: Path, extra: dict | None = None) -> Path:
    """A study repository: a copy of analysis/classify.py and of conditions/, committed."""
    root.mkdir(parents=True)
    (root / "analysis").mkdir()
    shutil.copy(REPO / "analysis" / "classify.py", root / "analysis" / "classify.py")
    shutil.copytree(REPO / "conditions", root / "conditions", ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"), symlinks=True)
    for rel, data in (extra or {}).items():
        B.write_tree(root, {rel: data})
    B.git(root, "init", "-q")
    B.git(root, "add", "-A")
    B.git(root, "commit", "-q", "-m", "study")
    return root


@pytest.fixture(scope="session")
def study_repo(tmp_path_factory):
    return make_study(tmp_path_factory.mktemp("study").resolve() / "repo")


@pytest.fixture
def study_copy(study_repo, tmp_path):
    """A study repository of the test's own (a refusal changes it)."""
    dst = tmp_path.resolve() / "study"
    shutil.copytree(study_repo, dst, symlinks=True)
    return dst


@pytest.fixture
def setup(study_repo):
    return C.Setup(repo=study_repo)


@pytest.fixture
def mk(tmp_path, study_repo):
    """mk(cond="C", **kw): an Att under tmp_path with the study's commit and the condition's case files."""
    head = B.git(study_repo, "rev-parse", "HEAD").strip()

    def make(cond: str = "C", case: dict | None = None, **kw) -> B.Att:
        return B.Att(tmp_path.resolve(), cond=cond, study=kw.pop("study", head), case=case if case is not None else case_files(cond), **kw)
    return make


@pytest.fixture
def go(tmp_path, setup):
    """go(att, setup=None, results=None, build=True) -> Out: build the attempt, classify it, read what was written."""
    def run(att: B.Att, setup_: object | None = None, results: Path | None = None, build: bool = True) -> B.Out:
        if build:
            att.build()
        res = Path(results) if results else tmp_path.resolve() / "results"
        folder = C.classify(att.dir, res, setup_ or setup)
        return B.Out(folder)
    return run


@pytest.fixture
def head(study_repo):
    return B.git(study_repo, "rev-parse", "HEAD").strip()


# ---- check 14: the harness's own fixtures (a study repository, a fake client, a fake log), loaded from harness/tests/conftest.py

def _load_harness_suite():
    spec = importlib.util.spec_from_file_location("harness_suite_conftest", REPO / "harness" / "tests" / "conftest.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["harness_suite_conftest"] = mod
    spec.loader.exec_module(mod)
    return mod


HS = _load_harness_suite()
template = HS.template          # the fixtures `study` and `template` of the harness's tests, under their names
study = HS.study
