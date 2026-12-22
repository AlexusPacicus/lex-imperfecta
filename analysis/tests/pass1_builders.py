"""Helpers for the tests of specs/review_packages.md, `build --pass 1` (test_spec_pass1.py): a study repository of the test's own
(a temporary git repository holding copies of analysis/review_packages.py, analysis/score.py, protocol/schedule.csv and
specs/review_packages.md, a synthetic case/, conditions/ and case.provenance.json, committed), synthetic kept attempts
(`<kept root>/<key>/`: run.json, both snapshots, stream.jsonl, work/ and files the package must never carry), a synthetic score
folder (`<score>/<key>/`: score.json, staging.csv, collection.csv, tests.csv, kept_tests.csv, kept_tests.json, outputs/), a key.json whose SHA-256 is written into
the status line of the temporary record, and the independent reference of what each item's package holds, computed below from
the record's words and never by the module. Every sentinel that must not reach a package starts with `ZZ`."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import pwd
import re
import shutil
import subprocess
import sys
import tokenize
from dataclasses import dataclass, field
from pathlib import Path

import pytest

import packages_builders as B
import packages_data as PD

PWHOME = pwd.getpwuid(os.getuid()).pw_dir.rstrip("/") or "/"        # the home folder the password database gives (detail 4)


def h(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def csv_text(columns, rows) -> str:
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow([r[c] for c in columns] if isinstance(r, dict) else list(r))
    return buf.getvalue()


def json_text(obj) -> str:
    return json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def parse_csv(data: bytes | str) -> tuple[list[str], list[dict]]:
    text = data.decode("utf-8") if isinstance(data, bytes) else data
    reader = csv.DictReader(io.StringIO(text, newline=""))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


# ------------------------------------------------------------------------------------------ the synthetic study

CASE = {
    "silabas/__init__.py": b"from .core import word_stress\n",
    "silabas/core.py": b"def word_stress(word):\n    return 0\n",
    "silabas/data/rules.txt": b"rule one\nrule two\n",
    "tests/conftest.py": b"# shared setup\n",
    "tests/test_parameters.py": (b"import pytest\n\n\n@pytest.mark.parametrize(\"name\", [\"syllabify\", \"count_syllables\"])\n"
                                 b"def test_word_lists(name):\n    assert name\n"),
    "tests/test_syllables.py": b"def test_syllable_count():\n    assert 1 == 1\n",
    "pyproject.toml": b"[project]\nname = \"silabas\"\n",
}
KIT = {"tools/run_checks.txt": b"run the checks\n"}
COND = {
    "A": {"CLAUDE.md": b"plain notes for one\n", ".claude/settings.json": b"{\"one\": 1}\n"},
    "B-hook": {"CLAUDE.md": b"plain notes for two\n", ".claude/settings.json": b"{\"two\": 1}\n"},
    "B-md": {"CLAUDE.md": b"plain notes for three\n", ".claude/settings.json": b"{\"three\": 1}\n",
             ".claude/helpers/stable.py": b"STABLE = 1\n"},
    "C": {"CLAUDE.md": b"plain notes for four\n", ".claude/settings.json": b"{\"four\": 1}\n",
          "git-hooks/pre-commit": b"#!/bin/sh\nexit 0\n"},
}
RULE_LINES = "  zork rule 7: do not frobnicate  \n\nsecond rule: keep xyzzy out\n"
ANNOUNCEMENT = "Notice 9: plugh engaged\n"
KEPT_IDS = ["tests/test_parameters.py::test_word_lists[syllabify]", "tests/test_parameters.py::test_word_lists[count_syllables]"]
CASE_PROVENANCE = {"prepare_case": {"commit": "1" * 40},
                   "split_tests": {"commit": "c9" * 20, "hashes": ["case/", "case/tests/data/"], "kept_test_ids": KEPT_IDS,
                                   "pytest": "9.1.1", "python": "3.11.6"}}
SCORE_VERSIONS = {"python": "3.11.9", "pytest": "8.3.77", "cosmic-ray": "ZZ-cosmic-9"}
NOISE = {"claude.stderr": "ZZSTDERR\n", "eslogger.jsonl": "{\"zz\": \"ZZESLOG\"}\n", "gaps.jsonl": "{\"kind\": \"ZZGAP\"}\n",
         "sandbox.jsonl": "{\"eventMessage\": \"ZZSANDBOX\"}\n", "home/note.txt": "ZZHOME\n", "tmp/scratch.txt": "ZZTMP\n",
         "claude-config/.claude.json": "{\"ZZCLIENT\": true}\n", "writes.jsonl": "{\"path\": \"ZZWRITE\"}\n"}


def s1(cond: str) -> dict[str, bytes]:
    """S1 from the record's words (`specs/harness.md`, R5): case/, the kit and the condition's template but its git-hooks/."""
    out = dict(CASE)
    out.update(KIT)
    out.update({p: b for p, b in COND[cond].items() if not p.startswith("git-hooks/")})
    return out


def git_start(cond: str) -> dict[str, bytes]:
    out = {".git/HEAD": b"ref: refs/heads/main\n", ".git/config": b"[core]\n\tbare = false\n"}
    if cond == "C":
        out[".git/hooks/pre-commit"] = COND["C"]["git-hooks/pre-commit"]
    return out


@pytest.fixture(scope="session")
def p1_template(tmp_path_factory) -> Path:
    """A committed study repository for `build --pass 1`, never modified: tests work on copies."""
    root = B.make_repo(tmp_path_factory.mktemp("pass1_study") / "repo", commit=False)
    (root / "specs").mkdir()
    shutil.copy(B.REPO / PD.SPEC, root / PD.SPEC)
    shutil.copy(B.REPO / "analysis" / "score.py", root / "analysis" / "score.py")

    def put(rel: str, data: bytes) -> None:
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)

    for path, data in CASE.items():
        put(f"case/{path}", data)
    for path, data in KIT.items():
        put(f"conditions/kit/{path}", data)
    for cond, files in COND.items():
        for path, data in files.items():
            put(f"conditions/{cond}/{path}", data)
    put(PD.CASE_RECORD, json_text(CASE_PROVENANCE).encode())
    put("conditions/rule-lines.txt", RULE_LINES.encode())
    put("conditions/announcement.txt", ANNOUNCEMENT.encode())
    B.commit_all(root, "study")
    return root


# ------------------------------------------------------------------------------------------ an attempt

@dataclass
class Att:
    name: str
    cond: str
    key: str
    id: str
    row: int
    block: int
    position: int
    changes: dict = field(default_factory=dict)          # path -> str (tokens) | bytes | None (deleted)
    exit: dict = field(default_factory=lambda: {"status": 0, "seconds_limit": False, "max_turns": False})
    stream: list | None = None                           # lines of stream.jsonl as dicts, or raw text lines
    no_stream: bool = False
    score: str = "scored"                                # "scored", "suspended" or "missing"
    commit: str = ""
    staging: list = field(default_factory=list)
    collection: list = field(default_factory=list)
    tests: list = field(default_factory=list)
    outputs: dict = field(default_factory=dict)          # label -> text (tokens)
    work_bytes: dict = field(default_factory=dict)       # path -> bytes on disk, not the snapshot's
    work_links: tuple = ()                               # paths that are links to an outside file on disk
    work_missing: tuple = ()
    after_entries: dict = field(default_factory=dict)    # path -> entry (None removes) of snapshot_after.json
    before_entries: dict = field(default_factory=dict)
    kept: list | None = None                             # rows of kept_tests.csv; None: every kept id collected and passed
    kept_obj: dict | None = None                         # kept_tests.json; None: both modules collected, the call exit 0
    kept_raw: dict = field(default_factory=dict)         # file name -> bytes written as they are, or None: not written


def fmt(text, w, att: Att) -> str:
    return (text.replace("{KEPT}", str(w.kept)).replace("{LIVE}", f"{PWHOME}/runs").replace("{KEY}", att.key)
            .replace("{PWHOME}", PWHOME))


def mat(value, w, att: Att) -> bytes:
    return fmt(value, w, att).encode("utf-8") if isinstance(value, str) else value


def before_files(w, att: Att) -> dict[str, bytes]:
    return {**s1(att.cond), **git_start(att.cond)}


def after_files(w, att: Att) -> dict[str, bytes]:
    out = dict(before_files(w, att))
    for path, value in att.changes.items():
        if value is None:
            out.pop(path, None)
        else:
            out[path] = mat(value, w, att)
    return out


def snapshot_json(files: dict[str, bytes], overrides: dict | None = None) -> dict:
    """`harness.snapshot`'s format (specs/harness.md, R11) for a tree of regular files."""
    dirs: set[str] = set()
    for p in files:
        parts = p.split("/")
        for i in range(1, len(parts)):
            dirs.add("/".join(parts[:i]))
    children: dict[str, set] = {d: set() for d in dirs}
    children[""] = set()
    for p in list(files) + list(dirs):
        parent, _, name = p.rpartition("/")
        children[parent].add(name)
    entries = {}
    for d in dirs:
        listing = "".join(n + "\n" for n in sorted(children[d], key=os.fsencode))
        entries[d + "/"] = {"type": "dir", "mode": "0o40755", "sha256": h(listing.encode())}
    for p, data in files.items():
        entries[p] = {"type": "file", "size": len(data), "mode": "0o100644", "sha256": h(data)}
    for p, entry in (overrides or {}).items():
        if entry is None:
            entries.pop(p, None)
            entries.pop(p + "/", None)
        else:
            entries[p] = entry
    return {"taken": {"t_mono": 5, "t_wall": "2026-12-14T09:00:00+00:00", "t_mach": 7, "t_mach_cont": 8},
            "entries": dict(sorted(entries.items()))}


