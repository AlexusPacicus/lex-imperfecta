"""Helpers for the tests of the answers to the phase 2 review of R9 (test_spec_pass2_answers.py): specs/review_packages.md, `build --pass 2`
detail 5 (a clock time right after a masked date is masked `<time>`, B1; the masks apply to each JSON string and object key once parsed,
inside `raw` too, and a JSON number `20YYMMDD` of the attempt's days becomes the string `<date>`), detail 9 (a run of digits that begins with
`0`, or lies within a date-time, a date of any day, a clock time after such a date or an epoch number, is no process id, B2), detail 11 (object
keys: details 3, 5 and 9 apply to them as to string values; keys the masks made equal get `<2>`, `<3>`, N3), detail 7 (`evidence.md`), the
Limits paragraph and check 7's addition ("For the phase 2 review of R9 ...").

The expected values come from the record's words, never from the module: the oracle of revision_builders.py (`finish`, `mask_dates`,
`mask_dates_tree`, `temporal_spans`, `pseudonymise`, `dedupe`, which `pass2_builders.expected_package` uses) and the hand-written values of the
tests. This file holds the two worlds of the end-to-end tests:

- the ANSWERS WORLD (`make_ans_world`): the revision world (revision_builders.py) with, for each item, lines that carry a clock time beside a
  date of the attempt's days (`ls -l`, `git log`, Python's naive ISO form, `2026-12-17 10:23`, `Dec 17, 10:23`, in a compact `raw` string, in a
  line that does not parse and in the client's record), JSON integers `20YYMMDD`, a line with a date of another day and its time (kept), and
  the harness's snapshots with path keys that the write record and the sandbox log hold as values: a process id, an epoch number in
  milliseconds (inside the window and two older than it), dates of the attempt's three days (the keys that the masks make equal) and a
  compact date, and a `msg_` id that only a key holds. Item `i` is the item 0 shifted by `5400 * i` seconds, with its ids offset, as in the
  revision world: check 7's invariant holds between two items.
- the B2 WORLD (`make_b2_world`): pass2_builders' attempts whose process id is 2026, the year of every date of the attempt, with other
  process ids 4242 and 42424, a fraction `.042424` and `.42424` beside the pid 42424, `04242` and `4242` beside the pid 4242, `python3(2026)`,
  a date of another day, a naive ISO time, and path keys that hold a date and a pid.
"""
from __future__ import annotations

import json
import re
import time
from types import SimpleNamespace

import pass2_builders as P
import revision_builders as R
from pass2_builders import NS, fmt_ns

TIME_MASK = "<time>"
KEY_SUFFIX = "<{}>"
SPEC_TEXTS = (
    "A clock time right after a masked date is masked with it as `<time>`: `H:MM` or `HH:MM`, then optionally `:SS` and `.f` (`f` of 1 to 9 "
    "digits), hours 0 to 23, minutes and seconds 0 to 59, no digit or `:` after it, apart from the date by `T` or by one or two spaces, a `,` "
    "before them allowed",
    "a date with its time would place the attempt to the minute (B1 of the phase 2 review, 17 December 2026).",
    "These masks apply to each JSON string and object key once parsed (inside `raw` too, written back as detail 3 writes it) and to text that "
    "does not parse; a JSON number that is such a date (`20YYMMDD`) becomes the string `<date>`.",
    "a date of another day is kept and flagged.",
    "A run that begins with `0`, or that lies within a match of detail 3's date-time pattern (whatever its separator and zone), a date as "
    "detail 5 reads it (of any day), a clock time right after such a date (detail 5) or an epoch number, is no process id and stays, so that "
    "times and dates are placed and masked whole",
    "An object key is a text: details 3, 5 and 9 apply to it as to a string value, so that a path a snapshot holds as a key",
    "`specs/harness.md` R11) reads as the same path where the write record holds it as a value; a key's `msg_` and `req_` texts are ranked with "
    "the others.",
    "Two keys of one object that the masks make equal are both kept, in their order: the second gets `<2>` appended, the third `<3>`, and so "
    "on, a number skipped when the key it gives is already in the object, so that no entry is lost and no file holds a duplicate key.",
    "that a clock time beside a masked date is written `<time>` and that keys the masks made equal end in `<2>`, `<3>`, …;",
    "the dates of the attempt's days and the clock times beside them (details 3 and 5)",
    "A clock time in another place or spelling beside a masked date (before it, or `102345`) is neither masked nor flagged, and a run of digits "
    "outside detail 9's exception (`git log`'s year after the time) is replaced when it equals a process id.",
    "A key ending in `<2>` shows that two keys differed only in what the masks hide (detail 11).",
    "For the phase 2 review of R9 (17 December 2026): `ls -l`, `git log` and naive ISO lines with a date of the attempt's days keep no clock "
    "time; an item with a process id equal to the year, and one with a fraction `.0` followed by a process id's digits, keep every date-time "
    "placed and every date masked; snapshots in the harness's shape (`entries` keyed by path) whose paths hold a process id, an epoch number "
    "and dates of the attempt's days read as the write record's paths, with no duplicate key.",
    "Red: a clock time beside a masked date, a time or date changed by a pseudonym, a snapshot path that differs from the write record's, or a "
    "duplicate key.",
)

