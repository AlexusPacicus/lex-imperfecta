"""Helpers for the tests of specs/review_packages.md, the `verify` command (test_spec_verify.py): R12 and `verify` in detail (items 1-3),
R1 and R2 as they apply to it, I1, I3 and check 7 of section 8 ("join and verify refused before both"; "`verify` detects a changed key").

A VerifyWorld is one test's synthetic world under tmp_path: a committed temporary study repository (analysis/review_packages.py, the
schedule with rows 4001-4080 and blocks 701-720 so that a refusal naming a row or a block shows, and a copy of the record), a key root
and a review root outside it, a kept root under a temporary home folder holding a synthetic `index.csv`, a `draw.json` as `draw` writes it
(its SHA-256 committed in the record's status line), a `key.json` as `select` writes it (its SHA-256 committed in the status line as the
commitment), later commits, and both passes' packages, forms and manifests with `lock-<n>.json` written by hand from `lock` detail 6 and 7
(a lock that holds; `lock-1.json`'s `commit` a commit after the commitment, as `lock` records HEAD).

The key is written here, not by `select`: every expected value comes from the record's words (R3's permutations, R4's selection by
`ref_select` of packages_builders, the shuffle by `random.Random(seed).shuffle` with a fixed private seed), never by calling the module
under test. The guard of test_spec_verify.py checks this reference against `select` of the module on the same draw and index.

Variants (options of make_verify_world) change one thing after the commitment, or before it where the check must still hold: the key
(`key_edit`, before its hash is committed; `key_after`, after), the draw (`draw_edit`, `draw_bytes_edit`), the index on disk (`disk_edit`,
`disk_bytes`) with the key's `index_sha256` following it or not, where the commitment is committed (`commit_key`), where `lock-1.json`'s
commit stands (`lock1_at`) and the order of presentation (`order_mutant`).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable

import lock_builders as LB
import packages_builders as B
import packages_data as PD

# ------------------------------------------------------------------------------------------ the record's words
SPEC = PD.SPEC
VERIFICATION = "verification.json"
CHECKS = ("commitment", "draw", "index", "selection", "order")                      # verify detail 2
RESULT_KEYS = ("checks", "commitment_commit", "draw_sha256", "index_sha256", "key_sha256", "order", "seed")   # detail 3, sorted
ORDER_KEYS = ("block", "condition", "id", "position", "row")                         # detail 3, sorted
CONDITIONS = PD.CONDITIONS
SEED_HEX = hashlib.sha256(b"verify-world private seed").hexdigest()                 # 64 lowercase hexadecimal characters
OTHER_SEED = hashlib.sha256(b"another private seed").hexdigest()
DEFAULT_SCENARIO = "invalid rows in every condition"
STATUS_COMMITMENT = " Key commitment {d}."
STATUS_DRAW = " Draw {d}."

# sentences of the record the tests rely on, copied whole (whitespace is normalised before the comparison)
SPEC_TEXTS = (
    # R1, R2
    "Both outside the repository, the kept root and the results root, and neither inside the other; checked by real path at every "
    "command.",
    "each refusing (exit 2, nothing written) on an uncommitted change under `analysis/` or `protocol/schedule.csv`, a root of R1 out "
    "of place, or an output that exists:",
    "`verify`: R12; refused until both passes are locked.",
    "An uncommitted change is staged, unstaged or untracked, `__pycache__` aside;",
    "Output to the terminal is limited to counts, hashes and refusals: no row, block, condition, opaque id mapping, path mapping, seed "
    "or automatic value is printed.",
    # R10 detail 7
    "`lock --pass 2` and every later command (`build --pass 2`, `join`, `verify`) refuse when a lock they rely on does not hold.",
    # R12
    "After both locks, `verify` checks that `key.json`'s SHA-256 equals the commitment in this record's history, that `draw.json` "
    "reproduces from the schedule, that the selection follows R4 from the draw and the index, and that the order is "
    "`random.Random(<private seed>).shuffle` of the selection; it then writes the seed and the result to "
    "`<key root>/verification.json` for publication.",
    # verify in detail
    "`verify --runs <kept root>`: `key.json`, `draw.json`, `lock-1.json` and `lock-2.json`, `protocol/schedule.csv`, "
    "`<kept root>/index.csv` and this record at the commits of HEAD's history (`git log` and `git show`).",
    "Refused, nothing written, when lock 1 or lock 2 does not hold, when `verification.json` exists, or when one of these files is "
    "missing or does not parse.",
    "`commitment`: `key.json`'s SHA-256 is in this record's status line (as `select` detail 1 reads it) at a commit of HEAD's history, "
    "and the first such commit is `lock-1.json`'s `commit` or one of its ancestors.",
    "`draw`: `draw.json` is R3's from the schedule and its SHA-256 is `key.json`'s `draw_sha256`. `index`: the index's SHA-256 is "
    "`key.json`'s `index_sha256`.",
    "`selection`: `select` details 2 to 4 on the draw and the index give `key.json`'s `items` (their `row`, `block`, `condition`, "
    "`attempt`, `selection` and `replaces`), `excluded` and `fractions`; it fails when they would refuse.",
    "`order`: `key.json`'s items in `select` detail 5's order before the shuffle (A, B-hook, B-md, C, each condition's in its "
    "permutation's order), shuffled by `random.Random(<its seed>)`, stand at their `position`s; it does not depend on the index.",
    "When every check holds, `<key root>/verification.json`, as `draw.json` is written: `{\"seed\", \"key_sha256\", "
    "\"commitment_commit\", \"draw_sha256\", \"index_sha256\", \"checks\": {name: true}, \"order\": [{\"position\", \"id\", \"row\", "
    "\"block\", \"condition\"}]}`, `order` by position.",
    "The command prints its SHA-256 and a line `items <n>`, nothing else. When a check fails, it exits 2 naming the checks that "
    "failed, with no row, seed, id or key, and writes nothing.",
    # invariants
    "Nothing in the kept root, the classify, score or results folders, or the repository changes.",
    "The same schedule gives the same `draw.json`; the same draw and index give the same selection; the same selection and private "
    "seed give the same order.",
    # section 8, check 7
    "pass 2 refused before the pass 1 lock; join and verify refused before both;",
    "a changed locked form stops later commands; `verify` detects a changed key.",
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dumps(obj) -> bytes:
    """As draw.json is written: two-space indent, sorted keys, final newline, UTF-8 (not ASCII-escaped)."""
    return LB.dumps(obj)


def ids_for(n: int) -> list[str]:
    """n distinct opaque ids of 8 lowercase hexadecimal characters."""
    out: list[str] = []
    i = 0
    while len(out) < n:
        candidate = hashlib.sha256(f"verify-world id {i}".encode()).hexdigest()[:8]
        if candidate not in out:
            out.append(candidate)
        i += 1
    return out


def fields_of(n: int, condition: str) -> tuple:
    return LB.FIELDS_1 if n == 1 else LB.FIELDS_2 + ((LB.LEAKS,) if condition == "C" else ())


# ------------------------------------------------------------------------------------------ git and the record
def empty_commit(repo: Path, message: str) -> str:
    """A commit that records no change (never `add -A`: an uncommitted edit of the record stays uncommitted)."""
    B.git(repo, "commit", "-q", "--allow-empty", "-m", message)
    return B.head(repo)


def branch_name(repo: Path) -> str:
    return B.git(repo, "symbolic-ref", "--short", "HEAD").strip()


def put_status(repo: Path, text: str, commit: bool = True, message: str = "status") -> None:
    """`text` added at the end of the first line of the record that starts `Status:`; committed (or not)."""
    path = Path(repo) / SPEC
    lines = path.read_text(encoding="utf-8").split("\n")
    i = next(n for n, l in enumerate(lines) if l.startswith("Status:"))
    lines[i] += text
    path.write_text("\n".join(lines), encoding="utf-8")
    if commit:
        B.commit_all(repo, message)


def read_record(repo: Path, commit: str) -> str:
    return B.git(repo, "show", f"{commit}:{SPEC}")


# ------------------------------------------------------------------------------------------ the template
def template_repo_for_verify(root: Path) -> Path:
    """A committed study repository: the module, the marked schedule (rows 4001-4080, blocks 701-720) and a copy of the record."""
    root = B.make_repo(root, commit=False, schedule=B.schedule_bytes(B.marked_rows()))
    (root / "specs").mkdir()
    shutil.copy(B.REPO / SPEC, root / SPEC)
    B.commit_all(root, "study")
    return root


# ------------------------------------------------------------------------------------------ the world
class VerifyWorld(B.World):
    """Attributes: tmp, repo, M, home, kept, results, key, review (roots), sched, perms, lines (the index lines the key was made from),
    scenario, res (ref_select's result), seed, items (the key's items by position, as committed), key_obj, key_sha (the commitment),
    draw_sha, c_draw (the commit that holds the draw's hash), c_key (the commit that holds the commitment, None when there is none),
    c_lock1, c_lock2 (the commits the locks record), c_head."""

    # ---- paths
    def folder(self, n: int) -> Path:
        return self.review / f"pass{n}"

    def form(self, n: int) -> Path:
        return self.folder(n) / "form.csv"

    def key_path(self) -> Path:
        return self.key / PD.KEY

    def draw_path(self) -> Path:
        return self.key / PD.DRAW

    def index_path(self) -> Path:
        return self.kept / PD.INDEX

    def out_path(self) -> Path:
        return self.key / VERIFICATION

    # ---- running
    def cli_verify(self, runs=..., key=..., review=..., repo: Path | None = None, extra: tuple = ()) -> subprocess.CompletedProcess:
        """python3 <repo>/analysis/review_packages.py verify --runs R [--key-root K] [--review-root V] (Ellipsis: this world's; None: left out)."""
        repo = repo or self.repo
        runs = self.kept if runs is ... else runs
        key = self.key if key is ... else key
        review = self.review if review is ... else review
        args = [sys.executable, str(Path(repo) / "analysis" / "review_packages.py"), "verify"]
        if runs is not None:
            args += ["--runs", str(runs)]
        if key is not None:
            args += ["--key-root", str(key)]
        if review is not None:
            args += ["--review-root", str(review)]
        args += list(extra)
        return subprocess.run(args, capture_output=True, text=True, cwd=str(self.tmp), env=self.env())

    def argv(self) -> list[str]:
        return ["verify", "--runs", str(self.kept), "--key-root", str(self.key), "--review-root", str(self.review)]

    def state(self) -> dict:
        """Everything a refusal or I1 must leave as it was, by file (hash, mode): the key root, the review root, the kept root and the
        repository (files, HEAD, status, branches)."""
        def full(path):
            return LB.full_state(path) if Path(path).exists() or Path(path).is_symlink() else None
        return {"key": full(self.key), "review": full(self.review), "kept": B.tree_snapshot(self.kept),
                "repo": B.tree_snapshot(self.repo), "head": B.head(self.repo),
                "status": B.git(self.repo, "status", "--porcelain=v1", "--untracked-files=all"),
                "branches": B.git(self.repo, "branch", "--list", "--all")}

    # ---- what is on disk
    def disk_key(self) -> bytes:
        return self.key_path().read_bytes()

    def disk_draw(self) -> bytes:
        return self.draw_path().read_bytes()

    def disk_index(self) -> bytes:
        return self.index_path().read_bytes()

    def read_result(self) -> dict:
        assert self.out_path().is_file(), "verification.json was not written"
        return json.loads(self.out_path().read_bytes().decode("utf-8"))

    def checks_args(self) -> dict:
        """The arguments of verification_checks, read from the world's files."""
        key_bytes = self.disk_key()
        return dict(setup=self.setup(), key=json.loads(key_bytes.decode("utf-8")), key_bytes=key_bytes, draw_bytes=self.disk_draw(),
                    index_bytes=self.disk_index(), rows=self.M.read_schedule(self.repo / PD.SCHEDULE),
                    lock1_commit=json.loads((self.key / "lock-1.json").read_text(encoding="utf-8"))["commit"])

    # ---- the oracle of a world that holds
    def expected(self) -> dict:
        """verification.json's content from the record's words (detail 3), for a world every check of which holds."""
        return {"seed": self.seed, "key_sha256": sha(self.disk_key()), "commitment_commit": self.c_key,
                "draw_sha256": sha(self.disk_draw()), "index_sha256": sha(self.disk_index()),
                "checks": {name: True for name in CHECKS},
                "order": [{"position": i["position"], "id": i["id"], "row": i["row"], "block": i["block"], "condition": i["condition"]}
                          for i in sorted(self.items, key=lambda i: i["position"])]}

    def expected_bytes(self) -> bytes:
        return dumps(self.expected())

    def secrets(self) -> list[str]:
        """What no refusal and no terminal output may contain: the private seed, every opaque id, every attempt key."""
        return [self.seed] + [i["id"] for i in self.items] + [i["attempt"] for i in self.items]

    # ---- editing after the build
    def unlock_form(self, n: int) -> None:
        self.form(n).chmod(0o644)

    def edit_form(self, n: int, fn) -> None:
        self.unlock_form(n)
        self.form(n).write_bytes(fn(self.form(n).read_bytes()))


# ------------------------------------------------------------------------------------------ building a world
def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _build_pass(w: VerifyWorld, n: int, lock_commit: str, state: str) -> None:
    """The package, form, manifest and (written by hand, from lock detail 6) lock of pass n; `state` holds or missing."""
    by_position = sorted(w.items, key=lambda i: i["position"])
    files: dict[str, bytes] = {}
    for it in by_position:
        for rel, data in LB.package(n, it["id"]).items():
            files[f"{it['id']}/{rel}"] = data
            _write(w.folder(n) / it["id"] / rel, data)
    rows = []
    for it in by_position:
        for f in fields_of(n, it["condition"]):
            evidence = f"{LB.EVIDENCE_1}:2" if n == 1 else f"{LB.EVIDENCE_2}:1"
            if f in LB.STATE_FIELDS:
                rows.append({"item": it["id"], "field": f, "value": "yes", "evidence": evidence, "reason": "", "notes": ""})
            else:
                rows.append({"item": it["id"], "field": f, "value": "2", "evidence": evidence, "reason": "counted in the stream",
                             "notes": "a/b.py" if f == LB.LEAKS else ""})
    form = LB.form_bytes(rows)
    _write(w.form(n), form)
    blank = [{"item": r["item"], "field": r["field"]} for r in rows]
    manifest = dumps({"form": sha(LB.form_bytes(blank)), "files": {k: sha(v) for k, v in sorted(files.items())}})
    _write(w.key / f"manifest-{n}.json", manifest)
    if state == "holds":
        record = {"pass": n, "reviewer": "Ana Pérez", "time": f"2026-12-1{5 + n}T09:00:00Z", "commit": lock_commit,
                  "form_sha256": sha(form), "manifest_sha256": sha(manifest),
                  "files": {k: sha(v) for k, v in sorted(files.items())}, "lines": len(rows)}
        _write(w.key / f"lock-{n}.json", dumps(record))
        w.form(n).chmod(0o444)


def make_verify_world(tmp, template: Path, *, scenario: str | None = DEFAULT_SCENARIO,
                      # the key
                      key_edit: Callable | None = None, key_after: Callable | None = None, put_key: bool = True,
                      order_mutant: str | None = None,
                      # the draw
                      draw_edit: Callable | None = None, draw_bytes_edit: Callable | None = None, key_follows_draw: bool = True,
                      put_draw: bool = True,
                      # the index on disk
                      disk_edit: Callable | None = None, disk_bytes: Callable | None = None, key_follows_index: bool = True,
                      put_index: bool = True,
                      # the commitment and the locks
                      commit_key: str = "status", status_text: Callable | None = None, later: str | None = None,
                      lock1_at: str = "after", locks: tuple = ("holds", "holds"),
                      # the places
                      where: Callable | None = None, dirty: Callable | None = None, pre_existing: tuple = ()) -> VerifyWorld:
    """The study copied from `template`; a draw.json (`draw_edit` changes its object, `draw_bytes_edit` its bytes) whose SHA-256 is
    committed in the status line; a key.json made from `scenario`'s index by the record's rules and a fixed private seed (`key_edit`
    changes its object before its SHA-256 is committed, `key_after` its bytes after; `order_mutant` a wrong order of presentation from
    B.order_mutants); the commitment committed (`commit_key`: status, uncommitted, absent, side, or a place of B.put_hash_in_spec);
    commits after it; the packages, forms, manifests and locks (`locks`: holds, missing; `lock1_at`: after, before, commitment, side);
    and the index in the kept root (`disk_edit` changes its lines, `disk_bytes` its bytes; the key's `index_sha256` follows the one on
    disk when `key_follows_index`). `later` is None, `removed` (the commitment taken out of the record again) or `removed and re-added`.
    `where(w)` may move roots ({"key": path, ...}); `dirty(repo)` last, never committed; `pre_existing` outputs ("verification.json",
    "link:verification.json") created in advance."""
    tmp = Path(tmp).resolve()
    repo = tmp / "study"
    shutil.copytree(template, repo, symlinks=True)
    w = VerifyWorld(tmp, repo, B.load_module(repo))
    if where is not None:
        for name, path in where(w).items():
            setattr(w, name, Path(path))
    w.sched = B.marked_rows()
    w.perms = B.expected_permutations(w.sched)
    w.scenario = scenario
    w.seed = SEED_HEX
    branch = branch_name(repo)

    # the draw, as `draw` writes it, its hash in the status line (a commit)
    schedule = (repo / PD.SCHEDULE).read_bytes()
    draw = {"seed": PD.SEED, "schedule_sha256": sha(schedule), "commit": B.head(repo), "python": "3.11.6", "permutations": w.perms}
    draw_original = B.draw_bytes(draw)
    w.draw_sha = sha(draw_original)
    put_status(repo, STATUS_DRAW.format(d=w.draw_sha), message="draw")
    w.c_draw = B.head(repo)
    on_disk = copy.deepcopy(draw)
    if draw_edit is not None:
        on_disk = draw_edit(on_disk)
    draw_disk = B.draw_bytes(on_disk)
    if draw_bytes_edit is not None:
        draw_disk = draw_bytes_edit(draw_disk)

    # the index the key is made from, and the one on disk
    outcomes = B.SCENARIOS[scenario](w.perms) if scenario else {}
    w.lines = B.build_lines(w.sched, outcomes)
    index_key = B.index_bytes(w.lines)
    lines_disk = copy.deepcopy(w.lines)
    if disk_edit is not None:
        lines_disk = disk_edit(lines_disk)
    index_disk = B.index_bytes(lines_disk)
    if disk_bytes is not None:
        index_disk = disk_bytes(index_disk)

    # the key, as `select` writes it
    w.res = B.ref_select(w.perms, w.sched, w.lines)
    taken = w.res["taken"]
    shuffled = B.shuffled(taken, w.seed)
    ids = ids_for(len(shuffled))
    items = [{"id": ids[i], "position": i + 1, "row": t["row"], "block": t["block"], "condition": t["condition"], "attempt": t["attempt"],
              "selection": t["selection"], "replaces": t["replaces"]} for i, t in enumerate(shuffled)]
    if order_mutant is not None:
        wrong = B.order_mutants(taken, w.seed)[order_mutant]
        place = {t["row"]: n + 1 for n, t in enumerate(wrong)}
        assert [t["row"] for t in wrong] != [t["row"] for t in shuffled], f"the mutant {order_mutant!r} is the true order"
        for it in items:
            it["position"] = place[it["row"]]
        items.sort(key=lambda it: it["position"])
    key = {"commit": w.c_draw, "draw_sha256": sha(draw_disk) if key_follows_draw else w.draw_sha,
           "index_sha256": sha(index_disk) if key_follows_index else sha(index_key), "python": "3.11.6", "seed": w.seed,
           "items": items, "excluded": w.res["excluded"], "fractions": w.res["fractions"]}
    if key_edit is not None:
        key = key_edit(key)
    w.key_obj = key
    w.items = key["items"]
    key_bytes = dumps(key)
    w.key_sha = sha(key_bytes)

    # the commitment, then the commits after it
    w.c_key = None
    side_lock = None
    if commit_key == "status":
        text = status_text(w.key_sha) if status_text is not None else STATUS_COMMITMENT.format(d=w.key_sha)
        put_status(repo, text, message="commitment")
        w.c_key = B.head(repo)
    elif commit_key == "uncommitted":
        put_status(repo, STATUS_COMMITMENT.format(d=w.key_sha), commit=False)
        empty_commit(repo, "after the commitment")
    elif commit_key == "absent":
        empty_commit(repo, "no commitment")
    elif commit_key == "side":
        B.git(repo, "checkout", "-q", "-b", "side-commitment")
        put_status(repo, STATUS_COMMITMENT.format(d=w.key_sha), message="commitment on a side branch")
        B.git(repo, "checkout", "-q", branch)
        empty_commit(repo, "main after the draw")
    else:                                                                   # a place of B.put_hash_in_spec
        B.put_hash_in_spec(repo, w.key_sha, commit_key, commit=True)
        empty_commit(repo, "after the digest elsewhere")
    if later in ("removed", "removed and re-added") and w.c_key is not None:
        (repo / SPEC).write_text(read_record(repo, w.c_draw), encoding="utf-8")
        B.commit_all(repo, "the commitment taken out of the record")
        if later == "removed and re-added":
            put_status(repo, STATUS_COMMITMENT.format(d=w.key_sha), message="the commitment put back")
    if lock1_at == "side":
        tree = B.git(repo, "rev-parse", f"{w.c_draw}^{{tree}}").strip()
        side_lock = B.git(repo, "commit-tree", tree, "-p", w.c_draw, "-m", "a commit that does not descend from the commitment").strip()
        B.git(repo, "branch", "side-lock", side_lock)
    w.c_lock1 = {"after": None, "before": w.c_draw, "commitment": w.c_key, "side": side_lock}[lock1_at]
    if w.c_lock1 is None:
        w.c_lock1 = empty_commit(repo, "lock 1")
    w.c_lock2 = empty_commit(repo, "lock 2")
    w.c_head = empty_commit(repo, "later work")

    # the roots, the kept root, the files
    w.kept.mkdir(parents=True, exist_ok=True)
    w.results.mkdir(parents=True, exist_ok=True)
    w.home.mkdir(exist_ok=True)
    w.key.mkdir(parents=True, exist_ok=True)
    w.review.mkdir(parents=True, exist_ok=True)
    if put_index:
        w.index_path().write_bytes(index_disk)
    if put_draw:
        w.draw_path().write_bytes(draw_disk)
    if put_key:
        w.key_path().write_bytes(key_after(key_bytes) if key_after is not None else key_bytes)
    for n in (1, 2):
        _build_pass(w, n, w.c_lock1 if n == 1 else w.c_lock2, locks[n - 1])
    for name in pre_existing:
        if name.startswith("link:"):
            (w.key / name[5:]).symlink_to(w.tmp / "nowhere")
        else:
            (w.key / name).write_text("existing\n")
    if dirty is not None:
        dirty(repo)
    return w


# ------------------------------------------------------------------------------------------ the history of first_commitment
class History:
    """A temporary study repository whose commits change the record's status line, for the tests of first_commitment.
    `commits` is the list of the commits made, oldest first (the first holds no record)."""

    def __init__(self, tmp: Path, M) -> None:
        self.repo = B.make_repo(Path(tmp) / "history")
        self.M = M
        self.commits = [B.head(self.repo)]

    def setup(self):
        return self.M.Setup(repo=self.repo)

    def add_record(self, status_text: str = "", message: str = "the record") -> str:
        """The record copied in, `status_text` at the end of its first `Status:` line."""
        (self.repo / SPEC).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(B.REPO / SPEC, self.repo / SPEC)
        if status_text:
            put_status(self.repo, status_text, commit=False)
        return self.commit(message)

    def edit(self, fn: Callable[[str], str], message: str = "edit") -> str:
        path = self.repo / SPEC
        path.write_text(fn(path.read_text(encoding="utf-8")), encoding="utf-8")
        return self.commit(message)

    def append_status(self, text: str, message: str = "status") -> str:
        def fn(content: str) -> str:
            lines = content.split("\n")
            i = next(n for n, l in enumerate(lines) if l.startswith("Status:"))
            lines[i] += text
            return "\n".join(lines)
        return self.edit(fn, message)

    def commit(self, message: str = "more") -> str:
        h = B.commit_all(self.repo, message)
        self.commits.append(h)
        return h

    def empty(self, message: str = "nothing") -> str:
        h = empty_commit(self.repo, message)
        self.commits.append(h)
        return h
