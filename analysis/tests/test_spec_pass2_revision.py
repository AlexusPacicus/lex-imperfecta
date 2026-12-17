"""Tests of R9's revision of 17 December 2026 (specs/review_packages.md, commit af53c6c): `build --pass 2` detail 3 (times: the attempt's window
from `run.json`'s `clock.steps`, origins, readings inside the window shifted, outside it `<before>` and `<after>`, `<time>` without the clock,
epoch numbers, compact JSON strings such as the stream's `raw`), detail 5 (the dates of the attempt's days masked `<date>` before the flags),
detail 7 (`evidence.md`), detail 9 (pseudonyms), detail 10 (needed and withheld metadata), their "Limits", and check 7's addition ("For R9's
revision of 17 December 2026: ..."). Test first, against the skeleton of commit 4c7b269 (contracts only: `attempt_window`, `window_origins`,
`compact_json`, `compact_dump`, `place_text`, `place`, `mask_attempt_dates`, `pseudonym_maps`, `pseudonymise`, `withhold`).

Unit tests of each new function (every expected value written by hand from the record's words) and end-to-end tests through `build_pass2` and
`main build --pass 2` on the revision world (revision_builders.py: pass2_builders' attempts plus compact `raw` strings, ids, counters, UUIDs,
epoch numbers under non-clock keys and times shared by every attempt, each item shifted by whole seconds and offset in its ids from the
first), whose expected packages are computed by the oracle of revision_builders.py, never by the module. The command line runs with HOME in a
temporary folder. Written by a blind subagent from the record and the skeleton."""
from __future__ import annotations

import calendar
import copy
import os
import re
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

import pass2_builders as P
import revision_builders as R
from packages_builders import M, template_repo  # noqa: F401  (fixtures)
from pass2_builders import p2_template  # noqa: F401  (fixture)
import packages_builders as B

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC") or REPO / "specs" / "review_packages.md")
NS = P.NS
S = P.BASE                                                # 2026-12-17T10:00:00Z, in seconds
START, END = Decimal(S) + Decimal("0.25"), S + 10         # the wall window of the unit tests: a quarter of a second after S, ten seconds after S
WIN = {"wall": (START, END), "mono": (Decimal("50.5"), Decimal("60.5")), "mach": (1000, 5000), "continuous": (200, 900)}
ORG = {"wall": S * NS, "mono": Decimal("50.5"), "mach": 1000, "continuous": 200}
WIN_INT = {"wall": (S, S + 9), "mono": (50, 60), "mach": (1000, 5000), "continuous": (200, 900)}
ORG_INT = {"wall": S * NS, "mono": 50, "mach": 1000, "continuous": 200}
BEFORE, AFTER, NOTIME = "<before>", "<after>", "<time>"
CONDS = [pytest.param(c, id=c) for c in ("A", "B-md", "B-hook", "C")]
POS = {c: p for _, p, c, _ in P.ITEMS}


def norm(text: str) -> str:
    return " ".join(text.split())


def out(path) -> bytes:
    """The bytes of an output the command must have written."""
    path = Path(path)
    assert path.is_file(), f"{path.name} was not written"
    return path.read_bytes()


def _csv(data: bytes):
    import csv
    import io
    reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def section(text: str, name: str = "Unavailable"):
    lines = text.split("\n")
    start = next((i for i, l in enumerate(lines) if l.lstrip().startswith("#") and name in l), None)
    if start is None:
        return None
    body = []
    for l in lines[start + 1:]:
        if l.lstrip().startswith("#"):
            break
        body.append(l)
    return "\n".join(body)


def check_package(w, a, files: dict, exp: dict) -> None:
    """The item's package: exactly the listed files (the revision world's included), condition.txt, and each file as the oracle expects it."""
    assert set(files) == P.package_paths(a), (sorted(set(files) ^ P.package_paths(a)))
    assert files["condition.txt"] == f"{a.cond}\n".encode()
    for pkg, (kind, v) in exp.items():
        P.check_file(pkg, files[pkg], kind, v)


def tuples(window: dict) -> dict:
    return {clock: tuple(v) for clock, v in window.items()}


# ============================================================================================== guards
SPEC_TEXTS = (
    "Times are counted from the attempt's own start, so that order and durations within the item are kept and nothing places the item in "
    "the schedule: a time inside the attempt's window is shifted, one outside it is replaced, a date of the attempt's days is masked, and "
    "identifiers allocated in order are replaced by pseudonyms consistent within the item; metadata the review does not need is withheld",
    "the author, 17 December 2026, after check 9 found that the item's least reading could be a time shared by every attempt",
    "A number under one of those keys, at any depth of a JSON value, is a reading of its clock.",
    "An epoch number is a run of 10 or 13 digits with no digit before or after it, as a JSON number's integer part or inside a text",
    "lies from 1,577,836,800 to 2,114,380,799 seconds (the years 2020 to 2036), under no key of the four clocks and none of detail 9: a "
    "reading of the wall clock.",
    "The window of a clock runs from the least to the greatest reading of `run.json`'s `clock.steps` (`t_wall`, `t_mono`, `t_mach`, "
    "`t_mach_cont`), ends included; its origin is its start, the wall clock's truncated towards the past to the whole second, so that no "
    "date-time and no epoch number is truncated.",
    "a date-time in its own form and precision, counted from `1970-01-01T00:00:00` UTC, its zone written `Z`, `+00:00` or `+0000` as its "
    "form has it; an epoch number in its own unit, written as an integer with no padding, what follows it (a fraction) kept.",
    "A reading outside its window becomes the text `<before>` or `<after>` (a JSON number becomes that string)",
    "Without `run.json`'s clock every reading becomes `<time>` (`window.json` is then unavailable, detail 6).",
    "`window.json`'s first step is 0 on `mono`, `mach` and `continuous` and less than one second on the wall clock.",
    "A JSON string that is a JSON object or array written compactly (it parses, numbers as read, and `json.dumps` with separators `,` and "
    "`:` and `ensure_ascii=False`, numbers as read, gives it back byte for byte: the stream's `raw`) is read as that value: details 3, 5, 9 "
    "and 10 apply inside it, and it is written back the same way.",
    "Before the flags, a date of the attempt's days is masked as `<date>`: `20YY-MM-DD` or `20YYMMDD` with no digit before or after, or "
    "the month and day form above, whose year (when written), month and day are those of a UTC day from the day before the wall window's "
    "start to the day after its end, a date-time aside (it is shifted).",
    "a date of another day is kept and flagged.",
    "that the four clocks are counted from the attempt's start (`window.json`'s first step 0, less than one second on the wall clock; "
    "order and durations kept), that a time outside the attempt is written `<before>` or `<after>` and a date of its days `<date>`, that "
    "identifiers allocated in order are pseudonyms (ranks within the item) and that the rate-limit use is withheld and that "
    "`window.json`'s timebase converts `mach` and `continuous` ticks to seconds;",
    "Kinds, by key at any depth (inside `raw` too): process ids (`pid`, `ppid`, `original_ppid`, `group_id`, `session_id`, `processID`) of "
    "1000 or more, written 999 plus the rank, so that none equals a process id under 1000, which stays; `pidversion`; `asid`; `thread_id` "
    "and `threadID`; `pipe_id`; `activityIdentifier` and `parentActivityIdentifier`; `traceID`; `st_ino`; each written as its rank.",
    "A process id of 1000 or more is also replaced in every text, as a run of digits with no digit before or after it.",
    "Texts `msg_` or `req_` followed by 20 or more letters and digits are replaced, wherever they occur, by the prefix and their rank among "
    "the item's texts of that prefix in ascending order (the client writes them in time order).",
    "The values of `bootUUID` become `boot-1`, and those of `processImageUUID`, `senderImageUUID` and `imageUUID`, one kind, `image-` and "
    "their rank, wherever they occur. Pseudonyms are taken after masking and before the times.",
    "Withheld: the value of every `utilization` key (the client's rate-limit use, which grows through the schedule) becomes `<withheld>`",
    "A time outside the window loses its value, so a file's age before the attempt is not given",
    "For R9's revision of 17 December 2026: two attempts that differ only by a shift of every absolute time by a whole number of seconds, a "
    "file time and a process start shared before both, a reset after both, and an offset of every allocated id (process ids among those of "
    "1000 or more) give the same package files but `condition.txt`; epoch numbers in client keys, in `raw` and in file names shifted; a "
    "date of the attempt's day masked; pseudonyms consistent across files; `utilization` withheld; an item without `run.json`'s clock "
    "written with `<time>`.",
    "Red: a package that keeps a shared time, an absolute time or an allocated id.",
)


def test_rv_guard_the_record_holds_the_sentences_the_tests_rely_on():
    text = norm(SPEC.read_text(encoding="utf-8"))
    missing = [t for t in SPEC_TEXTS if norm(t) not in text]
    assert not missing, f"the record lacks {len(missing)} text(s): {missing[0]!r}"


def test_rv_guard_the_skeletons_constants_are_the_records_values(M):
    assert dict(M.WINDOW_KEYS) == R.WINDOW_KEYS
    assert (M.BEFORE, M.AFTER, M.NO_WINDOW) == (BEFORE, AFTER, NOTIME)
    assert tuple(M.EPOCH_SECONDS) == (1_577_836_800, 2_114_380_799) == R.EPOCH_SECONDS
    assert M.DATE_MASK == "<date>"
    assert tuple(M.PID_KEYS) == R.PID_KEYS and M.PID_FLOOR == 1000
    assert set(M.RANK_KINDS) == set(R.RANK_KEYS)
    groups = lambda table: sorted(sorted(k for k in table if table[k] == kind) for kind in set(table.values()))
    assert groups(M.RANK_KINDS) == groups(R.RANK_KEYS) == sorted([["asid"], ["pidversion"], ["pipe_id"], ["st_ino"], ["traceID"],
                                                                 ["activityIdentifier", "parentActivityIdentifier"],
                                                                 ["threadID", "thread_id"]])
    assert tuple(M.ID_PREFIXES) == ("msg_", "req_") and M.ID_MIN_CHARS == 20
    assert tuple(M.BOOT_KEYS) == ("bootUUID",) and M.BOOT_PSEUDONYM == "boot-1"
    assert tuple(M.IMAGE_KEYS) == R.IMAGE_KEYS and M.IMAGE_PREFIX == "image-"
    assert tuple(M.WITHHELD_KEYS) == ("utilization",) and M.WITHHELD == "<withheld>"
    assert R.WITHHELD == "<withheld>" and R.DATE_MASK == "<date>" and R.PID_FLOOR == 1000
    for name in ("attempt_window", "window_origins", "compact_json", "compact_dump", "place_text", "place", "mask_attempt_dates",
                 "pseudonym_maps", "pseudonymise", "withhold"):
        assert callable(getattr(M, name)), name


