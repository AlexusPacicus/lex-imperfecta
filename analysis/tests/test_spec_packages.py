"""Tests of specs/review_packages.md for analysis/review_packages.py, the `draw` command only: R1 (roots), R2 (the refusals and
the terminal output as they apply to `draw`), R3 (the draw), I1 (nothing outside the key root changes) and I3's first clause
(the same schedule gives the same draw.json): verification check 1 and the parts of check 7 that concern `draw`. Test first:
written from the record and the interface skeleton, before any implementation. Every test builds its own study repository, its
own key, review, kept and results roots under tmp_path (packages_builders.py); the real roots under the home folder are never
touched (the command line runs with HOME moved to a temporary folder)."""
from __future__ import annotations

import csv
import io
import json
import os
import platform
import re
import shutil
from pathlib import Path

import pytest

import packages_builders as B
import packages_data as PD
from packages_builders import M, World, repo, template_repo, world  # noqa: F401  (fixtures)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "review_packages.md"))
HASH_LINE = re.compile(r"[0-9a-f]{64}\n")


def norm(text: str) -> str:
    return " ".join(text.split())


# ------------------------------------------------------------------------------------------ helpers

def read_draw(root: Path) -> bytes:
    p = Path(root) / PD.DRAW
    assert p.is_file(), f"{PD.DRAW} was not written in {root}"
    return p.read_bytes()


def rows_of(schedule: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(schedule.decode("utf-8"), newline="")))


def expected_draw_bytes(repo: Path) -> bytes:
    sched = (repo / "protocol" / "schedule.csv").read_bytes()
    obj = {"seed": PD.SEED, "schedule_sha256": B.sha256_of(repo / "protocol" / "schedule.csv"), "commit": B.head(repo),
           "python": platform.python_version(), "permutations": B.expected_permutations(rows_of(sched))}
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def set_schedule(repo: Path, rows: list[dict], newline: str = "\n") -> None:
    (repo / "protocol" / "schedule.csv").write_bytes(B.schedule_bytes(rows, newline))
    B.commit_all(repo, "schedule")


def draw_ok(w: World, **over) -> tuple[Path, str]:
    path, sha = w.M.draw(w.setup(**over))
    return path, sha


def assert_refused_in_process(w: World, setup=None) -> None:
    setup = setup or w.setup()
    before = B.tree_snapshot(w.tmp)
    with pytest.raises(w.M.Refused):
        w.M.draw(setup)
    assert B.tree_snapshot(w.tmp) == before, "a refusal wrote something"


def assert_cli_refusal(done, w: World, before: dict) -> None:
    assert done.returncode == 2, f"exit {done.returncode}, expected 2 (stdout {done.stdout!r}, stderr {done.stderr!r})"
    assert done.stdout == "", f"a refusal printed on stdout: {done.stdout!r}"
    assert done.stderr.strip(), "a refusal prints its message on stderr"
    assert str(PD.SEED) not in done.stderr
    assert B.tree_snapshot(w.tmp) == before, "a refusal wrote something"


def append(path: Path, text: str) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(text)


def swap_schedule_lines(repo: Path) -> None:
    p = repo / "protocol" / "schedule.csv"
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    lines[2], lines[3] = lines[3], lines[2]
    p.write_text("".join(lines), encoding="utf-8")


# ------------------------------------------------------------------------------------------ guard

