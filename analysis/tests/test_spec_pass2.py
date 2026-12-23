"""Tests of specs/review_packages.md for analysis/review_packages.py, the `build --pass 2` command: R9 and its detail (items 1-8), R1
and R2 as they apply to it (roots by real path; exit 2 and nothing written on an uncommitted change under `analysis/` or
`protocol/schedule.csv`, a root out of place, or an output that exists; terminal output limited to counts, hashes and refusals), I1
(nothing in the kept root or the repository changes; the audit database is read from a copy), R10's `lock` detail 7 as far as pass 2
relies on it (refused when lock 1 does not hold), `build --pass 1` details 1, 4 and 9 as far as pass 2 refers to them (the key's
commitment, the first three masking steps, lines counted by LF) and the parts of verification checks 3, 5, 6 and 7 that concern pass 2.
Test first: written from the record and the interface skeleton, before any implementation. Every test builds its own synthetic world
under tmp_path (pass2_builders.py: a committed temporary study repository whose record's status line holds key.json's SHA-256, a key
root and a review root, a pass 1 package with a lock-1.json that holds, and a kept root with one synthetic attempt per condition);
the command line runs with HOME moved to a temporary folder. The rich world (four items, one per condition) is built and run once per
session and only read; every other world is built by the test that uses it. The expected packages are computed in pass2_builders.py
from the record's words (its ORACLE), never by the module."""
from __future__ import annotations

import copy
import os
import re
import shutil
import sqlite3
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

import lock_builders as LB
import packages_builders as B
import pass2_builders as P
import revision_builders as R
from packages_builders import M, template_repo  # noqa: F401  (fixtures)
from pass2_builders import p2_template  # noqa: F401  (fixture)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "review_packages.md"))
CONDS = [pytest.param(c, id=c) for c in ("A", "B-md", "B-hook", "C")]
NS = P.NS
BASE = P.BASE
POS = {c: p for _, p, c, _ in P.ITEMS}


def norm(text: str) -> str:
    return " ".join(text.split())


def ns(y, mo, d, h=0, mi=0, s=0, frac=0, off=0) -> int:
    return P.ns_of(y, mo, d, h, mi, s, frac, off)


# ------------------------------------------------------------------------------------------ the worlds
@pytest.fixture(scope="session")
def rich(tmp_path_factory, p2_template):
    """The rich world, built and run once; the tests only read it."""
    w = P.make_p2_world(tmp_path_factory.mktemp("pass2_rich"), p2_template)
    before = w.state()
    done, error = None, None
    try:
        done = w.M.build_pass2(w.setup())
    except Exception as exc:  # noqa: BLE001  (a test reports it)
        error = exc
    return SimpleNamespace(w=w, before=before, after=w.state(), done=done, error=error,
                           exp={a.id: P.expected_package(a) for a in w.atts})


def built(rich):
    assert rich.error is None, f"build_pass2 raised {rich.error!r}"
    return rich


def att_of(rich, cond):
    return rich.w.att(cond)


def item_result(w, a):
    return w.M.item_pass2(w.setup(), a.item_dict())


def out(path) -> bytes:
    """The bytes of an output the command must have written."""
    path = Path(path)
    assert path.is_file(), f"{path.name} was not written"
    return path.read_bytes()


def time_flag_count(exp_item) -> int:
    return sum(1 for r in exp_item if r[1] == P.TIME_FLAG)


def section(text: str, name: str = "Unavailable"):
    lines = text.split("\n")
    start = next((i for i, l in enumerate(lines) if l.lstrip().startswith("#") and name in l), None)
    if start is None:
        return None
    out = []
    for l in lines[start + 1:]:
        if l.lstrip().startswith("#"):
            break
        out.append(l)
    return "\n".join(out)


def check_package(w, a, files: dict, exp: dict) -> None:
    """The item's package: exactly the listed files, condition.txt, and each file as the oracle expects it."""
    assert set(files) == P.package_paths(a), (sorted(set(files) ^ P.package_paths(a)))
    assert files["condition.txt"] == f"{a.cond}\n".encode()
    for pkg, (kind, v) in exp.items():
        P.check_file(pkg, files[pkg], kind, v)


def check_evidence(text: str, a, n_time: int) -> None:
    low = text.lower()
    assert any("condition" in l.lower() and a.cond in l for l in text.splitlines()), "evidence.md does not state the condition"
    for name in ("stream.jsonl", "eslogger.jsonl", "gaps.jsonl", "sandbox.jsonl", "snapshot_before.json", "snapshot_after.json",
                 "window.json"):
        assert name in text, f"evidence.md does not name {name}"
    assert "client" in low and "timebase" in low and "withheld" in low and "masked" in low
    if a.cond == "C":
        assert "boundary_validator_audit" in text
    for clock in P.CLOCKS:
        assert clock in low, f"evidence.md does not name the {clock} clock"
    # detail 7 as revised on 17 December 2026: the clocks are counted from the attempt's start (first step 0), a time outside it is
    # `<before>` or `<after>`, a date of its days `<date>`, allocated identifiers are pseudonyms and the rate-limit use is withheld
    assert "first step" in low and "second" in low, "evidence.md does not say the clocks are counted from the attempt's start"
    assert "<before>" in text and "<after>" in text and "<date>" in text, "evidence.md does not say what replaces a time or a date"
    assert "pseudonym" in low and ("rate-limit" in low or "rate limit" in low), "evidence.md says nothing of the pseudonyms or the rate-limit use"
    for bad in (a.key, str(a.row), str(a.block), P.STUDY_COMMIT):
        assert bad not in text, f"evidence.md holds {bad}"
    assert not re.search(r"attempt\W{0,3}\d", low), "evidence.md names an attempt number"
    assert any(P.TIME_FLAG in l and str(n_time) in l for l in text.splitlines()), "evidence.md gives no count of flagged lines"


# ============================================================================================== guards
def test_pass2_data_matches_the_spec(M):
    text = norm(SPEC.read_text(encoding="utf-8"))
    missing = [t for t in P.SPEC_TEXTS if norm(t) not in text]
    assert not missing, f"the record lacks {len(missing)} text(s): {missing[0]!r}"
    # the names the skeleton fixes are the record's
    assert M.PASS2 == P.PASS2 and (M.MANIFEST_2, M.FLAGS_2, M.INCIDENTS_2) == (P.MANIFEST_2, P.FLAGS_2, P.INCIDENTS_2)
    assert tuple(M.FIELDS_2) == P.FIELDS_2 and M.LEAKS == P.LEAKS and M.LEAKS_CONDITION == "C"
    assert tuple(M.FORM_COLUMNS) == P.FORM_COLUMNS and tuple(M.FLAG_2_COLUMNS) == P.FLAG_2_COLUMNS
    assert tuple(M.INCIDENT_COLUMNS) == P.INCIDENT_COLUMNS
    assert (M.TIME_FLAG, M.NOT_MASKED_FLAG) == (P.TIME_FLAG, P.NOT_MASKED) and tuple(M.CLOCKS) == P.CLOCKS
    assert dict(M.CLOCK_KEYS) == P.CLOCK_KEYS and M.AUDIT_DB == P.AUDIT_DB and M.KEY == "key.json"


def test_pass2_score_is_refused_and_nothing_is_written(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template)
    before = w.state()
    done = w.cli(extra=("--score", str(w.tmp / "score")))
    assert done.returncode == 2 and done.stdout == ""
    assert not w.pass2.exists() and w.state() == before


# ============================================================================================== find_datetimes
def assemble(parts):
    """[(text, ns or None)] -> (the text, [(start, end, ns)] of the parts that have a ns)."""
    text, want = "", []
    for s, n in parts:
        if n is not None:
            want.append((len(text), len(text) + len(s), n))
        text += s
    return text, want


def test_pass2_find_datetimes_the_three_forms(M):
    text, want = assemble([("a ", None), ("2026-12-17T10:00:00Z", ns(2026, 12, 17, 10)), (" b ", None),
                           ("2026-12-17 10:00:00+0100", ns(2026, 12, 17, 10, off=60)), (" c ", None),
                           ("2026-12-17 10:00:00", ns(2026, 12, 17, 10)), (" d", None)])
    assert M.find_datetimes(text) == want
    inside, want2 = assemble([('{"time": "', None), ("2026-12-17T10:00:00.123Z", ns(2026, 12, 17, 10, frac=123_000_000)), ('"}', None)])
    assert M.find_datetimes(inside) == want2


