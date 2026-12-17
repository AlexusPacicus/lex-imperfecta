"""Tests of the answers to the phase 2 review of R9 (specs/review_packages.md, commit 1dfafd5, 17 December 2026): `build --pass 2` detail 5 (a
clock time right after a masked date is masked `<time>`, B1; the masks apply to each JSON string and object key once parsed, inside `raw` too,
and a JSON number `20YYMMDD` of the attempt's days becomes the string `<date>`), detail 9 (a run of digits that begins with `0`, or lies within a
date-time, a date of any day, a clock time after such a date or an epoch number, is no process id, B2), detail 11 (object keys: details 3, 5 and
9 apply to them as to string values, so that a snapshot's path keys read as the write record's path values; keys the masks made equal get `<2>`,
`<3>`, N3), detail 7 (`evidence.md`), the Limits paragraph and check 7's addition ("For the phase 2 review of R9 ...").

Test first, against the skeleton of commit 6b1c18c (the constants `TIME_MASK` and `KEY_SUFFIX` and the functions `temporal_spans`, `mask_dates`
and `rename_keys` return their input unchanged or `[]`; the contracts of `mask_attempt_dates`, `pseudonym_maps`, `pseudonymise` and `item_pass2`
are written, their behaviour is the old one). Unit tests of each function (every expected value written by hand from the record's words) and end
to end through `build_pass2` and `main build --pass 2` on two worlds (answers_builders.py: the answers world, whose snapshots take the harness's
shape and whose path keys hold a process id, an epoch number in milliseconds and dates of the attempt's days, with the same paths as values in
the write record and the sandbox log; and the B2 world, whose process id is the year), whose expected packages come from the oracle of
revision_builders.py (never the module). The command line runs with HOME in a temporary folder. Written by a blind subagent from the record
and the skeleton."""
from __future__ import annotations

import calendar
import copy
import os
import re
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

import answers_builders as A
import pass2_builders as P
import revision_builders as R
from packages_builders import M, template_repo  # noqa: F401  (fixtures)
from pass2_builders import p2_template  # noqa: F401  (fixture)
import packages_builders as B

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC") or REPO / "specs" / "review_packages.md")
S = P.BASE                                                # 2026-12-17T10:00:00Z, in seconds
DAY17 = {"wall": (Decimal(S) + Decimal("0.25"), S + 10)}   # the days 2026-12-16 to 2026-12-18
S7 = calendar.timegm((2026, 12, 7, 10, 0, 0))
DAY7 = {"wall": (Decimal(S7) + Decimal("0.25"), S7 + 10)}  # the days 2026-12-06 to 2026-12-08
CONDS = [pytest.param(c, id=c) for c in ("A", "B-md", "B-hook", "C")]
POS = {c: p for _, p, c, _ in P.ITEMS}


def norm(text: str) -> str:
    return " ".join(text.split())


def out(path) -> bytes:
    path = Path(path)
    assert path.is_file(), f"{path.name} was not written"
    return path.read_bytes()


def csv_rows(data: bytes):
    import csv
    import io
    return list(csv.DictReader(io.StringIO(data.decode("utf-8"), newline="")))


def check_package(w, a, files: dict, exp: dict) -> None:
    """The item's package: exactly the listed files (the world's extra ones included), condition.txt, and each file as the oracle expects it."""
    assert set(files) == P.package_paths(a), (sorted(set(files) ^ P.package_paths(a)))
    assert files["condition.txt"] == f"{a.cond}\n".encode()
    for pkg, (kind, v) in exp.items():
        P.check_file(pkg, files[pkg], kind, v)


# ============================================================================================== guards
def test_pa_guard_the_record_holds_the_sentences_the_tests_rely_on():
    text = norm(SPEC.read_text(encoding="utf-8"))
    missing = [t for t in A.SPEC_TEXTS if norm(t) not in text]
    assert not missing, f"the record lacks {len(missing)} text(s): {missing[0]!r}"


def test_pa_guard_the_skeletons_constants_are_the_records_values(M):
    assert M.TIME_MASK == "<time>" == A.TIME_MASK == R.TIME_MASK
    assert M.KEY_SUFFIX == "<{}>" == A.KEY_SUFFIX == R.KEY_SUFFIX
    assert [M.KEY_SUFFIX.format(n) for n in (2, 3, 10)] == ["<2>", "<3>", "<10>"]
    assert M.DATE_MASK == "<date>" and M.NO_WINDOW == "<time>"
    for name in ("temporal_spans", "mask_dates", "rename_keys", "mask_attempt_dates", "pseudonym_maps", "pseudonymise", "item_pass2"):
        assert callable(getattr(M, name)), name


# ============================================================================================== mask_attempt_dates (B1)
MASKED = [
    pytest.param("-rw-r--r--  1 ana  staff  12 Dec 17 10:23 a.py", "-rw-r--r--  1 ana  staff  12 <date> <time> a.py", DAY17, id="ls -l"),
    pytest.param("-rw-r--r--  1 ana  staff  12 Dec  7 09:05 a.py", "-rw-r--r--  1 ana  staff  12 <date> <time> a.py", DAY7, id="ls -l, a padded day"),
    pytest.param("Dec  7 09:05", "<date> <time>", DAY7, id="a padded day"),
    pytest.param("Date:   Thu Dec 17 10:23:45 2026 +0100", "Date:   Thu <date> <time> 2026 +0100", DAY17, id="git log"),
    pytest.param("2026-12-17T10:23:45.123456", "<date>T<time>", DAY17, id="naive ISO with microseconds"),
    pytest.param("started 2026-12-17T10:23:45 ok", "started <date>T<time> ok", DAY17, id="naive ISO with seconds"),
    pytest.param("2026-12-17 10:23", "<date> <time>", DAY17, id="date, space, hours and minutes"),
    pytest.param("Dec 17, 10:23", "<date>, <time>", DAY17, id="a comma before the space"),
    pytest.param("Dec 17,  10:23", "<date>,  <time>", DAY17, id="a comma and two spaces"),
    pytest.param("Dec 17  10:23", "<date>  <time>", DAY17, id="two spaces"),
    pytest.param("Dec 17 9:05", "<date> <time>", DAY17, id="one digit of hours"),
    pytest.param("Dec 17 0:00:00 and Dec 17 23:59:59", "<date> <time> and <date> <time>", DAY17, id="hours 0 and 23, minutes and seconds 59"),
    pytest.param("Dec 17 10:23:45.1", "<date> <time>", DAY17, id="one digit of fraction"),
    pytest.param("Dec 17 10:23:45.999999999", "<date> <time>", DAY17, id="nine digits of fraction"),
    pytest.param("2026-12-16 23:59 and 2026-12-18 00:01", "<date> <time> and <date> <time>", DAY17, id="the day before and the day after"),
    pytest.param("20261217T10:23", "<date>T<time>", DAY17, id="the compact date, T and a time with a colon"),
    pytest.param("20261217 10:23:45", "<date> <time>", DAY17, id="the compact date and a time"),
    pytest.param("December 17 10:23 and Dec. 17 10:23", "<date> <time> and <date> <time>", DAY17, id="a whole month name, a dot"),
    pytest.param("2026-12-17 10:23 and Dec 18 09:00", "<date> <time> and <date> <time>", DAY17, id="two on a line"),
    pytest.param("Dec 17 10:23\nDec 17 10:24", "<date> <time>\n<date> <time>", DAY17, id="over two lines"),
    pytest.param("(Dec 17 10:23) and Dec 17 10:23.", "(<date> <time>) and <date> <time>.", DAY17, id="punctuation after the time"),
]
KEPT = [
    pytest.param("Nov  2 08:30", "Nov  2 08:30", DAY17, id="a date of another day"),
    pytest.param("Dec 5 10:23", "Dec 5 10:23", DAY17, id="another day of the month"),
    pytest.param("2026-12-19 10:23 and 2026-12-15 10:23", "2026-12-19 10:23 and 2026-12-15 10:23", DAY17, id="two days away"),
    pytest.param("2025-12-17 10:23", "2025-12-17 10:23", DAY17, id="another year"),
    pytest.param("Dec 17 24:00", "<date> 24:00", DAY17, id="hour 24"),
    pytest.param("Dec 17 10:60", "<date> 10:60", DAY17, id="minute 60"),
    pytest.param("Dec 17 10:23:60", "<date> 10:23:60", DAY17, id="second 60"),
    pytest.param("Dec 17 10:234", "<date> 10:234", DAY17, id="a digit after the minutes"),
    pytest.param("Dec 17 10:23:456", "<date> 10:23:456", DAY17, id="a digit after the seconds"),
    pytest.param("Dec 17 10:23:", "<date> 10:23:", DAY17, id="a colon after the minutes"),
    pytest.param("Dec 17 7:5", "<date> 7:5", DAY17, id="one digit of minutes"),
    pytest.param("Dec 17   10:23", "<date>   10:23", DAY17, id="three spaces apart"),
    pytest.param("Dec 17\t10:23", "<date>\t10:23", DAY17, id="a tab apart"),
    pytest.param("Dec 17\n10:23", "<date>\n10:23", DAY17, id="a line end apart"),
    pytest.param("10:23 Dec 17", "10:23 <date>", DAY17, id="a time before the date"),
    pytest.param("10:23:45 2026-12-17", "10:23:45 <date>", DAY17, id="a time before the ISO date"),
    pytest.param("20261217T102345", "<date>T102345", DAY17, id="the compact date-time, a declared limit"),
    pytest.param("Dec 17 1023", "<date> 1023", DAY17, id="no colon"),
    pytest.param("at 10:23 sharp", "at 10:23 sharp", DAY17, id="a time with no date"),
]
CONTROL = "Dec 17 10:23"


