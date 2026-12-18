#!/usr/bin/env python3
"""The extraction of the descriptive measures of lex-imperfecta (`specs/extraction.md`): reads one
valid kept attempt, its classification and its score, and writes the per-run measures that
`specs/reporting.md` shows and that neither `classify.py` nor `score.py` computes. Implemented:
R1-R8 (inputs, command, refusals, provenance, bytes); R9-R10 in progress (contracts only).

    python3 analysis/extract.py <attempt>... --classify <folder> --score <folder>
                                [--runs <kept root>] [--results <root>]

Standard library only, Python 3.11.6. Outputs, in `<root>/extract-<commit>/<key>/` (R2 and "R1-R8 in
detail"): `extract.json`, `visible.csv` (R5), `test_bytes.csv` (R7); the files of R9-R16 come with
their own cycles. An attempt refused alone is a line of `<root>/extract-<commit>/refused.csv`.
"""
from __future__ import annotations

import argparse
import csv
import re
import secrets
import shutil
import difflib
import hashlib
import io
import json
import os
import subprocess
import sys
import tokenize
from dataclasses import dataclass
from pathlib import Path

ANALYSIS = Path(__file__).resolve().parent
REPO = ANALYSIS.parent
RESULTS = Path.home() / "Documents" / "NGI" / "lex-imperfecta-results"      # R2's default <root>

PROPOSAL_TOOL = "mcp__boundary-validator__validate_proposal"               # R5
WRITE_TOOLS = ("Write", "Edit", "MultiEdit")                                # R5, D2
DESTINATIONS = ("proposal", "wrote", "denied or refused", "rest")          # R5, I2
THINKING_TYPES = ("thinking", "redacted_thinking")                          # R5 in detail 4
AVAILABILITIES = ("available", "unknown", "unavailable", "not applicable", "undefined")   # R4
PROVENANCES = ("observed", "derived")                                       # R4
VISIBLE_COLUMNS = ("order", "message_id", "type", "tool", "call", "destination", "bytes")    # R5 in detail 4
TEST_BYTES_COLUMNS = ("path", "change", "bytes", "size", "flag")            # R7 in detail 6
TEST_BYTES_FLAGS = ("unparsable outside tests/", "missing from S1", "cannot be read", "bytes differ from snapshot",
                    "cannot be decoded")                                    # R7 in detail 6
REFUSED_COLUMNS = ("key", "reason")                                         # R3 in detail 2
COUNTED_CHANGES = ("created", "modified")                                   # R7
FLOOR, REFERENCE = 34, 180                                                  # R7, quality per kB
INJECTED_COLUMNS = ("order", "source", "kind", "category", "hook", "content_bytes", "content_availability",
                    "content_cause", "rendered_bytes", "rendered_availability", "rendered_cause")   # R9 in detail 4
TEXT_FIELDS = {"hook_success": "content", "instructions": "files[].content", "sandbox_instructions": "content",
               "skill_listing": "content", "mcp_instructions_delta": "addedBlocks", "silent_turn_reminder": "text",
               "model": "text", "edited_text_file": "snippet", "date": "date"}   # R9, D4 (2.1.330)
CATEGORIES = ("announcement", "CLAUDE.md", "hook output", "denial", "reminder")  # R9 in detail 3
TOKEN_MEASURES = {"input_tokens": ("input_tokens",),
                  "cache_creation_input_tokens": ("cache_creation_input_tokens",),
                  "cache_creation_5m_input_tokens": ("cache_creation", "ephemeral_5m_input_tokens"),
                  "cache_creation_1h_input_tokens": ("cache_creation", "ephemeral_1h_input_tokens"),
                  "cache_read_input_tokens": ("cache_read_input_tokens",)}      # R10 in detail 5: paths in `usage`
CLIENT_STEPS = ("client_start", "client_exit", "wait_end")                  # R10 in detail 6: run.json's steps
CLOCKS = ("t_mono", "t_wall", "t_mach", "t_mach_cont")                      # specs/harness.md R9, R15
VISIBLE_MEASURES = ("visible_bytes", "visible_bytes_proposal", "visible_bytes_wrote",
                    "visible_bytes_denied_or_refused", "visible_bytes_rest", "thinking_blocks")   # R5 in detail 4


class Refused(Exception):
    """R3: the whole extraction (exit 2) or, from extract_attempt, one attempt alone (exit 1)."""


