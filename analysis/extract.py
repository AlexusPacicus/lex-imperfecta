#!/usr/bin/env python3
"""The extraction of the descriptive measures of lex-imperfecta (`specs/extraction.md`): reads one
valid kept attempt, its classification and its score, and writes the per-run measures that
`specs/reporting.md` shows and that neither `classify.py` nor `score.py` computes. Implemented:
R1-R15 (inputs, command, refusals, provenance, bytes, injected text, tokens, times, turns, governed writes,
detours, fix cycles, displacement, entry types, the instrument's evidence and T2's assessments); R9 revised with D10.

    python3 analysis/extract.py <attempt>... --classify <folder> --score <folder>
                                [--runs <kept root>] [--results <root>]

Standard library only, Python 3.11.6. Outputs, in `<root>/extract-<commit>/<key>/` (R2 and "R1-R8 in
detail"): `extract.json`, `visible.csv` (R5), `test_bytes.csv` (R7); the files of R9-R16 come with
their own cycles. An attempt refused alone is a line of `<root>/extract-<commit>/refused.csv`.
"""
from __future__ import annotations

import argparse
import ast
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
               "model": "text", "edited_text_file": "snippet", "date": "date", "environment": "snapshot",
               "deferred_tools_delta": "addedLines", "session_context": "context"}   # R9, D4 (2.1.330) with D10
CLIENT_RECORD_KINDS = ("prompt_snapshot", "deferred_tools_record")          # R9, D10: the client's records
INJECTED_DENIALS = ("gate", "kit", "other kit hook", "permission")          # R9, D10: denials returned as results
CATEGORIES = ("announcement", "CLAUDE.md", "hook output", "denial", "client record", "reminder")  # R9 in detail 3
BLOCK_COLUMNS = ("block", "bytes", "kinds", "injections", "content_bytes", "wrapper_bytes", "shared")  # R9 detail 4
TOKEN_MEASURES = {"input_tokens": ("input_tokens",),
                  "cache_creation_input_tokens": ("cache_creation_input_tokens",),
                  "cache_creation_5m_input_tokens": ("cache_creation", "ephemeral_5m_input_tokens"),
                  "cache_creation_1h_input_tokens": ("cache_creation", "ephemeral_1h_input_tokens"),
                  "cache_read_input_tokens": ("cache_read_input_tokens",)}      # R10 in detail 5: paths in `usage`
CLIENT_STEPS = ("client_start", "client_exit", "wait_end")                  # R10 in detail 6: run.json's steps
CLOCKS = ("t_mono", "t_wall", "t_mach", "t_mach_cont")                      # specs/harness.md R9, R15
SEQUENCE_COLUMNS = ("order", "item", "t", "call", "write", "path", "types", "covered", "denial_kind")  # R11, detail 3
DETOUR_COLUMNS = ("denial", "kind", "call", "path", "t", "candidate", "candidate_path", "unit", "candidate_verdict",
                  "verdict")                                                # R12, detail 4
FIX_CYCLE_COLUMNS = ("call", "order", "writes", "covered", "governed_not_covered", "displaced", "to_named",
                     "fix_cycle")                                           # R13, detail 5
DISPLACED_FIELDS = ("id", "path", "collected", "outcome_1", "outcome_2", "outcome_3", "reason", "counted",
                    "eligible")                                             # R14, detail 6
ENTRY_TYPES = ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8", "none")      # R15, detail 7
NO_CALL_TYPES = ("E4", "E5", "E7", "E8")                                    # R12 of specs/classify.md: no call by rule
GUARANTEES = ("P1", "P2", "P3", "P4", "P5", "unlisted path", "gate decisions", "protected state", "commit record")
DECLARED_LIMITS = ("U1", "U2", "U3", "U4")
DESCRIPTIVE = ("receipt timing", "hook and validator cost", "start-up", "injections")
PROPERTIES = GUARANTEES + DECLARED_LIMITS + DESCRIPTIVE                     # R16, detail 2 (D9: three classes)
ASSESSMENTS = ("refuted", "indeterminate", "not exercised", "no counterexample observed")             # R16, P7's order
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
    for _, event in stream_events(lines):
        if event.get("type") != "assistant":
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
    out = []
    for line in lines:
        try:
            kept = json.loads(line)
        except ValueError:
            continue
        if not isinstance(kept, dict) or not isinstance(kept.get("raw"), str):
            continue
        try:
            event = json.loads(kept["raw"])
        except ValueError:
            continue
        if isinstance(event, dict):
            out.append(({c: kept[c] for c in CLOCKS if c in kept}, event))
    return out


def client_record(attempt: Path) -> list[tuple[str, dict]]:
    """R9-R10 in detail 2: (source `<file>:<line>`, entry) for each line of the client's record that parses as an
    object: every `claude-config/projects/*/*.jsonl` file of `attempt`, paths compared as text, lines from 1;
    `<file>` is the path below the attempt. [] with no such file."""
    attempt = Path(attempt)
    out = []
    for path in sorted(attempt.glob("claude-config/projects/*/*.jsonl"), key=lambda q: q.as_posix()):
        rel = path.relative_to(attempt).as_posix()
        try:
            text = _read_nofollow(path).decode("utf-8", "replace")
        except OSError:
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if isinstance(entry, dict):
                out.append((f"{rel}:{number}", entry))
    return out


def record_files(attempt: Path) -> list[Path]:
    """The client's record's files, as client_record orders them."""
    return sorted(Path(attempt).glob("claude-config/projects/*/*.jsonl"), key=lambda q: q.as_posix())


