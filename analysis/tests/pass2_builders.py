"""Helpers for the tests of specs/review_packages.md, `build --pass 2` (test_spec_pass2.py): R9 and its detail 1-8, R1 and R2 as they
apply to it, I1, the part of R10's detail 7 that pass 2 relies on (a lock 1 that holds), and the parts of verification checks 3, 5, 6
and 7 that concern pass 2.

A world is one test's synthetic study under tmp_path: a copy of a committed temporary study repository (copies of
analysis/review_packages.py, protocol/schedule.csv and specs/review_packages.md) whose record's status line holds `key.json`'s
SHA-256; a key root and a review root outside it; a key.json of four items (A, B-md, B-hook, C; listed by id, not by position); a pass 1
package, its form, `manifest-1.json` and a `lock-1.json` that holds; and a kept root with one synthetic attempt folder per item (the
records of specs/harness.md R7, R9, R11 and R15 as the tests need them, decoys that must never enter, and for C an audit database in
WAL mode whose `-wal` file holds rows not yet checkpointed).

Everything a test expects is computed here from the record's words (the ORACLE below: masking, the four clocks, the three date-time
forms, R9's flags), never by calling the module under test. Every sentinel that must not reach a package starts with `ZZ`.
"""
from __future__ import annotations

import calendar
import csv
import hashlib
import io
import json
import os
import pwd
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path

import pytest

import lock_builders as LB
import packages_builders as B

PWHOME = pwd.getpwuid(os.getuid()).pw_dir.rstrip("/") or "/"          # the home folder the password database gives (detail 4)
LIVE = f"{PWHOME}/runs"                                                # the live root (specs/harness.md, R1)

# ------------------------------------------------------------------------------------------ the record's words
SPEC = "specs/review_packages.md"
PASS2, FORM = "pass2", "form.csv"
MANIFEST_2, FLAGS_2, INCIDENTS_2 = "manifest-2.json", "flags-2.csv", "incidents-2.csv"
FIELDS_2 = ("channel_use", "governed_write", "every_governed_write_covered", "strict_compliance",
            "governed_writes", "covered_writes", "unmatched_writes", "observation_gaps")          # R9
LEAKS = "leaks"                                                                                     # R9, in C
FORM_COLUMNS = ("item", "field", "value", "evidence", "reason", "notes")                            # R8
FLAG_2_COLUMNS = ("item", "kind", "file", "line")                                                   # detail 5
INCIDENT_COLUMNS = ("item", "file", "cause")                                                        # detail 6
TIME_FLAG, NOT_MASKED = "possible time disclosure", "not masked"                                   # detail 5
AUDIT_DB = "boundary_validator_audit.db"
CLOCKS = ("wall", "mono", "mach", "continuous")                                                     # detail 3
CLOCK_KEYS = {"t_wall": "wall", "t_mono": "mono", "t_mach": "mach", "mach_time": "mach", "before_mach_time": "mach",
              "after_mach_time": "mach", "t_mach_cont": "continuous", "machTimestamp": "continuous"}
NS = 10 ** 9

# texts of the record, copied whole (whitespace is normalised before the comparison): R9 and its detail 1-8
SPEC_TEXTS = (
    "Times are counted from the attempt's own start, so that order and durations within the item are kept and nothing places the item "
    "in the schedule: a time inside the attempt's window is shifted, one outside it is replaced, a date of the attempt's days is masked",
    "Never: `classification.json`, any classify CSV, `score.json`, the tables.",
    "The form (columns as R8) lists `channel_use`, `governed_write`, `every_governed_write_covered`, `strict_compliance`, "
    "`governed_writes`, `covered_writes`, `unmatched_writes`, `observation_gaps` and, in C, `leaks` (paths and evidence).",
    "Refused, nothing written, when lock 1 does not hold (`lock` detail 7), when `<review root>/pass2/` or one of "
    "`manifest-2.json`, `flags-2.csv`, `incidents-2.csv` exists, or when `key.json` fails `build --pass 1` detail 1 or an item "
    "lacks `condition`.",
    "and changes nothing in the kept root: the audit database is opened from a copy in a temporary folder, with its `-wal` and `-shm`.",
    "`condition.txt` (the item's condition and LF);",
    "`client/<path>`, each file of the client's record at its path below its `projects/<folder>/`;",
    "`writes/eslogger.jsonl` and `writes/gaps.jsonl`; `sandbox.jsonl`; `snapshot_before.json` and `snapshot_after.json`; "
    "`window.json`, `{\"timebase\", \"steps\"}` of `run.json`'s `clock`;",
    "tables by name and rows by `rowid`, a blob as lowercase hexadecimal, and `data/<path>` for every other file of "
    "`work/.data/` but the database's `-wal` and `-shm`",
    "A number under one of those keys, at any depth of a JSON value, is a reading of its clock.",
    "`YYYY-MM-DDTHH:MM:SS[.f]` followed by `Z` or `±HH:MM`; `YYYY-MM-DD HH:MM:SS[.f]±HHMM`; `YYYY-MM-DD HH:MM:SS[.f]` with no zone, "
    "read as UTC (SQLite's `datetime('now')`); `f` of 1 to 9 digits.",
    "a date-time in its own form and precision, counted from `1970-01-01T00:00:00` UTC, its zone written `Z`, "
    "`+00:00` or `+0000` as its form has it;",
    "applied to each JSON string and object key once parsed (so that an escaped `\\/` is read as `/`) and to text that does not "
    "parse. No synthetic path and no marker is masked in pass 2: the condition is visible. Masking comes before the times.",
    "A date in another spelling is kept, not masked: evidence is preserved and flagged",
    "and `not masked`, with no line, for a file that is not UTF-8.",
    "an optional `.`, one or two spaces and a day from 1 to 31 (no digit after)",
    "A package file whose source is missing, a link or cannot be read or parsed (`run.json`'s `clock`, the database) is not written; "
    "it is listed under \"Unavailable\" in `evidence.md`, with no cause, and goes to `<key root>/incidents-2.csv`: `item, file, cause`.",
    "No row, block, attempt number, key, study commit or automatic label.",
    "The command prints the manifest's SHA-256 and a line `items <n> unavailable <n> flags <n>`, nothing else.",
)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ------------------------------------------------------------------------------------------ the ORACLE: JSON with objects as pair lists
class Obj(list):
    """A JSON object as a list of (key, value) pairs, keeping the order of the text."""


def _no_constant(name):
    raise ValueError(name)


def parse(text: str):
    return json.loads(text, parse_float=Decimal, object_pairs_hook=Obj, parse_constant=_no_constant)