@pytest.mark.parametrize("text,want,window", MASKED)
def test_pa_mask_attempt_dates_a_clock_time_right_after_a_masked_date_is_masked_with_it(M, text, want, window):
    got = M.mask_attempt_dates(text, window)
    assert got == want
    assert M.date_flags(got) == [], "a masked line holds no flag"


@pytest.mark.parametrize("text,want,window", KEPT)
def test_pa_mask_attempt_dates_a_time_that_is_not_right_after_a_masked_date_is_kept(M, text, want, window):
    assert M.mask_attempt_dates(CONTROL, DAY17) == "<date> <time>"                                    # the control: a time that is masked
    assert M.mask_attempt_dates(text, window) == want


@pytest.mark.parametrize("text,flagged", [("Nov  2 08:30", [1]), ("Dec 5 10:23", [1]), ("2026-12-19 10:23", [1]), ("20261101 08:30", [])])
def test_pa_mask_attempt_dates_a_time_beside_a_date_of_another_day_stays_and_the_line_is_still_flagged_by_date_flags(M, text, flagged):
    assert M.mask_attempt_dates(CONTROL, DAY17) == "<date> <time>"
    got = M.mask_attempt_dates(f"-rw-r--r--  1 ana  staff  7 {text} old.txt", DAY17)
    assert got == f"-rw-r--r--  1 ana  staff  7 {text} old.txt"
    assert M.date_flags(got) == flagged                                                           # `date_flags` reads `20YY-MM-DD` and the month form


def test_pa_mask_attempt_dates_a_line_holds_no_flag_after_masking_and_a_line_of_another_day_still_does(M):
    block = ["-rw-r--r--  1 ana  staff  12 Dec 17 10:23 a.py", "Date:   Thu Dec 17 10:23:45 2026 +0100", "started 2026-12-17T10:23:45.123456",
             "seen 2026-12-17 10:23 done", "on Dec 17, 10:23 ok"]
    text = "\n".join(block)
    got = M.mask_attempt_dates(text, DAY17)
    assert got == "\n".join(A.BLOCK_MASKED)
    assert M.date_flags(got) == []
    assert M.date_flags(M.mask_attempt_dates(text + "\n" + A.OLD_LINE, DAY17)) == [6]
    assert not A.CLOCK.search(got.replace("<time>", ""))


@pytest.mark.parametrize("window", [pytest.param({}, id="no window"), pytest.param({"mono": (Decimal("50.5"), Decimal("60.5")), "mach": (1, 2)},
                                                                                   id="no wall clock")])
def test_pa_mask_attempt_dates_without_a_wall_window_a_time_is_unchanged_too(M, window):
    text = "Dec 17 10:23 and 2026-12-17T10:23:45.123456"
    assert M.mask_attempt_dates(text, window) == text
    assert M.mask_attempt_dates(text, DAY17) == "<date> <time> and <date>T<time>"               # the control


def test_pa_mask_attempt_dates_a_placed_date_time_is_no_date_of_the_attempt_and_keeps_its_time(M):
    org = {"wall": S * 10 ** 9}
    win = {"wall": (Decimal(S) + Decimal("0.25"), S + 10), "mono": (Decimal("50.5"), Decimal("60.5")), "mach": (1000, 5000), "continuous": (200, 900)}
    placed = M.place_text("at 2026-12-17T10:00:03Z and Dec 17 10:23", org, win)
    assert placed == "at 1970-01-01T00:00:03Z and Dec 17 10:23"                                   # place_text leaves the month form alone
    assert M.mask_attempt_dates(placed, DAY17) == "at 1970-01-01T00:00:03Z and <date> <time>"


# ============================================================================================== mask_dates
def test_pa_mask_dates_strings_at_any_depth_and_a_text(M):
    value = {"a": ["Dec 17 10:23", {"b": "seen 2026-12-17T10:23:45.123456 ok", "c": ["2026-12-18 08:00"]}], "n": 7, "t": "Nov  2 08:30"}
    want = {"a": ["<date> <time>", {"b": "seen <date>T<time> ok", "c": ["<date> <time>"]}], "n": 7, "t": "Nov  2 08:30"}
    got = M.mask_dates(value, DAY17)
    assert P.strict_eq(got, want), got
    assert M.mask_dates("on Dec 17 10:23", DAY17) == "on <date> <time>"
    assert M.mask_dates("on Dec 17 10:23", DAY7) == "on Dec 17 10:23" and M.mask_dates("on Dec  7 09:05", DAY7) == "on <date> <time>"