# ============================================================================================== attempt_window
STEPS = {"a": {"t_wall": Decimal("1797501601.5"), "t_mono": Decimal("50.25"), "t_mach": 3000, "t_mach_cont": 500},
         "b": {"t_wall": 1797501600, "t_mono": Decimal("52.75"), "t_mach": 1000, "t_mach_cont": 900},
         "c": {"t_wall": Decimal("1797501609.25"), "t_mono": Decimal("49.5"), "t_mach": 2000, "t_mach_cont": 100}}


def test_rv_attempt_window_is_the_least_and_the_greatest_reading_of_each_clock(M):
    got = M.attempt_window(STEPS)
    assert tuples(got) == {"wall": (1797501600, Decimal("1797501609.25")), "mono": (Decimal("49.5"), Decimal("52.75")),
                           "mach": (1000, 3000), "continuous": (100, 900)}
    assert type(got["wall"][0]) is int and type(got["mach"][0]) is int and type(got["mach"][1]) is int
    assert isinstance(got["mono"][0], Decimal) and isinstance(got["wall"][1], Decimal)


def test_rv_attempt_window_does_not_depend_on_the_order_of_the_steps(M):
    assert tuples(M.attempt_window(dict(reversed(list(STEPS.items()))))) == tuples(M.attempt_window(STEPS)) != {}


def test_rv_attempt_window_one_step_gives_a_window_of_one_reading(M):
    got = M.attempt_window({"only": {"t_wall": 1797501600, "t_mono": Decimal("7.5"), "t_mach": 5, "t_mach_cont": 6}})
    assert tuples(got) == {"wall": (1797501600, 1797501600), "mono": (Decimal("7.5"), Decimal("7.5")), "mach": (5, 5), "continuous": (6, 6)}


def test_rv_attempt_window_a_clock_with_no_reading_is_absent(M):
    got = M.attempt_window({"a": {"t_mono": Decimal("1.5"), "t_mach": 7}, "b": {"t_mono": Decimal("3.5"), "t_wall": 1797501600}})
    assert tuples(got) == {"wall": (1797501600, 1797501600), "mono": (Decimal("1.5"), Decimal("3.5")), "mach": (7, 7)}


def test_rv_attempt_window_skips_what_is_no_reading_a_step_that_is_no_object_a_boolean_a_text(M):
    steps = {"s": "not an object", "t": [1, 2], "u": {"t_mono": True, "t_mach": "5", "t_wall": 1797501600, "t_mach_cont": None},
             "v": {"mach_time": 5, "before_mach_time": 6, "machTimestamp": 7, "t_mono": Decimal("2.5")}}
    assert tuples(M.attempt_window(steps)) == {"wall": (1797501600, 1797501600), "mono": (Decimal("2.5"), Decimal("2.5"))}


def test_rv_attempt_window_without_a_reading_is_empty_and_the_input_is_left_alone(M):
    assert M.attempt_window({}) == {}
    assert M.attempt_window({"a": {"other": 1}, "b": {}}) == {}
    kept = copy.deepcopy(STEPS)
    assert tuples(M.attempt_window(STEPS)) != {} and STEPS == kept


# ============================================================================================== window_origins
def test_rv_window_origins_each_clocks_start_and_the_wall_clocks_whole_second_in_nanoseconds(M):
    window = {"wall": (Decimal("1797501600.75"), Decimal("1797501609")), "mono": (Decimal("49.5"), Decimal("52")),
              "mach": (1000, 3000), "continuous": (100, 900)}
    got = M.window_origins(window)
    assert got == {"wall": 1797501600 * NS, "mono": Decimal("49.5"), "mach": 1000, "continuous": 100}
    assert type(got["wall"]) is int and type(got["mach"]) is int and type(got["continuous"]) is int


@pytest.mark.parametrize("start,want", [
    pytest.param(Decimal("1797501600.999999999"), 1797501600 * NS, id="a nanosecond short of the next second"),
    pytest.param(Decimal("1797501600.000000001"), 1797501600 * NS, id="a nanosecond past the second"),
    pytest.param(1797501600, 1797501600 * NS, id="a whole second as an int"),
    pytest.param(Decimal("1797501600.0"), 1797501600 * NS, id="a whole second as a Decimal"),
    pytest.param(Decimal("1797501599.5"), 1797501599 * NS, id="towards the past, not the nearest"),
])
def test_rv_window_origins_the_wall_origin_is_truncated_towards_the_past(M, start, want):
    got = M.window_origins({"wall": (start, start + 5)})
    assert got == {"wall": want} and type(got["wall"]) is int


def test_rv_window_origins_a_clock_absent_from_the_window_is_absent_and_an_empty_window_is_empty(M):
    assert M.window_origins({"mono": (Decimal("2.5"), Decimal("3.5")), "mach": (7, 9)}) == {"mono": Decimal("2.5"), "mach": 7}
    assert M.window_origins({}) == {}


# ============================================================================================== compact_dump, compact_json
def test_rv_compact_dump_separators_ensure_ascii_false_and_numbers_as_written(M):
    value = {"a": [1, Decimal("1.50"), "é", None, True, False], "b": {}, "c": [], "d": {"k": "q\"\\\n", "p": "a/b"}}
    assert M.compact_dump(value) == '{"a":[1,1.50,"é",null,true,false],"b":{},"c":[],"d":{"k":"q\\"\\\\\\n","p":"a/b"}}'
    assert M.compact_dump([{"x": Decimal("0.10")}, 3]) == '[{"x":0.10},3]'


def test_rv_compact_json_reads_a_compact_object_or_array(M):
    got = M.compact_json('{"a":1,"b":[1.50,"é",null,true],"c":{"d":{}}}')
    assert got is not None and R.lenient(got, {"a": 1, "b": [Decimal("1.50"), "é", None, True], "c": {"d": {}}})
    assert isinstance(got["b"][0], Decimal) and type(got["a"]) is int and list(got) == ["a", "b", "c"]
    arr = M.compact_json('[{"x":1},"y"]')
    assert arr is not None and R.lenient(arr, [{"x": 1}, "y"])
    assert M.compact_json("{}") is not None and M.compact_json("[]") is not None


@pytest.mark.parametrize("text", [
    pytest.param('{"a": 1}', id="a space after the colon"),
    pytest.param('{"a":1, "b":2}', id="a space after the comma"),
    pytest.param(' {"a":1}', id="a space before"),
    pytest.param('{"a":1}\n', id="a final newline"),
    pytest.param('{\n"a":1}', id="a newline inside"),
    pytest.param('{"a":"\\u00e9"}', id="an escape ensure_ascii=False would not write"),
    pytest.param('{"a":"\\/"}', id="an escaped slash"),
    pytest.param('{"a":1.0e3}', id="a number written another way"),
    pytest.param('{"a":NaN}', id="NaN"),
    pytest.param('{"a":Infinity}', id="Infinity"),
    pytest.param('"a string"', id="a string"),
    pytest.param("5", id="a number"),
    pytest.param("true", id="a literal"),
    pytest.param("not json", id="text"),
    pytest.param('{"a":1', id="truncated"),
    pytest.param("", id="empty"),
])
def test_rv_compact_json_is_none_for_what_is_not_a_compact_object_or_array(M, text):
    assert M.compact_json('{"ok":1}') is not None          # the control: the function is not simply returning None
    assert M.compact_json(text) is None


def test_rv_compact_json_round_trips_with_compact_dump(M):
    text = '{"type":"rate_limit_event","rate_limit_info":{"resetsAt":1797742800,"utilization":0.31,"list":[1,2.50,"x"]}}'
    value = M.compact_json(text)
    assert value is not None and M.compact_dump(value) == text


# ============================================================================================== place_text
INSIDE = [
    ("2026-12-17T10:00:03Z", "1970-01-01T00:00:03Z"),
    ("2026-12-17T10:00:03.5Z", "1970-01-01T00:00:03.5Z"),
    ("2026-12-17T11:00:04.25+01:00", "1970-01-01T00:00:04.25+00:00"),
    ("2026-12-17T05:00:08-05:00", "1970-01-01T00:00:08+00:00"),
    ("2026-12-17 10:00:05.123456789", "1970-01-01 00:00:05.123456789"),
    ("2026-12-17 11:00:06.5+0100", "1970-01-01 00:00:06.5+0000"),
    ("2026-12-17 10:00:07", "1970-01-01 00:00:07"),
    ("2026-12-17 10:00:09.000250+0000", "1970-01-01 00:00:09.000250+0000"),
    ("2026-12-17T10:00:00.25Z", "1970-01-01T00:00:00.25Z"),                  # the start of the window: included
    ("2026-12-17T10:00:10Z", "1970-01-01T00:00:10Z"),                        # the end: included
    ("2026-12-17 10:00:10.000000000", "1970-01-01 00:00:10.000000000"),
]
OUTSIDE = [
    ("2026-12-17T10:00:00Z", BEFORE), ("2026-12-17T10:00:00.249999999Z", BEFORE), ("2026-12-17T09:59:59.9Z", BEFORE),
    ("2026-12-17T10:00:10.000000001Z", AFTER), ("2026-12-17T10:00:11Z", AFTER), ("2026-12-17T10:00:03-05:00", AFTER),
    ("2026-11-02T08:30:00Z", BEFORE), ("2027-01-01 00:00:00", AFTER), ("2026-12-17 11:00:00.2+0100", BEFORE),
]


@pytest.mark.parametrize("text,want", [pytest.param(a, b, id=a) for a, b in INSIDE])
def test_rv_place_text_a_date_time_inside_the_window_is_counted_from_the_origin_in_its_own_form_and_precision(M, text, want):
    assert M.place_text(f"at {text} done", ORG, WIN) == f"at {want} done"


@pytest.mark.parametrize("text,want", [pytest.param(a, b, id=a) for a, b in OUTSIDE])
def test_rv_place_text_a_date_time_outside_the_window_is_before_or_after(M, text, want):
    assert M.place_text(f"at {text} done", ORG, WIN) == f"at {want} done"


