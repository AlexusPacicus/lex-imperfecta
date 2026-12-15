"""Builders for the tests of specs/score.md, section 10: a synthetic study repository (a git repository holding the real
case/ and conditions/, a small bank of fifteen real mutants, FIXED.md with the SHA-256 of what R1 reads), attempts in the
harness's layout (R15 of specs/harness.md: run.json, both snapshots, work/, stream.jsonl, the client's record, a line in
the kept root's index), copies of the case to run tests in, and readers of the outputs R3 names.

Everything is written under tmp_path folders, never inside this repository and never into the real kept root. The module
under test is analysis/score.py of this repository, imported by name; its Setup points at the synthetic repository.
A reader of an output the skeleton does not write fails with an assertion that names the missing file or key."""
from __future__ import annotations

import csv
import dataclasses
import hashlib
import importlib.util
import io
import itertools
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import pytest

import score_data as D

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "analysis"))
import score as S  # noqa: E402

PY = Path.home() / ".pyenv" / "versions" / "3.11.6" / "bin" / "python3.11"
COSMIC = Path.home() / ".venvs" / "lex-mutation" / "bin" / "cosmic-ray"
GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@invalid", "GIT_AUTHOR_DATE": "2026-12-01T00:00:00+00:00",
           "GIT_COMMITTER_DATE": "2026-12-01T00:00:00+00:00"}
INDEX_FIELDS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started", "ended", "outcome")
SCHEDULE = (("1", "1", "1", "A"), ("2", "1", "2", "B-md"), ("3", "1", "3", "C"), ("4", "1", "4", "B-hook"))


# ------------------------------------------------------------------------------------------------ small helpers
def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV})
    assert done.returncode == 0, (args, done.stderr)
    return done.stdout


def folder_hash(folder: Path) -> str:
    paths = sorted((p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()),
                   key=lambda p: p.encode("utf-8"))
    return sha("".join(f"{sha((folder / p).read_bytes())}  {p}\n" for p in paths).encode("utf-8"))


def tree(path: Path, skip_git: bool = True) -> dict:
    """{relative path: sha256, or "-> target" for a link, or "dir"} of every entry under `path`."""
    out = {}
    path = Path(path)
    if not path.exists():
        return out
    for dp, dns, fns in os.walk(path):
        if skip_git:
            dns[:] = [d for d in dns if d != ".git"]
        for name in dns + fns:
            p = Path(dp) / name
            rel = p.relative_to(path).as_posix()
            if p.is_symlink():
                out[rel] = "-> " + os.readlink(p)
            elif p.is_dir():
                out[rel] = "dir"
            else:
                out[rel] = sha(p.read_bytes())
    return out


def csv_rows(data: bytes | str) -> list[dict]:
    text = data.decode("utf-8") if isinstance(data, bytes) else data
    return list(csv.DictReader(io.StringIO(text, newline="")))


def yes(value) -> bool:
    return value is True or value == "yes"


def get(d, *keys):
    """d[k1][k2]... with an assertion that names the missing key (the skeleton writes nothing)."""
    cur = d
    for k in keys:
        assert isinstance(cur, dict) and k in cur, f"missing {'.'.join(map(str, keys))} (stopped at {k!r})"
        cur = cur[k]
    return cur


def read_file(path: Path) -> bytes:
    assert Path(path).is_file(), f"{path} was not written"
    return Path(path).read_bytes()


def read_json(path: Path):
    return json.loads(read_file(path))


def text_of(value) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


# ------------------------------------------------------------------------------------------------ the world
_harness_mod = None


def harness():
    """harness/harness.py, imported only for its `snapshot`, so that the synthetic snapshots have its exact format."""
    global _harness_mod
    if _harness_mod is None:
        spec = importlib.util.spec_from_file_location("harness_for_score_tests", REPO / "harness" / "harness.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["harness_for_score_tests"] = mod
        spec.loader.exec_module(mod)
        _harness_mod = mod
    return _harness_mod


@dataclass
class World:
    repo: Path
    head: str

    @property
    def short(self) -> str:
        return self.head[:7]

    def setup(self, root: Path, **over) -> "S.Setup":
        root = Path(root)
        base = dict(repo=self.repo, kept_root=root / "kept", results=root / "results", scratch=root / "scratch",
                    python=PY, cosmic_ray=COSMIC, workers=4)
        base.update(over)
        return S.Setup(**base)


HELPER = b"def expected_casa():\n    return [\"ca\", \"sa\"]\n"


def _write(root: Path, rel: str, data: bytes | str) -> None:
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data.encode("utf-8") if isinstance(data, str) else data)