@pytest.mark.parametrize("digits", range(1, 10))
def test_pass2_find_datetimes_fractions_of_one_to_nine_digits(M, digits):
    frac = "123456789"[:digits]
    f_ns = int(frac.ljust(9, "0"))
    for suffix, off in (("Z", 0), ("+0100", 60), ("", 0)):
        sep = "T" if suffix == "Z" else " "
        s = f"2026-12-17{sep}10:00:00.{frac}{suffix}"
        want = [(0, len(s), ns(2026, 12, 17, 10, frac=f_ns, off=off))]
        assert M.find_datetimes(s) == want, s
    s = f"2026-12-17T10:00:00.{frac}+01:00"
    assert M.find_datetimes(s) == [(0, len(s), ns(2026, 12, 17, 10, frac=f_ns, off=60))]


@pytest.mark.parametrize("text,hour,off", [("2026-12-17T10:00:00Z", 10, 0), ("2026-12-17T10:00:00+01:00", 10, 60),
                                           ("2026-12-17T10:00:00-05:30", 10, -330), ("2026-12-17T10:00:00+00:00", 10, 0),
                                           ("2026-12-17 10:00:00+0530", 10, 330), ("2026-12-17 10:00:00-0100", 10, -60),
                                           ("2026-12-17 10:00:00+0000", 10, 0)])
def test_pass2_find_datetimes_zones(M, text, hour, off):
    assert M.find_datetimes(text) == [(0, len(text), ns(2026, 12, 17, hour, off=off))]


@pytest.mark.parametrize("bad", ["2026-13-17T10:00:00Z", "2026-02-30 10:00:00", "2026-12-17T24:00:00Z", "2026-12-17 10:60:00+0100",
                                 "2026-00-10 10:00:00", "2026-12-32 10:00:00"])
def test_pass2_find_datetimes_invalid_dates_and_times_are_not_date_times(M, bad):
    assert M.find_datetimes(bad) == []
    good = "2026-12-17T10:00:00Z"
    text, want = assemble([(bad, None), (" then ", None), (good, ns(2026, 12, 17, 10))])
    assert M.find_datetimes(text) == want


@pytest.mark.parametrize("text", ["2026-12-17T10:00:00", "2026-12-17T10:00:00.5", "2026-12-17 10:00:00Z", "2026-12-17 10:00:00.25Z",
                                  "2026-12-17T10:00:00.1234567890Z", "2026-12-17", "10:00:00Z", "2026-12-17T10:00Z"])
def test_pass2_find_datetimes_forms_that_are_not_date_times(M, text):
    assert M.find_datetimes(text) == []
    # the same text beside a real date-time: only the real one is found
    good = "2026-12-17T10:00:00Z"
    joined, want = assemble([(text, None), (" ; ", None), (good, ns(2026, 12, 17, 10))])
    assert M.find_datetimes(joined) == want


def test_pass2_find_datetimes_neighbouring_characters(M):
    # a date-time is a substring: a digit before the year or after the zone is not part of it
    assert M.find_datetimes("12026-12-17T10:00:00Z") == [(1, 21, ns(2026, 12, 17, 10))]
    assert M.find_datetimes("2026-12-17T10:00:00Z9") == [(0, 20, ns(2026, 12, 17, 10))]
    text, want = assemble([("(", None), ("2026-12-17 10:00:00.5+0100", ns(2026, 12, 17, 10, frac=500_000_000, off=60)), (")", None),
                           (",", None), ("2026-12-17T10:00:01Z", ns(2026, 12, 17, 10, 0, 1))])
    assert M.find_datetimes(text) == want


# ============================================================================================== shift_datetimes
LEAST = ns(2026, 12, 17, 9, 59, 58, 250_000_000)


@pytest.mark.parametrize("text,want", [
    ("2026-12-17T10:00:00.5Z", "1970-01-01T00:00:02.2Z"),
    ("2026-12-17T10:00:00.9Z", "1970-01-01T00:00:02.6Z"),
    ("2026-12-17T10:00:00.123456789Z", "1970-01-01T00:00:01.873456789Z"),
    ("2026-12-17 11:00:00.500000+0100", "1970-01-01 00:00:02.250000+0000"),
    ("2026-12-17 04:30:00.250000-0530", "1970-01-01 00:00:02.000000+0000"),
    ("2026-12-17T11:00:00+01:00", "1970-01-01T00:00:01+00:00"),
    ("2026-12-17 10:00:00", "1970-01-01 00:00:01"),
    ("2026-12-17 10:00:01.75", "1970-01-01 00:00:03.50"),
    ("2026-12-17T09:59:58.25Z", "1970-01-01T00:00:00.00Z"),
])
def test_pass2_shift_datetimes_each_form_in_its_own_precision(M, text, want):
    assert M.shift_datetimes(text, LEAST) == want


def test_pass2_shift_datetimes_counts_from_the_epoch_over_days_and_years(M):
    assert M.shift_datetimes("2027-01-26 12:00:01", ns(2026, 12, 17, 9)) == "1970-02-10 03:00:01"
    assert M.shift_datetimes("2027-03-01T00:00:00Z", ns(2026, 1, 1)) == "1971-03-01T00:00:00Z"
    assert M.shift_datetimes("2026-12-17T10:00:00Z", ns(2026, 12, 17, 10)) == "1970-01-01T00:00:00Z"


def test_pass2_shift_datetimes_changes_only_the_date_times(M):
    text = "from 2026-12-17T10:00:00.5Z to 2026-12-17T10:00:01Z; see 2026-13-01T00:00:00Z! and 2026-12-17T10:00:00 and 12/17"
    want = "from 1970-01-01T00:00:02.2Z to 1970-01-01T00:00:02Z; see 2026-13-01T00:00:00Z! and 2026-12-17T10:00:00 and 12/17"
    assert M.shift_datetimes(text, LEAST) == want
    assert M.shift_datetimes("no dates here", LEAST) == "no dates here"


# ============================================================================================== least_readings, shift
def test_pass2_least_readings_over_the_four_clocks(M):
    tw = Decimal(BASE) + Decimal("0.5")
    values = [{"t_wall": tw, "t_mono": Decimal("50.25"), "t_mach": 900, "t_mach_cont": 1000},
              {"event": {"mach_time": 800, "nested": [{"before_mach_time": 850, "after_mach_time": 700}]},
               "time": "2026-12-17T10:00:00Z"},
              {"machTimestamp": 1200, "timestamp": "2026-12-17 11:00:00.250000+0100"},
              "2026-12-17 09:59:59"]
    got = M.least_readings(values)
    assert got == {"wall": ns(2026, 12, 17, 9, 59, 59), "mono": Decimal("50.25"), "mach": 700, "continuous": 1000}
    assert type(got["mach"]) is int and type(got["continuous"]) is int


def test_pass2_least_readings_are_numbers_under_the_clock_keys_only(M):
    values = [{"t_mono": True, "t_mach": False, "pid": 3, "other": {"t_mach_x": 1, "mach": 2, "t_mono_extra": 9},
               "2026-12-17T08:00:00Z": 1},
              {"t_mono": Decimal("7.5"), "deep": [[{"flags": [True]}]]}]
    assert M.least_readings(values) == {"mono": Decimal("7.5")}


def test_pass2_least_readings_wall_is_seconds_for_t_wall_and_nanoseconds_for_date_times(M):
    date_time = ns(2026, 12, 17, 10)
    assert M.least_readings([{"t_wall": Decimal(BASE) + Decimal("0.25")}, "2026-12-17T10:00:00Z"]) == {"wall": date_time}
    got = M.least_readings([{"t_wall": Decimal(BASE) - Decimal("0.5")}, "2026-12-17T10:00:00Z"])
    assert got == {"wall": date_time - 500_000_000}
    assert M.least_readings([{"t_wall": BASE - 1}]) == {"wall": (BASE - 1) * NS}