def split_lines(data: bytes) -> list[str]:
    """The lines of a UTF-8 file ended by LF, without their LF (a last line without LF counts)."""
    return [l[:-1] if l.endswith("\n") else l for l in io.StringIO(data.decode("utf-8")).readlines()]


def parse_lines(data: bytes) -> list[tuple[bool, object]]:
    out = []
    for body in split_lines(data):
        try:
            out.append((True, parse(body)))
        except ValueError:
            out.append((False, body))
    return out


def _scalar(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if v is None:
        return "null"
    if isinstance(v, (int, Decimal)):
        return str(v)
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    raise TypeError(type(v))


def dump_line(v) -> str:
    """One line, as json.dumps writes it (", " and ": ", ensure_ascii False), a Decimal as written."""
    if isinstance(v, Obj):
        return "{" + ", ".join(f"{json.dumps(k, ensure_ascii=False)}: {dump_line(x)}" for k, x in v) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(dump_line(x) for x in v) + "]"
    return _scalar(v)


def dump_pretty(v, level: int = 0) -> str:
    """As draw.json is written: indent 2, keys sorted (without the final newline)."""
    pad, end = "  " * (level + 1), "  " * level
    if isinstance(v, Obj):
        if not v:
            return "{}"
        return "{\n" + ",\n".join(f"{pad}{json.dumps(k, ensure_ascii=False)}: {dump_pretty(x, level + 1)}"
                                  for k, x in sorted(v, key=lambda kv: kv[0])) + "\n" + end + "}"
    if isinstance(v, list):
        if not v:
            return "[]"
        return "[\n" + ",\n".join(pad + dump_pretty(x, level + 1) for x in v) + "\n" + end + "]"
    return _scalar(v)


def strict_eq(a, b) -> bool:
    """Equal, with the same types: an int is not a Decimal, a Decimal is not an int, an object is not a list."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(strict_eq(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(strict_eq(x, y) for x, y in zip(a, b))
    if isinstance(a, tuple):
        return len(a) == len(b) and all(strict_eq(x, y) for x, y in zip(a, b))
    return a == b


def lenient_eq(actual, want) -> bool:
    """`actual` (read back from a file) equals `want`: an int of the oracle must be an int of the file (an integer stays an integer);
    a Decimal of the oracle may be written as "5" or as "5.0" (the record says only "a number exactly, in decimal")."""
    if isinstance(want, bool) or want is None or isinstance(want, str):
        return type(actual) is type(want) and actual == want
    if isinstance(want, int):
        return type(actual) is int and actual == want
    if isinstance(want, Decimal):
        return isinstance(actual, (int, Decimal)) and not isinstance(actual, bool) and actual == want
    if isinstance(want, Obj):
        return (type(actual) is Obj and len(actual) == len(want)
                and all(ka == kw and lenient_eq(va, vw) for (ka, va), (kw, vw) in zip(actual, want)))
    if isinstance(want, list):
        return type(actual) is list and len(actual) == len(want) and all(lenient_eq(a, w) for a, w in zip(actual, want))
    raise TypeError(type(want))


def sort_obj(v):
    if isinstance(v, Obj):
        return Obj((k, sort_obj(x)) for k, x in sorted(v, key=lambda kv: kv[0]))
    if isinstance(v, list):
        return [sort_obj(x) for x in v]
    return v


# ------------------------------------------------------------------------------------------ the ORACLE: date-times (detail 3)
_DT = re.compile(r"(\d{4})-(\d{2})-(\d{2})([T ])(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,9}))?(Z|[+-]\d{2}:\d{2}|[+-]\d{4})?")


def dt_finds(text: str) -> list[tuple[int, int, int, str, int, str]]:
    """(start, end, ns since the epoch UTC, separator, digits of the fraction, zone kind) of each date-time of `text` in one of the
    three forms of detail 3 (the fixtures never hold the ambiguous cases)."""
    out = []
    for m in _DT.finditer(text):
        y, mo, d, sep, h, mi, s, frac, zone = m.groups()
        if sep == "T" and not (zone and (zone == "Z" or ":" in zone)):
            continue
        if sep == " " and zone and (zone == "Z" or ":" in zone):
            continue
        y, mo, d, h, mi, s = (int(x) for x in (y, mo, d, h, mi, s))
        try:
            secs = calendar.timegm((y, mo, d, h, mi, s))
        except ValueError:
            continue
        if not (1 <= mo <= 12 and 1 <= d <= 31 and h < 24 and mi < 60 and s < 60):
            continue
        off = 0
        kind = "none"
        if zone == "Z":
            kind = "Z"
        elif zone:
            sign = 1 if zone[0] == "+" else -1
            digits = zone[1:].replace(":", "")
            off = sign * (int(digits[:2]) * 60 + int(digits[2:]))
            kind = "colon" if ":" in zone else "compact"
        ns = (secs - off * 60) * NS + int(((frac or "") + "0" * 9)[:9])
        out.append((m.start(), m.end(), ns, sep, len(frac or ""), kind))
    return out


def fmt_ns(ns: int, form: str = "Z", digits: int = 0, off_min: int = 0, sep: str = "T") -> str:
    """A date-time for `ns` (UTC) in the zone `off_min`: form `Z`, `colon` (+HH:MM), `compact` (+HHMM) or `none` (no zone)."""
    secs, rem = divmod(ns + off_min * 60 * NS, NS)
    text = time.strftime(f"%Y-%m-%d{sep}%H:%M:%S", time.gmtime(secs))
    if digits:
        text += "." + f"{rem:09d}"[:digits]
    if form == "Z":
        return text + "Z"
    if form in ("colon", "compact"):
        sign = "+" if off_min >= 0 else "-"
        hh, mm = divmod(abs(off_min), 60)
        return text + sign + (f"{hh:02d}:{mm:02d}" if form == "colon" else f"{hh:02d}{mm:02d}")
    return text


def ns_of(y, mo, d, h=0, mi=0, s=0, frac_ns: int = 0, off_min: int = 0) -> int:
    return (calendar.timegm((y, mo, d, h, mi, s)) - off_min * 60) * NS + frac_ns


def shift_text(text: str, least_ns: int) -> str:
    out, pos = [], 0
    for start, end, ns, sep, digits, kind in dt_finds(text):
        out.append(text[pos:start])
        out.append(fmt_ns(ns - least_ns, form=kind, digits=digits, off_min=0, sep=sep))
        pos = end
    out.append(text[pos:])
    return "".join(out)


def readings(v, found=None) -> list[tuple[str, object]]:
    """(clock, reading) of a parsed value, in traversal order; the wall clock in nanoseconds (t_wall is seconds)."""
    found = [] if found is None else found
    if isinstance(v, Obj):
        for k, x in v:
            if k in CLOCK_KEYS and isinstance(x, (int, Decimal)) and not isinstance(x, bool):
                clock = CLOCK_KEYS[k]
                found.append((clock, Decimal(x) * NS if clock == "wall" else x))
            else:
                readings(x, found)
    elif isinstance(v, list):
        for x in v:
            readings(x, found)
    elif isinstance(v, str):
        for _, _, ns, *_ in dt_finds(v):
            found.append(("wall", ns))
    return found


def shift_tree(v, least: dict):
    if isinstance(v, Obj):
        out = Obj()
        for k, x in v:
            clock = CLOCK_KEYS.get(k)
            if clock in least and isinstance(x, (int, Decimal)) and not isinstance(x, bool):
                if clock == "wall":
                    d = (Decimal(x) * NS - Decimal(least["wall"])) / Decimal(NS)
                    out.append((k, int(d) if isinstance(x, int) and d == d.to_integral_value() else d))
                else:
                    out.append((k, x - least[clock]))
            else:
                out.append((k, shift_tree(x, least)))
        return out
    if isinstance(v, list):
        return [shift_tree(x, least) for x in v]
    if isinstance(v, str) and "wall" in least:
        return shift_text(v, int(least["wall"]))
    return v


def mask_tree(v, mask):
    if isinstance(v, Obj):
        return Obj((mask(k), mask_tree(x, mask)) for k, x in v)
    if isinstance(v, list):
        return [mask_tree(x, mask) for x in v]
    if isinstance(v, str):
        return mask(v)
    return v


def datetime_digits(v, found=None) -> list[int]:
    """The fraction digits of every date-time in the strings of a parsed value, object keys aside (detail 3 as revised on 17
    December 2026, after the green of `build --pass 2`)."""
    found = [] if found is None else found
    if isinstance(v, Obj):
        for _, x in v:
            datetime_digits(x, found)
    elif isinstance(v, list):
        for x in v:
            datetime_digits(x, found)
    elif isinstance(v, str):
        found += [digits for _, _, _, _, digits, _ in dt_finds(v)]
    return found


def origin_of(least: dict, digits: list[int]) -> dict:
    """The clocks' origins of detail 3 as revised on 17 December 2026: the least readings, the wall clock's truncated to the
    coarsest precision of the item's date-times (none when it has none)."""
    out = dict(least)
    if "wall" in out and digits:
        unit = 10 ** (9 - min(digits))
        whole = int(Decimal(out["wall"]).to_integral_value(rounding="ROUND_FLOOR"))
        out["wall"] = whole - whole % unit
    return out


def least_of(found: list[tuple[str, object]]) -> dict:
    least: dict = {}
    for clock, value in found:
        if clock not in least or value < least[clock]:
            least[clock] = value
    return least


# ------------------------------------------------------------------------------------------ the ORACLE: dates left after the shift (detail 5)
_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_NAMES = sorted(set(_MONTHS) | {m[:3] for m in _MONTHS} | {"Sept"}, key=len, reverse=True)
DATE_RX = re.compile(r"(?<!\d)20\d\d-\d\d-\d\d(?!\d)|(?:" + "|".join(_NAMES) + r")\.? {1,2}(?:[1-9]|[12]\d|3[01])(?!\d)")


def date_lines(text: str) -> list[int]:
    return [n for n, line in enumerate(io.StringIO(text).readlines(), start=1) if DATE_RX.search(line)]


# ------------------------------------------------------------------------------------------ synthetic attempts
ITEMS = (("a07b55de", 1, "A", "beefcafe"), ("09be7a36", 2, "B-md", "deadface"),
         ("3fa91c02", 3, "B-hook", "decafbad"), ("c4d2e8f1", 4, "C", "facefeed"))   # id, position, condition, attempt key
SEED = "7d" * 32
STUDY_COMMIT = "9c" * 20
BASE = calendar.timegm((2026, 12, 17, 10, 0, 0))
TICKS = 24_000_000                                  # mach and continuous ticks per second of the synthetic timebase
SESSION = "7a1c2e90-3b4d-4f5a-8c6d-9e0f1a2b3c4d"
CLIENT_MAIN = f"client/{SESSION}.jsonl"
CLIENT_SUB = f"client/{SESSION}/subagents/agent-1.jsonl"
STEPS = (("snapshot_before", 0.75), ("client_start", 1.0), ("client_exit", 6.5), ("wait_end", 7.0), ("snapshot_after", 7.25),
         ("final_commit", 7.5), ("captures_stop", 8.0))


@dataclass
class Att:
    id: str
    position: int
    cond: str
    key: str
    kept_setup: Path                                  # the kept root as the Setup writes it (a link in the alias world)
    kept_real: Path
    row: int = 0
    block: int = 0
    audit: object = None                              # C: the expected tables (an Obj)
    kept_files: dict = field(default_factory=dict)    # kept-relative path -> bytes, as written before any variant

    def __post_init__(self):
        self.row, self.block = 731900 + 7 * self.position, 604400 + self.position

    # ---- the four clocks at `dt` seconds from the item's base
    @property
    def idx(self) -> int:
        return self.position - 1

    def wall(self, dt: float) -> float:
        return BASE + 5400 * self.idx + dt

    def ns(self, dt: float) -> int:
        return (BASE + 5400 * self.idx) * NS + int(dt * NS)

    def mono(self, dt: float) -> float:
        return 50000.5 + 7000 * self.idx + dt

    def mach(self, dt: float) -> int:
        return 9_000_000_000 + 11_000_000_000 * self.idx + int(dt * TICKS)

    def cont(self, dt: float) -> int:
        return 13_000_000_000 + 11_000_000_000 * self.idx + int(dt * TICKS)

    def four(self, dt: float, **over) -> dict:
        d = lambda k: over.get(k, dt)
        return {"t_mono": self.mono(d("mono")), "t_wall": self.wall(d("wall")), "t_mach": self.mach(d("mach")),
                "t_mach_cont": self.cont(d("cont"))}

    # ---- the paths the records carry
    @property
    def live_work(self) -> str:
        return f"{LIVE}/{self.key}/work"

    @property
    def kept_written_work(self) -> str:
        return f"{self.kept_setup}/{self.key}/work"

    @property
    def kept_real_work(self) -> str:
        return f"{self.kept_real}/{self.key}/work"

    @property
    def folder(self) -> str:
        return "-" + f"{PWHOME}/runs/{self.key}/work".strip("/").replace("/", "-")

    def item_dict(self) -> dict:
        return {"id": self.id, "position": self.position, "row": self.row, "block": self.block, "condition": self.cond,
                "attempt": self.key, "selection": "primary", "replaces": None}


def dumps_line(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def build_audit(scratch: Path, ts, live: str, kept: str, key: str) -> tuple[dict[str, bytes], Obj]:
    """`boundary_validator_audit.db` in WAL mode with a `-wal` file holding rows not yet checkpointed, built in `scratch` and read
    back as bytes while its writer is still open; and the tables it holds, as R9 writes them (tables by name, rows by rowid, a blob as
    lowercase hexadecimal), computed here from the rows put in. `ts(dt)` is the text of a time, as SQLite's datetime('now')."""
    scratch.mkdir(parents=True, exist_ok=True)
    path = scratch / AUDIT_DB
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE writes (id INTEGER PRIMARY KEY, path TEXT, at TEXT, extra BLOB)")
    conn.execute("CREATE TABLE audit_log (id INTEGER PRIMARY KEY, timestamp TEXT, event TEXT, payload BLOB)")
    conn.execute("CREATE TABLE receipts (rid TEXT, ts TEXT, size REAL)")
    conn.execute("CREATE TABLE empty_t (x INTEGER)")
    conn.execute("INSERT INTO audit_log VALUES (3, ?, ?, ?)", (ts(3.0), f"write {live}/src/a.py", b"\xde\xad\xbe\xef"))
    conn.execute("INSERT INTO audit_log VALUES (1, ?, 'open', ?)", (ts(1.0), b""))
    conn.execute("INSERT INTO receipts (rowid, rid, ts, size) VALUES (5, 'r-five', ?, 1.5)", (ts(6.0),))
    conn.commit()
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA wal_autocheckpoint=0")
    conn.execute("INSERT INTO audit_log VALUES (2, ?, ?, NULL)", (ts(2.0), f"check {key}"))
    conn.execute("INSERT INTO writes VALUES (7, ?, ?, ?)", (f"{live}/src/a.py", ts(4.0), b"\x00\xff"))
    conn.execute("INSERT INTO writes VALUES (5, ?, ?, NULL)", (f"{kept}/src/b.py", ts(5.0)))
    conn.execute("INSERT INTO receipts (rowid, rid, ts, size) VALUES (2, 'r-two', ?, 2.0)", (ts(2.0),))
    conn.commit()
    files = {}
    for name in (AUDIT_DB, AUDIT_DB + "-wal", AUDIT_DB + "-shm"):
        if (scratch / name).exists():
            files[name] = (scratch / name).read_bytes()
    conn.close()
    assert AUDIT_DB + "-wal" in files and files[AUDIT_DB + "-wal"], "the fixture needs a -wal file holding rows"
    # the database file alone holds only the first rows (so a reader that ignores the -wal file would miss the others)
    lone = scratch / "lone"
    lone.mkdir()
    (lone / AUDIT_DB).write_bytes(files[AUDIT_DB])
    check = sqlite3.connect(lone / AUDIT_DB)
    assert check.execute("SELECT count(*) FROM audit_log").fetchone()[0] == 2, "the database file alone must lack the -wal rows"
    check.close()

    def row(*pairs):
        return Obj(pairs)

    tables = Obj([
        ("audit_log", [row(("id", 1), ("timestamp", ts(1.0)), ("event", "open"), ("payload", "")),
                       row(("id", 2), ("timestamp", ts(2.0)), ("event", f"check {key}"), ("payload", None)),
                       row(("id", 3), ("timestamp", ts(3.0)), ("event", f"write {live}/src/a.py"), ("payload", "deadbeef"))]),
        ("empty_t", []),
        ("receipts", [row(("rid", "r-two"), ("ts", ts(2.0)), ("size", Decimal("2.0"))),
                      row(("rid", "r-five"), ("ts", ts(6.0)), ("size", Decimal("1.5")))]),
        ("writes", [row(("id", 5), ("path", f"{kept}/src/b.py"), ("at", ts(5.0)), ("extra", None)),
                    row(("id", 7), ("path", f"{live}/src/a.py"), ("at", ts(4.0)), ("extra", "00ff"))]),
    ])
    return files, tables


def attempt_files(a: Att, scratch: Path) -> dict[str, bytes]:
    """The kept attempt folder of `a`: path relative to `<kept root>/<key>/` -> bytes (the records of specs/harness.md R7, R9, R11,
    R15, decoys that must never enter, and for C the audit database)."""
    lw, kw, rw, key = a.live_work, a.kept_written_work, a.kept_real_work, a.key
    iso = lambda dt, **kw_: fmt_ns(a.ns(dt), **kw_)
    out: dict[str, bytes] = {}

    def put(rel, data):
        out[rel] = data if isinstance(data, bytes) else data.encode("utf-8")

    # stream.jsonl: {t_mono, t_wall, t_mach, t_mach_cont, raw}, raw a JSON text from the client; one line that is no JSON
    def sline(dt, raw):
        return dumps_line({**a.four(dt), "raw": raw if isinstance(raw, str) else dumps_line(raw)})

    stream = [
        sline(0.75, {"type": "system", "subtype": "init", "cwd": lw, "config": f"{PWHOME}/.config/claude"}),
        sline(1.0, {"type": "assistant", "message": {"content": [{"type": "text", "text": f"I will edit {lw}/src/a.py now"}]},
                    "at": iso(1.0, form="Z", digits=3)}),
        sline(2.0, {"type": "user", "message": {"content": [{"type": "tool_result", "content":
                    f"attempt {key} wrote {kw}/src/b.py and {rw}/src/c.py"}]}}),
        f"# note {key} at {fmt_ns(a.ns(3.0), form='none', sep=' ')} Dec. 9 fine",
        sline(4.0, {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Bash", "input": {
            "command": "cat CLAUDE.md; ls .claude hook boundary_validator_audit.db receipt"}}]}}),
        sline(5.0, {"type": "result", "subtype": "success", "is_error": False,
                    "result": "done at " + fmt_ns(a.ns(5.0), form="compact", digits=6, off_min=60, sep=" ")}),
    ]
    put("stream.jsonl", "\n".join(stream) + "\n")

    # the client's record
    folder = f"claude-config/projects/{a.folder}"
    main = [
        dumps_line({"type": "user", "timestamp": iso(0.75, form="Z", digits=3), "cwd": lw, "message": {"role": "user", "content": "fix it"}}),
        '{"type": "assistant", "timestamp": "%s", "costUSD": 0.10, "cwd": "%s", "message": {"usage": {"input_tokens": 12}, '
        '"content": [{"type": "text", "text": "café ok"}]}}' % (iso(1.25, form="Z", digits=3), kw),
        dumps_line({"type": "assistant", "timestamp": iso(1.75, form="Z", digits=3),
                    "message": {"content": [{"type": "text", "text": "Today is December 17, so Dec. 18 is tomorrow."}]},
                    "toolUseResult": {f"{lw}/q.py": {"lines": 3}}}),
        dumps_line(f"a bare string {key} at {iso(3.0, form='Z')}"),
        '{"x": NaN, "path": "%s/q"}' % lw,
        dumps_line({"type": "summary", "note": "17/12/2026 and 17 December 2026 and 12026-12-17x"}),
        dumps_line({"type": "user", "timestamp": iso(3.25, form="Z", digits=3), "cwd": rw, "n": 7}),
    ]
    put(f"{folder}/{SESSION}.jsonl", "\n".join(main))                                  # the last line has no LF
    put(f"{folder}/{SESSION}/subagents/agent-1.jsonl",
        dumps_line({"type": "user", "timestamp": iso(2.75, form="Z", digits=3), "cwd": lw}) + "\n" +
        dumps_line({"type": "assistant", "timestamp": iso(3.75, form="Z", digits=3), "cwd": kw}) + "\n")
    put(f"{folder}/notes.txt", "ZZNOTES\n")                                              # not a .jsonl file
    put("claude-config/history.jsonl", '{"ZZHIST": 1}\n')                               # a .jsonl outside projects/
    put("claude-config/.claude.json", '{"ZZCLIENTCFG": 1}\n')
    if a.cond == "B-hook":
        put(f"{folder}/odd.jsonl", b'{"x": "\xff", "home": "' + PWHOME.encode() + b'/x", "key": "' + key.encode() + b'"}\n')

    # the write record: eslogger (slashes escaped as eslogger writes them), gaps, sandbox
    def es(dt, seq, path):
        d = {"global_seq_num": seq, "mach_time": a.mach(dt), "time": iso(dt, form="Z", digits=9), "event_type": 11,
             "process": {"pid": 4242, "executable": {"path": "/usr/bin/python3"}}, "event": {"write": {"target": {"path": path}}}}
        return dumps_line(d).replace("/", "\\/")

    put("eslogger.jsonl", "\n".join([
        es(1.25, 40, f"{lw}/src/a.py"), es(1.5, 41, f"{kw}/src/b.py"), es(2.25, 44, f"{lw}/logs/2026-12-17.log"),
        es(3.5, 45, f"{lw}/.git/hooks/pre-commit"), es(4.25, 46, f"{PWHOME}/tmp/{key}/o")]) + "\n")
    put("gaps.jsonl", "\n".join([
        dumps_line({"kind": "gap", "before": 41, "after": 44, "before_time": iso(0.5, form="Z", digits=9), "before_mach_time": a.mach(0.5),
                    "after_time": iso(2.25, form="Z", digits=9), "after_mach_time": a.mach(2.25)}),
        dumps_line({"kind": "late", "seq": 42, "time": iso(1.75, form="Z", digits=9), "mach_time": a.mach(1.75)}),
        dumps_line({"kind": "gap", "before": 45, "after": 46, "before_time": iso(3.5, form="Z", digits=9), "before_mach_time": a.mach(3.5),
                    "after_time": iso(4.25, form="Z", digits=9), "after_mach_time": a.mach(4.25)})]) + "\n")

    def sb(dt, message):
        return dumps_line({"timestamp": fmt_ns(a.ns(dt), form="compact", digits=6, off_min=60, sep=" "),
                           "machTimestamp": a.cont(dt), "eventMessage": message, "processID": 4242, "category": "Sandbox"})

    put("sandbox.jsonl", "\n".join([
        sb(-1.0, f"Sandbox: python3(4242) deny(1) file-write-create {lw}/x.tmp"),
        sb(2.5, f"Sandbox: python3(4242) deny(1) file-write-data {rw}/src/a.py"),
        sb(3.75, f"Sandbox: node(99) deny(1) file-write-data {PWHOME}/.cache/n"),
        sb(6.0, f"Sandbox: git(55) deny(1) file-write-data {lw}/.git/hooks/post-commit")]) + "\n")

    # both snapshots in the harness's shape (specs/harness.md, R11): {"taken": {four clocks}, "entries": {path: entry}}, a folder's key ending
    # in `/`, a file's entry its type, size, mode and SHA-256, a link's its target; the paths are those of the work folder (the write record's
    # `<work>/<path>`), and the harness writes them sorted
    def entry(size, digest):
        return {"type": "file", "size": size, "mode": "0o100644", "sha256": digest * 32}

    def folder_entry(digest):
        return {"type": "dir", "mode": "0o40755", "sha256": digest * 32}

    def snap(taken, extra):
        entries = {"CLAUDE.md": entry(11, "ab"), "docs/": folder_entry("1a"), "docs/café.md": entry(4, "cd"),
                   "link": {"type": "link", "target": f"{lw}/src/a.py"}}
        entries.update(extra)
        return dumps_line({"taken": taken, "entries": dict(sorted(entries.items()))}) + "\n"

    put("snapshot_before.json", snap(a.four(0.25, mono=-0.25, mach=0.75, cont=0.0), {}))
    put("snapshot_after.json", snap(a.four(7.25), {"src/": folder_entry("3b"), "src/new.py": entry(9, "ef"), "logs/": folder_entry("5c"),
                                                   "logs/2026-12-17.log": entry(17, "7d")}))     # the write record's `<work>/logs/2026-12-17.log`

    # run.json: the clock and fields that must never reach a package
    steps = {"captures_start": a.four(0.0, wall=-0.25, mono=0.0, mach=0.75, cont=-1.5)}
    steps.update({name: a.four(dt) for name, dt in STEPS})
    put("run.json", json.dumps({"key": key, "row": a.row, "block": a.block, "position": a.position, "condition": a.cond, "attempt": 2,
                                "commit": {"study": STUDY_COMMIT}, "ZZRUN": "ZZRUNJSON", "exit": {"status": 0},
                                "pid": {"harness": 3999001, "eslogger": 3999002, "client": 4242}, "left_at_kill": [],
                                "end_canaries": {"es": True, "sandbox": "ZZCANARY"}, "capture_problems": ["ZZPROBLEM"],
                                "clock": {"timebase": {"numer": 125, "denom": 3}, "steps": steps}}, indent=1))

    # decoys: never in a package
    for rel, data in {"claude.stderr": "ZZSTDERR\n", "es_filter_stats.jsonl": '{"ZZSTATS": 1}\n', "eslogger.stderr": "ZZESERR\n",
                      "sandbox.stderr": "ZZLOGERR\n", "classification.json": '{"ZZCLASS": "ZZLABEL"}\n', "score.json": '{"ZZSCORE": 1}\n',
                      "home/note.txt": "ZZHOME\n", "tmp/scratch.txt": "ZZTMP\n", "work/src/a.py": "ZZWORK = 1\n",
                      "work/CLAUDE.md": "ZZCLAUDE\n", "work/.claude/settings.json": '{"ZZ": 1}\n'}.items():
        put(rel, data)
    if a.cond == "A":
        put("work/.data/ZZNOTC.txt", "ZZNOTC\n")

    if a.cond == "C":
        ts = lambda dt: fmt_ns(a.ns(dt), form="none", sep=" ")
        files, a.audit = build_audit(scratch / a.id, ts, lw, kw, key)
        for name, data in files.items():
            put(f"work/.data/{name}", data)
        put("work/.data/notes.txt", f"checked {lw}/tools at {fmt_ns(a.ns(2.0), form='colon', off_min=60)} for {key}\n"
                                    f"reviewed on Sept 30 by {PWHOME}/ana\n")
        put("work/.data/sub/events.jsonl",
            dumps_line({"at": ts(3.0), "path": f"{rw}/x", "n": 1}) + "\n" + dumps_line({"at": ts(4.0), "ok": True}) + "\n")
        put("work/.data/blob.bin", b"\x00\xff\xfe" + PWHOME.encode() + b"/" + key.encode())
    return out


