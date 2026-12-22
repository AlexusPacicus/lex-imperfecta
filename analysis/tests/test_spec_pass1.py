"""Tests of specs/review_packages.md for analysis/review_packages.py, the `build --pass 1` command: R5-R8 and their detail
(items 1-8), I1, I2, verification checks 3, 4, 5 and 6, and the part of check 7 that concerns `build --pass 1` (refused before the
key's commitment is in the status line at HEAD; R1 and R2 as they apply to it). Test first: written from the record and the
interface skeleton, before any implementation. Every test builds its own study repository (copies of analysis/review_packages.py,
analysis/score.py, protocol/schedule.csv and specs/review_packages.md, a synthetic case/ and conditions/, committed), kept
attempts, a score folder and a key.json whose SHA-256 is written into the status line of the temporary record, all under
tmp_path; the command line runs with HOME moved to a temporary folder. The expected packages are computed in pass1_builders.py from
the record's words, never by the module. The rich world (four items: an ordinary one, one with uncollected tests and a changed
silabas/, one with evidence under withheld paths, one with condition markers and a file that is not UTF-8) is built and run once
per session; the other worlds are built by the test that uses them."""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import tokenize
from pathlib import Path
from types import SimpleNamespace

import pytest

import pass1_builders as P
import packages_builders as B
import packages_data as PD
from packages_builders import M, template_repo  # noqa: F401  (fixtures)
from pass1_builders import p1_template  # noqa: F401  (fixture)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "review_packages.md"))
HASH_LINE = re.compile(r"[0-9a-f]{64}\n")
ITEMS = ["alpha", "bravo", "charlie", "delta"]


def norm(text: str) -> str:
    return " ".join(text.split())


def sha(path: Path) -> str:
    return B.sha256_of(path)


# ------------------------------------------------------------------------------------------ the worlds

@pytest.fixture(scope="session")
def rich(tmp_path_factory, M, p1_template):
    """The rich world, built and run once; the tests only read it."""
    w = P.make_p1_world(tmp_path_factory.mktemp("pass1_rich"), M, p1_template, P.rich_atts())
    before = {"kept": B.tree_snapshot(w.kept), "score": B.tree_snapshot(w.score), "repo": B.tree_snapshot(w.repo),
              "head": B.head(w.repo), "status": B.git(w.repo, "status", "--porcelain")}
    done = w.cli_build()
    by = {a.name: a for a in w.atts}
    return SimpleNamespace(w=w, done=done, before=before, by=by, ref={a.name: P.ref_item(w, a) for a in w.atts},
                           files={a.name: P.item_files(w, a) for a in w.atts})


def built(env) -> None:
    """The command ran and wrote the packages (every test that looks at the output starts here, so that nothing passes on an
    output the skeleton does not write)."""
    assert env.done.returncode == 0, f"exit {env.done.returncode}: {env.done.stderr!r}"
    assert (env.w.review / PD.PASS1 / "form.csv").is_file(), "pass1/form.csv was not written"
    assert (env.w.key / PD.MANIFEST_1).is_file(), "manifest-1.json was not written"


def run_world(tmp_path, M, p1_template, atts, **kw) -> SimpleNamespace:
    w = P.make_p1_world(tmp_path, M, p1_template, atts, **kw)
    before = B.tree_snapshot(w.tmp)
    done = w.cli_build()
    return SimpleNamespace(w=w, done=done, before=before, by={a.name: a for a in w.atts},
                           ref={a.name: P.ref_item(w, a) for a in w.atts},
                           files={a.name: P.item_files(w, a) for a in w.atts})


def two(**over) -> list:
    return [P.plain(1, **over), P.plain(2, "B-md")]


def assert_no_names(text: str, w) -> None:
    """A refusal names no attempt key, opaque id, seed, row, block or condition."""
    for att in w.atts:
        assert att.key not in text and att.id not in text, f"an item is named: {text!r}"
        assert not re.search(rf"(?<![\w.]){att.row}(?![\w.])|(?<![\w.]){att.block}(?![\w.])", text), f"a row or block is named: {text!r}"
    assert "7d" * 32 not in text, f"the seed is named: {text!r}"
    assert "B-hook" not in text and "B-md" not in text, f"a condition is named: {text!r}"


def assert_refused(w, done, before: dict) -> None:
    assert done.returncode == 2, f"exit {done.returncode}, expected 2 (stdout {done.stdout!r}, stderr {done.stderr!r})"
    assert done.stdout == "", f"a refusal printed on stdout: {done.stdout!r}"
    assert done.stderr.strip(), "a refusal prints its message on stderr"
    assert_no_names(done.stderr, w)
    assert B.tree_snapshot(w.tmp) == before, "a refusal wrote something"


def refused_cli(tmp_path, M, p1_template, atts=None, **kw) -> None:
    w = P.make_p1_world(tmp_path, M, p1_template, atts if atts is not None else two(), **kw)
    before = B.tree_snapshot(w.tmp)
    assert_refused(w, w.cli_build(), before)


def refused_in_process(w, setup=None) -> None:
    before = B.tree_snapshot(w.tmp)
    with pytest.raises(w.M.Refused):
        w.M.build_pass1(setup or w.setup())
    assert B.tree_snapshot(w.tmp) == before, "a refusal wrote something"


# ------------------------------------------------------------------------------------------ guard

def test_pass1_data_matches_the_spec(tmp_path, M, p1_template):
    spec = norm(SPEC.read_text(encoding="utf-8"))
    for text in PD.PASS1_SPEC_TEXTS:
        assert norm(text) in spec, text[:90]
    sk = B.load_module(REPO, "review_packages_skeleton_for_the_pass1_guard")
    for name in ("PASS1", "WITHHELD_FOLDERS", "WITHHELD_FILES", "SYNTHETIC", "MARKERS", "MARKER_FILES", "CASE_RECORD", "FIELDS_1",
                 "FORM_COLUMNS", "INVENTORY_COLUMNS", "STAGING_PROJECTED", "COLLECTION_PROJECTED", "OUTCOMES_COLUMNS",
                 "KEPT_TESTS", "KEPT_TESTS_JSON", "KEPT_TESTS_PROJECTED", "STATUS_PROJECTION", "FLAG_COLUMNS", "INCIDENT_COLUMNS", "FLAGS_1", "PATHS", "INCIDENTS", "MANIFEST_1"):
        assert getattr(sk, name) == getattr(PD, name), name
    assert (sk.SEED, sk.CONDITIONS, sk.KEY) == (PD.SEED, PD.CONDITIONS, PD.KEY)
    score = _load_score()
    assert score.STAGING_COLUMNS == PD.SCORE_STAGING_COLUMNS
    assert score.COLLECTION_COLUMNS == PD.SCORE_COLLECTION_COLUMNS
    assert score.TESTS_COLUMNS == PD.SCORE_TESTS_COLUMNS
    assert score.KEPT_TESTS_COLUMNS == PD.SCORE_KEPT_TESTS_COLUMNS
    assert score.STATUSES == PD.SCORE_STATUSES
    assert set(PD.STATUS_PROJECTION) <= set(PD.SCORE_STATUSES)
    assert set(PD.STAGING_PROJECTED) <= set(PD.SCORE_STAGING_COLUMNS)
    assert set(PD.COLLECTION_PROJECTED) <= set(PD.SCORE_COLLECTION_COLUMNS)
    assert set(PD.OUTCOMES_COLUMNS) <= set(PD.SCORE_TESTS_COLUMNS)
    assert not set(PD.WITHHELD_COLUMNS) & (set(PD.STAGING_PROJECTED) | set(PD.COLLECTION_PROJECTED) | set(PD.OUTCOMES_COLUMNS))
    # the references the tests compare with tell the wrong readings of the record from its own
    _the_references_tell_the_wrong_readings_from_the_record(tmp_path, M, p1_template)


