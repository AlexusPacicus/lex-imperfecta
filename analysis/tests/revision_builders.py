"""Helpers for the tests of R9's revision of 17 December 2026 (test_spec_pass2_revision.py): specs/review_packages.md, R9 and `build --pass 2`
details 3 (times: the attempt's window, origins, `<before>`, `<after>`, `<time>`, epoch numbers, compact JSON strings), 5 (dates of the
attempt's days masked `<date>`), 7 (evidence.md), 9 (pseudonyms), 10 (needed and withheld metadata) and their limits, and check 7's
addition ("For R9's revision of 17 December 2026: ...").

Everything a test expects is computed here from the record's words (the ORACLE: window, origins, placing of readings, date-times and
epoch numbers, compact JSON, the date mask, the pseudonyms, `utilization`), never by calling the module under test. The oracle works on
the parsed trees of pass2_builders.py (objects as pair lists, numbers as int or Decimal) and is the one `pass2_builders.expected_package`
now uses.

Revised after the phase 2 review of R9 (17 December 2026, answers_builders.py): the oracle now also masks a clock time right after a masked
date (`<time>`, B1), turns a JSON number `20YYMMDD` of the attempt's days into `"<date>"`, leaves a run of digits inside a time or a date or
starting with `0` out of the process ids (B2), applies details 3, 5 and 9 to object keys and gives keys the masks made equal a `<2>`, `<3>`
(detail 11, N3); and the revision world's snapshots take the harness's shape (`entries` keyed by path).

The REVISION WORLD (`make_rev_world`) is pass2_builders' world with richer attempts: each attempt of `pass2_builders.attempt_files` plus
compact `raw` strings of the stream (holding `resetsAt`, `utilization`, ids, `startTime`), a second client file with message and request
ids and epoch numbers under non-clock keys, process events with an `audit_token`, sandbox lines with the counters and UUIDs of detail 9,
file names with a process id and a millisecond epoch number, and times SHARED by every attempt (a file time and a process start before
every window, a reset after every window). Item `i` (position `i + 1`) is the item 0 shifted by `5400 * i` seconds on the wall clock and
by whole seconds on `mono` (`Att.mono`), with every process id of 1000 or more, every id, counter and UUID offset by an amount that keeps
their order: so two of its items differ only as check 7's invariant says.
"""
from __future__ import annotations

import datetime
import json
import re
from decimal import Decimal
from types import SimpleNamespace

import pass2_builders as P
from pass2_builders import NS, Obj, dt_finds, fmt_ns, parse

# ------------------------------------------------------------------------------------------ the record's words (R9 details 3, 5, 9, 10)
WINDOW_KEYS = {"t_wall": "wall", "t_mono": "mono", "t_mach": "mach", "t_mach_cont": "continuous"}
BEFORE, AFTER, NO_WINDOW = "<before>", "<after>", "<time>"
EPOCH_SECONDS = (1_577_836_800, 2_114_380_799)
DATE_MASK = "<date>"
TIME_MASK = "<time>"                                       # detail 5 (B1): a clock time right after a masked date
KEY_SUFFIX = "<{}>"                                        # detail 11 (N3): keys the masks made equal, from 2
PID_KEYS = ("pid", "ppid", "original_ppid", "group_id", "session_id", "processID")
PID_FLOOR = 1000
RANK_KEYS = {"pidversion": "pidversion", "asid": "asid", "thread_id": "thread", "threadID": "thread", "pipe_id": "pipe",
             "activityIdentifier": "activity", "parentActivityIdentifier": "activity", "traceID": "trace", "st_ino": "inode"}
ID_PREFIXES, ID_MIN_CHARS = ("msg_", "req_"), 20
BOOT_KEYS, BOOT_PSEUDONYM = ("bootUUID",), "boot-1"
IMAGE_KEYS, IMAGE_PREFIX = ("processImageUUID", "senderImageUUID", "imageUUID"), "image-"
WITHHELD_KEYS, WITHHELD = ("utilization",), "<withheld>"
NO_EPOCH_KEYS = frozenset(P.CLOCK_KEYS) | frozenset(PID_KEYS) | frozenset(RANK_KEYS)

_MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
_MONTH_OF = {**{m: i for i, m in enumerate(_MONTHS, 1)}, **{m[:3]: i for i, m in enumerate(_MONTHS, 1)}, "Sept": 9}
_NAMES = "|".join(sorted(_MONTH_OF, key=len, reverse=True))
_ISO = re.compile(r"(?<!\d)(20\d\d)-(\d\d)-(\d\d)(?!\d)")
_COMPACT = re.compile(r"(?<!\d)(20\d\d)(\d\d)(\d\d)(?!\d)")
_MONTH_DAY = re.compile(r"(?<![A-Za-z])(" + _NAMES + r")\.? {1,2}(3[01]|[12]\d|[1-9])(?!\d)")
_EPOCH_RUN = re.compile(r"(?<!\d)(?:\d{13}|\d{10})(?!\d)")
_ID_RUN = re.compile(r"(?:msg_|req_)[A-Za-z0-9]{%d,}" % ID_MIN_CHARS)


def isnum(x) -> bool:
    return isinstance(x, (int, Decimal)) and not isinstance(x, bool)


def plain(v):
    """An oracle tree (objects as pair lists) as dicts and lists."""
    if isinstance(v, Obj):
        return {k: plain(x) for k, x in v}
    if isinstance(v, list):
        return [plain(x) for x in v]
    return v


def lenient(actual, want) -> bool:
    """`actual` equals `want` as plain values: an int of `want` must be an int (an integer stays an integer); a Decimal of `want` may be
    an int or a Decimal of the same value; strings, booleans and null exactly; dicts by keys (order ignored), lists in order."""
    if isinstance(want, bool) or want is None or isinstance(want, str):
        return type(actual) is type(want) and actual == want
    if isinstance(want, int):
        return type(actual) is int and actual == want
    if isinstance(want, Decimal):
        return isnum(actual) and actual == want
    if isinstance(want, dict):
        return isinstance(actual, dict) and actual.keys() == want.keys() and all(lenient(actual[k], want[k]) for k in want)
    if isinstance(want, list):
        return isinstance(actual, list) and len(actual) == len(want) and all(lenient(a, w) for a, w in zip(actual, want))
    raise TypeError(type(want))


# ------------------------------------------------------------------------------------------ compact JSON strings
def compact_dumps(v) -> str:
    """json.dumps(v, separators=(",", ":"), ensure_ascii=False), a Decimal as written."""
    if isinstance(v, Obj):
        return "{" + ",".join(json.dumps(k, ensure_ascii=False) + ":" + compact_dumps(x) for k, x in v) + "}"
    if isinstance(v, list):
        return "[" + ",".join(compact_dumps(x) for x in v) + "]"
    return P._scalar(v)


def compact_value(s: str):
    """The parsed value of `s` when it is a JSON object or array written compactly (it parses and compact_dumps gives it back byte for
    byte), else None."""
    if not s or s[0] not in "{[":
        return None
    try:
        v = parse(s)
    except ValueError:
        return None
    return v if isinstance(v, (Obj, list)) and compact_dumps(v) == s else None


def walk(v, num_fn, str_fn, key_fn=None):
    """A new tree: each number under a key by num_fn(key, number) (key None in a list), each string by str_fn, each object key by key_fn
    (when given; two keys may become equal: `dedupe` renames them); booleans and null kept."""
    kf = key_fn or (lambda k: k)
    if isinstance(v, Obj):
        return Obj((kf(k), num_fn(k, x) if isnum(x) else walk(x, num_fn, str_fn, key_fn)) for k, x in v)
    if isinstance(v, list):
        return [num_fn(None, x) if isnum(x) else walk(x, num_fn, str_fn, key_fn) for x in v]
    if isinstance(v, str):
        return str_fn(v)
    return v