def test_packages_data_matches_the_spec():
    spec = norm(SPEC.read_text(encoding="utf-8"))
    for text in PD.SPEC_TEXTS:
        assert norm(text) in spec, text[:80]
    sk = B.load_module(REPO, "review_packages_skeleton_for_the_guard")
    assert (sk.SEED, sk.CONDITIONS, sk.ROWS_PER_CONDITION) == (PD.SEED, PD.CONDITIONS, PD.ROWS_PER_CONDITION)
    assert (sk.SCHEDULE, sk.DRAW, sk.COMMITTED, sk.GIT_ENV) == (PD.SCHEDULE, PD.DRAW, PD.COMMITTED, PD.GIT_ENV)
    assert sk.KEY_ROOT == Path.home().joinpath(*PD.KEY_ROOT_DEFAULT)
    assert sk.REVIEW_ROOT == Path.home().joinpath(*PD.REVIEW_ROOT_DEFAULT)
    assert sk.KEPT_ROOT == Path.home().joinpath(*PD.KEPT_ROOT_DEFAULT)
    assert sk.RESULTS_ROOT == Path.home().joinpath(*PD.RESULTS_ROOT_DEFAULT)
    rows = B.real_schedule_rows()
    assert len(rows) == 80 and tuple(rows[0]) == PD.SCHEDULE_COLUMNS
    for cond in PD.CONDITIONS:
        assert sum(r["condition"] == cond for r in rows) == PD.ROWS_PER_CONDITION
    assert {r["condition"] for r in rows} == set(PD.CONDITIONS)


# ------------------------------------------------------------------------------------------ check 1: reading the schedule

def test_packages_01_read_schedule_gives_the_rows_as_written(M, template_repo):
    got = M.read_schedule(template_repo / "protocol" / "schedule.csv")
    want = B.real_schedule_rows()
    assert len(got) == len(want) == 80
    for g, x in zip(got, want):
        assert {k: g[k] for k in PD.SCHEDULE_COLUMNS} == x


def test_packages_01_read_schedule_refuses_a_file_that_is_not_utf8_csv(M, tmp_path):
    bad = tmp_path / "s.csv"
    bad.write_bytes(b"row,block,position,condition\n1,1,1,\xff\xfe\n")
    with pytest.raises(M.Refused):
        M.read_schedule(bad)


def test_packages_01_read_schedule_refuses_a_file_without_the_columns(M, tmp_path):
    bad = tmp_path / "s.csv"
    bad.write_text("row,block,position\n1,1,1\n", encoding="utf-8")
    with pytest.raises(M.Refused):
        M.read_schedule(bad)


# ------------------------------------------------------------------------------------------ check 1: the permutations

def test_packages_01_permutations_equal_the_independent_reference(M):
    rows = B.real_schedule_rows()
    want = B.expected_permutations(rows)
    for name, mutant in B.MUTANTS.items():                       # the reference tells each wrong draw from the right one
        assert mutant(rows) != want, f"the test could not tell '{name}' from the draw"
    got = M.permutations(rows)
    assert set(got) == set(PD.CONDITIONS)
    for cond in PD.CONDITIONS:
        assert len(got[cond]) == PD.ROWS_PER_CONDITION, cond
        assert got[cond] == want[cond], cond


@pytest.mark.parametrize("which", ["rows in another order in the file", "ids shifted past 99"])
def test_packages_01_permutations_follow_the_ids_not_the_file(M, which):
    rows = B.shuffled_file_order(B.real_schedule_rows())
    if which.startswith("ids"):
        rows = B.shifted_ids(rows)
    want = B.expected_permutations(rows)
    assert B.mutant_file_order(rows) != want                     # sorting ascending matters here
    assert B.mutant_string_sort(rows) != want
    got = M.permutations(rows)
    assert {c: [int(x) for x in v] for c, v in got.items()} == want
    assert all(isinstance(x, int) for v in got.values() for x in v)


@pytest.mark.parametrize("name", B.REFUSED_SCHEDULES)
def test_packages_01_permutations_refuse_a_schedule_outside_the_record(M, name):
    with pytest.raises(M.Refused):
        M.permutations(B.variant(name))


# ------------------------------------------------------------------------------------------ check 1: draw.json

@pytest.mark.parametrize("which", ["the real schedule", "rows in another order", "ids shifted past 99",
                                   "crlf line ends", "a second commit"])