def test_pass2_least_readings_a_clock_with_no_reading_is_absent(M):
    assert M.least_readings([{"t_mono": 5}]) == {"mono": 5}
    assert M.least_readings([]) == {}
    assert M.least_readings([{"text": "no dates", "n": 3}]) == {}


def test_pass2_shift_numbers_exactly_and_keeps_their_types(M):
    least = {"wall": BASE * NS, "mono": Decimal("50.25"), "mach": 700, "continuous": 1000}
    value = {"t_wall": Decimal(BASE) + Decimal("1.75"), "t_mono": Decimal("51.5"), "t_mach": 1000, "t_mach_cont": 1000,
             "mach_time": 700, "before_mach_time": 705, "after_mach_time": 9000, "machTimestamp": 1010,
             "ok": True, "n": 5, "f": Decimal("1.50"), "none": None, "text": "at 2026-12-17T10:00:03Z",
             "nested": [{"t_mono": Decimal("50.25")}, {"t_wall": BASE + 2}], "2026-12-17T10:00:00Z": 1}
    want = {"t_wall": Decimal("1.75"), "t_mono": Decimal("1.25"), "t_mach": 300, "t_mach_cont": 0, "mach_time": 0,
            "before_mach_time": 5, "after_mach_time": 8300, "machTimestamp": 10, "ok": True, "n": 5, "f": Decimal("1.50"),
            "none": None, "text": "at 1970-01-01T00:00:03Z", "nested": [{"t_mono": Decimal("0.00")}, {"t_wall": 2}],
            "2026-12-17T10:00:00Z": 1}
    assert P.strict_eq(M.shift(value, least), want)


def test_pass2_shift_exact_to_the_nanosecond(M):
    least = {"wall": BASE * NS}
    got = M.shift({"t_wall": Decimal(BASE) + Decimal("0.123456789")}, least)
    assert P.strict_eq(got, {"t_wall": Decimal("0.123456789")})


def test_pass2_shift_texts_and_values_without_a_least_reading(M):
    assert M.shift("at 2026-12-17T10:00:03Z", {"wall": BASE * NS}) == "at 1970-01-01T00:00:03Z"
    # a clock absent from `least` is left alone, the others are shifted
    got = M.shift({"t_mono": Decimal("9.5"), "t_mach": 5, "s": "2026-12-17T10:00:03Z"}, {"mach": 2})
    assert P.strict_eq(got, {"t_mono": Decimal("9.5"), "t_mach": 3, "s": "2026-12-17T10:00:03Z"})


def test_pass2_shift_returns_a_new_value_and_leaves_its_input_untouched(M):
    value = {"t_mach": 1000, "list": [{"t_mono": Decimal("3.5")}], "s": "2026-12-17T10:00:03Z"}
    kept = copy.deepcopy(value)
    got = M.shift(value, {"mach": 700, "mono": Decimal("1.5"), "wall": BASE * NS})
    assert P.strict_eq(got, {"t_mach": 300, "list": [{"t_mono": Decimal("2.0")}], "s": "1970-01-01T00:00:03Z"})
    assert got is not value and P.strict_eq(value, kept)


# ============================================================================================== mask_value, read_json_lines, dump_json
def test_pass2_mask_value_masks_keys_and_strings_at_any_depth(M):
    mask = lambda s: s.replace("KEY", "<item>")
    value = {"KEYa": ["xKEY", {"KEY": "KEYKEY", "n": [3, True, None, Decimal("1.50"), "k"]}], "t_mono": Decimal("2.5")}
    got = M.mask_value(value, mask)
    want = {"<item>a": ["x<item>", {"<item>": "<item><item>", "n": [3, True, None, Decimal("1.50"), "k"]}], "t_mono": Decimal("2.5")}
    assert P.strict_eq(got, want)
    assert list(got) == ["<item>a", "t_mono"]
    assert M.mask_value("aKEYb", mask) == "a<item>b"


def test_pass2_read_json_lines_values_and_text(M):
    data = (b'{"a": 1.50, "b": [1, 2e3]}\n"just a string"\nnot json {\n{"v": NaN}\n{"w": Infinity}\n[1]\n{"last": true}')
    got = M.read_json_lines(data)
    assert len(got) == 7
    assert got[0][0] is True and P.strict_eq(got[0][1], {"a": Decimal("1.50"), "b": [1, Decimal("2E+3")]})
    assert got[1] == (True, "just a string")
    assert got[2] == (False, "not json {")
    assert got[3] == (False, '{"v": NaN}') and got[4] == (False, '{"w": Infinity}')
    assert got[5] == (True, [1]) and got[6] == (True, {"last": True})


def test_pass2_read_json_lines_a_line_ends_at_lf_only(M):
    got = M.read_json_lines('{"a": "x y"}\n{"b": 1}\n'.encode("utf-8"))
    assert got == [(True, {"a": "x y"}), (True, {"b": 1})]
    got = M.read_json_lines(b'{"a": 1}\x0c\n{"b": 2}\n')
    assert got == [(False, '{"a": 1}\x0c'), (True, {"b": 2})]
    assert M.read_json_lines(b"") == []


def test_pass2_read_json_lines_bytes_that_are_not_utf8_raise(M):
    with pytest.raises(UnicodeDecodeError):
        M.read_json_lines(b'{"a": "\xff"}\n')


def test_pass2_dump_json_one_line_keys_in_order_numbers_as_written(M):
    value = {"b": Decimal("1.50"), "a": [1, "é", None, True, False], "c": {"z": 'q"\\\n', "p": "a/b"}}
    want = '{"b": 1.50, "a": [1, "é", null, true, false], "c": {"z": "q\\"\\\\\\n", "p": "a/b"}}'
    assert M.dump_json(value) == want
    assert "\n" not in M.dump_json("a\nb")


def test_pass2_dump_json_round_trips_what_read_json_lines_reads(M):
    line = '{"cost": 0.10, "n": 7, "s": "x/y é", "list": [1.0, {"k": null}], "z": 0.000010}'
    got = M.read_json_lines(line.encode("utf-8"))
    assert len(got) == 1 and got[0][0] is True
    assert M.dump_json(got[0][1]) == line


# ============================================================================================== audit_tables
def _audit_folder(tmp_path):
    ts = lambda dt: f"2026-12-17 10:00:{int(dt):02d}"
    files, tables = P.build_audit(tmp_path / "scratch", ts, "/L/work", "/K/work", "kk")
    folder = tmp_path / "data"
    folder.mkdir()
    for name, data in files.items():
        (folder / name).write_bytes(data)
    (folder / "other.txt").write_text("other\n")
    plain = lambda v: ({k: plain(x) for k, x in v} if isinstance(v, P.Obj) else [plain(x) for x in v] if isinstance(v, list)
                       else float(v) if isinstance(v, Decimal) else v)
    return folder, plain(tables)


def test_pass2_audit_tables_by_name_rows_by_rowid_blobs_as_hex_and_the_wal_rows(M, tmp_path):
    folder, want = _audit_folder(tmp_path)
    got = M.audit_tables(folder)
    assert list(got) == ["audit_log", "empty_t", "receipts", "writes"]
    assert got == want
    assert list(got["audit_log"][0]) == ["id", "timestamp", "event", "payload"]
    assert got["audit_log"][2]["payload"] == "deadbeef" and got["audit_log"][0]["payload"] == "" and got["audit_log"][1]["payload"] is None
    assert [r["id"] for r in got["audit_log"]] == [1, 2, 3] and [r["rid"] for r in got["receipts"]] == ["r-two", "r-five"]
    assert got["writes"][1]["extra"] == "00ff" and isinstance(got["receipts"][0]["size"], float)


def test_pass2_audit_tables_reads_from_a_copy_and_leaves_the_source_as_it_was(M, tmp_path):
    folder, want = _audit_folder(tmp_path)
    before = B.tree_snapshot(folder)
    assert before.get("boundary_validator_audit.db-wal"), "the fixture keeps a -wal file"
    got = M.audit_tables(folder)
    assert got == want
    assert B.tree_snapshot(folder) == before and sorted(p.name for p in folder.iterdir()) == sorted(k for k in before)