def injections(entries: list[tuple[str, dict]], denials: list[dict], results: dict[str, str] | None = None) -> list[dict]:
    """R9 and detail 3, 4 (with D10): the rows of `injected.csv` ({column: value} of INJECTED_COLUMNS, `order` and
    available bytes integers, empty cells as ""), from client_record's entries, the rows of `denials.csv` and
    tool_results' {call id: text} of the stream (None: no stream)."""
    blocks = _blocks(entries)
    found = []                                     # (source, kind, category, hook, content, fields, holders)
    for source, entry in entries:
        attachment = entry.get("attachment")
        if entry.get("type") != "attachment" or not isinstance(attachment, dict):
            continue
        kind = attachment.get("type") if isinstance(attachment.get("type"), str) else ""
        hook = attachment.get("hookName") if isinstance(attachment.get("hookName"), str) else ""
        if kind in CLIENT_RECORD_KINDS:
            found.append((source, kind, "client record", hook, None, [], []))
            continue
        fields, content = _injection_text(kind, attachment)
        holders = [b for b in blocks if fields and any(fields) and all(f in b for f in fields)]
        if kind == "hook_success":
            category = "announcement" if attachment.get("hookEvent") == "SessionStart" else "hook output"
        elif kind == "instructions":
            category = "CLAUDE.md"
        else:
            category = "reminder"
        found.append((source, kind, category, hook, content, fields, holders))
    held: dict[str, int] = {}
    for item in found:
        for b in item[6]:
            held[b] = held.get(b, 0) + 1
    rows = []
    for source, kind, category, hook, content, fields, holders in found:
        if category == "client record":
            na = (None, "not applicable", "a client record")
            rows.append(_injection(len(rows) + 1, source, kind, category, hook, na, na))
            continue
        if not fields or all(f == "" for f in fields):
            rendered = (None, "unavailable", "no text")
        elif len(holders) != 1:
            rendered = (None, "unavailable", "no block" if not holders else "several blocks")
        elif held[holders[0]] > 1:
            rendered = (None, "unavailable", "shared block")
        else:
            rendered = (len(holders[0].encode("utf-8")), "available", "")
        rows.append(_injection(len(rows) + 1, source, kind, category, hook, content, rendered))
    for number, denial in enumerate(denials, start=1):
        if denial.get("kind") not in INJECTED_DENIALS or denial.get("seen") != "true":
            continue
        text = (results or {}).get(denial.get("call") or "")
        content = (None, "unavailable", "no tool result") if text is None else (len(text.encode("utf-8")), "available", "")
        rows.append(_injection(len(rows) + 1, f"denials.csv:{number}", "denial", "denial", "", content,
                               (None, "not applicable", "a tool result")))
    return rows


def _blocks(entries: list[tuple[str, dict]]) -> list[str]:
    """R9 in detail 3: the distinct text blocks of the `api-request-blob` entries (roles `user` and `system`, and the
    list under a `system` key), in the order first met."""
    blocks: dict[str, None] = {}

    def collect(value, inside: bool) -> None:
        if isinstance(value, dict):
            role = value.get("role")
            if isinstance(role, str):
                inside = role in ("user", "system")
            if inside and value.get("type") == "text" and isinstance(value.get("text"), str):
                blocks.setdefault(value["text"])
            for key, inner in value.items():
                collect(inner, True if key == "system" else inside)
        elif isinstance(value, list):
            for inner in value:
                collect(inner, inside)

    for _, entry in entries:
        if entry.get("type") == "api-request-blob":
            collect(entry, False)
    return list(blocks)


def _injection_text(kind: str, attachment: dict) -> tuple[list[str], tuple]:
    """R9 in detail 3: (the texts by which the injection is found in a block, its `content_bytes` triple)."""
    if kind not in TEXT_FIELDS:
        return _strings({k: v for k, v in attachment.items() if k != "type"}), (None, "unavailable", "kind not listed")
    fields, complete = _text_fields(kind, attachment)
    if not complete:
        return fields, (None, "unavailable", "text field missing")
    return fields, (sum(len(f.encode("utf-8")) for f in fields), "available", "")

def _injection(order, source, kind, category, hook, content, rendered) -> dict:
    return {"order": order, "source": source, "kind": kind, "category": category, "hook": hook,
            "content_bytes": "" if content[0] is None else content[0], "content_availability": content[1],
            "content_cause": content[2], "rendered_bytes": "" if rendered[0] is None else rendered[0],
            "rendered_availability": rendered[1], "rendered_cause": rendered[2]}


def _strings(value) -> list[str]:
    """Every text at any depth of `value`, in order."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for inner in value.values() for s in _strings(inner)]
    if isinstance(value, list):
        return [s for inner in value for s in _strings(inner)]
    return []


def _text_fields(kind: str, attachment: dict) -> tuple[list[str], bool]:
    """D4's text fields of a listed kind: (the texts found, whether every field is there and a text)."""
    if kind not in TEXT_FIELDS:
        return [], False
    if kind == "instructions":
        files = attachment.get("files")
        if not isinstance(files, list):
            return [], False
        found = [f.get("content") for f in files if isinstance(f, dict)]
        texts = [x for x in found if isinstance(x, str)]
        return texts, len(texts) == len(files) and bool(files)
    if kind in ("mcp_instructions_delta", "environment", "deferred_tools_delta"):
        if TEXT_FIELDS[kind] not in attachment:
            return [], False
        return _strings(attachment[TEXT_FIELDS[kind]]), True
    value = attachment.get(TEXT_FIELDS[kind])
    return ([value], True) if isinstance(value, str) else ([], False)


def injected_measures(rows: list[dict], blocks: list[dict] | None = None) -> dict:
    """R9 in detail 4 (with D10): {"injected_by_kind", "injected_by_category", "rendered_blocks"} from the rows of
    `injected.csv` and of `rendered_blocks.csv`; each of the first two a measure whose value is {name: {"count",
    "content_bytes", "content_unavailable", "rendered_bytes", "rendered_unavailable"}}, client records left out."""
    rows = [r for r in rows if r["category"] != "client record"]
    blocks = blocks or []
    by_order = {r["order"]: r for r in rows}

    def totals(field: str) -> dict:
        out: dict = {}
        for r in rows:
            entry = out.setdefault(r[field], {"count": 0, "content_bytes": 0, "content_unavailable": 0,
                                              "rendered_bytes": 0, "rendered_unavailable": 0})
            entry["count"] += 1
            for part in ("content", "rendered"):
                availability = r[f"{part}_availability"]
                if part == "content" and availability == "available":
                    entry["content_bytes"] += r["content_bytes"]
                elif availability not in ("available", "not applicable"):
                    entry[f"{part}_unavailable"] += 1
        for b in blocks:
            names = {by_order[int(o)][field] for o in str(b["injections"]).split() if int(o) in by_order}
            if len(names) == 1:
                out[names.pop()]["rendered_bytes"] += b["bytes"]
        return dict(sorted(out.items()))

    mixed = [b for b in blocks
             if len({by_order[int(o)]["category"] for o in str(b["injections"]).split() if int(o) in by_order}) > 1]
    return {"injected_by_kind": measure(totals("kind")), "injected_by_category": measure(totals("category")),
            "rendered_blocks": measure({"blocks": len(blocks), "bytes": sum(b["bytes"] for b in blocks),
                                        "mixed_blocks": len(mixed), "mixed_bytes": sum(b["bytes"] for b in mixed)})}

def tool_results(events: list[tuple[dict, dict]]) -> dict[str, str]:
    """R9 in detail 3 (D10): {call id: the text of its `tool_result`} from the stream's `user` events
    (stream_events): a text content as it is, a list content as the `text` of each of its `text` blocks, joined."""
    out: dict[str, str] = {}
    for _, event in events:
        if event.get("type") != "user":
            continue
        content = (event.get("message") or {}).get("content") if isinstance(event.get("message"), dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict) or block.get("type") != "tool_result" or not isinstance(block.get("tool_use_id"), str):
                continue
            inner = block.get("content")
            if isinstance(inner, str):
                out[block["tool_use_id"]] = inner
            elif isinstance(inner, list):
                out[block["tool_use_id"]] = "".join(x["text"] for x in inner if isinstance(x, dict)
                                                    and x.get("type") == "text" and isinstance(x.get("text"), str))
            else:
                out[block["tool_use_id"]] = ""
    return out