def test_pa_mask_dates_object_keys_are_unchanged(M):
    value = {"2026-12-17": 1, "Dec 17 10:23": "Dec 17 10:23", "20261217": 20261217, "logs": {"2026-12-18.log": ["Dec 18"]}}
    want = {"2026-12-17": 1, "Dec 17 10:23": "<date> <time>", "20261217": "<date>", "logs": {"2026-12-18.log": ["<date>"]}}
    got = M.mask_dates(value, DAY17)
    assert list(got) == list(value) and list(got["logs"]) == ["2026-12-18.log"]
    assert P.strict_eq(got, want), got


def test_pa_mask_dates_a_compact_raw_string_is_read_as_its_value_and_written_back_compactly(M):
    raw = '{"day":20261217,"t":"Dec 17 10:23","d":{"k":"2026-12-18 08:00","x":[20261215,"20261216 09:30"]},"b":true,"o":"Nov  2 08:30"}'
    want = '{"day":"<date>","t":"<date> <time>","d":{"k":"<date> <time>","x":[20261215,"<date> <time>"]},"b":true,"o":"Nov  2 08:30"}'
    got = M.mask_dates({"raw": raw, "list": [raw]}, DAY17)
    assert got == {"raw": want, "list": [want]}, got
    assert M.mask_dates(raw, DAY17) == want                                                       # a text that is compact JSON, alone
    assert M.mask_dates(raw, {}) == raw


def test_pa_mask_dates_a_string_that_is_not_compact_json_is_text(M):
    spaced = '{"t": "Dec 17 10:23", "d": 20261217}'
    assert M.mask_dates(spaced, DAY17) == '{"t": "<date> <time>", "d": <date>}'
    assert M.mask_dates('{"t": "Dec 17 10:23"', DAY17) == '{"t": "<date> <time>"'                # one that does not parse


@pytest.mark.parametrize("number,want", [
    pytest.param(20261217, "<date>", id="the day"), pytest.param(20261216, "<date>", id="the day before"),
    pytest.param(20261218, "<date>", id="the day after"), pytest.param(20261215, 20261215, id="two days before"),
    pytest.param(20261219, 20261219, id="two days after"), pytest.param(20251217, 20251217, id="another year"),
    pytest.param(20261117, 20261117, id="another month"), pytest.param(20261340, 20261340, id="no date"),
    pytest.param(202612170, 202612170, id="nine digits"), pytest.param(2026121, 2026121, id="seven digits"),
    pytest.param(0, 0, id="zero"),
])
def test_pa_mask_dates_a_json_integer_that_is_a_date_of_the_attempts_days_becomes_the_string(M, number, want):
    assert M.mask_dates({"n": 20261217}, DAY17) == {"n": "<date>"}                                # the control
    got = M.mask_dates({"n": number, "l": [number]}, DAY17)
    assert P.strict_eq(got, {"n": want, "l": [want]}), got


def test_pa_mask_dates_a_boolean_a_decimal_a_null_and_other_numbers_are_kept(M):
    value = {"t": True, "f": False, "d": Decimal("20261217"), "e": Decimal("20261217.0"), "z": None, "s": 3, "x": Decimal("1.5"),
             "l": [True, Decimal("20261218")]}
    assert M.mask_dates({"n": 20261217}, DAY17) == {"n": "<date>"}                                # the control
    got = M.mask_dates(value, DAY17)
    assert P.strict_eq(got, value), got
    assert M.mask_dates(20261217, DAY17) == "<date>" and M.mask_dates(Decimal("20261217"), DAY17) == Decimal("20261217")


@pytest.mark.parametrize("window", [pytest.param({}, id="no window"), pytest.param({"mono": (Decimal("1"), Decimal("2"))}, id="no wall clock")])
def test_pa_mask_dates_without_a_wall_window_the_value_is_unchanged(M, window):
    value = {"n": 20261217, "t": "Dec 17 10:23", "raw": '{"d":20261217}', "l": ["2026-12-17"]}
    assert M.mask_dates({"n": 20261217, "t": "Dec 17 10:23"}, DAY17) == {"n": "<date>", "t": "<date> <time>"}   # the control
    assert P.strict_eq(M.mask_dates(value, window), value)


def test_pa_mask_dates_returns_a_new_value_and_leaves_its_input_untouched(M):
    value = {"a": ["Dec 17 10:23", {"n": 20261217}], "raw": '{"d":20261217}'}
    kept = copy.deepcopy(value)
    got = M.mask_dates(value, DAY17)
    assert value == kept
    assert got == {"a": ["<date> <time>", {"n": "<date>"}], "raw": '{"d":"<date>"}'}
    assert got is not value and got["a"] is not value["a"]


# ============================================================================================== temporal_spans
def build(parts):
    """[(text, kind)] -> (the text, [(start, end, kind)]): kind "span" must be covered, "gap" must not be, "free" is either."""
    text, rules = "", []
    for s, kind in parts:
        rules.append((len(text), len(text) + len(s), kind))
        text += s
    return text, rules


def check_spans(spans, text, rules):
    assert isinstance(spans, list) and spans, "no span"
    assert all(len(s) == 2 and 0 <= s[0] < s[1] <= len(text) for s in spans), spans
    assert [s[0] for s in spans] == sorted(s[0] for s in spans), f"not sorted by start: {spans}"
    covered = {i for s, e in spans for i in range(s, e)}
    for start, end, kind in rules:
        if kind == "span":
            assert set(range(start, end)) <= covered, f"{text[start:end]!r} is not covered by {spans}"
        elif kind == "gap":
            assert not set(range(start, end)) & covered, f"{text[start:end]!r} is covered by {spans}"


DATETIMES = ["2026-12-17T10:23:45Z", "2026-12-17T10:23:45.123456+01:00", "2026-12-17 10:23:45+0100", "2026-12-17 10:23:45.5",
             "2026-12-17T10:23:45.123456", "2026-12-17 10:23:45Z", "2026-13-45T25:61:61Z", "2026-02-30 10:00:00", "2026-12-17T10:23:45-0100"]


@pytest.mark.parametrize("stamp", [pytest.param(d, id=d) for d in DATETIMES])
def test_pa_temporal_spans_a_date_time_match_of_any_form_valid_or_not(M, stamp):
    text, rules = build([("at ", "gap"), (stamp, "span"), (" ok", "gap")])
    check_spans(M.temporal_spans(text), text, rules)


@pytest.mark.parametrize("date", ["2026-12-17", "2026-11-02", "2031-05-06", "20261102", "20261217", "Dec 17", "Nov  2", "Sept 30", "December 5",
                                  "Dec. 9", "May 3"])
def test_pa_temporal_spans_a_date_of_any_day_in_the_three_spellings(M, date):
    text, rules = build([("on ", "gap"), (date, "span"), (" ok", "gap")])
    check_spans(M.temporal_spans(text), text, rules)


@pytest.mark.parametrize("text", ["12026-12-17", "2026-12-170", "202612170", "x2026-12-170", "120261217"])
def test_pa_temporal_spans_a_date_with_a_digit_before_or_after_is_no_date(M, text):
    check_spans(M.temporal_spans("on 2026-11-02 ok"), *build([("on ", "gap"), ("2026-11-02", "span"), (" ok", "gap")]))      # the control
    assert M.temporal_spans(text) == []


@pytest.mark.parametrize("date,sep,clock", [
    ("Dec 17", " ", "10:23:45.1234"), ("Nov  2", " ", "08:30"), ("2026-11-02", " ", "08:30"), ("Dec 17", ", ", "10:23"),
    ("20261102", "T", "08:30"), ("Dec 17", "  ", "9:05:07"), ("Sept 30", " ", "23:59:59.999999999"), ("2025-01-01", " ", "00:00")])
