"""Regression tests of specs/review_packages.md, `build --pass 2` detail 3 (and R9's sentence on it), for the order the shift lost
when an item's date-times are written in different precisions: from the least of `2026-01-01T00:00:00.500Z`,
`2026-01-01T00:00:00.900Z` and `2026-01-01T00:00:01Z` the third was truncated to `1970-01-01T00:00:00Z`, before the second (the
author's case, 17 December 2026). The record then took the wall clock's origin as the least reading truncated to the coarsest
precision a date-time of the item is written in; its revision of the same day (commit af53c6c) counts every clock from the start of the
attempt's window, the wall clock's truncated to the whole second, so no date-time is truncated. The unit tests of `shift_origins`, `shift`
and `least_readings` below test helpers the record no longer names (they still hold of those functions); the guard and the test through
`item_pass2` follow the revised record. Written by the main session at the author's request, not blind. Synthetic values and worlds only
(pass2_builders, under tmp_path)."""
from __future__ import annotations

import json
import os
import random
import re
from decimal import Decimal
from pathlib import Path

import pytest

import packages_builders as B
import pass2_builders as P
from packages_builders import M, template_repo  # noqa: F401  (fixtures)
from pass2_builders import p2_template  # noqa: F401  (fixture)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC") or REPO / "specs" / "review_packages.md")
NS = P.NS
BASE = P.BASE
POS = {c: p for _, p, c, _ in P.ITEMS}

SPEC_TEXTS = (
    "The window of a clock runs from the least to the greatest reading of `run.json`'s `clock.steps` (`t_wall`, `t_mono`, `t_mach`, "
    "`t_mach_cont`), ends included; its origin is its start, the wall clock's truncated towards the past to the whole second, so that no "
    "date-time and no epoch number is truncated.",
    "A reading inside its window becomes its difference from the origin: a number exactly, in decimal, an integer staying an integer; a "
    "date-time in its own form and precision, counted from `1970-01-01T00:00:00` UTC",
    "`window.json`'s first step is 0 on `mono`, `mach` and `continuous` and less than one second on the wall clock.",
)
CASE = "2026-01-01T00:00:00.500Z 2026-01-01T00:00:00.900Z 2026-01-01T00:00:01Z"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def ns(y, mo, d, h=0, mi=0, s=0, frac=0) -> int:
    return P.ns_of(y, mo, d, h, mi, s, frac)


def test_shift_regression_data_matches_the_spec():
    text = norm(SPEC.read_text(encoding="utf-8"))
    missing = [t for t in SPEC_TEXTS if norm(t) not in text]
    assert not missing, f"the record no longer holds: {missing}"


# ---------------------------------------------------------------------------------------------- the author's case
def test_shift_regression_the_authors_case_has_a_whole_second_origin(M):
    assert M.shift_origins([CASE]) == {"wall": ns(2026, 1, 1)}


def test_shift_regression_the_authors_case_keeps_order_precision_and_exact_differences(M):
    origins = M.shift_origins([CASE])
    assert M.shift(CASE, origins) == "1970-01-01T00:00:00.500Z 1970-01-01T00:00:00.900Z 1970-01-01T00:00:01Z"


def test_shift_regression_the_authors_case_in_three_strings_of_a_json_value(M):
    value = [{"a": "2026-01-01T00:00:00.900Z"}, {"b": ["2026-01-01T00:00:01Z"]}, "2026-01-01T00:00:00.500Z"]
    origins = M.shift_origins([value])
    assert origins == {"wall": ns(2026, 1, 1)}
    assert M.shift(value, origins) == [{"a": "1970-01-01T00:00:00.900Z"}, {"b": ["1970-01-01T00:00:01Z"]},
                                       "1970-01-01T00:00:00.500Z"]


# ---------------------------------------------------------------------------------------------- the origin
def test_shift_regression_one_precision_keeps_the_least_reading_at_0(M):
    values = ["2026-01-01T00:00:00.900Z", "2026-01-01T00:00:00.500Z"]
    origins = M.shift_origins(values)
    assert origins == {"wall": ns(2026, 1, 1, frac=500_000_000)}
    assert [M.shift(v, origins) for v in values] == ["1970-01-01T00:00:00.400Z", "1970-01-01T00:00:00.000Z"]