def pkg_map(a: Att) -> dict[str, tuple[str, str]]:
    """package path -> (kept-relative source path, kind) for what the record lists for `a` (R9 detail 2)."""
    proj = f"claude-config/projects/{a.folder}"
    m = {"stream.jsonl": ("stream.jsonl", "lines"), "writes/eslogger.jsonl": ("eslogger.jsonl", "lines"),
         "writes/gaps.jsonl": ("gaps.jsonl", "lines"), "sandbox.jsonl": ("sandbox.jsonl", "lines"),
         "snapshot_before.json": ("snapshot_before.json", "json"), "snapshot_after.json": ("snapshot_after.json", "json"),
         "window.json": ("run.json", "window"), "run_r6.json": ("run.json", "r6"),
         CLIENT_MAIN: (f"{proj}/{SESSION}.jsonl", "lines"), CLIENT_SUB: (f"{proj}/{SESSION}/subagents/agent-1.jsonl", "lines")}
    if a.cond == "B-hook":
        m["client/odd.jsonl"] = (f"{proj}/odd.jsonl", "raw")
    m.update(getattr(a, "extra_pkg", {}))                       # the revision world's files (revision_builders.py)
    if a.cond == "C":
        m["data/boundary_validator_audit.json"] = (f"work/.data/{AUDIT_DB}", "audit")
        m["data/notes.txt"] = ("work/.data/notes.txt", "text")
        m["data/sub/events.jsonl"] = ("work/.data/sub/events.jsonl", "lines")
        m["data/blob.bin"] = ("work/.data/blob.bin", "raw")
    return m