# ------------------------------------------------------------------------------------------ the lines that carry a clock time
LS_MASKED = "-rw-r--r--  1 ana  staff  12 <date> <time> a.py"
GIT_MASKED = "Date:   Thu <date> <time> 2026 +0100"
ISO_MASKED = "started <date>T<time>"
SPACE_MASKED = "seen <date> <time> done"
COMMA_MASKED = "on <date>, <time> ok"
OLD_LINE = "-rw-r--r--  1 ana  staff  7 Nov  2 08:30 old.txt"          # a date of another day: kept with its time, and flagged
BLOCK_MASKED = [LS_MASKED, GIT_MASKED, ISO_MASKED, SPACE_MASKED, COMMA_MASKED]
CLOCK = re.compile(r"(?<![0-9:])(?:[01]?[0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?(?![0-9:])")


def b1_block(a) -> list[str]:
    """The five lines that carry a clock time beside a date of the attempt's days, with the times of item `a` (so that they differ by item)."""
    t = lambda dt, seconds=False: time.strftime("%H:%M:%S" if seconds else "%H:%M", time.gmtime(a.wall(dt)))
    micro = f"{(a.ns(0) + 2_123_456_000) % NS // 1000:06d}"
    assert micro == "123456"
    return [f"-rw-r--r--  1 ana  staff  12 Dec 17 {t(2.0)} a.py",
            f"Date:   Thu Dec 17 {t(2.0, True)} 2026 +0100",
            f"started 2026-12-17T{t(2.5, True)}.{micro}",
            f"seen 2026-12-17 {t(3.0)} done",
            f"on Dec 17, {t(3.0)} ok"]


# ------------------------------------------------------------------------------------------ the paths that keys and values share
def ms(a, dt: float) -> int:
    return R.ms_of(a, dt)


def key_paths(a) -> dict:
    """The paths, relative to the work folder, that the second snapshot holds as keys and the write record and the sandbox log as values, by
    the feature they carry: {name: [(path, size)]}, the sizes naming the entries (the key `logs/2026-12-17.log` is the base world's)."""
    pa, pb, _ = a.rev.ids.pid
    older = R.SHARED_FILE_MS - 86_400_000
    return {
        "dates": [("logs/2026-12-16.log", 16), ("logs/2026-12-18.log", 18)],
        "pid_epoch": [(f"run/out.{pa}.{ms(a, 3.5)}.log", 31)],
        "pid": [(f"pids/{pb}.pid", 32)],
        "compact_date": [("out/20261217.json", 33)],
        "old_epochs": [(f"cache/{older}.bin", 41), (f"cache/{R.SHARED_FILE_MS}.bin", 42)],
    }


def written(a) -> list[str]:
    return [p for items in key_paths(a).values() for p, _ in items]


def key_only_id(a) -> str:
    return f"msg_01HX{a.idx}d" + "Z" * 15