def test_packages_01_draw_json_has_exactly_the_recorded_bytes(world, which):
    rows = B.real_schedule_rows()
    if which == "rows in another order":
        set_schedule(world.repo, B.shuffled_file_order(rows))
    elif which == "ids shifted past 99":
        set_schedule(world.repo, B.shifted_ids(B.shuffled_file_order(rows)))
    elif which == "crlf line ends":
        set_schedule(world.repo, rows, newline="\r\n")
    elif which == "a second commit":
        B.commit_all(world.repo, "empty")
    path, sha = draw_ok(world)
    assert Path(path).resolve() == (world.key / PD.DRAW).resolve()
    data = read_draw(world.key)
    assert data == expected_draw_bytes(world.repo)
    assert sha == B.sha256_of(world.key / PD.DRAW)


def test_packages_01_draw_json_fields_and_format(world):
    B.commit_all(world.repo, "second")
    draw_ok(world)
    data = read_draw(world.key)
    text = data.decode("utf-8")
    obj = json.loads(text)
    assert list(obj) == list(PD.DRAW_FIELDS)                     # keys sorted
    assert obj["seed"] == PD.SEED and type(obj["seed"]) is int
    assert obj["schedule_sha256"] == B.sha256_of(world.repo / "protocol" / "schedule.csv")
    assert re.fullmatch(r"[0-9a-f]{40}", obj["commit"]) and obj["commit"] == B.head(world.repo)
    assert obj["python"] == platform.python_version()
    assert list(obj["permutations"]) == list(PD.CONDITIONS)
    rows = B.real_schedule_rows()
    for cond in PD.CONDITIONS:
        ids = sorted(int(r["row"]) for r in rows if r["condition"] == cond)
        assert len(obj["permutations"][cond]) == PD.ROWS_PER_CONDITION
        assert sorted(obj["permutations"][cond]) == ids
    assert text.endswith("}\n") and not text.endswith("\n\n")
    assert text.splitlines()[1].startswith('  "') and not text.splitlines()[1].startswith('   ')
    assert text == json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_packages_01_the_commit_is_the_heads_and_the_permutations_do_not_depend_on_it(world, tmp_path):
    first_path, _ = draw_ok(world)
    first = json.loads(read_draw(world.key))
    B.commit_all(world.repo, "another")
    other = world.tmp / "key_b"
    draw_ok(world, key_root=other)
    second = json.loads(read_draw(other))
    assert first["commit"] != second["commit"] and second["commit"] == B.head(world.repo)
    assert first["permutations"] == second["permutations"] and first["schedule_sha256"] == second["schedule_sha256"]


def test_packages_01_check_committed_returns_the_full_head(world):
    assert world.M.check_committed(world.setup()) == B.head(world.repo)
    B.commit_all(world.repo, "another")
    got = world.M.check_committed(world.setup())
    assert got == B.head(world.repo) and len(got) == 40


# ------------------------------------------------------------------------------------------ check 1: reproducibility

def test_packages_01_two_draws_in_separate_key_roots_are_byte_identical(world, tmp_path):
    _, sha1 = draw_ok(world)
    _, sha2 = draw_ok(world, key_root=world.tmp / "key2")
    done = world.cli(key=world.tmp / "key3")
    assert done.returncode == 0, done.stderr
    clone = world.tmp / "study_clone"
    shutil.copytree(world.repo, clone, symlinks=True)
    _, sha4 = draw_ok(world, key_root=world.tmp / "key4", repo=clone)
    blobs = [read_draw(world.key), read_draw(world.tmp / "key2"), read_draw(world.tmp / "key3"), read_draw(world.tmp / "key4")]
    assert all(b == blobs[0] for b in blobs)
    assert sha1 == sha2 == sha4 == done.stdout.strip() == B.sha256_of(world.key / PD.DRAW)


# ------------------------------------------------------------------------------------------ check 1: terminal output