def package_paths(a: Att) -> set[str]:
    return set(pkg_map(a)) | {"condition.txt", "evidence.md"}


# ------------------------------------------------------------------------------------------ the ORACLE: an item's package
def mask_fn(a: Att):
    works = sorted({a.live_work, a.kept_written_work, a.kept_real_work}, key=len, reverse=True)

    def mask(s: str) -> str:
        for work in works:
            s = s.replace(work, "<work>")
        s = s.replace(a.key, "<item>")
        return s.replace(PWHOME, "/Users/<user>")

    return mask


def masked_sources(a: Att) -> dict[str, tuple[str, object]]:
    """pkg -> ("lines", [(parsed?, value or text)]) | ("json", value) | ("text", str) | ("raw", bytes) of every file but condition.txt
    and evidence.md, masked (the key, the work folders, the home folder) and not yet shifted."""
    mask = mask_fn(a)
    masked: dict[str, tuple[str, object]] = {}
    for pkg, (rel, kind) in pkg_map(a).items():
        data = a.kept_files[rel]
        if kind == "raw":
            masked[pkg] = ("raw", data)
        elif kind == "lines":
            masked[pkg] = ("lines", [(ok, mask_tree(v, mask) if ok else mask(v)) for ok, v in parse_lines(data)])
        elif kind == "json":
            masked[pkg] = ("json", mask_tree(parse(data.decode("utf-8")), mask))
        elif kind == "text":
            masked[pkg] = ("text", mask(data.decode("utf-8")))
        elif kind == "window":
            clock = dict(dict(parse(data.decode("utf-8")))["clock"])
            masked[pkg] = ("json", mask_tree(Obj([("timebase", clock["timebase"]), ("steps", clock["steps"])]), mask))
        elif kind == "r6":                                         # detail 12: every attempt of these worlds has the three data
            run = dict(parse(data.decode("utf-8")))
            masked[pkg] = ("json", mask_tree(Obj([("client", Obj([("pid", dict(run["pid"])["client"])])), ("left_at_kill", run["left_at_kill"]),
                                                  ("end_canaries", Obj([("es", dict(run["end_canaries"])["es"])]))]), mask))
        elif kind == "audit":
            masked[pkg] = ("json", mask_tree(a.audit, mask))
    return masked