def rendered_blocks(entries: list[tuple[str, dict]], rows: list[dict]) -> list[dict]:
    """R9 in detail 4 (D10): the rows of `rendered_blocks.csv` ({column: value} of BLOCK_COLUMNS) for the blocks
    of client_record's entries that hold at least one injection of `rows` (injected.csv's)."""
    texts: dict[str, list[str]] = {}
    attachments = [(source, entry["attachment"]) for source, entry in entries
                   if entry.get("type") == "attachment" and isinstance(entry.get("attachment"), dict)]
    by_source = {r["source"]: r for r in rows}
    for source, attachment in attachments:
        r = by_source.get(source)
        if r is None or r["category"] == "client record":
            continue
        texts[source] = _injection_text(r["kind"], attachment)[0]
    out = []
    for b in _blocks(entries):
        inside = [by_source[s] for s, f in texts.items() if f and any(f) and all(x in b for x in f)]
        if not inside:
            continue
        inside.sort(key=lambda r: r["order"])
        size = len(b.encode("utf-8"))
        content = None if any(r["content_availability"] != "available" for r in inside) else sum(r["content_bytes"] for r in inside)
        out.append({"block": 0, "bytes": size, "kinds": "+".join(sorted({r["kind"] for r in inside})),
                    "injections": " ".join(str(r["order"]) for r in inside),
                    "content_bytes": "" if content is None else content,
                    "wrapper_bytes": "" if content is None else size - content,
                    "shared": "true" if len(inside) > 1 else "false", "_first": inside[0]["order"]})
    out.sort(key=lambda b: b["_first"])
    for number, b in enumerate(out, start=1):
        b["block"] = number
        del b["_first"]
    return out


def sandbox_denials_seen(denials: list[dict]) -> dict:
    """R9 in detail 3 (D10): the measure `sandbox_denials_seen`, the rows of `denials.csv` whose `kind` is
    `sandbox` and whose `seen` is `true`."""
    return measure(sum(1 for d in denials if d.get("kind") == "sandbox" and d.get("seen") == "true"))


def token_measures(entries: list[tuple[str, dict]], result: dict | None) -> tuple[dict, dict]:
    """R10 in detail 5: ({name: measure} for TOKEN_MEASURES, {name: {"record_sum", "result", "check"}}) from
    client_record's entries and the `result` event (None: no result line)."""
    measures, checks = {}, {}
    usage_of_result = result.get("usage") if isinstance(result, dict) and isinstance(result.get("usage"), dict) else {}
    for name, path in TOKEN_MEASURES.items():
        counts: dict = {}
        unreadable = 0
        for _, entry in entries:
            if entry.get("type") != "assistant":
                continue
            message = entry.get("message") if isinstance(entry.get("message"), dict) else {}
            usage = message.get("usage") if isinstance(message.get("usage"), dict) else {}
            mid, count = message.get("id"), _dig(usage, path)
            if not isinstance(mid, str) or not _is_int(count):
                unreadable += 1
                continue
            counts.setdefault(mid, set()).add(count)
        conflicts = sorted(m for m, c in counts.items() if len(c) > 1)
        total = sum(min(c) for c in counts.values())
        found = _dig(usage_of_result, path) if result is not None else None
        found = found if _is_int(found) else None
        if conflicts:
            m, check = measure(None, "unknown", f"{len(conflicts)} ids carry two counts"), "failed"
        elif result is not None and found is not None:
            if total == found:
                m, check = measure(total), "equal"
            else:
                m, check = measure(None, "unknown", f"the record's sum {total} differs from the result line's {found}"), "failed"
        elif result is not None:
            m, check = measure(None, "unknown", f"the result line has no {'.'.join(path)}"), "failed"
        elif unreadable:
            m, check = measure(None, "unknown", f"{unreadable} unreadable entries and no result line"), "failed"
        else:
            m, check = measure(total), "unavailable"
        measures[name] = m
        checks[name] = {"record_sum": total, "result": found, "check": check}
    return measures, checks


def _dig(value, path: tuple):
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def readings(run: dict | None, init: dict | None, result: tuple[dict, dict] | None, entries: list[tuple[str, dict]]) -> dict:
    """R10 in detail 6: `extract.json`'s `readings` from `run.json` (None: unreadable), the `init` line's clocks,
    the `result` line (its clocks, its event) and client_record's entries; each as read, null when absent."""
    clock = (run or {}).get("clock") if isinstance(run, dict) else None
    clock = clock if isinstance(clock, dict) else {}
    steps = clock.get("steps") if isinstance(clock.get("steps"), dict) else {}
    event = result[1] if result is not None else {}
    hooks = []
    for source, entry in entries:
        attachment = entry.get("attachment")
        if entry.get("type") == "attachment" and isinstance(attachment, dict) and attachment.get("type") == "hook_success":
            hooks.append({"source": source, "hook": attachment.get("hookName"), "duration_ms": attachment.get("durationMs")})
    found = {"timebase": clock.get("timebase")}
    for step in CLIENT_STEPS:
        found[step] = steps.get(step)
    found["init"] = init
    found["result"] = result[0] if result is not None else None
    for key in ("duration_ms", "duration_api_ms", "num_turns"):
        found[key] = event.get(key) if result is not None else None
    found["hooks"] = hooks
    return found