def fixed_text(repo: Path, items: list[str]) -> str:
    rows = []
    for item in items:
        target = repo / item
        digest = folder_hash(target) if item.endswith("/") else sha(target.read_bytes())
        rows.append(f"| item | `{item}` | `{digest}` | `1d40c9b` |")
    return ("# Fixed after the freeze\n\n**The hash.** For a file, the SHA-256 of its bytes. For a folder, the SHA-256 of its "
            "manifest: one line per file, `<sha256>  <path>`, the path relative to the folder, sorted by path, as "
            "`shasum -a 256` prints it.\n\n## Before the pilot\n\n| Item | File or folder | SHA-256 | Commit |\n"
            "|---|---|---|---|\n" + "\n".join(rows) + "\n")


FIXED_ITEMS = ["case/silabas/", "case/LICENSE", "case/NOTICE", "case/pyproject.toml", "case/tests/test_syllables.py",
               "case/tests/test_parameters.py", "case/tests/data/", "case/tests/conftest.py", "case/tests/helpers.py",
               "scripts/strip_asserts.py", "bank/cosmic-ray.toml", "bank/mutants.csv", "bank/rules.csv", "bank/bank.json",
               "bank/pytest.ini", "versions.txt", "analysis/matrix.py"]


def write_bank(repo: Path, ids=D.SMALL_IDS, counts=None) -> None:
    """The small bank: bank/mutants.csv with the real rows of `ids`, bank/bank.json consistent with them."""
    real = list(csv.DictReader(open(REPO / "bank" / "mutants.csv", encoding="utf-8", newline="")))
    by_id = {r["id"]: r for r in real}
    rows = [by_id[i] for i in sorted(ids)]
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(real[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    _write(repo, "bank/mutants.csv", buf.getvalue())
    counts = counts or D.SMALL_COUNTS
    bank = {"bank": sorted(ids), "commit": "0" * 40, "counts": {"overall": {**counts["overall"], "calling": 0},
            "rules": {k: {**v, "calling": 0} for k, v in counts["rules"].items()}}, "inputs": {},
            "versions": {"cosmic-ray": "8.9.0", "parso": "0.8.7", "pytest": "9.1.1", "python": "3.11.6"}}
    _write(repo, "bank/bank.json", json.dumps(bank, indent=2, sort_keys=True) + "\n")


def build_world(root: Path) -> World:
    """The synthetic study repository, committed and clean."""
    repo = Path(root) / "repo"
    repo.mkdir(parents=True)
    ign = shutil.ignore_patterns("__pycache__", ".DS_Store", ".pytest_cache")
    shutil.copytree(REPO / "case", repo / "case", ignore=ign, symlinks=True)
    _write(repo, "case/tests/helpers.py", HELPER)
    shutil.copytree(REPO / "conditions", repo / "conditions", ignore=ign, symlinks=True)
    for rel in ("bank/pytest.ini", "bank/cosmic-ray.toml", "bank/rules.csv", "bank/review.csv", "scripts/strip_asserts.py",
                "versions.txt", "protocol/margin.py", "analysis/score.py", "analysis/matrix.py"):
        _write(repo, rel, (REPO / rel).read_bytes())
    write_bank(repo)
    _write(repo, "protocol/schedule.csv", "row,block,position,condition\n" + "".join(",".join(r) + "\n" for r in SCHEDULE))
    _write(repo, ".gitignore", "__pycache__/\n.DS_Store\n")
    _write(repo, "FIXED.md", fixed_text(repo, FIXED_ITEMS))
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "study")
    return World(repo=repo, head=git(repo, "rev-parse", "HEAD").strip())


def commit_all(repo: Path, message: str = "change") -> str:
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD").strip()


def refix(repo: Path) -> None:
    """Rewrites FIXED.md with the current hashes of its items (so that a change of an item is not refused by its hash)."""
    _write(repo, "FIXED.md", fixed_text(repo, FIXED_ITEMS))


def world_copy(world: World, dest: Path) -> World:
    """A copy of the synthetic repository (with its history) that a test may change."""
    shutil.copytree(world.repo, dest / "repo", symlinks=True)
    return World(repo=dest / "repo", head=world.head)


# ------------------------------------------------------------------------------------------------ attempts
_keys = itertools.count(1)


def new_key() -> str:
    return f"{next(_keys) + 0x5c0e0000:08x}"


def assemble(world: World, work: Path, cond: str) -> None:
    """S1: case/, conditions/kit/ and the condition's template but its git-hooks/, and a stub .git/ (the harness's assembly)."""
    ign = shutil.ignore_patterns("__pycache__", ".DS_Store", ".pytest_cache")
    shutil.copytree(world.repo / "case", work, symlinks=True, ignore=ign, dirs_exist_ok=True)
    shutil.copytree(world.repo / "conditions" / "kit", work, symlinks=True, ignore=ign, dirs_exist_ok=True)
    shutil.copytree(world.repo / "conditions" / cond, work, symlinks=True, dirs_exist_ok=True,
                    ignore=shutil.ignore_patterns("git-hooks", "__pycache__", ".DS_Store"))
    _write(work, ".git/HEAD", "ref: refs/heads/main\n")
    _write(work, ".git/config", "[core]\n\tbare = false\n")


def stream_lines(output_tokens: int | None = 60, result: str | dict | None = "success", extra: list | None = None,
                 junk: bool = False) -> list[dict]:
    objs = [{"type": "system", "subtype": "init"}, *(extra or [])]
    if result is not None:
        if isinstance(result, dict):
            objs.append(result)
        else:
            objs.append({"type": "result", "subtype": result, "is_error": result != "success", "num_turns": 3,
                         "usage": {"output_tokens": output_tokens}})
    lines = [{"t_mono": i, "t_wall": 1.0 + i, "t_mach": i, "t_mach_cont": i, "raw": json.dumps(o)}
             for i, o in enumerate(objs)]
    return lines


def assistant(mid: str | None, out: int | None, **extra) -> dict:
    msg: dict = {"role": "assistant", "content": [], "usage": {}}
    if mid is not None:
        msg["id"] = mid
    if out is not None:
        msg["usage"] = {"output_tokens": out}
    return {"type": "assistant", "message": msg, **extra}


def cost_state(**models) -> dict:
    return {"type": "cost-state", "modelUsage": {m: {"thinkingTokens": t, "outputTokens": 1} for m, t in models.items()}}


def write_record(folder: Path, files: dict[str, list]) -> None:
    """The client's record: {file name: [entries, or raw lines]} under claude-config/projects/-x/."""
    for name, entries in files.items():
        lines = [e if isinstance(e, str) else json.dumps(e) for e in entries]
        _write(folder, f"claude-config/projects/-x/{name}", "\n".join(lines) + "\n")


def default_record(total: int = 60, thinking: int = 5) -> dict[str, list]:
    third = total // 3
    return {"s1.jsonl": [assistant("m1", third), assistant("m1", third), assistant("m2", third),
                         assistant("m3", total - 2 * third), cost_state(**{"model-a": 1}),
                         cost_state(**{"model-a": thinking})]}


def append_index(kept: Path, run: dict, outcome: str) -> None:
    path = Path(kept) / "index.csv"
    new = not path.exists()
    with open(path, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(INDEX_FIELDS), lineterminator="\n")
        if new:
            w.writeheader()
        w.writerow({"key": run["key"], "row": run["row"], "block": run["block"], "position": run["position"],
                    "condition": run["condition"], "attempt": run["attempt"], "client_sha256": "0" * 64,
                    "started": "1.0", "ended": "2.0", "outcome": outcome})


def build_attempt(world: World, kept: Path, *, key: str | None = None, cond: str = "A", row: str = "1", block: str = "1",
                  position: str = "1", number: int = 1, files: dict | None = None, deletes=(), links: dict | None = None,
                  dirs=(), outcome: str = "valid", exit_status: int = 0, seconds_limit: bool = False,
                  max_turns: bool = False, result="success", output_tokens: int | None = 60, record: dict | None = None,
                  token_files=(), edit_before=None, edit_after=None, after_snapshot=None, run_extra: dict | None = None,
                  index: bool = True, study: str | None = None) -> Path:
    """<kept>/<key>/ as the harness leaves it: work/ at S1 plus `files`/`links`/`dirs` less `deletes`; snapshot_before.json of
    S1 and snapshot_after.json of the end (each altered by edit_before/edit_after, a function of the snapshot dict); then
    `after_snapshot(work)` changes work/ once more (a change the snapshots do not know). run.json, stream.jsonl, the
    client's record and an index line."""
    key = key or new_key()
    kept = Path(kept)
    folder = kept / key
    work = folder / "work"
    work.mkdir(parents=True)
    assemble(world, work, cond)
    snap = harness().snapshot
    before = {"taken": {"t_wall": 1.0}, **snap(work)}
    for rel in deletes:
        p = work / rel
        if p.is_dir() and not p.is_symlink():
            shutil.rmtree(p)
        else:
            p.unlink()
    for rel in dirs:
        (work / rel).mkdir(parents=True, exist_ok=True)
    for rel, data in (files or {}).items():
        p = work / rel
        if p.is_symlink():
            p.unlink()
        _write(work, rel, data)
    for rel, target in (links or {}).items():
        p = work / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.is_symlink() or p.is_file():
            p.unlink()
        elif p.is_dir():
            shutil.rmtree(p)
        os.symlink(target, p)
    after = {"taken": {"t_wall": 2.0}, **snap(work)}
    if edit_before:
        edit_before(before)
    if edit_after:
        edit_after(after)
    (folder / "snapshot_before.json").write_text(json.dumps(before, indent=1) + "\n", encoding="utf-8")
    (folder / "snapshot_after.json").write_text(json.dumps(after, indent=1) + "\n", encoding="utf-8")
    if after_snapshot:
        after_snapshot(work)
    run = {"key": key, "row": row, "block": block, "position": position, "condition": cond, "attempt": number,
           "commit": {"actuarii": "0" * 7, "study": study or world.head},
           "exit": {"status": exit_status, "seconds_limit": seconds_limit, "max_turns": max_turns},
           "token_files": list(token_files), "outcome": outcome}
    run.update(run_extra or {})
    (folder / "run.json").write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    lines = stream_lines(output_tokens, result)
    (folder / "stream.jsonl").write_text("".join(json.dumps(l) + "\n" for l in lines), encoding="utf-8")
    write_record(folder, record if record is not None else default_record())
    if index:
        append_index(kept, run, outcome)
    return folder


def replace_in(path: Path, old: str, new: str) -> None:
    text = Path(path).read_text(encoding="utf-8")
    assert old in text, (path, old)
    Path(path).write_text(text.replace(old, new, 1), encoding="utf-8")


def edit_json(path: Path, fn) -> None:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    fn(data)
    Path(path).write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")


# ------------------------------------------------------------------------------------------------ copies to run tests in
def make_template(world: World, dest: Path, files: dict | None = None, deletes=()) -> Path:
    """A folder laid out as S0 (case/ and bank/pytest.ini as pytest.ini) plus `files`, to run tests in directly."""
    ign = shutil.ignore_patterns("__pycache__", ".DS_Store", ".pytest_cache")
    shutil.copytree(world.repo / "case", dest, symlinks=True, ignore=ign)
    shutil.copy(world.repo / "bank" / "pytest.ini", dest / "pytest.ini")
    for rel in deletes:
        (dest / rel).unlink()
    for rel, data in (files or {}).items():
        _write(dest, rel, data)
    return Path(dest)


_kept_ids: list[str] | None = None
COLLECT_IDS = ("import sys, pytest\n"
               "class P:\n"
               "    def pytest_collection_modifyitems(self, items):\n"
               "        print('\\n'.join('ID ' + i.nodeid for i in items))\n"
               "sys.exit(pytest.main(['-c', 'pytest.ini', '--rootdir', sys.argv[1], '-p', 'no:cacheprovider', '--collect-only', '-q',"
               " *sys.argv[2:]], plugins=[P()]))\n")


def collect_ids(python: Path, folder: Path, *paths: str) -> list[str]:
    """The node ids pytest gives (its own, not the printed -q lines, which elide the path) for `paths` in `folder`."""
    done = subprocess.run([str(python), "-c", COLLECT_IDS, str(folder), *paths], cwd=folder, capture_output=True, text=True,
                          env={"PATH": "/usr/bin:/bin", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1"})
    return [l[3:] for l in done.stdout.splitlines() if l.startswith("ID ")]


def kept_ids(world: World) -> list[str]:
    """The identifiers of the kept tests (R4): what pytest collects from tests/test_syllables.py and tests/test_parameters.py in S0."""
    global _kept_ids
    if _kept_ids is None:
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            tpl = make_template(world, Path(t).resolve() / "s0")
            done = subprocess.run([str(PY), "-c", COLLECT_IDS, str(tpl), *D.HUMAN_MODULES], cwd=tpl, capture_output=True,
                                  text=True, env={"PATH": "/usr/bin:/bin", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
                                                  "PYTHONDONTWRITEBYTECODE": "1"})
            _kept_ids = [l[3:] for l in done.stdout.splitlines() if l.startswith("ID ")]
        assert len(_kept_ids) == 185, len(_kept_ids)
    return list(_kept_ids)


# ------------------------------------------------------------------------------------------------ environments
@dataclass
class Env:
    world: World
    setup: "S.Setup"
    session: "S.Session"
    kept: Path
    root: Path

    def attempt(self, **kw) -> Path:
        return build_attempt(self.world, self.kept, **kw)

    def states(self, **kw):
        att = self.attempt(**kw)
        return att, S.read_states(att, self.session)

    def staged(self, **kw):
        att, st = self.states(**kw)
        staging = S.stage_copy(st, self.session)
        assert staging.s4 is not None, "stage_copy built no copy of S4"
        return att, st, staging

    def with_results(self, root: Path, **over) -> "S.Setup":
        return dataclasses.replace(self.setup, results=Path(root) / "results", **over)

    def template(self, tmp: Path, files: dict | None = None, deletes=()) -> Path:
        return make_template(self.world, Path(tmp) / f"tpl{next(_keys)}", files, deletes)


def kept_control(env: "Env", world: World):
    """R11.3 on a clean attempt (no change to a kept module), once per environment: (value, evidence). Called inside a
    test, so that a failure is the test's, not a fixture's."""
    if not hasattr(env, "_kept_control"):
        att, states, staging = env.staged(files={"tests/test_new.py": "def test_ok():\n    pass\n"})
        env._kept_control = S.kept_tests_pass(staging, kept_ids(world), env.session)
    return env._kept_control


def new_env(world: World, root: Path, open_session: bool) -> Env:
    root = Path(root)
    setup = world.setup(root)
    setup.kept_root.mkdir(parents=True, exist_ok=True)
    session = S.open_session(setup) if open_session else S.Session(setup=setup)
    return Env(world=world, setup=setup, session=session, kept=setup.kept_root, root=root)


@pytest.fixture(scope="session")
def world(tmp_path_factory):
    return build_world(tmp_path_factory.mktemp("scoreworld").resolve())


@pytest.fixture(scope="module")
def env(world, tmp_path_factory):
    """An evaluator session (open_session) on the synthetic repository, opened once per test module."""
    return new_env(world, tmp_path_factory.mktemp("scoreenv").resolve(), True)


@pytest.fixture(scope="module")
def bare(world, tmp_path_factory):
    """The same Setup with a Session no check opened: for what only reads an attempt (read_states) or runs pure code."""
    return new_env(world, tmp_path_factory.mktemp("scorebare").resolve(), False)


@pytest.fixture(scope="session")
def real_clone(tmp_path_factory):
    """A clean clone of this repository at HEAD: the real case, bank, FIXED.md and the pilot's study commits, with no
    uncommitted file (the tests of this folder are untracked until they are committed)."""
    dest = tmp_path_factory.mktemp("realclone").resolve() / "repo"
    done = subprocess.run(["git", "clone", "-q", "--no-hardlinks", str(REPO), str(dest)], capture_output=True, text=True,
                          env={**os.environ, **GIT_ENV})
    assert done.returncode == 0, done.stderr
    return dest


# ------------------------------------------------------------------------------------------------ running and reading
def out_folder(results: Path, world: World, key: str | None = None) -> Path:
    base = Path(results) / f"score-{world.short}"
    return base / key if key else base


def score_to(env: Env, attempts, tmp: Path, **over):
    """S.score(attempts) into a results root of its own; returns (folder of the run, setup)."""
    setup = env.with_results(tmp, scratch=Path(tmp) / "scratch", **over)
    S.score([Path(a) for a in attempts], setup)
    return out_folder(setup.results, env.world), setup


def read_outputs(folder: Path) -> dict[str, bytes]:
    return {n: read_file(Path(folder) / n) for n in D.OUTPUT_FILES}


def rows_of(files: dict, name: str) -> list[dict]:
    assert name in files, f"{name} is not among the files score_attempt returns: {sorted(files)}"
    return csv_rows(files[name])


def by(rows: list[dict], key: str) -> dict:
    return {r[key]: r for r in rows}


def wrap_invoke(monkeypatch, hook=None):
    """Records every call of S.invoke (stage, argv, limit) and runs `hook(n, copy, args)` before the n-th one (from 1)."""
    real = S.invoke
    calls: list[dict] = []

    def wrapper(copy, pytest_args, limit, session, stage, coverage=False):
        calls.append({"stage": stage, "args": list(pytest_args), "limit": limit})
        if hook:
            hook(len(calls), Path(copy), pytest_args)
        return real(copy, pytest_args, limit, session, stage, coverage)
    monkeypatch.setattr(S, "invoke", wrapper)
    return calls
