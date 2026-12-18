"""Builders for the tests of specs/extraction.md R9-R10 (second cycle; checks 6 and 7, and 2 and I4 as they apply): entries of the client's
record (`claude-config/projects/*/*.jsonl`) and the stream lines that carry the `init` and `result` events, in the layouts the record
names ("R9-R10 in detail", items 1-3, 5, 6; `harness/contexts/B-hook.json` and `B-md.json` for the shape of `attachment` entries). The
world itself (`World.att(record=..., denials=..., clock=...)`) is in extract_builders.py. Synthetic data only; nothing here calls the
module's functions under test."""
from __future__ import annotations

import json

import extract_builders as B

B_BYTES = B.b


# ------------------------------------------------------------------------------------------------ the client's record
def attachment(kind: str, **fields) -> dict:
    """An `attachment` entry: {"type": "attachment", "attachment": {"type": kind, ...}}."""
    return {"type": "attachment", "attachment": {"type": kind, **fields}, "uuid": "u", "timestamp": "2026-12-18T00:00:00Z"}


def hook(content, event: str = "SessionStart", name: str | None = "SessionStart:startup", ms: int | None = 100, **extra) -> dict:
    """A `hook_success` attachment (its `hookEvent`, `hookName`, `content`, `durationMs`)."""
    fields = {"hookEvent": event, "content": content, **extra}
    if name is not None:
        fields["hookName"] = name
    if ms is not None:
        fields["durationMs"] = ms
    return attachment("hook_success", **fields)


def instructions(*contents: str) -> dict:
    """An `instructions` attachment: `files`, one element per content."""
    return attachment("instructions", files=[{"path": f"f{i}.md", "content": c} for i, c in enumerate(contents)])


def tb(t: str) -> dict:
    """A text block."""
    return {"type": "text", "text": t}


def msg(role: str, *texts: str) -> dict:
    """A message with the given role and one text block per text."""
    return {"role": role, "content": [tb(t) for t in texts]}


def blob(*, system=(), messages=(), key: str = "request") -> dict:
    """An `api-request-blob` entry: the request under `key`, its `system` list and its `messages`."""
    request = {}
    if system:
        request["system"] = [tb(t) for t in system]
    if messages:
        request["messages"] = list(messages)
    return {"type": "api-request-blob", key: request}


def usage(inp: int, cc: int, cr: int, c5: int | None = None, c1: int | None = None, out: int = 1) -> dict:
    """A `usage` object of the client's record or of the `result` event: the five input counts and the output tokens."""
    u = {"input_tokens": inp, "cache_creation_input_tokens": cc, "cache_read_input_tokens": cr, "output_tokens": out}
    if c5 is not None or c1 is not None:
        u["cache_creation"] = {"ephemeral_5m_input_tokens": c5, "ephemeral_1h_input_tokens": c1}
    return u


def asst(mid, u: dict | None) -> dict:
    """An `assistant` entry of the client's record with `message.id` and `message.usage` (omitted when `u` is None)."""
    message = {"id": mid, "role": "assistant", "content": [B.text("x")]}
    if u is not None:
        message["usage"] = u
    return {"type": "assistant", "message": message}


def result_event(u: dict | None = None, **fields) -> dict:
    """The stream's `result` event: `usage` when given, and `duration_ms`, `duration_api_ms`, `num_turns`, ... as `fields`."""
    event = {"type": "result", "subtype": "success", **fields}
    if u is not None:
        event["usage"] = u
    return event


# ------------------------------------------------------------------------------------------------ expected values
def irow(order: int, source: str, kind: str, category: str, hook_name: str, content, rendered) -> dict:
    """A row of `injected.csv` as `injections` gives it (`order` and available bytes integers, empty cells ""); `content` and `rendered`:
    an integer (available bytes) or an (availability, cause) pair."""
    r = {"order": order, "source": source, "kind": kind, "category": category, "hook": hook_name}
    for name, v in (("content", content), ("rendered", rendered)):
        if isinstance(v, int):
            r[f"{name}_bytes"], r[f"{name}_availability"], r[f"{name}_cause"] = v, "available", ""
        else:
            r[f"{name}_bytes"], r[f"{name}_availability"], r[f"{name}_cause"] = "", v[0], v[1]
    return r


def csv_cells(r: dict) -> dict:
    """The same row as csv reads it back (every cell a string)."""
    return {k: str(v) for k, v in r.items()}


def sums(count: int, cb_: int = 0, cu: int = 0, rb: int = 0, ru: int = 0) -> dict:
    """The value of one name of `injected_by_kind` or `injected_by_category`."""
    return {"count": count, "content_bytes": cb_, "content_unavailable": cu, "rendered_bytes": rb, "rendered_unavailable": ru}


MISSING = object()


def find(obj, name: str, depth: int = 3):
    """The value of key `name` at the top of `obj` or, failing that, under a dict below it (MISSING when there is none): the record names
    the readings but not how `readings` nests them."""
    if isinstance(obj, dict):
        if name in obj:
            return obj[name]
        if depth:
            for v in obj.values():
                r = find(v, name, depth - 1)
                if r is not MISSING:
                    return r
    return MISSING


def holds(obj, value, depth: int = 3) -> bool:
    """Whether some value of `obj`, or of a dict below it, equals `value`."""
    if isinstance(obj, dict):
        if any(v == value for v in obj.values()):
            return True
        return bool(depth) and any(holds(v, value, depth - 1) for v in obj.values())
    return False


def dumps(entries) -> str:
    return "".join((e if isinstance(e, str) else json.dumps(e)) + "\n" for e in entries)
