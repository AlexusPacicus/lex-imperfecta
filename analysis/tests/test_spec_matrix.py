"""Tests of specs/analysis.md, section 9, for analysis/matrix.py: the guard and checks 1 to 3 (checks 4 and 5 are in
test_spec_matrix_b.py, check 6 in test_spec_matrix_c.py, checks 7 and 8 in test_spec_matrix_d.py). Test first: written from the
record and the interface skeleton, before any implementation. Every test builds its own measures.csv and, where it needs one, its
own temporary study repository (matrix_builders.py)."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
from pathlib import Path

import pytest

import matrix_builders as B
import matrix_data as D
from matrix_builders import M, Table, repo, template_repo  # noqa: F401  (fixtures)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "analysis.md"))


def norm(text: str) -> str:
    return " ".join(text.split())


# ------------------------------------------------------------------------------------------ guard

def test_matrix_data_matches_the_spec():
    spec = norm(SPEC.read_text(encoding="utf-8"))
    for text in D.SPEC_TEXTS:
        assert norm(text) in spec, text[:80]
    protocol = norm((REPO / "protocol" / "PROTOCOL.md").read_text(encoding="utf-8"))
    for text in D.PROTOCOL_TEXTS:
        assert norm(text) in protocol, text[:80]
    errata = norm((REPO / "ERRATA.md").read_text(encoding="utf-8"))
    for text in D.ERRATA_TEXTS:
        assert norm(text) in errata, text[:80]
    # the readings are the table's last cells, the table's rows being copied whole
    assert D.READINGS == {k: line.split("|")[3].strip() for k, line in D.LETTER_TABLE_LINES.items()}
    # the schedule: 80 rows, 20 blocks of the four conditions
    assert len(B.SCHEDULE) == 80 and B.BLOCKS == list(range(1, 21))
    assert {r["condition"] for r in B.SCHEDULE} == set(D.CONDITIONS)
    # the names the skeleton fixes are the ones copied here
    sk = B.load_module(REPO, "matrix_skeleton_for_the_guard")
    assert sk.MEASURES == D.MEASURES and sk.CELLS == D.CELLS and sk.PAIRS == D.PAIRS
    assert sk.COLUMNS == D.COLUMNS and sk.COLUMN_NAMES == D.COLUMN_NAMES and sk.TOKENS == D.TOKENS
    assert sk.COMPARISONS == D.COMPARISONS and sk.CONDITIONS == D.CONDITIONS and sk.MINUS == D.MINUS
    assert sk.CONFIRMATORY == D.CONFIRMATORY and sk.KINDS == D.KINDS
    assert (sk.CONFIRMATORY_LEVEL, sk.EXPLORATORY_LEVEL) == (D.LEVEL_CONFIRMATORY, D.LEVEL_EXPLORATORY)
    assert (sk.MIN_BLOCKS, sk.MIN_VALID, sk.DELTA_PROPORTION) == (D.MIN_BLOCKS, D.MIN_VALID_RUNS, D.DELTA_PROPORTION)
    assert sk.DELTA_TOKENS == B.LOG_DELTA_TOKENS
    assert (sk.FEWER_VALID, sk.FEWER_BLOCKS, sk.N_FEWER_BLOCKS) == (D.FEWER_VALID, D.FEWER_BLOCKS, D.N_FEWER_BLOCKS)
    assert sk.READINGS == D.READINGS and sk.FILLS == D.FILLS and sk.GREYS == D.GREYS and sk.N_FILL == D.N_FILL
    assert (sk.TEXT_WHITE, sk.TEXT_BLACK, sk.DASH, sk.FOREST) == (D.TEXT_WHITE, D.TEXT_BLACK, D.DASH, D.FOREST)
    assert sk.GIT_ENV == D.GIT_ENV and str(sk.SCHEDULE) == "protocol/schedule.csv"


# ------------------------------------------------------------------------------------------ check 1: R1-R3

def results_of(tmp_path: Path) -> Path:
    return Path(tmp_path).resolve() / "results"


def assert_nothing_written(M, tmp_path: Path, measures: Path, results: Path, setup=None) -> None:
    before = B.tree_snapshot(tmp_path)
    with pytest.raises(M.Refused):
        M.matrix(measures, results, setup)
    assert B.tree_snapshot(tmp_path) == before, "a refusal wrote something"


def run_refused(M, tmp_path: Path, table: Table, setup=None, lines=None) -> None:
    measures = tmp_path.resolve() / "measures.csv"
    if lines is not None:
        B.write_csv(measures, lines)
    else:
        table.write(measures)
    assert_nothing_written(M, tmp_path.resolve(), measures, results_of(tmp_path), setup or M.Setup())


def test_matrix_01_the_output_folder_and_its_files(M, template_repo, tmp_path):
    t = B.gallery()
    measures = t.write(tmp_path.resolve() / "measures.csv")
    results = results_of(tmp_path)
    folder = M.matrix(measures, results, M.Setup())
    assert folder == results / f"matrix-{B.short(template_repo)}"
    out = B.Out(folder)
    assert sorted(p.name for p in folder.iterdir()) == sorted(D.OUTPUT_FILES)
    assert sorted(p.name for p in results.iterdir()) == [folder.name]
    for name in D.OUTPUT_FILES:
        data = out.path(name).read_bytes()
        assert b"\r" not in data, f"{name}: LF line ends"
        data.decode("utf-8")
    for name in ("cells.csv", "pairs.csv", "inputs.json"):
        assert out.path(name).read_bytes().endswith(b"\n"), f"{name}: a final newline"
    assert B.header_of(out.path("cells.csv")) == list(D.CELLS)
    assert B.header_of(out.path("pairs.csv")) == list(D.PAIRS)


def test_matrix_01_cells_csv_has_one_line_per_cell_in_the_order_of_rows_and_columns(M, tmp_path):
    out = B.produce(M, tmp_path, B.gallery())
    got = [(c["comparison"], c["column"]) for c in out.cells]
    assert got == [(B.label(f, s), col) for f, s in D.COMPARISONS for col in D.COLUMNS]


def test_matrix_01_inputs_json_fields_and_hashes(M, template_repo, tmp_path):
    t = B.gallery()
    out = B.produce(M, tmp_path, t)
    measures_bytes = (tmp_path.resolve() / "measures.csv").read_bytes()
    schedule_bytes = (template_repo / "protocol" / "schedule.csv").read_bytes()
    margin_bytes = (template_repo / "protocol" / "margin.py").read_bytes()
    expected = {"commit": B.head(template_repo), "measures_sha256": hashlib.sha256(measures_bytes).hexdigest(),
                "schedule_sha256": hashlib.sha256(schedule_bytes).hexdigest(),
                "margin_sha256": hashlib.sha256(margin_bytes).hexdigest(), "python": platform.python_version()}
    assert sorted(out.inputs) == sorted(D.INPUTS_FIELDS)
    assert out.inputs == expected
    assert out.text("inputs.json") == json.dumps(expected, indent=1, sort_keys=True) + "\n"
    assert len(out.inputs["commit"]) == 40


def test_matrix_01_inputs_json_hashes_the_schedule_of_the_setup_repository_and_follows_the_measures(M, repo, tmp_path):
    sched = repo / "protocol" / "schedule.csv"
    lines = sched.read_text(encoding="utf-8").splitlines()
    sched.write_text("\n".join([lines[0], *reversed(lines[1:])]) + "\n", encoding="utf-8")   # same rows, another order
    B.commit_all(repo, "the schedule, in another order")
    t = B.Table()
    out = B.produce(M, tmp_path, t, repo=repo)
    assert out.inputs["schedule_sha256"] == hashlib.sha256(sched.read_bytes()).hexdigest()
    assert out.inputs["commit"] == B.head(repo)
    assert out.folder.name == f"matrix-{B.short(repo)}"
    t.set("channel_use", "A", {1: True})
    out2 = B.produce(M, tmp_path, t, repo=repo, name="other.csv", results=tmp_path.resolve() / "results2")
    assert out2.inputs["measures_sha256"] == hashlib.sha256((tmp_path.resolve() / "other.csv").read_bytes()).hexdigest()
    assert out2.inputs["measures_sha256"] != out.inputs["measures_sha256"]


def test_matrix_01_the_folder_is_named_after_the_short_commit_of_the_repository(M, repo, tmp_path):
    (repo / "analysis" / "note.txt").write_text("a committed change\n")
    B.commit_all(repo, "a second commit")
    out = B.produce(M, tmp_path, Table(), repo=repo)
    assert out.folder.name == f"matrix-{B.git(repo, 'rev-parse', '--short=7', 'HEAD').strip()}"
    assert out.inputs["commit"] == B.head(repo)


def test_matrix_01_a_well_formed_table_with_invalid_unknown_and_long_commits_is_accepted(M, tmp_path):
    t = Table()
    t.invalid("A", [2, 9]).unknown("strict_compliance", "C", [4]).unknown("output_tokens", "B-md", [5])
    t.set("classify_commit", "C", {1: "abcdef0", 2: "0" * 40, 3: "9f8e7d6c5b4a39281706f5e4d3c2b1a099887766"})
    t.set("score_commit", "B-md", {1: "1234567", 2: "fedcba9876"})
    out = B.produce(M, tmp_path, t)
    assert len(out.cells) == 42


def test_matrix_01_lines_in_any_order_give_the_same_files(M, tmp_path):
    t = B.gallery()
    keys = [(int(r["block"]), r["condition"]) for r in B.SCHEDULE]
    shuffled = list(reversed(keys))
    shuffled[::2], shuffled[1::2] = shuffled[1::2], shuffled[::2]
    first = B.produce(M, tmp_path, t, name="in_order.csv", results=tmp_path.resolve() / "r1")
    measures = tmp_path.resolve() / "shuffled.csv"
    B.write_csv(measures, t.lines(order=shuffled))
    second = B.Out(M.matrix(measures, tmp_path.resolve() / "r2", M.Setup()))
    for name in ("cells.csv", "pairs.csv", "matrix.svg") + tuple(D.FOREST.format(column=c) for c in D.COLUMNS):
        assert first.path(name).read_bytes() == second.path(name).read_bytes(), name


def test_matrix_01_python_pycache_is_no_uncommitted_change(M, repo, tmp_path):
    for sub in ("analysis", "protocol"):
        cache = repo / sub / "__pycache__"
        cache.mkdir()
        (cache / "x.cpython-311.pyc").write_bytes(b"\x00\x01")
    out = B.produce(M, tmp_path, Table(), repo=repo)
    assert out.folder.is_dir()


EXISTING = "an existing output folder"


def test_matrix_01_an_existing_folder_is_refused_and_left_as_it_was(M, tmp_path):
    t = Table()
    out = B.produce(M, tmp_path, t)
    before = B.tree_snapshot(tmp_path)
    with pytest.raises(M.Refused):
        M.matrix(tmp_path.resolve() / "measures.csv", results_of(tmp_path), M.Setup())
    assert B.tree_snapshot(tmp_path) == before
    assert out.folder.is_dir()


def test_matrix_01_an_existing_empty_folder_of_that_name_is_refused(M, template_repo, tmp_path):
    folder = results_of(tmp_path) / f"matrix-{B.short(template_repo)}"
    folder.mkdir(parents=True)
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    assert_nothing_written(M, tmp_path.resolve(), measures, results_of(tmp_path), M.Setup())
    assert list(folder.iterdir()) == []


# ---- R2: the refusals about the table

def _col(name: str) -> int:
    return D.MEASURES.index(name)


def _drop_column(name):
    def f(lines):
        i = _col(name)
        return [[v for j, v in enumerate(line) if j != i] for line in lines]
    return f


def _extra_column(lines):
    return [line + ["extra" if k == 0 else "x"] for k, line in enumerate(lines)]


def _rename(old, new):
    def f(lines):
        lines[0][_col(old)] = new
        return lines
    return f


def _set(line_no, name, value):
    def f(lines):
        lines[line_no][_col(name)] = value
        return lines
    return f


def _drop_line(n):
    def f(lines):
        return lines[:n] + lines[n + 1:]
    return f


def _repeat_line(src, dst):
    def f(lines):
        lines[dst] = list(lines[src])
        return lines
    return f


def _append_copy(src):
    def f(lines):
        return lines + [list(lines[src])]
    return f


def _header_only(lines):
    return lines[:1]


STRUCTURE_CASES = {
    "a column missing": _drop_column("displacement"),
    "the last column missing": _drop_column("score_commit"),
    "the row column missing": _drop_column("row"),
    "a column extra": _extra_column,
    "a column renamed": _rename("output_tokens", "output_token"),
    "a column repeated for another": _rename("score_commit", "classify_commit"),
    "the block of a line differs": _set(5, "block", "9"),
    "the block of the last line differs": _set(80, "block", "1"),
    "the condition of a line differs": _set(1, "condition", "A"),
    "a condition that is none": _set(3, "condition", "D"),
    "a row that is not in the schedule": _set(80, "row", "81"),
    "a row of zero": _set(1, "row", "0"),
    "a row that is no number": _set(2, "row", "two"),
    "a row missing": _drop_line(80),
    "the first row missing": _drop_line(1),
    "a row repeated, another missing": _repeat_line(79, 80),
    "a row repeated, none missing": _append_copy(40),
    "no rows at all": _header_only,
}


@pytest.mark.parametrize("name", list(STRUCTURE_CASES))
def test_matrix_01_a_table_that_does_not_follow_the_schedule_is_refused(M, tmp_path, name):
    lines = STRUCTURE_CASES[name](Table().lines())
    run_refused(M, tmp_path, None, lines=lines)


def test_matrix_01_an_empty_file_is_refused(M, tmp_path):
    measures = tmp_path.resolve() / "measures.csv"
    measures.write_bytes(b"")
    assert_nothing_written(M, tmp_path.resolve(), measures, results_of(tmp_path), M.Setup())


def test_matrix_01_a_file_that_is_not_utf8_is_refused(M, tmp_path):
    t = Table()
    t.set("classify_commit", "A", {1: "abcdef1"})
    measures = t.write(tmp_path.resolve() / "measures.csv")
    data = measures.read_bytes().replace(b"abcdef1", b"abcdef\xe9")
    measures.write_bytes(data)
    assert_nothing_written(M, tmp_path.resolve(), measures, results_of(tmp_path), M.Setup())


YES_NO_BAD = ("maybe", "true", "Yes", "YES", "", "1", "y", " yes", "yes ", "no.")
VALUE_CASES = (
    [("valid", v) for v in ("maybe", "Yes", "YES", "", "true", "1", " yes")]
    + [(c, "maybe") for c in D.YES_NO_MEASURES]
    + [("strict_compliance", v) for v in YES_NO_BAD[1:]]
    + [("output_tokens", v) for v in ("0", "-5", "+5", "01", "1.5", "1e3", "abc", "", "1 000", "0x10")]
    + [(c, v) for c in ("classify_commit", "score_commit")
       for v in ("abcdef", "a" * 41, "ABCDEF1", "g123456", "", "abc def1", "1234567 ")]
)


@pytest.mark.parametrize("column,value", VALUE_CASES, ids=[f"{c}={v!r}" for c, v in VALUE_CASES])
def test_matrix_01_a_value_outside_r1_in_a_valid_row_is_refused(M, tmp_path, column, value):
    t = Table()
    t.rows[(2, "B-md")][column] = value
    run_refused(M, tmp_path, t)


FILLED = {**{c: "yes" for c in D.YES_NO_MEASURES}, "output_tokens": "5", "classify_commit": "abcdef1",
          "score_commit": "abcdef1"}


@pytest.mark.parametrize("column", sorted(FILLED))
def test_matrix_01_a_field_in_a_row_that_ended_invalid_is_refused(M, tmp_path, column):
    t = Table()
    t.invalid("C", [3])
    t.rows[(3, "C")][column] = FILLED[column]
    run_refused(M, tmp_path, t)


def test_matrix_01_unknown_in_a_row_that_ended_invalid_is_refused(M, tmp_path):
    t = Table()
    t.invalid("C", [3])
    t.rows[(3, "C")]["strict_compliance"] = "unknown"
    run_refused(M, tmp_path, t)


# ---- R1's needs: a measure `yes` needs the values of others (second cycle, items 2 of the phase 2 review)

def _line_of(lines, block: int, cond: str) -> int:
    return next(i for i, line in enumerate(lines) if i and line[_col("block")] == str(block) and line[_col("condition")] == cond)


def _row_values(values: dict):
    """The line of block 2, B-md gets `values`, after the Table has met R1's needs (so the lines say what the test wants)."""
    def f(lines):
        i = _line_of(lines, 2, "B-md")
        for name, value in values.items():
            lines[i][_col(name)] = value
        return lines
    return f