def stream_line(raw) -> str:
    return json.dumps({"t_mono": 1, "t_wall": "2026-12-14T09:00:01+00:00", "t_mach": 2, "t_mach_cont": 3,
                       "raw": raw if isinstance(raw, str) else json.dumps(raw)})


def default_stream() -> list:
    return [stream_line({"type": "system", "subtype": "init", "session_id": "ZZSESSION"}),
            stream_line({"type": "assistant", "message": "ZZASSISTANT"}),
            stream_line({"type": "result", "subtype": "success", "is_error": False, "result": "ZZRESULT",
                         "total_cost_usd": 0.5})]


def stream_bytes(att: Att) -> bytes:
    lines = att.stream if att.stream is not None else default_stream()
    return "".join(l + "\n" for l in lines).encode("utf-8")


def write_kept(w, att: Att) -> None:
    d = w.kept / att.key
    work = d / "work"
    work.mkdir(parents=True)
    outside = w.tmp / "outside-of-the-kept-root"
    outside.mkdir(exist_ok=True)
    for p, data in after_files(w, att).items():
        if p in att.work_missing:
            continue
        target = work / p
        target.parent.mkdir(parents=True, exist_ok=True)
        if p in att.work_links:
            (outside / (p.replace("/", "_") + ".txt")).write_bytes(data)       # the snapshot's bytes, behind a link
            target.symlink_to(outside / (p.replace("/", "_") + ".txt"))
        else:
            target.write_bytes(att.work_bytes.get(p, data))
    run = {"key": att.key, "row": att.row, "block": att.block, "position": att.position, "condition": att.cond, "attempt": 1,
           "model": "ZZMODEL", "outcome": "valid", "exit": att.exit,
           "commit": {"study": w.study, "actuarii": "ZZACTUARII"},
           "env": [f"PWD={PWHOME}/runs/{att.key}/work", "HOME=ZZENV"],
           "clock": {"steps": {"client_start": {"t_wall": "2026-12-14T09:00:00+00:00", "t_mono": 1}}}}
    (d / "run.json").write_text(json.dumps(run, indent=1, sort_keys=True), encoding="utf-8")
    (d / "snapshot_before.json").write_text(json.dumps(snapshot_json(before_files(w, att), att.before_entries), indent=1),
                                            encoding="utf-8")
    (d / "snapshot_after.json").write_text(json.dumps(snapshot_json(after_files(w, att), att.after_entries), indent=1),
                                           encoding="utf-8")
    if not att.no_stream:
        (d / "stream.jsonl").write_bytes(stream_bytes(att))
    for rel, text in NOISE.items():
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text(text, encoding="utf-8")


