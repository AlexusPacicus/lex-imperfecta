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


# ================================================================================================================
# `select` (specs/review_packages.md, R4 and its detail; test_spec_select.py)
# ================================================================================================================
# A study repository with the record (specs/review_packages.md) committed, a draw.json made by the module's own `draw` whose
# SHA-256 is written into the record's status line and committed, a kept root with a synthetic index.csv in the harness's
# columns. Every expected selection is computed below from the record's words (`ref_select`), never by the module.

import csv as _csv
import io as _io
import json as _json
import re as _re

REFUSAL_NAMES_ROW = _re.compile(r"(?<![\w./-])40\d\d(?![\w./-])")            # rows of the marked schedule
REFUSAL_NAMES_BLOCK = _re.compile(r"(?<![\w./-])7(?:0\d|1\d|20)(?![\w./-])")   # blocks of the marked schedule
KEY_MARK = "zqx"                                                              # inside every attempt key of the tests


def marked_rows(row_offset: int = 4000, block_offset: int = 700) -> list[dict]:
    """The real schedule with row ids 4001-4080 and blocks 701-720, so that a refusal that names a row or a block shows."""
    return [{**r, "row": str(int(r["row"]) + row_offset), "block": str(int(r["block"]) + block_offset)}
            for r in real_schedule_rows()]


def failures(row: int) -> list[str]:
    """Three attempts that failed, in an order that depends on the row."""
    pool = [["failure 1", "failure 2", "failure 3"], ["failure 4", "limit with API errors", "failure 1"],
            ["failure 7", "failure 6", "failure 5"], ["limit with API errors", "failure 2", "failure 2"]]
    return list(pool[row % len(pool)])


def idx_line(row, block, position, condition, attempt: int, outcome: str, key: str | None = None) -> dict:
    return {"key": key if key is not None else f"k{row}a{attempt}{KEY_MARK}", "row": str(row), "block": str(block),
            "position": str(position), "condition": condition, "attempt": str(attempt), "client_sha256": "0" * 64,
            "started": f"2026-12-0{attempt}T10:00:00+00:00", "ended": "" if outcome == "" else f"2026-12-0{attempt}T11:00:00+00:00",
            "outcome": outcome}


def build_lines(sched: list[dict], outcomes: dict[int, list[str]] | None = None, default: tuple = ("valid",)) -> list[dict]:
    """Index lines in the schedule's row order: per row one line per outcome of `outcomes[row]` (the default when absent;
    an empty list gives the row no line)."""
    outcomes = outcomes or {}
    lines = []
    for r in sched:
        row = int(r["row"])
        for n, outcome in enumerate(outcomes.get(row, list(default)), 1):
            lines.append(idx_line(row, r["block"], r["position"], r["condition"], n, outcome))
    return lines


def pilot_lines() -> list[dict]:
    out = []
    for n, cond in enumerate(PD.CONDITIONS, 1):
        out.append(idx_line(f"pilot-{cond}", "", "", cond, 1, "valid", key=f"pilot{n}a1{KEY_MARK}"))
    out.append(idx_line("pilot-A", "", "", "A", 2, "failure 2", key=f"pilot5a2{KEY_MARK}"))
    out.append(idx_line("pilot-C", "", "", "C", 2, "", key=f"pilot6a2{KEY_MARK}"))
    return out


def index_bytes(lines: list[dict], columns: tuple = PD.HARNESS_INDEX_COLUMNS) -> bytes:
    buf = _io.StringIO(newline="")
    w = _csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    for l in lines:
        w.writerow([l.get(c, "") for c in columns])
    return buf.getvalue().encode("utf-8")


# ------------------------------------------------------------------------------------------ R4 from the record's words

class RefStop(Exception):
    """The reference's refusal: a row not ended among those examined, or a row outside the states' domain."""