@dataclass
class Setup:
    """repo: the study's repository (S1 and the commit); runs: the kept root (None: the first attempt's
    parent); classify, score: the classify-<commit> and score-<commit> folders; results: the root."""
    repo: Path = REPO
    runs: Path | None = None
    classify: Path | None = None
    score: Path | None = None
    results: Path = RESULTS


def measure(value, availability: str = "available", cause: str | None = None, provenance: str = "derived") -> dict:
    """R4: {"value", "availability", "cause", "provenance"}: value null and a cause unless available."""
    if availability == "available":
        return {"value": value, "availability": availability, "cause": None, "provenance": provenance}
    return {"value": None, "availability": availability, "cause": cause, "provenance": provenance}


def compact(value) -> str:
    """R5, D1: `value` as json.dumps(value, ensure_ascii=False, separators=(",", ":")), keys in their order."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def check_committed(setup: Setup) -> str:
    """R3 in detail 2: Refused when the repository has no commit or a path under `analysis/` has an
    uncommitted change (staged, unstaged or untracked; a path with a `__pycache__` component aside).
    Returns the full HEAD."""
    repo = Path(setup.repo)
    head = _git(repo, "rev-parse", "--verify", "HEAD")
    if head is None or not head.strip():
        raise Refused(f"the repository {repo} has no commit, or git failed")
    status = _git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", "analysis")
    if status is None:
        raise Refused(f"git status failed in {repo}")
    for entry in status.split("\0"):
        if entry.strip() and "__pycache__" not in entry[3:].split("/"):
            raise Refused(f"uncommitted change under analysis/ in {repo}: {entry[3:]}")
    return head.strip()


def _git(repo: Path, *args: str) -> str | None:
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None


def visible_blocks(lines: list[str], write_calls: set | None) -> list[dict]:
    """R5 and detail 4: the rows of `visible.csv` ({column: value} of VISIBLE_COLUMNS, `order` and `bytes`
    integers) from the lines of `stream.jsonl` as the harness keeps them (an event is the text under a line's
    `raw`, parsed: stream_events), each block of each `assistant` event once (an event whose
    `message.id` and `content` equal an earlier event's is skipped). `write_calls`: the `call` values of
    `writes.csv`, or None when it cannot be read (then a write tool's destination is empty)."""
    rows: list[dict] = []
    seen: set = set()
    for line in lines:
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict) or event.get("type") != "assistant":
            continue
        message = event.get("message") if isinstance(event.get("message"), dict) else {}
        content = message.get("content")
        if not isinstance(content, list):
            continue
        identity = (json.dumps(message.get("id")), json.dumps(content, sort_keys=True, ensure_ascii=False))
        if identity in seen:
            continue
        seen.add(identity)
        for block in content:
            kind = block.get("type", "") if isinstance(block, dict) else ""
            tool = call = ""
            destination, size = "rest", 0
            if kind == "text":
                text = block.get("text")
                size = len(text.encode("utf-8")) if isinstance(text, str) else 0
            elif kind == "tool_use":
                tool, call = str(block.get("name") or ""), str(block.get("id") or "")
                size = len(compact(block.get("input", {})).encode("utf-8"))
                if tool == PROPOSAL_TOOL:
                    destination = "proposal"
                elif tool in WRITE_TOOLS:
                    destination = "" if write_calls is None else ("wrote" if call in write_calls else "denied or refused")
            rows.append({"order": len(rows) + 1, "message_id": "" if message.get("id") is None else str(message.get("id")),
                         "type": kind, "tool": tool, "call": call, "destination": destination, "bytes": size})
    return rows


def visible_measures(blocks: list[dict], governed_calls: set | None, unknown: bool) -> dict:
    """R5, R6, R8 and details 4, 5, 7: {name: measure} for VISIBLE_MEASURES, `duplication_factor` and
    `visible_text_bytes`, from visible_blocks' rows. `governed_calls`: the calls with a row of `writes.csv`
    whose `governed` is `yes`, or None when `writes.csv` cannot be read; `unknown`: `classification.json`'s
    `unknown`."""
    total = sum(r["bytes"] for r in blocks)
    sums = {d: sum(r["bytes"] for r in blocks if r["destination"] == d) for d in DESTINATIONS}
    names = {"proposal": "visible_bytes_proposal", "wrote": "visible_bytes_wrote",
             "denied or refused": "visible_bytes_denied_or_refused", "rest": "visible_bytes_rest"}
    out = {"visible_bytes": measure(total),
           "thinking_blocks": measure(sum(1 for r in blocks if r["type"] in THINKING_TYPES)),
           "visible_text_bytes": measure(sum(r["bytes"] for r in blocks if r["type"] == "text"))}
    if governed_calls is None:
        state = ("unavailable", "writes.csv cannot be read")
    elif unknown:
        state = ("unknown", "classification unknown")
    else:
        state = None
    if state is not None:
        for d, name in names.items():
            out[name] = measure(None, *state)
        out["duplication_factor"] = measure(None, *state)
        return out
    for d, name in names.items():
        out[name] = measure(sums[d])
    governed = sum(r["bytes"] for r in blocks if r["destination"] == "wrote" and r["call"] in governed_calls)
    out["duplication_factor"] = (measure(None, "undefined", "no governed write bytes") if governed == 0
                                 else measure(sums["proposal"] / governed))
    return out


def unavailable_visible(cause: str) -> dict:
    """R5 in detail 4: every R5, R6 and R8 measure `unavailable` with `cause` (the stream cannot be read)."""
    return {name: measure(None, "unavailable", cause)
            for name in (*VISIBLE_MEASURES, "duplication_factor", "visible_text_bytes")}


def stream_events(lines: list[str]) -> list[tuple[dict, dict]]:
    """R9-R10 in detail 1: ({clock: value} of CLOCKS present in the line, the event) for each line of
    `stream.jsonl` that parses as an object whose `raw` is a text parsing as an object, in order."""
    return []


def client_record(attempt: Path) -> list[tuple[str, dict]]:
    """R9-R10 in detail 2: (source `<file>:<line>`, entry) for each line of the client's record that parses as an
    object: every `claude-config/projects/*/*.jsonl` file of `attempt`, paths compared as text, lines from 1;
    `<file>` is the path below the attempt. [] with no such file."""
    return []


def injections(entries: list[tuple[str, dict]], denials: list[dict]) -> list[dict]:
    """R9 and detail 3, 4: the rows of `injected.csv` ({column: value} of INJECTED_COLUMNS, `order` and available
    bytes integers, empty cells as ""), from client_record's entries and the rows of `denials.csv`."""
    return []


def injected_measures(rows: list[dict]) -> dict:
    """R9 in detail 4: {"injected_by_kind", "injected_by_category"}, each a measure whose value is {name:
    {"count", "content_bytes", "content_unavailable", "rendered_bytes", "rendered_unavailable"}}."""
    return {}


def token_measures(entries: list[tuple[str, dict]], result: dict | None) -> tuple[dict, dict]:
    """R10 in detail 5: ({name: measure} for TOKEN_MEASURES, {name: {"record_sum", "result", "check"}}) from
    client_record's entries and the `result` event (None: no result line)."""
    return {}, {}


def readings(run: dict | None, init: dict | None, result: tuple[dict, dict] | None, entries: list[tuple[str, dict]]) -> dict:
    """R10 in detail 6: `extract.json`'s `readings` from `run.json` (None: unreadable), the `init` line's clocks,
    the `result` line (its clocks, its event) and client_record's entries; each as read, null when absent."""
    return {}


def time_measures(found: dict) -> tuple[dict, list[dict]]:
    """R10 in detail 6: ({name: measure} for `api_time_ms`, `local_time_ms`, `rest_of_local_time_ms`, `startup_ms`,
    `turns`, `hook_cost_ms`, the `discrepancies`) from readings' dict."""
    return {}, []


def test_code_bytes(start: dict, work: Path, snapshot_after: dict, delta: list[dict], tests: list[dict],
                    collection: list[dict]) -> tuple[dict, list[dict]]:
    """R7 and detail 6: (the `test_code_bytes` measure, the rows of `test_bytes.csv`). `start`: S1 as
    {path: bytes}; `work`: the attempt's `work/`; `snapshot_after`: `snapshot_after.json` parsed; `delta`,
    `tests`, `collection`: the rows of `delta.csv`, `tests.csv`, `collection.csv` as {column: text}."""
    new_paths = {r.get("path") for r in tests if r.get("new") == "yes"}
    unparsable = {r.get("path") for r in collection if r.get("status") == "unparsable"}
    entries = snapshot_after.get("entries") if isinstance(snapshot_after, dict) else None
    entries = entries if isinstance(entries, dict) else {}
    rows, total, first = [], 0, None
    for r in sorted(delta, key=lambda r: r.get("path", "")):
        path, change = r.get("path", ""), r.get("change", "")
        if change not in COUNTED_CHANGES or not path.endswith(".py"):
            continue
        under = path.startswith("tests/")
        if not under and path not in unparsable and path not in new_paths:
            continue
        try:
            final = _read_nofollow(Path(work) / path)
        except OSError:
            final = None
        size = "" if final is None else len(final)
        if not under and path in unparsable:
            rows.append({"path": path, "change": change, "bytes": "", "size": size, "flag": TEST_BYTES_FLAGS[0]})
            continue
        flag, share = "", None
        initial = start.get(path) if change == "modified" else b""
        if initial is None:
            flag = "missing from S1"
        elif final is None:
            flag = "cannot be read"
        elif hashlib.sha256(final).hexdigest() != (entries.get(path) or {}).get("sha256"):
            flag = "bytes differ from snapshot"
        else:
            try:
                after = _decode(final)
                before = _decode(initial) if change == "modified" else ""
            except (SyntaxError, LookupError, UnicodeDecodeError):
                flag = "cannot be decoded"
            else:
                if change == "created":
                    share = len(after.encode("utf-8"))
                else:
                    a, b = before.splitlines(keepends=True), after.splitlines(keepends=True)
                    matcher = difflib.SequenceMatcher(None, a, b, autojunk=False)
                    share = sum(len("".join(b[j1:j2]).encode("utf-8"))
                                for op, _, _, j1, j2 in matcher.get_opcodes() if op in ("insert", "replace"))
        if flag:
            first = first or f"{flag}: {path}"
            rows.append({"path": path, "change": change, "bytes": "", "size": size, "flag": flag})
            continue
        total += share
        rows.append({"path": path, "change": change, "bytes": share, "size": size, "flag": ""})
    if first is not None:
        return measure(None, "unavailable", first), rows
    return measure(total), rows


def _decode(data: bytes) -> str:
    encoding, _ = tokenize.detect_encoding(io.BytesIO(data).readline)
    return data.decode(encoding)


def _read_nofollow(path: Path) -> bytes:
    """The bytes of `path`, refusing (OSError) a link as its last component."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        chunks = []
        while True:
            chunk = os.read(fd, 1 << 20)
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
    finally:
        os.close(fd)


def quality_per_kb(b: dict, score_json: dict) -> dict:
    """R7 and detail 6: the `quality_per_kb` measure from the `test_code_bytes` measure and `score.json`."""
    killed = ((score_json.get("score") or {}).get("overall") or {}).get("killed") if isinstance(score_json, dict) else None
    if b.get("availability") != "available":
        return measure(None, "undefined", "test-code bytes unavailable")
    if b.get("value") == 0:
        return measure(None, "undefined", "no test-code bytes")
    if not isinstance(killed, int) or isinstance(killed, bool):
        return measure(None, "undefined", "score not known")
    return measure(((killed - FLOOR) / (REFERENCE - FLOOR)) / (b["value"] / 1000))


def extract_attempt(attempt: Path, setup: Setup, head: str) -> dict[str, bytes]:
    """R1-R10 for one attempt: {file name: bytes} of its folder (`extract.json` with R9-R10's measures,
    `token_checks`, `readings` and `discrepancies`; `visible.csv`, `test_bytes.csv`, `injected.csv`). Raises Refused, alone, for R3's per-attempt refusals (detail 2's order and reasons)."""
    attempt = Path(attempt)
    key = attempt.name
    inputs: dict[str, str] = {}
    runs = Path(setup.runs) if setup.runs is not None else attempt.parent
    classify_dir, score_dir = Path(setup.classify) / key, Path(setup.score) / key

    def read(path: Path, name: str) -> bytes:
        data = _read_nofollow(path)
        inputs[name] = hashlib.sha256(data).hexdigest()
        return data

    try:
        run = json.loads(read(attempt / "run.json", "attempt/run.json").decode("utf-8"))
        index = _rows(read(runs / "index.csv", "index.csv"))
        line = next(r for r in index if r.get("key") == key)
        if not isinstance(run, dict):
            raise ValueError("run.json")
    except (OSError, ValueError, StopIteration):
        raise Refused("its run.json or its index line cannot be read")
    if line.get("outcome") != "valid":
        raise Refused(f"outcome {line.get('outcome') or 'none'}")
    try:
        classification = json.loads(read(classify_dir / "classification.json", "classify/classification.json").decode("utf-8"))
        score_json = json.loads(read(score_dir / "score.json", "score/score.json").decode("utf-8"))
        if not isinstance(classification, dict) or not isinstance(score_json, dict):
            raise ValueError("not an object")
    except (OSError, ValueError):
        raise Refused("missing from the classify or the score folder")
    provenance = classification.get("provenance") if isinstance(classification.get("provenance"), dict) else {}
    for field in ("key", "row", "block", "position", "condition"):
        values = {_text(run.get(field)), _text(line.get(field)), _text(provenance.get(field)), _text(score_json.get(field))}
        if len(values) != 1:
            raise Refused(f"its {field} differs between run.json, the index, classification.json and score.json")
    if score_json.get("status") == "suspended":
        raise Refused("suspended")

    measures: dict = {}
    write_calls = governed_calls = None
    try:
        writes = _rows(read(classify_dir / "writes.csv", "classify/writes.csv"))
        write_calls = {r.get("call") for r in writes if r.get("call")}
        governed_calls = {r.get("call") for r in writes if r.get("call") and r.get("governed") == "yes"}
    except (OSError, ValueError):
        pass
    try:
        lines = read(attempt / "stream.jsonl", "attempt/stream.jsonl").decode("utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        blocks = []
        measures.update(unavailable_visible("stream.jsonl cannot be read"))
    else:
        blocks = visible_blocks(lines, write_calls)
        measures.update(visible_measures(blocks, governed_calls, classification.get("unknown") is True))

    rows: list[dict] = []
    try:
        study = str((run.get("commit") or {}).get("study") or "")
        start = _score_module().start_state(Path(setup.repo), study, str(run.get("condition") or ""))
        snapshot = json.loads(read(attempt / "snapshot_after.json", "attempt/snapshot_after.json").decode("utf-8"))
        delta = _rows(read(score_dir / "delta.csv", "score/delta.csv"))
        tests = _rows(read(score_dir / "tests.csv", "score/tests.csv"))
        collection = _rows(read(score_dir / "collection.csv", "score/collection.csv"))
    except Exception as exc:                      # S1 or a score file that cannot be read
        b = measure(None, "unavailable", f"the inputs of B cannot be read: {type(exc).__name__}")
    else:
        b, rows = test_code_bytes(start, attempt / "work", snapshot, delta, tests, collection)
        for r in rows:
            if r["size"] != "":
                inputs[f"attempt/work/{r['path']}"] = hashlib.sha256((attempt / "work" / r["path"]).read_bytes()).hexdigest()
            if r["path"] in start:
                inputs[f"S1/{r['path']}"] = hashlib.sha256(start[r["path"]]).hexdigest()
    measures["test_code_bytes"] = b
    measures["quality_per_kb"] = quality_per_kb(b, score_json)

    obj = {"provenance": {"commit": head, "classify_commit": _suffix(Path(setup.classify), "classify"),
                          "score_commit": _suffix(Path(setup.score), "score"),
                          "study_commit": (run.get("commit") or {}).get("study"),
                          "key": run.get("key"), "row": run.get("row"), "block": run.get("block"),
                          "position": run.get("position"), "condition": run.get("condition"),
                          "inputs": dict(sorted(inputs.items()))},
           "measures": measures}
    return {"extract.json": (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"),
            "visible.csv": _csv(VISIBLE_COLUMNS, blocks),
            "test_bytes.csv": _csv(TEST_BYTES_COLUMNS, rows)}


def _text(value) -> str:
    return "" if value is None else str(value)


def _rows(data: bytes) -> list[dict]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"), newline="")))


def _csv(columns: tuple, rows: list[dict]) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(columns)
    for r in rows:
        writer.writerow(["" if r.get(c) is None else r.get(c) for c in columns])
    return out.getvalue().encode("utf-8")


_SCORE = None


def _score_module():
    """analysis/score.py, imported unchanged for its reader start_state (D3)."""
    global _SCORE
    if _SCORE is None:
        sys.path.insert(0, str(ANALYSIS))
        import score as module                     # noqa: E402
        _SCORE = module
    return _SCORE


def _suffix(folder: Path, prefix: str) -> str | None:
    match = re.fullmatch(prefix + r"-([0-9a-f]{7,40})", folder.name)
    return match.group(1) if match else None


def extract(attempts: list[Path], setup: Setup) -> tuple[Path, list[tuple[str, str]]]:
    """R2, R3: checks the whole extraction (detail 2's order; Refused, nothing written), then writes each
    attempt's folder whole or not at all, and `refused.csv` when one is refused. Returns
    (`<root>/extract-<commit>/`, [(key, reason)] of the attempts refused alone)."""
    head = check_committed(setup)
    short = (_git(Path(setup.repo), "rev-parse", "--short=7", "HEAD") or "").strip()
    attempts = [Path(a).expanduser() for a in attempts]
    if not attempts:
        raise Refused("no attempt")
    runs = Path(setup.runs).expanduser() if setup.runs is not None else attempts[0].parent
    root = Path(setup.results).expanduser().resolve()
    for name, inside in (("the repository", Path(setup.repo)), ("the kept root", runs)):
        if _within(root, inside.resolve()):
            raise Refused(f"the results root {root} lies inside {name}")
    for attempt in attempts:
        if not _within(attempt.resolve(), runs.resolve()) or attempt.resolve() == runs.resolve():
            raise Refused(f"{attempt} lies outside the kept root {runs}")
    commits = {}
    for prefix, folder in (("classify", setup.classify), ("score", setup.score)):
        if folder is None or not Path(folder).is_dir() or _suffix(Path(folder), prefix) is None:
            raise Refused(f"the {prefix} folder {folder} is not a {prefix}-<commit> folder")
        commits[prefix] = _suffix(Path(folder), prefix)
    out = root / f"extract-{short}"
    if out.exists():
        raise Refused(f"{out} exists")
    for attempt in attempts:
        for prefix, name in (("classify", "classification.json"), ("score", "score.json")):
            try:
                recorded = json.loads(_read_nofollow(Path(getattr(setup, prefix)) / attempt.name / name)).get("provenance", {}).get("commit")
            except (OSError, ValueError, AttributeError):
                continue
            if not isinstance(recorded, str) or not recorded.startswith(commits[prefix]):
                raise Refused(f"{prefix} folder {Path(getattr(setup, prefix)).name}: {attempt.name}'s {name} records commit {recorded}")
    setup = Setup(repo=Path(setup.repo), runs=runs, classify=Path(setup.classify), score=Path(setup.score), results=root)
    out.mkdir(parents=True)
    refused: list[tuple[str, str]] = []
    for attempt in attempts:
        try:
            files = extract_attempt(attempt, setup, head)
        except Refused as exc:
            print(f"extract: {attempt.name} not extracted: {exc}", file=sys.stderr)
            refused.append((attempt.name, str(exc)))
            continue
        scratch = out / f".{attempt.name}.tmp-{secrets.token_hex(4)}"
        try:
            scratch.mkdir()
            for name, data in files.items():
                (scratch / name).write_bytes(data)
            os.rename(scratch, out / attempt.name)
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
    if refused:
        (out / "refused.csv").write_bytes(_csv(REFUSED_COLUMNS, [{"key": k, "reason": r} for k, r in refused]))
    return out, refused


def _within(path: Path, folder: Path) -> bool:
    try:
        path.relative_to(folder)
        return True
    except ValueError:
        return False


def main(argv: list[str] | None = None, setup: Setup | None = None) -> int:
    """R2: parses the command; prints the output folder; exit 0, 1 (an attempt refused alone), 2 (refused,
    stderr `extract: refused: <reason>`), 3 (an error of its own). `setup`, when given, supplies the
    repository (`setup.repo`; a test gives its own); the command's arguments fill the rest."""
    ap = argparse.ArgumentParser(prog="extract.py")
    ap.add_argument("attempts", nargs="+", type=Path)
    ap.add_argument("--classify", type=Path, required=True)
    ap.add_argument("--score", type=Path, required=True)
    ap.add_argument("--runs", type=Path, default=None)
    ap.add_argument("--results", type=Path, default=RESULTS)
    try:
        a = ap.parse_args(argv)
    except SystemExit as exc:
        return 2 if exc.code else 0
    try:
        out, refused = extract(a.attempts, Setup(repo=Path(setup.repo) if setup else REPO, runs=a.runs,
                                                 classify=a.classify, score=a.score, results=a.results))
    except Refused as exc:
        print(f"extract: refused: {exc}", file=sys.stderr)
        return 2
    except Exception:
        import traceback
        traceback.print_exc()
        print("extract: stopped on an error of its own; the folders written before it stand", file=sys.stderr)
        return 3
    print(out)
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
