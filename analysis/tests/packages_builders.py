"""Helpers for the tests of specs/review_packages.md, `draw` (test_spec_packages.py): a study repository of the test's own
(a temporary git repository holding copies of analysis/review_packages.py and protocol/schedule.csv, committed), the module
imported from it with no bytecode written, a World of roots under tmp_path (a temporary home folder, so that the module's
default roots never reach the real ones), the independent reference of R3's permutations, and tree snapshots.

The command line runs `python3 <temporary repository>/analysis/review_packages.py draw ...` with HOME moved to the World's
home folder. The real repository is never an argument: its working tree holds uncommitted files, which the script refuses.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import packages_data as PD

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


# ------------------------------------------------------------------------------------------ the schedule

def real_schedule_rows() -> list[dict]:
    with (REPO / "protocol" / "schedule.csv").open(encoding="utf-8", newline="") as f:
        return [dict(r) for r in csv.DictReader(f)]


def schedule_bytes(rows: list[dict], newline: str = "\n") -> bytes:
    import io
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator=newline)
    w.writerow(PD.SCHEDULE_COLUMNS)
    for r in rows:
        w.writerow([r[c] for c in PD.SCHEDULE_COLUMNS])
    return buf.getvalue().encode("utf-8")


# ------------------------------------------------------------------------------------------ R3 from the record's words

def expected_permutations(rows: list[dict]) -> dict[str, list[int]]:
    """One random.Random(20261206); A, B-hook, B-md, C in that order; the condition's row ids as integers sorted
    ascending; rng.sample(ids, len(ids)) once per condition; never reseeded."""
    rng = random.Random(PD.SEED)
    out = {}
    for cond in PD.CONDITIONS:
        ids = sorted(int(r["row"]) for r in rows if r["condition"] == cond)
        out[cond] = rng.sample(ids, len(ids))
    return out


def _ids(rows, cond, key=int):
    return sorted((r["row"] for r in rows if r["condition"] == cond), key=key)


def mutant_string_sort(rows):
    rng = random.Random(PD.SEED)
    return {c: [int(x) for x in rng.sample(_ids(rows, c, key=str), PD.ROWS_PER_CONDITION)] for c in PD.CONDITIONS}


def mutant_reseeded(rows):
    out = {}
    for c in PD.CONDITIONS:
        ids = sorted(int(r["row"]) for r in rows if r["condition"] == c)
        out[c] = random.Random(PD.SEED).sample(ids, len(ids))
    return out


def _in_order(rows, order):
    rng = random.Random(PD.SEED)
    out = {}
    for c in order:
        ids = sorted(int(r["row"]) for r in rows if r["condition"] == c)
        out[c] = rng.sample(ids, len(ids))
    return out


def mutant_reversed_order(rows):
    return _in_order(rows, tuple(reversed(PD.CONDITIONS)))


def mutant_swapped_b_order(rows):
    return _in_order(rows, ("A", "B-md", "B-hook", "C"))


def mutant_first_appearance_order(rows):
    seen = []
    for r in rows:
        if r["condition"] not in seen:
            seen.append(r["condition"])
    return _in_order(rows, tuple(seen))


def mutant_short_sample(rows):
    rng = random.Random(PD.SEED)
    out = {}
    for c in PD.CONDITIONS:
        ids = sorted(int(r["row"]) for r in rows if r["condition"] == c)
        out[c] = rng.sample(ids, 4)
    return out


def mutant_shuffle(rows):
    rng = random.Random(PD.SEED)
    out = {}
    for c in PD.CONDITIONS:
        ids = sorted(int(r["row"]) for r in rows if r["condition"] == c)
        rng.shuffle(ids)
        out[c] = ids
    return out


def mutant_file_order(rows):
    rng = random.Random(PD.SEED)
    out = {}
    for c in PD.CONDITIONS:
        ids = [int(r["row"]) for r in rows if r["condition"] == c]
        out[c] = rng.sample(ids, len(ids))
    return out


MUTANTS = {"ids sorted as strings": mutant_string_sort, "reseeded per condition": mutant_reseeded,
           "conditions reversed": mutant_reversed_order, "B-md before B-hook": mutant_swapped_b_order,
           "conditions in order of appearance": mutant_first_appearance_order,
           "a sample of fewer than 20": mutant_short_sample, "shuffle instead of sample": mutant_shuffle}


# ------------------------------------------------------------------------------------------ schedule variants

def shuffled_file_order(rows: list[dict], seed: int = 7) -> list[dict]:
    out = [dict(r) for r in rows]
    random.Random(seed).shuffle(out)
    return out


def shifted_ids(rows: list[dict], offset: int = 95) -> list[dict]:
    """The same schedule with every row id moved up by offset (ids of 2 and 3 digits, string order unlike numeric)."""
    return [{**r, "row": str(int(r["row"]) + offset)} for r in rows]


def variant(name: str) -> list[dict]:
    """A schedule the record refuses (R3), built from the real one."""
    rows = [dict(r) for r in real_schedule_rows()]
    first = lambda cond: next(i for i, r in enumerate(rows) if r["condition"] == cond)
    if name == "no C":
        return [r for r in rows if r["condition"] != "C"]
    if name == "C renamed D":
        return [{**r, "condition": "D" if r["condition"] == "C" else r["condition"]} for r in rows]
    if name == "fifth condition of 20 rows":
        return rows + [{"row": str(81 + i), "block": str(21 + i // 4), "position": str(1 + i % 4), "condition": "E"}
                       for i in range(20)]
    if name == "fifth condition of one row":
        return rows + [{"row": "81", "block": "21", "position": "1", "condition": "D"}]
    if name == "B-hook in lower case":
        return [{**r, "condition": "b-hook" if r["condition"] == "B-hook" else r["condition"]} for r in rows]
    if name == "A with 19 rows":
        del rows[first("A")]
        return rows
    if name == "C with 19 rows":
        del rows[first("C")]
        return rows
    if name == "A with 21 rows":
        return rows + [{"row": "81", "block": "21", "position": "1", "condition": "A"}]
    if name == "B-md with 21 rows":
        return rows + [{"row": "81", "block": "21", "position": "1", "condition": "B-md"}]
    if name == "an id repeated in a condition":
        i, j = [k for k, r in enumerate(rows) if r["condition"] == "A"][:2]
        rows[j]["row"] = rows[i]["row"]
        return rows
    if name == "an id repeated across conditions":
        rows[first("C")]["row"] = rows[first("A")]["row"]
        return rows
    if name.startswith("non-integer id "):
        rows[first("A")]["row"] = name[len("non-integer id "):]
        return rows
    raise KeyError(name)


REFUSED_SCHEDULES = ("no C", "C renamed D", "fifth condition of 20 rows", "fifth condition of one row",
                     "B-hook in lower case", "A with 19 rows", "C with 19 rows", "A with 21 rows", "B-md with 21 rows",
                     "an id repeated in a condition", "an id repeated across conditions",
                     "non-integer id x", "non-integer id 1.5", "non-integer id abc", "non-integer id ")


# ------------------------------------------------------------------------------------------ the temporary repository

def git(repo: Path, *args: str, check: bool = True) -> str:
    done = subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, env={**os.environ, **PD.GIT_ENV})
    if check and done.returncode:
        raise RuntimeError(f"git {args}: {done.stderr}")
    return done.stdout


def head(repo: Path) -> str:
    return git(repo, "rev-parse", "HEAD").strip()


def commit_all(repo: Path, message: str = "more") -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return head(repo)


def make_repo(root: Path, commit: bool = True, schedule: bytes | None = None) -> Path:
    """A study repository of the test's own: copies of analysis/review_packages.py and protocol/schedule.csv, and a
    tracked file outside both (docs/readme.md)."""
    root = Path(root).resolve()
    (root / "analysis").mkdir(parents=True)
    (root / "protocol").mkdir()
    (root / "docs").mkdir()
    shutil.copy(REPO / "analysis" / "review_packages.py", root / "analysis" / "review_packages.py")
    if schedule is None:
        shutil.copy(REPO / "protocol" / "schedule.csv", root / "protocol" / "schedule.csv")
    else:
        (root / "protocol" / "schedule.csv").write_bytes(schedule)
    (root / "docs" / "readme.md").write_text("study\n", encoding="utf-8")
    git(root, "init", "-q")
    if commit:
        git(root, "add", "-A")
        git(root, "commit", "-q", "-m", "study")
    return root


def load_module(repo: Path, name: str | None = None):
    """analysis/review_packages.py of `repo`, imported (no bytecode written into the repository)."""
    path = Path(repo) / "analysis" / "review_packages.py"
    spec = importlib.util.spec_from_file_location(name or f"review_packages_under_test_{abs(hash(str(repo)))}", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = before
    return mod


@pytest.fixture(scope="session")
def template_repo(tmp_path_factory) -> Path:
    """A clean, committed study repository, never modified: tests work on copies."""
    return make_repo(tmp_path_factory.mktemp("packages_study") / "repo")


@pytest.fixture(scope="session")
def M(template_repo):
    """The module under test, from the temporary repository."""
    return load_module(template_repo, "review_packages_under_test")


@pytest.fixture
def repo(template_repo, tmp_path) -> Path:
    dst = tmp_path.resolve() / "study"
    shutil.copytree(template_repo, dst, symlinks=True)
    return dst


# ------------------------------------------------------------------------------------------ the roots

class World:
    """The roots of one test, all under tmp_path: the study, a temporary home folder holding the default kept and results
    roots, and the key and review roots (not created)."""

    def __init__(self, tmp: Path, repo: Path, M) -> None:
        self.tmp = Path(tmp).resolve()
        self.repo = repo
        self.M = M
        self.home = self.tmp / "home"
        self.kept = self.home.joinpath(*PD.KEPT_ROOT_DEFAULT)
        self.results = self.home.joinpath(*PD.RESULTS_ROOT_DEFAULT)
        self.key = self.tmp / "key"
        self.review = self.tmp / "review"

    def setup(self, **over):
        values = dict(repo=self.repo, key_root=self.key, review_root=self.review, kept_root=self.kept,
                      results_root=self.results)
        values.update(over)
        return self.M.Setup(**values)

    def env(self) -> dict:
        return {**os.environ, "HOME": str(self.home), "PYTHONDONTWRITEBYTECODE": "1"}

    def cli(self, key=..., review=..., repo: Path | None = None, extra: tuple = ()) -> subprocess.CompletedProcess:
        """python3 <repo>/analysis/review_packages.py draw --key-root K --review-root R (Ellipsis: this World's root;
        None: the flag left out, so the default under the temporary home folder)."""
        repo = repo or self.repo
        key = self.key if key is ... else key
        review = self.review if review is ... else review
        args = [sys.executable, str(Path(repo) / "analysis" / "review_packages.py"), "draw"]
        if key is not None:
            args += ["--key-root", str(key)]
        if review is not None:
            args += ["--review-root", str(review)]
        args += list(extra)
        return subprocess.run(args, capture_output=True, text=True, cwd=str(self.tmp), env=self.env())


@pytest.fixture
def world(tmp_path, repo, M) -> World:
    return World(tmp_path, repo, M)


# ------------------------------------------------------------------------------------------ snapshots

def tree_snapshot(root: Path, skip: tuple[str, ...] = (".git",)) -> dict:
    """Every file (its hash), link (its target) and directory under root, as relative paths; {} when root does not exist.
    Links are not followed."""
    root = Path(root)
    out: dict = {}
    if not root.exists() and not root.is_symlink():
        return out
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d not in skip)
        for d in dns:
            p = Path(dp) / d
            rel = p.relative_to(root).as_posix()
            out[rel + "/"] = ("link", os.readlink(p)) if p.is_symlink() else "dir"
        for f in sorted(fns):
            p = Path(dp) / f
            rel = p.relative_to(root).as_posix()
            out[rel] = ("link", os.readlink(p)) if p.is_symlink() else hashlib.sha256(p.read_bytes()).hexdigest()
    return out


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
