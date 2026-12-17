"""Regression tests of specs/review_packages.md, `lock` detail 8, for the two behaviours the LEDGER declared untested after the
green of `lock` (2dfe462): "A link under `pass<n>/` is not followed: the package cannot be read and the lock is refused" and
"When the form cannot be made read-only, `lock-<n>.json` is removed and the lock refused". Written by the main session at the
author's request of 17 December 2026, not blind. Synthetic worlds only (lock_builders.LockWorld, under tmp_path); a failing
chmod is simulated by replacing `os.chmod` for the form's path only."""
from __future__ import annotations

import os
import re
import shutil
from pathlib import Path

import pytest

import lock_builders as L
import packages_builders as B
from packages_builders import M, repo, template_repo  # noqa: F401  (fixtures)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC") or REPO / "specs" / "review_packages.md")

SPEC_TEXTS = (
    "A link under `pass<n>/` is not followed: the package cannot be read and the lock is refused.",
    "When the form cannot be made read-only, `lock-<n>.json` is removed and the lock refused.",
)
UNREADABLE = "cannot be read"          # the record's words for a package with a link


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


@pytest.fixture
def mk(tmp_path, repo, M):
    def make(n: int = 1, **kw) -> L.LockWorld:
        return L.LockWorld(tmp_path, repo, M, n=n, **kw)
    return make


def refuse(w: L.LockWorld, n: int | None = None) -> str:
    """lock refuses, and every file, link and mode under the test's folder is as it was; returns the message."""
    before = L.full_state(w.tmp)
    with pytest.raises(w.M.Refused) as raised:
        w.M.lock(w.setup(), n or w.n, "Ana")
    assert L.full_state(w.tmp) == before, "a refusal wrote or changed something"
    return str(raised.value)


def first_file(w: L.LockWorld, n: int) -> str:
    return sorted(w.files[n])[0]


def replace_by_link(w: L.LockWorld, path: Path) -> Path:
    """`path` (a file or a folder) becomes a link to an identical copy outside the pass folders; returns the copy."""
    copy = w.tmp / "elsewhere" / path.name
    copy.parent.mkdir(exist_ok=True)
    if path.is_dir():
        shutil.copytree(path, copy)
        shutil.rmtree(path)
    else:
        shutil.copy2(path, copy)
        path.unlink()
    path.symlink_to(copy)
    return copy


def failing_chmod(monkeypatch, target: Path) -> list:
    """`os.chmod` raises PermissionError for `target` and works for anything else; returns the calls on `target`."""
    real, calls = os.chmod, []

    def chmod(path, mode, *args, **kwargs):
        if Path(os.fsdecode(path)).resolve() == target.resolve():
            calls.append(mode)
            raise PermissionError(13, "Permission denied (simulated)", os.fsdecode(path))
        return real(path, mode, *args, **kwargs)

    monkeypatch.setattr(os, "chmod", chmod)
    return calls


def test_lock_regression_data_matches_the_spec():
    spec = norm(SPEC.read_text(encoding="utf-8"))
    for text in SPEC_TEXTS:
        assert norm(text) in spec, text[:90]


# ------------------------------------------------------------------------------------------ links under pass<n>/

def test_lock_regression_a_package_file_replaced_by_a_link_to_an_identical_copy_is_refused(mk):
    w = mk(1)
    replace_by_link(w, w.folder(1) / first_file(w, 1))
    assert UNREADABLE in refuse(w)
    assert not w.lock_file(1).exists()


def test_lock_regression_a_dangling_link_in_an_item_folder_is_refused(mk):
    w = mk(1)
    item = L.BY_POSITION[0][0]
    (w.folder(1) / item / "dangling.txt").symlink_to(w.tmp / "nowhere" / "dangling.txt")
    assert UNREADABLE in refuse(w)


def test_lock_regression_an_item_folder_replaced_by_a_link_to_an_identical_copy_is_refused(mk):
    w = mk(1)
    item = L.BY_POSITION[1][0]
    replace_by_link(w, w.folder(1) / item)
    assert UNREADABLE in refuse(w)


def test_lock_regression_a_link_to_a_folder_added_inside_an_item_is_refused(mk):
    w = mk(1)
    item = L.BY_POSITION[0][0]
    outside = w.tmp / "elsewhere" / "folder"
    outside.mkdir(parents=True)
    (outside / "x.txt").write_bytes(b"x\n")
    (w.folder(1) / item / "linked").symlink_to(outside, target_is_directory=True)
    assert UNREADABLE in refuse(w)