def test_packages_01_the_command_line_prints_only_the_hash(world):
    done = world.cli()
    assert done.returncode == 0, f"exit {done.returncode}: {done.stderr}"
    data = read_draw(world.key)
    assert done.stdout == B.sha256_of(world.key / PD.DRAW) + "\n"
    assert HASH_LINE.fullmatch(done.stdout)
    assert done.stderr == ""
    for cond in PD.CONDITIONS:                                   # no condition, row or seed on the terminal
        assert cond not in done.stdout
    assert str(PD.SEED) not in done.stdout
    first_perm = json.loads(data)["permutations"]["A"]
    assert not any(str(x) + "," in done.stdout for x in first_perm)


def test_packages_01_main_in_process_prints_only_the_hash_and_returns_0(world, capsys):
    rc = world.M.main(["draw", "--key-root", str(world.key), "--review-root", str(world.review)], setup=world.setup())
    out = capsys.readouterr()
    sha = B.sha256_of(world.key / PD.DRAW) if (world.key / PD.DRAW).is_file() else None
    assert sha is not None, "draw.json was not written"
    assert rc == 0
    assert out.out == sha + "\n" and out.err == ""


def test_packages_01_the_default_roots_are_under_the_home_folder(world):
    done = world.cli(key=None, review=None)
    assert done.returncode == 0, f"exit {done.returncode}: {done.stderr}"
    key = world.home.joinpath(*PD.KEY_ROOT_DEFAULT)
    read_draw(key)
    assert sorted(p.name for p in key.iterdir()) == [PD.DRAW]
    assert done.stdout == B.sha256_of(key / PD.DRAW) + "\n"


# ------------------------------------------------------------------------------------------ check 1: schedule refusals

@pytest.mark.parametrize("name", B.REFUSED_SCHEDULES)
def test_packages_01_draw_refuses_a_schedule_outside_the_record(world, name):
    set_schedule(world.repo, B.variant(name))
    assert_refused_in_process(world)


@pytest.mark.parametrize("name", B.REFUSED_SCHEDULES)
def test_packages_01_the_command_line_refuses_a_schedule_outside_the_record(world, name):
    set_schedule(world.repo, B.variant(name))
    before = B.tree_snapshot(world.tmp)
    assert_cli_refusal(world.cli(), world, before)


def test_packages_01_draw_refuses_a_schedule_that_is_not_utf8(world):
    (world.repo / "protocol" / "schedule.csv").write_bytes(b"row,block,position,condition\n1,1,1,\xff\n")
    B.commit_all(world.repo)
    assert_refused_in_process(world)


# ------------------------------------------------------------------------------------------ check 1: it reads nothing else, I1

def _seed_other_roots(w: World) -> None:
    for root in (w.kept, w.results):
        (root / "20261201-a-1").mkdir(parents=True)
        (root / "20261201-a-1" / "run.json").write_text("{}\n", encoding="utf-8")
    (w.kept / "index.csv").write_text("row,outcome\n1,valid\n", encoding="utf-8")
    (w.results / "table.csv").write_text("a,b\n1,2\n", encoding="utf-8")


def _world_state(w: World) -> dict:
    return {"repo": B.tree_snapshot(w.repo), "kept": B.tree_snapshot(w.kept), "results": B.tree_snapshot(w.results),
            "status": B.git(w.repo, "status", "--porcelain"), "head": B.head(w.repo)}


def _only_the_roots_changed(w: World, before: dict) -> None:
    after = B.tree_snapshot(w.tmp)
    changed = [k for k in after if before.get(k) != after[k]] + [k for k in before if k not in after]
    assert changed, "nothing was written"
    for k in changed:
        assert k.startswith("key/") or k == "key/" or k.startswith("review"), f"{k} changed outside the key root"