def test_rv_place_text_mixed_precisions_none_is_truncated_and_order_is_kept(M):
    text = "a 2026-12-17T10:00:01Z b 2026-12-17T10:00:02.5Z c 2026-12-17 10:00:03.123 d 2026-12-17 10:00:03.1239+0000 e 2026-12-17T10:00:04Z"
    want = "a 1970-01-01T00:00:01Z b 1970-01-01T00:00:02.5Z c 1970-01-01 00:00:03.123 d 1970-01-01 00:00:03.1239+0000 e 1970-01-01T00:00:04Z"
    assert M.place_text(text, ORG, WIN) == want


def test_rv_place_text_a_date_time_is_a_substring_whatever_the_characters_beside_it(M):
    assert M.place_text("x2026-12-17T10:00:03Zy", ORG, WIN) == "x1970-01-01T00:00:03Zy"
    assert M.place_text("[2026-12-17 11:00:03.5+0100],2026-12-17T10:00:04Z", ORG, WIN) == "[1970-01-01 00:00:03.5+0000],1970-01-01T00:00:04Z"


@pytest.mark.parametrize("text", ["2026-13-17T10:00:00Z", "2026-12-17T24:00:00Z", "2026-02-30 10:00:00", "2026-12-17T10:00:03",
                                  "2026-12-17 10:00:03Z", "2026-12-17", "10:00:03Z", "17/12/2026 10:00:03"])
def test_rv_place_text_what_is_no_date_time_is_left_alone(M, text):
    assert M.place_text(f"x {text} y 2026-12-17T10:00:04Z", ORG, WIN) == f"x {text} y 1970-01-01T00:00:04Z"


def test_rv_place_text_without_any_date_time_or_epoch_number_is_unchanged(M):
    for text in ("", "plain text 12 and 3.5", "path/to/file.py:12", "id 4242 and 99999"):
        assert M.place_text(text, ORG, WIN) == text
    assert M.place_text("2026-12-17T10:00:03Z", ORG, WIN) == "1970-01-01T00:00:03Z"       # the control


EPOCH_INSIDE = [
    (f"started {S + 3}", "started 3"),
    (f"started {S + 3}.250", "started 3.250"),
    (f"started {S + 7} and {S + 8}", "started 7 and 8"),
    (f"x.tmp.4242.{S * 1000 + 1234}", "x.tmp.4242.1234"),
    (f"snapshot-zsh-{S * 1000 + 5678}-abc.sh", "snapshot-zsh-5678-abc.sh"),
    (f"{S * 1000 + 3000}.5", "3000.5"),
    (f"t{S + 3}z", "t3z"),
    (f"({S + 3})", "(3)"),
    (f"{S * 1000 + 250}", "250"),                       # the start of the window in milliseconds: included
    (f"{S * 1000 + 10000}", "10000"),                   # the end
    (f"{S + 10}", "10"),
    (f"a {S + 1} b {S * 1000 + 2000} c 2026-12-17T10:00:04Z", "a 1 b 2000 c 1970-01-01T00:00:04Z"),
]
EPOCH_OUTSIDE = [
    (f"x {S}", f"x {BEFORE}"), (f"x {S * 1000 + 249}", f"x {BEFORE}"), (f"x {S + 11}", f"x {AFTER}"),
    (f"x {S * 1000 + 10001}", f"x {AFTER}"), (f"x {S + 1600}.5", f"x {AFTER}.5"), (f"x 1793608200", f"x {BEFORE}"),
    (f"x 1793608200000", f"x {BEFORE}"),
    ("limit 1577836800", f"limit {BEFORE}"), ("limit 2114380799", f"limit {AFTER}"),
    ("limit 1577836800000", f"limit {BEFORE}"), ("limit 2114380799000", f"limit {AFTER}"),
]
EPOCH_UNCHANGED = [
    "limit 1577836799", "limit 2114380800", "limit 1577836799999", "limit 2114380800000",       # one past each limit of the years 2020 to 2036
    f"nine {str(S + 3)[:9]}", f"eleven {S + 3}1", f"twelve {S + 3}12", f"fourteen {S + 3}1234", f"eleven {S * 10 + 3}",
    f"twelve {S * 100 + 3}", f"fourteen {S * 10000 + 3}", f"digit before 9{S + 3}", f"digit after {S + 3}7",
    f"thirteen digits not a time {S * 1000 + 3000}9", "far 9999999999 and 9999999999999",
]


@pytest.mark.parametrize("text,want", [pytest.param(a, b, id=a[:40]) for a, b in EPOCH_INSIDE])
def test_rv_place_text_an_epoch_number_inside_the_window_is_counted_in_its_own_unit_with_no_padding(M, text, want):
    assert M.place_text(text, ORG, WIN) == want


@pytest.mark.parametrize("text,want", [pytest.param(a, b, id=a[:40]) for a, b in EPOCH_OUTSIDE])
def test_rv_place_text_an_epoch_number_outside_the_window_is_before_or_after_and_what_follows_it_is_kept(M, text, want):
    assert M.place_text(text, ORG, WIN) == want


@pytest.mark.parametrize("text", [pytest.param(t, id=t[:40]) for t in EPOCH_UNCHANGED])
def test_rv_place_text_a_number_that_is_no_epoch_number_is_unchanged(M, text):
    assert M.place_text(text, ORG, WIN) == text
    assert M.place_text(f"{text} and {S + 3}", ORG, WIN) == f"{text} and 3"           # the control: a real one beside it is placed


def test_rv_place_text_with_no_window_every_date_time_and_epoch_number_is_time(M):
    text = f"at 2026-12-17T10:00:03Z and {S + 3} and {S * 1000 + 5} and {S + 3}.5 and 2026-12-17 10:00:04.5+0100"
    assert M.place_text(text, {}, {}) == f"at {NOTIME} and {NOTIME} and {NOTIME} and {NOTIME}.5 and {NOTIME}"
    assert M.place_text("limit 1577836799 and 2114380800000 and 12345", {}, {}) == "limit 1577836799 and 2114380800000 and 12345"
    assert M.place_text("no times here", {}, {}) == "no times here"


def test_rv_place_text_a_clock_absent_from_the_window_loses_its_value(M):
    window, origins = {"mono": (Decimal("50.5"), Decimal("60.5"))}, {"mono": Decimal("50.5")}
    got = M.place_text(f"at 2026-12-17T10:00:03Z and {S + 3}", origins, window)
    assert "2026" not in got and str(S + 3) not in got and got != "at 3 and 3"
    assert re.fullmatch(r"at (<before>|<after>|<time>) and (<before>|<after>|<time>)", got), got


def test_rv_place_text_a_compact_json_string_is_placed_as_its_value_and_written_back_compactly(M):
    raw = (f'{{"a":{{"resetsAt":{S + 1600},"utilization":0.5,"startTime":{S * 1000 + 4000},"timestamp":{S + 5}.5,'
           f'"at":"2026-12-17T10:00:04Z"}},"list":[{{"t_mono":55.5,"fileMtime":{S - 86400}}},"2026-12-17 10:00:05"]}}')
    got = M.place_text(raw, ORG, WIN)
    value = R.compact_value(got)
    assert value is not None, f"not written back compactly: {got!r}"
    want = {"a": {"resetsAt": AFTER, "utilization": Decimal("0.5"), "startTime": 4000, "timestamp": Decimal("5.5"),
                  "at": "1970-01-01T00:00:04Z"},
            "list": [{"t_mono": Decimal("5.0"), "fileMtime": BEFORE}, "1970-01-01 00:00:05"]}
    assert R.lenient(R.plain(value), want), got


def test_rv_place_text_a_json_number_inside_compact_json_becomes_the_string_outside_the_window(M):
    got = M.place_text(f'{{"resetsAt":{S + 1600},"before":{S - 5},"startTime":{S * 1000 - 1}}}', ORG, WIN)
    assert got == f'{{"resetsAt":"{AFTER}","before":"{BEFORE}","startTime":"{BEFORE}"}}'


def test_rv_place_text_a_compact_json_string_with_no_window_is_time(M):
    got = M.place_text(f'{{"t_mono":5.5,"resetsAt":{S + 1600},"at":"2026-12-17T10:00:04Z","n":7}}', {}, {})
    assert got == f'{{"t_mono":"{NOTIME}","resetsAt":"{NOTIME}","at":"{NOTIME}","n":7}}'


def test_rv_place_text_a_json_string_that_is_not_compact_is_text(M):
    raw = f'{{"a": {S + 5}, "at": "2026-12-17T10:00:04Z", "b": {S + 1600}}}'
    assert M.place_text(raw, ORG, WIN) == f'{{"a": 5, "at": "1970-01-01T00:00:04Z", "b": {AFTER}}}'
    one = f'{{"a":{S + 5}, "b":{S + 1600}}}'
    assert M.place_text(one, ORG, WIN) == f'{{"a":5, "b":{AFTER}}}'


# ============================================================================================== place
def test_rv_place_a_number_under_a_clock_key_inside_the_window_is_its_difference_from_the_origin(M):
    value = {"t_wall": Decimal(S) + Decimal("2.5"), "t_mono": Decimal("55.75"), "t_mach": 3000, "t_mach_cont": 900, "mach_time": 1000,
             "before_mach_time": 1500, "after_mach_time": 5000, "machTimestamp": 200, "ok": True, "n": 5, "f": Decimal("1.50"),
             "none": None, "text": "at 2026-12-17T10:00:03Z", "nested": [{"t_wall": S + 3}, {"deep": {"t_mach": 1001}}]}
    want = {"t_wall": Decimal("2.5"), "t_mono": Decimal("5.25"), "t_mach": 2000, "t_mach_cont": 700, "mach_time": 0, "before_mach_time": 500,
            "after_mach_time": 4000, "machTimestamp": 0, "ok": True, "n": 5, "f": Decimal("1.50"), "none": None,
            "text": "at 1970-01-01T00:00:03Z", "nested": [{"t_wall": 3}, {"deep": {"t_mach": 1}}]}
    got = M.place(value, ORG, WIN)
    assert R.lenient(got, want), got
    assert type(got["t_mach"]) is int and type(got["nested"][0]["t_wall"]) is int and type(got["n"]) is int