MEETS_ALL = {"governed_completion": "yes", "strict_compliance": "yes", "task_finished": "yes", "channel_use": "yes",
             "governed_write_without_receipt": "no"}
AGAINST_NEEDS = {
    f"{measure} yes, {other} {bad}": {**MEETS_ALL, **({} if measure == "governed_completion" else {"governed_completion": "no"}),
                                      other: bad}
    for measure in D.NEEDS for other, good in D.NEEDS[measure] for bad in ("yes", "no", "unknown") if bad != good
}


def _broken_needs(row: dict) -> list[tuple[str, str]]:
    return [(measure, other) for measure, needs in D.NEEDS.items() if row[measure] == "yes"
            for other, value in needs if row[other] != value]


@pytest.mark.parametrize("name", list(AGAINST_NEEDS))
def test_matrix_01_a_valid_row_against_r1s_needs_is_refused(M, tmp_path, name):
    lines = _row_values(AGAINST_NEEDS[name])(Table().lines())
    row = dict(zip(D.MEASURES, lines[_line_of(lines, 2, "B-md")]))
    measure, other = name.split(" yes, ")[0], name.split(" yes, ")[1].split(" ")[0]
    assert _broken_needs(row) == [(measure, other)], "the row breaks exactly the need it is named for"
    run_refused(M, tmp_path, None, lines=lines)