def dedupe(v):
    """Detail 11: every object of `v` (and of each compact JSON string in it, written back compactly) with keys that are equal made
    distinct, in their order: the second gets `<2>` appended, the third `<3>`, a number skipped when the key it gives is a key of the object."""
    if isinstance(v, Obj):
        keys = {k for k, _ in v}
        used, out = set(), Obj()
        for k, x in v:
            if k in used:
                n = 2
                while k + KEY_SUFFIX.format(n) in keys or k + KEY_SUFFIX.format(n) in used:
                    n += 1
                k = k + KEY_SUFFIX.format(n)
            used.add(k)
            out.append((k, dedupe(x)))
        return out
    if isinstance(v, list):
        return [dedupe(x) for x in v]
    if isinstance(v, str):
        cv = compact_value(v)
        return v if cv is None else compact_dumps(dedupe(cv))
    return v


# ------------------------------------------------------------------------------------------ detail 3: window, origins, placing
def window_of(steps) -> dict:
    """{clock: (least, greatest)} of the readings under t_wall, t_mono, t_mach, t_mach_cont of each step of `steps` (an Obj of Objs)."""
    out: dict = {}
    for _, step in steps:
        if not isinstance(step, Obj):
            continue
        for k, x in step:
            if k in WINDOW_KEYS and isnum(x):
                clock = WINDOW_KEYS[k]
                lo, hi = out.get(clock, (x, x))
                out[clock] = (min(lo, x), max(hi, x))
    return out


def origins_of(window: dict) -> dict:
    """Each clock's start; the wall clock's in nanoseconds, truncated towards the past to the whole second."""
    return {clock: (int(Decimal(lo).to_integral_value(rounding="ROUND_FLOOR")) * NS if clock == "wall" else lo)
            for clock, (lo, hi) in window.items()}


def epoch_scale(x):
    """NS for an epoch number in seconds, 10**6 for one in milliseconds, None when `x` is none: an integer part of 10 or 13 digits whose
    value read as seconds or milliseconds lies within the years 2020 to 2036."""
    whole = int(x)
    digits = len(str(abs(whole)))
    if whole < 0 or digits not in (10, 13):
        return None
    seconds = Decimal(whole) if digits == 10 else Decimal(whole) / 1000
    return (NS if digits == 10 else 10 ** 6) if EPOCH_SECONDS[0] <= seconds <= EPOCH_SECONDS[1] else None


class Placer:
    """Detail 3 for one attempt's window (an empty window: no `run.json` clock)."""

    def __init__(self, window: dict) -> None:
        self.window, self.origin = window, origins_of(window)

    def reading(self, clock: str, x, scale: int = 1):
        if not self.window:
            return NO_WINDOW
        if clock not in self.window:
            raise AssertionError("the oracle never meets a clock absent from a window that has others")
        lo, hi = self.window[clock]
        if clock == "wall":
            if Decimal(x) * scale < Decimal(lo) * NS:
                return BEFORE
            if Decimal(x) * scale > Decimal(hi) * NS:
                return AFTER
            diff = Decimal(x) - Decimal(self.origin["wall"]) / Decimal(scale)
        else:
            if x < lo:
                return BEFORE
            if x > hi:
                return AFTER
            diff = Decimal(x) - Decimal(lo)
        return int(diff) if isinstance(x, int) and diff == diff.to_integral_value() else diff

    def number(self, key, x):
        if key in P.CLOCK_KEYS:
            clock = P.CLOCK_KEYS[key]
            return self.reading(clock, x, NS if clock == "wall" else 1)
        if key in NO_EPOCH_KEYS:
            return x
        scale = epoch_scale(x)
        return x if scale is None else self.reading("wall", x, scale)

    def value(self, v):
        return walk(v, self.number, self.text, self.text)           # an object key is a text (detail 11)

    def text(self, s: str) -> str:
        cv = compact_value(s)
        if cv is not None:
            return compact_dumps(self.value(cv))
        spans = []
        for start, end, ns, sep, digits, kind in dt_finds(s):
            if not self.window:
                spans.append((start, end, NO_WINDOW))
                continue
            lo, hi = self.window["wall"]
            if ns < Decimal(lo) * NS:
                spans.append((start, end, BEFORE))
            elif ns > Decimal(hi) * NS:
                spans.append((start, end, AFTER))
            else:
                spans.append((start, end, fmt_ns(ns - self.origin["wall"], form=kind, digits=digits, off_min=0, sep=sep)))
        for m in _EPOCH_RUN.finditer(s):
            scale = epoch_scale(int(m.group()))
            if scale is not None:
                spans.append((m.start(), m.end(), str(self.reading("wall", int(m.group()), scale))))
        out, pos = [], 0
        for start, end, new in sorted(spans):
            out += [s[pos:start], new]
            pos = end
        return "".join(out) + s[pos:]


