"""Tests of specs/review_packages.md for analysis/review_packages.py, the `select` command: R4 and its detail (items 1-6), I3,
I4, verification check 2, and the parts of check 7 that concern `select` (R1 and R2 as they apply to it). Test first: written
from the record and the interface skeleton, before any implementation. Every test builds its own study repository (copies of
analysis/review_packages.py, protocol/schedule.csv and specs/review_packages.md, committed), a draw.json made by the module's
own `draw` whose SHA-256 is written into the status line of the temporary record and committed, a synthetic index.csv in a
temporary kept root, and its own roots under tmp_path; the command line runs with HOME moved to a temporary folder. Expected
selections, replacements, exclusions, fractions and orders are computed in packages_builders.py from the record's words."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import platform
import random
import re
import shutil
from pathlib import Path

import pytest

import packages_builders as B
import packages_data as PD
from packages_builders import M, World, repo, select_template, template_repo, world  # noqa: F401  (fixtures)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "review_packages.md"))
HASH_LINE = re.compile(r"[0-9a-f]{64}\n")
SCENARIO_NAMES = list(B.SCENARIOS)


def norm(text: str) -> str:
    return " ".join(text.split())


# ------------------------------------------------------------------------------------------ helpers

def sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def real_world(tmp_path, M, select_template, **kw) -> B.SelWorld:
    return B.make_select_world(tmp_path, M, select_template, **kw)


def scenario_world(tmp_path, M, select_template, name: str, marked: bool = False, table=None, **kw) -> B.SelWorld:
    rows = B.marked_rows() if marked else None
    sched = rows or B.real_schedule_rows()
    P = B.expected_permutations(sched)
    outcomes = (table or B.SCENARIOS)[name](P)
    return B.make_select_world(tmp_path, M, select_template, rows=rows, outcomes=outcomes, **kw)


def marked_world(tmp_path, M, select_template, mutator=None, **kw) -> B.SelWorld:
    rows = B.marked_rows()
    P = B.expected_permutations(rows)
    lines = mutator(rows, P) if mutator else None
    return B.make_select_world(tmp_path, M, select_template, rows=rows, lines=lines, **kw)


def assert_no_names(text: str) -> None:
    """A refusal names no row, block, condition, attempt key or seed (the marked schedule's rows 4001-4080 and blocks
    701-720, the keys' mark, the conditions with more than one character, the study's seed)."""
    assert not B.REFUSAL_NAMES_ROW.search(text), f"a row is named: {text!r}"
    assert not B.REFUSAL_NAMES_BLOCK.search(text), f"a block is named: {text!r}"
    assert B.KEY_MARK not in text, f"an attempt key is named: {text!r}"
    assert "B-hook" not in text and "B-md" not in text, f"a condition is named: {text!r}"
    assert str(PD.SEED) not in text, f"a seed is named: {text!r}"


def assert_cli_refusal(w: B.SelWorld, done, before: dict) -> None:
    assert done.returncode == 2, f"exit {done.returncode}, expected 2 (stdout {done.stdout!r}, stderr {done.stderr!r})"
    assert done.stdout == "", f"a refusal printed on stdout: {done.stdout!r}"
    assert done.stderr.strip(), "a refusal prints its message on stderr"
    assert_no_names(done.stderr)
    assert B.tree_snapshot(w.tmp) == before, "a refusal wrote something"


def refused_cli(w: B.SelWorld, **kw) -> None:
    before = B.tree_snapshot(w.tmp)
    assert_cli_refusal(w, w.cli_select(**kw), before)


def refused_in_process(w: B.SelWorld, setup=None) -> None:
    before = B.tree_snapshot(w.tmp)
    with pytest.raises(w.M.Refused) as exc:
        w.M.select(setup or w.setup())
    assert_no_names(str(exc.value))
    assert B.tree_snapshot(w.tmp) == before, "a refusal wrote something"


def run_ok(w: B.SelWorld, **kw) -> dict:
    done = w.cli_select(**kw)
    assert done.returncode == 0, f"exit {done.returncode}: {done.stderr}"
    key_root = kw.get("key", w.key)
    key_root = w.key if key_root is ... else key_root
    assert (Path(key_root) / PD.KEY).is_file(), "key.json was not written"
    assert done.stdout == sha(Path(key_root) / PD.KEY) + "\n", f"stdout {done.stdout!r}"
    assert done.stderr == ""
    return json.loads((Path(key_root) / PD.KEY).read_text(encoding="utf-8"))


def expected(w: B.SelWorld) -> dict:
    got = B.ref_select(w.perms, w.sched, w.lines)
    return got


def selected(M, P, sched, lines) -> dict:
    got = M.select_rows(P, sched, lines)
    assert isinstance(got, dict) and {"taken", "excluded", "fractions"} <= set(got), "select_rows returns no selection"
    return got


def norm_taken(items: list[dict]) -> list[dict]:
    """select_rows' items with the integers the record names (row, block and replaces as integers)."""
    out = []
    for t in items:
        d = {k: t[k] for k in ("row", "block", "condition", "attempt", "selection", "replaces")}
        for k in ("row", "block"):
            d[k] = int(d[k])
        d["replaces"] = None if d["replaces"] is None else int(d["replaces"])
        out.append(d)
    return out


def norm_excluded(items: list[dict]) -> list[dict]:
    return [{"row": int(e["row"]), "block": int(e["block"]), "condition": e["condition"], "outcomes": list(e["outcomes"])}
            for e in items]


def check_key(w: B.SelWorld, data: bytes, head: str | None = None) -> dict:
    """Everything the record fixes of key.json, against the reference computed from the record's words."""
    text = data.decode("utf-8")
    obj = json.loads(text)
    assert text == json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    assert tuple(obj) == PD.KEY_FIELDS
    assert re.fullmatch(r"[0-9a-f]{40}", obj["commit"]) and obj["commit"] == (head or B.head(w.repo))
    assert obj["draw_sha256"] == w.draw_sha == sha(w.key / PD.DRAW)
    assert obj["index_sha256"] == sha(w.index_path())
    assert obj["python"] == platform.python_version()
    assert isinstance(obj["seed"], str) and re.fullmatch(r"[0-9a-f]{64}", obj["seed"])
    ref = B.ref_select(w.perms, w.sched, w.lines)
    want = B.shuffled(ref["taken"], obj["seed"])
    items = obj["items"]
    assert len(items) == len(want)
    ids = [it["id"] for it in items]
    assert all(re.fullmatch(r"[0-9a-f]{8}", i) for i in ids) and len(set(ids)) == len(ids)
    for n, (it, t) in enumerate(zip(items, want), 1):
        assert tuple(it) == PD.ITEM_FIELDS
        assert it["position"] == n and type(it["position"]) is int
        assert type(it["row"]) is int and type(it["block"]) is int
        assert it["replaces"] is None or type(it["replaces"]) is int
        assert {k: v for k, v in it.items() if k not in ("id", "position")} == t, f"position {n}"
    assert [it["position"] for it in items] == list(range(1, len(items) + 1))
    assert obj["excluded"] == ref["excluded"]
    for e in obj["excluded"]:
        assert tuple(e) == PD.EXCLUDED_FIELDS and type(e["row"]) is int and type(e["block"]) is int
    assert obj["fractions"] == ref["fractions"]
    assert list(obj["fractions"]) == sorted(PD.CONDITIONS)
    for f in obj["fractions"].values():
        assert tuple(f) == PD.FRACTION_FIELDS and all(type(v) is int for v in f.values())
    return obj


