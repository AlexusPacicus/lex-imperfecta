"""Builders for the tests of specs/extraction.md R9 as D10 revises it (fifth cycle): the stream's `user` events with a `tool_result`, the rows of
classify's `denials.csv`, the rows of `rendered_blocks.csv`, the one world (record, stream and denials) the end-to-end tests share, and the values
the record's words give for it. Expected values are written out here from the record, never computed by the module's functions. Synthetic data
only. The world itself (`World.att(record=..., denials=..., stream=...)`) is in extract_builders.py; the attachments and blobs are in
extract2_builders.py."""
from __future__ import annotations

import extract_builders as B
import extract2_builders as X
from extract2_builders import attachment, blob, hook, instructions, irow, msg, tb
from extract3_builders import D
from extract_builders import b

BLOCK_COLUMNS = ("block", "bytes", "kinds", "injections", "content_bytes", "wrapper_bytes", "shared")
NA_CR = ("not applicable", "a client record")
NA_TR = ("not applicable", "a tool result")
SHARED = ("unavailable", "shared block")
NO_BLOCK = ("unavailable", "no block")
NO_RESULT = ("unavailable", "no tool result")
KEY = "k0000001"
P = "claude-config/projects/p1/s1.jsonl"
SS = "SessionStart:startup"


# ------------------------------------------------------------------------------------------------ the stream
def uresult(call: str, content, is_error: bool = True) -> dict:
    """A `user` event of the stream holding one `tool_result` for `call`: `content` a text or a list of content blocks."""
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call, "content": content,
                                                                      "is_error": is_error}]}}


def stream5(*extra) -> list:
    """init, one assistant text, the extra events, the result."""
    return [B.INIT, B.assistant("m1", B.text("hello")), *extra, B.RESULT]


def tbs(*texts: str) -> list:
    """A list of `text` content blocks."""
    return [tb(t) for t in texts]


def ents(*items) -> list:
    """(source `f:<n>`, entry) for each item, from 1."""
    return [(f"f:{i}", e) for i, e in enumerate(items, 1)]


def den(kind: str, call: str, seen: str = "true", text: str | None = None, **kw) -> dict:
    """A row of classify's `denials.csv` (its `text` is the first line only, whatever the result holds)."""
    return D(kind, call, seen=seen, text=text if text is not None else f"first line of {kind} {call}", **kw)


# ------------------------------------------------------------------------------------------------ rows of rendered_blocks.csv
def cell(v) -> str:
    """A cell of rendered_blocks.csv as csv reads it: booleans `true`/`false`, a list joined by spaces, None as empty."""
    if v is True:
        return "true"
    if v is False:
        return "false"
    if v is None:
        return ""
    if isinstance(v, (list, tuple)):
        return " ".join(str(x) for x in v)
    return str(v)


def cells(r: dict) -> dict:
    """A row of `rendered_blocks` or of the csv, every cell as text, the record's columns only (a missing column reads as empty)."""
    return {c: cell(r.get(c)) for c in BLOCK_COLUMNS}


def brow(block: int, text: str, kinds, orders, content, shared: bool) -> dict:
    """The row the record gives for a block: `bytes` those of `text`, `kinds` a text (or, for a block of one kind only, a pair of texts of
    which either is accepted by `kinds_ok`), `orders` the injections' orders, `content` their `content_bytes` (None when one is unavailable)."""
    return {"block": block, "bytes": b(text), "kinds": kinds, "injections": " ".join(str(o) for o in orders),
            "content_bytes": "" if content is None else content, "wrapper_bytes": "" if content is None else b(text) - content,
            "shared": "true" if shared else "false"}


def canon_blocks(got: list, expected: list) -> tuple[list, list]:
    """(the got rows as cells, the expected rows as cells): an expected `kinds` given as a tuple of acceptable texts (a block whose injections
    are all of one kind: the record does not say whether that kind is repeated) is replaced by the got text when that is one of them."""
    g = [cells(r) for r in got]
    e = []
    for i, r in enumerate(expected):
        c = {k: cell(v) for k, v in r.items() if k != "kinds"}
        k = r["kinds"]
        c["kinds"] = (g[i]["kinds"] if i < len(g) and g[i]["kinds"] in k else k[0]) if isinstance(k, tuple) else k
        e.append({col: c[col] for col in BLOCK_COLUMNS})
    return g, e


def val(m):
    """(value, availability) of a measure, whatever its provenance and cause; (None, None) when it is no measure."""
    return (m.get("value"), m.get("availability")) if isinstance(m, dict) else (None, None)


# ------------------------------------------------------------------------------------------------ the world the end-to-end tests share
ANN = "Actuarii ready ñ"
DATE = "2026-12-18"
HOOK_TXT = "hook says no"
RULE = "Rule one.\n"
CWD, BRANCH = "/w", "main"
WRAP_A = f"<system-reminder>\n{SS} hook success: {ANN}\n</system-reminder>"
SH1 = f"Today's date is {DATE}. PreToolUse:Write hook says: {HOOK_TXT}."
WRAP_MD = f"Contents of CLAUDE.md:\n\n{RULE}"
ENV = f"cwd={CWD} branch={BRANCH}"
T1 = "PreToolUse:Write hook error: [h]: refused ñ\nthe second line of the result\nand a third"
T4A, T4B = "kit says ", "no ñ"
T4 = T4A + T4B