def test_shift_regression_the_coarsest_precision_is_the_fewest_fraction_digits_over_the_three_forms(M):
    values = ["2026-12-17T10:00:00.123456789Z",                 # the least reading, 9 digits
              "2026-12-17 11:00:00.250000+0100",                # 6 digits
              "2026-12-17 10:00:01.750"]                        # 3 digits, no zone: the coarsest
    origins = M.shift_origins(values)
    assert origins == {"wall": ns(2026, 12, 17, 10, frac=123_000_000)}
    assert [M.shift(v, origins) for v in values] == ["1970-01-01T00:00:00.000456789Z", "1970-01-01 00:00:00.127000+0000",
                                                     "1970-01-01 00:00:01.627"]


def test_shift_regression_a_date_time_without_fraction_makes_the_origin_a_whole_second(M):
    values = ["2026-12-17 10:00:05", "2026-12-17T10:00:00.999999999Z", "2026-12-17 11:00:03.5+0100"]
    origins = M.shift_origins(values)
    assert origins == {"wall": ns(2026, 12, 17, 10)}
    assert [M.shift(v, origins) for v in values] == ["1970-01-01 00:00:05", "1970-01-01T00:00:00.999999999Z",
                                                     "1970-01-01 00:00:03.5+0000"]


def test_shift_regression_t_wall_finer_than_every_date_time(M):
    values = [{"t_wall": Decimal(BASE) + Decimal("0.1234567")}, "2026-12-17T10:00:01.5Z"]
    origins = M.shift_origins(values)
    assert origins == {"wall": BASE * NS + 100_000_000}
    assert P.strict_eq(M.shift(values[0], origins), {"t_wall": Decimal("0.0234567")})
    assert M.shift(values[1], origins) == "1970-01-01T00:00:01.4Z"


def test_shift_regression_no_date_time_leaves_the_wall_origin_at_the_least_reading(M):
    values = [{"t_wall": Decimal(BASE) + Decimal("0.25")}, {"t_wall": BASE + 3}, "no date here"]
    assert M.shift_origins(values) == {"wall": BASE * NS + 250_000_000}
    assert M.shift_origins([]) == {}
    assert M.shift_origins(["no dates", {"n": 3}]) == {}


def test_shift_regression_date_times_in_object_keys_are_aside(M):
    # the key, to the second, would make the origin a whole second; the strings are both to the hundredth
    values = [{"2026-12-17T09:00:00Z": "2026-12-17T10:00:00.25Z"}, "2026-12-17T10:00:00.50Z"]
    assert M.shift_origins(values) == {"wall": ns(2026, 12, 17, 10, frac=250_000_000)}


def test_shift_regression_the_other_clocks_keep_their_least_readings(M):
    values = [{"t_mono": Decimal("50.25"), "t_mach": 900, "t_mach_cont": 1000},
              {"t_mono": 51, "mach_time": 950, "machTimestamp": 1100, "time": "2026-12-17T10:00:00Z"},
              "2026-12-17T10:00:00.5Z"]
    got = M.shift_origins(values)
    assert got == {"wall": ns(2026, 12, 17, 10), "mono": Decimal("50.25"), "mach": 900, "continuous": 1000}
    assert type(got["mach"]) is int and type(got["continuous"]) is int


def test_shift_regression_the_origin_is_never_after_the_least_reading(M):
    values = ["2026-12-17T10:00:00.999Z", "2026-12-17T10:00:02Z"]
    origins = M.shift_origins(values)
    least = M.least_readings(values)
    assert origins == {"wall": ns(2026, 12, 17, 10)}
    assert origins["wall"] <= least["wall"] and least["wall"] - origins["wall"] < NS