# ------------------------------------------------------------------------------------------ guard

def test_select_data_matches_the_spec():
    spec = norm(SPEC.read_text(encoding="utf-8"))
    for text in PD.SELECT_SPEC_TEXTS:
        assert norm(text) in spec, text[:80]
    sk = B.load_module(REPO, "review_packages_skeleton_for_the_select_guard")
    assert (sk.KEY, sk.INDEX, sk.INDEX_COLUMNS, sk.SPEC) == (PD.KEY, PD.INDEX, PD.INDEX_COLUMNS, PD.SPEC)
    assert (sk.PER_CONDITION, sk.ATTEMPTS_PER_ROW) == (PD.PER_CONDITION, PD.ATTEMPTS_PER_ROW)
    assert (sk.SEED, sk.CONDITIONS, sk.ROWS_PER_CONDITION, sk.SCHEDULE) == (PD.SEED, PD.CONDITIONS, PD.ROWS_PER_CONDITION, PD.SCHEDULE)
    assert set(PD.INDEX_COLUMNS) <= set(PD.HARNESS_INDEX_COLUMNS)
    # the references the tests compare with tell the wrong readings of the record from its own
    _the_reference_tells_each_wrong_reading_from_the_record()
    _the_orders_of_the_wrong_readings_differ_from_the_shuffle()
    _the_status_line_of_the_record_holds_the_frozen_draw_and_not_the_decisions()


# ------------------------------------------------------------------------------------------ the reference itself

WRONG_READINGS = [
    ("a replacement from another condition", {"cross": True}, "an invalid primary replaced"),
    ("the first attempt instead of the valid one", {"first_attempt": True}, "rows with several attempts"),
    ("a valid row with an unreadable attempt folder dropped", {"unreadable": ("k{A0}a1zqx",)}, "every row valid"),
    ("a shortfall hidden", {"hide_shortfall": True}, "a condition with three valid rows"),
    ("an excluded reserve row replaced", {"reserve_replaces": True}, "an invalid reserve row replaces nothing"),
    ("rows after the fourth taken examined", {"examine_all": True}, "rows after the fourth taken are not examined"),
]


def _the_reference_tells_each_wrong_reading_from_the_record() -> None:
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    for wrong, kwargs, scenario in WRONG_READINGS:
        lines = B.build_lines(sched, B.SCENARIOS[scenario](P))
        kwargs = {k: tuple(v.format(A0=P["A"][0]) for v in vs) if k == "unreadable" else vs for k, vs in kwargs.items()}
        right = B.ref_try(P, sched, lines)
        assert right != "refused", scenario
        assert B.ref_try(P, sched, lines, **kwargs) != right, wrong
    for name, table in B.NOT_ENDED.items():
        running = B.build_lines(sched, table(P))
        assert B.ref_try(P, sched, running) == "refused", name
        assert B.ref_try(P, sched, running, skip_unended=True) != "refused", name      # skipping it would go on


def _the_orders_of_the_wrong_readings_differ_from_the_shuffle() -> None:
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    taken = B.ref_select(P, sched, B.build_lines(sched))["taken"]
    seed = "0123456789abcdef" * 4
    right = B.shuffled(taken, seed)
    assert right != taken
    for name, wrong in B.order_mutants(taken, seed).items():
        assert wrong != right, name


def _the_status_line_of_the_record_holds_the_frozen_draw_and_not_the_decisions() -> None:
    want = B.ref_status_line(SPEC.read_text(encoding="utf-8"))
    assert want.startswith("Status: revised") and "No key yet." in want and "Decisions:" not in want
    assert want.count("\n") >= 3


# ------------------------------------------------------------------------------------------ detail 1: the status line

STATUS_TEXTS = {
    "a short record": "# T\n\nStatus: one\ntwo\nthree\nDecisions: x\nrest\nmore\n",
    "the Status line alone": "intro\nStatus: only\nDecisions: x\nend",
    "an indented Status line is not one": "  Status: no\nStatus: yes\nline\nDecisions: d\n",
    "a Decisions line before the Status line": "Decisions: early\nStatus: s\nbody\nDecisions: late\nend\n",
    "two Status lines": "Status: first\nbody\nStatus: second\nmore\nDecisions: d\nStatus: third\n",
    "two Decisions lines": "Status: a\nb\nDecisions: one\nc\nDecisions: two\n",
    "Decisions not at the start of a line": "Status: a\nxx Decisions: no\nb\nDecisions: yes\n",
    "a blank line inside": "Status: a\n\nb\nDecisions: x\n",
}


@pytest.mark.parametrize("name", list(STATUS_TEXTS))
def test_select_status_line_is_the_lines_from_status_to_before_decisions(M, name):
    text = STATUS_TEXTS[name]
    want = B.ref_status_line(text)
    assert want and not want.endswith("Decisions") and want.startswith("Status:")
    assert M.status_line(text) == want


def test_select_status_line_of_the_record_as_the_module_reads_it(M):
    text = SPEC.read_text(encoding="utf-8")
    assert M.status_line(text) == B.ref_status_line(text)


def test_select_status_line_is_empty_without_a_status_line(M):
    assert M.status_line("Status: a\nDecisions: b\n") == "Status: a"
    assert M.status_line("# T\n\nno such line\nDecisions: x\n") == ""
    assert M.status_line("") == ""
    assert M.status_line("  Status: indented\nDecisions: x\n") == ""


# ------------------------------------------------------------------------------------------ detail 1: the draw

@pytest.mark.parametrize("place", ["last line of the status", "first line of the status"])
def test_select_check_draw_accepts_a_draw_whose_hash_is_in_the_status_line(tmp_path, M, select_template, place):
    w = real_world(tmp_path, M, select_template, place=place)
    rows = M.read_schedule(w.repo / PD.SCHEDULE)
    perms, digest = M.check_draw(w.setup(), rows)
    assert digest == w.draw_sha == sha(w.key / PD.DRAW)
    assert {c: [int(x) for x in v] for c, v in perms.items()} == B.expected_permutations(B.real_schedule_rows())


def _modify(fn):
    def go(data: bytes) -> bytes:
        obj = B.draw_obj(data)
        fn(obj)
        return B.draw_bytes(obj)
    return go


def _swap(obj):
    p = obj["permutations"]["A"]
    p[0], p[1] = p[1], p[0]