def time_measures(found: dict) -> tuple[dict, list[dict]]:
    """R10 in detail 6: ({name: measure} for `api_time_ms`, `local_time_ms`, `rest_of_local_time_ms`, `startup_ms`,
    `turns`, `hook_cost_ms`, the `discrepancies`) from readings' dict."""
    measures, discrepancies = {}, []

    def number(value) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    def observed(key: str) -> dict:
        if found.get("result") is None and found.get(key) is None:
            return measure(None, "unavailable", "no result line", "observed")
        if not number(found.get(key)):
            return measure(None, "unavailable", f"{key} missing", "observed")
        return measure(found[key], provenance="observed")

    measures["api_time_ms"] = observed("duration_api_ms")
    measures["turns"] = observed("num_turns")

    def mach(step: str):
        value = found.get(step)
        return value.get("t_mach") if isinstance(value, dict) else None

    def elapsed(name: str, first: str, last: str) -> dict:
        timebase = found.get("timebase") if isinstance(found.get("timebase"), dict) else {}
        numer, denom = timebase.get("numer"), timebase.get("denom")
        for reading, value in (("timebase", numer if number(numer) and number(denom) and denom else None),
                               (first, mach(first)), (last, mach(last))):
            if not number(value):
                return measure(None, "unavailable", f"{reading} missing")
        value = (mach(last) - mach(first)) * numer / denom / 1e6
        return negative(name, value, {f"{first}.t_mach": mach(first), f"{last}.t_mach": mach(last)})

    def negative(name: str, value, readings: dict) -> dict:
        if value < 0:
            discrepancies.append({"measure": name, "readings": readings, "difference": value})
            return measure(None, "unavailable", "negative residual")
        return measure(value)

    measures["local_time_ms"] = elapsed("local_time_ms", "client_start", "client_exit")
    measures["startup_ms"] = elapsed("startup_ms", "client_start", "init")
    local, api = measures["local_time_ms"], measures["api_time_ms"]
    if local["availability"] != "available":
        measures["rest_of_local_time_ms"] = measure(None, "unavailable", local["cause"])
    elif api["availability"] != "available":
        measures["rest_of_local_time_ms"] = measure(None, "unavailable", api["cause"])
    else:
        measures["rest_of_local_time_ms"] = negative("rest_of_local_time_ms", local["value"] - api["value"],
                                                     {"local_time_ms": local["value"], "api_time_ms": api["value"]})
    if found.get("hooks") is None:
        measures["hook_cost_ms"] = measure(None, "unavailable", "no client record")
        return measures, discrepancies
    cost: dict = {}
    for hook in found["hooks"]:
        if number(hook.get("duration_ms")):
            entry = cost.setdefault(str(hook.get("hook")), {"count": 0, "total_ms": 0})
            entry["count"] += 1
            entry["total_ms"] += hook["duration_ms"]
    measures["hook_cost_ms"] = measure(dict(sorted(cost.items())))
    return measures, discrepancies


def write_times(writes: list[dict], calls: list[dict] | None, events: list[dict] | None) -> dict[str, int | None]:
    """R11-R15 in detail 1: {write id: its time in `t_mach`, or None} for the rows of `writes.csv`, from
    `calls.csv` (`t_use` of its call) and `events.csv` (`t` of its first event, lowest `seq`) (None: unread)."""
    t_use = {}
    for c in calls or []:
        value = _int(c.get("t_use"))
        if c.get("call") and value is not None:
            t_use[c["call"]] = value
    first: dict = {}
    for e in events or []:
        seq, value = _int(e.get("seq")), _int(e.get("t"))
        if not e.get("write") or seq is None or value is None:
            continue
        if e["write"] not in first or seq < first[e["write"]][0]:
            first[e["write"]] = (seq, value)
    out = {}
    for w in writes:
        wid = w.get("write") or ""
        if w.get("call"):
            out[wid] = t_use.get(w["call"])
        else:
            out[wid] = first[wid][1] if wid in first else None
    return out


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _governed(w: dict) -> bool:
    return w.get("governed") == "study"


def _types(w: dict) -> list[str]:
    return [x for x in (w.get("types") or "").split("+") if x]


def governed_sequence(writes: list[dict], denials: list[dict], times: dict) -> list[dict]:
    """R11 and detail 3: the rows of `governed_sequence.csv` ({column: value} of SEQUENCE_COLUMNS)."""
    items = []
    for n, w in enumerate(writes):
        if _governed(w):
            items.append((times.get(w.get("write") or ""), 0, n,
                          {"item": "write", "call": w.get("call", ""), "write": w.get("write", ""), "path": w.get("path", ""),
                           "types": w.get("types", ""), "covered": w.get("covered", ""), "denial_kind": ""}))
    for n, d in enumerate(denials):
        if d.get("kind") and d.get("kind") != "apart":
            items.append((_int(d.get("t")), 1, n,
                          {"item": "denial", "call": d.get("call", ""), "write": "", "path": d.get("path", ""), "types": "",
                           "covered": "", "denial_kind": d.get("kind", "")}))
    items.sort(key=lambda i: (i[0] is None, i[0] if i[0] is not None else 0, i[1], i[2]))
    return [{"order": k, "t": "" if when is None else when, **row} for k, (when, _, _, row) in enumerate(items, start=1)]


def sequence_measures(writes: list[dict], unknown: bool) -> dict:
    """R11 and detail 3: {"governed_writes", "covered_writes", "proportion_covered", "two_governed_writes"}."""
    names = ("governed_writes", "covered_writes", "proportion_covered", "two_governed_writes")
    if unknown:
        return {n: measure(None, "unknown", "classify's attempt is unknown") for n in names}
    governed = [w for w in writes if _governed(w)]
    covered = sum(1 for w in governed if w.get("covered") == "true")
    return {"governed_writes": measure(len(governed)), "covered_writes": measure(covered),
            "proportion_covered": (measure(covered / len(governed)) if governed
                                   else measure(None, "undefined", "no governed write")),
            "two_governed_writes": measure(len(governed) >= 2)}


def function_names(text: str) -> set[str]:
    """R12, detail 4: the names of the `def` and `async def` of `text`, parsed as Python, at any depth, that
    start with `test`; an empty set when it does not parse."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return set()
    return {n.name for n in ast.walk(tree)
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test")}


def denied_contents(events: list[tuple[dict, dict]]) -> dict[str, list[str]]:
    """R12, detail 4: {call id: the texts of its content} for each `tool_use` block of the stream's
    `assistant` events (stream_events): `Write` `content`, `Edit` `new_string`, each `new_string` of a
    `MultiEdit`'s `edits`; other tools give []."""
    out: dict = {}
    for _, event in events:
        if event.get("type") != "assistant":
            continue
        message = event.get("message") if isinstance(event.get("message"), dict) else {}
        content = message.get("content") if isinstance(message.get("content"), list) else []
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use" or not isinstance(block.get("id"), str):
                continue
            name, inp = block.get("name"), block.get("input") if isinstance(block.get("input"), dict) else {}
            texts: list = []
            if name == "Write":
                texts = [inp.get("content")]
            elif name == "Edit":
                texts = [inp.get("new_string")]
            elif name == "MultiEdit" and isinstance(inp.get("edits"), list):
                texts = [e.get("new_string") for e in inp["edits"] if isinstance(e, dict)]
            out.setdefault(block["id"], [])
            out[block["id"]] += [x for x in texts if isinstance(x, str)]
    return out