# ---------------------------------------------------------------------------------------------- order and exact differences
def _sweep(seed: int) -> list[tuple[int, int]]:
    """(nanoseconds, fraction digits) of 12 date-times within 3 s of 2026-12-17T10:00:00Z, each a whole multiple of its unit."""
    rng = random.Random(seed)
    out = []
    for _ in range(12):
        digits = rng.choice([0, 0, 1, 2, 3, 3, 6, 9])
        unit = 10 ** (9 - digits)
        out.append((ns(2026, 12, 17, 10) + rng.randrange(0, 3 * NS) // unit * unit, digits))
    return out


@pytest.mark.parametrize("seed", range(20))
def test_shift_regression_mixed_precisions_keep_order_digits_and_exact_differences(M, seed):
    found = _sweep(seed)
    texts = [P.fmt_ns(t, form="Z", digits=d) for t, d in found]
    origins = M.shift_origins(texts)
    shifted = [M.shift(t, origins) for t in texts]
    back = [M.find_datetimes(s) for s in shifted]
    assert all(len(b) == 1 for b in back), shifted
    values = [b[0][2] for b in back]
    for (t, d), s, v in zip(found, shifted, values):
        assert len(s) == len(P.fmt_ns(t, form="Z", digits=d)), f"{s} lost or gained digits"
        assert v - values[0] == t - found[0][0], f"{s}: the difference is not exact"
    assert 0 <= min(values) < 10 ** (9 - min(d for _, d in found))


# ---------------------------------------------------------------------------------------------- through build --pass 2
def test_shift_regression_an_item_with_the_authors_case_keeps_its_order(tmp_path, p2_template):
    """Item A's sandbox log replaced by the author's case in a window: one reading 1.5 s before the item's base (before the window, which
    starts 0.25 s before it), then 1.5 s (3 digits), 1.9 s (3 digits) and 2 s (no fraction) after it, and one 9 s after it (after the window,
    which ends 8 s after it). R9 as revised on 17 December 2026 counts the wall clock from the window's start truncated to the whole second
    (1 s before the base), so none is truncated and the order is kept; the two outside the window are `<before>` and `<after>`."""
    base = BASE * NS                                                     # item A, position 1
    lines = [json.dumps({"timestamp": P.fmt_ns(base - 1_500_000_000, form="Z", digits=3), "eventMessage": "zero"}),
             json.dumps({"timestamp": P.fmt_ns(base + 1_500_000_000, form="Z", digits=3), "eventMessage": "one"}),
             json.dumps({"timestamp": P.fmt_ns(base + 1_900_000_000, form="Z", digits=3), "eventMessage": "two"}),
             json.dumps({"timestamp": P.fmt_ns(base + 2_000_000_000, form="Z", digits=0), "eventMessage": "three"}),
             json.dumps({"timestamp": P.fmt_ns(base + 9_000_000_000, form="Z", digits=3), "eventMessage": "four"})]
    w = P.make_p2_world(tmp_path, p2_template, variants={POS["A"]: [("bad", "sandbox.jsonl", ("\n".join(lines) + "\n").encode())]})
    a = w.att("A")
    res = w.M.item_pass2(w.setup(), a.item_dict())
    files = res["files"]
    sandbox = [dict(P.parse(l))["timestamp"] for l in P.split_lines(files["sandbox.jsonl"])]
    assert sandbox == ["<before>", "1970-01-01T00:00:02.500Z", "1970-01-01T00:00:02.900Z", "1970-01-01T00:00:03Z", "<after>"]
    gaps = [dict(P.parse(l)) for l in P.split_lines(files["writes/gaps.jsonl"])]
    assert gaps[0]["before_time"] == "1970-01-01T00:00:01.500000000Z" and gaps[0]["after_time"] == "1970-01-01T00:00:03.250000000Z"
    start = dict(dict(dict(P.parse(files["window.json"].decode()))["steps"])["captures_start"])
    assert P.lenient_eq(start["t_wall"], Decimal("0.75"))
    found = []
    for pkg, data in files.items():
        if pkg in ("condition.txt", "evidence.md"):
            continue
        if pkg.endswith(".jsonl"):
            for ok, v in P.parse_lines(data):
                P.readings(v, found)
        elif pkg.endswith(".json"):
            P.readings(P.parse(data.decode("utf-8")), found)
        else:
            P.readings(data.decode("utf-8"), found)
    wall = [v for clock, v in found if clock == "wall"]
    assert min(wall) == 750_000_000, "the least wall reading is the window's first step: 0.75 s above the origin, under one second"