def ref_state(outcomes: list[str]) -> str:
    if len(outcomes) > PD.ATTEMPTS_PER_ROW or outcomes.count("valid") > 1:
        raise RefStop("outside the domain")
    if outcomes.count("valid") == 1 and all(o != "" for o in outcomes):
        return "valid"
    if len(outcomes) == PD.ATTEMPTS_PER_ROW and all(o != "" for o in outcomes) and "valid" not in outcomes:
        return "terminal"
    return "not ended"


def ref_select(perms: dict, sched: list[dict], lines: list[dict], *, cross: bool = False, first_attempt: bool = False,
               unreadable: tuple = (), hide_shortfall: bool = False, reserve_replaces: bool = False,
               examine_all: bool = False, skip_unended: bool = False) -> dict:
    """R4 and its details 2-4: {"taken": [...], "excluded": [...], "fractions": {...}} with integers for row, block and
    replaces; raises RefStop when the command stops or refuses. The keyword flags are wrong variants (mutants) the tests use
    to check that the reference tells them apart from the record's reading."""
    by_row: dict[int, list[dict]] = {}
    for l in lines:
        if _re.fullmatch(r"[0-9]+", l["row"]):
            by_row.setdefault(int(l["row"]), []).append(l)
    info = {int(r["row"]): r for r in sched}
    taken, excluded, fractions = [], [], {}
    for ci, cond in enumerate(PD.CONDITIONS):
        perm = list(perms[cond])
        if cross:
            other = perms[PD.CONDITIONS[(ci + 1) % len(PD.CONDITIONS)]]
            perm = perm[:PD.PER_CONDITION] + list(other[PD.PER_CONDITION:])
        got, unreplaced = [], []
        for place, row in enumerate(perm):
            if len(got) >= PD.PER_CONDITION and not examine_all:
                break
            ls = by_row.get(row, [])
            outs = [l["outcome"] for l in ls]
            state = ref_state(outs)
            if state == "not ended":
                if skip_unended:
                    continue
                raise RefStop("not ended")
            if len(got) >= PD.PER_CONDITION:
                continue
            if state == "valid":
                key = ls[0]["key"] if first_attempt else next(l["key"] for l in ls if l["outcome"] == "valid")
                if key in unreadable:
                    state = "terminal"
            if state == "terminal":
                excluded.append({"row": row, "block": int(info[row]["block"]), "condition": cond, "outcomes": outs})
                if place < PD.PER_CONDITION or reserve_replaces:     # the wrong reading: an excluded reserve row is replaced
                    unreplaced.append(row)
                continue
            primary = place < PD.PER_CONDITION
            got.append({"row": row, "block": int(info[row]["block"]), "condition": cond, "attempt": key,
                        "selection": "primary" if primary else "replacement",
                        "replaces": None if primary or not unreplaced else unreplaced.pop(-1 if reserve_replaces else 0)})
        taken += got
        fractions[cond] = {"selected": len(got), "rows": PD.ROWS_PER_CONDITION,
                           "shortfall": 0 if hide_shortfall else max(0, PD.PER_CONDITION - len(got))}
    return {"taken": taken, "excluded": excluded, "fractions": fractions}


def ref_try(perms, sched, lines, **kw):
    """ref_select's result, or the string "refused"."""
    try:
        return ref_select(perms, sched, lines, **kw)
    except RefStop:
        return "refused"


def shuffled(taken: list[dict], seed) -> list[dict]:
    out = [dict(t) for t in taken]
    random.Random(seed).shuffle(out)
    return out


def order_mutants(taken: list[dict], seed: str) -> dict[str, list[dict]]:
    """Wrong orders: a public seed, the seed read as a number, no shuffle, a sample, the taken list in another order."""
    rng = random.Random(seed)
    return {"public seed 20261206": shuffled(taken, PD.SEED),
            "seed read as a number": shuffled(taken, int(seed, 16)),
            "no shuffle": [dict(t) for t in taken],
            "sample instead of shuffle": [dict(t) for t in rng.sample(taken, len(taken))],
            "taken in reverse": shuffled(list(reversed(taken)), seed),
            "taken sorted by row": shuffled(sorted(taken, key=lambda t: t["row"]), seed)}


# ------------------------------------------------------------------------------------------ the record's status line