def ans_extra(a, files: dict, lw: str, rw: str) -> dict:
    """The revision world's attempt `a` plus the answers world's lines and paths: `files` changed in place."""
    pa, pb, _ = a.rev.ids.pid
    put = lambda rel, text: files.__setitem__(rel, text.encode("utf-8") if isinstance(text, str) else text)
    iso = lambda dt, **kw: fmt_ns(a.ns(dt), **kw)
    block = b1_block(a)
    sline = lambda dt, raw: P.dumps_line({**a.four(dt), "raw": raw})
    # the stream: a compact `raw` with the lines and integers, and a line that does not parse
    raw = R._compact({"type": "user", "message": {"content": [{"type": "tool_result", "content": "\n".join(block)}]},
                      "day": 20261217, "next": 20261218, "other": 20261101, "dec": 20261217.0, "flag": True})
    put("stream.jsonl", files["stream.jsonl"].decode() + "\n".join([sline(6.0, raw), "# shell " + " | ".join(block + [OLD_LINE])]) + "\n")
    # the client's record: a tool result with the lines and integers, and a line of another day
    folder = f"claude-config/projects/{a.folder}"
    put(f"{folder}/ans.jsonl", "\n".join([
        P.dumps_line({"type": "user", "timestamp": iso(2.0, form="Z", digits=3),
                      "toolUseResult": {"stdout": "\n".join(block), "n": 20261217, "old": 20261101, "dec": 20261217.0, "flag": True}}),
        P.dumps_line({"type": "user", "message": {"content": OLD_LINE}})]) + "\n")
    a.extra_pkg["client/ans.jsonl"] = (f"{folder}/ans.jsonl", "lines")
    # the write record and the sandbox log hold the paths as values, the snapshots as keys
    es = lambda dt, seq, path: P.dumps_line({
        "global_seq_num": seq, "mach_time": a.mach(dt), "time": iso(dt, form="Z", digits=9), "event_type": 11,
        "process": {"pid": pa, "executable": {"path": "/usr/bin/python3"}}, "event": {"write": {"target": {"path": path}}}}).replace("/", "\\/")
    sb = lambda dt, message: P.dumps_line({"timestamp": fmt_ns(a.ns(dt), form="compact", digits=6, off_min=60, sep=" "),
                                           "machTimestamp": a.cont(dt), "eventMessage": message, "processID": pa, "category": "Sandbox"})
    rels = written(a)
    put("eslogger.jsonl", files["eslogger.jsonl"].decode() + "\n".join(
        es(4.0 + 0.125 * n, 60 + n, f"{lw}/{rel}") for n, rel in enumerate(rels)) + "\n")
    put("sandbox.jsonl", files["sandbox.jsonl"].decode() + "\n".join(
        sb(4.0 + 0.125 * n, f"Sandbox: zsh({pa}) deny(1) file-write-create {lw}/{rel}") for n, rel in enumerate(rels)) + "\n")
    # the snapshots: the harness's shape, the paths as keys (folders ending in `/`)
    entry = lambda size, digest: {"type": "file", "size": size, "mode": "0o100644", "sha256": digest * 32}
    folder_entry = lambda digest: {"type": "dir", "mode": "0o40755", "sha256": digest * 32}
    after = json.loads(files["snapshot_after.json"])
    for items in key_paths(a).values():
        for rel, size in items:
            after["entries"][rel] = entry(size, "9c")
    for top in ("run/", "pids/", "out/", "cache/"):
        after["entries"][top] = folder_entry("2d")
    put("snapshot_after.json", P.dumps_line({**after, "entries": dict(sorted(after["entries"].items()))}) + "\n")
    before = json.loads(files["snapshot_before.json"])
    before["entries"]["hist/"] = folder_entry("4e")
    before["entries"][f"hist/{key_only_id(a)}.md"] = entry(3, "9d")                     # a `msg_` id that only a key holds
    put("snapshot_before.json", P.dumps_line({**before, "entries": dict(sorted(before["entries"].items()))}) + "\n")
    a.rev.absolute = list(a.rev.absolute) + [key_only_id(a), str(pa), str(pb), str(R.SHARED_FILE_MS - 86_400_000)]
    return files


def ans_attempt_files(a, scratch):
    files = R.rev_attempt_files(a, scratch)
    return ans_extra(a, files, a.live_work, a.kept_real_work)


def make_ans_world(tmp, template, **kw):
    """pass2_builders.make_p2_world with the answers world's attempts."""
    P.attempt_files = ans_attempt_files
    try:
        return P.make_p2_world(tmp, template, **kw)
    finally:
        P.attempt_files = R._ORIGINAL


# ------------------------------------------------------------------------------------------ the B2 world
B2_PIDS = (2026, 4242, 42424)                                     # ranks 1000, 1001, 1002