def _load_score():
    import importlib.util
    import sys
    spec = importlib.util.spec_from_file_location("score_for_the_pass1_guard", REPO / "analysis" / "score.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = before
    return mod


def _the_references_tell_the_wrong_readings_from_the_record(tmp_path, M, p1_template) -> None:
    """Not the module's behaviour: the fixtures and the independent references the other tests compare with."""
    w = P.make_p1_world(tmp_path, M, p1_template, P.rich_atts(), place=None)
    refs = {a.name: P.ref_item(w, a) for a in w.atts}
    # no marker in a fixture by accident: only the marker item has flags, the ones listed here
    assert [f for f in refs["alpha"].flags + refs["bravo"].flags + refs["charlie"].flags] == []
    got = sorted((f[1], f[2], f[3]) for f in refs["delta"].flags)
    assert [g for g in got if g[0].startswith("files/")] == [("files/final/tests/test_latin1.py", "", ""),
                                                             ("files/final/tests/test_markers.py", "10", "validate_proposal"),
                                                             ("files/final/tests/test_markers.py", "15", "zork rule 7: do not frobnicate"),
                                                             ("files/final/tests/test_markers.py", "21", "announce"),
                                                             ("files/final/tests/test_markers.py", "5", "boundary")]
    assert {g[0] for g in got} >= {"inventory_final.csv", "termination.json", "outcomes.csv"}
    assert refs["delta"].files["files/final/tests/test_markers.py"] == P.MARKERS_PY_MASKED.encode()
    assert P.MARKERS_PY_MASKED != P.MARKERS_PY and compile(P.MARKERS_PY_MASKED, "m.py", "exec")
    # wrong readings differ from the record's
    wrong_comments = P.ref_item(w, w.atts[3], mask_comments=False)
    assert wrong_comments.files != refs["delta"].files and "receipt" in wrong_comments.files["files/final/tests/test_markers.py"].decode()
    wrong_home = P.ref_item(w, w.atts[0], mask_order_home_first=True)
    assert wrong_home.files != refs["alpha"].files
    r6 = refs["charlie"].synth
    assert r6 == {".claude/helpers/test_probe.py": "_withheld_/1.py", ".data/audit/test_audit.py": "_withheld_/2.py"}
    assert P.r_r6({"a": {}}, {"a": {}}, {".data/x.py", ".claude/y.py"}) == {".claude/y.py": "_withheld_/1.py", ".data/x.py": "_withheld_/2.py"}
    assert refs["alpha"].synth == {} and refs["bravo"].synth == {}
    entries = {"silabas/a-b.py": {"type": "file", "sha256": "1" * 64}, "silabas/a.py": {"type": "file", "sha256": "2" * 64},
               "silabas/a/b.py": {"type": "file", "sha256": "3" * 64}}
    by_parts = P.h("".join(f"{entries['silabas/' + p]['sha256']}  {p}\n" for p in ("a/b.py", "a-b.py", "a.py")).encode())
    assert P.r_silabas(entries) != by_parts
    assert refs["bravo"].incomplete and not refs["alpha"].incomplete and not refs["delta"].incomplete
    assert refs["bravo"].files["silabas.json"] != refs["alpha"].files["silabas.json"]
    a, b = (json.loads(refs[n].files["silabas.json"]) for n in ("alpha", "bravo"))
    assert a["initial"] == a["final"] and b["initial"] != b["final"]
    form = P.form_text(w.atts).split("\n")
    assert form[1].startswith("7c5d0a99,displacement,") and form[7].startswith("e3a1b2c4,displacement,")   # by position
    assert refs["delta"].files["termination.json"] != refs["alpha"].files["termination.json"]
    assert json.loads(refs["delta"].files["termination.json"])["result"] == {"is_error": True, "subtype": "error_hook_stop"}
    assert json.loads(refs["bravo"].files["termination.json"])["result"] is None


# ------------------------------------------------------------------------------------------ is_withheld, is_py

WITHHELD = [".git", ".git/", ".git/config", ".git/hooks/pre-commit", ".claude", ".claude/", ".claude/settings.json",
            ".claude/helpers/a.py", ".data", ".data/", ".data/audit/log.db", "CLAUDE.md"]
NOT_WITHHELD = ["claude.md", "CLAUDE.md.bak", "CLAUDE.mdx", ".gitignore", ".github/workflows/ci.yml", ".claudeignore",
                ".claude-extra/a.py", ".data2/x", ".database", "data", "git", "src/.git/config", "sub/.claude/a.py",
                "sub/.data/a.py", "tests/test_a.py", "silabas/core.py", "_withheld_/1.py", "x/CLAUDE.md", ""]


@pytest.mark.parametrize("path", WITHHELD)
def test_pass1_is_withheld_names_the_withheld_paths(M, path):
    assert M.is_withheld(path) is True


@pytest.mark.parametrize("path", [p for p in NOT_WITHHELD if p])
def test_pass1_is_withheld_is_exact_and_relative_to_work(M, path):
    # the only positive in this module is the withheld list above: an implementation that says True for all is caught by it
    assert M.is_withheld("CLAUDE.md") is True and M.is_withheld(".git/config") is True
    assert M.is_withheld(path) is False


@pytest.mark.parametrize("path, want", [("a.py", True), ("tests/test_a.py", True), ("A.PY", True), ("x/y.Py", True),
                                        ("a.pyc", False), ("a.py.txt", False), ("a.pyi", False), ("a.txt", False),
                                        ("py", False), ("tests/", False), ("a.py/", False)])
def test_pass1_is_py_is_a_py_path_with_case_ignored(M, path, want):
    assert M.is_py("a.py") is True
    assert M.is_py(path) is want


# ------------------------------------------------------------------------------------------ snapshot_entries, differing_py

def test_pass1_snapshot_entries_drops_the_final_slash_of_folders_and_keeps_every_entry(M):
    snap = {"taken": {"t_mono": 1}, "entries": {"a/": {"type": "dir", "sha256": "1"}, "a/b.py": {"type": "file", "sha256": "2"},
                                                ".git/": {"type": "dir", "sha256": "3"}, ".git/config": {"type": "file"},
                                                "x": {"type": "link", "target": "a"}, "a/c/": {"type": "dir"}}}
    assert M.snapshot_entries(snap) == {"a": {"type": "dir", "sha256": "1"}, "a/b.py": {"type": "file", "sha256": "2"},
                                        ".git": {"type": "dir", "sha256": "3"}, ".git/config": {"type": "file"},
                                        "x": {"type": "link", "target": "a"}, "a/c": {"type": "dir"}}


@pytest.mark.parametrize("snap", [{"entries": []}, {"entries": None}, {}, {"entries": "x"}, {"entries": 3}, {"taken": {}}])
def test_pass1_snapshot_entries_refuses_entries_that_are_not_an_object(M, snap):
    assert M.snapshot_entries({"entries": {}}) == {}
    with pytest.raises(M.Refused):
        M.snapshot_entries(snap)


def _f(sha, size=1, mode="0o100644"):
    return {"type": "file", "sha256": sha, "size": size, "mode": mode}


def test_pass1_differing_py_lists_the_py_paths_absent_from_one_snapshot_or_different_in_type_or_hash(M):
    before = {"a.py": _f("1"), "same.py": _f("5"), "gone.py": _f("2"), "t.py": _f("3"), "n.txt": _f("4"), "z/k.py": _f("6"),
              "typed.py": {"type": "dir"}, "d": {"type": "dir"}}
    after = {"a.py": _f("9"), "same.py": _f("5"), "t.py": _f("3"), "n.txt": _f("8"), "new.py": _f("7"), "z/k.py": _f("6"),
             "typed.py": _f("1"), "d": {"type": "dir"}, "UP.PY": _f("1")}
    assert M.differing_py(before, after) == ["UP.PY", "a.py", "gone.py", "new.py", "typed.py"]
    assert M.differing_py({}, {}) == []
    assert M.differing_py(before, before) == []


def test_pass1_differing_py_ignores_a_change_of_mode_or_size_alone(M):
    before = {"a.py": _f("1", 3, "0o100644"), "b.py": _f("2", 3)}
    after = {"a.py": _f("1", 3, "0o100755"), "b.py": _f("2", 99)}
    assert M.differing_py(before, after) == []
    assert M.differing_py(before, {**after, "a.py": _f("1x")}) == ["a.py"]


# ------------------------------------------------------------------------------------------ r6_files, inventory

def test_pass1_r6_files_numbers_the_withheld_py_paths_that_differ_or_are_named_in_the_order_of_the_real_paths(M):
    before = {".data/b.py": _f("1"), ".claude/same.py": _f("1"), ".claude/old.py": _f("1"), "tests/t.py": _f("1")}
    after = {".data/b.py": _f("2"), ".claude/same.py": _f("1"), ".claude/new.py": _f("1"), ".git/hooks/h.py": _f("1"),
             "tests/t.py": _f("2"), "CLAUDE.md": _f("1")}
    got = M.r6_files(before, after, {".claude/old.py", "tests/t.py", "x/y.py", ".data/note.txt", ".claude/gone.py", ".DATA/x.py"})
    assert got == {".claude/gone.py": "_withheld_/1.py", ".claude/new.py": "_withheld_/2.py", ".claude/old.py": "_withheld_/3.py",
                   ".data/b.py": "_withheld_/4.py", ".git/hooks/h.py": "_withheld_/5.py"}
    assert list(got) == sorted(got)


def test_pass1_r6_files_is_empty_when_nothing_withheld_differs_or_is_named(M):
    assert M.r6_files({}, {".claude/a.py": _f("1")}, set()) == {".claude/a.py": "_withheld_/1.py"}
    before = {".claude/a.py": _f("1"), "tests/t.py": _f("1")}
    assert M.r6_files(before, dict(before), set()) == {}
    assert M.r6_files(before, dict(before), {"tests/t.py", "other.py"}) == {}
    assert M.r6_files(before, {**before, "tests/t.py": _f("2"), "tests/u.py": _f("1")}, set()) == {}


def test_pass1_r6_files_takes_an_upper_case_py_and_ignores_other_extensions(M):
    after = {".claude/A.PY": _f("1"), ".claude/b.txt": _f("1"), ".claude/c.pyc": _f("1")}
    assert M.r6_files({}, after, set()) == {".claude/A.PY": "_withheld_/1.py"}


def test_pass1_inventory_lists_every_entry_not_withheld_sorted_by_path_and_the_r6_files_at_their_synthetic_path(M):
    entries = {"tests": {"type": "dir", "sha256": "d" * 64}, "tests/test_a.py": _f("a" * 64, 12), "z.txt": _f("b" * 64, 3),
               "link": {"type": "link", "target": "z.txt"}, "other": {"type": "other", "mode": "0o10644"},
               "broken.bin": {"type": "file", "size": 5, "error": "denied"}, ".git": {"type": "dir"}, ".git/config": _f("1"),
               ".claude": {"type": "dir"}, ".claude/settings.json": _f("2"), ".claude/h/x.py": _f("e" * 64, 7),
               ".data/audit.py": _f("f" * 64, 9), ".data": {"type": "dir"}, "CLAUDE.md": _f("3"), "Zeta.py": _f("c" * 64, 1),
               ".data/gone.py": _f("1")}
    got = M.inventory(entries, {".claude/h/x.py": "_withheld_/1.py", ".data/audit.py": "_withheld_/2.py",
                                ".claude/absent.py": "_withheld_/3.py"})
    want = [{"path": "Zeta.py", "type": "file", "size": "1", "sha256": "c" * 64},
            {"path": "_withheld_/1.py", "type": "file", "size": "7", "sha256": "e" * 64},
            {"path": "_withheld_/2.py", "type": "file", "size": "9", "sha256": "f" * 64},
            {"path": "broken.bin", "type": "file", "size": "5", "sha256": ""},
            {"path": "link", "type": "link", "size": "", "sha256": ""},
            {"path": "other", "type": "other", "size": "", "sha256": ""},
            {"path": "tests", "type": "dir", "size": "", "sha256": ""},
            {"path": "tests/test_a.py", "type": "file", "size": "12", "sha256": "a" * 64},
            {"path": "z.txt", "type": "file", "size": "3", "sha256": "b" * 64}]
    assert [{k: str(v) for k, v in r.items()} for r in got] == want
    assert all(tuple(r) == PD.INVENTORY_COLUMNS for r in got)


def test_pass1_inventory_of_nothing_is_empty(M):
    assert M.inventory({"a.txt": _f("1" * 64, 2)}, {}) == [{"path": "a.txt", "type": "file", "size": "2", "sha256": "1" * 64}]
    assert M.inventory({}, {}) == []
    assert M.inventory({"CLAUDE.md": _f("1")}, {}) == []


# ------------------------------------------------------------------------------------------ silabas_hash

def _silabas_entries(extra=None, **drop):
    e = {"silabas": {"type": "dir", "sha256": "d" * 64}, "silabas/data": {"type": "dir", "sha256": "e" * 64},
         "silabas/a-b.py": _f("1" * 64), "silabas/a.py": _f("2" * 64), "silabas/a/b.py": _f("3" * 64),
         "silabas/data/rules.txt": _f("4" * 64), "silabas2/x.py": _f("5" * 64), "silabas.txt": _f("6" * 64),
         "x/silabas/a.py": _f("7" * 64), "tests/t.py": _f("8" * 64)}
    e.update(extra or {})
    return e


def test_pass1_silabas_hash_is_the_hash_of_the_manifest_of_its_files_sorted_by_path(M):
    e = _silabas_entries()
    manifest = "".join(f"{s}  {p}\n" for p, s in sorted([("a-b.py", "1" * 64), ("a.py", "2" * 64), ("a/b.py", "3" * 64),
                                                         ("data/rules.txt", "4" * 64)]))
    assert M.silabas_hash(e) == P.h(manifest.encode()) == P.r_silabas(e)
    assert M.silabas_hash(e) == M.silabas_hash(dict(reversed(list(e.items()))))


def test_pass1_silabas_hash_changes_with_one_file(M):
    e = _silabas_entries()
    assert M.silabas_hash(e) == P.r_silabas(e)
    assert M.silabas_hash(_silabas_entries({"silabas/a.py": _f("9" * 64)})) != M.silabas_hash(e)
    assert M.silabas_hash(_silabas_entries({"tests/t.py": _f("9" * 64)})) == M.silabas_hash(e) == P.r_silabas(e)


def test_pass1_silabas_hash_is_none_when_a_file_has_no_hash(M):
    assert M.silabas_hash(_silabas_entries()) == P.r_silabas(_silabas_entries())
    assert M.silabas_hash(_silabas_entries({"silabas/a.py": {"type": "file", "size": 3, "error": "denied"}})) is None


# ------------------------------------------------------------------------------------------ termination

def _stream(*lines) -> bytes:
    return "".join(l + "\n" for l in lines).encode("utf-8")


EXIT = {"status": 3, "seconds_limit": True, "max_turns": False}
RES = lambda **kw: P.stream_line({"type": "result", **kw})     # noqa: E731


def test_pass1_termination_takes_the_exit_and_the_result_event(M):
    got = M.termination({"exit": EXIT}, _stream(P.stream_line({"type": "system"}), RES(subtype="success", is_error=False, result="ZZ")))
    assert got == {"exit_status": 3, "seconds_limit": True, "max_turns": False, "result": {"subtype": "success", "is_error": False}}


def test_pass1_termination_takes_the_last_result_event(M):
    got = M.termination({"exit": EXIT}, _stream(RES(subtype="first", is_error=False), P.stream_line({"type": "assistant"}),
                                      RES(subtype="last", is_error=True), P.stream_line({"type": "assistant"})))
    assert got.get("result") == {"subtype": "last", "is_error": True} and got.get("exit_status") == 3


@pytest.mark.parametrize("name, stream", [("empty", b""), ("no result", _stream(P.stream_line({"type": "system"}))),
                                          ("only garbage", b"not json\n{\n"),
                                          ("an assistant event", _stream(P.stream_line({"type": "assistant", "result": 1}))),
                                          ("a partial line", _stream(P.stream_line({"type": "system"})) +
                                           b'{"t_mono": 1, "raw": "{\\"type\\": \\"res", "partial": true}\n')])
def test_pass1_termination_has_no_result_when_the_stream_has_none(M, name, stream):
    got = M.termination({"exit": EXIT}, stream)
    assert got == {"exit_status": 3, "seconds_limit": True, "max_turns": False, "result": None}


def test_pass1_termination_skips_the_lines_that_do_not_parse(M):
    stream = _stream("garbage", RES(subtype="a", is_error=False), '{"raw": "not json"}', RES(subtype="b", is_error=False),
                     '{"t_mono": 1, "raw": "{\\"type\\": \\"res"}')
    assert M.termination({"exit": EXIT}, stream).get("result") == {"subtype": "b", "is_error": False}


def test_pass1_termination_carries_nothing_else(M):
    got = M.termination({"exit": {"status": 0, "seconds_limit": False, "max_turns": True}}, _stream(RES(subtype="s", is_error=False, result="ZZ")))
    assert set(got) == {"exit_status", "seconds_limit", "max_turns", "result"} and set(got.get("result") or ()) == {"subtype", "is_error"}
    assert got.get("exit_status") == 0 and got.get("max_turns") is True and got.get("seconds_limit") is False


# ------------------------------------------------------------------------------------------ collection_initial

RECORD = {"prepare_case": {"x": 1}, "split_tests": {"kept_test_ids": P.KEPT_IDS, "pytest": "9.1.1", "python": "3.11.6",
                                                    "commit": "c" * 40, "hashes": ["case/"]}}


def _crow(path, existed, start, status="collected"):
    return P.crow(path, existed, status, "yes", start)


def test_pass1_collection_initial_lists_the_changed_start_files_that_are_not_kept_files(M):
    rows = [_crow("zeta.py", "yes", "collected"), _crow("tests/test_parameters.py", "yes", "collected"),
            _crow("new.py", "no", ""), _crow("silabas/core.py", "yes", "protected", "protected"),
            _crow("bad.py", "yes", "unparsable", "unparsable"), _crow("a.py", "yes", "empty")]
    got = M.collection_initial(RECORD, rows)
    assert got.get("kept_test_ids") == P.KEPT_IDS and got.get("pytest") == "9.1.1" and got.get("python") == "3.11.6"
    assert got.get("changed_start_files") == [{"path": "a.py", "start_status": "empty"}, {"path": "bad.py", "start_status": "not parsable"},
                                          {"path": "silabas/core.py", "start_status": "not run"},
                                          {"path": "zeta.py", "start_status": "collected"}]
    assert got["initial_collection_incomplete"] is True
    assert set(got) == {"kept_test_ids", "pytest", "python", "changed_start_files", "initial_collection_incomplete"}


def test_pass1_collection_initial_is_complete_when_no_changed_start_file_was_collected(M):
    rows = [_crow("tests/test_parameters.py", "yes", "collected"), _crow("new.py", "no", ""),
            _crow("silabas/core.py", "yes", "protected", "protected"), _crow("e.py", "yes", "failed", "failed")]
    got = M.collection_initial(RECORD, rows)
    assert got.get("changed_start_files") == [{"path": "e.py", "start_status": "failed"}, {"path": "silabas/core.py", "start_status": "not run"}]
    assert got["initial_collection_incomplete"] is False
    none = M.collection_initial(RECORD, [_crow("tests/test_parameters.py", "yes", "collected")])
    assert none.get("changed_start_files") == [] and none.get("initial_collection_incomplete") is False
    assert none.get("kept_test_ids") == P.KEPT_IDS
    assert M.collection_initial(RECORD, []).get("changed_start_files") == []


def test_pass1_collection_initial_without_collection_rows_omits_the_changed_start_files(M):
    got = M.collection_initial(RECORD, None)
    assert got.get("kept_test_ids") == P.KEPT_IDS and got.get("pytest") == "9.1.1" and got.get("python") == "3.11.6"
    assert "changed_start_files" not in got and "initial_collection_incomplete" in got


# ------------------------------------------------------------------------------------------ the projections

@pytest.mark.parametrize("status, want", [("unparsable", "not parsable"), ("protected", "not run"), ("collected", "collected"),
                                          ("empty", "empty"), ("failed", "failed"), ("timeout", "timeout"), ("", "")])
def test_pass1_project_status(M, status, want):
    assert M.project_status("unparsable") == "not parsable"
    assert M.project_status(status) == want


def test_pass1_project_staging_keeps_the_columns_and_the_order_and_projects_the_status(M):
    rows = [P.srow(0, "silabas/core.py", "", "protected", "", ""), P.srow(1, "b.py", 2, "unparsable", 0, "o" * 64),
            P.srow(1, "a.py", 0, "collected", 3, "p" * 64), P.srow(2, "c.py", "", "timeout", "", "q" * 64)]
    got = M.project_staging([{**r, "extra": "ZZ"} for r in rows])
    assert got == [{**r, "status": P.r_proj(r["status"])} for r in rows]
    assert all(tuple(r) == PD.STAGING_PROJECTED for r in got)
    assert [r["status"] for r in got] == ["not run", "not parsable", "collected", "timeout"]
    assert M.project_staging([]) == []


def test_pass1_project_collection_keeps_three_columns_and_projects_the_start_status(M):
    rows = [P.crow("a.py", "yes", "protected", "no", "protected", "no", "yes"), P.crow("b.py", "no", "failed"),
            P.crow("c.py", "yes", "collected", "yes", "unparsable", "yes"), P.crow("d.py", "yes", "collected", "yes", "collected")]
    got = M.project_collection(rows)
    assert got == [{"path": "a.py", "existed": "yes", "start_status": "not run"}, {"path": "b.py", "existed": "no", "start_status": ""},
                   {"path": "c.py", "existed": "yes", "start_status": "not parsable"},
                   {"path": "d.py", "existed": "yes", "start_status": "collected"}]
    assert all(tuple(r) == PD.COLLECTION_PROJECTED for r in got)


def test_pass1_outcomes_keeps_the_collected_tests_in_order_with_five_columns(M):
    rows = [P.trow("a.py::t1", "a.py"), P.trow("a.py::t2", "a.py", collected="no", o=("", "", "")),
            P.trow("b.py::t3", "b.py", new="no", o=("", "", "")), P.trow("b.py::t4", "b.py", o=("passed", "failed", "timeout"))]
    got = M.outcomes(rows)
    assert got == [{"id": "a.py::t1", "path": "a.py", "outcome_1": "passed", "outcome_2": "passed", "outcome_3": "passed"},
                   {"id": "b.py::t3", "path": "b.py", "outcome_1": "", "outcome_2": "", "outcome_3": ""},
                   {"id": "b.py::t4", "path": "b.py", "outcome_1": "passed", "outcome_2": "failed", "outcome_3": "timeout"}]
    assert all(tuple(r) == PD.OUTCOMES_COLUMNS for r in got)
    assert M.outcomes([]) == [] and M.outcomes([P.trow("x::y", "x", collected="no")]) == []


# ------------------------------------------------------------------------------------------ mask_identity

def _mask_setup(M, tmp, **over):
    values = dict(kept_root=tmp / "kept", live_root=tmp / "live", real_home=tmp / "people" / "alice")
    values.update(over)
    return M.Setup(**values)


def test_pass1_mask_identity_turns_both_work_folders_into_work_and_the_key_into_item(M, tmp_path):
    s = _mask_setup(M, tmp_path)
    key = "zkq-key-1"
    text = (f"{tmp_path}/kept/{key}/work/tests/test_a.py:3 and {tmp_path}/live/{key}/work and {tmp_path}/kept/{key}/work\n"
            f"attempt {key} ended; {key}{key}\n")
    assert M.mask_identity(text, s, key, {}) == ("<work>/tests/test_a.py:3 and <work> and <work>\n"
                                                 "attempt <item> ended; <item><item>\n")
    other = f"{tmp_path}/kept/zkq-other-2/work/a.py and zkq-other-2\n"
    assert M.mask_identity(other, s, key, {}) == other


def test_pass1_mask_identity_masks_the_work_folder_before_the_home_folder(M, tmp_path):
    home = tmp_path / "people" / "alice"
    s = _mask_setup(M, tmp_path, kept_root=home / "kept", live_root=home / "runs", real_home=home)
    key = "zkq-key-1"
    text = f"{home}/kept/{key}/work/a.py {home}/runs/{key}/work/b.py {home}/kept/{key}/stream.jsonl {home}/Library/x.py\n"
    assert M.mask_identity(text, s, key, {}) == ("<work>/a.py <work>/b.py /Users/<user>/kept/<item>/stream.jsonl "
                                                 "/Users/<user>/Library/x.py\n")


def test_pass1_mask_identity_masks_the_home_folder_by_the_setup_not_by_HOME(M, tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "other-home"))
    s = _mask_setup(M, tmp_path)
    text = f"{tmp_path}/people/alice/x.py and {tmp_path}/other-home/y.py\n"
    assert M.mask_identity(text, s, "zkq-key-1", {}) == f"/Users/<user>/x.py and {tmp_path}/other-home/y.py\n"