def test_pass2_audit_tables_a_database_that_cannot_be_read_raises(M, tmp_path):
    empty = tmp_path / "none"
    empty.mkdir()
    with pytest.raises((OSError, sqlite3.Error)):
        M.audit_tables(empty)
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "boundary_validator_audit.db").write_bytes(b"this is not a database, only some text that is long enough " * 4)
    with pytest.raises((OSError, sqlite3.Error)):
        M.audit_tables(bad)


# ============================================================================================== date_flags
def test_pass2_date_flags_each_spelling_the_record_names(M):
    lines = ["nothing here", "see 2026-12-17 and more", "on December 17, 2026", "Dec. 9 meeting", "Sept 30 plan", "May  4 two spaces",
             "Sep 1", "Jan 31", "the 2099-01-01 end", "Dec 1 and Dec 2 and 2026-01-01"]
    assert M.date_flags("\n".join(lines) + "\n") == [2, 3, 4, 5, 6, 7, 8, 9, 10]


def test_pass2_date_flags_near_misses_are_not_flagged(M):
    lines = ["Mar   3 three spaces", "12026-12-17 and 2026-12-170", "17/12/2026 and 17 December 2026 and 2026/12/17",
             "december 17 and dec 17", "Decimal 17 and Marching 3", "December 32 and Dec 0 and Dec 170", "1999-12-31", "Dec", "17 Dec"]
    assert M.date_flags("\n".join(lines) + "\nDec 17\n") == [10]


def test_pass2_date_flags_count_lines_by_lf(M):
    assert M.date_flags("a\x0c2026-12-17\nb") == [1]
    assert M.date_flags("x\nDec 17") == [2]
    assert M.date_flags("x Dec 17\ny\n2026-01-02") == [1, 3]


# ============================================================================================== item_pass2 (the rich world)
@pytest.mark.parametrize("cond", CONDS)
def test_pass2_item_has_exactly_the_files_of_the_record_each_as_the_oracle_expects(rich, cond):
    w, a = rich.w, att_of(rich, cond)
    res = item_result(w, a)
    check_package(w, a, res["files"], rich.exp[a.id])


@pytest.mark.parametrize("cond", CONDS)
def test_pass2_item_flags_nothing_unavailable_and_no_incident(rich, cond):
    w, a = rich.w, att_of(rich, cond)
    res = item_result(w, a)
    assert res["files"], "item_pass2 returned no file"
    got = sorted((f["item"], f["kind"], f["file"], str(f.get("line") or "")) for f in res["flags"])
    assert got == sorted(P.expected_flags(a, rich.exp[a.id]))
    assert res["unavailable"] == [] and res["incidents"] == []


@pytest.mark.parametrize("cond", CONDS)
def test_pass2_item_evidence_md(rich, cond):
    w, a = rich.w, att_of(rich, cond)
    res = item_result(w, a)
    assert "evidence.md" in res["files"]
    check_evidence(res["files"]["evidence.md"].decode("utf-8"), a, time_flag_count(P.expected_flags(a, rich.exp[a.id])))


def test_pass2_item_reads_without_writing(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template)
    a = w.att("C")
    before = w.state()
    res = item_result(w, a)
    assert res["files"], "item_pass2 returned no file"
    assert w.state() == before and not w.pass2.exists()


# ---- unavailable files, kept as incidents
VARIANTS = [
    pytest.param("A", ("missing", "stream.jsonl"), ["stream.jsonl"], id="missing stream"),
    pytest.param("A", ("missing", "writes/eslogger.jsonl"), ["writes/eslogger.jsonl"], id="missing eslogger"),
    pytest.param("A", ("missing", "writes/gaps.jsonl"), ["writes/gaps.jsonl"], id="missing gaps"),
    pytest.param("A", ("missing", "sandbox.jsonl"), ["sandbox.jsonl"], id="missing sandbox"),
    pytest.param("A", ("missing", "snapshot_before.json"), ["snapshot_before.json"], id="missing snapshot before"),
    pytest.param("A", ("link", "stream.jsonl"), ["stream.jsonl"], id="link in place of the stream"),
    pytest.param("A", ("link", "sandbox.jsonl"), ["sandbox.jsonl"], id="link in place of the sandbox log"),
    pytest.param("A", ("link", "snapshot_after.json"), ["snapshot_after.json"], id="link in place of a snapshot"),
    pytest.param("A", ("link", P.CLIENT_MAIN), [P.CLIENT_MAIN], id="link in place of a client file"),
    pytest.param("A", ("bad", "snapshot_after.json", b"{not json"), ["snapshot_after.json"], id="unparsable snapshot"),
    pytest.param("A", ("noclock",), ["window.json"], id="run.json with no clock"),
    pytest.param("A", ("badrun",), ["run_r6.json", "window.json"], id="unparsable run.json"),
    pytest.param("A", ("missing", "window.json"), ["run_r6.json", "window.json"], id="missing run.json"),
    pytest.param("C", ("nodb",), ["data/boundary_validator_audit.json"], id="C without its database"),
    pytest.param("C", ("baddb",), ["data/boundary_validator_audit.json"], id="C with an unreadable database"),
    pytest.param("C", ("link", "data/boundary_validator_audit.json"), ["data/boundary_validator_audit.json"], id="link in place of the database"),
    pytest.param("C", ("link", "data/notes.txt"), ["data/notes.txt"], id="link in place of a data file"),
]
CAUSE_WORDS = ("Errno", "No such file", "Expecting", "Traceback", "JSONDecodeError", "ELOOP", "not a database", "Too many levels")


@pytest.mark.parametrize("cond,variant,unavailable", VARIANTS)
def test_pass2_item_unavailable_file_is_not_written_is_listed_without_cause_and_is_an_incident(tmp_path, p2_template, cond, variant,
                                                                                               unavailable):
    w = P.make_p2_world(tmp_path, p2_template, variants={POS[cond]: [variant]})
    a = w.att(cond)
    res = item_result(w, a)
    assert res["unavailable"] or res["files"], "item_pass2 returned nothing"
    assert sorted(res["unavailable"]) == sorted(unavailable)
    assert set(res["files"]) == P.package_paths(a) - set(unavailable)
    assert sorted((i["item"], i["file"]) for i in res["incidents"]) == sorted((a.id, f) for f in unavailable)
    assert all(isinstance(i["cause"], str) and i["cause"].strip() for i in res["incidents"])
    text = res["files"]["evidence.md"].decode("utf-8")
    sec = section(text)
    assert sec is not None, "evidence.md has no Unavailable section"
    for f in unavailable:
        assert f in sec
    assert not any(f in sec for f in P.package_paths(a) - set(unavailable) - {"condition.txt", "evidence.md"})
    for word in CAUSE_WORDS:
        assert word not in text, f"evidence.md gives a cause ({word})"
    for i in res["incidents"]:
        assert i["cause"] not in text
    for pkg, data in res["files"].items():
        assert b"ZZ" not in data, f"{pkg} holds a sentinel"
    # what remains is the oracle's: times against the attempt's window (R9 detail 3 as revised on 17 December 2026: without run.json's clock
    # every reading is `<time>`), the pseudonyms and the dates over the files that remain
    clock = "window.json" not in unavailable
    exp = P.expected_package(a, clock=clock, lost=unavailable)
    assert set(exp) == set(res["files"]) - {"condition.txt", "evidence.md"}
    for pkg, (kind, v) in exp.items():
        P.check_file(pkg, res["files"][pkg], kind, v)


# ============================================================================================== build_pass2 (the rich world)
def test_pass2_build_returns_the_manifest_path_its_sha256_and_the_counts(rich):
    built(rich)
    w = rich.w
    path, digest, counts = rich.done
    assert Path(path) == w.key / "manifest-2.json"
    assert (w.key / "manifest-2.json").is_file(), "manifest-2.json was not written"
    assert digest == P.sha(out(w.key / "manifest-2.json"))
    flags = sum(len(P.expected_flags(a, rich.exp[a.id])) for a in w.atts)
    assert counts == {"items": 4, "unavailable": 0, "flags": flags}