RECORD = [hook(ANN, "SessionStart", SS, 120),
          attachment("date", date=DATE),
          hook(HOOK_TXT, "PreToolUse", "PreToolUse:Write", 40),
          attachment("prompt_snapshot", text="Today's date"),
          instructions(RULE),
          attachment("environment", snapshot={"cwd": CWD, "git": {"branch": BRANCH, "dirty": False}, "n": 3}),
          attachment("diagnostics", items=["d1"]),
          attachment("deferred_tools_record", names=["a tool"]),
          blob(system=["a system prefix"], messages=[msg("user", WRAP_A, SH1, WRAP_MD, ENV)])]

DENIALS = [den("gate", "t1"),                        # seen: injected, a multi-line result
           den("apart", "t2"),                       # apart: no denial
           den("sandbox", "t3"),                     # seen sandbox: counted apart
           den("kit", "t4"),                         # seen: injected, a list of text blocks
           den("sandbox", "t5", seen="false"),       # an E6 sandbox denial the agent did not see
           den("permission", "t6"),                  # seen, but the stream has no result for it
           den("gate", "t7", seen="false"),          # not seen
           den("sandbox", "t8")]                     # seen sandbox: counted apart

STREAM = stream5(uresult("t1", T1), uresult("t2", "apart text"), uresult("t3", "sandbox output"),
                 uresult("t4", [tb(T4A), {"type": "image", "source": {"type": "base64", "data": "x"}}, tb(T4B)]),
                 uresult("t5", "sandbox unseen"), uresult("t7", "unseen gate"), uresult("t8", "more sandbox"))


def world_expected_rows() -> list[dict]:
    """The rows of injected.csv of that world, from the record's words."""
    return [irow(1, f"{P}:1", "hook_success", "announcement", SS, b(ANN), b(WRAP_A)),
            irow(2, f"{P}:2", "date", "reminder", "", b(DATE), SHARED),
            irow(3, f"{P}:3", "hook_success", "hook output", "PreToolUse:Write", b(HOOK_TXT), SHARED),
            irow(4, f"{P}:4", "prompt_snapshot", "client record", "", NA_CR, NA_CR),
            irow(5, f"{P}:5", "instructions", "CLAUDE.md", "", b(RULE), b(WRAP_MD)),
            irow(6, f"{P}:6", "environment", "reminder", "", b(CWD) + b(BRANCH), b(ENV)),
            irow(7, f"{P}:7", "diagnostics", "reminder", "", ("unavailable", "kind not listed"), NO_BLOCK),
            irow(8, f"{P}:8", "deferred_tools_record", "client record", "", NA_CR, NA_CR),
            irow(9, "denials.csv:1", "denial", "denial", "", b(T1), NA_TR),
            irow(10, "denials.csv:4", "denial", "denial", "", b(T4), NA_TR),
            irow(11, "denials.csv:6", "denial", "denial", "", NO_RESULT, NA_TR)]


def world_expected_blocks() -> list[dict]:
    """The rows of rendered_blocks.csv of that world (blocks by their first injection)."""
    return [brow(1, WRAP_A, "hook_success", [1], b(ANN), False),
            brow(2, SH1, "date+hook_success", [2, 3], b(DATE) + b(HOOK_TXT), True),
            brow(3, WRAP_MD, "instructions", [5], b(RULE), False),
            brow(4, ENV, "environment", [6], b(CWD) + b(BRANCH), False)]


def sums(count: int, cb_: int = 0, cu: int = 0, rb: int = 0, ru: int = 0) -> dict:
    return X.sums(count, cb_, cu, rb, ru)


def world_expected_by_kind() -> dict:
    return {"hook_success": sums(2, b(ANN) + b(HOOK_TXT), 0, b(WRAP_A), 1), "date": sums(1, b(DATE), 0, 0, 1),
            "instructions": sums(1, b(RULE), 0, b(WRAP_MD), 0), "environment": sums(1, b(CWD) + b(BRANCH), 0, b(ENV), 0),
            "diagnostics": sums(1, 0, 1, 0, 1), "denial": sums(3, b(T1) + b(T4), 1, 0, 0)}


def world_expected_by_category() -> dict:
    return {"announcement": sums(1, b(ANN), 0, b(WRAP_A), 0), "hook output": sums(1, b(HOOK_TXT), 0, 0, 1),
            "reminder": sums(3, b(DATE) + b(CWD) + b(BRANCH), 1, b(ENV), 2), "CLAUDE.md": sums(1, b(RULE), 0, b(WRAP_MD), 0),
            "denial": sums(3, b(T1) + b(T4), 1, 0, 0)}


def world_expected_blocks_measure() -> dict:
    return {"blocks": 4, "bytes": b(WRAP_A) + b(SH1) + b(WRAP_MD) + b(ENV), "mixed_blocks": 1, "mixed_bytes": b(SH1)}