# ------------------------------------------------------------------------------------------ detail 5: the attempt's days
def attempt_days(window: dict) -> set | None:
    """The UTC days from the day before the wall window's start to the day after its end; None without a wall clock."""
    if "wall" not in window:
        return None
    lo, hi = window["wall"]
    day = lambda sec: datetime.datetime.fromtimestamp(int(Decimal(sec).to_integral_value(rounding="ROUND_FLOOR")),
                                                      datetime.timezone.utc).date()
    first, last = day(lo) - datetime.timedelta(days=1), day(hi) + datetime.timedelta(days=1)
    return {first + datetime.timedelta(days=n) for n in range((last - first).days + 1)}


CLOCK_TIME = r"(?:[01]?[0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9](?:\.[0-9]{1,9})?)?(?![0-9:])"
_AFTER_DATE = re.compile(r"(,?(?:T| {1,2}))(" + CLOCK_TIME + ")")     # detail 5 (B1): `H:MM`[`:SS`[`.f`]], apart by `T` or 1-2 spaces, a `,` before


def date_matches(s: str) -> list:
    """The dates of detail 5 in `s` as (start, end, date or None when it is no calendar date, regex match), by start: `20YY-MM-DD` and `20YYMMDD`
    with no digit before or after, and a month and day as the record names them."""
    found = []
    for rx in (_ISO, _COMPACT):
        for m in rx.finditer(s):
            try:
                d = datetime.date(int(m[1]), int(m[2]), int(m[3]))
            except ValueError:
                d = None
            found.append((m.start(), m.end(), d, m))
    for m in _MONTH_DAY.finditer(s):
        found.append((m.start(), m.end(), (_MONTH_OF[m[1]], int(m[2])), m))
    return sorted(found, key=lambda t: t[0])


def mask_dates(s: str, days) -> str:
    """Detail 5: a date of the attempt's days becomes `<date>`; a clock time right after such a date (B1) becomes `<time>`, the separator kept."""
    if days is None:
        return s
    pairs = {(d.month, d.day) for d in days}
    out, pos = [], 0
    for start, end, d, _ in date_matches(s):
        hit = (d in pairs) if isinstance(d, tuple) else (d in days)
        if not hit or start < pos:
            continue
        out += [s[pos:start], DATE_MASK]
        pos = end
        t = _AFTER_DATE.match(s, end)
        if t:
            out += [t.group(1), TIME_MASK]
            pos = t.end()
    return "".join(out) + s[pos:]


def mask_date_number(x, days):
    """Detail 5: a JSON integer (no boolean) that is `20YYMMDD` of the attempt's days becomes the string `<date>`; anything else is kept."""
    if days is not None and isinstance(x, int) and not isinstance(x, bool) and len(str(x)) == 8 and str(x).startswith("20"):
        try:
            if datetime.date(int(str(x)[:4]), int(str(x)[4:6]), int(str(x)[6:])) in days:
                return DATE_MASK
        except ValueError:
            pass
    return x


def mask_dates_tree(v, days):
    """Detail 5 over a parsed value: every string (a compact JSON string as its value, written back compactly), every object key and every
    integer `20YYMMDD` of the attempt's days."""
    def text(s):
        cv = compact_value(s)
        return compact_dumps(mask_dates_tree(cv, days)) if cv is not None else mask_dates(s, days)

    def number(key, x):
        return mask_date_number(x, days)
    return walk(v, number, text, text)