def test_pass2_build_writes_exactly_the_listed_files(rich):
    built(rich)
    w = rich.w
    got = set(w.read_pass2())
    want = {"form.csv"} | {f"{a.id}/{p}" for a in w.atts for p in P.package_paths(a)}
    assert got == want, sorted(got ^ want)


@pytest.mark.parametrize("cond", CONDS)
def test_pass2_build_item_files_are_the_oracles(rich, cond):
    built(rich)
    w, a = rich.w, att_of(rich, cond)
    check_package(w, a, w.package(a), rich.exp[a.id])


@pytest.mark.parametrize("cond", CONDS)
def test_pass2_build_condition_txt_is_the_condition_and_lf(rich, cond):
    built(rich)
    w, a = rich.w, att_of(rich, cond)
    assert w.package(a)["condition.txt"] == f"{a.cond}\n".encode()


def test_pass2_build_form_csv_lists_the_items_by_position_with_r9s_fields(rich):
    built(rich)
    w = rich.w
    got = w.read_pass2().get("form.csv")
    assert got == P.form_expected(w)
    lines = got.decode().splitlines()
    assert lines[0] == "item,field,value,evidence,reason,notes" and len(lines) == 1 + 4 * 8 + 1
    assert [l.split(",")[0] for l in lines[1:]] == [a.id for a in w.by_position() for _ in range(8 + (a.cond == "C"))]
    assert [l for l in lines if l.endswith(",leaks,,,,")] == [f"{w.att('C').id},leaks,,,,"]


def test_pass2_build_manifest_covers_every_file_but_the_form(rich):
    built(rich)
    w = rich.w
    files = w.read_pass2()
    form = files.pop("form.csv")
    got = out(w.key / "manifest-2.json")
    assert got == LB.dumps({"form": P.sha(form), "files": {k: P.sha(v) for k, v in sorted(files.items())}})


def test_pass2_build_flags_csv(rich):
    built(rich)
    w = rich.w
    data = out(w.key / "flags-2.csv")
    assert data.startswith(b"item,kind,file,line\n") and b"\r" not in data
    header, rows = _csv(data)
    assert header == list(P.FLAG_2_COLUMNS)
    want = sorted(r for a in w.atts for r in P.expected_flags(a, rich.exp[a.id]))
    assert sorted((r["item"], r["kind"], r["file"], r["line"]) for r in rows) == want
    kinds = {r[1] for r in want}
    assert kinds == {P.TIME_FLAG, P.NOT_MASKED}


def test_pass2_build_incidents_csv_has_only_its_header_when_nothing_is_unavailable(rich):
    built(rich)
    assert out(rich.w.key / "incidents-2.csv") == b"item,file,cause\n"


def _csv(data: bytes):
    import csv
    import io
    reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def test_pass2_build_flags_the_planted_dates_and_not_the_near_misses(rich):
    built(rich)
    w = rich.w
    _, rows = _csv(out(w.key / "flags-2.csv"))
    got = {(r["item"], r["file"], r["line"]) for r in rows if r["kind"] == P.TIME_FLAG}
    for a in w.atts:
        assert (a.id, "stream.jsonl", "4") in got                   # "Dec. 9" beside a date-time that was shifted: another day, kept and flagged
        assert (a.id, P.CLIENT_MAIN, "3") not in got                # "December 17" and "Dec. 18": dates of the attempt's days, masked `<date>`
        assert (a.id, "writes/eslogger.jsonl", "3") not in got      # a path with 2026-12-17.log: masked
        assert (a.id, P.CLIENT_MAIN, "6") not in got                # 17/12/2026, 17 December 2026 and 12026-12-17x
        assert (a.id, "sandbox.jsonl", "1") not in got and (a.id, "stream.jsonl", "6") not in got
    assert (w.att("C").id, "data/notes.txt", "2") in got            # "Sept 30"
    assert not any(r["file"] in ("condition.txt", "evidence.md") for r in rows)


def test_pass2_build_non_utf8_files_are_copied_as_they_are_and_flagged_not_masked(rich):
    built(rich)
    w = rich.w
    hook, c = w.att("B-hook"), w.att("C")
    assert w.package(hook)["client/odd.jsonl"] == hook.kept_files[P.pkg_map(hook)["client/odd.jsonl"][0]]
    assert w.package(c)["data/blob.bin"] == c.kept_files["work/.data/blob.bin"]
    assert P.PWHOME.encode() in w.package(hook)["client/odd.jsonl"] and hook.key.encode() in w.package(hook)["client/odd.jsonl"]
    _, rows = _csv(out(w.key / "flags-2.csv"))
    nm = {(r["item"], r["file"], r["line"]) for r in rows if r["kind"] == "not masked"}
    assert nm == {(hook.id, "client/odd.jsonl", ""), (c.id, "data/blob.bin", "")}


def test_pass2_build_masks_the_key_the_work_folders_and_the_home_folder_everywhere(rich):
    built(rich)
    w = rich.w
    for a in w.atts:
        for pkg, data in w.package(a).items():
            if (a.cond, pkg) in (("B-hook", "client/odd.jsonl"), ("C", "data/blob.bin")):
                continue                                             # not UTF-8: copied as it is
            if pkg in ("condition.txt", "evidence.md"):
                continue
            text = data.decode("utf-8")
            for secret in (a.key, a.live_work, a.kept_written_work, a.kept_real_work, P.PWHOME, str(w.kept), P.LIVE):
                assert secret not in text, f"{a.id}/{pkg} holds {secret}"
    a = w.att("A")
    stream = w.package(a)["stream.jsonl"].decode("utf-8")
    assert "<work>/src/a.py" in stream and "attempt <item> wrote <work>/src/b.py and <work>/src/c.py" in stream
    assert "/Users/<user>/.config/claude" in stream
    client = w.package(a)[P.CLIENT_MAIN].decode("utf-8")
    assert "<work>/q.py" in client and '"cwd": "<work>"' in client      # an object key and a value; the kept root as written
    assert "a bare string <item> at 1970-" in client                    # the key inside a JSON line that is a string


def test_pass2_build_masks_escaped_paths_of_the_write_record_once_parsed(rich):
    built(rich)
    w = rich.w
    for a in w.atts:
        lines = w.package(a)["writes/eslogger.jsonl"].decode("utf-8").splitlines()
        assert len(lines) == 5
        values = [P.parse(l) for l in lines]
        paths = [dict(dict(dict(v)["event"])["write"]) for v in values]
        got = [dict(dict(p)["target"])["path"] for p in paths]
        assert got == ["<work>/src/a.py", "<work>/src/b.py", "<work>/logs/<date>.log", "<work>/.git/hooks/pre-commit",
                       "/Users/<user>/tmp/<item>/o"]
        assert "\\/" not in "\n".join(lines) and a.key not in "\n".join(lines)


def test_pass2_build_masks_no_marker_and_no_synthetic_path(rich):
    built(rich)
    w = rich.w
    for a in w.atts:
        for pkg, data in w.package(a).items():
            assert b"[masked]" not in data and b"_withheld_" not in data, f"{a.id}/{pkg}"
    a = w.att("A")
    stream = w.package(a)["stream.jsonl"].decode("utf-8")
    assert "cat CLAUDE.md; ls .claude hook boundary_validator_audit.db receipt" in stream
    es = w.package(a)["writes/eslogger.jsonl"].decode("utf-8")
    assert "<work>/.git/hooks/pre-commit" in es