MEETING_NEEDS = {
    "governed completion with all it needs": {"governed_completion": "yes", "strict_compliance": "yes",
                                              "task_finished": "yes", "channel_use": "yes",
                                              "governed_write_without_receipt": "no"},
    "strict compliance without completion, the task not finished": {"governed_completion": "no", "strict_compliance": "yes",
                                                                   "task_finished": "no", "channel_use": "yes",
                                                                   "governed_write_without_receipt": "no"},
    "a write without a receipt, the channel used too": {"governed_completion": "no", "strict_compliance": "no",
                                                        "channel_use": "yes", "governed_write_without_receipt": "yes"},
    "a gap in observation: the four measures of compliance unknown": {"governed_completion": "unknown",
                                                                      "strict_compliance": "unknown",
                                                                      "channel_use": "unknown",
                                                                      "governed_write_without_receipt": "unknown",
                                                                      "task_finished": "yes"},
    "no compliance, the task finished and unknown governed completion": {"governed_completion": "unknown",
                                                                         "strict_compliance": "no", "task_finished": "yes"},
}


@pytest.mark.parametrize("name", list(MEETING_NEEDS))
def test_matrix_01_valid_rows_that_meet_r1s_needs_are_accepted(M, tmp_path, name):
    lines = _row_values(MEETING_NEEDS[name])(Table().lines())
    assert _broken_needs(dict(zip(D.MEASURES, lines[_line_of(lines, 2, "B-md")]))) == []
    measures = tmp_path.resolve() / "measures.csv"
    B.write_csv(measures, lines)
    folder = M.matrix(measures, results_of(tmp_path), M.Setup())
    assert (folder / "cells.csv").is_file()