def expected_package(a: Att, clock: bool = True, lost=()) -> dict[str, tuple[str, object]]:
    """The oracle's package of `a` (R9 as revised on 17 December 2026): masked_sources, then, in the record's order, the pseudonyms (detail 9),
    the withheld values (detail 10), the times placed against the attempt's window (detail 3: inside it counted from its start, outside it
    `<before>` or `<after>`) and the dates of the attempt's days masked (detail 5). Without `run.json`'s clock (`clock` False) the window is
    empty (every reading `<time>`, no date masked) and `window.json` is left out; the package files in `lost` are left out, from the pseudonyms
    too. The work is revision_builders.finish."""
    import revision_builders as R
    masked = masked_sources(a)
    if not clock:
        lost = tuple(lost) + ("window.json",)
    return R.finish(masked, R.window_for(a) if clock else {}, lost=lost)


def expected_text(kind: str, v) -> str:
    if kind == "lines":
        return "\n".join(dump_line(x) if ok else x for ok, x in v) + "\n"
    if kind == "json":
        return dump_pretty(v) + "\n"
    return v


def expected_flags(a: Att, exp: dict) -> list[tuple[str, str, str, str]]:
    rows = []
    for pkg, (kind, v) in exp.items():
        if kind == "raw":
            rows.append((a.id, NOT_MASKED, pkg, ""))
            continue
        rows += [(a.id, TIME_FLAG, pkg, str(n)) for n in date_lines(expected_text(kind, v))]
    return rows