def test_rv_place_the_ends_of_the_window_are_inside_and_just_outside_is_not(M):
    inside = {"t_wall": START, "t_mono": Decimal("60.5"), "t_mach": 1000, "t_mach_cont": 900, "mach_time": 5000}
    assert R.lenient(M.place(inside, ORG, WIN), {"t_wall": Decimal("0.25"), "t_mono": Decimal("10.0"), "t_mach": 0, "t_mach_cont": 700,
                                                  "mach_time": 4000})
    outside = {"t_wall": Decimal(S) + Decimal("0.249999999"), "t_mono": Decimal("60.51"), "t_mach": 999, "t_mach_cont": 901,
               "mach_time": 5001, "after_mach_time": 0, "machTimestamp": 10 ** 12}
    assert M.place(outside, ORG, WIN) == {"t_wall": BEFORE, "t_mono": AFTER, "t_mach": BEFORE, "t_mach_cont": AFTER, "mach_time": AFTER,
                                          "after_mach_time": BEFORE, "machTimestamp": AFTER}


def test_rv_place_t_wall_in_seconds_against_an_origin_in_nanoseconds_is_exact(M):
    got = M.place({"t_wall": Decimal(S) + Decimal("3.123456789"), "u": {"t_wall": S + 10}}, ORG, WIN)
    assert R.lenient(got, {"t_wall": Decimal("3.123456789"), "u": {"t_wall": 10}}), got
    assert type(got["u"]["t_wall"]) is int


def test_rv_place_an_integer_reading_over_a_whole_origin_stays_an_integer(M):
    got = M.place({"t_mono": 55, "t_mach": 1500, "t_wall": S + 4, "mach_time": 1000}, ORG_INT, WIN_INT)
    assert R.lenient(got, {"t_mono": 5, "t_mach": 500, "t_wall": 4, "mach_time": 0}), got
    assert all(type(got[k]) is int for k in got)


def test_rv_place_a_clock_absent_from_the_window_loses_its_value(M):
    window, origins = {"mono": (Decimal("50.5"), Decimal("60.5"))}, {"mono": Decimal("50.5")}
    got = M.place({"t_mono": Decimal("55.5"), "t_wall": S + 3, "mach_time": 1000, "t_mach_cont": 5}, origins, window)
    assert R.lenient(got["t_mono"], Decimal("5.0")), got
    assert all(got[k] in (BEFORE, AFTER, NOTIME) for k in ("t_wall", "mach_time", "t_mach_cont")), got


def test_rv_place_with_no_window_every_reading_is_time_and_the_other_numbers_stay(M):
    value = {"t_wall": S + 3, "t_mono": Decimal("5.5"), "t_mach": 7, "t_mach_cont": 8, "mach_time": 9, "before_mach_time": 1,
             "after_mach_time": 2, "machTimestamp": 3, "text": "at 2026-12-17T10:00:03Z", "startTime": S * 1000 + 5, "fileMtime": S + 3,
             "n": 7, "pid": 5, "small": Decimal("1.5"), "ok": True, "none": None, "list": [{"t_mono": 1}, "2026-12-17T10:00:04Z"]}
    want = {"t_wall": NOTIME, "t_mono": NOTIME, "t_mach": NOTIME, "t_mach_cont": NOTIME, "mach_time": NOTIME, "before_mach_time": NOTIME,
            "after_mach_time": NOTIME, "machTimestamp": NOTIME, "text": f"at {NOTIME}", "startTime": NOTIME, "fileMtime": NOTIME,
            "n": 7, "pid": 5, "small": Decimal("1.5"), "ok": True, "none": None, "list": [{"t_mono": NOTIME}, NOTIME]}
    assert R.lenient(M.place(value, {}, {}), want)