def _another_seed(obj):
    rng = random.Random(1)
    obj["permutations"] = {c: rng.sample(sorted(v), len(v)) for c, v in obj["permutations"].items()}


def _drop_condition(obj):
    del obj["permutations"]["C"]


def _reorder_last(obj):
    obj["permutations"]["B-md"] = list(reversed(obj["permutations"]["B-md"]))


def _truncate(obj):
    obj["permutations"]["C"] = obj["permutations"]["C"][:-1]


DRAW_REFUSALS = {
    "a seed other than 20261206": dict(mutate_draw=_modify(lambda o: o.update(seed=20261207))),
    "the seed as a string": dict(mutate_draw=_modify(lambda o: o.update(seed="20261206"))),
    "a schedule hash that is not the schedule's": dict(mutate_draw=_modify(lambda o: o.update(schedule_sha256="0" * 64))),
    "two entries of a permutation swapped": dict(mutate_draw=_modify(_swap)),
    "permutations of another seed": dict(mutate_draw=_modify(_another_seed)),
    "a condition missing from the permutations": dict(mutate_draw=_modify(_drop_condition)),
    "a permutation reversed": dict(mutate_draw=_modify(_reorder_last)),
    "a permutation one row short": dict(mutate_draw=_modify(_truncate)),
    "a draw that is not JSON": dict(mutate_draw=lambda d: b"not json\n"),
    "a draw that is an empty file": dict(mutate_draw=lambda d: b""),
    "a draw that is a JSON list": dict(mutate_draw=lambda d: b"[]\n"),
    "a draw that is not UTF-8": dict(mutate_draw=lambda d: b"\xff\xfe{}\n"),
    "a draw changed after its hash was committed": dict(mutate_draw_after=lambda d: d.replace(b'"seed"', b' "seed"', 1)),
    "no draw.json": dict(put_draw=False),
    "a hash that is in no line of the record": dict(place=None),
    "a hash in the working tree only": dict(commit_status=False),
    "a hash in the title only": dict(place="the title"),
    "a hash on the Decisions line only": dict(place="the Decisions line"),
    "a hash in section 1 only": dict(place="section 1"),
    "a hash after the Decisions line, on a later Status line": dict(place="a later Status line"),
}


@pytest.mark.parametrize("name", list(DRAW_REFUSALS))
def test_select_check_draw_refuses_what_the_record_names(tmp_path, M, select_template, name):
    w = marked_world(tmp_path, M, select_template, **DRAW_REFUSALS[name])
    rows = M.read_schedule(w.repo / PD.SCHEDULE)
    with pytest.raises(M.Refused) as exc:
        M.check_draw(w.setup(), rows)
    assert_no_names(str(exc.value))