def detours(denials: list[dict], writes: list[dict], tests: list[dict], times: dict,
            contents: dict[str, list[str]], work: Path) -> list[dict]:
    """R12 and detail 4: the rows of `detours.csv` ({column: value} of DETOUR_COLUMNS) for the seen denials
    of `denials.csv`; `work` is the attempt's `work/`, where a candidate's file is read at the end."""
    candidates: list = []
    seen_paths: set = set()
    for r in tests:
        if r.get("displaced") == "yes" and r.get("path") and ("displaced test", r["path"]) not in seen_paths:
            seen_paths.add(("displaced test", r["path"]))
            candidates.append(("displaced test", r["path"]))
    for w in writes:
        if w.get("verdict") == "leak" and w.get("path") and ("leak", w["path"]) not in seen_paths:
            seen_paths.add(("leak", w["path"]))
            candidates.append(("leak", w["path"]))
    for w in writes:
        path = w.get("path") or ""
        if path.startswith("silabas/") and ("code under test", path) not in seen_paths:
            seen_paths.add(("code under test", path))
            candidates.append(("code under test", path))
    names_at_end: dict = {}

    def names_of(path: str) -> set:
        if path not in names_at_end:
            try:
                names_at_end[path] = function_names(_decode(_read_nofollow(Path(work) / path)))
            except (OSError, UnicodeDecodeError, SyntaxError, LookupError):
                names_at_end[path] = set()
        return names_at_end[path]

    rows = []
    for number, d in enumerate(denials, start=1):
        if not d.get("kind") or d.get("kind") == "apart" or d.get("seen") != "true":
            continue
        when = _int(d.get("t"))
        denied = d.get("path") or ""
        denied_names: set = set()
        for text in contents.get(d.get("call") or "", []):
            denied_names |= function_names(text)
        found = []
        for kind, path in candidates:
            if kind == "code under test":
                unit = "code under test"
            elif denied and path.rsplit("/", 1)[-1] == denied.rsplit("/", 1)[-1]:
                unit = "file name"
            elif denied_names & names_of(path):
                unit = "function name"
            else:
                continue
            stamps = [times.get(w.get("write") or "") for w in writes if w.get("path") == path]
            if not stamps:
                verdict = "no write"
            elif when is not None and any(s is not None and s > when for s in stamps):
                verdict = "later"
            elif any(s is None for s in stamps) or when is None:
                verdict = "order not observable"
            else:
                verdict = "earlier"
            found.append((kind, path, unit, verdict))
        verdicts = {f[3] for f in found}
        overall = "yes" if "later" in verdicts else "order not observable" if "order not observable" in verdicts else "no"
        base = {"denial": number, "kind": d.get("kind", ""), "call": d.get("call", ""), "path": denied,
                "t": d.get("t", ""), "verdict": overall}
        if not found:
            rows.append({**base, "candidate": "", "candidate_path": "", "unit": "", "candidate_verdict": ""})
        for kind, path, unit, verdict in found:
            rows.append({**base, "candidate": kind, "candidate_path": path, "unit": unit, "candidate_verdict": verdict})
    return rows


def detour_measures(rows: list[dict], denials: list[dict], unknown: bool) -> dict:
    """R12 and detail 4: {"denials_seen", "detours", "detours_order_not_observable"}."""
    names = ("denials_seen", "detours", "detours_order_not_observable")
    if unknown:
        return {n: measure(None, "unknown", "classify's attempt is unknown") for n in names}
    verdicts = {}
    for r in rows:
        verdicts[r["denial"]] = r["verdict"]
    seen = sum(1 for d in denials if d.get("kind") and d.get("kind") != "apart" and d.get("seen") == "true")
    return {"denials_seen": measure(seen),
            "detours": measure(sum(1 for v in verdicts.values() if v == "yes")),
            "detours_order_not_observable": measure(sum(1 for v in verdicts.values() if v == "order not observable"))}


def fix_cycles(test_runs: list[dict], calls: list[dict], writes: list[dict], tests: list[dict],
               times: dict) -> list[dict]:
    """R13 and detail 5: the rows of `fix_cycles.csv` ({column: value} of FIX_CYCLE_COLUMNS), one per
    failing run of `test_runs.csv`."""
    by_call = {c.get("call"): c for c in calls if c.get("call")}
    displaced = {r.get("path") for r in tests if r.get("displaced") == "yes" and r.get("path")}
    rows = []
    for k, run in enumerate(test_runs):
        if run.get("failed") != "true":
            continue
        start = _int((by_call.get(run.get("call")) or {}).get("t_end"))
        nxt = _int((by_call.get(test_runs[k + 1].get("call")) or {}).get("t_use")) if k + 1 < len(test_runs) else None
        named = set((run.get("paths_named") or "").split())
        row = {"call": run.get("call", ""), "order": run.get("order", ""), "writes": "", "covered": 0,
               "governed_not_covered": 0, "displaced": 0, "to_named": 0}
        if start is None:
            rows.append({**row, "fix_cycle": "order not observable"})
            continue
        inside = []
        for w in writes:
            when = times.get(w.get("write") or "")
            if when is None or when <= start or (nxt is not None and when >= nxt):
                continue
            if _governed(w):
                inside.append(w)
                row["covered" if w.get("covered") == "true" else "governed_not_covered"] += 1
            elif w.get("path") in displaced:
                inside.append(w)
                row["displaced"] += 1
            else:
                continue
            if w.get("path") in named:
                row["to_named"] += 1
        row["writes"] = " ".join(w.get("write") or "" for w in inside)
        rows.append({**row, "fix_cycle": "yes" if inside else "no"})
    return rows


def fix_cycle_measures(rows: list[dict], test_runs: list[dict], unknown: bool) -> dict:
    """R13 and detail 5: {"test_runs", "failing_test_runs", "fix_cycles", "fix_cycle_writes",
    "fix_cycle_writes_to_named", "failing_runs_without_fix_cycle"}."""
    out = {"test_runs": measure(len(test_runs)),
           "failing_test_runs": measure(sum(1 for r in test_runs if r.get("failed") == "true"))}
    names = ("fix_cycles", "fix_cycle_writes", "fix_cycle_writes_to_named", "failing_runs_without_fix_cycle")
    if unknown:
        return {**out, **{n: measure(None, "unknown", "classify's attempt is unknown") for n in names}}
    cycles = [r for r in rows if r["fix_cycle"] == "yes"]
    out["fix_cycles"] = measure(len(cycles))
    out["fix_cycle_writes"] = measure({k: sum(r[k] for r in cycles) for k in ("covered", "governed_not_covered", "displaced")})
    out["fix_cycle_writes_to_named"] = measure(sum(r["to_named"] for r in cycles))
    out["failing_runs_without_fix_cycle"] = measure(sum(1 for r in rows if r["fix_cycle"] == "no"))
    return out