@pytest.mark.parametrize("how", ["in process", "command line"])
def test_packages_01_nothing_outside_the_key_root_changes(world, how):
    _seed_other_roots(world)
    state, snap = _world_state(world), B.tree_snapshot(world.tmp)
    if how == "in process":
        draw_ok(world)
    else:
        done = world.cli()
        assert done.returncode == 0, done.stderr
    assert _world_state(world) == state
    _only_the_roots_changed(world, snap)
    assert sorted(p.name for p in world.key.iterdir()) == [PD.DRAW]


@pytest.mark.skipif(os.geteuid() == 0, reason="file modes do not bind the superuser")
@pytest.mark.parametrize("how", ["in process", "command line"])
def test_packages_01_an_unreadable_index_does_not_stop_the_draw(world, how):
    _seed_other_roots(world)
    index, result = world.kept / "index.csv", world.results / "table.csv"
    state = _world_state(world)
    index.chmod(0o000)
    result.chmod(0o000)
    try:
        if how == "in process":
            draw_ok(world)
        else:
            done = world.cli()
            assert done.returncode == 0, done.stderr
        draw_file = world.key / PD.DRAW
        assert draw_file.is_file(), "draw.json was not written"
    finally:
        index.chmod(0o644)
        result.chmod(0o644)
    assert _world_state(world) == state
    assert read_draw(world.key) == expected_draw_bytes(world.repo)


def test_packages_01_the_key_root_and_its_parents_are_created(world):
    deep = world.tmp / "a" / "b" / "c" / "key"
    assert not deep.exists()
    draw_ok(world, key_root=deep)
    read_draw(deep)
    assert sorted(p.name for p in deep.iterdir()) == [PD.DRAW]


def test_packages_01_an_existing_empty_key_root_is_accepted(world):
    world.key.mkdir()
    draw_ok(world)
    read_draw(world.key)


# ------------------------------------------------------------------------------------------ check 7: uncommitted changes

def _modify_analysis(r: Path) -> None:
    append(r / "analysis" / "review_packages.py", "\n# changed\n")


def _stage(r: Path) -> None:
    B.git(r, "add", "-A")


def _staged_new_analysis(r: Path) -> None:
    (r / "analysis" / "staged.py").write_text("x = 1\n", encoding="utf-8")
    _stage(r)


def _staged_schedule(r: Path) -> None:
    swap_schedule_lines(r)
    _stage(r)


def _staged_analysis(r: Path) -> None:
    _modify_analysis(r)
    _stage(r)


def _nested_untracked(r: Path) -> None:
    (r / "analysis" / "sub" / "deep").mkdir(parents=True)
    (r / "analysis" / "sub" / "deep" / "x.txt").write_text("x\n", encoding="utf-8")


def _pycache_and_new_file(r: Path) -> None:
    (r / "analysis" / "__pycache__").mkdir()
    (r / "analysis" / "__pycache__" / "m.cpython-311.pyc").write_bytes(b"\0")
    (r / "analysis" / "real.py").write_text("x = 1\n", encoding="utf-8")


DIRTY = {
    "analysis file modified, unstaged": _modify_analysis,
    "analysis file modified, staged": _staged_analysis,
    "analysis file added, untracked": lambda r: (r / "analysis" / "new.py").write_text("x = 1\n", encoding="utf-8"),
    "analysis file added, staged": _staged_new_analysis,
    "analysis directory untracked, nested": _nested_untracked,
    "a pycache next to a real new file": _pycache_and_new_file,
    "schedule modified, unstaged": swap_schedule_lines,
    "schedule modified, staged": _staged_schedule,
}


@pytest.mark.parametrize("name", list(DIRTY))
def test_packages_07_draw_refuses_an_uncommitted_change(world, name):
    DIRTY[name](world.repo)
    assert_refused_in_process(world)


@pytest.mark.parametrize("name", list(DIRTY))
def test_packages_07_the_command_line_refuses_an_uncommitted_change(world, name):
    DIRTY[name](world.repo)
    before = B.tree_snapshot(world.tmp)
    assert_cli_refusal(world.cli(), world, before)