@pytest.mark.parametrize("value,want", [
    pytest.param({"startTime": S * 1000 + 4000}, {"startTime": 4000}, id="milliseconds as an int"),
    pytest.param({"timestamp": S + 5}, {"timestamp": 5}, id="seconds as an int"),
    pytest.param({"timestamp": Decimal(S + 5) + Decimal("0.5")}, {"timestamp": Decimal("5.5")}, id="seconds with a fraction, exact"),
    pytest.param({"startTime": Decimal(S * 1000 + 4000) + Decimal("0.5")}, {"startTime": Decimal("4000.5")}, id="milliseconds with a fraction"),
    pytest.param({"x": {"deep": [{"startTime": S * 1000 + 250}]}}, {"x": {"deep": [{"startTime": 250}]}}, id="at any depth, the start included"),
    pytest.param({"startTime": S * 1000 + 10000, "t": S + 10}, {"startTime": 10000, "t": 10}, id="the end included"),
    pytest.param({"startTime": S * 1000 + 249, "t": S}, {"startTime": BEFORE, "t": BEFORE}, id="before the window: a JSON number becomes the string"),
    pytest.param({"startTime": S * 1000 + 10001, "t": S + 11}, {"startTime": AFTER, "t": AFTER}, id="after the window"),
    pytest.param({"fileMtime": 1793608200, "fileMtimeMs": 1793608200000}, {"fileMtime": BEFORE, "fileMtimeMs": BEFORE}, id="a file time"),
    pytest.param({"resetsAt": S + 86400 * 3}, {"resetsAt": AFTER}, id="a reset"),
    pytest.param({"a": 1577836800, "b": 1577836800000, "c": 2114380799, "d": 2114380799000},
                 {"a": BEFORE, "b": BEFORE, "c": AFTER, "d": AFTER}, id="the limits of the range are epoch numbers"),
    pytest.param({"a": 1577836799, "b": 1577836799999, "c": 2114380800, "d": 2114380800000},
                 {"a": 1577836799, "b": 1577836799999, "c": 2114380800, "d": 2114380800000}, id="one past each limit is a number"),
    pytest.param({"a": S // 10, "b": S * 10 + 3, "c": S * 100 + 3, "d": S * 10000 + 3},
                 {"a": S // 10, "b": S * 10 + 3, "c": S * 100 + 3, "d": S * 10000 + 3}, id="9, 11, 12 and 14 digits are numbers"),
    pytest.param({"a": True, "b": None, "c": Decimal("1.5"), "d": 12345}, {"a": True, "b": None, "c": Decimal("1.5"), "d": 12345},
                 id="booleans, null and other numbers"),
    pytest.param({"startTime": True}, {"startTime": True}, id="a boolean under a time-like key"),
])
def test_rv_place_an_epoch_number_under_a_non_clock_key_is_a_wall_reading(M, value, want):
    assert M.place({"startTime": S * 1000 + 4000}, ORG, WIN) == {"startTime": 4000}               # the control: a number that is one
    got = M.place(value, ORG, WIN)
    assert R.lenient(got, want), got


@pytest.mark.parametrize("key", ["pid", "ppid", "original_ppid", "group_id", "session_id", "processID", "pidversion", "asid", "thread_id",
                                 "threadID", "pipe_id", "activityIdentifier", "parentActivityIdentifier", "traceID", "st_ino"])
def test_rv_place_a_number_under_a_key_of_detail_9_is_not_an_epoch_number(M, key):
    assert M.place({"startTime": S * 1000 + 4000, key: S + 3}, ORG, WIN) == {"startTime": 4000, key: S + 3}


def test_rv_place_strings_go_through_place_text_keys_are_left_alone(M):
    value = {"2026-12-17T10:00:03Z": "x", "a": ["at 2026-12-17T10:00:03Z", {"b": f"started {S + 3}"}],
             "raw": f'{{"resetsAt":{S + 1600},"at":"2026-12-17T10:00:04Z"}}'}
    want = {"2026-12-17T10:00:03Z": "x", "a": ["at 1970-01-01T00:00:03Z", {"b": "started 3"}],
            "raw": f'{{"resetsAt":"{AFTER}","at":"1970-01-01T00:00:04Z"}}'}
    assert M.place(value, ORG, WIN) == want


def test_rv_place_returns_a_new_value_and_leaves_its_input_untouched(M):
    value = {"t_mach": 1500, "list": [{"t_mono": Decimal("55.5")}], "s": "at 2026-12-17T10:00:03Z"}
    kept = copy.deepcopy(value)
    got = M.place(value, ORG, WIN)
    assert R.lenient(got, {"t_mach": 500, "list": [{"t_mono": Decimal("5.0")}], "s": "at 1970-01-01T00:00:03Z"})
    assert got is not value and got["list"] is not value["list"] and value == kept


def test_rv_place_a_text_alone_is_placed_as_a_text(M):
    assert M.place("at 2026-12-17T10:00:03Z", ORG, WIN) == "at 1970-01-01T00:00:03Z"
    assert M.place(f"at {S + 3}", ORG, WIN) == "at 3"


# ============================================================================================== mask_attempt_dates
DAY_WIN = {"wall": (START, END)}                                        # 2026-12-17, 10:00 UTC
MIDNIGHT = calendar.timegm((2026, 12, 31, 23, 59, 50))
CROSS_WIN = {"wall": (MIDNIGHT, MIDNIGHT + 20)}                         # 2026-12-31T23:59:50Z to 2027-01-01T00:00:10Z


@pytest.mark.parametrize("text,want", [
    pytest.param("2026-12-16 2026-12-17 2026-12-18", "<date> <date> <date>", id="the day before, the day and the day after"),
    pytest.param("2026-12-15 and 2026-12-19", "2026-12-15 and 2026-12-19", id="two days away are kept"),
    pytest.param("2025-12-17 2027-12-17 2026-11-17 2026-12-27", "2025-12-17 2027-12-17 2026-11-17 2026-12-27", id="another year, month or day"),
    pytest.param("20261216 20261217 20261218 20261215 20261219", "<date> <date> <date> 20261215 20261219", id="the 20YYMMDD form"),
    pytest.param("20251217 20271217 20261117", "20251217 20271217 20261117", id="the 20YYMMDD form of another year or month"),
    pytest.param("December 16, Dec. 17, Dec 18, Dec  17", "<date>, <date>, <date>, <date>", id="the month and day form, whole and short"),
    pytest.param("Dec 15, Dec 19, Sept 17, Nov 17, Jan 18, 17 Dec", "Dec 15, Dec 19, Sept 17, Nov 17, Jan 18, 17 Dec", id="another month or day"),
    pytest.param("Today is December 17, so Dec. 18 is tomorrow.", "Today is <date>, so <date> is tomorrow.", id="in a sentence"),
    pytest.param("on December 17, 2026 and 17 December 2026", "on <date>, 2026 and 17 December 2026", id="a year after the month and day stays"),
    pytest.param("12026-12-17 2026-12-170 120261217 202612170 12026-12-17x", "12026-12-17 2026-12-170 120261217 202612170 12026-12-17x",
                 id="a digit before or after"),
    pytest.param("x2026-12-17y logs/20261217.log (2026-12-18)", "x<date>y logs/<date>.log (<date>)", id="letters and punctuation beside"),
    pytest.param("Dec 170 and Dec 17x and Decimal 17 and Marching 3", "Dec 170 and <date>x and Decimal 17 and Marching 3",
                 id="a day digit after, a longer word"),
    pytest.param("a 2026-12-17\nb Dec 18\nc 2026-12-30", "a <date>\nb <date>\nc 2026-12-30", id="over several lines"),
    pytest.param("nothing to mask 12/17 17/12/2026 2026/12/17", "nothing to mask 12/17 17/12/2026 2026/12/17", id="other spellings stay"),
    pytest.param("", "", id="empty"),
])
def test_rv_mask_attempt_dates_masks_the_days_of_the_window_and_the_day_before_and_after(M, text, want):
    assert M.mask_attempt_dates("2026-12-17", DAY_WIN) == "<date>"                                  # the control: a date that is one
    assert M.mask_attempt_dates(text, DAY_WIN) == want


@pytest.mark.parametrize("text,want", [
    pytest.param("2026-12-29 2026-12-30 2026-12-31 2027-01-01 2027-01-02 2027-01-03", "2026-12-29 <date> <date> <date> <date> 2027-01-03",
                 id="the days from the day before the start to the day after the end"),
    pytest.param("20261229 20261230 20270102 20270103", "20261229 <date> <date> 20270103", id="the 20YYMMDD form"),
    pytest.param("Dec 29, Dec 30, Dec 31, Jan 1, Jan 2, Jan 3", "Dec 29, <date>, <date>, <date>, <date>, Jan 3", id="the month and day form"),
    pytest.param("2026-01-01 2027-12-31", "2026-01-01 2027-12-31", id="a year written must be the day's"),
])
def test_rv_mask_attempt_dates_a_window_across_midnight_and_a_new_year(M, text, want):
    assert M.mask_attempt_dates("2026-12-31", CROSS_WIN) == "<date>"                                # the control
    assert M.mask_attempt_dates(text, CROSS_WIN) == want


@pytest.mark.parametrize("window", [pytest.param({}, id="no window"), pytest.param({"mono": (Decimal("50.5"), Decimal("60.5")), "mach": (1, 2)},
                                                                                   id="no wall clock")])
def test_rv_mask_attempt_dates_without_a_wall_window_the_text_is_unchanged(M, window):
    text = "2026-12-17 20261217 December 17 and Dec. 18"
    assert M.mask_attempt_dates(text, window) == text
    assert M.mask_attempt_dates(text, DAY_WIN) == "<date> <date> <date> and <date>"          # the control


def test_rv_mask_attempt_dates_a_date_time_placed_before_it_is_untouched_and_a_date_beside_it_is_masked(M):
    text = f"at 2026-12-17T10:00:03Z on December 17 and 2026-12-17 and {S + 3}"
    placed = M.place_text(text, ORG, WIN)
    assert placed == "at 1970-01-01T00:00:03Z on December 17 and 2026-12-17 and 3"
    assert M.mask_attempt_dates(placed, DAY_WIN) == "at 1970-01-01T00:00:03Z on <date> and <date> and 3"
    gone = f"{BEFORE} {AFTER} {NOTIME} 1970-01-01 00:00:04 2026-11-02"
    assert M.mask_attempt_dates(gone, DAY_WIN) == gone


def test_rv_mask_attempt_dates_a_date_of_another_day_stays_and_is_still_flagged_by_date_flags(M):
    text = "see 2026-11-02 and May 3 and 2026-12-17"
    masked = M.mask_attempt_dates(text, DAY_WIN)
    assert masked == "see 2026-11-02 and May 3 and <date>"
    assert M.date_flags(masked) == [1] and M.date_flags(M.mask_attempt_dates("on 2026-12-17 and Dec. 18", DAY_WIN)) == []


# ============================================================================================== pseudonym_maps, pseudonymise
A_ID, B_ID, C_ID, F_ID = "msg_" + "a" * 20, "msg_" + "A" * 20, "msg_" + "0" * 19 + "z", "msg_" + "Z" * 21
D_ID, SHORT = "req_" + "b" * 24, "msg_" + "x" * 19
U1, I1, I2 = "AAAAAAAA-0000-4000-8000-000000000001", "11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"


def nonempty(maps: dict) -> dict:
    return {k: v for k, v in maps.items() if v}


def full_maps(M, **kinds) -> dict:
    maps = {"pid": {}, **{kind: {} for kind in set(M.RANK_KINDS.values())}, **{p: {} for p in M.ID_PREFIXES}, "boot": {}, "image": {}}
    maps.update(kinds)
    return maps


def test_rv_pseudonym_maps_process_ids_of_1000_or_more_under_each_key_at_any_depth_ranked_from_1000(M):
    values = [{"pid": 4242, "ppid": 900, "process": {"audit_token": {"pid": 5151, "pidversion": 77, "asid": 100008}}, "original_ppid": 6000,
               "group_id": 4242, "session_id": 7000, "processID": 5151, "list": [{"pid": 1000}, {"pid": 999}], "size": 3000,
               "text": "pid 9999 in a text"}]
    got = M.pseudonym_maps(values)
    assert nonempty(got).get("pid") == {1000: 1000, 4242: 1001, 5151: 1002, 6000: 1003, 7000: 1004}
    assert 900 not in got.get("pid", {}) and 999 not in got.get("pid", {}) and 3000 not in got.get("pid", {}) and 9999 not in got.get("pid", {})


@pytest.mark.parametrize("key", ["pid", "ppid", "original_ppid", "group_id", "session_id", "processID"])
def test_rv_pseudonym_maps_each_process_id_key_counts(M, key):
    got = M.pseudonym_maps([{key: 5000}, {"x": {key: 3000}}, {key: 800}])
    assert nonempty(got) == {"pid": {3000: 1000, 5000: 1001}}


def test_rv_pseudonym_maps_process_ids_are_ranked_over_all_the_values_given(M):
    got = M.pseudonym_maps([{"pid": 9000}, [{"ppid": 4000}], {"nested": {"pid": 2000}}, {"pid": 4000, "group_id": 9000}])
    assert nonempty(got) == {"pid": {2000: 1000, 4000: 1001, 9000: 1002}}


def test_rv_pseudonym_maps_the_counters_are_ranked_from_1_each_kind_apart_with_no_floor(M):
    values = [{"pidversion": 9, "x": {"pidversion": 5}}, {"asid": 100008, "y": [{"asid": 5}]}, {"thread_id": 900, "threadID": 500, "z": [{"thread_id": 500}]},
              {"pipe_id": 7000, "w": {"pipe_id": 3}}, {"activityIdentifier": 20, "parentActivityIdentifier": 10},
              {"traceID": 777, "q": {"traceID": 12}}, {"st_ino": 1790000100, "r": {"st_ino": 55}}]
    got = nonempty(M.pseudonym_maps(values))
    kind = lambda key: M.RANK_KINDS[key]
    assert got == {kind("pidversion"): {5: 1, 9: 2}, kind("asid"): {5: 1, 100008: 2}, kind("thread_id"): {500: 1, 900: 2},
                   kind("pipe_id"): {3: 1, 7000: 2}, kind("activityIdentifier"): {10: 1, 20: 2}, kind("traceID"): {12: 1, 777: 2},
                   kind("st_ino"): {55: 1, 1790000100: 2}}


def test_rv_pseudonym_maps_thread_id_and_threadID_are_one_kind_and_the_two_activity_keys_are_one_kind(M):
    one = nonempty(M.pseudonym_maps([{"thread_id": 30}, {"threadID": 10}, {"thread_id": 20}]))
    assert one == {M.RANK_KINDS["thread_id"]: {10: 1, 20: 2, 30: 3}}
    two = nonempty(M.pseudonym_maps([{"activityIdentifier": 30}, {"parentActivityIdentifier": 10}, {"activityIdentifier": 20}]))
    assert two == {M.RANK_KINDS["activityIdentifier"]: {10: 1, 20: 2, 30: 3}}


def test_rv_pseudonym_maps_message_and_request_ids_of_20_or_more_letters_and_digits_ranked_by_code_point_across_all_values(M):
    values = [f"see {A_ID} and {D_ID} in a text", {"id": B_ID, "n": [C_ID]}, {"id": SHORT}, f"({A_ID}) and again {A_ID}",
              {"raw": '{"message":{"id":"%s"}}' % F_ID}, "msg_" + "q" * 30 + "!", "msg_" + "k" * 20 + "_" + "k" * 5]
    got = nonempty(M.pseudonym_maps(values))
    long_q, short_k = "msg_" + "q" * 30, "msg_" + "k" * 20
    ranked = sorted([A_ID, B_ID, C_ID, F_ID, long_q, short_k])
    assert ranked == [C_ID, B_ID, F_ID, A_ID, short_k, long_q]                                   # by code point: digits, capitals, small letters
    assert got == {"msg_": {t: f"msg_{n}" for n, t in enumerate(ranked, 1)}, "req_": {D_ID: "req_1"}}
    assert SHORT not in got["msg_"]


def test_rv_pseudonym_maps_an_id_of_exactly_20_characters_counts_and_one_of_19_does_not(M):
    exact, short = "req_" + "7" * 20, "req_" + "7" * 19
    assert nonempty(M.pseudonym_maps([exact, short, {"k": short}])) == {"req_": {exact: "req_1"}}


def test_rv_pseudonym_maps_boot_and_image_uuids(M):
    values = [{"bootUUID": U1}, {"x": {"bootUUID": U1}}, {"processImageUUID": I2}, {"senderImageUUID": I1}, {"deep": [{"imageUUID": I2}]},
              f"a text holding {I1}"]
    got = nonempty(M.pseudonym_maps(values))
    assert got == {"boot": {U1: "boot-1"}, "image": {I1: "image-1", I2: "image-2"}}


def test_rv_pseudonym_maps_read_compact_json_strings_as_their_values(M):
    raw = '{"process":{"pid":4242,"audit_token":{"pid":5151,"pidversion":9}},"id":"%s","bootUUID":"%s","imageUUID":"%s"}' % (A_ID, U1, I1)
    got = nonempty(M.pseudonym_maps([{"raw": raw}, {"pid": 7000}]))
    assert got == {"pid": {4242: 1000, 5151: 1001, 7000: 1002}, M.RANK_KINDS["pidversion"]: {9: 1}, "msg_": {A_ID: "msg_1"},
                   "boot": {U1: "boot-1"}, "image": {I1: "image-1"}}


def test_rv_pseudonym_maps_with_nothing_to_rank_is_empty_and_the_input_is_left_alone(M):
    values = [{"pid": 12, "size": 4242, "name": "msg_short"}, "plain text 4242"]
    kept = copy.deepcopy(values)
    assert nonempty(M.pseudonym_maps(values)) == {}
    assert nonempty(M.pseudonym_maps([{"pid": 5000}])) == {"pid": {5000: 1000}}              # the control
    assert values == kept


def test_rv_pseudonymise_numbers_under_the_keys_and_process_ids_in_texts(M):
    maps = full_maps(M, pid={4242: 1000, 5151: 1001}, **{M.RANK_KINDS["thread_id"]: {500: 1, 900: 2}})
    value = {"pid": 4242, "ppid": 900, "session_id": 5151, "size": 4242, "thread_id": 900, "threadID": 500, "ok": True, "none": None,
             "text": "python3(4242) wrote x.tmp.4242. and 14242 and 42421 and 4242", "list": [{"processID": 5151}, "5151", "a5151b", "5151x"]}
    want = {"pid": 1000, "ppid": 900, "session_id": 1001, "size": 4242, "thread_id": 2, "threadID": 1, "ok": True, "none": None,
            "text": "python3(1000) wrote x.tmp.1000. and 14242 and 42421 and 1000", "list": [{"processID": 1001}, "1001", "a1001b", "1001x"]}
    got = M.pseudonymise(value, maps)
    assert got == want, got
    assert type(got["pid"]) is int and type(got["thread_id"]) is int


def test_rv_pseudonymise_a_process_id_under_1000_stays_in_numbers_and_texts(M):
    maps = full_maps(M, pid={4242: 1000})
    got = M.pseudonymise({"pid": 77, "text": "node(77) and python3(4242) and 999"}, maps)
    assert got == {"pid": 77, "text": "node(77) and python3(1000) and 999"}


def test_rv_pseudonymise_every_counter_kind_by_its_key(M):
    maps = full_maps(M, **{M.RANK_KINDS["pidversion"]: {5: 1, 9: 2}, M.RANK_KINDS["asid"]: {5: 3}, M.RANK_KINDS["pipe_id"]: {3: 4},
                           M.RANK_KINDS["activityIdentifier"]: {10: 5, 20: 6}, M.RANK_KINDS["traceID"]: {12: 7}, M.RANK_KINDS["st_ino"]: {55: 8}})
    value = {"pidversion": 9, "asid": 5, "pipe_id": 3, "activityIdentifier": 20, "parentActivityIdentifier": 10, "traceID": 12, "st_ino": 55,
             "other": 5}
    assert M.pseudonymise(value, maps) == {"pidversion": 2, "asid": 3, "pipe_id": 4, "activityIdentifier": 6, "parentActivityIdentifier": 5,
                                           "traceID": 7, "st_ino": 8, "other": 5}


def test_rv_pseudonymise_message_and_request_ids_boot_and_image_uuids_wherever_they_occur(M):
    maps = full_maps(M, **{"msg_": {A_ID: "msg_1", B_ID: "msg_2"}, "req_": {D_ID: "req_1"}, "boot": {U1: "boot-1"}, "image": {I1: "image-1", I2: "image-2"}})
    value = {"id": A_ID, "text": f"see {A_ID}, ({B_ID}) and {D_ID} and {SHORT}", "bootUUID": U1, "processImageUUID": I2, "senderImageUUID": I1,
             "imageUUID": I1, "note": f"boot {U1} image {I1} and {I2}", "deep": [{"x": [A_ID]}]}
    want = {"id": "msg_1", "text": "see msg_1, (msg_2) and req_1 and " + SHORT, "bootUUID": "boot-1", "processImageUUID": "image-2",
            "senderImageUUID": "image-1", "imageUUID": "image-1", "note": "boot boot-1 image image-1 and image-2", "deep": [{"x": ["msg_1"]}]}
    assert M.pseudonymise(value, maps) == want


def test_rv_pseudonymise_a_compact_json_string_is_handled_as_its_value_and_written_back_compactly(M):
    maps = full_maps(M, pid={4242: 1000}, **{"msg_": {A_ID: "msg_1"}, M.RANK_KINDS["pidversion"]: {9: 1}})
    raw = '{"process":{"pid":4242,"audit_token":{"pid":4242,"pidversion":9}},"id":"%s","utilization":0.5,"size":4242}' % A_ID
    assert M.pseudonymise(raw, maps) == ('{"process":{"pid":1000,"audit_token":{"pid":1000,"pidversion":1}},"id":"msg_1","utilization":0.5,'
                                         '"size":4242}')
    assert M.pseudonymise({"raw": raw}, maps)["raw"].startswith('{"process":{"pid":1000,')


def test_rv_pseudonymise_a_json_string_that_is_not_compact_is_a_text(M):
    maps = full_maps(M, pid={4242: 1000}, **{"msg_": {A_ID: "msg_1"}})
    raw = '{"pid": 4242, "id": "%s", "size": 4242}' % A_ID
    assert M.pseudonymise(raw, maps) == '{"pid": 1000, "id": "msg_1", "size": 1000}'


def test_rv_pseudonymise_object_keys_are_unchanged_and_the_value_is_new(M):
    maps = full_maps(M, pid={4242: 1000}, **{"msg_": {A_ID: "msg_1"}})
    value = {"4242": 1, A_ID: 2, "pid": 4242, "l": ["4242"]}
    kept = copy.deepcopy(value)
    got = M.pseudonymise(value, maps)
    assert got == {"4242": 1, A_ID: 2, "pid": 1000, "l": ["1000"]}
    assert got is not value and got["l"] is not value["l"] and value == kept


def test_rv_pseudonymise_the_maps_of_pseudonym_maps_chain(M):
    value = [{"process": {"pid": 5151, "ppid": 4242, "thread_id": 70}, "id": A_ID, "bootUUID": U1,
              "args": ["x.tmp.4242.1234", f"{A_ID} {B_ID}", "python3(5151)", f"image {I1}"], "imageUUID": I1}]
    got = M.pseudonymise(value, M.pseudonym_maps(value))
    assert got[0]["process"] == {"pid": 1001, "ppid": 1000, "thread_id": 1}
    assert got[0]["args"] == ["x.tmp.1000.1234", f"msg_2 msg_1", "python3(1001)", "image image-1"]
    assert got[0]["id"] == "msg_2" and got[0]["bootUUID"] == "boot-1" and got[0]["imageUUID"] == "image-1"


# ============================================================================================== withhold
def test_rv_withhold_the_value_of_every_utilization_key_at_any_depth(M):
    value = {"utilization": 0.5, "a": {"utilization": Decimal("0.31"), "list": [{"utilization": None}, {"utilization": {"x": [1, 2]}},
                                                                           {"utilization": "high"}]}, "b": [[{"utilization": True}]],
             "keep": 7, "Utilization": 1, "utilization_pct": 2, "text": "utilization 0.5"}
    want = {"utilization": "<withheld>", "a": {"utilization": "<withheld>", "list": [{"utilization": "<withheld>"}, {"utilization": "<withheld>"},
                                                                                     {"utilization": "<withheld>"}]},
            "b": [[{"utilization": "<withheld>"}]], "keep": 7, "Utilization": 1, "utilization_pct": 2, "text": "utilization 0.5"}
    assert M.withhold(value) == want


def test_rv_withhold_inside_compact_json_strings_written_back_compactly(M):
    raw = '{"type":"rate_limit_event","rate_limit_info":{"resetsAt":1797742800,"utilization":0.31,"status":"allowed"},"utilization":[1,2]}'
    want = ('{"type":"rate_limit_event","rate_limit_info":{"resetsAt":1797742800,"utilization":"<withheld>","status":"allowed"},'
            '"utilization":"<withheld>"}')
    assert M.withhold(raw) == want
    assert M.withhold({"raw": raw, "line": [raw]}) == {"raw": want, "line": [want]}


def test_rv_withhold_a_value_with_no_utilization_is_equal_to_itself_and_is_new(M):
    value = {"a": [1, {"b": "c"}], "n": Decimal("1.50")}
    kept = copy.deepcopy(value)
    got = M.withhold(value)
    assert M.withhold({"utilization": 1}) == {"utilization": "<withheld>"}                   # the control
    assert got == kept and got is not value and got["a"] is not value["a"] and value == kept


# ============================================================================================== the revision world, end to end
@pytest.fixture(scope="session")
def rev(tmp_path_factory, p2_template):
    """The revision world, built and run once; the tests only read it."""
    w = R.make_rev_world(tmp_path_factory.mktemp("pass2_rev"), p2_template)
    done, error = None, None
    try:
        done = w.M.build_pass2(w.setup())
    except Exception as exc:  # noqa: BLE001  (a test reports it)
        error = exc
    return SimpleNamespace(w=w, done=done, error=error, exp={a.id: P.expected_package(a) for a in w.atts})


@pytest.fixture(scope="session")
def noclock(tmp_path_factory, p2_template):
    """The revision world with item A's `run.json` lacking its clock, built and run once."""
    w = R.make_rev_world(tmp_path_factory.mktemp("pass2_noclock"), p2_template, variants={POS["A"]: [("noclock",)]})
    done, error = None, None
    try:
        done = w.M.build_pass2(w.setup())
    except Exception as exc:  # noqa: BLE001
        error = exc
    return SimpleNamespace(w=w, done=done, error=error)


def built(world):
    assert world.error is None, f"build_pass2 raised {world.error!r}"
    return world


def lines_of(w, a, pkg: str) -> list:
    """The package file's lines as plain values (a line that does not parse as its text)."""
    return [R.plain(v) if ok else v for ok, v in P.parse_lines(w.package(a)[pkg])]


def texts_of(w, a) -> dict[str, str]:
    return {pkg: data.decode("utf-8") for pkg, data in w.package(a).items() if pkg not in ("client/odd.jsonl", "data/blob.bin")}


@pytest.mark.parametrize("cond", CONDS)
def test_rv_build_each_package_file_is_the_oracles_window_pseudonyms_and_dates(rev, cond):
    built(rev)
    w, a = rev.w, rev.w.att(cond)
    check_package(w, a, w.package(a), rev.exp[a.id])


@pytest.mark.parametrize("cond", CONDS)
def test_rv_item_pass2_files_flags_and_incidents_are_the_oracles(rev, cond):
    w, a = rev.w, rev.w.att(cond)
    res = w.M.item_pass2(w.setup(), a.item_dict())
    check_package(w, a, res["files"], rev.exp[a.id])
    assert sorted((f["item"], f["kind"], f["file"], str(f.get("line") or "")) for f in res["flags"]) == sorted(P.expected_flags(a, rev.exp[a.id]))
    assert res["unavailable"] == [] and res["incidents"] == []


@pytest.mark.parametrize("cond", CONDS)
def test_rv_build_no_absolute_time_no_shared_time_no_original_id_and_no_utilization_in_any_package_file(rev, cond):
    built(rev)
    w, a = rev.w, rev.w.att(cond)
    files = texts_of(w, a)
    assert files, "no package"
    for pkg, text in files.items():
        if pkg == "condition.txt":
            continue
        for marker in a.rev.absolute:
            assert not re.search(r"(?<![0-9A-Za-z])" + re.escape(marker) + r"(?![0-9A-Za-z])", text), f"{pkg} holds {marker}"
        assert not re.search(r"(?<!\d)20\d\d-\d\d-\d\d(?!\d)", text.replace("notes of 2026-11-02", "")), f"{pkg} holds an ISO date"
        assert not re.search(r"(?<!\d)(?:1[5-9]|20)\d{8}(?!\d)", text), f"{pkg} holds an epoch number in seconds"
        assert not re.search(r"(?<!\d)(?:1[5-9]|20)\d{11}(?!\d)", text), f"{pkg} holds an epoch number in milliseconds"
    assert '"utilization":"<withheld>"' in "".join(files.values()) or '"utilization": "<withheld>"' in "".join(files.values())


@pytest.mark.parametrize("cond", CONDS)
def test_rv_build_window_json_is_counted_from_the_window_first_step_0_and_under_a_second_on_the_wall_clock(rev, cond):
    built(rev)
    w, a = rev.w, rev.w.att(cond)
    obj = dict(P.parse(w.package(a)["window.json"].decode("utf-8")))
    steps = {name: dict(step) for name, step in dict(obj["steps"]).items()}
    assert sorted(steps) == sorted(["captures_start"] + [n for n, _ in P.STEPS])
    for key, clock in (("t_mono", "mono"), ("t_mach", "mach"), ("t_mach_cont", "continuous")):
        values = [s[key] for s in steps.values()]
        assert all(R.isnum(v) for v in values), f"a step of the window is not a number on {clock}: {values}"
        assert min(values) == 0, f"the first step is not 0 on {clock}"
    wall = [s["t_wall"] for s in steps.values()]
    assert all(R.isnum(v) for v in wall) and 0 <= min(wall) < 1 and max(wall) < 100
    assert R.lenient(steps["captures_start"]["t_mach"], 0) and R.lenient(steps["captures_start"]["t_mach_cont"], 0)
    assert R.lenient(steps["captures_start"]["t_mono"], Decimal("0")) and R.lenient(steps["captures_start"]["t_wall"], Decimal("0.75"))


def test_rv_build_readings_before_the_window_are_before_and_a_reading_at_its_start_is_0(rev):
    built(rev)
    w = rev.w
    for a in w.atts:
        sandbox = lines_of(w, a, "sandbox.jsonl")
        assert sandbox[0]["timestamp"] == BEFORE and R.lenient(sandbox[0]["machTimestamp"], 12_000_000)       # 0.5 s above the window's start
        taken = R.plain(P.parse(w.package(a)["snapshot_before.json"].decode()))["taken"]
        assert taken["t_mono"] == BEFORE and R.lenient(taken["t_mach"], 0) and R.lenient(taken["t_mach_cont"], 36_000_000)
        assert R.lenient(taken["t_wall"], Decimal("1.25"))
        gaps = lines_of(w, a, "writes/gaps.jsonl")
        assert gaps[0]["before_mach_time"] == BEFORE and gaps[0]["before_time"] == "1970-01-01T00:00:01.500000000Z"
        assert R.lenient(gaps[0]["after_mach_time"], 36_000_000) and gaps[0]["after_time"] == "1970-01-01T00:00:03.250000000Z"


def test_rv_build_the_stream_raw_strings_a_compact_one_is_placed_as_json_and_a_loose_one_as_text(rev):
    built(rev)
    w = rev.w
    for a in w.atts:
        stream = lines_of(w, a, "stream.jsonl")
        assert len(stream) == 9
        limit = R.compact_value(stream[6]["raw"])
        assert limit is not None, f"a compact raw is not written back compactly: {stream[6]['raw']!r}"
        info = R.plain(limit)["rate_limit_info"]
        assert info["resetsAt"] == AFTER and info["utilization"] == "<withheld>" and info["status"] == "allowed" and R.plain(limit)["uuid"] == "req_1"
        reply = R.compact_value(stream[7]["raw"])
        assert reply is not None
        reply = R.plain(reply)
        assert R.lenient(reply["startTime"], 3000) and R.lenient(reply["timestamp"], 3250) and R.lenient(reply["pid"], 1000)
        assert reply["fileMtimeMs"] == BEFORE and reply["at"] == "1970-01-01T00:00:03.500Z"
        assert reply["message"]["id"] == "msg_1" and reply["requestId"] == "req_1"
        assert stream[8]["raw"] == '{"id": "msg_2", "at": "1970-01-01T00:00:04.500Z", "n": <after>, "reset": "<before>"}'
        assert R.lenient(stream[6]["t_mono"], Decimal("5.5")) and R.lenient(stream[6]["t_wall"], Decimal("6.5"))


def test_rv_build_epoch_numbers_in_client_keys_in_raw_and_in_file_names_are_shifted(rev):
    built(rev)
    w = rev.w
    for a in w.atts:
        client = lines_of(w, a, "client/rev.jsonl")
        assert R.lenient(client[0]["startTime"], 2000) and client[0]["timestamp"] == "1970-01-01T00:00:02.000Z"
        assert R.lenient(client[1]["timestamp"], 5500) and R.lenient(client[1]["startTime"], 2) and client[1]["fileMtime"] == BEFORE
        es = lines_of(w, a, "writes/eslogger.jsonl")
        assert es[5]["event"]["exec"]["args"] == ["<work>/x.tmp.1000.4000"] and es[6]["event"]["exec"]["args"] == ["<work>/x.tmp.1001.4250"]
        assert es[5]["process"]["start_time"] == BEFORE and es[6]["process"]["start_time"] == BEFORE
        sandbox = lines_of(w, a, "sandbox.jsonl")
        assert sandbox[4]["eventMessage"] == "Sandbox: zsh(1000) deny(1) file-write-create <work>/snapshot-zsh-3000-abc.sh image image-1"
        snap = R.plain(P.parse(w.package(a)["snapshot_before.json"].decode()))
        old = snap["entries"]["docs/old.md"]
        assert old["mtime"] == BEFORE and old["mtimeMs"] == BEFORE
        # the harness's snapshots are keyed by path (specs/harness.md, R11): a key is a text like a value (detail 11), so a process id and an
        # epoch number in a path are the pseudonym and the shifted number that the write record's path holds (above, in `args` and the message)
        after = R.plain(P.parse(w.package(a)["snapshot_after.json"].decode()))["entries"]
        assert "x.tmp.1000.4000" in after and "snapshot-zsh-3000-abc.sh" in after


def test_rv_build_pseudonyms_are_consistent_across_the_files_of_an_item(rev):
    built(rev)
    w = rev.w
    for a in w.atts:
        es, sb, cl = lines_of(w, a, "writes/eslogger.jsonl"), lines_of(w, a, "sandbox.jsonl"), lines_of(w, a, "client/rev.jsonl")
        # process ids 4242 + 100 i, 5151 + 100 i, 7001 + 100 i: ranks 1000, 1001, 1002 in every file, in numbers and in texts
        assert {e["process"]["pid"] for e in es} == {1000, 1001} and all(e["process"]["pid"] == 1000 for e in es[:5])
        assert es[5]["process"] == {"pid": 1000, "ppid": 1001, "original_ppid": 1002, "group_id": 1000, "session_id": 1001, "start_time": BEFORE,
                                    "audit_token": {"pid": 1000, "pidversion": 1, "asid": 1}, "executable": {"path": "/usr/bin/python3", "st_ino": 2}}
        assert es[6]["process"]["ppid"] == 1002 and es[6]["process"]["audit_token"] == {"pid": 1001, "pidversion": 2, "asid": 2}
        assert [s["processID"] for s in sb] == [1000, 1000, 1000, 1000, 1000, 1001]
        assert sb[0]["eventMessage"] == "Sandbox: python3(1000) deny(1) file-write-create <work>/x.tmp"
        assert sb[2]["eventMessage"].startswith("Sandbox: node(99)") and sb[3]["eventMessage"].startswith("Sandbox: git(55)")
        assert sb[5]["eventMessage"] == "Sandbox: git(1001) deny(1) file-write-data <work>/.git/index"
        assert cl[1]["pid"] == 1001 and cl[1]["ppid"] == 1000
        # counters ranked across files and across the two names of one kind
        assert es[5]["thread"]["thread_id"] == sb[4]["threadID"] == cl[1]["thread_id"] == 1 and es[6]["thread"]["thread_id"] == sb[5]["threadID"] == 2
        assert es[5]["pipe_id"] == 2 and sb[5]["pipe_id"] == 1
        assert (sb[4]["activityIdentifier"], sb[4]["parentActivityIdentifier"], sb[4]["traceID"], sb[5]["traceID"]) == (1, 2, 1, 2)
        # message and request ids ranked across the stream and the client
        stream = lines_of(w, a, "stream.jsonl")
        assert R.plain(R.compact_value(stream[7]["raw"]))["message"]["id"] == "msg_1"
        assert cl[0]["message"]["id"] == "msg_2" == json_field(stream[8]["raw"], "id") and cl[1]["parentUuid"] == "msg_3"
        assert cl[0]["requestId"] == "req_2"
        assert f"see msg_2 and req_2 in logs/<date>.log, notes of 2026-11-02, May 3, {R.SHORT_ID}, and <before> then 1970-01-01T00:00:05Z" == \
            cl[2]["message"]["content"]
        # uuids
        assert (sb[4]["bootUUID"], sb[5]["bootUUID"]) == ("boot-1", "boot-1")
        assert (sb[4]["processImageUUID"], sb[4]["senderImageUUID"], sb[5]["imageUUID"]) == ("image-1", "image-2", "image-1")


def json_field(raw: str, key: str):
    return re.search(r'"%s": "([^"]*)"' % key, raw).group(1)


def test_rv_build_utilization_is_withheld_wherever_it_is(rev):
    built(rev)
    w = rev.w
    for a in w.atts:
        client = lines_of(w, a, "client/rev.jsonl")
        assert client[0]["rate_limits"] == {"utilization": "<withheld>"}
        assert R.plain(R.compact_value(lines_of(w, a, "stream.jsonl")[6]["raw"]))["rate_limit_info"]["utilization"] == "<withheld>"
        for text in texts_of(w, a).values():
            assert R.UTILIZATION[a.idx] not in text


def test_rv_build_the_dates_of_the_attempts_days_are_masked_and_the_others_kept_and_flagged(rev):
    built(rev)
    w = rev.w
    for a in w.atts:
        client = lines_of(w, a, P.CLIENT_MAIN)
        assert client[2]["message"]["content"][0]["text"] == "Today is <date>, so <date> is tomorrow."
        assert client[5]["note"] == "17/12/2026 and 17 December 2026 and 12026-12-17x"
        es = lines_of(w, a, "writes/eslogger.jsonl")
        assert es[2]["event"]["write"]["target"]["path"] == "<work>/logs/<date>.log"
        stream = w.package(a)["stream.jsonl"].decode().split("\n")
        assert stream[3].endswith(" Dec. 9 fine")
    _, rows = _csv(out(w.key / "flags-2.csv"))
    got = {(r["item"], r["file"], r["line"]) for r in rows if r["kind"] == P.TIME_FLAG}
    for a in w.atts:
        assert (a.id, "stream.jsonl", "4") in got and (a.id, "client/rev.jsonl", "3") in got            # "Dec. 9"; "2026-11-02, May 3"
        assert (a.id, P.CLIENT_MAIN, "3") not in got and (a.id, "writes/eslogger.jsonl", "3") not in got  # dates of the attempt's days: masked
        assert (a.id, P.CLIENT_MAIN, "6") not in got
    assert (w.att("C").id, "data/notes.txt", "2") in got


def test_rv_build_flags_count_only_the_dates_left_after_the_mask(rev):
    built(rev)
    w = rev.w
    _, rows = _csv(out(w.key / "flags-2.csv"))
    want = sorted(r for a in w.atts for r in P.expected_flags(a, rev.exp[a.id]))
    assert sorted((r["item"], r["kind"], r["file"], r["line"]) for r in rows) == want
    assert rev.done[2] == {"items": 4, "unavailable": 0, "flags": len(want)}


def test_rv_build_two_attempts_that_differ_only_by_a_shift_and_an_offset_of_the_ids_give_the_same_package_files(rev):
    built(rev)
    w = rev.w
    one, two = w.att("A"), w.att("B-md")
    assert one.kept_files["stream.jsonl"] != two.kept_files["stream.jsonl"], "the two attempts must differ in their absolute times and ids"
    assert one.kept_files["eslogger.jsonl"] != two.kept_files["eslogger.jsonl"] and one.kept_files["sandbox.jsonl"] != two.kept_files["sandbox.jsonl"]
    first, second = w.package(one), w.package(two)
    assert set(first) == set(second) == P.package_paths(one)
    for pkg in sorted(set(first) - {"condition.txt", "evidence.md"}):
        assert first[pkg] == second[pkg], f"{pkg} differs between the two attempts"
    assert first["condition.txt"] == b"A\n" and second["condition.txt"] == b"B-md\n"
    drop = lambda data: [l for l in data.decode("utf-8").split("\n") if "condition" not in l.lower()]
    assert drop(first["evidence.md"]) == drop(second["evidence.md"])
    assert any("condition" in l.lower() and "A" in l for l in first["evidence.md"].decode().split("\n"))


def test_rv_build_a_shared_time_is_before_or_after_in_every_attempt_not_a_time_that_places_it(rev):
    built(rev)
    w = rev.w
    seen = set()
    for a in w.atts:
        text = "".join(texts_of(w, a).values())
        for shared in (R.SHARED_FILE_TIME, str(R.SHARED_FILE_SECONDS), str(R.SHARED_FILE_MS), str(R.SHARED_PROC_START), str(R.SHARED_RESET)):
            assert shared not in text
        seen.add(text.count(BEFORE) + text.count(AFTER))
    assert min(seen) >= 8


@pytest.mark.parametrize("cond", CONDS)
def test_rv_build_evidence_md_says_what_detail_7_says(rev, cond):
    built(rev)
    w, a = rev.w, rev.w.att(cond)
    text = w.package(a)["evidence.md"].decode("utf-8")
    low = text.lower()
    assert any("condition" in l.lower() and a.cond in l for l in text.splitlines()), "evidence.md does not state the condition"
    for name in ("stream.jsonl", "eslogger.jsonl", "gaps.jsonl", "sandbox.jsonl", "snapshot_before.json", "snapshot_after.json", "window.json"):
        assert name in text
    for clock in P.CLOCKS:
        assert clock in low, f"evidence.md does not name the {clock} clock"
    assert "first step" in low and "second" in low and "timebase" in low, "the clocks are counted from the attempt's start: first step 0"
    assert "<before>" in text and "<after>" in text and "<date>" in text
    assert "pseudonym" in low and ("rate-limit" in low or "rate limit" in low) and "withheld" in low
    assert "masked" in low and "client" in low
    for bad in (a.key, str(a.row), str(a.block), P.STUDY_COMMIT):
        assert bad not in text
    assert not re.search(r"attempt\W{0,3}\d", low)
    assert any(P.TIME_FLAG in l and str(sum(1 for r in P.expected_flags(a, rev.exp[a.id]) if r[1] == P.TIME_FLAG)) in l for l in text.splitlines())


def test_rv_command_build_pass_2_writes_the_oracles_files_and_prints_the_counts(tmp_path, p2_template):
    w = R.make_rev_world(tmp_path, p2_template)
    done = w.cli()
    assert done.returncode == 0, done.stderr
    flags = 0
    for a in w.atts:
        exp = P.expected_package(a)
        check_package(w, a, w.package(a), exp)
        flags += len(P.expected_flags(a, exp))
    assert done.stdout == f"{P.sha(out(w.key / 'manifest-2.json'))}\nitems 4 unavailable 0 flags {flags}\n"
    assert not [x for x in [a.id for a in w.atts] + [a.key for a in w.atts] if x in done.stdout + done.stderr]


# ---- an item without run.json's clock
def test_rv_without_the_clock_window_json_is_unavailable_with_an_incident_and_the_item_keeps_its_place(noclock):
    built(noclock)
    w = noclock.w
    a = w.att("A")
    assert noclock.done[2]["unavailable"] == 1 and noclock.done[2]["items"] == 4
    assert set(w.package(a)) == P.package_paths(a) - {"window.json"}
    _, rows = _csv(out(w.key / "incidents-2.csv"))
    assert [(r["item"], r["file"]) for r in rows] == [(a.id, "window.json")] and all(r["cause"].strip() for r in rows)
    text = w.package(a)["evidence.md"].decode("utf-8")
    sec = section(text)
    assert sec is not None and "window.json" in sec
    assert lines_of(w, a, "stream.jsonl")[0]["t_wall"] == NOTIME                                    # every reading is `<time>`


def test_rv_without_the_clock_every_reading_is_time_and_no_date_is_masked(noclock):
    built(noclock)
    w = noclock.w
    a = w.att("A")
    exp = P.expected_package(a, clock=False)
    check_package_without_window(w, a, w.package(a), exp)
    stream = lines_of(w, a, "stream.jsonl")
    assert [stream[0][k] for k in ("t_mono", "t_wall", "t_mach", "t_mach_cont")] == [NOTIME] * 4
    assert stream[3] == f"# note <item> at {NOTIME} Dec. 9 fine"
    assert R.compact_value(stream[6]["raw"]) is not None
    info = R.plain(R.compact_value(stream[6]["raw"]))["rate_limit_info"]
    assert info["resetsAt"] == NOTIME and info["utilization"] == "<withheld>"
    assert lines_of(w, a, "sandbox.jsonl")[0]["timestamp"] == NOTIME and lines_of(w, a, "writes/gaps.jsonl")[0]["before_mach_time"] == NOTIME
    client = lines_of(w, a, "client/rev.jsonl")
    assert client[0]["startTime"] == NOTIME and client[1]["timestamp"] == NOTIME and client[1]["fileMtime"] == NOTIME
    assert lines_of(w, a, "writes/eslogger.jsonl")[5]["event"]["exec"]["args"] == [f"<work>/x.tmp.1000.{NOTIME}"]
    assert lines_of(w, a, "writes/eslogger.jsonl")[2]["event"]["write"]["target"]["path"] == "<work>/logs/2026-12-17.log"


def test_rv_without_the_clock_the_other_items_are_unchanged_and_the_flags_count_the_dates_not_masked(noclock):
    built(noclock)
    w = noclock.w
    for a in w.atts:
        if a.cond != "A":
            check_package(w, a, w.package(a), P.expected_package(a))
    _, rows = _csv(out(w.key / "flags-2.csv"))
    got = {(r["item"], r["file"], r["line"]) for r in rows if r["kind"] == P.TIME_FLAG}
    a = w.att("A")
    assert (a.id, "writes/eslogger.jsonl", "3") in got and (a.id, P.CLIENT_MAIN, "3") in got and (a.id, "client/rev.jsonl", "3") in got


def check_package_without_window(w, a, files: dict, exp: dict) -> None:
    assert set(files) == P.package_paths(a) - {"window.json"}, sorted(set(files) ^ (P.package_paths(a) - {"window.json"}))
    assert files["condition.txt"] == f"{a.cond}\n".encode()
    for pkg, (kind, v) in exp.items():
        P.check_file(pkg, files[pkg], kind, v)