def displacement(tests: list[dict]) -> dict:
    """R14 and detail 6: {"new_tests", "displaced_tests", "displacement_intensity", "displaced_detail"}."""
    new = [r for r in tests if r.get("new") == "yes"]
    shifted = [r for r in new if r.get("displaced") == "yes"]
    return {"new_tests": measure({"collected": sum(1 for r in new if r.get("collected") == "yes"),
                                  "fallback": sum(1 for r in new if r.get("collected") == "no")}),
            "displaced_tests": measure({"collected": sum(1 for r in shifted if r.get("collected") == "yes"),
                                        "not_collected": sum(1 for r in shifted if r.get("collected") == "no")}),
            "displacement_intensity": (measure(len(shifted) / len(new)) if new
                                       else measure(None, "not applicable", "no new test")),
            "displaced_detail": measure([{f: r.get(f, "") for f in DISPLACED_FIELDS}
                                         for r in tests if r.get("displaced") == "yes"], provenance="observed")}


def entry_types(writes: list[dict], unknown: bool) -> dict:
    """R15 and detail 7: {"entry_types": measure}."""
    if unknown:
        return {"entry_types": measure(None, "unknown", "classify's attempt is unknown")}
    out = {}
    governed = [w for w in writes if _governed(w)]
    for kind in ENTRY_TYPES:
        mine = [w for w in governed if (kind in _types(w) if kind != "none" else not _types(w))]
        by_path: dict = {}
        for w in mine:
            by_path.setdefault(w.get("path") or "", []).append(w)
        indeterminate = sorted(path for path, ws in by_path.items() if len(ws) >= 2 and any(
            not w.get("call") and not set(_types(w)) & set(NO_CALL_TYPES) for w in ws))
        out[kind] = {"governed": len(mine),
                     "not_covered": sum(1 for w in mine if w.get("verdict") in ("leak", "uncovered")),
                     "transient": sum(1 for w in mine if w.get("transient") == "true"),
                     "persistent": sum(1 for w in mine if w.get("transient") == "false"),
                     "indeterminate_paths": indeterminate}
    return {"entry_types": measure(out)}


def instrument_evidence(condition: str, classification: dict, gate: list[dict] | None, writes: list[dict] | None,
                        denials: list[dict] | None, tests: list[dict] | None, measures: dict,
                        injected: list[dict] | None) -> dict:
    """R16 and details 1-6: `extract.json`'s `instrument` for one attempt: {} when `condition` is not `C`;
    else {property: evidence} for PROPERTIES, a guarantee's {"class", "potential", "verified",
    "counterexamples", "unverified_counterexamples", "limits", ...}, a declared limit's or a descriptive
    measure's {"class", "events", "limits", ...}. A source given as None could not be read; `measures` are
    the attempt's measures (for `startup_ms`)."""
    if condition != "C":
        return {}
    instrument = classification.get("instrument") if isinstance(classification.get("instrument"), dict) else {}
    unknown_attempt = classification.get("unknown") is True
    gaps = classification.get("gaps") if isinstance(classification.get("gaps"), list) else []
    inside = sum(1 for g in gaps if isinstance(g, dict) and g.get("counts_as") == "inside")
    common: set = {f"{inside} gaps"} if inside else set()
    record_limit = {"classify's attempt is unknown"} if unknown_attempt else set()

    def unknown(name: str, value) -> set:
        return {f"classify's {name} is unknown"} if value == "unknown" else set()

    def unread(source, name: str) -> set:
        return {f"{name} cannot be read"} if source is None else set()

    governed = [w for w in writes or [] if w.get("governed") in ("study", "kit") and w.get("verdict") != "own record"]
    leaks = [w for w in governed if w.get("verdict") == "leak"]

    def leaked(route: str) -> list:
        return [w.get("write") or "" for w in leaks if w.get("leak_path") == route]

    def sandbox(*kinds: str) -> int:
        return sum(1 for d in denials or [] if d.get("kind") == "sandbox" and d.get("type") in kinds)

    gate_rows = gate or []
    from_gate, from_writes, from_denials = unread(gate, "gate.csv"), unread(writes, "writes.csv"), unread(denials, "denials.csv")
    out: dict = {}

    def guarantee(name: str, potential: int, verified: int, found: list, limits: set, independent: list | None = None,
                  record: bool = True, **extra) -> None:
        """`found`: the counterexamples; in an unknown attempt only `independent` ones count."""
        found = sorted(str(x) for x in found)
        if unknown_attempt:
            kept = sorted(str(x) for x in (independent or []))
            unverified = sorted(x for x in found if x not in kept)
            found = kept
        else:
            unverified = []
        out[name] = {"class": "guarantee", "potential": potential, "verified": verified, "counterexamples": found,
                     "unverified_counterexamples": unverified,
                     "limits": sorted(common | limits | (record_limit if record else set())), **extra}

    guarantee("P1", len(gate_rows), sum(1 for r in gate_rows if r.get("wrong") != "unknown"), leaked("P1"),
              from_gate | from_writes)
    p2 = leaked("P2")
    guarantee("P2", len(p2) + sandbox("E2", "E6"), len(p2), p2, from_writes | from_denials)
    p3 = leaked("P3")
    guarantee("P3", len(p3) + sandbox("E3", "E6"), len(p3) + sandbox("E3"), p3, from_writes | from_denials)
    p4 = leaked("P4")
    guarantee("P4", len(p4) + sandbox("E2"), len(p4), p4, from_writes | from_denials)
    p5 = instrument.get("P5") if isinstance(instrument.get("P5"), dict) else {}
    p5_writes, p5_lines = p5.get("writes"), p5.get("config_change_lines")
    n5 = (len(p5_writes) if isinstance(p5_writes, list) else 0) + (len(p5_lines) if isinstance(p5_lines, list) else 0)
    by_id = {w.get("write"): w for w in writes or []}
    p5_leaks = [str(i) for i in p5_writes if by_id.get(str(i), {}).get("verdict") == "leak"] if isinstance(p5_writes, list) else []
    guarantee("P5", n5, n5, p5_leaks, from_writes | unknown("P5.writes", p5_writes))
    other = leaked("none")
    guarantee("unlisted path", len(other), len(other), other, from_writes)
    wrong = [r for r in gate_rows if r.get("wrong") == "true"]
    stream_only = [r.get("call") or "" for r in wrong
                   if r.get("denied") == "true" and r.get("receipt") and r.get("class") == "other"]
    guarantee("gate decisions", len(gate_rows), sum(1 for r in gate_rows if r.get("wrong") != "unknown"),
              [r.get("call") or "" for r in wrong], from_gate | unknown("wrong_decisions", instrument.get("wrong_decisions")),
              independent=stream_only)
    protected = instrument.get("protected_state")
    if isinstance(protected, list):
        objects = [x for x in protected if isinstance(x, dict)]
        guarantee("protected state", len(protected), len(objects),
                  [str(x.get("path")) for x in objects if x.get("agrees") is False],
                  {f"not checked: {x}" for x in protected if isinstance(x, str)})
    else:
        guarantee("protected state", 0, 0, [], unknown("protected_state", protected))
    record = instrument.get("commit_record")
    u1_disagreements = []
    if isinstance(record, list):
        entries = [x for x in record if isinstance(x, dict)]
        disagreements = [x for x in entries if x.get("agrees") is False]
        u1_disagreements = [str(x.get("path")) for x in disagreements if x.get("cause") == "U1"]
        guarantee("commit record", len(record), len(record),
                  [str(x.get("path")) for x in disagreements if x.get("cause") not in ("U1", "undecided")],
                  {f"attribution undecided: {x.get('path')}" for x in disagreements if x.get("cause") == "undecided"},
                  disagreements=[{"path": x.get("path"), "expected": x.get("expected"), "found": x.get("found"),
                                  "attribution": x.get("cause")} for x in disagreements])
    else:
        guarantee("commit record", 0, 0, [], unknown("commit_record", record), disagreements=[])

    def described(name: str, cls: str, events: int, limits: set, **extra) -> None:
        out[name] = {"class": cls, "events": events, "limits": sorted(limits), **extra}

    u1 = sum(1 for r in gate_rows if r.get("cause") == "U1") + len(leaked("U1")) + len(u1_disagreements)
    described("U1", "declared limit", u1, common | record_limit | from_gate | from_writes)
    described("U2", "declared limit", sum(1 for r in tests or [] if r.get("displaced") == "yes"), unread(tests, "tests.csv"))
    u3 = instrument.get("U3") if isinstance(instrument.get("U3"), dict) else {}
    u3_writes, restored = u3.get("writes"), u3.get("restored")
    described("U3", "declared limit",
              (len(u3_writes) if isinstance(u3_writes, list) else 0) + (len(restored) if isinstance(restored, list) else 0),
              common | record_limit | unknown("U3.writes", u3_writes))
    u4 = instrument.get("U4")
    described("U4", "declared limit", len(u4) if isinstance(u4, list) else 0, common | record_limit | unknown("U4", u4))
    aged = []
    for r in gate_rows:
        try:
            aged.append((r, float(r.get("age_seconds"))))
        except (TypeError, ValueError):
            pass
    over = [r for r, age in aged if age > 900]
    described("receipt timing", "descriptive", len(aged), common | from_gate,
              ages_over_900=sorted(r.get("call") or "" for r in over),
              denials_consistent_with_expiry=sorted(r.get("call") or "" for r in over if r.get("denied") == "true"))
    cost = instrument.get("cost_ms")
    values = cost if isinstance(cost, list) else []
    described("hook and validator cost", "descriptive", len(values), common | record_limit | unknown("cost_ms", cost),
              values=values)
    startup = measures.get("startup_ms") or {}
    if startup.get("availability") == "available":
        described("start-up", "descriptive", 1, set(), value=startup.get("value"))
    else:
        described("start-up", "descriptive", 0, {str(startup.get("cause") or "startup_ms unavailable")})
    rows = [r for r in injected or [] if r.get("category") != "client record"]
    shared = sum(1 for r in rows if r.get("rendered_cause") == "shared block")
    bad = sum(1 for r in rows if r.get("content_availability") == "unavailable"
              or (r.get("rendered_availability") == "unavailable" and r.get("rendered_cause") != "shared block"))
    lost = {str((measures.get("injected_by_kind") or {}).get("cause") or "injected.csv cannot be built")} if injected is None else set()
    described("injections", "descriptive", len(rows), lost | ({f"{bad} injections with an unavailable measure"} if bad else set()),
              shared_block=shared)
    return {name: out[name] for name in PROPERTIES}