def _lines_edit(text: str, prefix: str, fn) -> str:
    lines = text.split("\n")
    idx = [i for i, l in enumerate(lines) if l.startswith(prefix)]
    assert len(idx) == 1, (prefix, idx)
    lines[idx[0]] = fn(lines[idx[0]])
    return "\n".join(lines)


def put_hash_in_spec(repo: Path, digest: str, place: str, commit: bool = True) -> None:
    """Writes `digest` into the record of the temporary repository: in the status line (first or last line of it), or
    elsewhere (the title, the `Decisions:` line, a line of section 1), then commits (or not)."""
    p = Path(repo) / PD.SPEC
    text = p.read_text(encoding="utf-8")
    if place == "last line of the status":
        assert text.count("No key yet.") == 1
        text = text.replace("No key yet.", f"No key yet. Draw {digest}.")
    elif place == "first line of the status":
        text = _lines_edit(text, "Status:", lambda l: l.replace("Status: ", f"Status: {digest} ", 1))
    elif place == "the title":
        text = _lines_edit(text, "# The human review packages", lambda l: f"{l} {digest}")
    elif place == "the Decisions line":
        text = _lines_edit(text, "Decisions:", lambda l: l.replace("Decisions: ", f"Decisions: {digest} ", 1))
    elif place == "section 1":
        text = _lines_edit(text, "`analysis/review_packages.py` draws", lambda l: f"{l} {digest}")
    elif place == "a later Status line":
        text = text + f"\nStatus: {digest}\n"
    else:
        raise KeyError(place)
    p.write_text(text, encoding="utf-8")
    if commit:
        commit_all(repo, "status")


# ------------------------------------------------------------------------------------------ the world of `select`

class SelWorld(World):
    """A World whose study repository holds the record and a registered draw.json, and whose kept root holds an index.csv.
    `perms` is the reference's permutations for `sched`, `lines` the index's lines as written."""

    sched: list[dict]
    perms: dict
    lines: list[dict]
    draw_sha: str

    def index_path(self) -> Path:
        return self.kept / PD.INDEX

    def cli_select(self, runs=..., key=..., review=..., extra: tuple = (), repo: Path | None = None):
        """python3 <repo>/analysis/review_packages.py select --runs R [--key-root K] [--review-root V] (Ellipsis: this
        World's root; None: the flag left out)."""
        repo = repo or self.repo
        runs = self.kept if runs is ... else runs
        key = self.key if key is ... else key
        review = self.review if review is ... else review
        args = [sys.executable, str(Path(repo) / "analysis" / "review_packages.py"), "select"]
        if runs is not None:
            args += ["--runs", str(runs)]
        if key is not None:
            args += ["--key-root", str(key)]
        if review is not None:
            args += ["--review-root", str(review)]
        args += list(extra)
        return subprocess.run(args, capture_output=True, text=True, cwd=str(self.tmp), env=self.env())


def _study_with_spec(repo: Path, schedule: bytes | None) -> Path:
    make_repo(repo, schedule=schedule)
    (repo / "specs").mkdir()
    shutil.copy(REPO / PD.SPEC, repo / PD.SPEC)
    commit_all(repo, "record")
    return repo


@pytest.fixture(scope="session")
def select_template(tmp_path_factory) -> Path:
    """A clean committed study repository with the record, never modified: tests work on copies."""
    return _study_with_spec(tmp_path_factory.mktemp("select_study") / "repo", None)


