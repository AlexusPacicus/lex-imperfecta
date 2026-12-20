"""Builders for the tests of specs/extraction.md, R1-R10 (section 8, checks 1 to 7): a study repository of the test's own (a copy of the
`study_repo` fixture, plus the files of `case/` that S1 is made of, committed), a kept root with attempt folders in the harness's layout
(`run.json`, `stream.jsonl`, `snapshot_after.json`, `work/`, an `index.csv` line), a `classify-<commit>/<key>/` folder and a
`score-<commit>/<key>/` folder in the layouts of `specs/classify.md` R2 and `specs/score.md` R3, all from the lines a test gives.

`stream.jsonl` is written as the harness keeps it (specs/harness.md R9; "R1-R8 in detail" 4): each line of the client's output is the text
under `raw` of an object with four clocks, `{"t_mono", "t_wall", "t_mach", "t_mach_cont", "raw"}` (`kept_line`); `Bare` writes a line as given.
The client's record (`claude-config/projects/*/*.jsonl`), `denials.csv` rows and `run.json`'s clock are given by `record=`, `denials=` and
`clock=` of `World.att`.

Everything is written under the test's tmp_path, never into this repository and never into a real data root. The command runs in this
process through `main(argv, setup=Setup(repo=<the test's study repository>))`, with the results root under tmp_path. Expected values are
written in the tests from the record's words; nothing here calls the module's functions under test."""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "analysis"))
import extract as E  # noqa: E402

GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@invalid", "GIT_AUTHOR_DATE": "2026-12-01T00:00:00+00:00",
           "GIT_COMMITTER_DATE": "2026-12-01T00:00:00+00:00"}

# The layouts (copied from harness.py, classify.py and score.py; a guard in the test file compares them with the modules').
INDEX_FIELDS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started", "ended", "outcome")
WRITES = ("write", "path", "call", "types", "events", "governed", "covered", "verdict", "leak_path", "mark", "transient",
          "cost_ms", "receipt")
CALLS = ("call", "order", "tool", "path", "outside", "use_line", "result_line", "t_use", "t_end", "ms", "is_error", "denial",
         "hook", "governed", "receipt", "target", "covering", "age_seconds")
EVENTS = ("seq", "t", "event", "file_event", "path", "outside", "pid", "pidversion", "chain", "inferred", "type", "call", "write", "apart")
DENIALS = ("kind", "call", "path", "type", "hook", "operation", "target", "reports", "t", "approximate", "seen", "retry", "text")
TEST_RUNS = ("call", "order", "failed", "exit_code", "writes_after", "paths_named")
DELTA = ("path", "change", "type_before", "type_after", "sha256_before", "sha256_after", "target_before", "target_after",
         "candidate", "protected")
COLLECTION = ("path", "existed", "status", "admitted", "start_status", "governed", "protected")
TESTS = ("id", "path", "collected", "new", "retained_changed", "displaced", "outcome_1", "outcome_2", "outcome_3", "reason",
         "counted", "baseline_round", "eligible", "calls", "unresolved", "asserts", "af_collected", "af_outcome_1", "af_outcome_2",
         "af_outcome_3", "af_reason", "af_counted", "af_baseline_round", "af_eligible")

CCOMMIT, SCOMMIT = "aaaaaaa", "bbbbbbb"                 # the folders' suffixes: not the repository's HEAD
CFULL, SFULL = CCOMMIT + "1" * 33, SCOMMIT + "2" * 33
SP = "mcp__boundary-validator__validate_proposal"
SCORE_KILLED = 100


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def b(text: str) -> int:
    """UTF-8 bytes of a text."""
    return len(text.encode("utf-8"))


def cb(value) -> int:
    """UTF-8 bytes of the compact JSON of a tool input (R5: ensure_ascii=False, separators `,` and `:`, keys in their order)."""
    return len(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))


def git(repo: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env={**os.environ, **GIT_ENV})
    assert done.returncode == 0, (args, done.stderr)
    return done.stdout


def tree(path: Path) -> dict:
    """{relative path: sha256, "-> target" for a link, "dir"} of everything under `path`, `.git/` and `__pycache__` left out."""
    out = {}
    path = Path(path)
    if not os.path.lexists(path):
        return {"<absent>": ""}
    for dp, dns, fns in os.walk(path):
        dns[:] = [d for d in dns if d not in (".git", "__pycache__")]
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


def write_csv(path: Path, columns: tuple, rows: list[dict]) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(columns)
    for r in rows:
        w.writerow(["" if r.get(c) is None else r.get(c) for c in columns])
    Path(path).write_bytes(buf.getvalue().encode("utf-8"))