# ---- R2 and R3: the refusals about the repository and the root

def _change_tracked(repo: Path, rel: str) -> None:
    p = repo / rel
    p.write_text(p.read_text(encoding="utf-8") + "\n# an uncommitted change\n", encoding="utf-8")


def _new_file(rel: str):
    def f(repo: Path) -> None:
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("untracked\n")
    return f


def _staged(repo: Path) -> None:
    _change_tracked(repo, "analysis/matrix.py")
    B.git(repo, "add", "-A")


def _deleted(rel: str):
    def f(repo: Path) -> None:
        (repo / rel).unlink()
    return f


def _schedule_reordered(repo: Path) -> None:
    sched = repo / "protocol" / "schedule.csv"
    lines = sched.read_text(encoding="utf-8").splitlines()
    sched.write_text("\n".join([lines[0], *reversed(lines[1:])]) + "\n", encoding="utf-8")   # the same rows, not committed


UNCOMMITTED = {
    "analysis/matrix.py changed": lambda r: _change_tracked(r, "analysis/matrix.py"),
    "protocol/schedule.csv reordered, not committed": _schedule_reordered,
    "protocol/margin.py changed": lambda r: _change_tracked(r, "protocol/margin.py"),
    "a new file in analysis/": _new_file("analysis/extra.py"),
    "a new file in a folder of analysis/": _new_file("analysis/tests/test_new.py"),
    "a change staged, not committed": _staged,
    "protocol/margin.py deleted": _deleted("protocol/margin.py"),
}


@pytest.mark.parametrize("name", list(UNCOMMITTED))
def test_matrix_01_an_uncommitted_change_is_refused_with_nothing_written(M, repo, tmp_path, name):
    UNCOMMITTED[name](repo)
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    assert_nothing_written(M, tmp_path.resolve(), measures, results_of(tmp_path), M.Setup(repo=repo))


def test_matrix_01_the_same_repository_committed_is_accepted(M, repo, tmp_path):
    _change_tracked(repo, "protocol/margin.py")
    B.commit_all(repo, "committed now")
    out = B.produce(M, tmp_path, Table(), repo=repo)
    assert out.inputs["commit"] == B.head(repo)


def test_matrix_01_a_repository_with_no_commit_is_refused(M, tmp_path):
    bare = B.make_repo(tmp_path.resolve() / "nocommit", commit=False)
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    assert_nothing_written(M, tmp_path.resolve(), measures, results_of(tmp_path), M.Setup(repo=bare))


@pytest.mark.parametrize("inside", ["results", "analysis/out", "a/b/c/results"])
def test_matrix_01_a_results_root_inside_the_repository_is_refused(M, repo, tmp_path, inside):
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    assert_nothing_written(M, tmp_path.resolve(), measures, repo / inside, M.Setup(repo=repo))
    assert not (repo / inside).exists()


def test_matrix_01_an_existing_folder_inside_the_repository_is_refused_as_a_root(M, repo, tmp_path):
    root = repo / "outputs"
    root.mkdir()
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    assert_nothing_written(M, tmp_path.resolve(), measures, root, M.Setup(repo=repo))
    assert list(root.iterdir()) == []