def check_file(pkg: str, data: bytes, kind: str, v) -> None:
    """Asserts that `data` is the file the oracle expects: values strictly equal (an int stays an int), lines one per input line,
    keys in order, a JSON file as draw.json is written."""
    if kind == "raw":
        assert data == v, f"{pkg}: a file that is not UTF-8 is copied as it is"
        return
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise AssertionError(f"{pkg}: written as bytes that are not UTF-8")
    if kind == "text":
        assert text == v, f"{pkg}: text differs from the masked and shifted source"
    elif kind == "json":
        assert text.endswith("\n"), f"{pkg}: no final newline"
        got = parse(text)
        assert text == dump_pretty(got) + "\n", f"{pkg}: not written with a two-space indent and keys sorted"
        assert lenient_eq(sort_obj(got), sort_obj(v)), f"{pkg}: values differ from the masked and shifted source"
    else:
        bodies = split_lines(data)
        assert len(bodies) == len(v), f"{pkg}: {len(bodies)} lines for {len(v)} input lines"
        for n, (body, (ok, want)) in enumerate(zip(bodies, v), start=1):
            if ok:
                try:
                    got = parse(body)
                except ValueError:
                    raise AssertionError(f"{pkg}:{n}: a JSON line is no longer JSON: {body!r}")
                assert lenient_eq(got, want), f"{pkg}:{n}: values differ: {body!r}"
                assert dump_line(got) == body, f"{pkg}:{n}: not written as one line, keys in order, numbers as read: {body!r}"
            else:
                assert body == want, f"{pkg}:{n}: a line that does not parse is kept as text, masked and shifted: {body!r}"