def _pycache(r: Path) -> None:
    (r / "analysis" / "__pycache__").mkdir()
    (r / "analysis" / "__pycache__" / "review_packages.cpython-311.pyc").write_bytes(b"\0")


def _nested_pycache(r: Path) -> None:
    (r / "analysis" / "tests" / "__pycache__").mkdir(parents=True)
    (r / "analysis" / "tests" / "__pycache__" / "t.cpython-311.pyc").write_bytes(b"\0")


def _outside(r: Path) -> None:
    (r / "README.md").write_text("x\n", encoding="utf-8")
    (r / "protocol" / "notes.txt").write_text("x\n", encoding="utf-8")
    append(r / "docs" / "readme.md", "changed\n")
    _stage(r)
    append(r / "docs" / "readme.md", "again\n")


ALLOWED = {"an untracked __pycache__ under analysis/": _pycache,
           "a nested untracked __pycache__": _nested_pycache,
           "changes outside analysis/ and the schedule": _outside}


@pytest.mark.parametrize("name", list(ALLOWED))
def test_packages_07_draw_accepts_a_change_that_is_not_under_the_committed_paths(world, name):
    ALLOWED[name](world.repo)
    draw_ok(world)
    assert read_draw(world.key) == expected_draw_bytes(world.repo)


def test_packages_07_draw_refuses_a_repository_with_no_commit(world, tmp_path):
    fresh = B.make_repo(world.tmp / "nocommit", commit=False)
    assert_refused_in_process(world, world.setup(repo=fresh))


def test_packages_07_the_command_line_refuses_a_repository_with_no_commit(world):
    fresh = B.make_repo(world.tmp / "nocommit", commit=False)
    before = B.tree_snapshot(world.tmp)
    assert_cli_refusal(world.cli(repo=fresh), world, before)


def test_packages_07_draw_refuses_a_folder_that_is_not_a_repository(world):
    shutil.rmtree(world.repo / ".git")
    if B.subprocess.run(["git", "-C", str(world.repo), "rev-parse", "--git-dir"], capture_output=True).returncode == 0:
        pytest.skip("the temporary folder lies inside another repository")
    assert_refused_in_process(world)


# ------------------------------------------------------------------------------------------ check 7: an output that exists

def test_packages_07_draw_refuses_an_existing_draw_json(world):
    world.key.mkdir()
    (world.key / PD.DRAW).write_bytes(b"{}\n")
    assert_refused_in_process(world)
    assert (world.key / PD.DRAW).read_bytes() == b"{}\n"


def test_packages_07_the_command_line_refuses_an_existing_draw_json(world):
    world.key.mkdir()
    (world.key / PD.DRAW).write_bytes(b"{}\n")
    before = B.tree_snapshot(world.tmp)
    assert_cli_refusal(world.cli(), world, before)


def test_packages_07_a_second_draw_into_the_same_key_root_is_refused(world):
    draw_ok(world)
    first = read_draw(world.key)
    assert_refused_in_process(world)
    assert read_draw(world.key) == first
    before = B.tree_snapshot(world.tmp)
    assert_cli_refusal(world.cli(), world, before)


@pytest.mark.parametrize("case", ["an existing draw.json", "an uncommitted change", "a root inside the repository"])
def test_packages_07_main_in_process_refuses_with_exit_2_and_a_message_on_stderr(world, capsys, case):
    if case == "an existing draw.json":
        world.key.mkdir()
        (world.key / PD.DRAW).write_bytes(b"{}\n")
    elif case == "an uncommitted change":
        _modify_analysis(world.repo)
    else:
        world.key = world.repo / "keys"
    before = B.tree_snapshot(world.tmp)
    rc = world.M.main(["draw", "--key-root", str(world.key), "--review-root", str(world.review)], setup=world.setup())
    out = capsys.readouterr()
    assert rc == 2
    assert out.out == "" and out.err.strip()
    assert B.tree_snapshot(world.tmp) == before