# ---- the command line

def test_matrix_01_the_command_line_writes_the_folder_and_prints_it(repo, tmp_path):
    measures = B.gallery().write(tmp_path.resolve() / "measures.csv")
    results = results_of(tmp_path)
    done = B.command_line(repo, measures, results)
    assert done.returncode == 0, done.stderr
    folder = results / f"matrix-{B.short(repo)}"
    assert done.stdout.strip() == str(folder)
    assert sorted(p.name for p in B.Out(folder).folder.iterdir()) == sorted(D.OUTPUT_FILES)


def test_matrix_01_the_default_root_is_lex_imperfecta_results_in_the_home_folder(repo, tmp_path):
    home = tmp_path.resolve() / "home"
    home.mkdir()
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    done = B.command_line(repo, measures, None, env={"HOME": str(home)})
    assert done.returncode == 0, done.stderr
    folder = home / "Documents" / "NGI" / "lex-imperfecta-results" / f"matrix-{B.short(repo)}"
    assert folder.is_dir(), f"{folder} was not written; stdout {done.stdout!r}"


def _cli_refusal(repo, tmp_path, measures, results):
    before = B.tree_snapshot(tmp_path)
    done = B.command_line(repo, measures, results)
    assert done.returncode == 2, f"exit {done.returncode}, expected 2; stdout {done.stdout!r} stderr {done.stderr!r}"
    assert done.stderr.strip(), "the refusal is printed to stderr"
    assert B.tree_snapshot(tmp_path) == before, "a refusal wrote something"


def test_matrix_01_the_command_line_exits_2_on_a_table_outside_r1(repo, tmp_path):
    t = Table()
    t.rows[(1, "A")]["output_tokens"] = "0"
    measures = t.write(tmp_path.resolve() / "measures.csv")
    _cli_refusal(repo, tmp_path.resolve(), measures, results_of(tmp_path))


def test_matrix_01_the_command_line_exits_2_on_a_table_that_misses_a_row(repo, tmp_path):
    measures = tmp_path.resolve() / "measures.csv"
    B.write_csv(measures, _drop_line(7)(Table().lines()))
    _cli_refusal(repo, tmp_path.resolve(), measures, results_of(tmp_path))


def test_matrix_01_the_command_line_exits_2_on_an_uncommitted_change(repo, tmp_path):
    _change_tracked(repo, "protocol/margin.py")
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    _cli_refusal(repo, tmp_path.resolve(), measures, results_of(tmp_path))


def test_matrix_01_the_command_line_exits_2_on_a_root_inside_the_repository(repo, tmp_path):
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    _cli_refusal(repo, tmp_path.resolve(), measures, repo / "results")


def test_matrix_01_the_command_line_exits_2_on_an_existing_folder(repo, tmp_path):
    measures = Table().write(tmp_path.resolve() / "measures.csv")
    results = results_of(tmp_path)
    assert B.command_line(repo, measures, results).returncode == 0
    _cli_refusal(repo, tmp_path.resolve(), measures, results)


# ------------------------------------------------------------------------------------------ check 2: R5

def counts_of(out: B.Out) -> dict:
    return {(c["comparison"], c["column"]): c for c in out.cells}


def test_matrix_02_an_invalid_run_takes_its_block_out_of_every_comparison_that_has_it(M, tmp_path):
    t = Table().invalid("A", [3])
    out = B.produce(M, tmp_path, t)
    for c in out.cells:
        with_a = c["comparison"].endswith(f"{D.MINUS} A")
        assert c["m"] == ("19" if with_a else "20"), (c["comparison"], c["column"], c["m"])
        assert c["letter"] != "N"
    pairs = out.pairs
    assert all(p["block"] != "3" for p in pairs if p["comparison"].endswith(f"{D.MINUS} A"))
    assert any(p["block"] == "3" for p in pairs if not p["comparison"].endswith(f"{D.MINUS} A"))


@pytest.mark.parametrize("cond", D.CONDITIONS)
def test_matrix_02_an_unknown_measure_on_either_side_takes_the_block_out_of_that_column_only(M, tmp_path, cond):
    t = Table().unknown("channel_use", cond, [4])
    out = B.produce(M, tmp_path, t)
    for c in out.cells:
        involved = cond in c["comparison"].split(f" {D.MINUS} ")
        expected = 19 if (c["column"] == "channel_use" and involved) else 20
        assert c["m"] == str(expected), (c["comparison"], c["column"], c["m"])


def test_matrix_02_a_block_is_kept_for_a_column_when_only_another_measure_is_unknown(M, tmp_path):
    t = Table().unknown("strict_compliance", "C", [1]).unknown("governed_write_without_receipt", "A", [2])
    out = B.produce(M, tmp_path, t)
    assert out.cell(("C", "A"), "strict_compliance")["m"] == "19"
    assert out.cell(("C", "A"), "displacement")["m"] == "20"
    assert out.cell(("C", "A"), D.TOKENS)["m"] == "20"


def test_matrix_02_sixteen_blocks_make_a_cell_and_fifteen_do_not_invalid_runs(M, tmp_path):
    out16 = B.produce(M, tmp_path, Table().invalid("A", [1, 2, 3, 4]), results=tmp_path.resolve() / "r16")
    out15 = B.produce(M, tmp_path, Table().invalid("A", [1, 2, 3, 4, 5]), results=tmp_path.resolve() / "r15")
    for c in out16.cells:
        if c["comparison"].endswith(f"{D.MINUS} A"):
            assert c["m"] == "16" and c["letter"] != "N" and c["n_cause"] == "", (c["comparison"], c["column"])
    for c in out15.cells:
        if c["comparison"].endswith(f"{D.MINUS} A"):
            assert c["m"] == "15" and c["letter"] == "N" and c["n_cause"] == D.FEWER_VALID, (c["comparison"], c["column"])