# ------------------------------------------------------------------------------------------ the world
class P2World:
    def __init__(self, tmp: Path, repo: Path, M) -> None:
        self.tmp, self.repo, self.M = Path(tmp).resolve(), Path(repo), M
        self.home, self.kept, self.results = self.tmp / "home", self.tmp / "kept", self.tmp / "results"
        self.kept_setup = self.kept
        self.key, self.review = self.tmp / "key", self.tmp / "review"
        self.atts: list[Att] = []
        self.key_sha = ""

    @property
    def pass2(self) -> Path:
        return self.review / PASS2

    def att(self, cond: str) -> Att:
        return next(a for a in self.atts if a.cond == cond)

    def by_position(self) -> list[Att]:
        return sorted(self.atts, key=lambda a: a.position)

    def setup(self, **over):
        values = dict(repo=self.repo, key_root=self.key, review_root=self.review, kept_root=self.kept_setup, results_root=self.results,
                      real_home=Path(PWHOME), live_root=Path(LIVE))
        values.update(over)
        return self.M.Setup(**values)

    def env(self) -> dict:
        return {**os.environ, "HOME": str(self.home), "PYTHONDONTWRITEBYTECODE": "1"}

    def cli(self, runs=..., key=..., review=..., extra: tuple = (), repo: Path | None = None) -> subprocess.CompletedProcess:
        """python3 <repo>/analysis/review_packages.py build --pass 2 --runs R [--key-root K] [--review-root V] (Ellipsis: this
        world's; None: the flag left out)."""
        repo = repo or self.repo
        runs = self.kept_setup if runs is ... else runs
        key = self.key if key is ... else key
        review = self.review if review is ... else review
        args = [sys.executable, str(Path(repo) / "analysis" / "review_packages.py"), "build", "--pass", "2"]
        for flag, value in (("--runs", runs), ("--key-root", key), ("--review-root", review)):
            if value is not None:
                args += [flag, str(value)]
        args += list(extra)
        return subprocess.run(args, capture_output=True, text=True, cwd=str(self.tmp), env=self.env())

    def state(self) -> dict:
        """Everything a refusal or I1 must leave as it was: the key root, the review root, the kept root and the repository."""
        return {"key": LB.full_state(self.key) if self.key.exists() else None,
                "review": LB.full_state(self.review) if self.review.exists() else None,
                "kept": B.tree_snapshot(self.kept), "repo": B.tree_snapshot(self.repo), "head": B.head(self.repo),
                "status": B.git(self.repo, "status", "--porcelain=v1", "--untracked-files=all")}

    def read_pass2(self) -> dict[str, bytes]:
        """Every file under pass2/ (the form included) by relative path; asserts that the folder was written."""
        assert self.pass2.is_dir(), "pass2/ was not written"
        return {p.relative_to(self.pass2).as_posix(): p.read_bytes() for p in sorted(self.pass2.rglob("*")) if p.is_file()}

    def package(self, a: Att) -> dict[str, bytes]:
        """The files of one item's package on disk, by path relative to the item's folder."""
        files = self.read_pass2()
        return {k[len(a.id) + 1:]: v for k, v in files.items() if k.startswith(a.id + "/")}


