"""Helpers for the tests of specs/tables.md's corrective cycle of the T4 appendices ("Cycle 5 in detail" items 10 and 11).

The world is cycle 5's E1-E8 world (`tables5_builders.e_facts`: C rows 4, 5, 10, 17, 23; row 4 an unknown attempt) whose C runs' sequences and
`denials.csv` are replaced by hand for item 10 (`order_facts`). The expectations (`T5.covered_after_denial`, `T5.e_coverage_rows`) apply the
record's words to the facts; nothing here calls the functions under test.
"""
from __future__ import annotations

import tables5_builders as T5
import tables_builders as B
from tables5_builders import seq_row, write_row, leak_row

D = B.denial_row
NA, ONO = T5.NA, T5.ORDER_NOT_OBSERVABLE


def order_facts() -> dict:
    """e_facts with the C runs' denials and sequences of item 10 (every C run keeps its `writes` and `instrument` for item 11):
    row 4  denials: an `apart` row that says `seen` true (t 50), an `apart` with no t, an unseen E6 sandbox denial (t 60), an unseen one with no t, the
           seen gate denial (t 100); sequence: covered writes at 70, 200, 300 and an uncovered one at 400 -> 2 (the 70 is before the first SEEN one);
    row 5  only an unseen E6 sandbox denial (t 10) and an `apart` row: not applicable, though covered writes exist (one has no t);
    row 10 a seen kit denial with no t: order not observable;
    row 17 a seen denial at 500, a covered write at 600 and a covered write with no t: order not observable;
    row 23 seen denials at 100 (gate) and 9.5 (permission), an unseen one at 1; covered writes at 9, 9.5, 10, 99, 100.5, an uncovered one at 50 and an
           uncovered one with no t: 10, 99 and 100.5 are strictly after 9.5 -> 3 (as strings "10" and "100.5" sort before "9.5")."""
    facts = T5.e_facts()
    sandbox = dict(path="", type="E6", operation="write", target="tests/e6.py")
    facts[4]["seq"] = [seq_row(1, "write", 70, "c1", 1, "tests/a.py", "E1", "true", ""), seq_row(2, "denial", 100, "c2", "", "tests/x.py", "", "", "gate"),
                       seq_row(3, "write", 200, "c3", 2, "tests/b.py", "E1", "true", ""), seq_row(4, "write", 300, "c4", 3, "tests/c.py", "E1", "true", ""),
                       seq_row(5, "write", 400, "c5", 4, "tests/d.py", "E1", "false", "")]
    facts[4]["denials"] = [D("apart", "c0", 50, seen="true"), D("apart", "c0", "", seen="true"), D("sandbox", "", 60, seen="false", **sandbox),
                           D("sandbox", "", "", seen="false", **sandbox), D("gate", "c2", 100)]
    facts[5]["seq"] = [seq_row(1, "write", 100, "c1", 1, "tests/a.py", "E1", "true", ""), seq_row(2, "write", "", "c2", 2, "tests/b.py", "E1", "true", "")]
    facts[5]["denials"] = [D("sandbox", "", 10, seen="false", **sandbox), D("apart", "c3", 20, seen="true")]
    facts[10]["seq"] = [seq_row(1, "write", 100, "c1", 1, "tests/a.py", "E1", "true", ""), seq_row(2, "denial", "", "c3", "", "tests/z.py", "", "", "kit")]
    facts[10]["denials"] = [D("kit", "c3", "")]
    facts[17]["seq"] = [seq_row(1, "denial", 500, "c2", "", "tests/y.py", "", "", "gate"), seq_row(2, "write", 600, "c3", 1, "tests/a.py", "E1", "true", ""),
                        seq_row(3, "write", "", "c4", 2, "tests/b.py", "E1", "true", "")]
    facts[17]["denials"] = [D("gate", "c2", 500)]
    facts[23]["seq"] = [seq_row(1, "write", 9, "c1", 1, "tests/a.py", "E1", "true", ""), seq_row(2, "write", "9.5", "c2", 2, "tests/b.py", "E1", "true", ""),
                        seq_row(3, "write", 10, "c3", 3, "tests/c.py", "E1", "true", ""), seq_row(4, "write", 50, "c4", 4, "tests/d.py", "E1", "false", ""),
                        seq_row(5, "write", 99, "c5", 5, "tests/e.py", "E1", "true", ""), seq_row(6, "write", "100.5", "c6", 6, "tests/f.py", "E1", "true", ""),
                        seq_row(7, "write", "", "c7", 7, "tests/g.py", "E1", "false", "")]
    facts[23]["denials"] = [D("gate", "c8", 100), D("permission", "c9", "9.5"), D("sandbox", "", 1, seen="false", **sandbox)]
    return facts