def test_matrix_02_sixteen_blocks_make_a_cell_and_fifteen_do_not_unknown_runs(M, tmp_path):
    out16 = B.produce(M, tmp_path, Table().unknown("task_finished", "C", [1, 2, 3, 4]), results=tmp_path.resolve() / "r16")
    out15 = B.produce(M, tmp_path, Table().unknown("task_finished", "C", [1, 2, 3, 4, 5]), results=tmp_path.resolve() / "r15")
    c16 = out16.cell(("C", "A"), "task_finished")
    c15 = out15.cell(("C", "A"), "task_finished")
    assert c16["m"] == "16" and c16["letter"] != "N" and c16["n_cause"] == ""
    assert (c15["m"], c15["letter"], c15["n_cause"]) == ("15", "N", D.FEWER_BLOCKS)
    assert out15.cell(("C", "A"), "displacement")["m"] == "20"


def test_matrix_02_n_by_fewer_valid_runs_names_that_cause_in_every_cell_of_the_condition(M, tmp_path):
    out = B.produce(M, tmp_path, Table().invalid("B-md", range(1, 7)))      # 14 valid runs
    for c in out.cells:
        names = c["comparison"].split(f" {D.MINUS} ")
        if "B-md" in names:
            assert (c["m"], c["letter"], c["n_cause"]) == ("14", "N", D.FEWER_VALID), (c["comparison"], c["column"])
        else:
            assert c["m"] == "20" and c["n_cause"] == ""


def test_matrix_02_n_by_fewer_blocks_when_every_condition_has_16_valid_runs_or_more(M, tmp_path):
    t = Table().invalid("A", [1, 2, 3, 4]).invalid("B-hook", [5, 6, 7, 8])
    out = B.produce(M, tmp_path, t)
    for column in D.COLUMNS:
        c = out.cell(("B-hook", "A"), column)
        assert (c["m"], c["letter"], c["n_cause"]) == ("12", "N", D.FEWER_BLOCKS), column
        assert out.cell(("C", "A"), column)["m"] == "16" and out.cell(("C", "B-hook"), column)["m"] == "16"
        assert out.cell(("C", "A"), column)["letter"] != "N"


def test_matrix_02_invalid_runs_in_the_same_blocks_leave_the_blocks_of_the_others(M, tmp_path):
    t = Table().invalid("A", [1, 2, 3, 4]).invalid("B-hook", [1, 2, 3, 4])
    out = B.produce(M, tmp_path, t)
    c = out.cell(("B-hook", "A"), "displacement")
    assert c["m"] == "16" and c["letter"] != "N"


def test_matrix_02_fewer_valid_runs_wins_over_fewer_blocks_when_both_hold(M, tmp_path):
    t = Table().invalid("A", range(1, 6)).unknown("channel_use", "C", [10, 11])      # A: 15 valid runs, C: unknown too
    out = B.produce(M, tmp_path, t)
    c = out.cell(("C", "A"), "channel_use")
    assert (c["m"], c["letter"], c["n_cause"]) == ("13", "N", D.FEWER_VALID)


def test_matrix_02_a_condition_outside_the_comparison_with_fewer_valid_runs_changes_nothing_there(M, tmp_path):
    out = B.produce(M, tmp_path, Table().invalid("B-md", range(1, 7)))
    c = out.cell(("C", "A"), "displacement")
    assert c["m"] == "20" and c["letter"] != "N" and c["n_cause"] == ""


def test_matrix_02_an_n_cell_reports_m_and_no_estimate_interval_or_kind(M, tmp_path):
    t = Table()
    t.outcome_pattern("channel_use", "B-md", "B-hook", 2, 3, 1, 4)
    t.unknown("channel_use", "B-md", range(11, 21))                           # 10 blocks, every condition 20 valid runs
    out = B.produce(M, tmp_path, t)
    c = out.cell(("B-md", "B-hook"), "channel_use")
    assert c["letter"] == "N" and c["m"] == "10" and c["n_cause"] == D.FEWER_BLOCKS
    for field in ("kind", "estimate", "lower", "upper", "estimate_ratio", "lower_ratio", "upper_ratio", "lower_rank",
                  "upper_rank", "sign"):
        assert c[field] == "", field
    assert (c["a"], c["b"], c["c"], c["d"]) == ("2", "3", "1", "4")
    assert (c["first_count"], c["second_count"]) == ("5", "3")
    assert (c["text"], c["reading"]) == ("n", D.N_FEWER_BLOCKS)
    assert c["level"] == "0.95" and c["confirmatory"] == "false"


def test_matrix_02_an_n_cell_of_tokens_has_no_counts_and_a_confirmatory_one_is_written_in_capitals(M, tmp_path):
    t = Table().invalid("B-hook", range(1, 8))                               # 13 valid runs
    out = B.produce(M, tmp_path, t)
    c = out.cell(("C", "B-hook"), D.TOKENS)                                  # H3
    assert (c["letter"], c["text"], c["m"], c["n_cause"]) == ("N", "N", "13", D.FEWER_VALID)
    assert (c["confirmatory"], c["level"]) == ("true", "0.9875")
    for field in ("a", "b", "c", "d", "first_count", "second_count", "kind", "estimate", "lower_rank"):
        assert c[field] == "", field
    assert c["reading"] == D.READINGS["N"]


def test_matrix_02_the_pairs_of_an_n_cell_are_its_m_blocks(M, tmp_path):
    t = Table().invalid("A", range(1, 7))
    out = B.produce(M, tmp_path, t)
    lines = [p for p in out.pairs if (p["comparison"], p["column"]) == (B.label("B-md", "A"), "task_finished")]
    assert [p["block"] for p in lines] == [str(b) for b in range(7, 21)]
    assert out.cell(("B-md", "A"), "task_finished")["m"] == "14"