def test_lock_regression_an_empty_folder_linked_inside_an_item_is_refused(mk):
    w = mk(1)
    item = L.BY_POSITION[2][0]
    outside = w.tmp / "elsewhere" / "empty"
    outside.mkdir(parents=True)
    (w.folder(1) / item / "linked").symlink_to(outside, target_is_directory=True)
    assert UNREADABLE in refuse(w)


def test_lock_regression_the_form_replaced_by_a_link_to_an_identical_copy_is_refused_and_its_target_keeps_its_mode(mk):
    w = mk(1)
    copy = replace_by_link(w, w.form(1))
    mode = copy.stat().st_mode
    assert UNREADABLE in refuse(w)
    assert copy.stat().st_mode == mode
    assert not w.lock_file(1).exists()


def test_lock_regression_pass_2_with_a_link_in_its_package_is_refused_and_lock_1_is_kept(mk):
    w = mk(2)
    lock1 = w.lock_file(1).read_bytes()
    replace_by_link(w, w.folder(2) / first_file(w, 2))
    assert UNREADABLE in refuse(w, 2)
    assert w.lock_file(1).read_bytes() == lock1 and not w.lock_file(2).exists()


@pytest.mark.parametrize("what", ["a package file", "an item folder", "the form"])
def test_lock_regression_lock_holds_refuses_once_a_link_replaces_what_was_locked(mk, what):
    w = mk(1)
    w.M.lock(w.setup(), 1, "Ana")
    w.M.lock_holds(w.setup(), 1)
    target = {"a package file": w.folder(1) / first_file(w, 1), "an item folder": w.folder(1) / L.BY_POSITION[0][0],
              "the form": w.form(1)}[what]
    if what == "the form":
        target.chmod(0o644)
    replace_by_link(w, target)
    if what == "the form":
        (w.tmp / "elsewhere" / "form.csv").chmod(0o444)
    with pytest.raises(w.M.Refused):
        w.M.lock_holds(w.setup(), 1)


def test_lock_regression_pass_2_refuses_when_a_link_replaced_a_file_of_locked_pass_1(mk):
    w = mk(2)
    replace_by_link(w, w.folder(1) / first_file(w, 1))
    refuse(w, 2)
    assert not w.lock_file(2).exists()


# ------------------------------------------------------------------------------------------ a form that cannot be made read-only

def test_lock_regression_a_form_that_cannot_be_made_read_only_removes_the_lock_and_refuses(mk, monkeypatch):
    w = mk(1)
    calls = failing_chmod(monkeypatch, w.form(1))
    refuse(w)
    assert calls, "lock never tried to make the form read-only"
    assert not w.lock_file(1).exists()
    assert sorted(p.name for p in w.key.iterdir()) == ["key.json", "manifest-1.json"]


def test_lock_regression_pass_2_with_a_form_that_cannot_be_made_read_only_keeps_lock_1_and_leaves_no_lock_2(mk, monkeypatch):
    w = mk(2)
    lock1 = w.lock_file(1).read_bytes()
    calls = failing_chmod(monkeypatch, w.form(2))
    refuse(w, 2)
    assert calls
    assert w.lock_file(1).read_bytes() == lock1 and not w.lock_file(2).exists()


def test_lock_regression_the_command_exits_2_with_nothing_on_stdout_when_the_form_cannot_be_made_read_only(mk, monkeypatch,
                                                                                                          capsys):
    w = mk(1)
    failing_chmod(monkeypatch, w.form(1))
    before = L.full_state(w.tmp)
    code = w.M.main(["lock", "--pass", "1", "--reviewer", "Ana"], setup=w.setup())
    out = capsys.readouterr()
    assert code == 2 and out.out == "" and out.err.strip()
    assert L.full_state(w.tmp) == before


def test_lock_regression_after_a_failed_chmod_a_later_lock_succeeds(mk, monkeypatch):
    w = mk(1)
    failing_chmod(monkeypatch, w.form(1))
    refuse(w)
    monkeypatch.undo()
    path, digest, lines = w.M.lock(w.setup(), 1, "Ana")
    assert path == w.lock_file(1) and lines == len(w.rows[1])
    assert w.form(1).stat().st_mode & 0o777 == 0o444