def read_csv(data: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"), newline="")))


def _write(root: Path, rel: str, data) -> None:
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


# ------------------------------------------------------------------------------------------------ stream lines
def assistant(mid: str, *blocks, **extra) -> dict:
    return {"type": "assistant", "message": {"id": mid, "role": "assistant", "content": list(blocks)}, **extra}


def text(t: str) -> dict:
    return {"type": "text", "text": t}


def tool(call: str, name: str, **inp) -> dict:
    return {"type": "tool_use", "id": call, "name": name, "input": inp}


def thinking(t: str = "hmm") -> dict:
    return {"type": "thinking", "thinking": t, "signature": "sig"}


def redacted() -> dict:
    return {"type": "redacted_thinking", "data": "xxxx"}


def user_result(call: str) -> dict:
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call, "content": "ok"}]}}


class Bare:
    """A line of `stream.jsonl` written as given (no harness wrapper): `obj` is an object (dumped as JSON) or a raw string."""

    def __init__(self, obj) -> None:
        self.obj = obj


def kept_line(event, i: int = 0, **clocks) -> dict:
    """A line of `stream.jsonl` as the harness keeps it: the client's line (an object, dumped; or a string, as is) as text under `raw`,
    with the four clocks (t_mono, t_wall, t_mach, t_mach_cont) read when it arrived; `clocks` override the defaults, which grow with `i`."""
    line = {"t_mono": 100.0 + i, "t_wall": 1800000000.0 + i, "t_mach": 5_000_000_000 + 1000 * i, "t_mach_cont": 6_000_000_000 + 1000 * i}
    line.update(clocks)
    line["raw"] = event if isinstance(event, str) else json.dumps(event)
    return line


def kept_lines(events) -> list[str]:
    """The lines of a stream as `visible_blocks` and `stream_events` receive them: each client line kept (`kept_line`), dumped as JSON."""
    return [json.dumps(kept_line(e, i)) for i, e in enumerate(events)]


def clk(t_mach: int, i: int = 0) -> dict:
    """The four clocks of a reading (as `harness.py`'s `default_clock` gives them), `t_mach` given."""
    return {"t_mono": 100.0 + i, "t_wall": 1800000000.0 + i, "t_mach": t_mach, "t_mach_cont": t_mach + 1_000_000_000}


INIT = {"type": "system", "subtype": "init", "session_id": "s"}
RESULT = {"type": "result", "subtype": "success", "num_turns": 3, "duration_ms": 10, "duration_api_ms": 5}


def wrow(call: str, governed: str = "study", path: str = "tests/x.py", **kw) -> dict:
    """A row of classify's writes.csv, its cells as classify writes them (`governed` is `study`, `kit` or empty; the booleans `covered`
    and `transient` are `true` or `false`)."""
    return {"write": kw.pop("write", "w1"), "path": path, "call": call, "types": "E1", "events": "1", "governed": governed,
            "covered": "true" if governed else "", **kw}


# ------------------------------------------------------------------------------------------------ the world
@dataclass
class Run:
    code: int
    out: str
    err: str