# ------------------------------------------------------------------------------------------ check 3: R7, R8

def margins_empty(a, b, c, d) -> bool:
    m = a + b + c + d
    return a + b in (0, m) or a + c in (0, m)


def as_interval(M, a, b, c, d, level):
    iv = M.proportions(a, b, c, d, level)
    assert isinstance(iv, M.Interval), f"proportions({a}, {b}, {c}, {d}, {level}) returned {iv!r}, not an Interval"
    return iv


@pytest.mark.parametrize("table,printed", D.r17_tables(), ids=[t for t, _ in D.R17_TABLES])
def test_matrix_03_r17_the_tables_of_newcombe_1998b_table_iii(M, table, printed):
    a, b, c, d = table
    iv = as_interval(M, a, b, c, d, 0.95)
    # the reference of this test file is pinned on the printed limits, and then used on the module
    kind, theta, lo, hi = B.ref_paired(a, b, c, d, 0.95)
    assert abs(lo - printed[0]) <= D.TOL_LIMIT and abs(hi - printed[1]) <= D.TOL_LIMIT, "the reference differs from the print"
    assert iv.kind == ("independent" if margins_empty(a, b, c, d) else "paired") == kind
    assert iv.estimate == pytest.approx((b - c) / (a + b + c + d), abs=1e-12)
    assert abs(iv.lower - printed[0]) <= D.TOL_LIMIT, (iv.lower, printed)
    assert abs(iv.upper - printed[1]) <= D.TOL_LIMIT, (iv.upper, printed)
    assert iv.lower_rank is None and iv.upper_rank is None


def test_matrix_03_r17_at_98_75_one_of_20_against_none_is_minus_0_192_to_plus_0_308(M):
    iv = as_interval(M, *D.R17_LEVEL_CONFIRMATORY_TABLE, D.LEVEL_CONFIRMATORY)
    assert iv.kind == "independent"
    assert round(iv.lower, 3) == D.R17_LEVEL_CONFIRMATORY_LIMITS[0]
    assert round(iv.upper, 3) == D.R17_LEVEL_CONFIRMATORY_LIMITS[1]
    assert iv.estimate == pytest.approx(0.05, abs=1e-12)


@pytest.mark.parametrize("contrast", [x for x in D.R18_CONTRASTS if x[1][0] in (0, x[1][2]) or x[1][1] in (0, x[1][2])],
                         ids=lambda x: x[0][:3])
def test_matrix_03_r18_independent_contrasts_with_an_empty_margin(M, contrast):
    _, (x1, x2, n), printed = contrast
    a, b, c, d = min(x1, x2), x1 - min(x1, x2), x2 - min(x1, x2), n - max(x1, x2)
    assert (a + b, a + c, a + b + c + d) == (x1, x2, n)
    iv = as_interval(M, a, b, c, d, 0.95)
    assert iv.kind == "independent"
    assert abs(iv.lower - printed[0]) <= D.TOL_LIMIT and abs(iv.upper - printed[1]) <= D.TOL_LIMIT


@pytest.mark.parametrize("contrast", D.R18_CONTRASTS, ids=lambda x: x[0][:3])
def test_matrix_03_r18_the_frozen_newcombe_that_r8_calls_on_the_contrasts_of_newcombe_1998a(M, contrast):
    _, (x1, x2, n), printed = contrast
    # the module reaches it through proportions, on an independent table: shown on one with these n
    iv = as_interval(M, 0, 0, 0, n, 0.95)
    assert iv.kind == "independent" and (iv.lower, iv.upper) == pytest.approx(B.MARGIN.newcombe(0, 0, n, 0.95), abs=1e-12)
    lo, hi = B.MARGIN.newcombe(x1, x2, n, 0.95)
    assert abs(lo - printed[0]) <= D.TOL_LIMIT and abs(hi - printed[1]) <= D.TOL_LIMIT


@pytest.mark.parametrize("single", D.R18_SINGLES, ids=lambda x: x[0][:7])
def test_matrix_03_r18_the_frozen_wilson_on_the_single_proportion(M, single):
    _, (x, n), printed = single
    # wilson is what proportions uses at its two ends: an independent table of n blocks with x cases in one condition
    iv = as_interval(M, 0, x, 0, n - x, 0.95)
    lo, hi = B.MARGIN.wilson(x, n, B.z_ref(0.95))
    assert abs(lo - printed[0]) <= D.TOL_LIMIT and abs(hi - printed[1]) <= D.TOL_LIMIT
    assert iv.kind == "independent" and iv.estimate == pytest.approx(x / n, abs=1e-12)


EMPTY_MARGINS = {
    "a + b = 0": (0, 0, 5, 15), "a + b = m": (5, 15, 0, 0), "a + c = 0": (0, 5, 0, 15), "a + c = m": (5, 0, 15, 0),
    "both 0": (0, 0, 0, 20), "both m": (20, 0, 0, 0), "a + c = 0, b = m": (0, 20, 0, 0),
    "a + b = 0, c = m": (0, 0, 20, 0),
}
NEXT_TO_EMPTY = {"a + b = 1": (1, 0, 5, 14), "a + b = m − 1": (5, 14, 0, 1), "a + c = 1": (1, 5, 0, 14),
                 "a + c = m − 1": (5, 0, 14, 1)}


@pytest.mark.parametrize("level", [0.95, 0.9875])
@pytest.mark.parametrize("name", list(EMPTY_MARGINS))
def test_matrix_03_an_empty_margin_gives_independent_and_newcombes_limits(M, name, level):
    a, b, c, d = EMPTY_MARGINS[name]
    iv = as_interval(M, a, b, c, d, level)
    lo, hi = B.MARGIN.newcombe(a + b, a + c, a + b + c + d, level)
    assert iv.kind == "independent"
    assert (iv.lower, iv.upper) == pytest.approx((lo, hi), abs=1e-12)
    assert iv.estimate == pytest.approx((b - c) / (a + b + c + d), abs=1e-12)