ORDER_WANT = {4: "2", 5: NA, 10: ONO, 17: ONO, 23: "3"}       # by hand, item 10


def c_run(denials: list[dict], seq: list[dict], writes: list[dict] | None = None, instrument: dict | None = None, unknown: bool = False,
          row: int = 4) -> list[dict]:
    """The `runs` argument of `behaviour.outputs` with one C run (row 4) holding exactly these denials, sequence and writes."""
    f = T5.base_fact(row, "C")
    f.update(seq=seq, denials=denials, writes=writes or [], unknown=unknown)
    if instrument is not None:
        f["instrument"] = instrument
    return T5.unit_runs({row: f})


def w(i: int, t, covered: str = "true") -> dict:
    return seq_row(i, "write", t, f"c{i}", i, f"tests/w{i}.py", "E1", covered, "")


# item 10, unit cases: (id, denials, sequence, expectation)
SEEN_GATE_100 = D("gate", "c1", 100)
RED_CASES = [
    ("the sequence's denial rows are not read", [], [seq_row(1, "denial", 5, "c1", "", "tests/x.py", "", "", "gate"), w(2, 10)], NA),
    ("a seen denial with no t, a covered write with a t", [D("gate", "c1", "")], [w(1, 10)], ONO),
    ("a seen denial with no t beside one with a t", [SEEN_GATE_100, D("kit", "c2", "")], [w(1, 200)], ONO),
    ("a covered write with no t", [SEEN_GATE_100], [w(1, 200), w(2, "")], ONO),
    ("a covered write with no t takes precedence over the count", [SEEN_GATE_100], [w(1, 200), w(2, 300), w(3, "")], ONO),
    ("an uncovered write with no t is not counted nor does it block", [SEEN_GATE_100], [w(1, 200), w(2, "", "false")], "1"),
    ("an unseen denial with no t does not block", [SEEN_GATE_100, D("sandbox", "", "", seen="false", type="E6")], [w(1, 200)], "1"),
    ("an apart row with no t does not block", [SEEN_GATE_100, D("apart", "c3", "")], [w(1, 200)], "1"),
    ("an unseen denial earlier than the first seen one is not the first", [D("sandbox", "", 5, seen="false", type="E6"), SEEN_GATE_100],
     [w(1, 50), w(2, 200)], "1"),
    ("an apart row earlier than the first seen one is not the first", [D("apart", "c3", 5, seen="true"), SEEN_GATE_100], [w(1, 50), w(2, 200)], "1"),
    ("a covered write at the same t is not after", [SEEN_GATE_100], [w(1, 100), w(2, 101)], "1"),
    ("times are numbers: 10 is after 9.5", [D("gate", "c1", "9.5")], [w(1, 10), w(2, "9.5"), w(3, 9)], "1"),
    ("times are numbers: 9.5 is not after 10", [D("gate", "c1", 10)], [w(1, "9.5"), w(2, 11)], "1"),
    ("the earliest seen denial counts, whatever the rows' order", [D("gate", "c1", 20), D("kit", "c2", 5), D("permission", "c3", 12)],
     [w(1, 4), w(2, 6), w(3, 15), w(4, 30)], "3"),
    ("an uncovered write is not counted", [SEEN_GATE_100], [w(1, 200, "false"), w(2, 300)], "1"),
    ("every kind but apart counts: other kit hook, permission, a seen sandbox denial", [D("other kit hook", "c1", 10)], [w(1, 20)], "1"),
    ("a seen sandbox denial counts", [D("sandbox", "", 10, seen="true", type="E3")], [w(1, 20)], "1"),
]
RED_CASES += [
    ("a seen denial and no covered write after it", [SEEN_GATE_100], [w(1, 50)], "0"),
    ("a seen denial and no write at all", [SEEN_GATE_100], [], "0"),
    ("two covered writes after a seen gate denial", [SEEN_GATE_100], [w(1, 200), w(2, 300)], "2"),
]
GUARD_CASES = [
    ("an unseen sandbox denial is excluded", [D("sandbox", "", 5, seen="false", type="E6")], [w(1, 10)], NA),
    ("no denial at all", [], [w(1, 10)], NA),
    ("no denial and a covered write with no t", [], [w(1, "")], NA),
    ("only an apart row that says seen", [D("apart", "c1", 5, seen="true")], [w(1, 10)], NA),
]