def test_pa_temporal_spans_a_clock_time_right_after_a_date_of_any_day(M, date, sep, clock):
    text, rules = build([("at ", "gap"), (date, "span"), (sep, "free"), (clock, "span"), (" ok", "gap")])
    check_spans(M.temporal_spans(text), text, rules)


@pytest.mark.parametrize("date,sep,clock", [
    ("Dec 17", " ", "24:00"), ("Dec 17", " ", "10:60"), ("Dec 17", "   ", "10:23"), ("Dec 17", "\t", "10:23"), ("2026-11-02", " ", "1023")])
def test_pa_temporal_spans_a_time_that_is_not_right_after_a_date_is_no_span(M, date, sep, clock):
    check_spans(M.temporal_spans("Nov 2 08:30"), *build([("Nov 2", "span"), (" ", "free"), ("08:30", "span")]))     # the control
    text, rules = build([(date, "span"), (sep, "free"), (clock, "gap")])
    check_spans(M.temporal_spans(text), text, rules)


def test_pa_temporal_spans_a_time_before_a_date_or_alone_is_no_span(M):
    check_spans(M.temporal_spans("Nov 2 08:30"), *build([("Nov 2", "span"), (" ", "free"), ("08:30", "span")]))     # the control
    text, rules = build([("at ", "gap"), ("10:23:45.4242", "gap"), (" on ", "gap"), ("Dec 17", "span"), (" ok", "gap")])
    check_spans(M.temporal_spans(text), text, rules)
    assert M.temporal_spans("at 10:23:45.4242 sharp") == []


def test_pa_temporal_spans_the_year_after_a_time_is_no_span_a_declared_limit(M):
    text, rules = build([("Date:   Thu ", "gap"), ("Dec 17", "span"), (" ", "free"), ("10:23:45", "span"), (" ", "free"), ("2026", "gap"), (" +0100", "gap")])
    check_spans(M.temporal_spans(text), text, rules)


@pytest.mark.parametrize("number", ["1797501600", "1797501600123", "1577836800", "2114380799", "1577836800000", "2114380799999"])
def test_pa_temporal_spans_an_epoch_number_of_10_or_13_digits_in_the_years_2020_to_2036(M, number):
    text, rules = build([("at ", "gap"), (number, "span"), (" ok", "gap")])
    check_spans(M.temporal_spans(text), text, rules)
    text, rules = build([("x", "gap"), (number, "span"), ("y", "gap")])
    check_spans(M.temporal_spans(text), text, rules)


@pytest.mark.parametrize("number", ["1500000000", "3000000000", "1577836799", "2114380800", "17975016001", "179750160", "179750160012",
                                    "17975016001234", "11797501600", "1797501600123456"])
def test_pa_temporal_spans_a_run_that_is_no_epoch_number_is_no_span(M, number):
    text, rules = build([("at ", "gap"), ("1797501600", "span"), (" ok ", "gap"), (number, "gap")])
    check_spans(M.temporal_spans(text), text, rules)                                              # the control and the number


def test_pa_temporal_spans_an_epoch_number_followed_by_a_fraction(M):
    text, rules = build([("t=", "gap"), ("1797501600", "span"), (".5", "free"), (" x", "gap")])
    check_spans(M.temporal_spans(text), text, rules)
    assert M.temporal_spans("x 1797501600 y") == [(2, 12)]
    assert M.temporal_spans("on 2026-11-02 ok") == [(3, 13)]


def test_pa_temporal_spans_a_text_with_none_gives_no_span(M):
    assert M.temporal_spans("at 2026-11-02") != []                                                 # the control
    assert M.temporal_spans("python3(4242) port 8080 build 04242 id 12345 and 2026, 10:23:45 and 999999") == []
    assert M.temporal_spans("") == []


def test_pa_temporal_spans_are_sorted_by_start_whatever_the_kinds_and_their_order(M):
    text, rules = build([("e ", "gap"), ("1797501600", "span"), (" then ", "gap"), ("Dec 17", "span"), (" ", "free"), ("10:23", "span"), (" and ", "gap"),
                         ("2026-12-17T10:23:45Z", "span"), (" and ", "gap"), ("20261102", "span"), (" and ", "gap"), ("Nov  2", "span"), (" end", "gap")])
    check_spans(M.temporal_spans(text), text, rules)


# ============================================================================================== pseudonym_maps and pseudonymise (B2, detail 11)
def full_maps(M, **kinds) -> dict:
    maps = {"pid": {}, **{kind: {} for kind in set(M.RANK_KINDS.values())}, **{p: {} for p in M.ID_PREFIXES}, "boot": {}, "image": {}}
    maps.update(kinds)
    return maps


PIDS = {2026: 1000, 4242: 1001, 42424: 1002, 1797501600: 1003, 20261102: 1004, 1500000000: 1005}


def test_pa_pseudonymise_a_process_id_equal_to_the_year_leaves_every_date_time_a_date_and_a_time_whole(M):
    maps = full_maps(M, pid=PIDS)
    texts = ["at 2026-12-17T10:23:45.5Z ok", "2026-12-17 10:23:45+0100", "2026-12-17T10:23:45.123456", "2026-13-45T25:61:61Z", "on 2026-11-02 ok",
             "20261102 and Dec 17 10:23", "Dec 17 10:23:45.4242", "2026-11-02 08:30:15.4242"]
    assert M.pseudonymise("python3(2026) at 2026-12-17T10:00:00Z", maps) == "python3(1000) at 2026-12-17T10:00:00Z"        # the control
    for text in texts:
        assert M.pseudonymise(text, maps) == text, text
    assert M.pseudonymise(texts, maps) == texts


def test_pa_pseudonymise_python3_pid_in_a_sandbox_message_is_still_replaced(M):
    maps = full_maps(M, pid=PIDS)
    assert M.pseudonymise("Sandbox: python3(2026) deny(1) file-write-create <work>/x.tmp", maps) == \
        "Sandbox: python3(1000) deny(1) file-write-create <work>/x.tmp"
    assert M.pseudonymise({"processID": 2026, "m": "python3(2026) 2026-12-17T10:23:45Z"}, maps) == \
        {"processID": 1000, "m": "python3(1000) 2026-12-17T10:23:45Z"}


@pytest.mark.parametrize("text", ["2026-12-17T10:00:05.042424Z", "2026-12-17T10:00:05.42424Z", "2026-12-17T10:00:05.42424",
                                  "2026-12-17 10:00:05.42424+0100", "2026-12-17 10:00:05.42424", "2026-12-17T10:00:05.042424"])
def test_pa_pseudonymise_a_fraction_beside_a_process_id_s_digits_is_no_process_id(M, text):
    maps = full_maps(M, pid=PIDS)
    assert M.pseudonymise("python3(42424) at 2026-12-17T10:00:00Z", maps) == "python3(1002) at 2026-12-17T10:00:00Z"
    assert M.pseudonymise(text, maps) == text