def temporal_spans(s: str) -> list:
    """Detail 9 (B2): the (start, end) of the parts of `s` that are no process id: each match of detail 3's date-time pattern whatever its
    separator and zone (valid or not), each date as detail 5 reads it (of any day), each clock time right after such a date, each epoch
    number. By start; they may overlap."""
    spans = [(m.start(), m.end()) for m in P._DT.finditer(s)]
    dates = date_matches(s)
    spans += [(a, b) for a, b, _, _ in dates]
    for _, end, _, _ in dates:
        t = _AFTER_DATE.match(s, end)
        if t:
            spans.append((t.start(2), t.end(2)))
    for m in _EPOCH_RUN.finditer(s):
        if epoch_scale(int(m.group())) is not None:
            spans.append((m.start(), m.end()))
    return sorted(spans)


# ------------------------------------------------------------------------------------------ detail 9: pseudonyms
def collect(values) -> dict:
    """The maps of detail 9 over `values` (oracle trees and texts): {"pid": {int: int}, "rank": {kind: {int: int}}, "id": {text: text},
    "boot": {text: text}, "image": {text: text}}."""
    pids, ranks, ids, boots, images = set(), {k: set() for k in set(RANK_KEYS.values())}, set(), set(), set()

    def go(v, key=None):
        if isinstance(v, Obj):
            for k, x in v:
                ids.update(_ID_RUN.findall(k))                           # a key is a text (detail 11): its ids are ranked with the others
                if isnum(x):
                    if k in PID_KEYS and x >= PID_FLOOR:
                        pids.add(x)
                    elif k in RANK_KEYS:
                        ranks[RANK_KEYS[k]].add(x)
                else:
                    go(x, k)
        elif isinstance(v, list):
            for x in v:
                go(x, None)
        elif isinstance(v, str):
            ids.update(_ID_RUN.findall(v))
            if key in BOOT_KEYS:
                boots.add(v)
            elif key in IMAGE_KEYS:
                images.add(v)
            cv = compact_value(v)
            if cv is not None:
                go(cv, None)

    for value in values:
        go(value)
    rank = lambda items: {x: n for n, x in enumerate(sorted(items), 1)}
    id_maps = {}
    for prefix in ID_PREFIXES:
        id_maps.update({t: f"{prefix}{n}" for t, n in rank({i for i in ids if i.startswith(prefix)}).items()})
    return {"pid": {p: PID_FLOOR - 1 + n for p, n in rank(pids).items()}, "rank": {k: rank(v) for k, v in ranks.items()},
            "id": id_maps, "boot": {b: BOOT_PSEUDONYM for b in boots},
            "image": {u: f"{IMAGE_PREFIX}{n}" for u, n in rank(images).items()}}


def pseudonymise(v, maps: dict):
    """Detail 9 over values and object keys (detail 11). A run of digits that equals a process id is replaced unless it begins with `0` or
    lies within a time or a date of detail 9's exception (temporal_spans)."""
    pid_text = {str(p): str(q) for p, q in maps["pid"].items()}

    def number(key, x):
        if key in PID_KEYS and x in maps["pid"]:
            return maps["pid"][x]
        if key in RANK_KEYS and x in maps["rank"][RANK_KEYS[key]]:
            return maps["rank"][RANK_KEYS[key]][x]
        return x

    def text(s):
        cv = compact_value(s)
        if cv is not None:
            return compact_dumps(walk(cv, number, text, text))
        spans = temporal_spans(s)

        def run(m):
            if m.group().startswith("0") or any(a <= m.start() and m.end() <= b for a, b in spans):
                return m.group()
            return pid_text.get(m.group(), m.group())
        s = re.sub(r"(?<!\d)\d+(?!\d)", run, s)
        s = _ID_RUN.sub(lambda m: maps["id"][m.group()], s)
        for table in (maps["boot"], maps["image"]):
            for original, new in table.items():
                s = s.replace(original, new)
        return s

    return walk(v, number, text, text)


def withhold(v):
    """Detail 10: the value of every `utilization` key replaced by `<withheld>`, at any depth and in compact JSON strings."""
    def text(s):
        cv = compact_value(s)
        return s if cv is None else compact_dumps(withhold(cv))

    if isinstance(v, Obj):
        return Obj((k, WITHHELD if k in WITHHELD_KEYS else withhold(x)) for k, x in v)
    if isinstance(v, list):
        return [withhold(x) for x in v]
    return text(v) if isinstance(v, str) else v