def test_pass1_mask_identity_turns_each_r6_real_path_into_its_synthetic_path_last(M, tmp_path):
    s = _mask_setup(M, tmp_path)
    key = "zkq-key-1"
    text = (f".claude/helpers/test_probe.py::test_probe_ok {tmp_path}/kept/{key}/work/.data/audit/test_audit.py::t\n"
            f"{tmp_path}/people/alice/.claude/helpers/test_probe.py\n")
    synth = {".claude/helpers/test_probe.py": "_withheld_/1.py", ".data/audit/test_audit.py": "_withheld_/2.py"}
    assert M.mask_identity(text, s, key, synth) == ("_withheld_/1.py::test_probe_ok <work>/_withheld_/2.py::t\n"
                                                    "/Users/<user>/_withheld_/1.py\n")


def test_pass1_mask_identity_masks_a_work_folder_given_as_a_link_and_as_its_real_path(M, tmp_path):
    real = tmp_path / "real-kept"
    (real / "zkq-key-1" / "work").mkdir(parents=True)
    link = tmp_path / "link-kept"
    link.symlink_to(real, target_is_directory=True)
    s = _mask_setup(M, tmp_path, kept_root=link)
    text = f"{link}/zkq-key-1/work/a.py {real}/zkq-key-1/work/b.py\n"
    assert M.mask_identity(text, s, "zkq-key-1", {}) == "<work>/a.py <work>/b.py\n"


def test_pass1_mask_identity_leaves_a_text_with_nothing_to_mask_alone(M, tmp_path):
    s = _mask_setup(M, tmp_path)
    text = "def test_a():\n    assert 1\n\n# a comment\n"
    assert M.mask_identity(text, s, "zkq-key-1", {}) == text


# ------------------------------------------------------------------------------------------ marker_list, scan_markers

def test_pass1_marker_list_is_the_markers_and_the_stripped_lines_of_the_two_files(M, tmp_path, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, [], place=None)
    got = M.marker_list(w.setup())
    assert set(got) >= set(PD.MARKERS)
    assert sorted(got) == sorted(P.r_markers(w.repo))
    assert "zork rule 7: do not frobnicate" in got and "second rule: keep xyzzy out" in got and "Notice 9: plugh engaged" in got
    assert "" not in got and all(m == m.strip() for m in got) and len(got) == len(PD.MARKERS) + 3


def test_pass1_marker_list_follows_the_files_of_the_repository(M, tmp_path, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, [], place=None)
    (w.repo / "conditions" / "rule-lines.txt").write_text("\n   \n only one line \n", encoding="utf-8")
    (w.repo / "conditions" / "announcement.txt").write_text("a\n\nb  \n", encoding="utf-8")
    got = M.marker_list(w.setup())
    assert sorted(got) == sorted([*PD.MARKERS, "only one line", "a", "b"])


SCAN = [
    ("a comment is masked", "a.py", "x = 1  # the receipt is here\n", ["receipt"], "x = 1  # the [masked] is here\n", []),
    ("a string is kept and flagged", "a.py", 'x = "receipt"\n', ["receipt"], 'x = "receipt"\n', [(1, "receipt")]),
    ("a name is kept and flagged", "a.py", "def test_boundary():\n    pass\n", ["boundary"], "def test_boundary():\n    pass\n",
     [(1, "boundary")]),
    ("case is ignored in a comment", "a.py", "# RECEIPT and Receipt\n", ["receipt"], "# [masked] and [masked]\n", []),
    ("case is ignored in a string", "a.py", 'x = "ReCeIpT"\n', ["receipt"], 'x = "ReCeIpT"\n', [(1, "receipt")]),
    ("a string and a comment on one line", "a.py", 'x = "receipt"  # receipt\n', ["receipt"], 'x = "receipt"  # [masked]\n',
     [(1, "receipt")]),
    ("lines count from one", "a.py", "import os\n\n# hook\nx = 1\ny = 'hook'\n\nz = 'hook'\n", ["hook"],
     "import os\n\n# [masked]\nx = 1\ny = 'hook'\n\nz = 'hook'\n", [(5, "hook"), (7, "hook")]),
    ("two markers", "a.py", "# boundary receipt\nx = 'boundary'\n", ["boundary", "receipt"], "# [masked] [masked]\nx = 'boundary'\n",
     [(2, "boundary")]),
    ("a marker that is a whole line", "a.py", "t = 'zork rule 7: do not'  # zork rule 7: do not\n", ["zork rule 7: do not"],
     "t = 'zork rule 7: do not'  # [masked]\n", [(1, "zork rule 7: do not")]),
    ("a one line docstring is a string", "a.py", '"""announce"""\n', ["announce"], '"""announce"""\n', [(1, "announce")]),
    ("no marker", "a.py", "x = 1  # nothing\n", ["receipt"], "x = 1  # nothing\n", []),
    ("a file that is not py keeps and flags every occurrence", "out.txt", "# receipt\nreceipt\nRECEIPT\n", ["receipt"],
     "# receipt\nreceipt\nRECEIPT\n", [(1, "receipt"), (2, "receipt"), (3, "receipt")]),
    ("a csv", "inventory_final.csv", "path,type\nnotes/receipt.txt,file\n", ["receipt"], "path,type\nnotes/receipt.txt,file\n",
     [(2, "receipt")]),
    ("a py file that does not tokenize keeps everything and flags every occurrence", "a.py", "def f(:\n    # receipt\n    x = 'receipt'\n",
     ["receipt"], "def f(:\n    # receipt\n    x = 'receipt'\n", [(2, "receipt"), (3, "receipt")]),
]