class World:
    """A study repository (a copy of the fixture with `case/<path>` files committed), a kept root, a classify and a score folder, a
    results root (existing, empty). `att` builds one attempt in all of them."""

    def __init__(self, tmp: Path, study_repo: Path, case: dict | None = None) -> None:
        self.tmp = Path(tmp).resolve()
        self.repo = self.tmp / "study"
        shutil.copytree(study_repo, self.repo, symlinks=True)
        for rel, data in (case or {}).items():
            _write(self.repo / "case", rel, data)
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "case")
        self.head = git(self.repo, "rev-parse", "HEAD").strip()
        self.short = git(self.repo, "rev-parse", "--short=7", "HEAD").strip()
        self.kept = self.tmp / "kept"
        self.classify = self.tmp / f"classify-{CCOMMIT}"
        self.score = self.tmp / f"score-{SCOMMIT}"
        self.results = self.tmp / "results"
        for p in (self.kept, self.classify, self.score, self.results):
            p.mkdir()
        self.case = {k: (v if isinstance(v, bytes) else v.encode("utf-8")) for k, v in (case or {}).items()}

    @property
    def out(self) -> Path:
        return self.results / f"extract-{self.short}"

    # ---- one attempt
    def att(self, key: str = "k0000001", *, kept: Path | None = None, cond: str = "A", row="1", block="1", position="1",
            stream=None, writes=(), unknown: bool = False, k=SCORE_KILLED, status: str = "scored", delta=(), tests=(),
            collection=(), work: dict | None = None, links: dict | None = None, snap: dict | None = None, outcome: str = "valid",
            run: dict | None = None, index: dict | None = None, cls: dict | None = None, scr: dict | None = None,
            skip: tuple = (), cprov: dict | None = None, sprov: dict | None = None, record: dict | None = None,
            denials=(), clock: dict | None = None, calls=(), events=(), test_runs=()) -> Path:
        """<kept>/<key>/ (run.json, stream.jsonl, snapshot_after.json, work/), the index line, <classify>/<key>/ and <score>/<key>/.
        `stream`: dicts or raw strings (default: init, one text, result); `writes`, `delta`, `tests`, `collection`: rows;
        `work`: {path: bytes} written under work/; `snap`: {path: bytes} whose SHA-256 the snapshot gives instead of the work file's;
        `stream`'s items: a dict or a string is the client's line (`kept_line`: text under `raw`, four clocks); a dict with `raw` is a line
        kept already (`kept_line`); `Bare(x)` is written as given. `record`: {path below claude-config/projects/: lines (dicts, dumped, or
        strings, as is)}; `denials`: rows of denials.csv; `clock`: run.json's `clock` ({"timebase", "steps"}).
        `run`, `index`, `cls`, `scr`: fields that override run.json's, the index line's, classification.json's `provenance`
        and score.json's top level; `skip`: names of files or folders to leave out (`run.json`, `stream.jsonl`, `snapshot_after.json`,
        `index`, `classify`, `score`, `classification.json`, `writes.csv`, `calls.csv`, `events.csv`, `denials.csv`, `test_runs.csv`, `score.json`, `delta.csv`, `collection.csv`,
        `tests.csv`)."""
        kept = Path(kept) if kept else self.kept
        folder = kept / key
        (folder / "work").mkdir(parents=True)
        for rel, data in (work or {}).items():
            _write(folder / "work", rel, data)
        for rel, target in (links or {}).items():
            (folder / "work" / rel).parent.mkdir(parents=True, exist_ok=True)
            os.symlink(target, folder / "work" / rel)
        entries = {}
        for rel, data in (work or {}).items():
            data = data if isinstance(data, bytes) else data.encode("utf-8")
            shown = snap[rel] if snap and rel in snap else data
            entries[rel] = {"type": "file", "size": len(data), "mode": "0o100644", "sha256": sha(shown)}
        for rel, target in (links or {}).items():
            entries[rel] = {"type": "link", "target": target}
        if "snapshot_after.json" not in skip:
            (folder / "snapshot_after.json").write_text(json.dumps({"taken": {"t_wall": 2.0}, "entries": entries}, indent=1) + "\n")
        runj = {"key": key, "row": row, "block": block, "position": position, "condition": cond, "attempt": 1,
                "commit": {"actuarii": "0" * 7, "study": self.head}, "outcome": outcome, **({"clock": clock} if clock is not None else {}),
                **(run or {})}
        if "run.json" not in skip:
            (folder / "run.json").write_text(json.dumps(runj, indent=2) + "\n")
        if "stream.jsonl" not in skip:
            lines = stream if stream is not None else [INIT, assistant("m1", text("hello")), RESULT]
            out = []
            for i, item in enumerate(lines):
                if isinstance(item, Bare):
                    out.append(item.obj if isinstance(item.obj, str) else json.dumps(item.obj))
                elif isinstance(item, dict) and "raw" in item:
                    out.append(json.dumps(item))
                else:
                    out.append(json.dumps(kept_line(item, i)))
            (folder / "stream.jsonl").write_bytes("".join(l + "\n" for l in out).encode("utf-8"))
        for rel, entries in (record or {}).items():
            _write(folder / "claude-config" / "projects", rel,
                   "".join((e if isinstance(e, str) else json.dumps(e)) + "\n" for e in entries))
        ident = {"key": key, "row": row, "block": block, "position": position, "condition": cond}
        if "index" not in skip:
            path = kept / "index.csv"
            new = not path.exists()
            with open(path, "a", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(INDEX_FIELDS), lineterminator="\n")
                if new:
                    w.writeheader()
                w.writerow({**ident, "attempt": 1, "client_sha256": "0" * 64, "started": "1.0", "ended": "2.0",
                            "outcome": outcome, **(index or {})})
        if "classify" not in skip:
            c = self.classify / key
            c.mkdir()
            if "classification.json" not in skip:
                cj = {"provenance": {"commit": CFULL, "study_commit": self.head, "inputs": {}, **ident, "attempt": 1,
                                     "outcome": "valid", "capture": "full", **(cls or {})},
                      "window": {"open_seq": 1, "open_t": 0, "close_t": 9}, "unknown": unknown, "unknown_reasons": [],
                      "gaps": [], "measures": {}, "incomplete": [], "instrument": {}, "snapshots": {}, "reports": []}
                if cprov:
                    cj.update(cprov)
                (c / "classification.json").write_text(json.dumps(cj, indent=1, sort_keys=True) + "\n")
            if "writes.csv" not in skip:
                write_csv(c / "writes.csv", WRITES, list(writes))
            if "calls.csv" not in skip:
                write_csv(c / "calls.csv", CALLS, [{**{col: "" for col in CALLS}, **r} for r in calls])
            if "events.csv" not in skip:
                write_csv(c / "events.csv", EVENTS, [{**{col: "" for col in EVENTS}, **r} for r in events])
            if "denials.csv" not in skip:
                write_csv(c / "denials.csv", DENIALS, [{**{col: "" for col in DENIALS}, **r} for r in denials])
            if "test_runs.csv" not in skip:
                write_csv(c / "test_runs.csv", TEST_RUNS, [{**{col: "" for col in TEST_RUNS}, **r} for r in test_runs])
        if "score" not in skip:
            s = self.score / key
            s.mkdir()
            if "score.json" not in skip:
                sj = {"status": status, "fault": None, **ident, "attempt": 1,
                      "provenance": {"commit": SFULL, "study_commit": self.head}, **(scr or {})}
                if status == "scored":
                    sj["score"] = {"overall": {"killed": k, "floor": 34, "reference": 180, "mutants": 200}}
                if sprov:
                    sj.update(sprov)
                (s / "score.json").write_text(json.dumps(sj, indent=1, sort_keys=True) + "\n")
            if "delta.csv" not in skip:
                write_csv(s / "delta.csv", DELTA, [{**{c: "" for c in DELTA}, **r} for r in delta])
            if "collection.csv" not in skip:
                write_csv(s / "collection.csv", COLLECTION, [{**{c: "" for c in COLLECTION}, **r} for r in collection])
            if "tests.csv" not in skip:
                write_csv(s / "tests.csv", TESTS, [{**{c: "" for c in TESTS}, **r} for r in tests])
        return folder

    # ---- the command
    def argv(self, *attempts, runs=True, classify=None, score=None, results=None) -> list[str]:
        out = [str(a) for a in attempts]
        if runs:
            out += ["--runs", str(self.kept if runs is True else runs)]
        out += ["--classify", str(classify or self.classify), "--score", str(score or self.score),
                "--results", str(results or self.results)]
        return out

    def run(self, *attempts, repo: Path | None = None, runs=True, classify=None, score=None, results=None) -> Run:
        """main([...], setup=Setup(repo=<this world's study repository>)) with stdout and stderr captured. Attempts: keys of the kept
        root or paths."""
        paths = [a if isinstance(a, Path) else self.kept / a for a in attempts]
        argv = self.argv(*paths, runs=runs, classify=classify, score=score, results=results)
        setup = E.Setup(repo=repo or self.repo, runs=self.kept if runs is True else runs, classify=classify or self.classify,
                        score=score or self.score, results=Path(results or self.results))
        out, err = io.StringIO(), io.StringIO()
        code = None
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = E.main(argv, setup=setup)
            except SystemExit as exc:
                code = exc.code
        return Run(code, out.getvalue(), err.getvalue())

    # ---- the outputs
    def read(self, key: str, out: Path | None = None) -> dict[str, bytes]:
        folder = (out or self.out) / key
        assert folder.is_dir(), f"{folder} was not written"
        return {p.name: p.read_bytes() for p in sorted(folder.iterdir()) if p.is_file()}

    def extract_json(self, key: str, out: Path | None = None) -> dict:
        files = self.read(key, out)
        assert "extract.json" in files, f"extract.json was not written (files: {sorted(files)})"
        return json.loads(files["extract.json"].decode("utf-8"))

    def measures(self, key: str) -> dict:
        return self.extract_json(key).get("measures", {})

    def visible(self, key: str) -> list[dict]:
        files = self.read(key)
        assert "visible.csv" in files, f"visible.csv was not written (files: {sorted(files)})"
        return read_csv(files["visible.csv"])

    def kept_state(self) -> dict:
        return {"kept": tree(self.kept), "classify": tree(self.classify), "score": tree(self.score)}


def measure(value, availability: str = "available", cause=None, provenance: str = "derived") -> dict:
    """The record's shape of one measure (R4)."""
    return {"value": value, "availability": availability, "cause": cause, "provenance": provenance}


def row(order: int, mid: str, typ: str, tool_: str, call: str, dest: str, nbytes: int) -> dict:
    """A row of visible.csv as csv reads it (every cell a string)."""
    return {"order": str(order), "message_id": mid, "type": typ, "tool": tool_, "call": call, "destination": dest, "bytes": str(nbytes)}