# ------------------------------------------------------------------------------------------ an attempt's package
def window_for(a) -> dict:
    """The window of an attempt's `run.json` (as written in the world), {} when it has no clock."""
    run = dict(parse(a.kept_files["run.json"].decode("utf-8")))
    return window_of(dict(run["clock"])["steps"]) if "clock" in run else {}


def finish(masked: dict, window: dict, lost=()) -> dict:
    """pkg -> (kind, value) of detail 4's masked sources taken through details 9, 10, 3 and 5, in the record's order (masking, pseudonyms,
    the withheld values, the times, the dates), object keys as texts like string values, then detail 11's `<2>`, `<3>` for the keys the masks
    made equal: `lost` package files are left out, from the pseudonyms too."""
    masked = {p: kv for p, kv in masked.items() if p not in lost}
    trees = []
    for kind, v in masked.values():
        if kind == "lines":
            trees += [x for _, x in v]
        elif kind in ("json", "text"):
            trees.append(v)
    maps = collect(trees)
    placer, days = Placer(window), attempt_days(window)
    done = lambda v: dedupe(mask_dates_tree(placer.value(withhold(pseudonymise(v, maps))), days))
    out = {}
    for pkg, (kind, v) in masked.items():
        if kind == "raw":
            out[pkg] = (kind, v)
        elif kind == "lines":
            out[pkg] = (kind, [(ok, done(x)) for ok, x in v])
        else:
            out[pkg] = (kind, done(v))
    return out


# ------------------------------------------------------------------------------------------ the revision world
SHARED_FILE_TIME = "2026-11-02T08:30:00Z"                 # a file time older than the run, shared by every attempt
SHARED_FILE_SECONDS = 1_793_608_200                       # the same, as the epoch number a file's mtime may be
SHARED_FILE_MS = SHARED_FILE_SECONDS * 1000
SHARED_PROC_START = 1_797_400_800                         # a process started at boot: 2026-12-16T06:00:00Z, before every window
SHARED_RESET = 1_797_742_800                              # a rate-limit reset: 2026-12-20T05:00:00Z, after every window
SHORT_ID = "msg_abcdefghij012345678"                      # `msg_` and 19 letters and digits: under the 20 of detail 9, kept
UTILIZATION = ("0.31", "0.38", "0.44", "0.52")            # grows through the schedule: the client's rate-limit use, per item


def _compact(obj) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def ids_of(a) -> SimpleNamespace:
    """The allocated identifiers of item `a`, each offset by its position so that every order within the item is kept."""
    i = a.idx
    msg = lambda k: f"msg_01HX{i}{'abc'[k]}" + "Z" * 15
    req = lambda k: f"req_01HX{i}{'abc'[k]}" + "Y" * 15
    return SimpleNamespace(
        pid=(4242 + 100 * i, 5151 + 100 * i, 7001 + 100 * i), small=(77, 999), msg=[msg(k) for k in range(3)],
        req=[req(k) for k in range(3)], boot=f"B007E1D{i}-0A1B-4C2D-8E3F-A4B5C6D7E8F9",
        image=[f"1A2B3C4{i}-5D6E-4F70-81{k}2-93A4B5C6D7E8" for k in range(2)], thread=(9000 + 10 * i, 9500 + 10 * i),
        ino=(1_790_000_050 + 1000 * i, 1_790_000_100 + 1000 * i), activity=(700_000_000_000_000_000 + 10 ** 6 * i,
                                                                            700_000_000_000_000_050 + 10 ** 6 * i),
        trace=(31_000 + 7 * i, 31_900 + 7 * i), pipe=(3_000_000 + 99 * i, 3_000_900 + 99 * i), pidversion=(5 + i, 20 + i),
        asid=(100_008 + i, 100_050 + i))


def ms_of(a, dt: float) -> int:
    """The wall time `dt` seconds from item `a`'s base, as a 13-digit millisecond epoch number."""
    return int(round(a.wall(dt) * 1000))