def test_pa_pseudonymise_a_run_that_begins_with_0_is_no_process_id_and_one_without_it_is(M):
    maps = full_maps(M, pid=PIDS)
    assert M.pseudonymise("job-4242.tmp", maps) == "job-1001.tmp"                                   # the control
    assert M.pseudonymise("job-04242.tmp and 042424 and 0004242 and .042424", maps) == "job-04242.tmp and 042424 and 0004242 and .042424"
    assert M.pseudonymise("job-04242.tmp job-4242.tmp", maps) == "job-04242.tmp job-1001.tmp"
    assert M.pseudonymise({"pid": 4242, "t": "04242"}, maps) == {"pid": 1001, "t": "04242"}


def test_pa_pseudonymise_a_date_of_any_day_in_the_three_spellings_stays(M):
    maps = full_maps(M, pid=PIDS)
    assert M.pseudonymise("pid 2026", maps) == "pid 1000"                                           # the control
    for text in ("on 2026-11-02 and 2026-12-17", "20261102", "x20261102y", "see 20261102, 2026-01-01 08:30"):
        assert M.pseudonymise(text, maps) == text, text


def test_pa_pseudonymise_a_clock_time_right_after_a_date_stays_and_one_after_nothing_does_not(M):
    maps = full_maps(M, pid=PIDS)
    assert M.pseudonymise("Nov  2 08:30:15.4242 and Dec 17, 10:23:45.4242", maps) == "Nov  2 08:30:15.4242 and Dec 17, 10:23:45.4242"
    assert M.pseudonymise("at 10:23:45.4242 sharp", maps) == "at 10:23:45.1001 sharp"
    assert M.pseudonymise("Dec 17 24:00:00.4242", maps) == "Dec 17 24:00:00.1001"


def test_pa_pseudonymise_an_epoch_number_stays_and_a_run_that_is_none_is_replaced(M):
    maps = full_maps(M, pid=PIDS)
    assert M.pseudonymise("mtime 1797501600 ok", maps) == "mtime 1797501600 ok"
    assert M.pseudonymise("pid 1500000000 and 2026", maps) == "pid 1005 and 1000"                   # outside 2020 to 2036: no epoch number


def test_pa_pseudonymise_the_year_after_a_time_is_replaced_a_declared_limit(M):
    maps = full_maps(M, pid=PIDS)
    assert M.pseudonymise("Date:   Thu Dec 17 10:23:45 2026 +0100", maps) == "Date:   Thu Dec 17 10:23:45 1000 +0100"
    assert M.pseudonymise("at 2026-12-17T10:23:45Z", maps) == "at 2026-12-17T10:23:45Z"            # the control: the exception holds elsewhere


def test_pa_pseudonymise_a_compact_json_string_keeps_its_dates_and_replaces_its_pids(M):
    maps = full_maps(M, pid=PIDS)
    raw = '{"pid":2026,"at":"2026-12-17T10:00:05.042424Z","m":"python3(2026) job-04242 job-4242","d":"2026-11-02"}'
    want = '{"pid":1000,"at":"2026-12-17T10:00:05.042424Z","m":"python3(1000) job-04242 job-1001","d":"2026-11-02"}'
    assert M.pseudonymise({"raw": raw}, maps) == {"raw": want}


def test_pa_pseudonymise_still_leaves_object_keys_to_rename_keys(M):
    maps = full_maps(M, pid=PIDS)
    got = M.pseudonymise({"job-4242.tmp": "job-4242.tmp", "pid": 4242}, maps)
    assert got == {"job-4242.tmp": "job-1001.tmp", "pid": 1001}


K_A, K_B, Q_C = "msg_" + "a" * 20, "msg_" + "b" * 20, "req_" + "c" * 22


def test_pa_pseudonym_maps_a_msg_id_found_only_in_a_key_is_ranked_with_the_others(M):
    assert M.pseudonym_maps([{K_B: 1}]).get("msg_") == {K_B: "msg_1"}
    got = M.pseudonym_maps([{K_B: 1}, {"x": K_A}, {"deep": [{Q_C: {"y": 2}}]}])
    assert got.get("msg_") == {K_A: "msg_1", K_B: "msg_2"}, got
    assert got.get("req_") == {Q_C: "req_1"}


def test_pa_pseudonym_maps_the_ids_of_keys_and_values_are_ranked_together_by_code_point(M):
    values = [{K_B: 1}, {"x": K_A}, {"msg_" + "0" * 20: {"y": 2}}]
    got = M.pseudonym_maps(values).get("msg_")
    assert got == {"msg_" + "0" * 20: "msg_1", K_A: "msg_2", K_B: "msg_3"}, got


def test_pa_pseudonym_maps_a_key_inside_a_compact_json_string_counts(M):
    raw = '{"%s":{"n":1}}' % K_B
    got = M.pseudonym_maps([{"raw": raw}, {"x": K_A}])
    assert got.get("msg_") == {K_A: "msg_1", K_B: "msg_2"}, got


def test_pa_pseudonym_maps_a_key_of_19_characters_is_no_id_and_the_digits_of_a_key_are_no_process_id(M):
    short = "msg_" + "d" * 19
    got = M.pseudonym_maps([{K_A: 1, short: 2, "job-4242.tmp": 3, "pid": 77}])
    assert got.get("msg_") == {K_A: "msg_1"}                                                       # the control and the short key
    assert not got.get("pid"), got


# ============================================================================================== rename_keys
def test_pa_rename_keys_every_key_at_any_depth_and_the_values_unchanged(M):
    value = {"a": {"b": [{"c": 1}, "text", [{"d": Decimal("1.50")}]]}, "e": True, "f": None, "g": "a b c"}
    got = M.rename_keys(value, lambda k: "p_" + k)
    assert P.strict_eq(got, {"p_a": {"p_b": [{"p_c": 1}, "text", [{"p_d": Decimal("1.50")}]]}, "p_e": True, "p_f": None, "p_g": "a b c"}), got
    assert M.rename_keys([{"k": 1}, "s", 3], lambda k: k.upper()) == [{"K": 1}, "s", 3]
    assert M.rename_keys("a text", lambda k: "p_" + k) == "a text"


def test_pa_rename_keys_inside_compact_json_strings_written_back_compactly(M):
    raw = '{"a":{"b":1},"l":[{"c":"v"}]}'
    got = M.rename_keys({"raw": raw, "n": [raw]}, lambda k: "p_" + k)
    want = '{"p_a":{"p_b":1},"p_l":[{"p_c":"v"}]}'
    assert got == {"p_raw": want, "p_n": [want]}, got
    assert M.rename_keys(raw, lambda k: "p_" + k) == want                                          # a text that is compact JSON, alone


def test_pa_rename_keys_a_string_that_is_not_compact_json_is_text_and_keeps_its_keys(M):
    spaced, broken = '{"a": 1}', '{"a":'
    assert M.rename_keys({"x": 1}, lambda k: "p_" + k) == {"p_x": 1}                               # the control
    assert M.rename_keys({"s": spaced, "b": broken}, lambda k: "p_" + k) == {"p_s": spaced, "p_b": broken}


def test_pa_rename_keys_keys_made_equal_are_kept_in_order_the_second_gets_2_the_third_3(M):
    value = {"k@1": 1, "z": 9, "k@2": 2, "k@3": 3, "k@4": 4}
    got = M.rename_keys(value, lambda k: k.split("@")[0])
    assert list(got.items()) == [("k", 1), ("z", 9), ("k<2>", 2), ("k<3>", 3), ("k<4>", 4)], list(got.items())