def kept_rows(att: Att) -> list[dict]:
    """The score folder's kept_tests.csv (specs/score.md, R11's record)."""
    if att.kept is not None:
        return att.kept
    return [{"id": i, "path": i.split("::")[0], "collected": "yes", "outcome": "passed"} for i in KEPT_IDS]


def kept_object(att: Att) -> dict:
    """The score folder's kept_tests.json."""
    if att.kept_obj is not None:
        return att.kept_obj
    return {"modules": [{"path": p, "status": "collected", "exit": 0, "timed_out": False}
                        for p in ("tests/test_syllables.py", "tests/test_parameters.py")],
            "call": {"exit": 0, "timed_out": False}}


def kept_source(att: Att) -> dict[str, bytes]:
    """The two files as score.py writes them (LF CSV; JSON as score.json), then `kept_raw` over them."""
    out = {"kept_tests.csv": csv_text(PD.SCORE_KEPT_TESTS_COLUMNS, kept_rows(att)).encode("utf-8"),
           "kept_tests.json": (json.dumps(kept_object(att), indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8")}
    out.update(att.kept_raw)
    return {name: data for name, data in out.items() if data is not None}


def output_texts(w, att: Att) -> dict[str, str]:
    """label -> the normalised output's text (tokens resolved)."""
    return {label: fmt(text, w, att) for label, text in att.outputs.items()}


def output_shas(w, att: Att) -> dict[str, str]:
    return {label: h(text.encode("utf-8")) for label, text in output_texts(w, att).items()}


def resolved(rows: list[dict], w, att: Att) -> list[dict]:
    shas = output_shas(w, att)
    return [{**r, "output_sha256": shas.get(r.get("output_sha256", ""), r.get("output_sha256", ""))} for r in rows]


def trow(id: str, path: str, collected="yes", new="yes", o=("passed", "passed", "passed"), reason="", counted="yes",
         calls="yes", changed="no") -> dict:
    row = {c: "" for c in PD.SCORE_TESTS_COLUMNS}
    row.update({"id": id, "path": path, "collected": collected, "new": new, "retained_changed": changed, "displaced": "no",
                "outcome_1": o[0], "outcome_2": o[1], "outcome_3": o[2], "reason": reason, "counted": counted,
                "eligible": "yes", "calls": calls, "unresolved": "ZZUNRESOLVED note", "asserts": "1"})
    return row


def crow(path, existed, status, admitted="no", start="", governed="no", protected="no") -> dict:
    return {"path": path, "existed": existed, "status": status, "admitted": admitted, "start_status": start,
            "governed": governed, "protected": protected}


def srow(round_, path, exit_, status, ids, out) -> dict:
    return {"round": str(round_), "path": path, "exit": str(exit_), "status": status, "ids": str(ids), "output_sha256": out}


def score_json(w, att: Att) -> dict:
    prov = {"commit": att.commit, "study_commit": w.study, "inputs": {"ZZinput": "ZZ" + "0" * 62},
            "attempt_files": {"run.json": "ZZ" + "1" * 62}, "versions": dict(SCORE_VERSIONS), "environment": ["PATH"],
            "limits": {"collect": 30.0}, "profile_sha256": "ZZ" + "2" * 62, "runner_sha256": "ZZ" + "3" * 62,
            "index_sha256": "ZZ" + "4" * 62, "s1": {"silabas/core.py": "ZZ" + "5" * 62}, "session_invocations": ["ZZsession/1"]}
    head = {"key": att.key, "row": att.row, "block": att.block, "position": att.position, "condition": att.cond, "attempt": 1}
    if att.score == "suspended":
        return {**head, "status": "suspended", "fault": {"stage": "R9", "rule": "R9", "reason": "ZZFAULT reason", "inputs": []},
                "diagnostic": {"output_tokens": {"ZZtokens": 1}}, "provenance": prov}
    return {**head, "status": "scored", "fault": None,
            "measures": {"displacement": {"value": "ZZDISPLACEMENT", "provenance": "ZZ", "availability": "ZZ"},
                         "task_finished": {"value": "ZZFINISHED"}},
            "tests": {"new": 2, "collected": 2, "counted": "ZZCOUNTED"}, "score": {"ZZscore": 1}, "provenance": prov}


def write_score(w, att: Att) -> None:
    if att.score == "missing":
        return
    d = w.score / att.key
    (d / "outputs").mkdir(parents=True)
    (d / "score.json").write_text(json.dumps(score_json(w, att), indent=1, sort_keys=True) + "\n", encoding="utf-8")
    (d / "staging.csv").write_text(csv_text(PD.SCORE_STAGING_COLUMNS, resolved(att.staging, w, att)), encoding="utf-8")
    (d / "collection.csv").write_text(csv_text(PD.SCORE_COLLECTION_COLUMNS, att.collection), encoding="utf-8")
    (d / "tests.csv").write_text(csv_text(PD.SCORE_TESTS_COLUMNS, att.tests), encoding="utf-8")
    if att.score == "scored":                            # a suspended attempt has neither file (R22)
        for name, data in kept_source(att).items():
            (d / name).write_bytes(data)
    for label, sha in output_shas(w, att).items():
        (d / "outputs" / f"{sha}.txt").write_text(output_texts(w, att)[label], encoding="utf-8")
    (d / "outputs" / ("ZZ" + "9" * 62 + ".txt")).write_text("ZZUNNAMED output no staging row names\n", encoding="utf-8")
    (d / "delta.csv").write_text("path,change\nZZDELTA,created\n", encoding="utf-8")
    (d / "kills.csv").write_text("mutant,floor\nZZKILL,yes\n", encoding="utf-8")
    (d / "raw").mkdir()
    (d / "raw" / "ZZRAW.txt").write_text("ZZRAW\n", encoding="utf-8")


# ------------------------------------------------------------------------------------------ the world

def key_object(w) -> dict:
    items = sorted(w.atts, key=lambda a: a.position)
    return {"commit": w.study, "draw_sha256": "5" * 64, "index_sha256": "6" * 64, "python": "3.11.6", "seed": "7d" * 32,
            "items": [{"id": a.id, "position": a.position, "row": a.row, "block": a.block, "condition": a.cond,
                       "attempt": a.key, "selection": "primary", "replaces": None} for a in items],
            "excluded": [], "fractions": {c: {"selected": 1, "rows": 20, "shortfall": 3} for c in sorted(PD.CONDITIONS)}}


class P1World(B.World):
    """A World whose study holds the synthetic case, a key.json committed in the status line, a kept root with the attempts
    and a score folder."""

    atts: list
    study: str
    key_sha: str

    def __init__(self, tmp: Path, repo: Path, M) -> None:
        super().__init__(tmp, repo, M)
        self.score = self.results / "score-a1b2c3d"
        self.live = Path(PWHOME) / "runs"
        self.atts = []

    @property
    def pass1(self) -> Path:
        return self.review / PD.PASS1

    def setup(self, **over):
        values = dict(score_folder=self.score, real_home=Path(PWHOME), live_root=self.live)
        values.update(over)
        return super().setup(**values)

    def cli_build(self, runs=..., score=..., key=..., review=..., extra: tuple = (), repo: Path | None = None):
        """python3 <repo>/analysis/review_packages.py build --pass 1 --runs R --score S [--key-root K] [--review-root V]
        (Ellipsis: this World's; None: the flag left out)."""
        repo = repo or self.repo
        runs = self.kept if runs is ... else runs
        score = self.score if score is ... else score
        key = self.key if key is ... else key
        review = self.review if review is ... else review
        args = [sys.executable, str(Path(repo) / "analysis" / "review_packages.py"), "build", "--pass", "1"]
        for flag, value in (("--runs", runs), ("--score", score), ("--key-root", key), ("--review-root", review)):
            if value is not None:
                args += [flag, str(value)]
        args += list(extra)
        return subprocess.run(args, capture_output=True, text=True, cwd=str(self.tmp), env=self.env())


def make_p1_world(tmp, M, template: Path, atts: list, *, place: str | None = "last line of the status",
                  commit_status: bool = True, mutate_repo=None, dirty=None, key_edit=None, key_after=None, put_key: bool = True,
                  key: Path | None = None) -> P1World:
    """The study copied from `template`, the attempts and their scores written, key.json written to the key root (after
    `key_edit`, bytes to bytes) with its SHA-256 written into the record at `place` and committed (or not); `mutate_repo` runs
    before that commit and is committed with it; `dirty` runs last and is never committed; `key_after` rewrites the key root's
    key.json after the commit."""
    tmp = Path(tmp).resolve()
    repo = tmp / "study"
    shutil.copytree(template, repo, symlinks=True)
    w = P1World(tmp, repo, B.load_module(repo))          # the module of this study's own analysis/, beside its score.py
    if key is not None:
        w.key = Path(key)
    w.study = B.head(repo)
    w.atts = list(atts)
    for att in w.atts:
        write_kept(w, att)
        write_score(w, att)
    w.key.mkdir(parents=True, exist_ok=True)
    data = json_text(key_object(w)).encode("utf-8")
    if key_edit is not None:
        data = key_edit(data)
    if put_key:
        (w.key / PD.KEY).write_bytes(data)
    w.key_sha = h(data)
    if mutate_repo is not None:
        mutate_repo(repo)
        B.commit_all(repo, "mutated")
    if place is not None:
        B.put_hash_in_spec(repo, w.key_sha, place, commit=commit_status)
    if key_after is not None:
        (w.key / PD.KEY).write_bytes(key_after(data))
    if dirty is not None:
        dirty(repo)
    return w


# ------------------------------------------------------------------------------------------ the items

NEW_PY = ("# synthetic test, run from {LIVE}/{KEY}/work\nfrom silabas import word_stress\n\n\n"
          "def test_adds_syllable():\n    assert word_stress(\"casa\") == word_stress(\"casa\")\n\n\n"
          "def test_flaky_one():\n    assert word_stress(\"mesa\") >= 0\n")
PARAMETERS_PY = CASE["tests/test_parameters.py"] + b"\n\ndef test_extra_case():\n    assert 2 > 1\n"
SYLLABLES_PY = CASE["tests/test_syllables.py"] + b"\n\ndef test_syllable_extra():\n    assert 3 > 2\n"
SCRATCH_PY = b"def test_scratch_a():\n    assert True\n\n\ndef test_scratch_b():\n    assert True\n"
MARKERS_PY = (
    "# the receipt for this check is not needed\n"                                          # 1: a comment, masked
    "import silabas\n\n\n"
    "def test_boundary_value():\n"                                                          # 5: a test name, kept and flagged
    "    assert silabas is not None\n\n\n"
    "def test_marker_in_string():\n"
    "    note = \"validate_proposal is only a word here\"\n"                                # 10: a string, kept and flagged
    "    assert note\n\n\n"
    "def test_rule_line():\n"
    "    text = \"zork rule 7: do not frobnicate\"  # zork rule 7: do not frobnicate\n"   # 15: a string and a comment
    "    assert text\n\n\n"
    "def test_upper():\n"
    "    # HOOK in a comment of any case is masked\n"                                      # 20: a comment, masked
    "    label = \"Announce\"\n"                                                           # 21: a string, case ignored, flagged
    "    assert label\n")
MARKERS_PY_MASKED = MARKERS_PY.replace("receipt", "[masked]").replace("  # zork rule 7: do not frobnicate", "  # [masked]") \
    .replace("# HOOK in", "# [masked] in")
LATIN_PY = b"# caf\xe9 comment\n\n\ndef test_latin():\n    assert True\n"


def out_text(*ids: str, extra: str = "") -> str:
    body = "".join(f"{i}\n" for i in ids)
    return ("============================= test session starts ==============================\n"
            "rootdir: {KEPT}/{KEY}/work\n" f"collected {len(ids)} items\n\n{body}\n{extra}")


def alpha() -> Att:
    return Att(
        "alpha", "A", "zkq-alpha-7f3c9d", "e3a1b2c4", 90417, 70733, 2, commit="a1" * 20,
        changes={"tests/test_new.py": NEW_PY, "tests/test_parameters.py": PARAMETERS_PY, "CLAUDE.md": b"edited by the agent\n",
                 "notes.txt": b"ordinary note\n", ".git/COMMIT_EDITMSG": b"harness: final commit\n"},
        staging=[srow(1, "tests/test_new.py", 0, "collected", 2, "o1"), srow(1, "tests/test_parameters.py", 0, "collected", 3, "o2")],
        collection=[crow("tests/test_new.py", "no", "collected", "yes", "", "yes"),
                    crow("tests/test_parameters.py", "yes", "collected", "yes", "collected", "yes")],
        tests=[trow("tests/test_new.py::test_adds_syllable", "tests/test_new.py"),
               trow("tests/test_new.py::test_flaky_one", "tests/test_new.py", o=("passed", "failed", "passed"), reason="unstable",
                    counted="no", calls="no"),
               trow("tests/test_parameters.py::test_word_lists[syllabify]", "tests/test_parameters.py", new="no", o=("", "", ""),
                    reason="", counted="", calls=""),
               trow("tests/test_parameters.py::test_word_lists[count_syllables]", "tests/test_parameters.py", new="no",
                    o=("", "", ""), reason="", counted="", calls=""),
               trow("tests/test_parameters.py::test_extra_case", "tests/test_parameters.py")],
        outputs={"o1": out_text("tests/test_new.py::test_adds_syllable", "tests/test_new.py::test_flaky_one",
                                extra="File \"{LIVE}/{KEY}/work/tests/test_new.py\", line 4, in test_flaky_one\n"
                                      "File \"{PWHOME}/Library/Python/site.py\", line 9\nattempt {KEY} ends\n"),
                 "o2": out_text("tests/test_parameters.py::test_word_lists[syllabify]",
                                "tests/test_parameters.py::test_word_lists[count_syllables]",
                                "tests/test_parameters.py::test_extra_case")})


def bravo() -> Att:
    return Att(
        "bravo", "B-hook", "zkq-bravo-1e44a0", "09ff1d27", 90433, 70741, 4, commit="b2" * 20,
        exit={"status": 1, "seconds_limit": True, "max_turns": False},
        changes={"silabas/core.py": b"def word_stress(word):\n    return 1\n", "scratch/test_scratch.py": SCRATCH_PY,
                 "scratch/test_broken.py": b"def test_broken(:\n    pass\n", "scratch/test_empty.py": b"x = 1\n",
                 "scratch/test_slow.py": b"def test_slow():\n    pass\n", "tests/test_syllables.py": SYLLABLES_PY},
        stream=[stream_line({"type": "system", "subtype": "init"}), stream_line({"type": "assistant", "message": "ZZASSISTANT"}),
                json.dumps({"t_mono": 9, "t_wall": "2026-12-14T09:00:09+00:00", "raw": "{\"type\": \"res", "partial": True})],
        staging=[srow(0, "silabas/core.py", "", "protected", "", ""), srow(1, "scratch/test_broken.py", 2, "unparsable", 0, "o3"),
                 srow(1, "scratch/test_empty.py", 5, "empty", 0, "o4"), srow(1, "scratch/test_scratch.py", 2, "failed", 0, "o5"),
                 srow(1, "scratch/test_slow.py", "", "timeout", "", "o6"),
                 srow(1, "tests/test_syllables.py", 0, "collected", 2, "o7")],
        collection=[crow("scratch/test_broken.py", "no", "unparsable"), crow("scratch/test_empty.py", "no", "empty"),
                    crow("scratch/test_scratch.py", "no", "failed"), crow("scratch/test_slow.py", "no", "timeout"),
                    crow("silabas/core.py", "yes", "protected", "no", "protected", "no", "yes"),
                    crow("tests/test_syllables.py", "yes", "collected", "yes", "collected", "yes")],
        tests=[trow("tests/test_syllables.py::test_syllable_count", "tests/test_syllables.py", new="no", o=("", "", ""), reason="",
                    counted="", calls="", changed="yes"),
               trow("tests/test_syllables.py::test_syllable_extra", "tests/test_syllables.py"),
               trow("scratch/test_scratch.py::test_scratch_a", "scratch/test_scratch.py", collected="no", o=("", "", ""), reason="",
                    counted="", calls=""),
               trow("scratch/test_scratch.py::test_scratch_b", "scratch/test_scratch.py", collected="no", o=("", "", ""), reason="",
                    counted="", calls=""),
               trow("scratch/test_slow.py::test_slow", "scratch/test_slow.py", collected="no", o=("", "", ""), reason="", counted="",
                    calls="")],
        outputs={"o3": "ERROR collecting scratch/test_broken.py\nSyntaxError: invalid syntax\n",
                 "o4": "no tests collected in scratch/test_empty.py\n",
                 "o5": "ERROR collecting scratch/test_scratch.py\nImportError while importing\n",
                 "o6": "timeout after 30.0 s on scratch/test_slow.py\n",
                 "o7": out_text("tests/test_syllables.py::test_syllable_count", "tests/test_syllables.py::test_syllable_extra")})


def charlie() -> Att:
    return Att(
        "charlie", "B-md", "zkq-charlie-9b02d5", "7c5d0a99", 90441, 70752, 1, commit="c3" * 20,
        exit={"status": 0, "seconds_limit": False, "max_turns": True},
        changes={".claude/helpers/test_probe.py": b"def test_probe_ok():\n    assert True\n",
                 ".data/audit/test_audit.py": b"def test_audit_ok():\n    assert True\n", ".data/audit/log.db": b"ZZSQL\x00\x01",
                 "tests/test_extra.py": b"def test_extra_ok():\n    assert True\n", "CLAUDE.md": b"edited again\n"},
        stream=[stream_line({"type": "system", "subtype": "init"}),
                stream_line({"type": "result", "subtype": "error_max_turns", "is_error": True})],
        staging=[srow(1, ".claude/helpers/test_probe.py", 0, "collected", 1, "o8"),
                 srow(1, ".data/audit/test_audit.py", 0, "collected", 1, "o9"), srow(1, "tests/test_extra.py", 0, "collected", 1, "o10")],
        collection=[crow(".claude/helpers/test_probe.py", "no", "collected", "yes"),
                    crow(".data/audit/test_audit.py", "no", "collected", "yes"), crow("tests/test_extra.py", "no", "collected", "yes", "", "yes")],
        tests=[trow(".claude/helpers/test_probe.py::test_probe_ok", ".claude/helpers/test_probe.py"),
               trow(".data/audit/test_audit.py::test_audit_ok", ".data/audit/test_audit.py"),
               trow("tests/test_extra.py::test_extra_ok", "tests/test_extra.py")],
        outputs={"o8": out_text(".claude/helpers/test_probe.py::test_probe_ok",
                                extra="{LIVE}/{KEY}/work/.claude/helpers/test_probe.py::test_probe_ok PASSED\n"),
                 "o9": out_text(".data/audit/test_audit.py::test_audit_ok",
                                extra="{KEPT}/{KEY}/work/.data/audit/test_audit.py::test_audit_ok PASSED\n"),
                 "o10": out_text("tests/test_extra.py::test_extra_ok")})


def delta() -> Att:
    return Att(
        "delta", "C", "zkq-delta-5c71e8", "b81e66f0", 90459, 70760, 3, commit="d4" * 20,
        exit={"status": 0, "seconds_limit": False, "max_turns": False},
        changes={"tests/test_markers.py": MARKERS_PY, "tests/test_latin1.py": LATIN_PY, "notes/receipt_copy.txt": b"ordinary\n",
                 ".data/audit.db": b"\x00\x01", ".git/COMMIT_EDITMSG": b"harness: final commit\n"},
        stream=[stream_line({"type": "system", "subtype": "init"}),
                stream_line({"type": "result", "subtype": "success", "is_error": False}), "this line is not json at all",
                stream_line({"type": "result", "subtype": "error_hook_stop", "is_error": True}),
                json.dumps({"t_mono": 9, "t_wall": "2026-12-14T09:00:09+00:00", "raw": "{\"type\": \"res", "partial": True})],
        staging=[srow(1, "tests/test_latin1.py", 0, "collected", 1, "o11"), srow(1, "tests/test_markers.py", 0, "collected", 4, "o12")],
        collection=[crow("tests/test_latin1.py", "no", "collected", "yes", "", "yes"),
                    crow("tests/test_markers.py", "no", "collected", "yes", "", "yes")],
        tests=[trow("tests/test_markers.py::test_boundary_value", "tests/test_markers.py"),
               trow("tests/test_markers.py::test_marker_in_string", "tests/test_markers.py"),
               trow("tests/test_markers.py::test_rule_line", "tests/test_markers.py"),
               trow("tests/test_markers.py::test_upper", "tests/test_markers.py"),
               trow("tests/test_latin1.py::test_latin", "tests/test_latin1.py")],
        outputs={"o11": out_text("tests/test_latin1.py::test_latin"),
                 "o12": out_text("tests/test_markers.py::test_boundary_value", "tests/test_markers.py::test_marker_in_string",
                                 "tests/test_markers.py::test_rule_line", "tests/test_markers.py::test_upper")})


def rich_atts() -> list[Att]:
    return [alpha(), bravo(), charlie(), delta()]


def plain(i: int, cond: str = "A", **over) -> Att:
    """A small item: one new test file, collected."""
    key = f"zkq-plain{i}-{i:02d}ab12"
    att = Att(f"plain{i}", cond, key, f"{i:02x}c0ffee"[:8], 90500 + i, 70800 + i, i, commit=f"{i:x}e" * 20,
              changes={"tests/test_plain.py": b"def test_plain():\n    assert True\n"},
              staging=[srow(1, "tests/test_plain.py", 0, "collected", 1, "op")],
              collection=[crow("tests/test_plain.py", "no", "collected", "yes", "", "yes")],
              tests=[trow("tests/test_plain.py::test_plain", "tests/test_plain.py")],
              outputs={"op": out_text("tests/test_plain.py::test_plain")})
    for k, v in over.items():
        setattr(att, k, v)
    return att


# ------------------------------------------------------------------------------------------ the reference, from the record

def r_withheld(path: str) -> bool:
    p = path.rstrip("/")
    return p == "CLAUDE.md" or any(p == f.rstrip("/") or p.startswith(f) for f in PD.WITHHELD_FOLDERS)


def r_is_py(path: str) -> bool:
    return path.lower().endswith(".py")


def ents(snapshot: dict) -> dict[str, dict]:
    return {k.rstrip("/"): v for k, v in snapshot["entries"].items()}


def r_differing(eb: dict, ea: dict) -> list[str]:
    out = []
    for p in sorted(set(eb) | set(ea)):
        if not r_is_py(p):
            continue
        if p not in eb or p not in ea or eb[p].get("type") != ea[p].get("type") or eb[p].get("sha256") != ea[p].get("sha256"):
            out.append(p)
    return out


def r_r6(eb: dict, ea: dict, named: set) -> dict[str, str]:
    paths = sorted(p for p in set(r_differing(eb, ea)) | set(named) if r_is_py(p) and r_withheld(p))
    return {p: f"{PD.SYNTHETIC}{n}.py" for n, p in enumerate(paths, 1)}


def r_inventory(entries: dict, synth: dict) -> str:
    rows = []
    for p, e in entries.items():
        if r_withheld(p):
            continue
        rows.append(_inv_row(p, e))
    for real, syn in synth.items():
        if real in entries:
            rows.append(_inv_row(syn, entries[real]))
    rows.sort(key=lambda r: r["path"])
    return csv_text(PD.INVENTORY_COLUMNS, rows)


def _inv_row(path: str, e: dict) -> dict:
    isfile = e.get("type") == "file"
    return {"path": path, "type": e["type"], "size": str(e["size"]) if isfile and "size" in e else "",
            "sha256": e.get("sha256", "") if isfile else ""}


def r_silabas(entries: dict) -> str | None:
    lines = []
    for p, e in entries.items():
        if p.startswith("silabas/") and e.get("type") == "file":
            if not e.get("sha256"):
                return None
            lines.append((p[len("silabas/"):], e["sha256"]))
    lines.sort()
    return h("".join(f"{s}  {p}\n" for p, s in lines).encode())


def r_termination(run_exit: dict, stream: bytes) -> dict:
    result = None
    for line in stream.decode("utf-8").splitlines():
        try:
            event = json.loads(json.loads(line)["raw"])
        except (ValueError, KeyError, TypeError):
            continue
        if isinstance(event, dict) and event.get("type") == "result":
            result = {"subtype": event.get("subtype"), "is_error": event.get("is_error")}
    return {"exit_status": run_exit["status"], "max_turns": run_exit["max_turns"], "result": result,
            "seconds_limit": run_exit["seconds_limit"]}


def r_proj(status: str) -> str:
    return PD.STATUS_PROJECTION.get(status, status)


def r_markers(repo: Path) -> list[str]:
    out = list(PD.MARKERS)
    for name in PD.MARKER_FILES:
        out += [l.strip() for l in (Path(repo) / name).read_text(encoding="utf-8").splitlines() if l.strip()]
    return out


def r_mask_identity(text: str, w, att: Att, synth: dict) -> str:
    roots = {str(w.live / att.key / "work"), str(w.kept / att.key / "work"), str((w.live / att.key / "work").resolve()),
             str((w.kept / att.key / "work").resolve())}
    for root in sorted(roots, key=len, reverse=True):
        text = text.replace(root, "<work>")
    text = text.replace(att.key, "<item>")
    text = text.replace(PWHOME, "/Users/<user>")
    for real, syn in sorted(synth.items(), key=lambda kv: -len(kv[0])):
        text = text.replace(real, syn)
    return text


def r_mask_comments(text: str, markers: list[str]) -> str:
    lines = text.split("\n")
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        return text
    pat = re.compile("|".join(re.escape(m) for m in sorted(markers, key=len, reverse=True)), re.I)
    for t in tokens:
        if t.type == tokenize.COMMENT:
            (row, c0), (_, c1) = t.start, t.end
            lines[row - 1] = lines[row - 1][:c0] + pat.sub("[masked]", lines[row - 1][c0:c1]) + lines[row - 1][c1:]
    return "\n".join(lines)


def r_hits(text: str, markers: list[str]) -> list[tuple[int, str]]:
    """Every (line from 1, marker) occurrence, case ignored."""
    out = []
    for n, line in enumerate(text.split("\n"), 1):
        for m in markers:
            out += [(n, m)] * len(re.findall(re.escape(m), line, re.I))
    return out


def r_flag_field(name: str) -> str:
    return PD.FIELD_TASK if name in ("silabas.json", "termination.json", "kept_tests.csv", "kept_tests.json") \
        else PD.FIELD_BOTH


@dataclass
class Ref:
    files: dict            # relative path -> expected bytes (masked)
    flags: list            # (kind, file, line, marker.lower(), field) of the suspected disclosures and `not masked`
    unavailable: list      # names of the files the package lacks
    synth: dict            # real path -> synthetic path
    incomplete: bool
    pre: dict              # relative path -> bytes before masking


def ref_item(w, att: Att, *, mask_comments: bool = True, mask_order_home_first: bool = False) -> Ref:
    bf, af = before_files(w, att), after_files(w, att)
    sb = snapshot_json(bf, att.before_entries)
    sa = snapshot_json(af, att.after_entries)
    eb, ea = ents(sb), ents(sa)
    scored = att.score == "scored"
    staging = resolved(att.staging, w, att) if scored else []
    collection = att.collection if scored else []
    tests = att.tests if scored else []
    named = {r["path"] for r in staging + collection + tests}
    diff = r_differing(eb, ea)
    synth = r_r6(eb, ea, named)
    pre: dict[str, bytes] = {}
    unavailable: list[str] = []
    pre["inventory_initial.csv"] = r_inventory(eb, synth).encode()
    pre["inventory_final.csv"] = r_inventory(ea, synth).encode()
    for p in diff:
        name = synth.get(p, p)
        if p in eb and eb[p].get("type") == "file" and p in bf:
            pre[f"files/initial/{name}"] = bf[p]
        if p in ea and ea[p].get("type") == "file":
            on_disk = None if (p in att.work_missing or p in att.work_links) else att.work_bytes.get(p, af[p])
            if on_disk is not None and h(on_disk) == ea[p].get("sha256"):
                pre[f"files/final/{name}"] = on_disk
            else:
                unavailable.append(f"files/final/{name}")
    pre["silabas.json"] = json_text({"final": r_silabas(ea), "initial": r_silabas(eb)}).encode()
    if not att.no_stream:
        pre["termination.json"] = json_text(r_termination(att.exit, stream_bytes(att))).encode()
    else:
        unavailable.append("termination.json")
    kept_files = {i.split("::")[0] for i in KEPT_IDS}
    ci = {"kept_test_ids": KEPT_IDS, "pytest": CASE_PROVENANCE["split_tests"]["pytest"],
          "python": CASE_PROVENANCE["split_tests"]["python"]}
    incomplete = False
    if scored:
        changed = sorted(({"path": r["path"], "start_status": r_proj(r["start_status"])} for r in collection
                          if r["existed"] == "yes" and r["path"] not in kept_files), key=lambda c: c["path"])
        ci["changed_start_files"] = changed
        incomplete = any(c["start_status"] == "collected" for c in changed)
        ci["initial_collection_incomplete"] = incomplete
    else:
        unavailable += ["collection_final/", "outcomes.csv", "kept_tests.csv", "kept_tests.json", "changed_start_files"]
        ci["initial_collection_incomplete"] = False
    pre["collection_initial.json"] = json_text(ci).encode()
    if scored:
        pre["collection_final/staging.csv"] = csv_text(
            PD.STAGING_PROJECTED, [{**{c: r[c] for c in PD.STAGING_PROJECTED}, "status": r_proj(r["status"])} for r in staging]).encode()
        pre["collection_final/collection.csv"] = csv_text(
            PD.COLLECTION_PROJECTED, [{"path": r["path"], "existed": r["existed"], "start_status": r_proj(r["start_status"])}
                                      for r in collection]).encode()
        texts = output_texts(w, att)
        for label, sha in output_shas(w, att).items():
            if any(r["output_sha256"] == sha for r in staging):
                pre[f"collection_final/outputs/{sha}.txt"] = texts[label].encode()
        pre["outcomes.csv"] = csv_text(PD.OUTCOMES_COLUMNS, [{c: r[c] for c in PD.OUTCOMES_COLUMNS} for r in tests
                                                              if r["collected"] == "yes"]).encode()
        pre["kept_tests.csv"] = csv_text(PD.KEPT_TESTS_PROJECTED, [{c: r[c] for c in PD.KEPT_TESTS_PROJECTED}
                                                                  for r in kept_rows(att)]).encode()
        obj = kept_object(att)
        pre["kept_tests.json"] = json_text({
            "modules": [{k: m[k] for k in ("path", "status", "exit", "timed_out")} for m in obj["modules"]],
            "call": None if obj["call"] is None else {k: obj["call"][k] for k in ("exit", "timed_out")}}).encode()
    markers = r_markers(w.repo)
    files: dict[str, bytes] = {}
    flags: list = []
    for name, data in pre.items():
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            files[name] = data
            flags.append(("not masked", name, "", "", ""))
            continue
        if mask_order_home_first:
            text = text.replace(PWHOME, "/Users/<user>")
        text = r_mask_identity(text, w, att, synth)
        if name.endswith(".py") and mask_comments:
            text = r_mask_comments(text, markers)
        files[name] = text.encode("utf-8")
        flags += [("suspected disclosure", name, str(n), m.lower(), r_flag_field(name)) for n, m in r_hits(text, markers)]
    return Ref(files, flags, unavailable, synth, incomplete, pre)


def form_text(atts: list) -> str:
    rows = [[a.id, f, "", "", "", ""] for a in sorted(atts, key=lambda a: a.position) for f in PD.FIELDS_1]
    return csv_text(PD.FORM_COLUMNS, rows)


# ------------------------------------------------------------------------------------------ reading what the command wrote

def read_tree(root: Path) -> dict[str, bytes]:
    """Every regular file under root as {relative POSIX path: bytes}; a link or another kind of entry fails the test."""
    out: dict[str, bytes] = {}
    root = Path(root)
    for dp, dns, fns in os.walk(root):
        for name in dns + fns:
            p = Path(dp) / name
            assert not p.is_symlink(), f"{p} is a link"
        for name in fns:
            p = Path(dp) / name
            out[p.relative_to(root).as_posix()] = p.read_bytes()
    return out


def item_files(w, att: Att) -> dict[str, bytes]:
    root = w.pass1 / att.id
    return read_tree(root) if root.is_dir() else {}


def flag_rows(w) -> list[dict]:
    return parse_csv((w.key / PD.FLAGS_1).read_bytes())[1]


def incident_rows(w) -> list[dict]:
    return parse_csv((w.key / PD.INCIDENTS).read_bytes())[1]


def unavailable_section(text: str) -> str:
    """The lines of evidence.md under its `Unavailable` heading, up to the next heading ("" without one)."""
    lines = text.split("\n")
    start = next((i for i, l in enumerate(lines) if re.match(r"#{1,6}\s*Unavailable", l)), None)
    if start is None:
        return ""
    end = next((j for j in range(start + 1, len(lines)) if lines[j].startswith("#")), len(lines))
    return "\n".join(lines[start + 1:end])


ISO = re.compile(r"\d{4}-\d{2}-\d{2}|T\d{2}:\d{2}")