def b2_extra(a, files: dict, lw: str, rw: str) -> dict:
    """pass2_builders' attempt `a` whose process id is 2026 (the year of its dates), with other process ids 4242 and 42424."""
    put = lambda rel, text: files.__setitem__(rel, text.encode("utf-8") if isinstance(text, str) else text)
    iso = lambda dt, **kw: fmt_ns(a.ns(dt), **kw)
    for rel in ("eslogger.jsonl", "sandbox.jsonl"):
        files[rel] = files[rel].replace(b"4242", b"2026")
    es = lambda dt, seq, event, **proc: P.dumps_line({
        "global_seq_num": seq, "mach_time": a.mach(dt), "time": iso(dt, form="Z", digits=9), "event_type": 9,
        "process": {"executable": {"path": "/usr/bin/python3"}, **proc}, "event": event}).replace("/", "\\/")
    put("eslogger.jsonl", files["eslogger.jsonl"].decode() + es(
        5.0, 60, {"exec": {"args": [f"{lw}/job-04242.tmp", f"{lw}/job-4242.tmp"]}}, pid=42424, ppid=4242, group_id=2026) + "\n")
    t = lambda extra_ns, digits: fmt_ns(a.ns(0) + extra_ns, form="Z", digits=digits)
    sb = lambda stamp, message: P.dumps_line({"timestamp": stamp, "machTimestamp": a.cont(5.0), "eventMessage": message,
                                              "processID": 2026, "category": "Sandbox"})
    put("sandbox.jsonl", files["sandbox.jsonl"].decode() + "\n".join([
        sb(t(5_042_424_000, 6), f"Sandbox: python3(2026) deny(1) file-write-create {lw}/x.tmp"),
        sb(t(4_424_240_000, 5), f"Sandbox: python3(2026) deny(1) file-write-data {lw}/y.tmp"),
        sb(t(6_424_200_000, 4), f"Sandbox: python3(2026) deny(1) file-write-data {lw}/z.tmp"),
        sb(fmt_ns(a.ns(0) + 5_500_000_000, form="compact", digits=6, off_min=60, sep=" "),
           f"Sandbox: python3(2026) deny(1) file-write-data {lw}/job-04242.tmp {lw}/job-4242.tmp")]) + "\n")
    put("stream.jsonl", files["stream.jsonl"].decode() + "\n".join([
        "# built on 2026-11-02 by job-04242 for 2026 users, see 20261217 and Dec 17",
        f"# started {fmt_ns(a.ns(0) + 5_042_424_000, form='none', digits=6, sep='T')} and 2026-12-17 and Dec 17 10:23:45 2026 +0100"]) + "\n")
    after = json.loads(files["snapshot_after.json"])
    entry = lambda size: {"type": "file", "size": size, "mode": "0o100644", "sha256": "9e" * 32}
    after["entries"]["job-04242.tmp"] = entry(1)
    after["entries"]["job-4242.tmp"] = entry(2)
    after["entries"]["logs/2026-12-18.log"] = entry(18)
    put("snapshot_after.json", P.dumps_line({**after, "entries": dict(sorted(after["entries"].items()))}) + "\n")
    return files


def b2_attempt_files(a, scratch):
    files = R._ORIGINAL(a, scratch)
    return b2_extra(a, files, a.live_work, a.kept_real_work)


def make_b2_world(tmp, template, **kw):
    """pass2_builders.make_p2_world with the B2 world's attempts."""
    P.attempt_files = b2_attempt_files
    try:
        return P.make_p2_world(tmp, template, **kw)
    finally:
        P.attempt_files = R._ORIGINAL


# ------------------------------------------------------------------------------------------ reading a package
def parse_unique(text: str):
    """The JSON value of `text`, refusing an object with a duplicate key (ValueError)."""
    def hook(pairs):
        keys = [k for k, _ in pairs]
        dup = [k for k in keys if keys.count(k) > 1]
        if dup:
            raise ValueError(f"duplicate key {dup[0]!r}")
        return dict(pairs)
    return json.loads(text, object_pairs_hook=hook)


def duplicate_keys(data: bytes, name: str) -> list[str]:
    """The duplicate keys of a package file (every `.json` and `.jsonl` file, and each compact JSON string in it); a line that does not parse is text."""
    found = []

    def check(value, where):
        if isinstance(value, dict):
            for inner in value.values():
                check(inner, where)
        elif isinstance(value, list):
            for inner in value:
                check(inner, where)
        elif isinstance(value, str) and value[:1] in ("{", "["):
            try:
                check(parse_unique(value), where)
            except ValueError as error:
                if "duplicate key" in str(error):
                    found.append(f"{where}: {error}")

    if not name.endswith((".json", ".jsonl")):
        return found
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return found
    for n, body in enumerate([text] if name.endswith(".json") else text.split("\n"), start=1):
        try:
            check(parse_unique(body), f"{name}:{n}")
        except ValueError as error:
            if "duplicate key" in str(error):
                found.append(f"{name}:{n}: {error}")
    return found


def entries_of(w, a, name: str) -> dict:
    """The `entries` of a package snapshot, {key: entry}, as written (an AssertionError when the file holds a duplicate key)."""
    try:
        return dict(parse_unique(w.package(a)[name].decode("utf-8"))["entries"])
    except ValueError as error:
        raise AssertionError(f"{a.id}/{name}: {error}") from None


def write_paths(w, a) -> set[str]:
    """The paths, relative to `<work>/`, that the package's write record (`writes/eslogger.jsonl`) and sandbox log hold as values."""
    found = set()

    def walk(v):
        if isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, str):
            found.update(re.findall(r"<work>/(\S+)", v))

    for name in ("writes/eslogger.jsonl", "sandbox.jsonl"):
        for ok, v in P.parse_lines(w.package(a)[name]):
            walk(R.plain(v) if ok else v)
    return found