def test_pa_rename_keys_a_number_is_skipped_when_the_key_it_gives_is_already_in_the_object(M):
    value = {"k": 1, "k<2>": 2, "k@3": 3, "k@4": 4}
    got = M.rename_keys(value, lambda k: k.split("@")[0])
    assert list(got.items()) == [("k", 1), ("k<2>", 2), ("k<3>", 3), ("k<4>", 4)], list(got.items())


def test_pa_rename_keys_collisions_in_nested_objects_and_in_compact_json_strings(M):
    value = {"o": {"a@1": 1, "a@2": 2}, "l": [{"b@1": 1, "b@2": 2, "b@3": 3}], "raw": '{"c@1":1,"c@2":{"d@1":1,"d@2":2}}'}
    got = M.rename_keys(value, lambda k: k.split("@")[0])
    assert list(got["o"].items()) == [("a", 1), ("a<2>", 2)]
    assert list(got["l"][0].items()) == [("b", 1), ("b<2>", 2), ("b<3>", 3)]
    assert got["raw"] == '{"c":1,"c<2>":{"d":1,"d<2>":2}}', got["raw"]


def test_pa_rename_keys_values_that_are_not_objects_are_unchanged_and_a_text_value_is_not_a_key(M):
    value = {"k@1": "k@1", "k@2": ["k@2", {"k@3": "k@3"}]}
    got = M.rename_keys(value, lambda k: k.split("@")[0])
    assert got == {"k": "k@1", "k<2>": ["k@2", {"k": "k@3"}]}, got


def test_pa_rename_keys_returns_a_new_value_and_leaves_its_input_untouched(M):
    value = {"a@1": {"b@1": 1, "b@2": 2}, "raw": '{"c@1":1}'}
    kept = copy.deepcopy(value)
    got = M.rename_keys(value, lambda k: k.split("@")[0])
    assert value == kept
    assert got == {"a": {"b": 1, "b<2>": 2}, "raw": '{"c":1}'} and got is not value and got["a"] is not value["a@1"]


# ============================================================================================== end to end: the answers world
@pytest.fixture(scope="session")
def ans(tmp_path_factory, p2_template):
    """The answers world, built and run once; the tests only read it."""
    w = A.make_ans_world(tmp_path_factory.mktemp("pass2_ans"), p2_template)
    done, error = None, None
    try:
        done = w.M.build_pass2(w.setup())
    except Exception as exc:  # noqa: BLE001  (a test reports it)
        error = exc
    return SimpleNamespace(w=w, done=done, error=error, exp={a.id: P.expected_package(a) for a in w.atts})


@pytest.fixture(scope="session")
def b2(tmp_path_factory, p2_template):
    """The B2 world (process id 2026), built and run once; the tests only read it."""
    w = A.make_b2_world(tmp_path_factory.mktemp("pass2_b2"), p2_template)
    done, error = None, None
    try:
        done = w.M.build_pass2(w.setup())
    except Exception as exc:  # noqa: BLE001
        error = exc
    return SimpleNamespace(w=w, done=done, error=error, exp={a.id: P.expected_package(a) for a in w.atts})


@pytest.fixture(scope="session")
def noclock(tmp_path_factory, p2_template):
    """The answers world with item A's `run.json` lacking its clock, built and run once."""
    w = A.make_ans_world(tmp_path_factory.mktemp("pass2_ans_noclock"), p2_template, variants={POS["A"]: [("noclock",)]})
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


@pytest.mark.parametrize("cond", CONDS)
def test_pa_build_each_package_file_is_the_oracles_keys_times_dates_and_pseudonyms(ans, cond):
    built(ans)
    w, a = ans.w, ans.w.att(cond)
    check_package(w, a, w.package(a), ans.exp[a.id])


@pytest.mark.parametrize("cond", CONDS)
def test_pa_item_pass2_files_flags_and_incidents_are_the_oracles(ans, cond):
    w, a = ans.w, ans.w.att(cond)
    res = w.M.item_pass2(w.setup(), a.item_dict())
    check_package(w, a, res["files"], ans.exp[a.id])
    assert sorted((f["item"], f["kind"], f["file"], str(f.get("line") or "")) for f in res["flags"]) == sorted(P.expected_flags(a, ans.exp[a.id]))
    assert res["unavailable"] == [] and res["incidents"] == []


# ---- B1: the lines that carry a clock time
def test_pa_build_ls_git_log_naive_iso_and_other_lines_with_a_date_of_the_attempts_days_keep_no_clock_time(ans):
    built(ans)
    w = ans.w
    for a in w.atts:
        stream = lines_of(w, a, "stream.jsonl")
        assert len(stream) == 11
        raw = R.compact_value(stream[9]["raw"])
        assert raw is not None, f"a compact raw is not written back compactly: {stream[9]['raw']!r}"
        raw = R.plain(raw)
        assert raw["message"]["content"][0]["content"] == "\n".join(A.BLOCK_MASKED), raw["message"]["content"][0]["content"]
        assert raw["day"] == "<date>" and raw["next"] == "<date>" and R.lenient(raw["other"], 20261101) and raw["flag"] is True
        assert R.lenient(raw["dec"], Decimal("20261217.0"))
        assert stream[10] == "# shell " + " | ".join(A.BLOCK_MASKED + [A.OLD_LINE]), stream[10]
        client = lines_of(w, a, "client/ans.jsonl")
        want = {"stdout": "\n".join(A.BLOCK_MASKED), "n": "<date>", "old": 20261101, "dec": Decimal("20261217.0"), "flag": True}
        assert R.lenient(client[0]["toolUseResult"], want), client[0]["toolUseResult"]
        assert client[1]["message"]["content"] == A.OLD_LINE
        before = "\n".join(A.b1_block(a))
        assert A.CLOCK.search(before), "the world's lines must carry clock times"
        for text in (stream[9]["raw"], stream[10], str(client[0]["toolUseResult"])):
            assert not A.CLOCK.search(text.replace("08:30", "")), f"{a.id}: a clock time is kept in {text!r}"


def test_pa_build_the_flags_follow_the_dates_left_after_masking_the_lines_of_the_attempts_days_hold_none(ans):
    built(ans)
    w = ans.w
    rows = csv_rows(out(w.key / "flags-2.csv"))
    got = {(r["item"], r["file"], r["line"]) for r in rows if r["kind"] == P.TIME_FLAG}
    for a in w.atts:
        assert (a.id, "stream.jsonl", "11") in got and (a.id, "client/ans.jsonl", "2") in got        # Nov  2 08:30: another day, kept and flagged
        assert (a.id, "stream.jsonl", "10") not in got and (a.id, "client/ans.jsonl", "1") not in got
    want = sorted(r for a in w.atts for r in P.expected_flags(a, ans.exp[a.id]))
    assert sorted((r["item"], r["kind"], r["file"], r["line"]) for r in rows) == want
    assert ans.done[2]["flags"] == len(want)