# ------------------------------------------------------------------------------------------ check 7: the roots (R1)

def _mk(*paths: Path) -> None:
    for p in paths:
        p.mkdir(parents=True, exist_ok=True)


def _link(link: Path, target: Path) -> Path:
    link.symlink_to(target, target_is_directory=True)
    return link


def _roots_key_in_repo(w): return {"key_root": w.repo / "keys"}
def _roots_key_is_repo(w): return {"key_root": w.repo}
def _roots_review_in_repo(w): return {"review_root": w.repo / "rev" / "deep"}
def _roots_review_is_repo(w): return {"review_root": w.repo}


def _roots_key_in_kept(w):
    _mk(w.kept)
    return {"key_root": w.kept / "k"}


def _roots_key_in_missing_kept(w):
    assert not w.kept.exists()
    return {"key_root": w.kept / "a" / "b"}


def _roots_key_is_kept(w):
    _mk(w.kept)
    return {"key_root": w.kept}


def _roots_review_in_kept(w):
    _mk(w.kept)
    return {"review_root": w.kept / "r"}


def _roots_review_is_kept(w):
    _mk(w.kept)
    return {"review_root": w.kept}


def _roots_key_in_results(w):
    _mk(w.results)
    return {"key_root": w.results / "k"}


def _roots_key_is_results(w):
    _mk(w.results)
    return {"key_root": w.results}


def _roots_review_in_results(w):
    _mk(w.results)
    return {"review_root": w.results / "r"}


def _roots_review_is_results(w):
    _mk(w.results)
    return {"review_root": w.results}


def _roots_key_in_review(w): return {"review_root": w.tmp / "rv", "key_root": w.tmp / "rv" / "k"}
def _roots_review_in_key(w): return {"key_root": w.tmp / "kk", "review_root": w.tmp / "kk" / "r"}
def _roots_key_is_review(w): return {"key_root": w.tmp / "same", "review_root": w.tmp / "same"}


def _roots_dotdot(w):
    _mk(w.tmp / "x", w.kept)
    return {"key_root": Path(os.path.join(str(w.tmp / "x"), "..", *w.kept.relative_to(w.tmp).parts, "in"))}


def _roots_link_to_repo(w): return {"key_root": _link(w.tmp / "lk", w.repo)}


def _roots_link_to_repo_subdir(w):
    _mk(w.repo / "sub")
    return {"key_root": _link(w.tmp / "lk", w.repo / "sub")}


def _roots_new_child_of_link_to_kept(w):
    _mk(w.kept)
    return {"key_root": _link(w.tmp / "lk", w.kept) / "new"}


def _roots_review_link_to_results_subdir(w):
    _mk(w.results / "sub")
    return {"review_root": _link(w.tmp / "lk", w.results / "sub")}


def _roots_review_link_into_key(w):
    _mk(w.tmp / "kk" / "inner")
    return {"key_root": w.tmp / "kk", "review_root": _link(w.tmp / "rl", w.tmp / "kk" / "inner")}


def _roots_key_link_into_review(w):
    _mk(w.tmp / "rr" / "inner")
    return {"review_root": w.tmp / "rr", "key_root": _link(w.tmp / "kl", w.tmp / "rr" / "inner")}


def _roots_kept_is_a_link(w):
    _mk(w.tmp / "real_kept")
    return {"kept_root": _link(w.tmp / "kept_link", w.tmp / "real_kept"), "key_root": w.tmp / "real_kept" / "k"}


def _roots_repo_is_a_link(w):
    return {"repo": _link(w.tmp / "repo_link", w.repo), "key_root": w.repo / "k"}


def _roots_results_is_a_link(w):
    _mk(w.tmp / "real_results")
    return {"results_root": _link(w.tmp / "results_link", w.tmp / "real_results"),
            "review_root": w.tmp / "real_results" / "r"}