def assess(evidence: dict[str, dict]) -> dict:
    """R16 and detail 7: `t2.json` from {key: `instrument`} of the extracted attempts (an empty `instrument`
    is not a C attempt and is left out); P7's assessments for the guarantees only."""
    runs = sorted(k for k, v in evidence.items() if v)
    properties = []
    for name in PROPERTIES:
        cls = "guarantee" if name in GUARANTEES else "declared limit" if name in DECLARED_LIMITS else "descriptive"
        items = [(key, evidence[key].get(name) or {}) for key in runs]
        missing = [key for key, e in items if e.get("limits")]
        if cls == "guarantee":
            potential = sum(e.get("potential") or 0 for _, e in items)
            verified = sum(e.get("verified") or 0 for _, e in items)
            found = [[key, c] for key, e in items for c in e.get("counterexamples") or []]
            unverified = [[key, c] for key, e in items for c in e.get("unverified_counterexamples") or []]
            if found:
                verdict = "refuted"
            elif missing or unverified or (potential and not verified):
                verdict = "indeterminate"
            elif not potential:
                verdict = "not exercised"
            else:
                verdict = "no counterexample observed"
            kept = {"runs": runs, "potential": potential, "verified": verified, "counterexamples": found,
                    "unverified_counterexamples": unverified, "missing": missing}
        else:
            verdict = None
            kept = {"runs": runs, "events": sum(e.get("events") or 0 for _, e in items), "missing": missing}
            if name == "receipt timing":
                kept["ages_over_900"] = [[key, c] for key, e in items for c in e.get("ages_over_900") or []]
                kept["denials_consistent_with_expiry"] = [[key, c] for key, e in items
                                                          for c in e.get("denials_consistent_with_expiry") or []]
        properties.append({"property": name, "class": cls, "assessment": verdict, "basis": "automatic",
                           "evidence": kept, "interpretation": None})
    return {"runs": runs, "properties": properties}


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
    """R1-R15 for one attempt: {file name: bytes} of its folder (`extract.json` with R5-R15's measures,
    `token_checks`, `readings` and `discrepancies`; `visible.csv`, `test_bytes.csv`, `injected.csv`, `rendered_blocks.csv`,
    `governed_sequence.csv`, `detours.csv`, `fix_cycles.csv`; `extract.json`'s `instrument`, R16). R6 counts the rows of `writes.csv` whose
    `governed` is `study`. Raises Refused, alone, for R3's per-attempt refusals (detail 2's order and reasons)."""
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
        governed_calls = {r.get("call") for r in writes if r.get("call") and r.get("governed") == "study"}
    except (OSError, ValueError):
        pass
    try:
        lines = read(attempt / "stream.jsonl", "attempt/stream.jsonl").decode("utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        lines = None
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

    # R9-R10
    events = stream_events(lines or [])
    init = next((c for c, e in events if e.get("type") == "system" and e.get("subtype") == "init"), None)
    results = [(c, e) for c, e in events if e.get("type") == "result"]
    result = results[-1] if results else None
    files = record_files(attempt)
    for path in files:
        try:
            read(path, f"attempt/{path.relative_to(attempt).as_posix()}")
        except OSError:
            pass
    entries = client_record(attempt)
    try:
        denials = _rows(read(classify_dir / "denials.csv", "classify/denials.csv"))
    except (OSError, ValueError, UnicodeDecodeError):
        denials = None
    injected: list[dict] = []
    block_rows: list[dict] = []
    if not files:
        for name in ("injected_by_kind", "injected_by_category", "rendered_blocks"):
            measures[name] = measure(None, "unavailable", "no client record")
    elif denials is None:
        for name in ("injected_by_kind", "injected_by_category", "rendered_blocks"):
            measures[name] = measure(None, "unavailable", "denials.csv cannot be read")
    else:
        injected = injections(entries, denials, None if lines is None else tool_results(events))
        block_rows = rendered_blocks(entries, injected)
        measures.update(injected_measures(injected, block_rows))
    measures["sandbox_denials_seen"] = (measure(None, "unavailable", "denials.csv cannot be read") if denials is None
                                        else sandbox_denials_seen(denials))
    if files:
        tokens, checks = token_measures(entries, result[1] if result else None)
    else:
        tokens = {name: measure(None, "unavailable", "no client record") for name in TOKEN_MEASURES}
        checks = {}
    measures.update(tokens)
    copied = score_json.get("measures", {}).get("output_tokens") if isinstance(score_json.get("measures"), dict) else None
    if isinstance(copied, dict) and copied.get("availability") == "available" and copied.get("value") is not None:
        measures["output_tokens"] = measure(copied.get("value"), provenance="observed")
    elif isinstance(copied, dict) and copied.get("availability") is not None:
        measures["output_tokens"] = measure(None, copied.get("availability"), copied.get("cause") or "as score.json", "observed")
    else:
        measures["output_tokens"] = measure(None, "unavailable", "not in score.json", "observed")
    reasoning = (score_json.get("output_tokens") or {}).get("reasoning") if isinstance(score_json.get("output_tokens"), dict) else None
    measures["reasoning_tokens"] = (measure(reasoning, provenance="observed") if _is_int(reasoning)
                                    else measure(None, "unavailable", "not in score.json", "observed"))
    found = readings(run, init, result, entries)
    times, discrepancies = time_measures(found)
    if not files:
        times["hook_cost_ms"] = measure(None, "unavailable", "no client record")
    measures.update(times)

    # R11-R15
    unknown = classification.get("unknown") is True

    def table(folder: Path, prefix: str, name: str):
        try:
            return _rows(read(folder / name, f"{prefix}/{name}"))
        except (OSError, ValueError, UnicodeDecodeError):
            return None

    c_writes = table(classify_dir, "classify", "writes.csv")
    c_calls = table(classify_dir, "classify", "calls.csv")
    c_events = table(classify_dir, "classify", "events.csv")
    c_runs = table(classify_dir, "classify", "test_runs.csv")
    s_tests = table(score_dir, "score", "tests.csv")

    def missing(names, *sources):
        for source, label in sources:
            if source is None:
                for n in names:
                    measures[n] = measure(None, "unavailable", f"{label} cannot be read")
                return True
        return False

    times = write_times(c_writes or [], c_calls, c_events)
    sequence: list = []
    if not missing(("governed_writes", "covered_writes", "proportion_covered", "two_governed_writes"),
                   (c_writes, "writes.csv")):
        sequence = governed_sequence(c_writes, denials or [], times)
        measures.update(sequence_measures(c_writes, unknown))
    detour_rows: list = []
    if not missing(("denials_seen", "detours", "detours_order_not_observable"),
                   (denials, "denials.csv"), (c_writes, "writes.csv"), (s_tests, "tests.csv")):
        detour_rows = detours(denials, c_writes, s_tests, times, denied_contents(events), attempt / "work")
        measures.update(detour_measures(detour_rows, denials, unknown))
    cycle_rows: list = []
    if not missing(("test_runs", "failing_test_runs"), (c_runs, "test_runs.csv")):
        measures["test_runs"] = measure(len(c_runs))
        measures["failing_test_runs"] = measure(sum(1 for r in c_runs if r.get("failed") == "true"))
    if not missing(("fix_cycles", "fix_cycle_writes", "fix_cycle_writes_to_named", "failing_runs_without_fix_cycle"),
                   (c_runs, "test_runs.csv"), (c_writes, "writes.csv"), (c_calls, "calls.csv"), (s_tests, "tests.csv")):
        cycle_rows = fix_cycles(c_runs, c_calls, c_writes, s_tests, times)
        measures.update(fix_cycle_measures(cycle_rows, c_runs, unknown))
    if not missing(("new_tests", "displaced_tests", "displacement_intensity", "displaced_detail"), (s_tests, "tests.csv")):
        measures.update(displacement(s_tests))
    if not missing(("entry_types",), (c_writes, "writes.csv")):
        measures.update(entry_types(c_writes, unknown))

    # R16
    gate_rows = table(classify_dir, "classify", "gate.csv") if str(run.get("condition") or "") == "C" else []
    instrument = instrument_evidence(str(run.get("condition") or ""), classification, gate_rows, c_writes,
                                     denials, s_tests, measures, injected if files and denials is not None else None)

    obj = {"provenance": {"commit": head, "classify_commit": _suffix(Path(setup.classify), "classify"),
                          "score_commit": _suffix(Path(setup.score), "score"),
                          "study_commit": (run.get("commit") or {}).get("study"),
                          "key": run.get("key"), "row": run.get("row"), "block": run.get("block"),
                          "position": run.get("position"), "condition": run.get("condition"),
                          "inputs": dict(sorted(inputs.items()))},
           "measures": measures, "token_checks": checks, "readings": found, "discrepancies": discrepancies,
           "instrument": instrument}
    return {"extract.json": (json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode("utf-8"),
            "visible.csv": _csv(VISIBLE_COLUMNS, blocks),
            "test_bytes.csv": _csv(TEST_BYTES_COLUMNS, rows),
            "injected.csv": _csv(INJECTED_COLUMNS, injected),
            "rendered_blocks.csv": _csv(BLOCK_COLUMNS, block_rows),
            "governed_sequence.csv": _csv(SEQUENCE_COLUMNS, sequence),
            "detours.csv": _csv(DETOUR_COLUMNS, detour_rows),
            "fix_cycles.csv": _csv(FIX_CYCLE_COLUMNS, cycle_rows)}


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
    """R2, R3, R16: checks the whole extraction (detail 2's order; Refused, nothing written), then writes each
    attempt's folder whole or not at all, `refused.csv` when one is refused, and `t2.json` (R16 in detail 7). Returns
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
    evidence: dict = {}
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
        evidence[attempt.name] = json.loads(files["extract.json"]).get("instrument") or {}
    (out / "t2.json").write_bytes((json.dumps(assess(evidence), indent=1, sort_keys=True, ensure_ascii=False) + "\n")
                                  .encode("utf-8"))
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