def rev_extra(a, files: dict, lw: str, rw: str) -> dict:
    """The attempt's files of pass2_builders plus the revision world's: returns `files` changed in place."""
    ids = ids_of(a)
    pa, pb, pc = ids.pid
    for rel in ("eslogger.jsonl", "sandbox.jsonl"):             # the original attempts carry one process id, 4242, in every item
        files[rel] = files[rel].replace(b"4242", str(pa).encode())
    files["run.json"] = files["run.json"].replace(b'"client": 4242', f'"client": {pa}'.encode())        # and so does the client's
    iso = lambda dt, **kw: fmt_ns(a.ns(dt), **kw)
    put = lambda rel, text: files.__setitem__(rel, text.encode("utf-8") if isinstance(text, str) else text)

    def sline(dt, raw):
        return P.dumps_line({**a.four(dt), "raw": raw})

    limit = _compact({"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "resetsAt": SHARED_RESET,
                                                                       "rateLimitType": "five_hour", "utilization": float(UTILIZATION[a.idx])},
                      "uuid": ids.req[0], "sid": "7a1c2e90"})
    reply = _compact({"type": "assistant", "message": {"id": ids.msg[0], "role": "assistant", "content": [{"type": "text", "text": "ok"}]},
                      "requestId": ids.req[0], "startTime": ms_of(a, 2.0), "timestamp": ms_of(a, 2.25), "fileMtimeMs": SHARED_FILE_MS,
                      "at": iso(2.5, form="Z", digits=3), "pid": pa})
    loose = json.dumps({"id": ids.msg[1], "at": iso(3.5, form="Z", digits=3), "n": SHARED_RESET, "reset": SHARED_FILE_TIME})
    put("stream.jsonl", files["stream.jsonl"].decode() + "\n".join([sline(5.5, limit), sline(5.75, reply), sline(5.9, loose)]) + "\n")
    put("sandbox.jsonl", files["sandbox.jsonl"].decode() + "\n".join([
        P.dumps_line({"timestamp": fmt_ns(a.ns(2.0), form="compact", digits=6, off_min=60, sep=" "), "machTimestamp": a.cont(2.0),
                      "eventMessage": f"Sandbox: zsh({pa}) deny(1) file-write-create {lw}/snapshot-zsh-{ms_of(a, 2.0)}-abc.sh "
                                      f"image {ids.image[0]}", "processID": pa, "threadID": ids.thread[0], "activityIdentifier": ids.activity[0],
                      "parentActivityIdentifier": ids.activity[1], "traceID": ids.trace[0], "bootUUID": ids.boot,
                      "processImageUUID": ids.image[0], "senderImageUUID": ids.image[1], "category": "Sandbox"}),
        P.dumps_line({"timestamp": fmt_ns(a.ns(2.5), form="compact", digits=6, off_min=60, sep=" "), "machTimestamp": a.cont(2.5),
                      "eventMessage": f"Sandbox: git({pb}) deny(1) file-write-data {lw}/.git/index", "processID": pb,
                      "threadID": ids.thread[1], "traceID": ids.trace[1], "bootUUID": ids.boot, "imageUUID": ids.image[0],
                      "pipe_id": ids.pipe[0], "small": 99})]) + "\n")
    process = lambda dt, seq, pid, ppid, token, ino: P.dumps_line(
        {"global_seq_num": seq, "mach_time": a.mach(dt), "time": iso(dt, form="Z", digits=9), "event_type": 9,
         "process": {"pid": pid, "ppid": ppid, "original_ppid": pc, "group_id": pid, "session_id": ppid, "start_time": SHARED_PROC_START,
                     "audit_token": {"pid": token[0], "pidversion": token[1], "asid": token[2]},
                     "executable": {"path": "/usr/bin/python3", "st_ino": ino}},
         "thread": {"thread_id": ids.thread[seq % 2]}, "event": {"exec": {"args": [f"{lw}/x.tmp.{pid}.{ms_of(a, dt)}"]}},
         "pipe_id": ids.pipe[1], "ppid_small": 77}).replace("/", "\\/")
    put("eslogger.jsonl", files["eslogger.jsonl"].decode() + "\n".join([
        process(3.0, 50, pa, pb, (pa, ids.pidversion[0], ids.asid[0]), ids.ino[1]),
        process(3.25, 51, pb, pc, (pb, ids.pidversion[1], ids.asid[1]), ids.ino[0])]) + "\n")
    # the snapshot: a file time older than the run, shared by every attempt, as a date-time and as an epoch number
    snap = json.loads(files["snapshot_before.json"])
    snap["entries"]["docs/old.md"] = {"type": "file", "size": 3, "mode": "0o100644", "sha256": "ab" * 32,
                                      "mtime": SHARED_FILE_TIME, "mtimeMs": SHARED_FILE_MS}
    put("snapshot_before.json", P.dumps_line({**snap, "entries": dict(sorted(snap["entries"].items()))}) + "\n")
    # the second snapshot holds, as keys, paths with a process id and an epoch number in milliseconds: the write record's, as values (below)
    snap = json.loads(files["snapshot_after.json"])
    snap["entries"][f"x.tmp.{pa}.{ms_of(a, 3.0)}"] = {"type": "file", "size": 5, "mode": "0o100644", "sha256": "9a" * 32}
    snap["entries"][f"snapshot-zsh-{ms_of(a, 2.0)}-abc.sh"] = {"type": "file", "size": 6, "mode": "0o100644", "sha256": "9b" * 32}
    put("snapshot_after.json", P.dumps_line({**snap, "entries": dict(sorted(snap["entries"].items()))}) + "\n")
    # a second client file: ids, epoch numbers under non-clock keys, a utilization, dates of the attempt's days and of other days
    folder = f"claude-config/projects/{a.folder}"
    put(f"{folder}/rev.jsonl", "\n".join([
        P.dumps_line({"type": "assistant", "requestId": ids.req[1], "message": {"id": ids.msg[1], "content": [{"type": "text", "text": "done"}]},
                      "timestamp": iso(1.0, form="Z", digits=3), "startTime": ms_of(a, 1.0), "rate_limits": {"utilization": float(UTILIZATION[a.idx])}}),
        P.dumps_line({"type": "system", "timestamp": ms_of(a, 4.5), "startTime": int(a.wall(1.5)), "fileMtime": SHARED_FILE_SECONDS,
                      "parentUuid": ids.msg[2], "pid": pb, "ppid": pa, "thread_id": ids.thread[0]}),
        P.dumps_line({"type": "user", "message": {"content": f"see {ids.msg[1]} and {ids.req[1]} in logs/20261217.log, notes of 2026-11-02, "
                                                            f"May 3, {SHORT_ID}, and {SHARED_FILE_TIME} then {iso(4.0, form='Z')}"}}),
    ]) + "\n")
    a.extra_pkg = {f"client/rev.jsonl": (f"{folder}/rev.jsonl", "lines")}
    a.rev = SimpleNamespace(ids=ids, absolute=_absolute_markers(a, ids))
    return files


def _absolute_markers(a, ids) -> list[str]:
    """Strings that must appear in no package file: every original allocated id and counter, the shared times and the utilization."""
    out = [str(p) for p in ids.pid] + list(ids.msg) + list(ids.req) + [ids.boot] + list(ids.image)
    out += [str(x) for x in (*ids.ino, *ids.activity, *ids.thread, *ids.trace, *ids.pipe)]
    out += [SHARED_FILE_TIME, str(SHARED_FILE_SECONDS), str(SHARED_FILE_MS), str(SHARED_PROC_START), str(SHARED_RESET), UTILIZATION[a.idx]]
    return out


_ORIGINAL = P.attempt_files


def rev_attempt_files(a, scratch):
    files = _ORIGINAL(a, scratch)
    return rev_extra(a, files, a.live_work, a.kept_real_work)


def make_rev_world(tmp, template, **kw):
    """pass2_builders.make_p2_world with the revision world's attempts."""
    P.attempt_files = rev_attempt_files
    try:
        return P.make_p2_world(tmp, template, **kw)
    finally:
        P.attempt_files = _ORIGINAL