ROOTS = {f.__name__[len("_roots_"):].replace("_", " "): f for f in (
    _roots_key_in_repo, _roots_key_is_repo, _roots_review_in_repo, _roots_review_is_repo, _roots_key_in_kept,
    _roots_key_in_missing_kept, _roots_key_is_kept, _roots_review_in_kept, _roots_review_is_kept, _roots_key_in_results,
    _roots_key_is_results, _roots_review_in_results, _roots_review_is_results, _roots_key_in_review, _roots_review_in_key,
    _roots_key_is_review, _roots_dotdot, _roots_link_to_repo, _roots_link_to_repo_subdir,
    _roots_new_child_of_link_to_kept, _roots_review_link_to_results_subdir, _roots_review_link_into_key,
    _roots_key_link_into_review, _roots_kept_is_a_link, _roots_repo_is_a_link, _roots_results_is_a_link)}
IN_PROCESS_ONLY = {"kept is a link", "repo is a link", "results is a link"}


@pytest.mark.parametrize("name", list(ROOTS))
def test_packages_07_draw_refuses_a_root_out_of_place(world, name):
    over = ROOTS[name](world)
    assert_refused_in_process(world, world.setup(**over))


@pytest.mark.parametrize("name", [n for n in ROOTS if n not in IN_PROCESS_ONLY])
def test_packages_07_the_command_line_refuses_a_root_out_of_place(world, name):
    over = ROOTS[name](world)
    before = B.tree_snapshot(world.tmp)
    done = world.cli(key=over.get("key_root", world.key), review=over.get("review_root", world.review))
    assert_cli_refusal(done, world, before)


def test_packages_07_the_default_roots_of_the_kept_and_results_folders_are_checked(world):
    _mk(world.kept, world.results)
    for over in ({"key_root": world.kept / "k"}, {"review_root": world.results / "r"}):
        before = B.tree_snapshot(world.tmp)
        done = world.cli(key=over.get("key_root", world.key), review=over.get("review_root", world.review))
        assert_cli_refusal(done, world, before)


def test_packages_07_check_roots_refuses_directly(world):
    with pytest.raises(world.M.Refused):
        world.M.check_roots(world.setup(key_root=world.repo / "keys"))


@pytest.mark.parametrize("name", ["lookalike names of the kept and results roots", "lookalike names of the repository",
                                  "lookalike names of the two roots"])
def test_packages_07_draw_accepts_roots_that_only_share_a_prefix(world, name):
    if name.startswith("lookalike names of the kept"):
        _mk(world.kept, world.results)
        key, review = world.kept.parent / (world.kept.name + "-key"), world.results.parent / (world.results.name + "-rev")
    elif name.endswith("repository"):
        key, review = world.tmp / "study-key", world.tmp / "study-review"
    else:
        key, review = world.tmp / "k", world.tmp / "k2"
    draw_ok(world, key_root=key, review_root=review)
    assert read_draw(key) == expected_draw_bytes(world.repo)


def test_packages_07_draw_accepts_roots_that_do_not_exist_yet_and_creates_the_key_root(world):
    key = world.tmp / "not" / "yet" / "key"
    review = world.tmp / "not" / "yet" / "review"
    assert not key.exists() and not review.exists()
    draw_ok(world, key_root=key, review_root=review)
    read_draw(key)


def test_packages_07_the_command_line_accepts_roots_that_do_not_exist_yet(world):
    key = world.tmp / "not" / "yet" / "key"
    done = world.cli(key=key, review=world.tmp / "not" / "yet" / "review")
    assert done.returncode == 0, done.stderr
    assert done.stdout == B.sha256_of(read_draw_path(key)) + "\n"


def read_draw_path(root: Path) -> Path:
    read_draw(root)
    return Path(root) / PD.DRAW