def make_select_world(tmp: Path, M, template: Path, *, rows: list[dict] | None = None, outcomes: dict | None = None,
                      extra_lines: list[dict] | None = None, lines: list[dict] | None = None,
                      columns: tuple = PD.HARNESS_INDEX_COLUMNS, index: bytes | None = None, put_index: bool = True,
                      place: str | None = "last line of the status", commit_status: bool = True, put_draw: bool = True,
                      mutate_draw=None, mutate_draw_after=None, key: Path | None = None) -> SelWorld:
    """The study (the real schedule from `template`, or `rows` as a new schedule), the draw by the module's own `draw` into
    `<tmp>/drawsrc`, `mutate_draw` (bytes to bytes) applied to its bytes, their SHA-256 written into the record at `place`
    and committed, the draw.json copied to the key root (after `mutate_draw_after`), and the index written to the kept root
    from `lines` (or from `outcomes` and `extra_lines` over `rows`), or `index` as raw bytes."""
    tmp = Path(tmp).resolve()
    if rows is None:
        repo = tmp / "study"
        shutil.copytree(template, repo, symlinks=True)
        rows = real_schedule_rows()
    else:
        repo = _study_with_spec(tmp / "study", schedule_bytes(rows))
    w = SelWorld(tmp, repo, M)
    if key is not None:
        w.key = Path(key)
    w.sched = rows
    w.perms = expected_permutations(rows)
    M.draw(w.setup(key_root=tmp / "drawsrc"))
    data = (tmp / "drawsrc" / PD.DRAW).read_bytes()
    if mutate_draw is not None:
        data = mutate_draw(data)
    w.draw_sha = hashlib.sha256(data).hexdigest()
    if place is not None:
        put_hash_in_spec(repo, w.draw_sha, place, commit=commit_status)
    if mutate_draw_after is not None:
        data = mutate_draw_after(data)
    if put_draw:
        w.key.mkdir(parents=True, exist_ok=True)
        (w.key / PD.DRAW).write_bytes(data)
    w.lines = lines if lines is not None else build_lines(rows, outcomes) + list(extra_lines or [])
    if put_index:
        w.kept.mkdir(parents=True, exist_ok=True)
        (w.kept / PD.INDEX).write_bytes(index if index is not None else index_bytes(w.lines, columns))
    return w


def draw_obj(data: bytes) -> dict:
    return _json.loads(data.decode("utf-8"))