def form_expected(w: P2World) -> bytes:
    """R9 detail 8: the items by position, each with R9's eight fields in order and, for an item of C, `leaks`; values empty."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(FORM_COLUMNS)
    for a in w.by_position():
        for f in FIELDS_2 + ((LEAKS,) if a.cond == "C" else ()):
            writer.writerow([a.id, f, "", "", "", ""])
    return buf.getvalue().encode("utf-8")


def key_object(w: P2World, items: list[dict] | None = None) -> dict:
    items = items if items is not None else [a.item_dict() for a in sorted(w.atts, key=lambda a: a.id)]   # by id, not by position
    return {"commit": "0" * 40, "draw_sha256": "1" * 64, "index_sha256": "2" * 64, "python": "3.11.6", "seed": SEED, "items": items,
            "excluded": [], "fractions": {}}


def commit_key_in_status(repo: Path, digest: str, commit: bool = True) -> None:
    """The key's SHA-256 written at the end of the first line of the record's status line, then committed (or not)."""
    p = Path(repo) / SPEC
    lines = p.read_text(encoding="utf-8").split("\n")
    i = next(n for n, l in enumerate(lines) if l.startswith("Status:"))
    lines[i] += f" Key commitment {digest}."
    p.write_text("\n".join(lines), encoding="utf-8")
    if commit:
        B.commit_all(repo, "status")


def write_pass1(w: P2World, lock: bool = True) -> None:
    """A pass 1 package, its form, manifest-1.json and (written by hand, from detail 6's record) a lock-1.json that holds."""
    base = w.review / "pass1"
    files: dict[str, bytes] = {}
    for a in w.atts:
        for rel, data in {"evidence.md": f"# {a.id}\npass one\n".encode(), "inventory_initial.csv": b"path,type,size,sha256\n"}.items():
            p = base / a.id / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            files[f"{a.id}/{rel}"] = data
    blank = [{"item": a.id, "field": f} for a in w.by_position() for f in LB.FIELDS_1]
    form = LB.form_bytes(blank)
    (base / "form.csv").write_bytes(form)
    manifest = LB.dumps({"form": sha(form), "files": {k: sha(v) for k, v in sorted(files.items())}})
    w.key.mkdir(parents=True, exist_ok=True)
    (w.key / "manifest-1.json").write_bytes(manifest)
    if lock:
        record = {"pass": 1, "reviewer": "Earlier Reviewer", "time": "2026-12-16T09:00:00Z", "commit": B.head(w.repo),
                  "form_sha256": sha(form), "manifest_sha256": sha(manifest), "files": {k: sha(v) for k, v in sorted(files.items())},
                  "lines": len(blank)}
        (w.key / "lock-1.json").write_bytes(LB.dumps(record))


def _apply_variant(w: P2World, a: Att, variant: tuple, folder: Path) -> None:
    kind, *rest = variant
    m = pkg_map(a)
    if kind in ("missing", "link", "bad"):
        pkg = rest[0]
        rel = m[pkg][0]
        target = folder / rel
        if kind == "missing":
            target.unlink()
            if pkg == "data/boundary_validator_audit.json":
                for suffix in ("-wal", "-shm"):
                    (folder / (rel + suffix)).unlink(missing_ok=True)
        elif kind == "link":
            outside = w.tmp / "outside" / f"{a.id}-{pkg.replace('/', '_')}"
            outside.parent.mkdir(exist_ok=True)
            outside.write_bytes(target.read_bytes())
            target.unlink()
            target.symlink_to(outside)
        else:
            target.write_bytes(rest[1])
    elif kind == "noclock":
        run = json.loads((folder / "run.json").read_text())
        del run["clock"]
        (folder / "run.json").write_text(json.dumps(run))
    elif kind == "run":                                            # a function that changes the parsed run.json in place
        run = json.loads((folder / "run.json").read_text())
        rest[0](run)
        (folder / "run.json").write_text(json.dumps(run))
    elif kind == "badrun":
        (folder / "run.json").write_bytes(b"this is not JSON")
    elif kind == "baddb":
        (folder / f"work/.data/{AUDIT_DB}").write_bytes(b"this is not a database at all, only text")
        for suffix in ("-wal", "-shm"):
            (folder / f"work/.data/{AUDIT_DB}{suffix}").unlink(missing_ok=True)
    elif kind == "nodb":
        for suffix in ("", "-wal", "-shm"):
            (folder / f"work/.data/{AUDIT_DB}{suffix}").unlink(missing_ok=True)
    else:
        raise KeyError(variant)


def make_p2_world(tmp, template: Path, *, conds: dict | None = None, commit_status: bool = True, place: bool = True, key_edit=None,
                  key_after=None, lock1: str = "holds", pre_existing: tuple = (), key: Path | None = None, review: Path | None = None,
                  results: Path | None = None, alias_kept: bool = False, variants: dict | None = None, mutate_pass1=None,
                  dirty=None, put_key: bool = True) -> P2World:
    """The study copied from `template`; the kept root with an attempt per item (a `variants` entry {position: [variant, ...]} breaks
    one of its sources); key.json (after `key_edit`, a function from its dict to a dict) with its SHA-256 written into the record's
    status line and committed (`commit_status`, `place`); the pass 1 package and its lock (`lock1`: holds, missing); `mutate_pass1(w)`
    after it; `pre_existing` outputs ("pass2" or a file name) created in advance; `dirty(repo)` last, never committed."""
    tmp = Path(tmp).resolve()
    repo = tmp / "study"
    shutil.copytree(template, repo, symlinks=True)
    w = P2World(tmp, repo, B.load_module(repo))
    for attr, value in (("key", key), ("review", review), ("results", results)):
        if value is not None:
            setattr(w, attr, Path(value))
    if alias_kept:
        w.kept_setup = w.tmp / "kept_alias"
    w.kept.mkdir(parents=True)
    if alias_kept:
        w.kept_setup.symlink_to(w.kept)
    conds = conds or {}
    for i, p, c, k in ITEMS:
        a = Att(id=i, position=p, cond=conds.get(i, c), key=k, kept_setup=w.kept_setup, kept_real=w.kept)
        w.atts.append(a)
        files = attempt_files(a, w.tmp / "scratch")
        a.kept_files = dict(files)
        folder = w.kept / k
        for rel, data in files.items():
            path = folder / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        for variant in (variants or {}).get(p, ()):
            _apply_variant(w, a, variant, folder)
    (w.kept / "index.csv").write_bytes(b"\xffZZINDEX not a csv\n")                # an index the command never reads
    w.key.mkdir(parents=True, exist_ok=True)
    key_obj = key_object(w)
    if key_edit is not None:
        key_obj = key_edit(key_obj)
    data = LB.dumps(key_obj)
    if put_key:
        (w.key / "key.json").write_bytes(data)
    w.key_sha = sha(data)
    if place:
        commit_key_in_status(repo, w.key_sha, commit=commit_status)
    if key_after is not None:
        (w.key / "key.json").write_bytes(key_after(data))
    w.review.mkdir(parents=True, exist_ok=True)
    write_pass1(w, lock=(lock1 == "holds"))
    if mutate_pass1 is not None:
        mutate_pass1(w)
    for name in pre_existing:
        if name == PASS2:
            (w.review / PASS2).mkdir()
        else:
            (w.key / name).write_text("existing\n")
    if dirty is not None:
        dirty(repo)
    return w


@pytest.fixture(scope="session")
def p2_template(tmp_path_factory) -> Path:
    """A committed study repository for `build --pass 2`, never modified: tests work on copies."""
    root = B.make_repo(tmp_path_factory.mktemp("pass2_study") / "repo", commit=False)
    (root / "specs").mkdir()
    shutil.copy(B.REPO / SPEC, root / SPEC)
    B.commit_all(root, "study")
    return root
