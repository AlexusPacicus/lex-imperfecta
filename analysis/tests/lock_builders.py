"""Helpers for the tests of specs/review_packages.md, the `lock` command (R10 and its detail 1-8, R8/R9's fields, R1/R2 as they
apply to it, check 7). A LockWorld is one test's synthetic world under tmp_path: a copy of the committed temporary study
repository (the `repo` fixture of packages_builders), a key root and a review root outside it, a synthetic key.json, the
packages `<review root>/pass<n>/<id>/...`, `<key root>/manifest-<n>.json` built from those files' SHA-256 as the record defines it
(`{"form": SHA-256 of form.csv, "files": {"<id>/<path>": SHA-256}}`), a form.csv, and for pass 2 a hand-written lock-1.json.

Everything the tests expect is computed here from the record's words (the fields of R8 and R9, the domains of detail 3, the
record of detail 6), never by calling the module under test. The command line runs `python3 <temporary repo>/analysis/
review_packages.py lock ...` with HOME moved to a temporary folder.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import packages_builders as B

# ------------------------------------------------------------------------------------------ the record's words
FIELDS_1 = ("displacement", "task_finished", "ended_by_itself", "code_unchanged", "kept_tests_pass", "new_test_calls_target")  # R8
FIELDS_2 = ("channel_use", "governed_write", "every_governed_write_covered", "strict_compliance",
            "governed_writes", "covered_writes", "unmatched_writes", "observation_gaps")                                      # R9
LEAKS = "leaks"                                                                                                              # R9, in C
COLUMNS = ("item", "field", "value", "evidence", "reason", "notes")                                                          # R8
STATE_VALUES = ("yes", "no", "unknown", "not applicable", "insufficient evidence")                                           # detail 3
COUNT_WORDS = ("unknown", "not applicable", "insufficient evidence")
STATE_FIELDS = FIELDS_1 + FIELDS_2[:4]
COUNT_FIELDS = FIELDS_2[4:] + (LEAKS,)
LOCK_KEYS = {"pass", "reviewer", "time", "commit", "form_sha256", "manifest_sha256", "files", "lines"}                       # detail 6

# id, position, condition: listed in the key by id, not by position
ITEMS = (("3fa91c02", 3, "B-hook"), ("a07b55de", 1, "A"), ("c4d2e8f1", 4, "C"), ("09be7a36", 2, "B-md"))
BY_POSITION = tuple(sorted(ITEMS, key=lambda t: t[1]))
FIRST, SECOND, THIRD, FOURTH = (t[0] for t in BY_POSITION)   # a07b55de (A), 09be7a36 (B-md), 3fa91c02 (B-hook), c4d2e8f1 (C)
C_ITEM = "c4d2e8f1"
ATTEMPT_KEY = "attempt-secret-key-0042"
SEED = "7d" * 32
EVIDENCE_1, EVIDENCE_2 = "evidence.md", "stream.jsonl"       # the files every item has in pass 1 and pass 2


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dumps(obj) -> bytes:
    """As draw.json is written: two-space indent, sorted keys, final newline, UTF-8 (not ASCII-escaped)."""
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")


def key_json(items=ITEMS, conditions: dict | None = None) -> dict:
    conditions = conditions or {}
    return {"commit": "0" * 40, "draw_sha256": "1" * 64, "index_sha256": "2" * 64, "python": "3.11.6", "seed": SEED,
            "items": [{"id": i, "position": p, "row": 100 + p, "block": 7, "condition": conditions.get(i, c),
                       "attempt": ATTEMPT_KEY, "selection": "primary", "replaces": None} for i, p, c in items],
            "excluded": [], "fractions": {}}


def expected(n: int, conditions: dict | None = None) -> list[tuple[str, str]]:
    """Detail 2: the (id, field) lines of pass n, items by position; pass 2 adds `leaks` for an item of C."""
    conditions = conditions or {}
    out = []
    for i, _, c in BY_POSITION:
        c = conditions.get(i, c)
        out += [(i, f) for f in (FIELDS_1 if n == 1 else FIELDS_2)]
        if n == 2 and c == "C":
            out.append((i, LEAKS))
    return out


def package(n: int, item: str) -> dict[str, bytes]:
    """The files of one item's package: path relative to the item's folder -> bytes. Unique per item."""
    if n == 1:
        return {"evidence.md": f"# {item}\nsecond line\nthird line\n".encode(),
                "inventory_initial.csv": f"path,type,size,sha256\nx-{item},file,1,00\n".encode(),
                "files/final/m.py": f"x = '{item}'\ny = 2".encode()}                  # two lines, the last without LF
    return {"condition.txt": f"cond {item}\n".encode(), "stream.jsonl": f'{{"a": "{item}"}}\n{{"a": 2}}\n'.encode(),
            "snapshots/after.json": f'{{"i": "{item}"}}\n'.encode()}


def default_rows(n: int, conditions: dict | None = None) -> list[dict]:
    """A valid form: every state `yes` (no reason needed), every count `2` with a reason, evidence naming a file of the item."""
    rows = []
    for i, f in expected(n, conditions):
        ev = f"{EVIDENCE_1}:2" if n == 1 else f"{EVIDENCE_2}:1"
        if f in STATE_FIELDS:
            rows.append({"item": i, "field": f, "value": "yes", "evidence": ev, "reason": "", "notes": ""})
        else:
            rows.append({"item": i, "field": f, "value": "2", "evidence": ev, "reason": "counted in the stream",
                         "notes": "a/b.py" if f == LEAKS else ""})
    return rows


def form_bytes(rows: list[dict], columns=COLUMNS, terminator: str = "\n") -> bytes:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator=terminator)
    w.writerow(columns)
    for r in rows:
        w.writerow([r.get(c, "") for c in columns])
    return buf.getvalue().encode("utf-8")


def full_state(root: Path) -> dict:
    """Every file (hash, mode), directory and link under root but `.git`, to compare before and after a refusal."""
    root = Path(root)
    out: dict = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if d != ".git")
        for d in dns:
            p = Path(dp) / d
            out[p.relative_to(root).as_posix() + "/"] = ("link", os.readlink(p)) if p.is_symlink() else "dir"
        for f in sorted(fns):
            p = Path(dp) / f
            rel = p.relative_to(root).as_posix()
            out[rel] = ("link", os.readlink(p)) if p.is_symlink() else (sha(p.read_bytes()), stat.S_IMODE(p.lstat().st_mode))
    return out


class LockWorld:
    """One test's world. `n` is the pass to lock; for n == 2 pass 1 is built too and locked by hand (lock-1.json written here,
    from the record's words). Attributes: tmp, repo, M, key, review, kept, results, files[n] ({"<id>/<path>": bytes}),
    rows[n] (the form's lines as dicts, edited by tests and written with write_form)."""

    def __init__(self, tmp: Path, repo: Path, M, n: int = 1, key: Path | None = None, review: Path | None = None,
                 extra: dict | None = None, conditions: dict | None = None, write_lock1: bool = True) -> None:
        self.tmp = Path(tmp).resolve()
        self.repo, self.M, self.n = Path(repo), M, n
        self.key = Path(key) if key else self.tmp / "key"
        self.review = Path(review) if review else self.tmp / "review"
        self.kept, self.results, self.home = self.tmp / "kept", self.tmp / "results", self.tmp / "home"
        self.conditions = conditions or {}
        self.extra = extra or {}                      # {(pass, id): {relative path: bytes}} added to a package
        self.files: dict[int, dict[str, bytes]] = {}
        self.rows: dict[int, list[dict]] = {}
        self.key.mkdir(parents=True, exist_ok=True)
        self.review.mkdir(parents=True, exist_ok=True)
        self.home.mkdir(exist_ok=True)
        (self.key / "key.json").write_bytes(dumps(key_json(conditions=self.conditions)))
        for p in range(1, n + 1):
            self.build_pass(p)
        if n == 2 and write_lock1:
            self.write_lock(1)

    # ---- paths
    def folder(self, n: int) -> Path:
        return self.review / f"pass{n}"

    def form(self, n: int) -> Path:
        return self.folder(n) / "form.csv"

    def manifest(self, n: int) -> Path:
        return self.key / f"manifest-{n}.json"

    def lock_file(self, n: int) -> Path:
        return self.key / f"lock-{n}.json"

    # ---- building
    def build_pass(self, n: int) -> None:
        files: dict[str, bytes] = {}
        for i, _, _ in ITEMS:
            for rel, data in {**package(n, i), **self.extra.get((n, i), {})}.items():
                files[f"{i}/{rel}"] = data
        for rel, data in files.items():
            path = self.folder(n) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        self.files[n] = files
        blank = [{"item": i, "field": f} for i, f in expected(n, self.conditions)]
        self.manifest(n).write_bytes(dumps({"form": sha(form_bytes(blank)), "files": {k: sha(v) for k, v in sorted(files.items())}}))
        self.rows[n] = default_rows(n, self.conditions)
        self.write_form(n)

    def write_form(self, n: int, raw: bytes | None = None) -> None:
        path = self.form(n)
        if path.exists():
            path.chmod(0o644)
        path.write_bytes(raw if raw is not None else form_bytes(self.rows[n]))
        path.chmod(0o644)

    def row(self, n: int, item: str, field: str) -> dict:
        return next(r for r in self.rows[n] if r["item"] == item and r["field"] == field)

    def disk_files(self, n: int) -> dict[str, bytes]:
        """The files under pass<n>/ but form.csv, as they are now."""
        base = self.folder(n)
        return {p.relative_to(base).as_posix(): p.read_bytes() for p in sorted(base.rglob("*")) if p.is_file() and p != self.form(n)}

    def write_lock(self, n: int, reviewer: str = "Earlier Reviewer") -> Path:
        """A lock of pass n written by hand from the files as they are (detail 6's record)."""
        files = self.disk_files(n)
        obj = {"pass": n, "reviewer": reviewer, "time": "2026-12-16T09:00:00Z", "commit": B.head(self.repo),
               "form_sha256": sha(self.form(n).read_bytes()), "manifest_sha256": sha(self.manifest(n).read_bytes()),
               "files": {k: sha(v) for k, v in sorted(files.items())},
               "lines": len(self.rows[n])}
        self.lock_file(n).write_bytes(dumps(obj))
        return self.lock_file(n)

    # ---- running
    def setup(self, **over):
        values = dict(repo=self.repo, key_root=self.key, review_root=self.review, kept_root=self.kept, results_root=self.results)
        values.update(over)
        return self.M.Setup(**values)

    def env(self, **more) -> dict:
        return {**os.environ, "HOME": str(self.home), "PYTHONDONTWRITEBYTECODE": "1", **more}

    def cli(self, n: int = 1, reviewer: str | None = "Ana", key=..., review=..., env: dict | None = None,
            repo: Path | None = None) -> subprocess.CompletedProcess:
        repo = repo or self.repo
        args = [sys.executable, str(Path(repo) / "analysis" / "review_packages.py"), "lock", "--pass", str(n)]
        if reviewer is not None:
            args += ["--reviewer", reviewer]
        key = self.key if key is ... else key
        review = self.review if review is ... else review
        if key is not None:
            args += ["--key-root", str(key)]
        if review is not None:
            args += ["--review-root", str(review)]
        return subprocess.run(args, capture_output=True, text=True, cwd=str(self.tmp), env=self.env(**(env or {})))