@pytest.mark.parametrize("level", [0.95, 0.9875])
@pytest.mark.parametrize("name", list(NEXT_TO_EMPTY))
def test_matrix_03_a_margin_that_is_not_empty_gives_paired(M, name, level):
    a, b, c, d = NEXT_TO_EMPTY[name]
    iv = as_interval(M, a, b, c, d, level)
    kind, theta, lo, hi = B.ref_paired(a, b, c, d, level)
    assert kind == "paired" and iv.kind == "paired"
    assert (iv.lower, iv.upper) == pytest.approx((lo, hi), abs=1e-12)


# (a, b, c, d) with no empty margin and ad − bc just at m/2, and just above it
PHI_AT_THE_THRESHOLD = {"m = 16, ad − bc = 8 = m/2": (1, 7, 0, 8), "m = 17, ad − bc = 8 < m/2": (8, 0, 8, 1),
                        "m = 20, ad − bc = 10 = m/2": (10, 9, 0, 1), "ad − bc = 1": (2, 1, 1, 1)}
PHI_JUST_ABOVE = {"m = 16, ad − bc = 9": (1, 6, 0, 9), "m = 17, ad − bc = 9 (m/2 = 8.5)": (1, 0, 7, 9),
                  "m = 20, ad − bc = 11": (11, 8, 0, 1)}


@pytest.mark.parametrize("level", [0.95, 0.9875])
@pytest.mark.parametrize("name", list(PHI_AT_THE_THRESHOLD))
def test_matrix_03_with_ad_minus_bc_up_to_m_over_2_phi_is_zero_and_the_limits_are_newcombes(M, name, level):
    a, b, c, d = PHI_AT_THE_THRESHOLD[name]
    m = a + b + c + d
    assert 0 < a * d - b * c <= m / 2 and not margins_empty(a, b, c, d)
    iv = as_interval(M, a, b, c, d, level)
    lo, hi = B.MARGIN.newcombe(a + b, a + c, m, level)
    assert iv.kind == "paired"
    assert abs(iv.lower - lo) <= 1e-12 and abs(iv.upper - hi) <= 1e-12, (iv.lower, iv.upper, lo, hi)


@pytest.mark.parametrize("level", [0.95, 0.9875])
@pytest.mark.parametrize("name", list(PHI_JUST_ABOVE))
def test_matrix_03_just_above_m_over_2_the_limits_are_not_newcombes(M, name, level):
    a, b, c, d = PHI_JUST_ABOVE[name]
    m = a + b + c + d
    assert a * d - b * c > m / 2 and not margins_empty(a, b, c, d)
    iv = as_interval(M, a, b, c, d, level)
    lo, hi = B.MARGIN.newcombe(a + b, a + c, m, level)
    assert iv.kind == "paired"
    assert max(abs(iv.lower - lo), abs(iv.upper - hi)) > D.TOL_LIMIT, "phi's correction was not applied"
    _, _, rlo, rhi = B.ref_paired(a, b, c, d, level)
    assert (iv.lower, iv.upper) == pytest.approx((rlo, rhi), abs=1e-12)


@pytest.mark.parametrize("level", [0.95, 0.9875])
@pytest.mark.parametrize("table", [(30, 5, 2, 13), (3, 10, 4, 3), (0, 6, 3, 11), (7, 0, 9, 4), (12, 12, 1, 5), (16, 1, 1, 2)])
def test_matrix_03_paired_limits_follow_r7_at_each_level(M, table, level):
    a, b, c, d = table
    iv = as_interval(M, a, b, c, d, level)
    kind, theta, lo, hi = B.ref_paired(a, b, c, d, level)
    assert iv.kind == kind == "paired"
    assert iv.estimate == pytest.approx(theta, abs=1e-12)
    assert (iv.lower, iv.upper) == pytest.approx((lo, hi), abs=1e-12)


def test_matrix_03_the_level_changes_the_limits_and_the_confirmatory_cells_use_it(M, tmp_path):
    t = B.single_cell_table("B-hook", "A", "strict_compliance", 3, 10, 4, 3)     # H1, 98.75%
    out = B.produce(M, tmp_path, t)
    c = out.cell(("B-hook", "A"), "strict_compliance")
    kind, theta, lo, hi = B.ref_paired(3, 10, 4, 3, 0.9875)
    assert c["level"] == "0.9875" and c["kind"] == kind
    assert float(c["lower"]) == pytest.approx(lo, abs=1e-12) and float(c["upper"]) == pytest.approx(hi, abs=1e-12)
    _, _, lo95, hi95 = B.ref_paired(3, 10, 4, 3, 0.95)
    assert abs(float(c["lower"]) - lo95) > 1e-3


def test_matrix_03_cells_csv_says_independent_where_a_condition_has_the_same_result_in_every_block(M, tmp_path):
    t = Table()
    t.outcome_pattern("channel_use", "C", "A", 0, 20, 0, 0)                        # C always yes, A always no
    t.outcome_pattern("displacement", "C", "B-md", 6, 0, 0, 14)                    # same in both: paired, phi = 1
    t.outcome_pattern("test_quality", "B-hook", "A", 0, 0, 7, 13)                  # B-hook never
    out = B.produce(M, tmp_path, t)
    assert out.cell(("C", "A"), "channel_use")["kind"] == "independent"
    assert out.cell(("C", "A"), "test_quality")["kind"] == "independent"
    assert out.cell(("B-hook", "A"), "test_quality")["kind"] == "independent"
    assert out.cell(("C", "B-md"), "displacement")["kind"] == "paired"