def draw_bytes(obj) -> bytes:
    return (_json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


# ------------------------------------------------------------------------------------------ scenarios (outcomes by row)

def _first(P, cond, *places) -> list[int]:
    return [P[cond][i] for i in places]


def sc_all_valid(P):
    return {}


def sc_primary_replaced(P):
    return {P["A"][1]: failures(P["A"][1])}


def sc_two_primaries(P):
    return {r: failures(r) for r in _first(P, "B-hook", 0, 2)}


def sc_reserve_invalid(P):
    return {r: failures(r) for r in _first(P, "B-md", 1, 4)}


def sc_four_primaries(P):
    return {r: failures(r) for r in _first(P, "C", 0, 1, 2, 3)}


def sc_deep_reserve(P):
    return {r: failures(r) for r in _first(P, "B-hook", 0, 1, 2, 4, 5)}


def sc_mixed(P):
    out = {}
    for f in (sc_primary_replaced, sc_two_primaries, sc_reserve_invalid, sc_four_primaries):
        out.update(f(P))
    return out


def sc_several_attempts(P):
    A, H = P["A"], P["B-hook"]
    return {A[0]: ["failure 1", "valid"], A[1]: ["failure 1", "failure 2", "valid"], A[2]: ["cut short", "valid"],
            A[3]: ["limit with API errors", "failure 4", "valid"], H[0]: ["valid", "failure 2"],
            H[1]: ["failure 6", "valid", "failure 3"]}


def sc_cut_short_third(P):
    A = P["A"]
    return {A[0]: ["failure 1", "failure 2", "cut short"], A[1]: ["limit with API errors", "cut short", "failure 5"]}


def sc_three_valid(P):
    Bm = P["B-md"]
    keep = {Bm[2], Bm[9], Bm[17]}
    return {r: failures(r) for r in Bm if r not in keep}


def sc_shortfalls(P):
    out = {}
    for cond, keep in (("A", ()), ("B-hook", (5,)), ("B-md", (0, 19))):
        for i, r in enumerate(P[cond]):
            if i not in keep:
                out[r] = failures(r)
    return out


def sc_not_examined(P):
    """Rows after the fourth taken are not examined: running, one failure, no line."""
    return {P["C"][4]: [""], P["C"][5]: ["failure 1"], P["B-hook"][19]: [], P["A"][6]: ["valid", ""],
            P["B-md"][4]: ["failure 1", "failure 2", ""]}


def sc_not_examined_after_replacement(P):
    return {P["A"][0]: failures(P["A"][0]), P["A"][5]: [""], P["A"][9]: []}


SCENARIOS = {"every row valid": sc_all_valid, "an invalid primary replaced": sc_primary_replaced,
             "two invalid primaries replaced in order": sc_two_primaries,
             "an invalid reserve row replaces nothing": sc_reserve_invalid, "all four primaries invalid": sc_four_primaries,
             "a deep reserve with invalid rows": sc_deep_reserve, "invalid rows in every condition": sc_mixed,
             "rows with several attempts": sc_several_attempts, "a cut short third attempt is terminal": sc_cut_short_third,
             "a condition with three valid rows": sc_three_valid, "shortfalls of one to four": sc_shortfalls,
             "rows after the fourth taken are not examined": sc_not_examined,
             "rows after a replacement are not examined": sc_not_examined_after_replacement}


def ns_primary_running(P):
    return {P["A"][2]: [""]}


def ns_primary_no_line(P):
    return {P["B-hook"][1]: []}


def ns_primary_two_failures(P):
    return {P["B-md"][0]: ["failure 1", "failure 2"]}


def ns_primary_failure_cut_short(P):
    return {P["C"][3]: ["failure 1", "cut short"]}


def ns_primary_cut_short_alone(P):
    return {P["A"][0]: ["cut short"]}


def ns_valid_with_running(P):
    return {P["A"][1]: ["valid", ""]}


def ns_third_running(P):
    return {P["B-hook"][2]: ["failure 1", "failure 2", ""]}


def ns_failure_then_running(P):
    return {P["B-md"][1]: ["failure 1", ""]}


def ns_reserve_running(P):
    return {P["A"][1]: failures(P["A"][1]), P["A"][4]: [""]}


def ns_reserve_no_line(P):
    return {P["C"][0]: failures(P["C"][0]), P["C"][4]: []}


def ns_end_of_a_short_condition(P):
    Bm = P["B-md"]
    out = {r: failures(r) for r in Bm}
    out[Bm[19]] = [""]
    return out


def ns_running_among_a_shortfall(P):
    Bh = P["B-hook"]
    out = {r: failures(r) for r in Bh[:15]}
    out[Bh[7]] = ["failure 1", "valid", ""]
    return out


NOT_ENDED = {"a primary running": ns_primary_running, "a primary with no line": ns_primary_no_line,
             "a primary with two failures": ns_primary_two_failures,
             "a primary with a failure and a cut short attempt": ns_primary_failure_cut_short,
             "a primary cut short alone": ns_primary_cut_short_alone,
             "a valid primary with a running line": ns_valid_with_running,
             "a primary whose third attempt is running": ns_third_running,
             "a primary with a failure and a running attempt": ns_failure_then_running,
             "a reserve row running": ns_reserve_running, "a reserve row with no line": ns_reserve_no_line,
             "the last row of a condition short of valid rows running": ns_end_of_a_short_condition,
             "a running row reached because the condition is short": ns_running_among_a_shortfall}


def ref_status_line(text: str) -> str:
    """R4 detail 1: the lines from the first one that starts `Status:` to the one before the first later one that starts
    `Decisions:`, joined by newlines; "" without a Status line (the tests give texts that have both)."""
    lines = text.split("\n")
    s = next((i for i, l in enumerate(lines) if l.startswith("Status:")), None)
    if s is None:
        return ""
    d = next((i for i in range(s + 1, len(lines)) if lines[i].startswith("Decisions:")), None)
    return "\n".join(lines[s:d]) if d is not None else ""


# ------------------------------------------------------------------------------------------ lines the record refuses (detail 2, 3)

def _row_lines(rows, row, outs):
    return build_lines(rows, {row: outs})


def lm_outside(rows, P):
    return build_lines(rows) + [idx_line(9999, 5, 1, "A", 1, "valid", key=f"extra9{KEY_MARK}")]


def lm_below(rows, P):
    return build_lines(rows) + [idx_line(5, 1, 1, "A", 1, "valid", key=f"extra5{KEY_MARK}")]


def _edit_first(rows, P, field, fn, cond="A"):
    lines = build_lines(rows)
    target = str(P[cond][0])
    for l in lines:
        if l["row"] == target:
            l[field] = fn(l[field])
            return lines
    raise AssertionError("no line")


def lm_block(rows, P):
    return _edit_first(rows, P, "block", lambda v: str(int(v) + 1))


def lm_block_empty(rows, P):
    return _edit_first(rows, P, "block", lambda v: "")


def lm_position(rows, P):
    return _edit_first(rows, P, "position", lambda v: str(int(v) % 4 + 1))


def lm_condition_other(rows, P):
    return _edit_first(rows, P, "condition", lambda v: "C")


def lm_condition_unknown(rows, P):
    return _edit_first(rows, P, "condition", lambda v: "Z")


def lm_condition_lower(rows, P):
    return _edit_first(rows, P, "condition", lambda v: v.lower())


def lm_empty_key(rows, P):
    return _edit_first(rows, P, "key", lambda v: "")


def lm_empty_key_on_a_reserve_row(rows, P):
    lines = build_lines(rows)
    target = str(P["B-md"][1])
    for l in lines:
        if l["row"] == target:
            l["key"] = ""
    return lines


def lm_repeated_key_across_rows(rows, P):
    lines = build_lines(rows)
    first = next(l for l in lines if l["row"] == str(P["A"][0]))
    second = next(l for l in lines if l["row"] == str(P["A"][1]))
    second["key"] = first["key"]
    return lines


def lm_repeated_key_in_a_row(rows, P):
    r = P["A"][0]
    lines = _row_lines(rows, r, ["failure 1", "failure 2", "valid"])
    mine = [l for l in lines if l["row"] == str(r)]
    mine[1]["key"] = mine[0]["key"]
    return lines


def lm_four_lines(rows, P):
    return _row_lines(rows, P["A"][0], ["failure 1", "failure 2", "failure 3", "failure 4"])


def lm_four_lines_with_valid(rows, P):
    return _row_lines(rows, P["A"][0], ["failure 1", "failure 2", "failure 3", "valid"])


def lm_four_lines_on_a_reserve_row(rows, P):
    Bm = P["B-md"]
    return build_lines(rows, {Bm[0]: failures(Bm[0]), Bm[4]: ["failure 1", "failure 2", "failure 3", "failure 4"]})


def lm_two_valid(rows, P):
    return _row_lines(rows, P["A"][0], ["valid", "valid"])


def lm_two_valid_of_three(rows, P):
    return _row_lines(rows, P["A"][0], ["valid", "failure 1", "valid"])


def lm_two_valid_after_failures(rows, P):
    return _row_lines(rows, P["C"][2], ["valid", "failure 1", "valid"])


LINE_REFUSALS = {"a line whose row is outside the schedule (above)": lm_outside,
                 "a line whose row is outside the schedule (below)": lm_below,
                 "a block that differs": lm_block, "an empty block": lm_block_empty,
                 "a position that differs": lm_position, "a condition that differs": lm_condition_other,
                 "an unknown condition": lm_condition_unknown, "a condition in lower case": lm_condition_lower,
                 "an empty key": lm_empty_key, "an empty key on a second row": lm_empty_key_on_a_reserve_row,
                 "a key repeated across two rows": lm_repeated_key_across_rows,
                 "a key repeated inside a row": lm_repeated_key_in_a_row, "four lines for a row": lm_four_lines,
                 "four lines for a row, one valid": lm_four_lines_with_valid,
                 "four lines for a row of the reserve": lm_four_lines_on_a_reserve_row,
                 "two valid lines for a row": lm_two_valid, "two valid lines of three for a row": lm_two_valid_of_three,
                 "two valid lines for a row of C": lm_two_valid_after_failures}