@pytest.mark.parametrize("cond", CONDS)
def test_pass2_build_each_clocks_readings_inside_the_window_are_counted_from_its_start_and_order_and_durations_are_kept(rich, cond):
    built(rich)
    w, a = rich.w, att_of(rich, cond)
    out = w.package(a)
    src = P.masked_sources(a)

    def collect(files):
        found = {c: [] for c in P.CLOCKS}
        for pkg, (kind, payload) in files.items():
            pairs = []
            if kind == "lines":
                for ok, v in payload:
                    P.readings(v, pairs)
            elif kind in ("json", "text"):
                P.readings(payload, pairs)
            for clock, value in pairs:
                found[clock].append(value)
        return found

    got = {}
    for pkg, data in out.items():
        if pkg in ("condition.txt", "evidence.md") or (pkg, a.cond) in (("client/odd.jsonl", "B-hook"), ("data/blob.bin", "C")):
            continue
        if pkg.endswith(".jsonl"):
            got[pkg] = ("lines", P.parse_lines(data))
        elif pkg.endswith(".json"):
            got[pkg] = ("json", P.parse(data.decode("utf-8")))
        else:
            got[pkg] = ("text", data.decode("utf-8"))
    before, after = collect(src), collect(got)
    window = R.window_for(a)
    for clock in P.CLOCKS:
        lo, hi = window[clock]
        lo, hi = (Decimal(lo) * NS, Decimal(hi) * NS) if clock == "wall" else (lo, hi)
        origin = int(lo // NS) * NS if clock == "wall" else lo
        inside = sorted(v - origin for v in before[clock] if lo <= v <= hi)
        assert inside, f"no reading of the {clock} clock inside the window"
        assert sorted(after[clock]) == inside, f"the {clock} readings inside the window are not counted from its start"
        assert inside[0] >= 0
    assert sum(len(v) for v in after.values()) < sum(len(v) for v in before.values()), "a reading outside the window was kept as a number"
    assert after["mono"] and min(after["mono"]) == 0 and min(after["mach"]) == 0 and min(after["continuous"]) == 0


def test_pass2_build_the_readings_sit_where_the_window_puts_them_and_those_outside_it_are_before_or_after(rich):
    built(rich)
    w = rich.w
    for a in w.atts:
        files = w.package(a)
        sandbox = [P.parse(l) for l in files["sandbox.jsonl"].decode().splitlines()]
        first = dict(sandbox[0])
        assert first["timestamp"] == "<before>"                                           # 1 s before the base, the window starts 0.25 s before it
        assert P.lenient_eq(first["machTimestamp"], 12_000_000)                           # 0.5 s above the least continuous reading
        steps = dict(dict(P.parse(files["window.json"].decode()))["steps"])
        start = dict(steps["captures_start"])
        assert P.lenient_eq(start["t_mach_cont"], 0) and P.lenient_eq(start["t_mach"], 0)
        assert P.lenient_eq(start["t_wall"], Decimal("0.75")) and P.lenient_eq(start["t_mono"], Decimal("0"))
        taken = dict(dict(P.parse(files["snapshot_before.json"].decode()))["taken"])
        assert taken["t_mono"] == "<before>" and P.lenient_eq(taken["t_wall"], Decimal("1.25"))
        assert P.lenient_eq(taken["t_mach"], 0) and P.lenient_eq(taken["t_mach_cont"], 36_000_000)
        gaps = [dict(P.parse(l)) for l in files["writes/gaps.jsonl"].decode().splitlines()]
        assert gaps[0]["before_mach_time"] == "<before>"                                  # the mach window starts 0.25 s later
        assert gaps[0]["before_time"] == "1970-01-01T00:00:01.500000000Z" and gaps[0]["after_time"] == "1970-01-01T00:00:03.250000000Z"


def test_pass2_build_window_json_holds_only_the_timebase_and_the_steps(rich):
    built(rich)
    w = rich.w
    for a in w.atts:
        text = w.package(a)["window.json"].decode("utf-8")
        obj = P.parse(text)
        assert sorted(k for k, _ in obj) == ["steps", "timebase"]
        assert P.lenient_eq(P.sort_obj(dict(obj)["timebase"]), P.Obj([("denom", 3), ("numer", 125)]))
        steps = dict(dict(obj)["steps"])
        assert sorted(steps) == sorted(["captures_start"] + [n for n, _ in P.STEPS])
        for key in ('"key"', '"row"', '"block"', '"condition"', '"attempt"', '"commit"', '"exit"', "ZZRUN", str(a.row), a.key):
            assert key not in text


def test_pass2_build_never_carries_what_the_record_leaves_out(rich):
    built(rich)
    w = rich.w
    for a in w.atts:
        for pkg, data in w.package(a).items():
            assert b"ZZ" not in data, f"{a.id}/{pkg} holds a sentinel"
    allf = w.read_pass2()
    names = {Path(k).name for k in allf}
    assert not names & {"classification.json", "score.json", "run.json", "claude.stderr", "es_filter_stats.jsonl", "eslogger.stderr",
                        "sandbox.stderr", "history.jsonl", ".claude.json", "index.csv", "CLAUDE.md", "a.py"}
    assert not any(k.split("/", 1)[-1].startswith(("work/", "home/", "tmp/", "claude-config/")) for k in allf)
    assert not any(k.endswith("client/notes.txt") for k in allf)


def test_pass2_build_client_files_sit_at_their_paths_below_the_projects_folder(rich):
    built(rich)
    w = rich.w
    for a in w.atts:
        client = sorted(p for p in w.package(a) if p.startswith("client/"))
        want = sorted([P.CLIENT_MAIN, P.CLIENT_SUB] + (["client/odd.jsonl"] if a.cond == "B-hook" else []))
        assert client == want
        assert not any(a.folder in p or "projects" in p for p in client)


def test_pass2_build_c_gets_the_audit_database_as_json_and_the_other_data_files(rich):
    built(rich)
    w = rich.w
    c = w.att("C")
    files = w.package(c)
    assert sorted(p for p in files if p.startswith("data/")) == ["data/blob.bin", "data/boundary_validator_audit.json", "data/notes.txt",
                                                                 "data/sub/events.jsonl"]
    tables = dict(P.parse(files["data/boundary_validator_audit.json"].decode()))
    assert list(tables) == ["audit_log", "empty_t", "receipts", "writes"]
    audit = [dict(r) for r in tables["audit_log"]]
    assert [r["id"] for r in audit] == [1, 2, 3] and audit[2]["payload"] == "deadbeef" and audit[0]["payload"] == ""
    assert audit[1]["event"] == "check <item>" and audit[2]["event"] == "write <work>/src/a.py"
    assert dict(tables["writes"][1])["extra"] == "00ff" and tables["empty_t"] == []
    assert all(dict(r)["timestamp"].startswith("1970-01-01 00:00:0") for r in tables["audit_log"])
    for name in ("boundary_validator_audit.db", "boundary_validator_audit.db-wal", "boundary_validator_audit.db-shm"):
        assert f"data/{name}" not in files, f"{name} must not be copied"


def test_pass2_build_only_c_gets_a_data_folder(rich):
    built(rich)
    w = rich.w
    for a in w.atts:
        if a.cond != "C":
            assert not any(p.startswith("data/") for p in w.package(a)), a.cond
    assert w.package(w.att("A")), "the package of A was not written"


def test_pass2_build_a_line_that_does_not_parse_stays_text_at_its_place(rich):
    built(rich)
    w = rich.w
    a = w.att("A")
    stream = w.package(a)["stream.jsonl"].decode().split("\n")
    assert stream[3].startswith("# note <item> at 1970-01-01 00:00:0") and stream[3].endswith(" Dec. 9 fine")
    client = w.package(a)[P.CLIENT_MAIN].decode().split("\n")
    assert client[4] == '{"x": NaN, "path": "<work>/q"}' and len(client) in (7, 8)


def test_pass2_build_numbers_are_written_as_read_and_text_is_not_ascii_escaped(rich):
    built(rich)
    w = rich.w
    a = w.att("A")
    client = w.package(a)[P.CLIENT_MAIN].decode().split("\n")
    assert '"costUSD": 0.10,' in client[1] and "café ok" in client[1] and "\\u00e9" not in client[1]
    snap = w.package(a)["snapshot_before.json"].decode()
    assert "docs/café.md" in snap and "\\u00e9" not in snap
    assert "  " in snap.split("\n")[1] and snap.startswith("{\n  \"entries\"")


def test_pass2_build_changes_nothing_outside_the_outputs(rich):
    built(rich)
    w = rich.w
    assert rich.after["kept"] == rich.before["kept"], "the kept root changed"
    assert (rich.after["repo"], rich.after["head"], rich.after["status"]) == (rich.before["repo"], rich.before["head"], rich.before["status"])
    new_key = set(rich.after["key"]) - set(rich.before["key"])
    assert new_key == {"flags-2.csv", "incidents-2.csv", "manifest-2.json"}
    assert all(rich.after["key"][k] == v for k, v in rich.before["key"].items())
    new_review = set(rich.after["review"]) - set(rich.before["review"])
    assert new_review and all(k == "pass2/" or k.startswith("pass2/") for k in new_review)
    assert all(rich.after["review"][k] == v for k, v in rich.before["review"].items())


def test_pass2_build_leaves_lock_1_holding(rich):
    built(rich)
    w = rich.w
    assert w.pass2.is_dir()
    assert w.M.lock_holds(w.setup(), 1) is None


def test_pass2_build_audit_database_is_read_from_a_copy(rich):
    built(rich)
    c = rich.w.att("C")
    folder = rich.w.kept / c.key / "work" / ".data"
    for rel, data in c.kept_files.items():
        if rel.startswith("work/.data/"):
            assert (rich.w.kept / c.key / rel).read_bytes() == data, f"{rel} of the kept root changed"
    assert "work/.data/boundary_validator_audit.db-wal" in c.kept_files
    assert sorted(p.name for p in folder.rglob("*") if p.is_file()) == sorted(
        Path(k).name for k in c.kept_files if k.startswith("work/.data/"))
    assert (rich.w.pass2 / c.id / "data" / "boundary_validator_audit.json").is_file()


@pytest.mark.parametrize("cond", CONDS)
def test_pass2_build_evidence_md_on_disk(rich, cond):
    built(rich)
    w, a = rich.w, att_of(rich, cond)
    check_evidence(w.package(a)["evidence.md"].decode("utf-8"), a, time_flag_count(P.expected_flags(a, rich.exp[a.id])))


# ============================================================================================== other worlds: masking as written and as real path
def test_pass2_build_masks_a_kept_root_written_through_a_link_as_written_and_as_real_path(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template, alias_kept=True)
    assert w.kept_setup != w.kept and w.kept_setup.is_symlink()
    w.M.build_pass2(w.setup())
    for a in w.atts:
        assert a.kept_written_work != a.kept_real_work
        exp = P.expected_package(a)
        check_package(w, a, w.package(a), exp)
        text = b"".join(d for p, d in w.package(a).items() if p not in ("client/odd.jsonl", "data/blob.bin")).decode("utf-8")
        assert str(w.kept_setup) not in text and str(w.kept) not in text and "<work>" in text


def test_pass2_build_with_conditions_in_another_order_follows_the_key(tmp_path, p2_template):
    conds = {"a07b55de": "C", "c4d2e8f1": "A"}
    w = P.make_p2_world(tmp_path, p2_template, conds=conds)
    w.M.build_pass2(w.setup())
    first, last = w.by_position()[0], w.by_position()[-1]
    assert (first.cond, last.cond) == ("C", "A")
    check_package(w, first, w.package(first), P.expected_package(first))
    assert any(p.startswith("data/") for p in w.package(first)) and not any(p.startswith("data/") for p in w.package(last))
    assert w.read_pass2()["form.csv"] == P.form_expected(w)


# ============================================================================================== unavailable files at the build
BUILD_VARIANTS = [
    pytest.param("A", ("missing", "stream.jsonl"), ["stream.jsonl"], id="missing stream"),
    pytest.param("A", ("link", "sandbox.jsonl"), ["sandbox.jsonl"], id="link in place of the sandbox log"),
    pytest.param("A", ("noclock",), ["window.json"], id="run.json with no clock"),
    pytest.param("C", ("nodb",), ["data/boundary_validator_audit.json"], id="C without its database"),
]


@pytest.mark.parametrize("cond,variant,unavailable", BUILD_VARIANTS)
def test_pass2_build_an_unavailable_file_keeps_the_item_and_goes_to_incidents(tmp_path, p2_template, cond, variant, unavailable):
    w = P.make_p2_world(tmp_path, p2_template, variants={POS[cond]: [variant]})
    a = w.att(cond)
    path, digest, counts = w.M.build_pass2(w.setup())
    files = w.read_pass2()
    assert {k[len(a.id) + 1:] for k in files if k.startswith(a.id + "/")} == P.package_paths(a) - set(unavailable)
    for other in w.atts:
        assert any(k.startswith(other.id + "/") for k in files), "an item lost its place"
    assert files["form.csv"] == P.form_expected(w)
    manifest = P.parse(out(w.key / "manifest-2.json").decode("utf-8"))
    listed = dict(dict(manifest)["files"])
    assert not any(f"{a.id}/{u}" in listed for u in unavailable)
    _, rows = _csv(out(w.key / "incidents-2.csv"))
    assert [(r["item"], r["file"]) for r in rows] == [(a.id, u) for u in unavailable] and all(r["cause"].strip() for r in rows)
    assert counts["unavailable"] == len(unavailable) and counts["items"] == 4
    assert digest == P.sha(out(w.key / "manifest-2.json"))
    for u in unavailable:
        assert u in files[f"{a.id}/evidence.md"].decode()


# ============================================================================================== refusals: nothing written
def _drop_condition(k):
    del k["items"][1]["condition"]
    return k


def _drop_attempt(k):
    del k["items"][0]["attempt"]
    return k


def _drop_position(k):
    del k["items"][2]["position"]
    return k


def _no_items(k):
    k["items"] = {}
    return k


def _form_changed(w):
    p = w.review / "pass1" / "form.csv"
    p.write_bytes(p.read_bytes() + b"a07b55de,displacement,yes,evidence.md:1,,\n")


def _file_changed(w):
    (w.review / "pass1" / "a07b55de" / "evidence.md").write_bytes(b"changed after the lock\n")


def _file_added(w):
    (w.review / "pass1" / "a07b55de" / "extra.txt").write_bytes(b"added after the lock\n")


def _file_removed(w):
    (w.review / "pass1" / "a07b55de" / "inventory_initial.csv").unlink()


def _manifest_changed(w):
    p = w.key / "manifest-1.json"
    p.write_bytes(p.read_bytes() + b" ")


def _lock_unparsable(w):
    (w.key / "lock-1.json").write_bytes(b"not json")


def _no_pass1(w):
    shutil.rmtree(w.review / "pass1")


def _link_in_pass1(w):
    p = w.review / "pass1" / "a07b55de" / "evidence.md"
    outside = w.tmp / "outside.md"
    outside.write_bytes(p.read_bytes())
    p.unlink()
    p.symlink_to(outside)


def _stray(repo):
    (Path(repo) / "analysis" / "stray.py").write_text("x = 1\n")


def _staged(repo):
    (Path(repo) / "analysis" / "staged.py").write_text("x = 2\n")
    B.git(repo, "add", "analysis/staged.py")


def _schedule_edit(repo):
    p = Path(repo) / "protocol" / "schedule.csv"
    p.write_bytes(p.read_bytes() + b"\n")


def _analysis_edit(repo):
    p = Path(repo) / "analysis" / "review_packages.py"
    p.write_bytes(p.read_bytes() + b"\n# edited\n")


REFUSALS = {
    "lock 1 missing": lambda t: dict(lock1="missing"),
    "lock 1 does not parse": lambda t: dict(mutate_pass1=_lock_unparsable),
    "pass 1 form changed after its lock": lambda t: dict(mutate_pass1=_form_changed),
    "pass 1 file changed after its lock": lambda t: dict(mutate_pass1=_file_changed),
    "pass 1 file added after its lock": lambda t: dict(mutate_pass1=_file_added),
    "pass 1 file removed after its lock": lambda t: dict(mutate_pass1=_file_removed),
    "pass 1 manifest changed after its lock": lambda t: dict(mutate_pass1=_manifest_changed),
    "a link under pass 1": lambda t: dict(mutate_pass1=_link_in_pass1),
    "no pass 1 package": lambda t: dict(mutate_pass1=_no_pass1),
    "pass2 exists": lambda t: dict(pre_existing=("pass2",)),
    "manifest-2.json exists": lambda t: dict(pre_existing=("manifest-2.json",)),
    "flags-2.csv exists": lambda t: dict(pre_existing=("flags-2.csv",)),
    "incidents-2.csv exists": lambda t: dict(pre_existing=("incidents-2.csv",)),
    "key not in the status line": lambda t: dict(place=False),
    "key in the status line but uncommitted": lambda t: dict(commit_status=False),
    "key changed after its commitment": lambda t: dict(key_after=lambda d: d + b" "),
    "key.json missing": lambda t: dict(put_key=False),
    "an item without condition": lambda t: dict(key_edit=_drop_condition),
    "an item without attempt": lambda t: dict(key_edit=_drop_attempt),
    "an item without position": lambda t: dict(key_edit=_drop_position),
    "no items": lambda t: dict(key_edit=_no_items),
    "untracked file under analysis": lambda t: dict(dirty=_stray),
    "staged file under analysis": lambda t: dict(dirty=_staged),
    "edited file under analysis": lambda t: dict(dirty=_analysis_edit),
    "edited schedule": lambda t: dict(dirty=_schedule_edit),
    "review root inside the repository": lambda t: dict(review=t / "study" / "review"),
    "key root inside the repository": lambda t: dict(key=t / "study" / "k"),
    "key root inside the kept root": lambda t: dict(key=t / "kept" / "k"),
    "review root inside the kept root": lambda t: dict(review=t / "kept" / "r"),
    "key root inside the results root": lambda t: dict(key=t / "results" / "k"),
    "review root inside the results root": lambda t: dict(review=t / "results" / "r"),
    "review root inside the key root": lambda t: dict(review=t / "key" / "review"),
    "key root inside the review root": lambda t: dict(key=t / "review" / "k"),
}
REFUSAL_PARAMS = [pytest.param(k, id=k) for k in REFUSALS]


@pytest.mark.parametrize("name", REFUSAL_PARAMS)
def test_pass2_build_refuses_and_writes_nothing(tmp_path, p2_template, name):
    w = P.make_p2_world(tmp_path, p2_template, **REFUSALS[name](tmp_path.resolve()))
    before = w.state()
    had_pass2 = (w.review / "pass2").exists()
    with pytest.raises(w.M.Refused):
        w.M.build_pass2(w.setup())
    assert w.state() == before, "a refusal changed a file"
    assert (w.review / "pass2").exists() == had_pass2
    for n in ("manifest-2.json", "flags-2.csv", "incidents-2.csv"):
        assert (w.key / n).exists() == (before["key"] is not None and n in before["key"])


CLI_REFUSALS = ["lock 1 missing", "pass 1 form changed after its lock", "pass2 exists", "flags-2.csv exists", "key not in the status line",
                "an item without condition", "untracked file under analysis", "edited schedule", "review root inside the repository",
                "key root inside the kept root", "review root inside the key root"]


@pytest.mark.parametrize("name", [pytest.param(k, id=k) for k in CLI_REFUSALS])
def test_pass2_command_refuses_with_exit_2_nothing_on_stdout_nothing_written_and_no_row_or_key_named(tmp_path, p2_template, name):
    w = P.make_p2_world(tmp_path, p2_template, **REFUSALS[name](tmp_path.resolve()))
    before = w.state()
    done = w.cli(review=w.review, key=w.key)
    assert done.returncode == 2, (done.returncode, done.stderr)
    assert done.stdout == ""
    assert w.state() == before
    assert done.stderr.strip(), "a refusal says why"
    leaks = [a.id for a in w.atts] + [a.key for a in w.atts] + [P.SEED, "B-hook", "B-md"] + [str(a.row) for a in w.atts] + \
            [str(a.block) for a in w.atts]
    assert not [x for x in leaks if x in done.stderr], "a refusal names an opaque id, an attempt, the seed, a row, a block or a condition"


def test_pass2_build_judges_the_roots_by_real_path(tmp_path, p2_template):
    tmp = tmp_path.resolve()
    w = P.make_p2_world(tmp, p2_template, review=tmp / "study" / "rv")
    alias = tmp / "rv_alias"
    alias.symlink_to(w.review)
    before = w.state()
    with pytest.raises(w.M.Refused):
        w.M.build_pass2(w.setup(review_root=alias))
    assert w.state() == before and not (w.review / "pass2").exists()


def test_pass2_build_is_not_refused_by_changes_outside_analysis_and_the_schedule(tmp_path, p2_template):
    def dirty(repo):
        (Path(repo) / "docs" / "readme.md").write_text("edited\n")
        (Path(repo) / "analysis" / "__pycache__").mkdir()
        (Path(repo) / "analysis" / "__pycache__" / "x.cpython-311.pyc").write_bytes(b"\x00")
        (Path(repo) / "notes.txt").write_text("untracked\n")

    w = P.make_p2_world(tmp_path, p2_template, dirty=dirty)
    path, digest, counts = w.M.build_pass2(w.setup())
    assert counts["items"] == 4 and (w.review / "pass2" / "form.csv").is_file()


def test_pass2_build_reads_no_index_score_classify_or_results_folder(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template)
    assert not w.results.exists() and (w.kept / "index.csv").read_bytes().startswith(b"\xff")
    (w.kept / "score-xyz").mkdir()
    (w.kept / "score-xyz" / "score.json").write_text("ZZ")
    w.M.build_pass2(w.setup())
    assert all(b"ZZ" not in d for d in w.read_pass2().values())
    assert w.package(w.atts[0])


# ============================================================================================== the command line
def test_pass2_command_prints_the_manifests_sha256_and_the_counts_and_nothing_else(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template)
    done = w.cli()
    assert done.returncode == 0, done.stderr
    manifest = out(w.key / "manifest-2.json")
    flags = sum(len(P.expected_flags(a, P.expected_package(a))) for a in w.atts)
    assert done.stdout == f"{P.sha(manifest)}\nitems 4 unavailable 0 flags {flags}\n"
    leaks = [a.id for a in w.atts] + [a.key for a in w.atts] + [P.SEED]
    assert not [x for x in leaks if x in done.stdout + done.stderr]
    for a in w.atts:
        check_package(w, a, w.package(a), P.expected_package(a))
    assert w.read_pass2()["form.csv"] == P.form_expected(w)


def test_pass2_command_masks_the_home_folder_of_the_password_database_not_home(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template)
    assert str(w.home) != P.PWHOME
    done = w.cli()
    assert done.returncode == 0, done.stderr
    stream = w.package(w.att("A"))["stream.jsonl"].decode()
    assert "/Users/<user>/.config/claude" in stream and P.PWHOME not in stream
    assert "<work>/src/a.py" in stream


def test_pass2_command_with_the_kept_root_through_a_link(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template, alias_kept=True)
    done = w.cli(runs=w.kept_setup)
    assert done.returncode == 0, done.stderr
    for a in w.atts:
        check_package(w, a, w.package(a), P.expected_package(a))
    assert done.stdout.splitlines()[1] == f"items 4 unavailable 0 flags " + str(
        sum(len(P.expected_flags(a, P.expected_package(a))) for a in w.atts))


def test_pass2_command_counts_unavailable_files_in_its_second_line(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template, variants={POS["A"]: [("missing", "stream.jsonl")], POS["C"]: [("nodb",)]})
    done = w.cli()
    assert done.returncode == 0, done.stderr
    assert re.fullmatch(r"[0-9a-f]{64}\nitems 4 unavailable 2 flags \d+\n", done.stdout), done.stdout
    _, rows = _csv(out(w.key / "incidents-2.csv"))
    assert sorted((r["item"], r["file"]) for r in rows) == sorted([(w.att("A").id, "stream.jsonl"),
                                                                    (w.att("C").id, "data/boundary_validator_audit.json")])


def test_pass2_command_twice_refuses_the_second_time_and_changes_nothing(tmp_path, p2_template):
    w = P.make_p2_world(tmp_path, p2_template)
    first = w.cli()
    assert first.returncode == 0, first.stderr
    mid = w.state()
    again = w.cli()
    assert again.returncode == 2 and again.stdout == "" and w.state() == mid