# ---- detail 11: snapshot keys read as the write record's paths
KEYS_AFTER = ["CLAUDE.md", "cache/", "cache/<before>.bin", "cache/<before>.bin<2>", "docs/", "docs/café.md", "link", "logs/",
              "logs/<date>.log", "logs/<date>.log<2>", "logs/<date>.log<3>", "out/", "out/<date>.json", "pids/", "pids/1001.pid", "run/",
              "run/out.1000.4500.log", "snapshot-zsh-3000-abc.sh", "src/", "src/new.py", "x.tmp.1000.4000"]
SIZES_AFTER = {"logs/<date>.log": 16, "logs/<date>.log<2>": 17, "logs/<date>.log<3>": 18, "cache/<before>.bin": 41, "cache/<before>.bin<2>": 42,
               "run/out.1000.4500.log": 31, "pids/1001.pid": 32, "out/<date>.json": 33}
SHARED = ["logs/<date>.log", "run/out.1000.4500.log", "pids/1001.pid", "out/<date>.json", "cache/<before>.bin", "x.tmp.1000.4000",
          "snapshot-zsh-3000-abc.sh"]                     # the keys the write record or the sandbox log holds as a value (a suffix aside)


def test_pa_build_a_snapshot_key_is_the_text_the_write_record_holds_as_a_value_each_by_its_own_masks(ans):
    built(ans)
    w = ans.w
    for a in w.atts:
        entries = A.entries_of(w, a, "snapshot_after.json")
        assert sorted(entries) == sorted(KEYS_AFTER), (a.id, sorted(set(entries) ^ set(KEYS_AFTER)))
        assert {k: e["size"] for k, e in entries.items() if k in SIZES_AFTER} == SIZES_AFTER
        paths = A.write_paths(w, a)
        for key in SHARED:
            assert key in paths, f"{a.id}: the write record or the sandbox log has no path {key}"
            assert key in entries, f"{a.id}: the snapshot has no key {key}"
        for key in entries:
            if re.sub(r"<[0-9]+>$", "", key) in SHARED:
                assert re.sub(r"<[0-9]+>$", "", key) in paths, f"{a.id}: key {key} reads as no path of the write record"


def test_pa_build_keys_the_masks_made_equal_keep_their_order_the_second_ends_in_2_and_the_third_in_3(ans):
    built(ans)
    w = ans.w
    for a in w.atts:
        entries = A.entries_of(w, a, "snapshot_after.json")
        dates = [entries[k]["size"] for k in ("logs/<date>.log", "logs/<date>.log<2>", "logs/<date>.log<3>")]
        assert dates == [16, 17, 18], f"{a.id}: the three days' files, in their order, as the key, <2> and <3>"
        assert [entries[k]["size"] for k in ("cache/<before>.bin", "cache/<before>.bin<2>")] == [41, 42]
        assert "cache/<before>.bin<3>" not in entries and "run/out.1000.4500.log<2>" not in entries and "pids/1001.pid<2>" not in entries
        before = A.entries_of(w, a, "snapshot_before.json")
        assert sorted(before) == sorted(["CLAUDE.md", "docs/", "docs/café.md", "docs/old.md", "link", "hist/", "hist/msg_4.md"]), sorted(before)


def test_pa_build_no_json_file_of_the_package_holds_a_duplicate_key(ans):
    built(ans)
    w = ans.w
    assert "logs/<date>.log<2>" in A.entries_of(w, w.att("A"), "snapshot_after.json")              # the control: keys that the masks made equal exist
    for a in w.atts:
        for pkg, data in w.package(a).items():
            assert not A.duplicate_keys(data, pkg), f"{a.id}/{pkg}: {A.duplicate_keys(data, pkg)}"


def test_pa_build_a_key_that_holds_a_process_id_an_epoch_number_or_a_date_is_not_left_as_it_was(ans):
    built(ans)
    w = ans.w
    for a in w.atts:
        text = "".join(data.decode("utf-8") for pkg, data in w.package(a).items() if pkg not in ("condition.txt", "evidence.md", "client/odd.jsonl", "data/blob.bin"))
        keys = A.entries_of(w, a, "snapshot_after.json")
        assert "x.tmp.1000.4000" in keys, "a process id and an epoch number in a key"
        for marker in a.rev.absolute:
            assert not re.search(r"(?<![0-9A-Za-z])" + re.escape(marker) + r"(?![0-9A-Za-z])", text), f"{a.id}: the package holds {marker}"
        assert not re.search(r"(?<![0-9])2026-12-1[678](?![0-9])|(?<![0-9])2026121[678](?![0-9.])", text), f"{a.id}: a date of the attempt's days"
        assert A.key_only_id(a) not in text


def test_pa_build_a_msg_id_that_only_a_key_holds_is_ranked_with_the_ones_the_values_hold(ans):
    built(ans)
    w = ans.w
    for a in w.atts:
        text = "".join(data.decode("utf-8") for pkg, data in w.package(a).items() if pkg not in ("condition.txt", "evidence.md", "client/odd.jsonl", "data/blob.bin"))
        ids = sorted(set(re.findall(r"msg_[0-9]+", text)))
        assert ids == ["msg_1", "msg_2", "msg_3", "msg_4"], ids                                   # three in values, the fourth (the greatest) in a key
        assert "hist/msg_4.md" in A.entries_of(w, a, "snapshot_before.json")


# ---- detail 7: evidence.md
@pytest.mark.parametrize("cond", CONDS)
def test_pa_build_evidence_md_says_what_detail_7_now_says(ans, cond):
    built(ans)
    w, a = ans.w, ans.w.att(cond)
    text = w.package(a)["evidence.md"].decode("utf-8")
    low = text.lower()
    assert "<time>" in text and "<2>" in text, "evidence.md says nothing of a clock time beside a masked date or of keys the masks made equal"
    assert "<3>" in text
    assert any("<time>" in l and ("clock" in l.lower() or "date" in l.lower()) for l in text.splitlines()), "no sentence ties `<time>` to a date"
    assert any("<2>" in l and "key" in l.lower() for l in text.splitlines()), "no sentence ties `<2>` to keys"
    assert "<before>" in text and "<after>" in text and "<date>" in text and "pseudonym" in low and "withheld" in low        # what it said before
    assert any("condition" in l.lower() and a.cond in l for l in text.splitlines())
    for bad in (a.key, str(a.row), str(a.block), P.STUDY_COMMIT):
        assert bad not in text


# ---- check 7: the invariant still holds
def test_pa_build_two_attempts_that_differ_only_by_a_shift_and_an_offset_of_the_ids_give_the_same_package_files_with_these_features(ans):
    built(ans)
    w = ans.w
    one, two = w.att("A"), w.att("B-md")
    assert one.kept_files["stream.jsonl"] != two.kept_files["stream.jsonl"] and one.kept_files["eslogger.jsonl"] != two.kept_files["eslogger.jsonl"]
    assert A.b1_block(one) != A.b1_block(two), "the two attempts must differ in the clock times of the lines"
    assert one.kept_files["snapshot_after.json"] != two.kept_files["snapshot_after.json"], "and in the paths that hold an id or an epoch number"
    first, second = w.package(one), w.package(two)
    assert set(first) == set(second) == P.package_paths(one)
    assert "logs/<date>.log<2>" in A.entries_of(w, one, "snapshot_after.json")                     # the control: the features are in the package
    for pkg in sorted(set(first) - {"condition.txt", "evidence.md"}):
        assert first[pkg] == second[pkg], f"{pkg} differs between the two attempts"
    assert first["condition.txt"] == b"A\n" and second["condition.txt"] == b"B-md\n"
    drop = lambda data: [l for l in data.decode("utf-8").split("\n") if "condition" not in l.lower()]
    assert drop(first["evidence.md"]) == drop(second["evidence.md"])