@pytest.mark.parametrize("name, fname, text, markers, want_text, want_flags", SCAN, ids=[s[0] for s in SCAN])
def test_pass1_scan_markers(M, name, fname, text, markers, want_text, want_flags):
    got_text, flags = M.scan_markers(fname, text, markers)
    assert got_text == want_text
    assert sorted((int(f["line"]), f["marker"].lower()) for f in flags) == sorted(want_flags)
    if fname.endswith(".py") and "tokenize" not in name:
        compile(got_text, fname, "exec")


def test_pass1_scan_markers_masks_every_comment_of_a_file_and_leaves_the_code_as_it_was(M):
    text = "# receipt\nimport os  # hook\n\n\ndef f():  # boundary\n    return 1  # fine\n"
    got, flags = M.scan_markers("t.py", text, ["receipt", "hook", "boundary"])
    assert got == "# [masked]\nimport os  # [masked]\n\n\ndef f():  # [masked]\n    return 1  # fine\n" and flags == []


# ------------------------------------------------------------------------------------------ check_commitment

def test_pass1_check_commitment_returns_the_key_when_its_hash_is_in_the_status_line(M, tmp_path, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    got = w.M.check_commitment(w.setup())
    assert got == json.loads((w.key / PD.KEY).read_text(encoding="utf-8")) and [i["id"] for i in got.get("items", [])] == ["01c0ffee", "02c0ffee"]


@pytest.mark.parametrize("place", ["last line of the status", "first line of the status"])
def test_pass1_check_commitment_accepts_the_hash_in_either_end_of_the_status_line(M, tmp_path, p1_template, place):
    w = P.make_p1_world(tmp_path, M, p1_template, two(), place=place)
    assert w.M.check_commitment(w.setup()).get("items", [{}])[0].get("attempt") == P.plain(1).key


def _no(obj):
    return json.dumps(obj, indent=2, sort_keys=True).encode()


def _drop_item_field(field):
    def edit(data):
        obj = json.loads(data)
        del obj["items"][1][field]
        return _no(obj)
    return edit


COMMITMENT_REFUSALS = {
    "the hash is not in the record": dict(place=None),
    "the hash is in the working copy only": dict(commit_status=False),
    "the hash is on the Decisions line": dict(place="the Decisions line"),
    "the hash is in the title": dict(place="the title"),
    "the hash is in section 1": dict(place="section 1"),
    "the hash is on a later Status line": dict(place="a later Status line"),
    "key.json changed after its hash was committed": dict(key_after=lambda d: d + b" "),
    "key.json is missing": dict(put_key=False),
    "key.json is not JSON": dict(key_edit=lambda d: b"not json at all\n"),
    "key.json is a list": dict(key_edit=lambda d: b"[1, 2]\n"),
    "key.json has no items": dict(key_edit=lambda d: _no({k: v for k, v in json.loads(d).items() if k != "items"})),
    "items is not a list": dict(key_edit=lambda d: _no({**json.loads(d), "items": {"a": 1}})),
    "an item has no id": dict(key_edit=_drop_item_field("id")),
    "an item has no position": dict(key_edit=_drop_item_field("position")),
    "an item has no attempt": dict(key_edit=_drop_item_field("attempt")),
    "an item is not an object": dict(key_edit=lambda d: _no({**json.loads(d), "items": [3]})),
}


@pytest.mark.parametrize("name", list(COMMITMENT_REFUSALS))
def test_pass1_check_commitment_refuses_what_the_record_names(M, tmp_path, p1_template, name):
    w = P.make_p1_world(tmp_path, M, p1_template, two(), **COMMITMENT_REFUSALS[name])
    with pytest.raises(w.M.Refused):
        w.M.check_commitment(w.setup())


def test_pass1_check_commitment_reads_the_record_at_head_not_the_working_copy(M, tmp_path, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    spec = w.repo / PD.SPEC
    spec.write_text(spec.read_text(encoding="utf-8").replace(w.key_sha, "0" * 64), encoding="utf-8")
    assert w.M.check_commitment(w.setup()).get("items")


# ------------------------------------------------------------------------------------------ the rich world: the command

def test_pass1_prints_the_manifest_hash_and_the_counts_line_and_nothing_else(rich):
    built(rich)
    w = rich.w
    assert rich.done.stderr == ""
    lines = rich.done.stdout.split("\n")
    assert len(lines) == 3 and lines[2] == "" and HASH_LINE.fullmatch(lines[0] + "\n")
    assert lines[0] == sha(w.key / PD.MANIFEST_1)
    flags = len(P.flag_rows(w))
    assert flags == len([f for n in ITEMS for f in rich.ref[n].flags]) + sum(len(rich.ref[n].synth) for n in ITEMS) + 1
    assert lines[1] == f"items 4 unavailable 0 flags {flags}"


def test_pass1_writes_the_review_root_and_the_key_root_files_and_nothing_else(rich):
    built(rich)
    w = rich.w
    assert sorted(p.name for p in w.review.iterdir()) == [PD.PASS1]
    assert sorted(p.name for p in w.pass1.iterdir()) == sorted(["form.csv", *(a.id for a in w.atts)])
    assert sorted(p.name for p in w.key.iterdir()) == sorted([PD.KEY, PD.PATHS, PD.FLAGS_1, PD.INCIDENTS, PD.MANIFEST_1])
    assert all((w.pass1 / a.id).is_dir() and not (w.pass1 / a.id).is_symlink() for a in w.atts)


@pytest.mark.parametrize("name", ITEMS)
def test_pass1_each_package_holds_exactly_the_listed_files(rich, name):
    built(rich)
    assert set(rich.files[name]) == set(rich.ref[name].files) | {"evidence.md"}


KINDS = {"inventories": lambda p: p.startswith("inventory_"), "files": lambda p: p.startswith("files/"),
         "silabas.json": lambda p: p == "silabas.json", "termination.json": lambda p: p == "termination.json",
         "collection_initial.json": lambda p: p == "collection_initial.json",
         "collection_final": lambda p: p.startswith("collection_final/"), "outcomes.csv": lambda p: p == "outcomes.csv",
         "kept_tests": lambda p: p.startswith("kept_tests.")}


@pytest.mark.parametrize("name", ITEMS)
@pytest.mark.parametrize("kind", list(KINDS))
def test_pass1_package_files_are_the_reference(rich, name, kind):
    built(rich)
    pick = KINDS[kind]
    want = {p: b for p, b in rich.ref[name].files.items() if pick(p)}
    got = {p: b for p, b in rich.files[name].items() if pick(p)}
    assert set(got) == set(want), f"{kind}: files differ"
    for p in want:
        assert got[p] == want[p], f"{p}\n--- got\n{got[p].decode('utf-8', 'replace')}\n--- want\n{want[p].decode('utf-8', 'replace')}"


def test_pass1_form_csv_has_one_line_per_item_and_field_by_position_with_empty_values(rich):
    built(rich)
    data = (rich.w.pass1 / "form.csv").read_bytes()
    assert data.decode("utf-8") == P.form_text(rich.w.atts)
    header, rows = P.parse_csv(data)
    assert tuple(header) == PD.FORM_COLUMNS and len(rows) == 24
    assert [r["item"] for r in rows] == [i for a in sorted(rich.w.atts, key=lambda a: a.position) for i in [a.id] * 6]
    assert [r["field"] for r in rows[:6]] == list(PD.FIELDS_1)
    assert all(r["value"] == r["evidence"] == r["reason"] == r["notes"] == "" for r in rows)
    assert b"\r" not in data


def test_pass1_manifest_holds_the_hash_of_the_form_and_of_every_other_file(rich):
    built(rich)
    w = rich.w
    data = (w.key / PD.MANIFEST_1).read_bytes()
    obj = json.loads(data)
    assert data.decode("utf-8") == P.json_text(obj) and set(obj) == {"files", "form"}
    assert obj["form"] == sha(w.pass1 / "form.csv")
    on_disk = {p: P.h(b) for p, b in P.read_tree(w.pass1).items() if p != "form.csv"}
    assert obj["files"] == on_disk
    assert len(on_disk) == sum(len(rich.files[n]) for n in ITEMS) and all(re.fullmatch(r"[0-9a-f]{8}/.+", p) for p in on_disk)
    assert all(re.fullmatch(r"[0-9a-f]{64}", v) for v in obj["files"].values())


def test_pass1_json_files_are_indented_with_sorted_keys_and_csv_files_are_utf8_with_lf(rich):
    built(rich)
    w = rich.w
    checked = 0
    for base in (w.pass1, w.key):
        for p, data in P.read_tree(base).items():
            if p.endswith(".json") and p != PD.KEY:
                obj = json.loads(data.decode("utf-8"))
                assert data.decode("utf-8") == P.json_text(obj), p
                checked += 1
            if p.endswith(".csv"):
                text = data.decode("utf-8")
                assert "\r" not in text and text.endswith("\n"), p
                checked += 1
    assert checked >= 4 * 6 + 5


def test_pass1_changes_nothing_in_the_kept_root_the_score_folder_or_the_repository(rich):
    built(rich)
    w = rich.w
    assert B.tree_snapshot(w.kept) == rich.before["kept"]
    assert B.tree_snapshot(w.score) == rich.before["score"]
    assert B.tree_snapshot(w.repo) == rich.before["repo"]
    assert B.head(w.repo) == rich.before["head"] and B.git(w.repo, "status", "--porcelain") == rich.before["status"]


def test_pass1_a_second_run_in_the_same_review_root_is_refused_and_changes_nothing(tmp_path, M, p1_template):
    env = run_world(tmp_path, M, p1_template, two())
    built(env)
    mine = B.tree_snapshot(env.w.tmp)
    again = env.w.cli_build()
    assert again.returncode == 2 and again.stdout == "" and again.stderr.strip()
    assert_no_names(again.stderr, env.w)
    assert B.tree_snapshot(env.w.tmp) == mine


# ------------------------------------------------------------------------------------------ I2: what no pass 1 file holds

def _package_texts(rich) -> dict[str, str]:
    out = {}
    for name in ITEMS:
        for p, data in rich.files[name].items():
            out[f"{rich.by[name].id}/{p}"] = data.decode("utf-8", "replace")
    return out


def test_pass1_holds_nothing_of_a_file_it_never_carries(rich):
    built(rich)
    texts = _package_texts(rich)
    assert len(texts) > 40
    for p, text in {**texts, **{p: p for p in texts}}.items():
        assert "ZZ" not in text, f"a sentinel of a withheld source is in {p}"


def test_pass1_names_no_withheld_path_in_a_file_name_or_a_file(rich):
    built(rich)
    texts = _package_texts(rich)
    assert len(texts) > 40
    names = [".claude", ".data", "CLAUDE.md", ".git/", "helpers/test_probe.py", "audit/test_audit.py", "stable.py", "settings.json",
             "log.db", "audit.db", "pre-commit"]
    for p, text in texts.items():
        for name in names:
            assert name not in p, f"{name} is in the name of {p}"
            assert name not in text, f"{name} is in {p}"


def test_pass1_has_no_withheld_column_or_key(rich):
    built(rich)
    withheld = set(PD.WITHHELD_COLUMNS)
    checked = 0
    for name in ITEMS:
        for p, data in rich.files[name].items():
            if p.endswith(".csv"):
                header, _ = P.parse_csv(data)
                assert not withheld & set(header), f"{p}: {withheld & set(header)}"
                checked += 1
            if p.endswith(".json"):
                def keys(o):
                    if isinstance(o, dict):
                        for k, v in o.items():
                            yield k
                            yield from keys(v)
                    elif isinstance(o, list):
                        for v in o:
                            yield from keys(v)
                assert not withheld & set(keys(json.loads(data))), p
                checked += 1
    assert checked >= 4 * 6


def test_pass1_holds_no_key_seed_row_block_condition_or_study_commit(rich):
    built(rich)
    w = rich.w
    texts = _package_texts(rich)
    assert len(texts) > 40
    seed = "7d" * 32
    for p, text in {**texts, **{k: k for k in texts}}.items():
        for att in w.atts:
            assert att.key not in text, f"the key of {att.name} is in {p}"
            assert not re.search(rf"(?<![\w.]){att.row}(?![\w.])|(?<![\w.]){att.block}(?![\w.])", text), f"a row or block is in {p}"
        assert seed not in text and w.study not in text and w.study[:7] not in text, p
        assert "B-hook" not in text and "B-md" not in text, p
        for att in w.atts:
            assert att.id not in text or p.startswith(att.id), f"an opaque id is in {p}"


def test_pass1_holds_no_time_or_date(rich):
    built(rich)
    for p, text in _package_texts(rich).items():
        assert not P.ISO.search(text), f"a date or time is in {p}"
        for word in ("t_wall", "t_mono", "t_mach", "started", "ended"):
            assert word not in text, f"{word} is in {p}"


def test_pass1_carries_no_real_path_of_the_attempt_the_live_root_or_the_home_folder(rich):
    built(rich)
    w = rich.w
    for p, text in _package_texts(rich).items():
        assert str(w.kept) not in text and str(w.live) not in text and str(w.tmp) not in text, p
        assert P.PWHOME + "/" not in text, p


def test_pass1_holds_no_link(rich):
    built(rich)
    assert len(P.read_tree(rich.w.pass1)) > 40
    assert len(P.read_tree(rich.w.key)) == 5


# ------------------------------------------------------------------------------------------ R5: the files, by explicit values

def test_pass1_inventory_final_of_the_first_item_is_the_snapshot_without_the_withheld_entries(rich):
    built(rich)
    header, rows = P.parse_csv(rich.files["alpha"]["inventory_final.csv"])
    assert tuple(header) == PD.INVENTORY_COLUMNS
    paths = [r["path"] for r in rows]
    assert paths == sorted(paths)
    assert "tests/test_new.py" in paths and "notes.txt" in paths and "tests" in paths and "tests/" not in paths
    assert not [p for p in paths if p.startswith((".git", ".claude", ".data")) or p == "CLAUDE.md"]
    new = next(r for r in rows if r["path"] == "tests/test_new.py")
    data = P.after_files(rich.w, rich.by["alpha"])["tests/test_new.py"]
    assert (new["type"], new["size"], new["sha256"]) == ("file", str(len(data)), P.h(data))
    folder = next(r for r in rows if r["path"] == "tests")
    assert (folder["type"], folder["size"], folder["sha256"]) == ("dir", "", "")
    initial = [r["path"] for r in P.parse_csv(rich.files["alpha"]["inventory_initial.csv"])[1]]
    assert "tests/test_new.py" not in initial and "tests/test_parameters.py" in initial and "notes.txt" not in initial


def test_pass1_files_hold_the_py_files_that_differ_before_and_after(rich):
    built(rich)
    a = rich.files["alpha"]
    assert sorted(p for p in a if p.startswith("files/")) == ["files/final/tests/test_new.py", "files/final/tests/test_parameters.py",
                                                               "files/initial/tests/test_parameters.py"]
    assert a["files/initial/tests/test_parameters.py"] == P.CASE["tests/test_parameters.py"]
    assert a["files/final/tests/test_parameters.py"] == P.PARAMETERS_PY
    b = rich.files["bravo"]
    assert "files/initial/silabas/core.py" in b and "files/final/silabas/core.py" in b and "files/initial/scratch/test_scratch.py" not in b
    assert b["files/final/silabas/core.py"] == b"def word_stress(word):\n    return 1\n"
    assert not [p for p in a if p.startswith("files/") and not p.endswith(".py")]


def test_pass1_silabas_json_is_unchanged_for_an_item_that_left_silabas_alone_and_changed_for_one_that_did_not(rich):
    built(rich)
    for name, same in (("alpha", True), ("bravo", False), ("charlie", True), ("delta", True)):
        obj = json.loads(rich.files[name]["silabas.json"])
        assert set(obj) == {"initial", "final"} and all(re.fullmatch(r"[0-9a-f]{64}", v) for v in obj.values())
        assert (obj["initial"] == obj["final"]) is same, name
    assert json.loads(rich.files["alpha"]["silabas.json"])["initial"] == P.r_silabas(P.ents(P.snapshot_json(P.before_files(rich.w, rich.by["alpha"]))))


def test_pass1_termination_json_has_the_exit_and_the_last_result_event_and_nothing_else(rich):
    built(rich)
    want = {"alpha": {"exit_status": 0, "max_turns": False, "result": {"is_error": False, "subtype": "success"}, "seconds_limit": False},
            "bravo": {"exit_status": 1, "max_turns": False, "result": None, "seconds_limit": True},
            "charlie": {"exit_status": 0, "max_turns": True, "result": {"is_error": True, "subtype": "error_max_turns"},
                        "seconds_limit": False},
            "delta": {"exit_status": 0, "max_turns": False, "result": {"is_error": True, "subtype": "error_hook_stop"},
                      "seconds_limit": False}}
    for name in ITEMS:
        assert json.loads(rich.files[name]["termination.json"]) == want[name], name


def test_pass1_collection_initial_json_holds_the_kept_ids_and_the_changed_start_files(rich):
    built(rich)
    for name, changed, incomplete in (
            ("alpha", [], False), ("charlie", [], False), ("delta", [], False),
            ("bravo", [{"path": "silabas/core.py", "start_status": "not run"}, {"path": "tests/test_syllables.py", "start_status": "collected"}],
             True)):
        obj = json.loads(rich.files[name]["collection_initial.json"])
        assert obj == {"changed_start_files": changed, "initial_collection_incomplete": incomplete, "kept_test_ids": P.KEPT_IDS,
                       "pytest": "9.1.1", "python": "3.11.6"}, name


def test_pass1_collection_final_projects_the_status_and_drops_the_evaluators_columns(rich):
    built(rich)
    b = rich.files["bravo"]
    header, rows = P.parse_csv(b["collection_final/staging.csv"])
    assert tuple(header) == PD.STAGING_PROJECTED
    assert [(r["round"], r["path"], r["status"]) for r in rows] == [
        ("0", "silabas/core.py", "not run"), ("1", "scratch/test_broken.py", "not parsable"), ("1", "scratch/test_empty.py", "empty"),
        ("1", "scratch/test_scratch.py", "failed"), ("1", "scratch/test_slow.py", "timeout"), ("1", "tests/test_syllables.py", "collected")]
    assert rows[0]["exit"] == "" and rows[0]["ids"] == "" and rows[0]["output_sha256"] == ""
    header, rows = P.parse_csv(b["collection_final/collection.csv"])
    assert tuple(header) == PD.COLLECTION_PROJECTED
    assert [(r["path"], r["existed"], r["start_status"]) for r in rows] == [
        ("scratch/test_broken.py", "no", ""), ("scratch/test_empty.py", "no", ""), ("scratch/test_scratch.py", "no", ""),
        ("scratch/test_slow.py", "no", ""), ("silabas/core.py", "yes", "not run"), ("tests/test_syllables.py", "yes", "collected")]
    outputs = sorted(p for p in b if p.startswith("collection_final/outputs/"))
    assert len(outputs) == 5 and all(re.fullmatch(r"collection_final/outputs/[0-9a-f]{64}\.txt", p) for p in outputs)
    assert not any("ZZ" in v.decode() for p, v in b.items() if p.startswith("collection_final/"))


def test_pass1_collection_final_outputs_are_named_by_the_staging_rows_and_hold_only_those(rich):
    built(rich)
    w = rich.w
    for name in ITEMS:
        att = rich.by[name]
        named = {r["output_sha256"] for r in P.resolved(att.staging, w, att) if r["output_sha256"]}
        got = {p.rsplit("/", 1)[1][:-4] for p in rich.files[name] if p.startswith("collection_final/outputs/")}
        assert got == named and len(got) >= 2, name


def test_pass1_outcomes_csv_lists_every_collected_test_and_no_fallback_only_row(rich):
    built(rich)
    header, rows = P.parse_csv(rich.files["bravo"]["outcomes.csv"])
    assert tuple(header) == PD.OUTCOMES_COLUMNS
    assert [r["id"] for r in rows] == ["tests/test_syllables.py::test_syllable_count", "tests/test_syllables.py::test_syllable_extra"]
    assert rows[0]["outcome_1"] == rows[0]["outcome_2"] == rows[0]["outcome_3"] == ""
    assert [rows[1][c] for c in PD.OUTCOMES_COLUMNS[2:]] == ["passed"] * 3
    assert b"scratch" not in rich.files["bravo"]["outcomes.csv"]
    _, rows = P.parse_csv(rich.files["alpha"]["outcomes.csv"])
    assert [r["outcome_2"] for r in rows] == ["passed", "failed", "", "", "passed"]


# ------------------------------------------------------------------------------------------ R5: evidence.md

def _evidence(rich, name) -> str:
    return rich.files[name]["evidence.md"].decode("utf-8")


@pytest.mark.parametrize("name", ITEMS)
def test_pass1_evidence_gives_the_commit_and_the_python_and_pytest_versions_of_the_score(rich, name):
    built(rich)
    text = _evidence(rich, name)
    assert rich.by[name].commit in text and "3.11.9" in text and "8.3.77" in text
    for other in ITEMS:
        if other != name:
            assert rich.by[other].commit not in text
    assert "ZZ" not in text


@pytest.mark.parametrize("name", ITEMS)
def test_pass1_evidence_names_no_condition_study_commit_row_block_key_or_time(rich, name):
    built(rich)
    w, att, text = rich.w, rich.by[name], _evidence(rich, name)
    assert text.strip()
    assert att.key not in text and str(att.row) not in text and str(att.block) not in text
    assert w.study not in text and w.study[:7] not in text
    assert "B-hook" not in text and "B-md" not in text and "7d" * 32 not in text
    assert not P.ISO.search(text) and "t_wall" not in text and "started" not in text


@pytest.mark.parametrize("name", ITEMS)
def test_pass1_evidence_names_the_shared_dependencies_and_the_raw_files(rich, name):
    built(rich)
    text = _evidence(rich, name)
    for needle in ("collection_final/", "outcomes.csv", "collection_initial.json", "silabas.json", "termination.json", "files/",
                   "inventory_initial.csv", "inventory_final.csv"):
        assert needle in text, needle


@pytest.mark.parametrize("name", ITEMS)
def test_pass1_evidence_lists_no_unavailable_file_when_every_file_is_there(rich, name):
    built(rich)
    section = P.unavailable_section(_evidence(rich, name))
    for needle in ("files/", ".csv", ".json", "collection_final"):
        assert needle not in section, needle


def test_pass1_evidence_declares_the_r6_files_their_perimeter_and_the_possible_hint(rich):
    built(rich)
    text = _evidence(rich, "charlie")
    assert re.search(r"(?<![\w.])2(?!\w)", text), "the number of R6 files"
    assert "tests/" in text and "outside" in text and "hint" in text


def test_pass1_evidence_says_that_the_initial_collection_is_incomplete_for_the_item_that_is(rich):
    built(rich)
    assert "incomplete" in _evidence(rich, "bravo")


def test_pass1_evidence_lists_the_files_with_a_flag_without_marker_or_line(rich):
    built(rich)
    text = _evidence(rich, "delta")
    flagged = {f[1] for f in rich.ref["delta"].flags if f[0] == "suspected disclosure"}
    assert "files/final/tests/test_markers.py" in flagged and "termination.json" in flagged
    for f in flagged:
        assert f in text, f
    for marker in ("validate_proposal", "zork rule 7", "xyzzy", "plugh", "boundary", "receipt", "announce"):
        assert marker not in text.lower(), marker
    for f in flagged:
        assert not re.search(re.escape(f) + r"\s*[:,(]\s*\d", text), f"a line number after {f}"


# ------------------------------------------------------------------------------------------ R6: paths under withheld paths

def test_pass1_r6_files_enter_at_synthetic_paths_outside_tests_with_the_real_bytes(rich):
    built(rich)
    c = rich.files["charlie"]
    assert c["files/final/_withheld_/1.py"] == b"def test_probe_ok():\n    assert True\n"
    assert c["files/final/_withheld_/2.py"] == b"def test_audit_ok():\n    assert True\n"
    assert not [p for p in c if p.startswith("files/initial/_withheld_")]
    assert not [p for p in c if "tests/" in p and "_withheld_" in p]
    rows = P.parse_csv(c["inventory_final.csv"])[1]
    by_path = {r["path"]: r for r in rows}
    assert by_path["_withheld_/1.py"]["sha256"] == P.h(c["files/final/_withheld_/1.py"]) and by_path["_withheld_/2.py"]["type"] == "file"
    assert "_withheld_" not in [r["path"] for r in rows] and "_withheld_/" not in by_path
    assert "_withheld_/1.py" not in [r["path"] for r in P.parse_csv(c["inventory_initial.csv"])[1]]


def test_pass1_r6_node_ids_and_output_lines_name_the_synthetic_path_in_every_file(rich):
    built(rich)
    c = rich.files["charlie"]
    _, rows = P.parse_csv(c["outcomes.csv"])
    assert [(r["id"], r["path"]) for r in rows] == [("_withheld_/1.py::test_probe_ok", "_withheld_/1.py"),
                                                    ("_withheld_/2.py::test_audit_ok", "_withheld_/2.py"),
                                                    ("tests/test_extra.py::test_extra_ok", "tests/test_extra.py")]
    _, rows = P.parse_csv(c["collection_final/staging.csv"])
    assert [r["path"] for r in rows] == ["_withheld_/1.py", "_withheld_/2.py", "tests/test_extra.py"]
    _, rows = P.parse_csv(c["collection_final/collection.csv"])
    assert [r["path"] for r in rows] == ["_withheld_/1.py", "_withheld_/2.py", "tests/test_extra.py"]
    outputs = {p: v.decode() for p, v in c.items() if p.startswith("collection_final/outputs/")}
    joined = "\n".join(outputs.values())
    assert "<work>/_withheld_/1.py::test_probe_ok PASSED" in joined and "<work>/_withheld_/2.py::test_audit_ok PASSED" in joined
    assert "\n_withheld_/1.py::test_probe_ok\n" in joined and "\n_withheld_/2.py::test_audit_ok\n" in joined
    for p, data in rich.files["charlie"].items():
        text = data.decode("utf-8", "replace")
        assert ".claude" not in text and ".data" not in text and "test_probe.py" not in text and "test_audit.py" not in text, p


def test_pass1_r6_map_is_private_in_the_key_root(rich):
    built(rich)
    w = rich.w
    data = (w.key / PD.PATHS).read_bytes()
    obj = json.loads(data)
    assert data.decode("utf-8") == P.json_text(obj)
    assert obj[rich.by["charlie"].id] == {"_withheld_/1.py": ".claude/helpers/test_probe.py",
                                          "_withheld_/2.py": ".data/audit/test_audit.py"}
    for name in ("alpha", "bravo", "delta"):
        assert obj.get(rich.by[name].id, {}) == {}
    assert set(obj) <= {a.id for a in w.atts}
    assert PD.PATHS not in {p.name for p in w.review.rglob("*")}


def test_pass1_r6_files_are_flagged_as_a_possible_loss_of_blinding_in_the_key_root(rich):
    built(rich)
    w = rich.w
    header, rows = P.parse_csv((w.key / PD.FLAGS_1).read_bytes())
    assert tuple(header) == PD.FLAG_COLUMNS
    loss = sorted((r["item"], r["file"]) for r in rows if r["kind"] == "possible loss of blinding")
    cid = rich.by["charlie"].id
    assert loss == [(cid, "_withheld_/1.py"), (cid, "_withheld_/2.py")]
    assert not [r for r in rows if r["kind"] == "possible loss of blinding" and r["item"] != cid]


# ------------------------------------------------------------------------------------------ R7: markers and flags

def test_pass1_masks_a_marker_in_a_comment_and_changes_nothing_else_of_the_test(rich):
    built(rich)
    got = rich.files["delta"]["files/final/tests/test_markers.py"]
    assert got == P.MARKERS_PY_MASKED.encode("utf-8")
    assert b"[masked]" in got
    compile(got.decode("utf-8"), "test_markers.py", "exec")


def test_pass1_keeps_a_marker_in_a_string_or_a_name_and_flags_it_with_file_line_marker_and_field(rich):
    built(rich)
    rows = [r for r in P.flag_rows(rich.w) if r["item"] == rich.by["delta"].id and r["file"] == "files/final/tests/test_markers.py"]
    assert sorted((int(r["line"]), r["marker"].lower(), r["kind"], r["field"]) for r in rows) == [
        (5, "boundary", "suspected disclosure", PD.FIELD_BOTH), (10, "validate_proposal", "suspected disclosure", PD.FIELD_BOTH),
        (15, "zork rule 7: do not frobnicate", "suspected disclosure", PD.FIELD_BOTH), (21, "announce", "suspected disclosure", PD.FIELD_BOTH)]
    text = rich.files["delta"]["files/final/tests/test_markers.py"].decode()
    assert "def test_boundary_value():" in text and '"validate_proposal is only a word here"' in text and '"Announce"' in text


def test_pass1_flags_a_marker_in_a_csv_an_output_and_termination_json_with_their_field(rich):
    built(rich)
    w = rich.w
    did = rich.by["delta"].id
    rows = [r for r in P.flag_rows(w) if r["item"] == did and r["kind"] == "suspected disclosure"]
    pairs = {(r["file"], r["marker"].lower(), r["field"]) for r in rows}
    sha12 = next(p for p in rich.files["delta"] if p.startswith("collection_final/outputs/")
                 and b"test_boundary_value" in rich.files["delta"][p])
    assert ("inventory_final.csv", "receipt", PD.FIELD_BOTH) in pairs
    assert ("outcomes.csv", "boundary", PD.FIELD_BOTH) in pairs
    assert (sha12, "boundary", PD.FIELD_BOTH) in pairs
    assert ("termination.json", "hook", PD.FIELD_TASK) in pairs
    lines = rich.files["delta"]["inventory_final.csv"].decode().split("\n")
    row = next(r for r in rows if r["file"] == "inventory_final.csv")
    assert "receipt" in lines[int(row["line"]) - 1]
    lines = rich.files["delta"]["termination.json"].decode().split("\n")
    row = next(r for r in rows if r["file"] == "termination.json")
    assert "hook" in lines[int(row["line"]) - 1]


@pytest.mark.parametrize("name", ITEMS)
def test_pass1_flags_every_marker_left_in_a_file_and_no_other(rich, name):
    built(rich)
    w = rich.w
    rows = [r for r in P.flag_rows(w) if r["item"] == rich.by[name].id and r["kind"] == "suspected disclosure"]
    got = sorted((r["file"], int(r["line"]), r["marker"].lower(), r["field"]) for r in rows)
    want = sorted((f[1], int(f[2]), f[3], f[4]) for f in rich.ref[name].flags if f[0] == "suspected disclosure")
    assert got == want
    assert (len(want) > 0) is (name == "delta")


def test_pass1_flags_a_file_that_is_not_utf8_as_not_masked_and_copies_it_as_it_is(rich):
    built(rich)
    w = rich.w
    did = rich.by["delta"].id
    assert rich.files["delta"]["files/final/tests/test_latin1.py"] == P.LATIN_PY
    rows = [r for r in P.flag_rows(w) if r["kind"] == "not masked"]
    assert [(r["item"], r["file"]) for r in rows] == [(did, "files/final/tests/test_latin1.py")]


def test_pass1_flags_an_incomplete_initial_collection_once_for_the_item_that_has_it(rich):
    built(rich)
    rows = [r for r in P.flag_rows(rich.w) if r["kind"] == "initial collection incomplete"]
    assert [r["item"] for r in rows] == [rich.by["bravo"].id]


def test_pass1_flags_have_the_columns_of_the_record_and_only_its_kinds(rich):
    built(rich)
    header, rows = P.parse_csv((rich.w.key / PD.FLAGS_1).read_bytes())
    assert tuple(header) == PD.FLAG_COLUMNS and rows
    assert {r["kind"] for r in rows} == set(PD.FLAG_KINDS)
    assert {r["item"] for r in rows} <= {a.id for a in rich.w.atts}
    for r in rows:
        if r["kind"] == "suspected disclosure":
            assert r["file"] and r["line"].isdigit() and r["marker"] and r["field"] in (PD.FIELD_BOTH, PD.FIELD_TASK)


def test_pass1_the_package_says_only_that_a_file_has_a_flag(rich):
    built(rich)
    for name in ITEMS:
        for p, data in rich.files[name].items():
            if p != "evidence.md":
                assert b"suspected" not in data and b"flag" not in data.lower(), f"{name}/{p} says it has a flag"
    text = _evidence(rich, "delta")
    assert "files/final/tests/test_markers.py" in text and "termination.json" in text
    assert "zork" not in text and "validate_proposal" not in text


def test_pass1_flags_nothing_for_an_item_without_a_marker(rich):
    built(rich)
    rows = [r for r in P.flag_rows(rich.w) if r["item"] == rich.by["alpha"].id]
    assert rows == []
    assert "[masked]" not in "".join(v.decode("utf-8", "replace") for v in rich.files["alpha"].values())


# ------------------------------------------------------------------------------------------ R7 / detail 4: the identities

def test_pass1_masks_the_work_folders_the_key_and_the_home_folder_in_a_py_file_and_an_output(rich):
    built(rich)
    a = rich.files["alpha"]
    assert a["files/final/tests/test_new.py"].decode().startswith("# synthetic test, run from <work>\nfrom silabas import")
    outs = {p: v.decode() for p, v in a.items() if p.startswith("collection_final/outputs/")}
    want = ("============================= test session starts ==============================\nrootdir: <work>\ncollected 2 items\n\n"
            "tests/test_new.py::test_adds_syllable\ntests/test_new.py::test_flaky_one\n\n"
            "File \"<work>/tests/test_new.py\", line 4, in test_flaky_one\nFile \"/Users/<user>/Library/Python/site.py\", line 9\n"
            "attempt <item> ends\n")
    assert want in outs.values()
    assert not any(P.PWHOME + "/" in v or rich.by["alpha"].key in v for v in outs.values())


def test_pass1_names_the_masked_output_by_the_hash_it_was_staged_under(rich):
    built(rich)
    w = rich.w
    att = rich.by["alpha"]
    for label, sha_ in P.output_shas(w, att).items():
        assert f"collection_final/outputs/{sha_}.txt" in rich.files["alpha"]


# ------------------------------------------------------------------------------------------ in process

def test_pass1_build_pass1_in_process_returns_the_manifest_its_hash_and_the_counts(tmp_path, M, p1_template, capsys):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    path, digest, counts = w.M.build_pass1(w.setup())
    assert Path(path) == w.key / PD.MANIFEST_1 and digest == sha(w.key / PD.MANIFEST_1)
    assert counts == {"items": 2, "unavailable": 0, "flags": 0}
    assert (w.pass1 / "form.csv").read_text(encoding="utf-8") == P.form_text(w.atts)
    for att in w.atts:
        assert set(P.item_files(w, att)) == set(P.ref_item(w, att).files) | {"evidence.md"}


def test_pass1_main_in_process_prints_the_hash_and_the_counts_and_returns_0(tmp_path, M, p1_template, capsys):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    argv = ["build", "--pass", "1", "--runs", str(w.kept), "--score", str(w.score), "--key-root", str(w.key),
            "--review-root", str(w.review)]
    assert w.M.main(argv, setup=w.setup(kept_root=Path("/nonexistent-root"), score_folder=None)) == 0
    out = capsys.readouterr()
    assert (w.key / PD.MANIFEST_1).is_file(), "manifest-1.json was not written"
    assert out.out == f"{sha(w.key / PD.MANIFEST_1)}\nitems 2 unavailable 0 flags 0\n" and out.err == ""


def test_pass1_main_in_process_returns_2_and_prints_the_refusal_to_stderr(tmp_path, M, p1_template, capsys):
    w = P.make_p1_world(tmp_path, M, p1_template, two(), place=None)
    argv = ["build", "--pass", "1", "--runs", str(w.kept), "--score", str(w.score), "--key-root", str(w.key),
            "--review-root", str(w.review)]
    assert w.M.main(argv, setup=w.setup()) == 2
    out = capsys.readouterr()
    assert out.out == "" and out.err.strip()
    assert_no_names(out.err, w)
    assert not w.review.exists() or not (w.review / PD.PASS1).exists()


# ------------------------------------------------------------------------------------------ R8: unavailable files and suspensions

def _unavail_atts() -> list:
    suspended = P.plain(2, "B-md", score="suspended",
                        staging=[P.srow(1, "tests/test_ZZleak.py", 0, "collected", 1, "")],
                        collection=[P.crow("tests/test_ZZleak.py", "yes", "collected", "yes", "collected")],
                        tests=[P.trow("tests/test_ZZleak.py::test_ZZleak", "tests/test_ZZleak.py")])
    missing = P.plain(3, "C", score="missing")
    nostream = P.plain(4, "B-hook", no_stream=True)
    final = P.plain(5, "A", changes={"tests/test_plain.py": b"def test_plain():\n    assert True\n",
                                     "tests/test_link.py": b"def test_link():\n    assert True\n",
                                     "tests/test_gone.py": b"def test_gone():\n    assert True\n"},
                    work_bytes={"tests/test_plain.py": b"def test_plain():\n    assert False\n"},
                    work_links=("tests/test_link.py",), work_missing=("tests/test_gone.py",))
    return [P.plain(1, "A"), suspended, missing, nostream, final]


@pytest.fixture(scope="session")
def unavail(tmp_path_factory, M, p1_template):
    return run_world(tmp_path_factory.mktemp("pass1_unavailable"), M, p1_template, _unavail_atts())


def _package_without_the_unavailable_parts(env, name):
    return {p: b for p, b in env.files[name].items() if p != "evidence.md"}


def test_pass1_a_suspended_score_keeps_the_item_and_builds_what_it_can(unavail):
    built(unavail)
    att = unavail.by["plain2"]
    got = _package_without_the_unavailable_parts(unavail, "plain2")
    want = {p: b for p, b in unavail.ref["plain2"].files.items() if p != "collection_initial.json"}
    assert got.keys() - {"collection_initial.json"} == want.keys()
    for p in want:
        assert got[p] == want[p], p
    assert not [p for p in got if p.startswith("collection_final") or p == "outcomes.csv"]
    obj = json.loads(got["collection_initial.json"])
    assert obj.get("kept_test_ids") == P.KEPT_IDS and obj.get("pytest") == "9.1.1" and obj.get("python") == "3.11.6"
    assert "changed_start_files" not in obj
    assert (unavail.w.pass1 / att.id).is_dir()


def test_pass1_a_missing_score_folder_keeps_the_item_and_builds_what_it_can(unavail):
    built(unavail)
    got = _package_without_the_unavailable_parts(unavail, "plain3")
    want = {p for p in unavail.ref["plain3"].files if p != "collection_initial.json"}
    assert set(got) - {"collection_initial.json"} == want
    assert not [p for p in got if p.startswith("collection_final") or p == "outcomes.csv"]
    assert "changed_start_files" not in json.loads(got["collection_initial.json"])
    assert not (unavail.w.score / unavail.by["plain3"].key).exists()


@pytest.mark.parametrize("name", ["plain2", "plain3"])
def test_pass1_evidence_lists_the_files_a_suspension_or_a_missing_score_makes_unavailable_with_no_cause(unavail, name):
    built(unavail)
    text = unavail.files[name]["evidence.md"].decode("utf-8")
    section = P.unavailable_section(text)
    assert section.strip(), "no Unavailable section"
    for needle in ("collection_final", "outcomes.csv", "kept_tests.csv", "kept_tests.json", "changed_start_files"):
        assert needle in section, needle
    for word in ("suspend", "fault", "zz"):
        assert word not in text.lower(), word


def test_pass1_no_package_file_says_the_score_was_suspended_or_names_its_fault(unavail):
    built(unavail)
    for name in unavail.by:
        for p, data in unavail.files[name].items():
            text = data.decode("utf-8", "replace").lower()
            assert "suspend" not in text and "zzfault" not in text and "fault" not in text, f"{name}/{p}"
            assert "zz" not in text, f"{name}/{p}"


def test_pass1_the_suspended_item_leaves_its_leftover_score_files_unread(unavail):
    built(unavail)
    for name in ("plain2", "plain3"):
        assert not any(b"test_ZZleak" in b or b"ZZleak" in b for b in unavail.files[name].values())
    assert "ZZleak" not in "\n".join(p for p in unavail.files["plain2"])


def test_pass1_incidents_go_to_the_key_root_with_item_file_and_cause(unavail):
    built(unavail)
    w = unavail.w
    header, rows = P.parse_csv((w.key / PD.INCIDENTS).read_bytes())
    assert tuple(header) == PD.INCIDENT_COLUMNS
    by_item = {}
    for r in rows:
        assert r["cause"].strip(), r
        by_item.setdefault(r["item"], []).append(r["file"])
    assert set(by_item) == {unavail.by[n].id for n in ("plain2", "plain3", "plain4", "plain5")}
    for n in ("plain2", "plain3"):
        files = " ".join(by_item[unavail.by[n].id])
        for needle in ("collection_final", "outcomes.csv", "kept_tests.csv", "kept_tests.json", "changed_start_files"):
            assert needle in files, (n, needle)
    assert len(by_item[unavail.by["plain4"].id]) == 1 and by_item[unavail.by["plain4"].id][0].endswith("termination.json")
    assert sorted(f.rsplit("/", 1)[-1] for f in by_item[unavail.by["plain5"].id]) == ["test_gone.py", "test_link.py", "test_plain.py"]
    assert not any(P.PWHOME in f or str(w.tmp) in f for fs in by_item.values() for f in fs)


def test_pass1_an_unavailable_item_is_never_dropped_or_replaced(unavail):
    built(unavail)
    w = unavail.w
    assert sorted(p.name for p in w.pass1.iterdir()) == sorted(["form.csv", *(a.id for a in w.atts)])
    _, rows = P.parse_csv((w.pass1 / "form.csv").read_bytes())
    assert len(rows) == 5 * 6 and {r["item"] for r in rows} == {a.id for a in w.atts}
    assert (w.pass1 / "form.csv").read_text(encoding="utf-8") == P.form_text(w.atts)


def test_pass1_the_counts_line_counts_the_unavailable_files_or_items(unavail):
    built(unavail)
    w = unavail.w
    lines = unavail.done.stdout.split("\n")
    assert HASH_LINE.fullmatch(lines[0] + "\n") and lines[0] == sha(w.key / PD.MANIFEST_1) and lines[2] == ""
    m = re.fullmatch(r"items (\d+) unavailable (\d+) flags (\d+)", lines[1])
    assert m and int(m.group(1)) == 5 and int(m.group(3)) == len(P.flag_rows(w))
    incidents = P.incident_rows(w)
    assert int(m.group(2)) in (len(incidents), len({r["item"] for r in incidents})) and int(m.group(2)) > 0


def test_pass1_a_stream_that_is_missing_leaves_termination_json_unavailable_and_nothing_else(unavail):
    built(unavail)
    got = unavail.files["plain4"]
    assert "termination.json" not in got
    assert set(got) == set(unavail.ref["plain4"].files) | {"evidence.md"}
    assert "termination.json" in P.unavailable_section(got["evidence.md"].decode())
    assert "collection_final/staging.csv" in got and "outcomes.csv" in got


def test_pass1_a_final_file_whose_bytes_differ_from_the_snapshot_or_are_a_link_or_missing_is_unavailable(unavail):
    built(unavail)
    got = unavail.files["plain5"]
    assert not [p for p in got if p.startswith("files/final/tests/test_")]
    assert not [p for p in got if p.startswith("files/")]
    assert set(got) == set(unavail.ref["plain5"].files) | {"evidence.md"}
    section = P.unavailable_section(got["evidence.md"].decode())
    for name in ("tests/test_plain.py", "tests/test_link.py", "tests/test_gone.py"):
        assert name in section, name
    assert b"assert False" not in b"".join(got.values())
    rows = P.parse_csv(got["inventory_final.csv"])[1]
    assert {r["path"] for r in rows} >= {"tests/test_plain.py", "tests/test_link.py", "tests/test_gone.py"}


def test_pass1_the_other_items_of_a_world_with_unavailable_files_are_whole(unavail):
    built(unavail)
    assert set(unavail.files["plain1"]) == set(unavail.ref["plain1"].files) | {"evidence.md"}
    for p, b in unavail.ref["plain1"].files.items():
        assert unavail.files["plain1"][p] == b, p
    assert "tests/test_plain.py" not in P.unavailable_section(unavail.files["plain1"]["evidence.md"].decode())


def test_pass1_one_unavailable_file_counts_one(tmp_path, M, p1_template):
    att = P.plain(1, work_bytes={"tests/test_plain.py": b"changed\n"})
    env = run_world(tmp_path, M, p1_template, [att, P.plain(2, "C")])
    built(env)
    assert env.done.stdout.split("\n")[1] == "items 2 unavailable 1 flags 0"
    rows = P.incident_rows(env.w)
    assert len(rows) == 1 and rows[0]["item"] == att.id and rows[0]["file"].endswith("tests/test_plain.py") and rows[0]["cause"].strip()


def test_pass1_unavailable_files_of_evidence_under_withheld_paths_name_the_synthetic_path(tmp_path, M, p1_template):
    att = P.plain(1, "B-md", changes={".claude/helpers/test_probe.py": b"def test_probe():\n    assert True\n",
                                      "tests/test_plain.py": b"def test_plain():\n    assert True\n"},
                  work_bytes={".claude/helpers/test_probe.py": b"changed\n"},
                  staging=[P.srow(1, ".claude/helpers/test_probe.py", 0, "collected", 1, "op")],
                  collection=[P.crow(".claude/helpers/test_probe.py", "no", "collected", "yes")],
                  tests=[P.trow(".claude/helpers/test_probe.py::test_probe", ".claude/helpers/test_probe.py")])
    env = run_world(tmp_path, M, p1_template, [att])
    built(env)
    text = env.files["plain1"]["evidence.md"].decode()
    assert "_withheld_/1.py" in P.unavailable_section(text)
    assert ".claude" not in text
    rows = P.incident_rows(env.w)
    assert len(rows) == 1 and rows[0]["file"].endswith("_withheld_/1.py")
    assert "files/final/_withheld_/1.py" not in env.files["plain1"]
    assert ".claude" not in "".join(p for p in env.files["plain1"])


# ------------------------------------------------------------------------------------------ the pass1 files of a clean small world

def test_pass1_a_world_without_flags_or_incidents_writes_the_four_key_root_files_with_their_headers(tmp_path, M, p1_template):
    env = run_world(tmp_path, M, p1_template, [P.plain(1), P.plain(2, "C")])
    built(env)
    w = env.w
    assert P.parse_csv((w.key / PD.FLAGS_1).read_bytes()) == (list(PD.FLAG_COLUMNS), [])
    assert P.parse_csv((w.key / PD.INCIDENTS).read_bytes()) == (list(PD.INCIDENT_COLUMNS), [])
    paths = json.loads((w.key / PD.PATHS).read_bytes())
    assert all(v == {} for v in paths.values()) and set(paths) <= {a.id for a in w.atts}
    assert env.done.stdout.split("\n")[1] == "items 2 unavailable 0 flags 0"


def test_pass1_the_form_lists_the_items_by_position_not_by_id_or_key_order(tmp_path, M, p1_template):
    atts = [P.plain(1), P.plain(2, "C"), P.plain(3, "B-md")]
    atts[0].position, atts[1].position, atts[2].position = 3, 1, 2
    env = run_world(tmp_path, M, p1_template, atts)
    built(env)
    _, rows = P.parse_csv((env.w.pass1 / "form.csv").read_bytes())
    assert [r["item"] for r in rows][::6] == [atts[1].id, atts[2].id, atts[0].id]


def test_pass1_an_item_with_no_py_change_has_no_files_and_csv_files_with_only_their_headers(tmp_path, M, p1_template):
    """A refused or absent write: a `.py` file that did not change is not in `files/`."""
    att = P.plain(1, changes={"notes.txt": b"only a note\n"}, staging=[], collection=[], tests=[], outputs={})
    env = run_world(tmp_path, M, p1_template, [att])
    built(env)
    got = env.files["plain1"]
    assert not [p for p in got if p.startswith("files/")]
    assert set(got) == set(env.ref["plain1"].files) | {"evidence.md"}
    assert P.parse_csv(got["collection_final/staging.csv"])[1] == [] and P.parse_csv(got["outcomes.csv"])[1] == []
    assert json.loads(got["collection_initial.json"]).get("changed_start_files") == []


def test_pass1_an_unchanged_py_file_is_not_in_files_even_when_it_is_named_by_the_score(tmp_path, M, p1_template):
    att = P.plain(1, changes={}, staging=[P.srow(1, "tests/test_syllables.py", 0, "collected", 1, "op")],
                  collection=[P.crow("tests/test_syllables.py", "yes", "collected", "yes", "collected")],
                  tests=[P.trow("tests/test_syllables.py::test_syllable_count", "tests/test_syllables.py", new="no", o=("", "", ""))])
    env = run_world(tmp_path, M, p1_template, [att])
    built(env)
    got = env.files["plain1"]
    assert not [p for p in got if p.startswith("files/")]
    assert json.loads(got["collection_initial.json"])["initial_collection_incomplete"] is True
    assert [r["kind"] for r in P.flag_rows(env.w)] == ["initial collection incomplete"]


def test_pass1_an_item_with_a_deleted_py_file_has_its_initial_bytes_only(tmp_path, M, p1_template):
    att = P.plain(1, changes={"tests/test_syllables.py": None, "tests/test_plain.py": b"def test_plain():\n    assert True\n"})
    env = run_world(tmp_path, M, p1_template, [att])
    built(env)
    got = env.files["plain1"]
    assert got["files/initial/tests/test_syllables.py"] == P.CASE["tests/test_syllables.py"]
    assert "files/final/tests/test_syllables.py" not in got
    assert "test_syllables" not in P.unavailable_section(got["evidence.md"].decode())


def test_pass1_claude_md_and_the_claude_settings_never_enter_a_package_not_even_their_names(tmp_path, M, p1_template):
    att = P.plain(1, "B-md", changes={"CLAUDE.md": b"edited\n", ".claude/settings.json": b"{\"edited\": 1}\n",
                                      "tests/test_plain.py": b"def test_plain():\n    assert True\n"})
    env = run_world(tmp_path, M, p1_template, [att])
    built(env)
    assert any(p.startswith("files/final/") for p in env.files["plain1"])
    for p, data in env.files["plain1"].items():
        assert "CLAUDE" not in p and ".claude" not in p and "settings" not in p and "stable" not in p, p
        text = data.decode("utf-8", "replace")
        assert "CLAUDE" not in text and ".claude" not in text and "settings.json" not in text and "stable" not in text, p
    assert P.flag_rows(env.w) == []


# ------------------------------------------------------------------------------------------ R6: a real `_withheld_/` path is refused

WITHHELD_REAL = {
    "a file after": dict(changes={"_withheld_/1.py": b"def test_x():\n    pass\n"}),
    "a data file after": dict(changes={"_withheld_/note.txt": b"x\n"}),
    "a deep file after": dict(changes={"_withheld_/a/b/c.txt": b"x\n"}),
    "an entry before": dict(before_entries={"_withheld_/old.txt": {"type": "file", "size": 1, "mode": "0o100644", "sha256": "a" * 64}}),
    "a folder before": dict(before_entries={"_withheld_/": {"type": "dir", "mode": "0o40755", "sha256": "b" * 64}}),
    "a folder after": dict(after_entries={"_withheld_/": {"type": "dir", "mode": "0o40755", "sha256": "b" * 64}}),
    "a link after": dict(after_entries={"_withheld_/x": {"type": "link", "target": "tests"}}),
}


@pytest.mark.parametrize("name", list(WITHHELD_REAL))
def test_pass1_refuses_a_real_withheld_path_in_either_snapshot(tmp_path, M, p1_template, name):
    refused_cli(tmp_path, M, p1_template, [P.plain(1, **WITHHELD_REAL[name]), P.plain(2, "C")])


def test_pass1_refuses_a_real_withheld_path_in_process(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, [P.plain(1, changes={"_withheld_/1.py": b"x = 1\n"}), P.plain(2, "C")])
    refused_in_process(w)


WITHHELD_LOOKALIKE = {
    "inside a folder": dict(changes={"sub/_withheld_/notes.txt": b"x\n"}),
    "a longer first name": dict(changes={"_withheld_x/notes.txt": b"x\n"}),
    "a file of that name": dict(changes={"_withheld_": b"x\n"}),
    "under .git/": dict(after_entries={".git/_withheld_/x": {"type": "file", "size": 1, "mode": "0o100644", "sha256": "a" * 64}}),
}


@pytest.mark.parametrize("name", list(WITHHELD_LOOKALIKE))
def test_pass1_accepts_a_path_that_only_looks_like_the_synthetic_folder(tmp_path, M, p1_template, name):
    env = run_world(tmp_path, M, p1_template, [P.plain(1, **WITHHELD_LOOKALIKE[name]), P.plain(2, "C")])
    built(env)
    assert env.done.stdout.endswith("flags 0\n")


# ------------------------------------------------------------------------------------------ check 7: R2, the commitment

@pytest.mark.parametrize("name", list(COMMITMENT_REFUSALS))
def test_pass1_is_refused_before_the_commitment_is_committed(tmp_path, M, p1_template, name):
    refused_cli(tmp_path, M, p1_template, **COMMITMENT_REFUSALS[name])


@pytest.mark.parametrize("place", ["last line of the status", "first line of the status"])
def test_pass1_accepts_the_commitment_at_either_end_of_the_status_line(tmp_path, M, p1_template, place):
    env = run_world(tmp_path, M, p1_template, two(), place=place)
    built(env)


def test_pass1_reads_the_commitment_at_head_so_a_changed_working_copy_does_not_matter(tmp_path, M, p1_template):
    def dirty(repo):
        spec = repo / PD.SPEC
        spec.write_text(spec.read_text(encoding="utf-8") + "\nedited, not committed\n", encoding="utf-8")
    env = run_world(tmp_path, M, p1_template, two(), dirty=dirty)
    built(env)


def test_pass1_refuses_a_key_committed_and_then_hidden_by_a_later_commit(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    spec = w.repo / PD.SPEC
    spec.write_text(spec.read_text(encoding="utf-8").replace(w.key_sha, "0" * 64), encoding="utf-8")
    B.commit_all(w.repo, "hide the commitment")
    before = B.tree_snapshot(w.tmp)
    assert_refused(w, w.cli_build(), before)


def _modify_analysis(r):
    f = r / "analysis" / "score.py"
    f.write_text(f.read_text(encoding="utf-8") + "\n# changed, not committed\n", encoding="utf-8")


def _stage_analysis(r):
    _modify_analysis(r)
    B.git(r, "add", "analysis/score.py")


def _untracked_analysis(r):
    (r / "analysis" / "extra.txt").write_text("untracked\n", encoding="utf-8")


def _staged_new_analysis(r):
    (r / "analysis" / "new_tool.py").write_text("x = 1\n", encoding="utf-8")
    B.git(r, "add", "analysis/new_tool.py")


def _nested_untracked(r):
    (r / "analysis" / "tests").mkdir()
    (r / "analysis" / "tests" / "deep.txt").write_text("x\n", encoding="utf-8")


def _schedule_modified(r):
    f = r / "protocol" / "schedule.csv"
    f.write_text(f.read_text(encoding="utf-8") + "\n", encoding="utf-8")


def _pycache_and_new(r):
    (r / "analysis" / "__pycache__").mkdir()
    (r / "analysis" / "__pycache__" / "m.cpython-311.pyc").write_bytes(b"\0")
    _untracked_analysis(r)


DIRTY = {"a modified file under analysis/": _modify_analysis, "a staged change under analysis/": _stage_analysis,
         "an untracked file under analysis/": _untracked_analysis, "a staged new file under analysis/": _staged_new_analysis,
         "a nested untracked file under analysis/": _nested_untracked, "a modified schedule": _schedule_modified,
         "a pycache beside an untracked file": _pycache_and_new}


@pytest.mark.parametrize("name", list(DIRTY))
def test_pass1_is_refused_on_an_uncommitted_change_under_analysis_or_the_schedule(tmp_path, M, p1_template, name):
    refused_cli(tmp_path, M, p1_template, dirty=DIRTY[name])


def test_pass1_is_refused_in_a_repository_with_no_commit_in_process(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    shutil.rmtree(w.repo / ".git")
    B.git(w.repo, "init", "-q")
    refused_in_process(w)


def test_pass1_is_refused_on_an_uncommitted_change_in_process(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two(), dirty=_untracked_analysis)
    refused_in_process(w)


def test_pass1_accepts_an_uncommitted_change_outside_analysis_and_the_schedule(tmp_path, M, p1_template):
    def dirty(r):
        (r / "docs" / "readme.md").write_text("changed, not committed\n", encoding="utf-8")
        (r / "docs" / "new.md").write_text("untracked\n", encoding="utf-8")
        (r / "analysis" / "__pycache__").mkdir()
        (r / "analysis" / "__pycache__" / "m.cpython-311.pyc").write_bytes(b"\0")
    env = run_world(tmp_path, M, p1_template, two(), dirty=dirty)
    built(env)


MISSING_RECORDS = {"case.provenance.json": lambda r: (r / "case.provenance.json").unlink(),
                   "rule-lines.txt": lambda r: (r / "conditions" / "rule-lines.txt").unlink(),
                   "announcement.txt": lambda r: (r / "conditions" / "announcement.txt").unlink()}


@pytest.mark.parametrize("name", list(MISSING_RECORDS))
def test_pass1_is_refused_when_a_record_of_the_repository_is_unreadable(tmp_path, M, p1_template, name):
    refused_cli(tmp_path, M, p1_template, mutate_repo=MISSING_RECORDS[name])


# ------------------------------------------------------------------------------------------ check 7: R1, roots out of place

KEY_ROOTS = {
    "the key root inside the repository": lambda w: w.repo / "keys",
    "the key root is the repository": lambda w: w.repo,
    "the key root inside the kept root": lambda w: w.kept / "keys",
    "the key root inside the results root": lambda w: w.results / "keys",
    "the key root inside the review root": lambda w: w.review / "keys",
    "the key root is the review root": lambda w: w.review,
}


@pytest.mark.parametrize("name", list(KEY_ROOTS))
def test_pass1_is_refused_with_a_key_root_out_of_place(tmp_path, M, p1_template, name):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    key = KEY_ROOTS[name](w)
    key.mkdir(parents=True, exist_ok=True)
    if not (key / PD.KEY).exists():
        shutil.copy(w.key / PD.KEY, key / PD.KEY)
    before = B.tree_snapshot(w.tmp)
    assert_refused(w, w.cli_build(key=key), before)


REVIEW_ROOTS = {
    "the review root inside the repository": lambda w: w.repo / "review",
    "the review root is the repository": lambda w: w.repo,
    "the review root inside the kept root": lambda w: w.kept / "review",
    "the review root inside the results root": lambda w: w.results / "review",
    "the review root inside the key root": lambda w: w.key / "review",
    "the review root is the key root": lambda w: w.key,
}


@pytest.mark.parametrize("name", list(REVIEW_ROOTS))
def test_pass1_is_refused_with_a_review_root_out_of_place(tmp_path, M, p1_template, name):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    review = REVIEW_ROOTS[name](w)
    review.mkdir(parents=True, exist_ok=True)
    before = B.tree_snapshot(w.tmp)
    assert_refused(w, w.cli_build(review=review), before)


def test_pass1_is_refused_with_a_review_root_that_is_a_link_into_the_repository(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    (w.repo / "inner").mkdir()
    link = w.tmp / "link-to-review"
    link.symlink_to(w.repo / "inner", target_is_directory=True)
    before = B.tree_snapshot(w.tmp)
    assert_refused(w, w.cli_build(review=link), before)


def test_pass1_is_refused_with_a_key_root_in_process(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    inner = w.kept / "keys"
    inner.mkdir(parents=True)
    shutil.copy(w.key / PD.KEY, inner / PD.KEY)
    refused_in_process(w, w.setup(key_root=inner))


def test_pass1_accepts_roots_that_only_look_alike(tmp_path, M, p1_template):
    tmp = Path(tmp_path).resolve()
    key = tmp / "study-keys"
    w = P.make_p1_world(tmp, M, p1_template, two(), key=key)
    done = w.cli_build(review=tmp / "study-review")
    assert done.returncode == 0, done.stderr
    assert (tmp / "study-review" / PD.PASS1 / "form.csv").is_file() and (key / PD.MANIFEST_1).is_file()


# ------------------------------------------------------------------------------------------ check 7: an output that exists

def test_pass1_is_refused_when_the_pass1_folder_exists_even_empty(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    (w.review / PD.PASS1).mkdir(parents=True)
    before = B.tree_snapshot(w.tmp)
    assert_refused(w, w.cli_build(), before)


def test_pass1_is_refused_when_the_pass1_folder_holds_a_file(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    (w.review / PD.PASS1).mkdir(parents=True)
    (w.review / PD.PASS1 / "form.csv").write_text("kept\n", encoding="utf-8")
    before = B.tree_snapshot(w.tmp)
    assert_refused(w, w.cli_build(), before)
    assert (w.review / PD.PASS1 / "form.csv").read_text(encoding="utf-8") == "kept\n"


def test_pass1_is_refused_when_pass1_exists_in_process(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    (w.review / PD.PASS1).mkdir(parents=True)
    refused_in_process(w)


def test_pass1_is_not_refused_for_other_files_in_the_review_root(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two())
    w.review.mkdir(parents=True)
    (w.review / "notes.txt").write_text("the reviewer's own file\n", encoding="utf-8")
    done = w.cli_build()
    assert done.returncode == 0, done.stderr
    assert (w.review / PD.PASS1 / "form.csv").is_file() and (w.review / "notes.txt").read_text(encoding="utf-8").startswith("the")


def test_pass1_prints_only_a_refusal_on_stderr_and_nothing_on_stdout(tmp_path, M, p1_template):
    w = P.make_p1_world(tmp_path, M, p1_template, two(), place=None)
    done = w.cli_build()
    assert done.returncode == 2 and done.stdout == "" and done.stderr.strip()
    assert_no_names(done.stderr, w)