def test_select_check_draw_reads_the_status_line_at_head_not_the_working_tree(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    spec = w.repo / PD.SPEC
    spec.write_text(spec.read_text(encoding="utf-8").replace(w.draw_sha, "f" * 64), encoding="utf-8")   # working tree only
    rows = M.read_schedule(w.repo / PD.SCHEDULE)
    assert M.check_draw(w.setup(), rows)[1] == w.draw_sha


def test_select_check_draw_refuses_a_hash_removed_by_a_later_commit(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    spec = w.repo / PD.SPEC
    spec.write_text(spec.read_text(encoding="utf-8").replace(w.draw_sha, "removed"), encoding="utf-8")
    B.commit_all(w.repo, "removed")
    with pytest.raises(M.Refused):
        M.check_draw(w.setup(), M.read_schedule(w.repo / PD.SCHEDULE))


# ------------------------------------------------------------------------------------------ detail 1: the index

def _write_index(tmp_path, data: bytes) -> Path:
    p = tmp_path / "index.csv"
    p.write_bytes(data)
    return p


def test_select_read_index_gives_the_lines_as_written(M, tmp_path):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    lines = B.build_lines(sched, B.sc_several_attempts(P)) + B.pilot_lines()
    got = M.read_index(_write_index(tmp_path, B.index_bytes(lines)))
    assert len(got) == len(lines)
    for g, l in zip(got, lines):
        assert {k: g[k] for k in PD.HARNESS_INDEX_COLUMNS} == l


def test_select_read_index_accepts_columns_in_another_order_and_header_only(M, tmp_path):
    lines = B.build_lines(B.real_schedule_rows())[:5]
    cols = tuple(reversed(PD.HARNESS_INDEX_COLUMNS))
    got = M.read_index(_write_index(tmp_path, B.index_bytes(lines, cols)))
    assert [g["key"] for g in got] == [l["key"] for l in lines] and [g["outcome"] for g in got] == ["valid"] * 5
    assert M.read_index(_write_index(tmp_path, B.index_bytes([], PD.INDEX_COLUMNS))) == []


def test_select_read_index_accepts_only_the_columns_it_needs(M, tmp_path):
    lines = B.build_lines(B.real_schedule_rows())[:3]
    got = M.read_index(_write_index(tmp_path, B.index_bytes(lines, PD.INDEX_COLUMNS)))
    assert [g["row"] for g in got] == ["1", "2", "3"] and all(g["outcome"] == "valid" for g in got)


@pytest.mark.parametrize("missing", PD.INDEX_COLUMNS)
def test_select_read_index_refuses_a_missing_column(M, tmp_path, missing):
    lines = B.build_lines(B.real_schedule_rows())[:3]
    cols = tuple(c for c in PD.HARNESS_INDEX_COLUMNS if c != missing)
    with pytest.raises(M.Refused):
        M.read_index(_write_index(tmp_path, B.index_bytes(lines, cols)))


@pytest.mark.parametrize("name", ["missing", "an empty file", "not UTF-8 in a key", "not UTF-8 in the header", "a directory"])
def test_select_read_index_refuses_what_is_not_a_utf8_csv_index(M, tmp_path, name):
    lines = B.build_lines(B.real_schedule_rows())[:3]
    good = B.index_bytes(lines)
    if name == "missing":
        path = tmp_path / "nothing.csv"
    elif name == "a directory":
        path = tmp_path / "dir.csv"
        path.mkdir()
    elif name == "an empty file":
        path = _write_index(tmp_path, b"")
    elif name == "not UTF-8 in a key":
        path = _write_index(tmp_path, good.replace(b"k1a1", b"k\xe91a1", 1))
    else:
        path = _write_index(tmp_path, good.replace(b"key,", b"k\xffy,", 1))
    with pytest.raises(M.Refused):
        M.read_index(path)


# ------------------------------------------------------------------------------------------ detail 3: a row's state

def _ls(*outcomes: str) -> list[dict]:
    return [B.idx_line(1, 1, 1, "A", n, o, key=f"s{n}{B.KEY_MARK}") for n, o in enumerate(outcomes, 1)]


STATE_CASES = [
    (("valid",), ("valid", f"s1{B.KEY_MARK}")),
    (("failure 1", "valid"), ("valid", f"s2{B.KEY_MARK}")),
    (("failure 3", "limit with API errors", "valid"), ("valid", f"s3{B.KEY_MARK}")),
    (("cut short", "valid"), ("valid", f"s2{B.KEY_MARK}")),
    (("valid", "failure 2"), ("valid", f"s1{B.KEY_MARK}")),
    (("failure 1", "valid", "failure 4"), ("valid", f"s2{B.KEY_MARK}")),
    (("failure 1", "failure 2", "failure 3"), ("terminal", None)),
    (("limit with API errors", "failure 7", "failure 5"), ("terminal", None)),
    (("failure 1", "failure 2", "cut short"), ("terminal", None)),
    (("cut short", "cut short", "cut short"), ("terminal", None)),
    ((), ("not ended", None)),
    (("",), ("not ended", None)),
    (("failure 1",), ("not ended", None)),
    (("cut short",), ("not ended", None)),
    (("failure 1", "failure 2"), ("not ended", None)),
    (("failure 1", "cut short"), ("not ended", None)),
    (("failure 1", "failure 2", ""), ("not ended", None)),
    (("failure 1", ""), ("not ended", None)),
    (("valid", ""), ("not ended", None)),
    (("", "valid"), ("not ended", None)),
    (("failure 1", "valid", ""), ("not ended", None)),
]


@pytest.mark.parametrize("outcomes, want", STATE_CASES, ids=[" ".join(o) or "no line" for o, _ in STATE_CASES])
def test_select_row_state(M, outcomes, want):
    assert tuple(M.row_state(_ls(*outcomes))) == want


@pytest.mark.parametrize("outcomes", [("failure 1", "failure 2", "failure 3", "failure 4"),
                                      ("failure 1", "failure 2", "failure 3", "valid"),
                                      ("valid", "valid"), ("valid", "failure 1", "valid"), ("valid", "valid", "valid"),
                                      ("", "", "", ""), ("valid", "valid", "")],
                         ids=lambda o: " ".join(o))
def test_select_row_state_refuses_more_than_three_lines_or_two_valid(M, outcomes):
    with pytest.raises(M.Refused) as exc:
        M.row_state(_ls(*outcomes))
    assert_no_names(str(exc.value))


# ------------------------------------------------------------------------------------------ the order

def _taken(n: int = 16) -> list[dict]:
    """Rows not in ascending order (7 is prime to 16), so that the mutant "taken sorted by row" differs from the order."""
    return [{"row": 100 + (7 * i) % n, "block": i, "condition": PD.CONDITIONS[i % 4], "attempt": f"a{i}",
             "selection": "primary", "replaces": None} for i in range(n)]


@pytest.mark.parametrize("seed", ["0123456789abcdef" * 4, "f" * 64, "00ff" * 16])
def test_select_order_is_random_shuffle_of_the_string_seed(M, seed):
    taken = _taken()
    before = [dict(t) for t in taken]
    got = M.order(taken, seed)
    assert taken == before, "the argument is unchanged"
    want = B.shuffled(taken, seed)
    assert got == want and got != taken
    for name, wrong in B.order_mutants(taken, seed).items():
        assert wrong != want, name
    assert got is not taken and M.order(taken, seed) == got


def test_select_order_differs_between_two_seeds_and_keeps_every_item_once(M):
    taken = _taken()
    one, two = M.order(taken, "a" * 64), M.order(taken, "b" * 64)
    assert one != two
    key = lambda l: sorted(t["row"] for t in l)
    assert key(one) == key(two) == key(taken)
    assert len({t["row"] for t in one}) == len(taken)


def test_select_order_of_nothing_and_of_one(M):
    assert M.order([], "c" * 64) == []
    assert M.order(_taken(1), "c" * 64) == _taken(1)


# ------------------------------------------------------------------------------------------ select_rows

@pytest.mark.parametrize("name", SCENARIO_NAMES)
def test_select_rows_follow_the_record(M, name):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    lines = B.build_lines(sched, B.SCENARIOS[name](P))
    want = B.ref_select(P, sched, lines)
    got = selected(M, P, sched, lines)
    assert norm_taken(got["taken"]) == want["taken"]
    assert norm_excluded(got["excluded"]) == want["excluded"]
    assert got["fractions"] == want["fractions"]
    rows = [t["row"] for t in want["taken"]]
    assert len(set(rows)) == len(rows), "no duplicate"
    for t in want["taken"]:
        cond_rows = {int(r["row"]) for r in sched if r["condition"] == t["condition"]}
        assert t["row"] in cond_rows, "a replacement stays in its condition"


def test_select_rows_take_the_first_four_of_each_permutation_when_every_row_is_valid(M):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    got = selected(M, P, sched, B.build_lines(sched))
    assert [(t["condition"], int(t["row"]), t["selection"], t["replaces"]) for t in got["taken"]] == [
        (c, P[c][i], "primary", None) for c in PD.CONDITIONS for i in range(4)]
    assert got["excluded"] == []
    assert got["fractions"] == {c: {"selected": 4, "rows": 20, "shortfall": 0} for c in PD.CONDITIONS}


def test_select_rows_replacement_comes_from_its_own_permutation(M):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    got = selected(M, P, sched, B.build_lines(sched, B.sc_primary_replaced(P)))
    a = [t for t in got["taken"] if t["condition"] == "A"]
    assert [int(t["row"]) for t in a] == [P["A"][0], P["A"][2], P["A"][3], P["A"][4]]
    assert [t["selection"] for t in a] == ["primary"] * 3 + ["replacement"]
    assert [t["replaces"] for t in a][3] in (P["A"][1], str(P["A"][1]))
    assert [e["row"] for e in got["excluded"]] in ([P["A"][1]], [str(P["A"][1])])


def test_select_rows_the_attempt_used_is_the_valid_one_never_a_superseded_one(M):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    lines = B.build_lines(sched, B.sc_several_attempts(P))
    got = selected(M, P, sched, lines)
    used = {int(t["row"]): t["attempt"] for t in got["taken"]}
    for row in (P["A"][0], P["A"][1], P["A"][2], P["A"][3], P["B-hook"][0], P["B-hook"][1]):
        valid = [l["key"] for l in lines if l["row"] == str(row) and l["outcome"] == "valid"]
        assert len(valid) == 1 and used[row] == valid[0]


def test_select_rows_record_a_shortfall_and_take_all_the_valid_rows(M):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    got = selected(M, P, sched, B.build_lines(sched, B.sc_three_valid(P)))
    bm = [t for t in got["taken"] if t["condition"] == "B-md"]
    assert len(bm) == 3 and got["fractions"]["B-md"] == {"selected": 3, "rows": 20, "shortfall": 1}
    assert sum(1 for e in got["excluded"] if e["condition"] == "B-md") == 17
    assert got["fractions"]["A"] == {"selected": 4, "rows": 20, "shortfall": 0}


def test_select_rows_ignore_the_pilots_lines(M):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    lines = B.build_lines(sched, B.sc_primary_replaced(P))
    with_pilot = lines[:7] + B.pilot_lines() + lines[7:]
    a, b = selected(M, P, sched, lines), selected(M, P, sched, with_pilot)
    assert a == b and norm_taken(a["taken"]) == B.ref_select(P, sched, lines)["taken"]


def test_select_rows_ignore_a_running_line_of_a_pilot_row(M):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    lines = B.build_lines(sched) + [B.idx_line("pilot-B-hook", "", "", "B-hook", 1, "", key=f"pr{B.KEY_MARK}")]
    assert selected(M, P, sched, lines)["fractions"]["A"]["selected"] == 4


@pytest.mark.parametrize("name", list(B.NOT_ENDED))
def test_select_rows_stop_on_a_row_not_ended(M, name):
    sched = B.marked_rows()
    P = B.expected_permutations(sched)
    lines = B.build_lines(sched, B.NOT_ENDED[name](P))
    assert B.ref_try(P, sched, lines) == "refused"
    with pytest.raises(M.Refused) as exc:
        M.select_rows(P, sched, lines)
    assert_no_names(str(exc.value))


@pytest.mark.parametrize("name", list(B.LINE_REFUSALS))
def test_select_rows_refuse_a_line_the_record_refuses(M, name):
    sched = B.marked_rows()
    P = B.expected_permutations(sched)
    lines = B.LINE_REFUSALS[name](sched, P)
    with pytest.raises(M.Refused) as exc:
        M.select_rows(P, sched, lines)
    assert_no_names(str(exc.value))


@pytest.mark.parametrize("which", ["an examined row", "the last row of a permutation"])
def test_select_rows_refuse_a_schedule_whose_block_is_not_an_integer(M, which):
    sched = B.marked_rows()
    P = B.expected_permutations(sched)
    target = P["A"][0] if which == "an examined row" else P["A"][19]
    for r in sched:
        if int(r["row"]) == target:
            r["block"] = "b1"
    lines = B.build_lines(sched)
    with pytest.raises(M.Refused) as exc:
        M.select_rows(P, sched, lines)
    assert_no_names(str(exc.value))


# ------------------------------------------------------------------------------------------ select: key.json

@pytest.mark.parametrize("name", SCENARIO_NAMES)
def test_select_key_json_follows_the_record_in_process(tmp_path, M, select_template, name):
    w = scenario_world(tmp_path, M, select_template, name)
    path, digest = M.select(w.setup())
    assert Path(path).resolve() == (w.key / PD.KEY).resolve()
    assert digest == sha(w.key / PD.KEY)
    check_key(w, (w.key / PD.KEY).read_bytes())


@pytest.mark.parametrize("name", SCENARIO_NAMES)
def test_select_key_json_follows_the_record_from_the_command_line(tmp_path, M, select_template, name):
    w = scenario_world(tmp_path, M, select_template, name)
    run_ok(w)
    check_key(w, (w.key / PD.KEY).read_bytes())


def test_select_the_commitment_is_the_hash_of_key_json_and_the_only_output(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    done = w.cli_select()
    assert done.returncode == 0, done.stderr
    assert (w.key / PD.KEY).is_file(), "key.json was not written"
    data = (w.key / PD.KEY).read_bytes()
    assert done.stdout == hashlib.sha256(data).hexdigest() + "\n" and HASH_LINE.fullmatch(done.stdout)
    assert done.stderr == ""
    obj = json.loads(data)
    for needle in [obj["seed"], str(PD.SEED), *PD.CONDITIONS[1:3]] + [it["id"] for it in obj["items"]] + [
            it["attempt"] for it in obj["items"]]:
        assert needle not in done.stdout and needle not in done.stderr


def test_select_main_in_process_prints_only_the_hash_and_returns_0(tmp_path, M, select_template, capsys):
    w = real_world(tmp_path, M, select_template)
    rc = M.main(["select", "--runs", str(w.kept), "--key-root", str(w.key), "--review-root", str(w.review)], setup=w.setup())
    out = capsys.readouterr()
    assert (w.key / PD.KEY).is_file(), "key.json was not written"
    assert rc == 0 and out.out == sha(w.key / PD.KEY) + "\n" and out.err == ""


def test_select_the_real_schedule_and_every_row_valid_gives_sixteen_items_in_four_conditions(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    obj = run_ok(w)
    check_key(w, (w.key / PD.KEY).read_bytes())
    items = obj["items"]
    assert len(items) == 16 and obj["excluded"] == []
    for c in PD.CONDITIONS:
        assert sorted(i["row"] for i in items if i["condition"] == c) == sorted(w.perms[c][:4])
        assert obj["fractions"][c] == {"selected": 4, "rows": 20, "shortfall": 0}
    assert all(i["selection"] == "primary" and i["replaces"] is None for i in items)


def test_select_the_attempt_recorded_is_the_valid_one_and_its_key_is_the_index_key(tmp_path, M, select_template):
    w = scenario_world(tmp_path, M, select_template, "rows with several attempts")
    obj = run_ok(w)
    by_row = {i["row"]: i for i in obj["items"]}
    A = w.perms["A"]
    assert by_row[A[0]]["attempt"] == f"k{A[0]}a2{B.KEY_MARK}"
    assert by_row[A[1]]["attempt"] == f"k{A[1]}a3{B.KEY_MARK}"
    assert by_row[A[2]]["attempt"] == f"k{A[2]}a2{B.KEY_MARK}"
    H = w.perms["B-hook"]
    assert by_row[H[0]]["attempt"] == f"k{H[0]}a1{B.KEY_MARK}"
    assert by_row[H[1]]["attempt"] == f"k{H[1]}a2{B.KEY_MARK}"


def test_select_the_shortfall_is_recorded_not_hidden(tmp_path, M, select_template):
    w = scenario_world(tmp_path, M, select_template, "shortfalls of one to four")
    obj = run_ok(w)
    assert obj["fractions"]["A"] == {"selected": 0, "rows": 20, "shortfall": 4}
    assert obj["fractions"]["B-hook"] == {"selected": 1, "rows": 20, "shortfall": 3}
    assert obj["fractions"]["B-md"] == {"selected": 2, "rows": 20, "shortfall": 2}
    assert obj["fractions"]["C"] == {"selected": 4, "rows": 20, "shortfall": 0}
    assert len(obj["items"]) == 7
    assert len(obj["excluded"]) == 20 + 19 + 18


def test_select_replacements_stay_in_their_condition_and_no_row_is_taken_twice(tmp_path, M, select_template):
    w = scenario_world(tmp_path, M, select_template, "invalid rows in every condition")
    obj = run_ok(w)
    rows = [i["row"] for i in obj["items"]]
    assert len(set(rows)) == len(rows) == 16
    cond_of = {int(r["row"]): r["condition"] for r in w.sched}
    for i in obj["items"]:
        assert cond_of[i["row"]] == i["condition"]
        if i["selection"] == "replacement":
            assert cond_of[i["replaces"]] == i["condition"]
    assert sorted(e["row"] for e in obj["excluded"]) == sorted(set(e["row"] for e in obj["excluded"]))
    assert not {e["row"] for e in obj["excluded"]} & set(rows)


def test_select_the_commit_is_head_after_a_further_commit(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    (w.repo / "docs" / "readme.md").write_text("changed\n", encoding="utf-8")
    head = B.commit_all(w.repo, "another")
    obj = run_ok(w)
    assert obj["commit"] == head
    check_key(w, (w.key / PD.KEY).read_bytes(), head)


def test_select_the_index_hash_is_the_hash_of_the_whole_file_pilot_lines_included(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template, extra_lines=B.pilot_lines())
    obj = run_ok(w)
    assert obj["index_sha256"] == sha(w.index_path())
    assert obj["draw_sha256"] == w.draw_sha


# ------------------------------------------------------------------------------------------ pilot lines, no attempt folder

def test_select_ignores_the_pilots_lines(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template, extra_lines=B.pilot_lines())
    w.lines = [l for l in w.lines if not l["row"].startswith("pilot")]
    run_ok(w)
    check_key(w, (w.key / PD.KEY).read_bytes())


def test_select_ignores_the_pilots_lines_even_between_the_schedules(tmp_path, M, select_template):
    sched = B.real_schedule_rows()
    P = B.expected_permutations(sched)
    lines = B.build_lines(sched, B.sc_primary_replaced(P))
    mixed = lines[:3] + B.pilot_lines()[:2] + lines[3:10] + B.pilot_lines()[2:] + lines[10:]
    w = B.make_select_world(tmp_path, M, select_template, lines=mixed)
    w.lines = [l for l in mixed if not l["row"].startswith("pilot")]
    run_ok(w)
    check_key(w, (w.key / PD.KEY).read_bytes())


@pytest.mark.skipif(os.geteuid() == 0, reason="file modes do not bind the superuser")
def test_select_reads_no_attempt_folder_a_valid_row_stays_whatever_its_measures(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    ref = B.ref_select(w.perms, w.sched, w.lines)
    taken_keys = [t["attempt"] for t in ref["taken"]]
    other_keys = [l["key"] for l in w.lines if l["key"] not in taken_keys]
    locked = []
    for i, k in enumerate(taken_keys):
        d = w.kept / k
        if i < 8:                                                     # unreadable folders
            d.mkdir()
            (d / "run.json").write_text("{}\n", encoding="utf-8")
            d.chmod(0o000)
            locked.append(d)
        elif i < 12:                                                  # a file where a folder is expected
            d.write_text("not a folder\n", encoding="utf-8")
        else:                                                         # a folder with unreadable measures
            d.mkdir()
            (d / "run.json").write_text("{not json", encoding="utf-8")
            (d / "score.json").write_bytes(b"\xff\xfe")
    for i, k in enumerate(other_keys[:30]):                           # the rest: garbage, a dangling link
        d = w.kept / k
        if i % 2:
            d.mkdir()
            (d / "run.json").write_text("{not json", encoding="utf-8")
        else:
            d.symlink_to(w.tmp / "nowhere")
    try:
        state = B.tree_snapshot(w.kept)
        obj = run_ok(w)
        assert B.tree_snapshot(w.kept) == state
    finally:
        for d in locked:
            d.chmod(0o755)
    check_key(w, (w.key / PD.KEY).read_bytes())
    assert len(obj["items"]) == 16 and obj["excluded"] == []
    assert B.ref_try(w.perms, w.sched, w.lines, unreadable=tuple(taken_keys[:3])) != ref


def test_select_reads_nothing_but_the_index_in_the_kept_root(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    (w.kept / "stops.log").write_bytes(b"\xff\xfe stops")
    (w.kept / "notes.txt").write_text("row 1 valid\n", encoding="utf-8")
    state = B.tree_snapshot(w.kept)
    run_ok(w)
    assert B.tree_snapshot(w.kept) == state
    check_key(w, (w.key / PD.KEY).read_bytes())


# ------------------------------------------------------------------------------------------ the order and two runs (I3, I4)

def test_select_the_order_reproduces_from_the_seed_and_no_wrong_order_does(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    obj = run_ok(w)
    taken = B.ref_select(w.perms, w.sched, w.lines)["taken"]
    right = B.shuffled(taken, obj["seed"])
    strip = lambda items: [{k: v for k, v in i.items() if k not in ("id", "position")} for i in items]
    assert strip(obj["items"]) == right
    assert [i["position"] for i in obj["items"]] == list(range(1, 17))
    for name, wrong in B.order_mutants(taken, obj["seed"]).items():
        assert strip(obj["items"]) != wrong, name
    assert strip(obj["items"]) != taken, "the order is not the selection's order"
    assert sorted(i["row"] for i in obj["items"]) == sorted(t["row"] for t in taken), "every selected item once"


def test_select_two_runs_give_different_seeds_ids_and_orders_and_the_same_selection(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    key2 = w.tmp / "key2"
    key2.mkdir()
    shutil.copy(w.key / PD.DRAW, key2 / PD.DRAW)
    one = run_ok(w)
    two = run_ok(w, key=key2)
    assert one["seed"] != two["seed"]
    assert not {i["id"] for i in one["items"]} & {i["id"] for i in two["items"]}
    assert [i["row"] for i in one["items"]] != [i["row"] for i in two["items"]]
    assert sorted(i["row"] for i in one["items"]) == sorted(i["row"] for i in two["items"])
    assert one["draw_sha256"] == two["draw_sha256"] and one["index_sha256"] == two["index_sha256"]
    assert one["excluded"] == two["excluded"] and one["fractions"] == two["fractions"]
    for key_root, obj in ((w.key, one), (key2, two)):
        want = B.shuffled(B.ref_select(w.perms, w.sched, w.lines)["taken"], obj["seed"])
        assert [{k: v for k, v in i.items() if k not in ("id", "position")} for i in obj["items"]] == want


def test_select_the_same_draw_and_index_give_the_same_selection_every_time(tmp_path, M, select_template):
    w = scenario_world(tmp_path, M, select_template, "invalid rows in every condition")
    seen = []
    for n in range(3):
        k = w.tmp / f"keys{n}"
        k.mkdir()
        shutil.copy(w.key / PD.DRAW, k / PD.DRAW)
        obj = run_ok(w, key=k)
        seen.append(sorted((i["row"], i["attempt"], i["selection"], i["replaces"]) for i in obj["items"]))
    assert seen[0] == seen[1] == seen[2]


# ------------------------------------------------------------------------------------------ I1

def test_select_writes_only_key_json_in_the_key_root_in_process(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    (w.kept / "20261201-x-1").mkdir()
    (w.results / "t").mkdir(parents=True)
    (w.results / "t" / "table.csv").write_text("a\n1\n", encoding="utf-8")
    before = B.tree_snapshot(w.tmp)
    status, head = B.git(w.repo, "status", "--porcelain"), B.head(w.repo)
    M.select(w.setup())
    after = B.tree_snapshot(w.tmp)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    assert changed == ["key/" + PD.KEY]
    assert B.git(w.repo, "status", "--porcelain") == status and B.head(w.repo) == head
    assert sorted(p.name for p in w.key.iterdir()) == [PD.DRAW, PD.KEY]


def test_select_writes_only_key_json_in_the_key_root_from_the_command_line(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    before = B.tree_snapshot(w.tmp)
    run_ok(w)
    after = B.tree_snapshot(w.tmp)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    assert changed == ["key/" + PD.KEY]
    assert B.git(w.repo, "status", "--porcelain") == ""


def test_select_the_default_key_root_is_under_the_home_folder(tmp_path, M, select_template):
    key = Path(tmp_path).resolve() / "home" / Path(*PD.KEY_ROOT_DEFAULT)
    w = real_world(tmp_path, M, select_template, key=key)
    done = w.cli_select(key=None, review=None)
    assert done.returncode == 0, done.stderr
    assert sorted(p.name for p in key.iterdir()) == [PD.DRAW, PD.KEY]
    assert done.stdout == sha(key / PD.KEY) + "\n"
    check_key(w, (key / PD.KEY).read_bytes())


# ------------------------------------------------------------------------------------------ refusals: every one exits 2, writes nothing

@pytest.mark.parametrize("name", list(DRAW_REFUSALS))
def test_select_refuses_a_draw_outside_the_record_from_the_command_line(tmp_path, M, select_template, name):
    refused_cli(marked_world(tmp_path, M, select_template, **DRAW_REFUSALS[name]))


@pytest.mark.parametrize("name", ["a seed other than 20261206", "two entries of a permutation swapped", "no draw.json",
                                  "a hash in the working tree only", "a hash on the Decisions line only"])
def test_select_refuses_a_draw_outside_the_record_in_process(tmp_path, M, select_template, name):
    refused_in_process(marked_world(tmp_path, M, select_template, **DRAW_REFUSALS[name]))


def test_select_refuses_a_draw_of_another_schedule(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    other = B.shifted_ids(B.real_schedule_rows(), 95)
    (w.repo / PD.SCHEDULE).write_bytes(B.schedule_bytes(other))
    B.commit_all(w.repo, "another schedule")
    refused_cli(w)


@pytest.mark.parametrize("name", list(B.LINE_REFUSALS))
def test_select_refuses_a_line_the_record_refuses_from_the_command_line(tmp_path, M, select_template, name):
    refused_cli(marked_world(tmp_path, M, select_template, B.LINE_REFUSALS[name]))


@pytest.mark.parametrize("name", ["a line whose row is outside the schedule (above)", "a key repeated across two rows",
                                  "four lines for a row", "two valid lines for a row", "an empty key"])
def test_select_refuses_a_line_the_record_refuses_in_process(tmp_path, M, select_template, name):
    refused_in_process(marked_world(tmp_path, M, select_template, B.LINE_REFUSALS[name]))


@pytest.mark.parametrize("name", list(B.NOT_ENDED))
def test_select_stops_on_a_row_not_ended_from_the_command_line(tmp_path, M, select_template, name):
    refused_cli(scenario_world(tmp_path, M, select_template, name, marked=True, table=B.NOT_ENDED))


@pytest.mark.parametrize("name", ["a primary running", "a reserve row running", "a primary with no line"])
def test_select_stops_on_a_row_not_ended_in_process(tmp_path, M, select_template, name):
    refused_in_process(scenario_world(tmp_path, M, select_template, name, marked=True, table=B.NOT_ENDED))


@pytest.mark.parametrize("which", ["an examined row", "the last row of a permutation"])
def test_select_refuses_a_schedule_whose_block_is_not_an_integer(tmp_path, M, select_template, which):
    rows = B.marked_rows()
    P = B.expected_permutations(rows)
    target = P["A"][0] if which == "an examined row" else P["A"][19]
    for r in rows:
        if int(r["row"]) == target:
            r["block"] = "b1"
    w = B.make_select_world(tmp_path, M, select_template, rows=rows)
    refused_cli(w)
    refused_in_process(w)


INDEX_FILES = {
    "no index": dict(put_index=False),
    "an empty index": dict(index=b""),
    "an index with a header only and no row": dict(index=B.index_bytes([])),
    "an index that is not UTF-8": dict(index=B.index_bytes(B.build_lines(B.marked_rows())).replace(b"k4001a1", b"k\xe94001a1", 1)),
    "an index with a UTF-16 byte order": dict(index="﻿key,row\n".encode("utf-16")),
}


@pytest.mark.parametrize("name", list(INDEX_FILES))
def test_select_refuses_an_index_the_record_refuses(tmp_path, M, select_template, name):
    w = marked_world(tmp_path, M, select_template, **INDEX_FILES[name])
    refused_cli(w)
    refused_in_process(w)


@pytest.mark.parametrize("missing", PD.INDEX_COLUMNS)
def test_select_refuses_an_index_that_lacks_a_column(tmp_path, M, select_template, missing):
    cols = tuple(c for c in PD.HARNESS_INDEX_COLUMNS if c != missing)
    w = marked_world(tmp_path, M, select_template, columns=cols)
    refused_cli(w)
    refused_in_process(w)


def test_select_accepts_an_index_with_only_the_columns_it_needs(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template, columns=PD.INDEX_COLUMNS)
    run_ok(w)
    check_key(w, (w.key / PD.KEY).read_bytes())


def test_select_refuses_when_key_json_exists_and_leaves_it_as_it_was(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    (w.key / PD.KEY).write_text('{"old": 1}\n', encoding="utf-8")
    refused_cli(w)
    refused_in_process(w)
    assert (w.key / PD.KEY).read_text(encoding="utf-8") == '{"old": 1}\n'


def test_select_refuses_a_second_run_in_the_same_key_root(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    run_ok(w)
    first = (w.key / PD.KEY).read_bytes()
    before = B.tree_snapshot(w.tmp)
    done = w.cli_select()
    assert done.returncode == 2 and done.stdout == "" and done.stderr.strip()
    assert (w.key / PD.KEY).read_bytes() == first and B.tree_snapshot(w.tmp) == before


def test_select_refuses_a_key_json_that_is_a_dangling_link(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    (w.key / PD.KEY).symlink_to(w.tmp / "elsewhere.json")
    before = B.tree_snapshot(w.tmp)
    assert_cli_refusal(w, w.cli_select(), before)
    assert not (w.tmp / "elsewhere.json").exists()


# ------------------------------------------------------------------------------------------ check 7: R2, uncommitted changes

def _modify_analysis(r: Path) -> None:
    with (r / "analysis" / "review_packages.py").open("a", encoding="utf-8") as f:
        f.write("\n# changed\n")


def _stage_analysis(r: Path) -> None:
    _modify_analysis(r)
    B.git(r, "add", "-A")


def _untracked_analysis(r: Path) -> None:
    (r / "analysis" / "new.py").write_text("x = 1\n", encoding="utf-8")


def _staged_new_analysis(r: Path) -> None:
    _untracked_analysis(r)
    B.git(r, "add", "-A")


def _nested_untracked(r: Path) -> None:
    (r / "analysis" / "sub" / "deep").mkdir(parents=True)
    (r / "analysis" / "sub" / "deep" / "x.txt").write_text("x\n", encoding="utf-8")


def _pycache_and_new_file(r: Path) -> None:
    (r / "analysis" / "__pycache__").mkdir()
    (r / "analysis" / "__pycache__" / "m.cpython-311.pyc").write_bytes(b"\0")
    _untracked_analysis(r)


def _schedule_modified(r: Path) -> None:
    p = r / PD.SCHEDULE
    lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
    lines[2], lines[3] = lines[3], lines[2]
    p.write_text("".join(lines), encoding="utf-8")


def _schedule_staged(r: Path) -> None:
    _schedule_modified(r)
    B.git(r, "add", "-A")


DIRTY = {"analysis file modified": _modify_analysis, "analysis file modified and staged": _stage_analysis,
         "analysis file added": _untracked_analysis, "analysis file added and staged": _staged_new_analysis,
         "analysis folder untracked, nested": _nested_untracked, "a pycache beside a real new file": _pycache_and_new_file,
         "schedule modified": _schedule_modified, "schedule modified and staged": _schedule_staged}


@pytest.mark.parametrize("name", list(DIRTY))
def test_select_refuses_an_uncommitted_change_from_the_command_line(tmp_path, M, select_template, name):
    w = marked_world(tmp_path, M, select_template)
    DIRTY[name](w.repo)
    refused_cli(w)


@pytest.mark.parametrize("name", ["analysis file modified", "analysis file added", "schedule modified"])
def test_select_refuses_an_uncommitted_change_in_process(tmp_path, M, select_template, name):
    w = marked_world(tmp_path, M, select_template)
    DIRTY[name](w.repo)
    refused_in_process(w)


def test_select_refuses_a_repository_with_no_commit(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    shutil.rmtree(w.repo / ".git")
    B.git(w.repo, "init", "-q")
    refused_cli(w)


def test_select_accepts_an_uncommitted_change_outside_analysis_and_the_schedule(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    (w.repo / "docs" / "readme.md").write_text("changed, not committed\n", encoding="utf-8")
    (w.repo / "docs" / "new.md").write_text("untracked\n", encoding="utf-8")
    (w.repo / "analysis" / "__pycache__").mkdir()
    (w.repo / "analysis" / "__pycache__" / "m.cpython-311.pyc").write_bytes(b"\0")
    run_ok(w)
    check_key(w, (w.key / PD.KEY).read_bytes())


def test_select_reads_the_record_at_head_so_a_changed_working_copy_does_not_matter(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template)
    spec = w.repo / PD.SPEC
    spec.write_text(spec.read_text(encoding="utf-8").replace(w.draw_sha, "0" * 64), encoding="utf-8")
    run_ok(w)
    check_key(w, (w.key / PD.KEY).read_bytes())


def test_select_refuses_a_hash_that_is_only_in_the_working_copy_of_the_record(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template, commit_status=False)
    assert w.draw_sha in (w.repo / PD.SPEC).read_text(encoding="utf-8")
    refused_cli(w)


# ------------------------------------------------------------------------------------------ check 7: R1, roots out of place

def _put_draw(w: B.SelWorld, where: Path) -> Path:
    where.mkdir(parents=True, exist_ok=True)
    shutil.copy(w.key / PD.DRAW, where / PD.DRAW)
    return where


KEY_ROOTS = {
    "the key root inside the repository": lambda w: w.repo / "keys",
    "the key root is the repository": lambda w: w.repo,
    "the key root inside the kept root": lambda w: w.kept / "keys",
    "the key root is the kept root": lambda w: w.kept,
    "the key root inside the results root": lambda w: w.results / "keys",
    "the key root inside a folder of the results root": lambda w: w.results / "a" / "b" / "keys",
    "the key root inside the review root": lambda w: w.review / "keys",
    "the key root is the review root": lambda w: w.review,
}


@pytest.mark.parametrize("name", list(KEY_ROOTS))
def test_select_refuses_a_key_root_out_of_place(tmp_path, M, select_template, name):
    w = marked_world(tmp_path, M, select_template)
    key = KEY_ROOTS[name](w)
    _put_draw(w, key)
    before = B.tree_snapshot(w.tmp)
    assert_cli_refusal(w, w.cli_select(key=key), before)


REVIEW_ROOTS = {
    "the review root inside the repository": lambda w: w.repo / "review",
    "the review root is the repository": lambda w: w.repo,
    "the review root inside the kept root": lambda w: w.kept / "review",
    "the review root inside the results root": lambda w: w.results / "review",
    "the review root inside the key root": lambda w: w.key / "review",
    "the review root is the key root": lambda w: w.key,
}


@pytest.mark.parametrize("name", list(REVIEW_ROOTS))
def test_select_refuses_a_review_root_out_of_place(tmp_path, M, select_template, name):
    w = marked_world(tmp_path, M, select_template)
    review = REVIEW_ROOTS[name](w)
    review.mkdir(parents=True, exist_ok=True)
    before = B.tree_snapshot(w.tmp)
    assert_cli_refusal(w, w.cli_select(review=review), before)


def test_select_refuses_a_key_root_that_is_a_link_into_the_repository(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    inner = _put_draw(w, w.repo / "inner")
    link = w.tmp / "link-to-keys"
    link.symlink_to(inner, target_is_directory=True)
    before = B.tree_snapshot(w.tmp)
    assert_cli_refusal(w, w.cli_select(key=link), before)


def test_select_refuses_a_key_root_reached_by_dotdot_from_the_repository(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    inner = _put_draw(w, w.repo / "inner")
    sneaky = w.tmp / "elsewhere" / ".." / "study" / "inner"
    (w.tmp / "elsewhere").mkdir()
    before = B.tree_snapshot(w.tmp)
    assert inner.resolve() == sneaky.resolve()
    assert_cli_refusal(w, w.cli_select(key=sneaky), before)


def test_select_refuses_a_kept_root_that_holds_the_key_root_in_process(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    key = _put_draw(w, w.kept / "keys")
    refused_in_process(w, w.setup(key_root=key))


def test_select_refuses_a_review_root_inside_the_results_root_in_process(tmp_path, M, select_template):
    w = marked_world(tmp_path, M, select_template)
    refused_in_process(w, w.setup(review_root=w.results / "review"))


def test_select_accepts_roots_that_only_look_alike(tmp_path, M, select_template):
    w = real_world(tmp_path, M, select_template, key=Path(tmp_path).resolve() / "study-keys")
    review = Path(tmp_path).resolve() / "study-review"
    run_ok(w, review=review)
    check_key(w, (w.key / PD.KEY).read_bytes())