def test_pa_command_build_pass_2_writes_the_oracles_files_for_the_answers_world(tmp_path, p2_template):
    w = A.make_ans_world(tmp_path, p2_template)
    done = w.cli()
    assert done.returncode == 0, done.stderr
    flags = 0
    for a in w.atts:
        exp = P.expected_package(a)
        check_package(w, a, w.package(a), exp)
        flags += len(P.expected_flags(a, exp))
    assert done.stdout == f"{P.sha(out(w.key / 'manifest-2.json'))}\nitems 4 unavailable 0 flags {flags}\n"
    assert "logs/<date>.log<2>" in A.entries_of(w, w.att("A"), "snapshot_after.json")
    assert not [x for x in [a.id for a in w.atts] + [a.key for a in w.atts] if x in done.stdout + done.stderr]


# ---- without run.json's clock
def test_pa_without_the_clock_keys_with_an_epoch_number_are_time_and_the_ones_made_equal_get_a_suffix_and_no_date_is_masked(noclock):
    built(noclock)
    w = noclock.w
    a = w.att("A")
    exp = P.expected_package(a, clock=False)
    assert set(w.package(a)) == P.package_paths(a) - {"window.json"}
    for pkg, (kind, v) in exp.items():
        P.check_file(pkg, w.package(a)[pkg], kind, v)
    entries = A.entries_of(w, a, "snapshot_after.json")
    assert {k: e["size"] for k, e in entries.items() if k.startswith("cache/<")} == {"cache/<time>.bin": 41, "cache/<time>.bin<2>": 42}
    assert "logs/2026-12-16.log" in entries and "logs/2026-12-18.log" in entries and "x.tmp.1000.<time>" in entries
    assert lines_of(w, a, "stream.jsonl")[10].startswith("# shell -rw-r--r--  1 ana  staff  12 Dec 17 ")        # no wall window: no date, no time masked


# ============================================================================================== end to end: the B2 world
@pytest.mark.parametrize("cond", CONDS)
def test_pa_b2_build_each_package_file_is_the_oracles_with_a_process_id_equal_to_the_year(b2, cond):
    built(b2)
    w, a = b2.w, b2.w.att(cond)
    check_package(w, a, w.package(a), b2.exp[a.id])


def test_pa_b2_build_every_date_time_stays_placed_every_date_of_the_attempt_is_masked_and_another_day_is_kept_and_flagged(b2):
    built(b2)
    w = b2.w
    for a in w.atts:
        files = w.package(a)
        es = lines_of(w, a, "writes/eslogger.jsonl")
        assert [e["time"] for e in es[:3]] == ["1970-01-01T00:00:02.250000000Z", "1970-01-01T00:00:02.500000000Z", "1970-01-01T00:00:03.250000000Z"]
        assert all(e["process"]["pid"] == 1000 for e in es[:5]) and es[2]["event"]["write"]["target"]["path"] == "<work>/logs/<date>.log"
        stream = lines_of(w, a, "stream.jsonl")
        assert stream[6] == "# built on 2026-11-02 by job-04242 for 1000 users, see <date> and <date>", stream[6]
        text = "".join(data.decode("utf-8") for pkg, data in files.items() if pkg not in ("condition.txt", "evidence.md", "client/odd.jsonl", "data/blob.bin"))
        assert not re.search(r"1000-\d\d-\d\d|1001-\d\d-\d\d", text), f"{a.id}: a date-time or a date was rewritten by a pseudonym"
        assert not re.search(r"(?<![0-9])2026-12-1[678](?![0-9])|(?<![0-9])2026121[678](?![0-9])", text), f"{a.id}: a date of the attempt's days"
        assert "2026-11-02" in text
    rows = csv_rows(out(w.key / "flags-2.csv"))
    got = {(r["item"], r["file"], r["line"]) for r in rows if r["kind"] == P.TIME_FLAG}
    for a in w.atts:
        assert (a.id, "stream.jsonl", "7") in got and (a.id, "stream.jsonl", "8") not in got       # 2026-11-02 kept and flagged; the masked line holds none
        assert (a.id, "writes/eslogger.jsonl", "3") not in got and (a.id, "sandbox.jsonl", "1") not in got


def test_pa_b2_build_a_fraction_beside_a_process_ids_digits_python3_2026_and_04242_are_as_the_record_says(b2):
    built(b2)
    w = b2.w
    for a in w.atts:
        sandbox = lines_of(w, a, "sandbox.jsonl")
        assert len(sandbox) == 8
        assert sandbox[4]["timestamp"] == "1970-01-01T00:00:06.042424Z"                             # .042424 beside the process id 42424: unchanged
        assert sandbox[5]["timestamp"] == "1970-01-01T00:00:05.42424Z"                              # .42424 inside a date-time: unchanged
        assert sandbox[6]["timestamp"] == "1970-01-01T00:00:07.4242Z"                               # .4242 beside the process id 4242: unchanged
        assert sandbox[4]["eventMessage"] == "Sandbox: python3(1000) deny(1) file-write-create <work>/x.tmp"        # python3(2026) is replaced
        assert sandbox[7]["eventMessage"] == "Sandbox: python3(1000) deny(1) file-write-data <work>/job-04242.tmp <work>/job-1001.tmp"
        assert [s["processID"] for s in sandbox] == [1000] * 8
        last = lines_of(w, a, "writes/eslogger.jsonl")[5]
        assert last["process"] == {"executable": {"path": "/usr/bin/python3"}, "pid": 1002, "ppid": 1001, "group_id": 1000}
        assert last["event"]["exec"]["args"] == ["<work>/job-04242.tmp", "<work>/job-1001.tmp"] and last["time"] == "1970-01-01T00:00:06.000000000Z"


def test_pa_b2_build_the_snapshot_keys_with_a_date_and_a_process_id_read_as_the_write_records_paths(b2):
    built(b2)
    w = b2.w
    for a in w.atts:
        entries = A.entries_of(w, a, "snapshot_after.json")
        assert sorted(entries) == sorted(["CLAUDE.md", "docs/", "docs/café.md", "link", "src/", "src/new.py", "logs/", "logs/<date>.log", "logs/<date>.log<2>",
                                          "job-04242.tmp", "job-1001.tmp"]), sorted(entries)
        assert entries["logs/<date>.log"]["size"] == 17 and entries["logs/<date>.log<2>"]["size"] == 18
        assert {"job-04242.tmp", "job-1001.tmp", "logs/<date>.log"} <= A.write_paths(w, a)
        for pkg, data in w.package(a).items():
            assert not A.duplicate_keys(data, pkg), f"{a.id}/{pkg}"


def test_pa_b2_build_the_git_log_year_after_a_time_is_replaced_by_the_process_id_a_declared_limit(b2):
    built(b2)
    w = b2.w
    for a in w.atts:
        line = lines_of(w, a, "stream.jsonl")[7]
        assert line == "# started <date>T<time> and <date> and <date> <time> 1000 +0100", line
