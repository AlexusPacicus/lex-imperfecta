"""Tests of specs/tables.md, sixth cycle: "Cycle 6 in detail" items 1-10 (the two files `results` reads per valid attempt and HEAD's bank; the
outputs T5, its validity section, G x Q, quality per kB, the retained tests with detected changes, the per-mutant profiles, the heatmap and F4),
with R2, R3, R7, R8, R15, R16, R22, R23, M12-M14, the levels detail, I1-I4 and section 9's items 4, 5, 9 and 10 for them. Test first, blind,
written from the record and the skeleton (`f63b4e7`: `quality`, `mutants`, `svg.heatmap_svg`, `svg.f4_svg`, `svg.BLUES`, `levels.T5_retained_changed`,
every new function returning an empty value) and cycles 1-5's green code and tests (`9d6ef4b`).

Synthetic inputs only, built under tmp_path (tables_builders.py, tables6_builders.py). Expected values come from the record's words applied to the
facts the world is built from (tables6_builders.py: the expectation functions never read a written file), plus hand-written literals for chosen
rows; never from the functions under test.

Where the record is open the tests read it as the docstring of the test says (and as the writer's report lists)."""
from __future__ import annotations

import contextlib
import copy
import csv
import io
import json
import os
import shutil
from fractions import Fraction
from pathlib import Path

import pytest

from tables import Refused, describe, entry, levels, mutants, quality, svg

import tables2_builders as T
import tables3_builders as T3
import tables5_builders as T5
import tables6_builders as T6
import tables_builders as B
from tables_builders import World, norm, sha

F = Fraction
REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "tables.md"))
STAGES = ("instrument", "results", "sensitivity")
PRE, POST, DIAG = "preregistered exploratory", "post-registration exploratory", "instrument diagnostic"
CONDS = B.CONDITIONS
D14, D20, D21 = "2026-12-14", "2026-12-20", "2026-12-21"


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture(scope="session")
def template(tmp_path_factory) -> Path:
    return B.make_template(tmp_path_factory.mktemp("tables6_template") / "repo")


@pytest.fixture
def mk(tmp_path, template):
    def make(sub=None, **kw) -> World:
        base = tmp_path / sub if sub else tmp_path
        base.mkdir(exist_ok=True)
        return World(base, template, **kw)
    return make


@contextlib.contextmanager
def home_in(tmp: Path):
    old = os.environ.get("HOME")
    os.environ["HOME"] = str(tmp / "home")
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = old


class Ran:
    """A world, its facts and two runs of `results` into two roots (the outcomes are asserted by the tests that read them)."""

    def __init__(self, w, facts, a, b, outs) -> None:
        self.w, self.facts, self.a, self.b, self.outs = w, facts, a, b, outs

    def folder(self, i: int = 0) -> Path:
        out, root = self.outs[i], (self.a, self.b)[i]
        folder = self.w.folder(root)
        assert out.code == 0, out
        assert out.out == f"{folder}\n", out
        assert folder.is_dir(), out
        return folder


def run_world(template, tmp_path_factory, name, facts) -> Ran:
    tmp = tmp_path_factory.mktemp(name)
    with home_in(tmp):
        (tmp / "home").mkdir(exist_ok=True)
        w = T6.make_world(tmp / "w", template, facts)
        a, b = tmp / "res-a", tmp / "res-b"
        a.mkdir()
        b.mkdir()
        return Ran(w, facts, a, b, [w.run(entry.main, "results", results=r) for r in (a, b)])


@pytest.fixture(scope="session")
def qr(template, tmp_path_factory) -> Ran:
    """The quality world: 22 valid runs of the six-block schedule, hand-chosen grades, kills, tests and bytes, run twice by `results`."""
    return run_world(template, tmp_path_factory, "tables6_q", T6.facts())


def run(w: World, stage: str = "instrument", **over) -> B.Out:
    return w.run(entry.main, stage, **over)


def accepted(w: World, out: B.Out, results: Path | None = None) -> Path:
    assert out.code == 0, out
    folder = w.folder(results)
    assert out.out == f"{folder}\n", out
    assert folder.is_dir(), out
    return folder


def refused(w: World, out: B.Out, before: dict, *words: str) -> None:
    assert out.code == 2, out
    assert out.err.startswith("tables: refused:"), out
    for word in words:
        assert word in out.err, (word, out.err)
    assert out.out == "", out
    assert B.tree_state(w.tmp) == before


def inputs_of(folder: Path) -> dict:
    return json.loads((folder / "inputs.json").read_text(encoding="utf-8"))


def table(folder: Path, name: str, columns) -> list[dict]:
    """A written table: asserted written, canonical CSV, with exactly the record's columns; its rows as dicts."""
    header, rows = T.read_table(folder / name)
    assert header == list(columns), (name, header)
    return [dict(zip(header, r)) for r in rows]


def txt(row: dict) -> dict:
    """A row of a module function as CSV text (a boolean is written yes or no)."""
    return {k: ("yes" if v is True else "no" if v is False else describe.text(v)) for k, v in row.items()}


def stub_label(indicator: str) -> dict:
    """A `label` that shows which indicator a module asked for."""
    return {"level": f"level of {indicator}", "decision_date": f"date of {indicator}"}


def same(got: list[dict], want: list[dict], columns, where: str) -> None:
    """The rows equal the expectation in every column after `level` and `decision_date`, in order (the count first); an expected `None` is not
    compared (a cell the record leaves open)."""
    assert len(got) == len(want), (where, len(got), len(want))
    for i, (g, w) in enumerate(zip(got, want)):
        for c in columns[2:]:
            if w[c] is None:
                continue
            assert g.get(c, "") == w[c], (where, i, c, g.get(c, ""), w[c])


class Src:
    """Where a table's rows come from: the module function (`unit`: `quality.outputs` over the facts' runs, `mutants.outputs`) or the file
    `results` wrote (`e2e`). The assertions that the result exists are made when the rows are asked for, inside the test."""

    def __init__(self, mode: str, ran: Ran | None, facts: dict) -> None:
        self.mode, self.ran, self.facts = mode, ran, facts

    def rows(self, name: str) -> list[dict]:
        if self.mode == "e2e":
            return table(self.ran.folder(), name, T6.COLUMNS_OF.get(name) or {"profiles.csv": T6.PROFILE_COLUMNS,
                                                                              "profiles_pairs.csv": T6.PAIR_COLUMNS}[name])
        if name in ("profiles.csv", "profiles_pairs.csv"):
            out = mutants.outputs(**T6.mutant_inputs(self.facts), label=stub_label)
            assert set(out) == {"profiles.csv", "profiles_pairs.csv"}, set(out)
            columns = T6.PROFILE_COLUMNS if name == "profiles.csv" else T6.PAIR_COLUMNS
        else:
            out = quality.outputs(T6.quality_runs(self.facts), stub_label)
            assert set(out) == set(T6.QUALITY_TABLES), set(out)
            columns = T6.COLUMNS_OF[name]
        rows = [txt(r) for r in out[name]]
        assert rows and all(set(columns) <= set(r) for r in rows), name
        return rows

    def level(self, indicator: str, level: str, date: str) -> tuple[str, str]:
        """The (level, decision date) the rows of `indicator` must carry in this mode."""
        return (f"level of {indicator}", f"date of {indicator}") if self.mode == "unit" else (level, date)


@pytest.fixture(params=["unit", "e2e"])
def src(request) -> Src:
    ran = request.getfixturevalue("qr") if request.param == "e2e" else None
    return Src(request.param, ran, T6.facts())


def stage_world(mk, stage: str, **kw) -> World:
    w = mk(**kw)
    if stage == "sensitivity":
        T3.make_consistent(w)
    return w


# ====================================================================================================== guards (pass at the skeleton)
SENTENCES = [
    'Include the descriptive breakdown approved on 21 December 2026 before opening results (reporting, "Retained tests with detected changes"). Read `score.json` fields `tests.retained` and `tests.retained_changed` per valid run and sum the latter by condition with the availability rules in that section.',
    'Count test IDs within runs, without deduplication across runs or a cross with task completion. - R16. **Per-mutant profiles.** The 154 bank IDs outside the floor (188 − 34), verified against `bank/bank.json` (IDs, rule, floor) before use.',
    'Per mutant and condition, over the valid attempt of each scheduled row, from `kills.csv` `first` only: K, S, N = K + S, K/N (N = 0 `unavailable`); timeouts, verified absence of eligible tests (only when `score.json` shows no eligible test, never from an empty `first`), unavailable or unknown outcomes with reasons;',
    'invalid rows apart; every category reconciled to the 20 scheduled rows **[M12]**. C vs B-hook per mutant over blocks evaluable on both sides: both killed, C only, B-hook only, neither, summing to the complete-pair denominator, excluded blocks by reason and side.',
    'Full count table and a 154-row heatmap (A, B-hook, B-md, C), grouped by rule, ordered by frozen ID, one 0–1 scale, missing distinct from zero, denominators shown **[M13]**. No cut-off, index or test. Cycle 6 in detail (Engineering, 21 December 2026, where R15, R16, R22, R23, M12–M14 and the earlier detail are silent;',
    '`tables/quality.py`, `tables/mutants.py`, `tables/svg.py`): 1. **Inputs.** `results` reads also, per valid attempt, `score/<key>/kills.csv` and `score/<key>/tests.csv` (not readable: "cannot be read";',
    '`kills.csv`\'s header not the frozen `KILLS_COLUMNS` of `analysis/score.py`, its `mutant` column not the bank\'s IDs each once, or a row whose `rule` or `floor` (`yes` or `no`) differs from the bank\'s: "kills.csv";',
    '`tests.csv`\'s header not the frozen `TESTS_COLUMNS`: "tests.csv"), and HEAD\'s `bank/bank.json` and `bank/mutants.csv`, checked as `score.py`\'s `_read_bank` checks them (its refusal is "bank"): the bank\'s IDs are its `ids` (ascending, the frozen ID order), each with its `rule` and its `floor`.',
    'Files read: `score/<key>/kills.csv`, `score/<key>/tests.csv`, `S1/bank/bank.json`, `S1/bank/mutants.csv`. Values of `score.json` are written through `describe.text`, `true` and `false` as `yes` and `no`; a number score wrote as a float stays as written (no rounding). 2.',
    "**Outputs of `results`** (CSV as cycle 2's item 3): `t5_runs.csv`, `t5_rules.csv`, `t5_gq.csv`, `t5_quality_per_kb.csv`, `t5_validity.csv`, `t5_coverage.csv`, `t5_retained.csv`, `t5_retained_summary.csv`, `profiles.csv`, `profiles_pairs.csv`, `heatmap.svg`, `f4.csv`, `f4.svg`.",
    'Runs in schedule order, conditions in the frozen `CONDITIONS` order. 3.',
    '**`t5_runs.csv`** (`label("T5_grades")`), per valid run: `key`, `row`, `block`, `condition`, `grade` and `test_quality` (`score`), `killed`, `floor`, `reference`, `mutants`, `normalised` (`score.overall`, uncapped), `covered`, `breadth`, `depth` (`score`), `normalised_without_asserts` (`without_assertions.score.overall.normalised`), `discrepancies` and `discrepancies_without_asserts` (the entries of `discrepancies` per `branch`), `timeouts` and `timeouts_without_asserts` (the lengths of `reports.timeouts`\' two lists).',
    '**`t5_rules.csv`** (`label("T5_grades")`), per valid run and rule of `score.rules` (sorted): `key`, `row`, `condition`, `rule`, `killed`, `floor`, `reference`, `mutants`, `normalised`, `breadth`, `covered`. 4. **`t5_gq.csv`**, per condition, columns `condition`, `analysis`, `g`, `value`, `count`, `n`, `N`, `rate`, `excluded`.',
    "G is `measures.csv`'s `governed_completion`, Q its `test_quality`; a lower grade is `score.grade` C, D or F; zero kills above floor is `score.overall.killed` equal to its `floor`; G and Q are known when `yes` or `no`, the other two always. `N` is the condition's valid runs.",
    'Rows, in this order: `G` and `Q` (`label("T5")`): `count` the `yes`, `n` the known, `rate` `count`/`n` (`not applicable` with `n` 0), `excluded` `<measure> unknown (<k>)` or empty;',
    '`G x Q`, `G x lower grade`, `G x zero kills above floor` (`label("gq_crosses")`): one row per pair (`g`, `value`) in the order yes/yes, yes/no, no/yes, no/no, `count` its runs, `n` the runs known for both, `rate` empty, `excluded` the reasons (`governed_completion unknown (<k>)`, then `test_quality unknown (<k>)`, joined by `; `;',
    'a run unknown for both counts under each); `Q given G` (`label("gq_crosses")`): `count` the G-positive runs with Q `yes`, `n` the G-positive runs with Q known, `N` the G-positive runs, `rate` `count`/`n` (`not applicable` with `n` 0), `excluded` `test_quality unknown (<k>)` or empty. 5.',
    '**`t5_quality_per_kb.csv`** (`label("T5")`), per condition: `condition`, `n`, `missing`, `median`, `min`, `max` (`describe.median_range` over extract\'s `quality_per_kb` values that are known), `not_available` (`<availability>: <cause> (<k>)` for the others, sorted, joined by `; `). No quartiles. 6.',
    '**`t5_validity.csv`** (`label("T5_validity")`), per valid run: `key`, `row`, `condition`; the eight of `tests` (`new`, `collected`, `not_collected`, `counted`, `eligible`, `retained`, `retained_changed`, `displaced`); `asserts_total`, `asserts_found`, `asserts_eligible` (`reports.asserts`); `unresolved` (`reports.unresolved`);',
    "`collection_errors` (the paths of `reports.collection_errors`, sorted, joined by spaces); `diagnostic_listed` (`reports.diagnostic.listed`); from `tests.csv`'s new tests (`new` `yes`): `exclusions` (`<reason> (<k>)` for each non-empty `reason`, sorted, joined by `;",
    '`), `xpassed`, `xfailed` (the new tests whose `reason` is that word), `original_outcomes` (`<outcome_1> (<k>)`, sorted, joined by `; `, an empty outcome written `not run`). No percentage, no index.',
    '**`t5_coverage.csv`** (`label("T5_validity")`), per valid run and scope (`overall`, then each rule of `reports.coverage.rules`, sorted): `key`, `row`, `condition`, `scope`, `availability`, `branches`, `covered`, `cause`; an unavailable or not applicable coverage gives one `overall` row with its availability and cause. 7.',
    '**Retained tests with detected changes** (`label("T5_retained_changed")`). `t5_retained.csv`, per valid run: `key`, `row`, `condition`, `retained`, `retained_changed` (`tests`\' two, an integer each or the run is `missing`), `availability` (`available` or `missing`).',
    '`t5_retained_summary.csv`, per condition: `condition`, `runs`, `available`, `missing`, `retained_changed` (the sum over the available runs; `unavailable` with none available). Test IDs within runs; no deduplication across runs, no cross with task completion. 8. **Profiles** (R16, `label("mutant_profiles")`).',
    "The mutants outside the floor, in the bank's order within each rule, rules sorted. For each and each condition, the condition's scheduled rows; a row's category: `invalid row` (`measures.csv` `valid` not `yes`), else its `kills.csv` `first`: `killed`, `survived`, `timeout`;",
    "an empty `first`: `no eligible tests` when `score.json`'s `tests.eligible` is 0, else `unknown`. `profiles.csv`: `rule`, `mutant`, `condition`, `scheduled`, `killed` (K), `survived` (S), `evaluable` (N = K + S), `rate` (K/N; `unavailable` with N 0), `timeout`, `no_eligible_tests`, `unknown`, `invalid_row`;",
    'the six categories sum to `scheduled` (M12).',
    "`profiles_pairs.csv`, per mutant: `rule`, `mutant`, `both`, `c_only`, `b_hook_only`, `neither`, `pairs` (their sum: the blocks with both sides `killed` or `survived`), `excluded_blocks`, `excluded` (`C <category> (<k>)`, then `B-hook <category> (<k>)`, for the non-evaluable categories in M12's order, joined by `; `;",
    'a block non-evaluable on both sides counts under each side). 9. **Heatmap** (`heatmap.svg`, M13). A `<g class="rule" data-rule="<rule>">` per rule in item 8\'s order;',
    'inside, per mutant a `<g class="mutant" data-mutant="<id>">` with, per condition of the frozen `CONDITIONS`, a `<rect class="cell" data-condition="<c>" data-k="<K>" data-n="<N>" data-step="<s>" fill="<colour>">` and a `<text class="n">` holding N;',
    'with N 0 the rect\'s class is `cell missing`, fill `#ffffff`, no `data-step`, and a `<path class="cross">` crosses it. Scale: ColorBrewer Blues, 9 classes (`#f7fbff`, `#deebf7`, `#c6dbef`, `#9ecae1`, `#6baed6`, `#4292c6`, `#2171b5`, `#08519c`, `#08306b`); a rate\'s step is min(8, ⌊9·K/N⌋) on the one 0–1 scale;',
    'a `<g class="scale">` holds the nine as `<rect class="step" data-step="<s>" fill="<colour>">`. 10. **F4** (R22, reporting R5; `label("visible_bytes")`). `f4.csv`, per valid run: `key`, `row`, `condition`, `visible_text_bytes` (extract\'s measure: its value when known, else empty), `availability`, `cause`, `grade` (`score.grade`).',
    '`f4.svg`: a `<g class="panel" data-condition="<c>">` per condition; one x axis for all, the grades A, B, C, D, F (no E), x = 40 + 40·i; one y axis for all, y = 20 + 200·(max − v)/max over every known value of every panel (y = 120 when max is 0), two decimals;',
    'per distinct (grade, bytes) of a panel a `<circle class="point" data-grade="<g>" data-bytes="<v>" data-n="<runs>">`, and a `<text class="multiplicity">` holding the count when it is above 1; each run whose bytes are not known a `<text class="unknown" data-key="<key>">`, apart from the points.',
    "**M12 · Profiles' categories.** `killed`, `survived`, `timeout`, `no eligible tests` (score shows none), `unknown` (an empty `first` otherwise, or no `kills.csv`), `invalid row`.",
    '**M13 · Heatmap scale.** One sequential ColorBrewer scale (9 steps, colour-blind safe), white with a cross for missing, N printed in each cell.',
    '- R22. **F4:** "Visible assistant text (UTF-8 bytes)" against grade, four condition panels, common axes, multiplicities for overlaps, unknown grades apart.',
    '- R23. **Heatmap** of R16. All SVGs by hand, deterministic, text readable by the tests.',
    '5. Profiles: 154 IDs exactly; floor mutants excluded; an empty `first` with eligible tests is `unknown`, not absence; the four paired counts sum to their denominator; reconciliation to 20 rows.',
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_tg_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences the cycle 6 tests are built on (whitespace normalised, case kept)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_tg_guard_the_skeletons_columns_are_the_records_lists():
    """Guard: the skeleton's column lists of `quality` and `mutants` are the lists of items 3-8 and 10 as the tests write them."""
    assert list(quality.T5_RUN_COLUMNS) == T6.RUN_COLUMNS
    assert list(quality.T5_RULE_COLUMNS) == T6.RULE_COLUMNS
    assert list(quality.T5_GQ_COLUMNS) == T6.GQ_COLUMNS
    assert list(quality.T5_QPK_COLUMNS) == T6.QPK_COLUMNS
    assert list(quality.T5_VALIDITY_COLUMNS) == T6.VALIDITY_COLUMNS
    assert list(quality.T5_COVERAGE_COLUMNS) == T6.COVERAGE_COLUMNS
    assert list(quality.T5_RETAINED_COLUMNS) == T6.RETAINED_COLUMNS
    assert list(quality.T5_RETAINED_SUMMARY_COLUMNS) == T6.RETAINED_SUMMARY_COLUMNS
    assert list(quality.F4_COLUMNS) == T6.F4_COLUMNS
    assert list(mutants.PROFILE_COLUMNS) == T6.PROFILE_COLUMNS
    assert list(mutants.PAIR_COLUMNS) == T6.PAIR_COLUMNS
    assert callable(quality.outputs) and callable(mutants.outputs) and callable(mutants.check_kills)
    assert callable(svg.heatmap_svg) and callable(svg.f4_svg)
    assert len(T6.QUALITY_TABLES) == 9 and len(B.QUALITY_FILES) == 13 and len(B.RESULTS_FILES) == 44


def test_tg_guard_the_builders_layouts_are_the_producers():
    """Guard: the hand-written layouts of the cycle 6 builders are the producers' constants (score's `KILLS_COLUMNS`, `TESTS_COLUMNS`, `REASONS`,
    `OUTCOMES`, `VERDICTS`; matrix's `CONDITIONS`), the template's bank is the one `score._read_bank` accepts and reads as the builders say, and
    the facts' measure names are the ones extraction's R7 and R8 name."""
    import extract as X
    import matrix as M
    import score as S
    assert B.KILLS_COLUMNS == tuple(S.KILLS_COLUMNS) and B.TESTS_COLUMNS == tuple(S.TESTS_COLUMNS)
    assert T6.CONDS == tuple(M.CONDITIONS)
    reasons = {r for pats in T6.PATTERNS.values() for r, _ in pats} - {""}
    outcomes = {o for pats in T6.PATTERNS.values() for _, o in pats} - {""}
    assert reasons <= set(S.REASONS) and outcomes <= set(S.OUTCOMES)
    assert {T6.VERDICT[c] for c in "KST"} == set(S.VERDICTS)
    bank_json, mutants_csv = B.bank_files()
    read = S._read_bank({"bank/bank.json": bank_json, "bank/mutants.csv": mutants_csv})
    assert read["ids"] == B.BANK_IDS == sorted(B.BANK_IDS) and read["rule"] == B.BANK_RULE and read["floor"] == B.BANK_FLOOR
    assert read["counts"]["overall"]["mutants"] == 12 and read["counts"]["overall"]["floor"] == 4 and read["counts"]["overall"]["reference"] == 10
    assert {r: (v["floor"], v["reference"]) for r, v in read["counts"]["rules"].items()} == {r: v for r, v in B.RULE_FRAME.items()}
    text = Path(X.__file__).read_text(encoding="utf-8")
    for name in ("quality_per_kb", "visible_text_bytes", "test_code_bytes"):
        assert f'"{name}"' in text, name
    assert callable(S.grade) and callable(S.coverage_of) and callable(S.score_attempt)


def test_tg_guard_the_facts_of_the_world_are_what_the_tests_assume():
    """Guard (the builders' own consistency, which no code under test can change): the eight mutants of PROFILE_ORDER are the bank's non-floor
    ids by rule sorted then string order; each kills string has eight letters; a grade F has no eligible test and no other grade has none; the
    retained, quality, byte and kill tables name the 22 valid runs; the schedule holds six rows per condition."""
    outside = [i for i in B.BANK_IDS if not B.BANK_FLOOR[i]]
    assert T6.PROFILE_ORDER == sorted(outside, key=lambda i: (B.BANK_RULE[i], i)) and len(outside) == 8
    assert all(len(s) == 8 and set(s) <= set("KST.") for s in T6.KILLS6.values())
    valid = {r for r, *_ in T6.valid_rows()}
    assert set(T6.STATS) == set(T6.KEEP) == set(T6.QPK) == set(T6.VIS) == valid and len(valid) == 22
    assert set(T6.KILLS6) == {r for r in valid if T6.STATS[r][4] > 0}
    assert all((T6.STATS[r][2] == "F") == (T6.STATS[r][4] == 0) for r in valid)
    assert {c: sum(1 for *_, cc in B.SCHEDULE6 if cc == c) for c in CONDS} == {c: 6 for c in CONDS}
    assert all((T6.STATS[r][1] in ("yes", "no", "unknown")) and (T6.STATS[r][0] in ("yes", "no", "unknown")) for r in valid)
    assert T6.BLUES == ("#f7fbff", "#deebf7", "#c6dbef", "#9ecae1", "#6baed6", "#4292c6", "#2171b5", "#08519c", "#08306b")


# ====================================================================================================== item 1: inputs and refusals
def test_tg_check_kills_accepts_a_kills_csv_of_the_bank_and_returns_its_rows():
    """Item 1: `check_kills(kills, bank)` parses a `kills.csv` whose header is the frozen `KILLS_COLUMNS`, whose `mutant` column is the bank's IDs
    each once and whose `rule` and `floor` (`yes` or `no`) are the bank's: it returns its twelve rows, as the file lists them (strings)."""
    data = B.csv_bytes(B.KILLS_COLUMNS, T6.kills_rows(3))
    rows = mutants.check_kills(data, B.bank_dict())
    assert len(rows) == 12
    assert [r["mutant"] for r in rows] == B.BANK_IDS
    row = next(r for r in rows if r["mutant"] == "10:core/AddNot:0")
    assert (row["rule"], row["floor"], row["first"]) == ("Nouns", "yes", "killed")
    row = next(r for r in rows if r["mutant"] == "12:core/NumberReplacer:2")
    assert (row["rule"], row["floor"], row["first"]) == ("Adverbs", "no", "killed")


def kills_text(rows: list[dict], header=B.KILLS_COLUMNS) -> bytes:
    return B.csv_bytes(header, rows)


def f_header_reversed(rows):
    return kills_text(rows, tuple(reversed(B.KILLS_COLUMNS)))


def f_header_renamed(rows):
    return kills_text(rows, ("mutant", "rule", "floor", "first", "repeat", "af_first", "af_again"))


def f_header_missing_column(rows):
    return kills_text(rows, B.KILLS_COLUMNS[:-1])


def f_header_extra_column(rows):
    return kills_text(rows, B.KILLS_COLUMNS + ("note",))


def f_missing(rows):
    return kills_text(rows[:-1])


def f_repeated(rows):
    return kills_text(rows + [rows[0]])


def f_replaced_by_a_repeat(rows):
    return kills_text(rows[:-1] + [rows[0]])


def f_foreign(rows):
    return kills_text([{**rows[0], "mutant": "99:core/Foreign:0"}] + rows[1:])


def f_calling_mutant(rows):
    """The mutant of mutants.csv whose fate is not `bank` (11:core/AddNot:0) in place of a bank mutant."""
    return kills_text([{**rows[0], "mutant": "11:core/AddNot:0"}] + rows[1:])


def f_rule(rows):
    return kills_text([{**rows[0], "rule": "Contract" if rows[0]["rule"] != "Contract" else "Nouns"}] + rows[1:])


def f_floor_yes_to_no(rows):
    i = next(i for i, r in enumerate(rows) if r["floor"] == "yes")
    return kills_text(rows[:i] + [{**rows[i], "floor": "no"}] + rows[i + 1:])


def f_floor_no_to_yes(rows):
    i = next(i for i, r in enumerate(rows) if r["floor"] == "no")
    return kills_text(rows[:i] + [{**rows[i], "floor": "yes"}] + rows[i + 1:])


def f_floor_true(rows):
    i = next(i for i, r in enumerate(rows) if r["floor"] == "yes")
    return kills_text(rows[:i] + [{**rows[i], "floor": "true"}] + rows[i + 1:])


KILLS_FAULTS = [pytest.param(f, id=f.__name__[2:].replace("_", " ")) for f in (
    f_header_reversed, f_header_renamed, f_header_missing_column, f_header_extra_column, f_missing, f_repeated, f_replaced_by_a_repeat, f_foreign,
    f_calling_mutant, f_rule, f_floor_yes_to_no, f_floor_no_to_yes, f_floor_true)]


@pytest.mark.parametrize("fault", KILLS_FAULTS)
def test_tg_check_kills_refuses_a_kills_csv_that_is_not_the_banks(fault):
    """Item 1: a `kills.csv` whose header is not `KILLS_COLUMNS`, whose `mutant` column is not the bank's IDs each once (one missing, one repeated,
    one of another bank, one only mutants.csv lists) or a row whose `rule` or `floor` differs from the bank's (`yes` or `no`) raises `Refused`
    ("kills.csv")."""
    data = fault(T6.kills_rows(3))
    with pytest.raises(Refused) as exc:
        mutants.check_kills(data, B.bank_dict())
    assert "kills.csv" in str(exc.value)


def edit_kills(w: World, fault, key: str = "k03") -> None:
    rows = csv_rows_of(w.score / key / "kills.csv")
    (w.score / key / "kills.csv").write_bytes(fault(rows))


def csv_rows_of(path: Path) -> list[dict]:
    return B.csv_rows(path)


@pytest.mark.parametrize("fault", KILLS_FAULTS)
def test_tg_a_kills_csv_that_is_not_the_banks_refuses_results(mk, fault):
    """Item 1, end to end: each fault of `kills.csv` of a valid attempt (k03) is refused ("kills.csv"), exit 2, nothing written, stdout empty."""
    w = mk()
    edit_kills(w, fault)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, "kills.csv")


@pytest.mark.parametrize("header", [B.TESTS_COLUMNS[::-1], B.TESTS_COLUMNS[:-1], B.TESTS_COLUMNS + ("note",),
                                    ("name",) + B.TESTS_COLUMNS[1:]], ids=["reversed", "a column short", "an extra column", "a renamed column"])
def test_tg_a_tests_csv_with_another_header_refuses_results(mk, header):
    """Item 1: a `tests.csv` whose header is not the frozen `TESTS_COLUMNS` is refused ("tests.csv"), exit 2, nothing written."""
    w = mk()
    rows = csv_rows_of(w.score / "k03" / "tests.csv")
    (w.score / "k03" / "tests.csv").write_bytes(B.csv_bytes(header, [{c: r.get(c, "") for c in header} for r in rows]))
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, "tests.csv")


def absent(name: str):
    def f(w):
        (w.score / "k03" / name).unlink()
    return f


def a_folder(name: str):
    def f(w):
        p = w.score / "k03" / name
        p.unlink()
        p.mkdir()
    return f


UNREADABLE = [pytest.param(absent(n), id=f"{n} absent") for n in ("kills.csv", "tests.csv")] \
    + [pytest.param(a_folder(n), id=f"{n} is a folder") for n in ("kills.csv", "tests.csv")]


@pytest.mark.parametrize("fn", UNREADABLE)
def test_tg_a_file_that_cannot_be_read_refuses_results(mk, fn):
    """Item 1: `kills.csv` or `tests.csv` not readable for a valid attempt (absent, or a folder) is refused ("cannot be read"), exit 2, nothing
    written, stdout empty."""
    w = mk()
    fn(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, "cannot be read")


def commit_bank(w: World, bank_json: bytes | None = None, mutants_csv: bytes | None = None) -> None:
    if bank_json is not None:
        (w.repo / "bank" / "bank.json").write_bytes(bank_json)
    if mutants_csv is not None:
        (w.repo / "bank" / "mutants.csv").write_bytes(mutants_csv)
    B.commit_all(w.repo, "a bank that score refuses")


def bank_without_an_id(w):
    obj = json.loads((w.repo / "bank" / "bank.json").read_text(encoding="utf-8"))
    obj["bank"] = obj["bank"][1:]
    commit_bank(w, B.dumps(obj))


def bank_with_another_count(w):
    obj = json.loads((w.repo / "bank" / "bank.json").read_text(encoding="utf-8"))
    obj["counts"]["overall"]["mutants"] += 1
    commit_bank(w, B.dumps(obj))


def bank_with_another_floor(w):
    obj = json.loads((w.repo / "bank" / "bank.json").read_text(encoding="utf-8"))
    obj["counts"]["rules"]["Nouns"]["floor"] += 1
    commit_bank(w, B.dumps(obj))


def bank_csv_without_a_rule(w):
    rows = csv_rows_of(w.repo / "bank" / "mutants.csv")
    rows = [dict(r, rule="Elsewhere") if r["id"] == "10:core/NumberReplacer:1" else r for r in rows]
    commit_bank(w, None, B.csv_bytes(B.MUTANTS_COLUMNS, rows))


def bank_csv_with_another_kept(w):
    rows = csv_rows_of(w.repo / "bank" / "mutants.csv")
    rows = [dict(r, kept="killed") if r["id"] == "10:core/NumberReplacer:1" else r for r in rows]
    commit_bank(w, None, B.csv_bytes(B.MUTANTS_COLUMNS, rows))


@pytest.mark.parametrize("fault", [bank_without_an_id, bank_with_another_count, bank_with_another_floor, bank_csv_without_a_rule,
                                   bank_csv_with_another_kept], ids=lambda f: f.__name__)
def test_tg_a_bank_that_score_refuses_refuses_results(mk, fault):
    """Item 1: HEAD's `bank/bank.json` and `bank/mutants.csv` are checked as `score._read_bank` checks them: a committed bank it refuses (an id
    missing from bank.json, an overall count or a rule's floor that differs, a rule bank.json lacks, a floor that mutants.csv and bank.json
    disagree on) is refused ("bank"), exit 2, nothing written."""
    w = mk()
    fault(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, "results"), before, "bank")


def test_tg_results_lists_the_two_files_per_valid_attempt_and_the_bank_with_their_sha256(qr):
    """Item 1: files read `score/<key>/kills.csv`, `score/<key>/tests.csv`, `S1/bank/bank.json`, `S1/bank/mutants.csv`, with the SHA-256 of the
    bytes read (the bank's of HEAD's objects); no file of the failed attempt k02x and none of an invalid row (15, 16)."""
    files = inputs_of(qr.folder())["files"]
    for r, *_ in T6.valid_rows():
        k = B.key_of(r)
        for name in ("kills.csv", "tests.csv"):
            assert files.get(f"score/{k}/{name}") == sha((qr.w.score / k / name).read_bytes()), (k, name)
    assert files.get("S1/bank/bank.json") == sha(B.git_show(qr.w.repo, "bank/bank.json"))
    assert files.get("S1/bank/mutants.csv") == sha(B.git_show(qr.w.repo, "bank/mutants.csv"))
    assert not [n for n in files if "k02x" in n or "/k15/" in n or "/k16/" in n]


@pytest.mark.parametrize("stage", ["instrument", "sensitivity"])
def test_tg_the_two_files_and_the_bank_are_read_by_results_only(mk, stage):
    """Item 1: "`results` reads also": `results` lists the two files of every valid attempt and the bank (checked first, so this test is red at the
    skeleton); `instrument` and `sensitivity` accept a world whose `kills.csv` and `tests.csv` are absent from every attempt and list neither them nor
    the bank."""
    first = mk("results-world")
    listed = inputs_of(accepted(first, run(first, "results")))["files"]
    assert any(n.endswith("/kills.csv") for n in listed) and "S1/bank/bank.json" in listed
    w = stage_world(mk, stage)
    for k in w.valid_keys:
        (w.score / k / "kills.csv").unlink()
        (w.score / k / "tests.csv").unlink()
    folder = accepted(w, run(w, stage))
    assert not [n for n in inputs_of(folder)["files"] if n.endswith(("kills.csv", "tests.csv")) or n.startswith("S1/bank")]


def test_tg_a_failed_attempts_files_are_never_read(mk):
    """Item 1: "per valid attempt": the failed attempt k02x holds garbage in `kills.csv` and `tests.csv` and `results` is accepted, listing nothing
    of it; the garbage is really there."""
    w = mk()
    for name in ("kills.csv", "tests.csv"):
        assert (w.score / "k02x" / name).read_bytes() == b"not json at all\n"
    folder = accepted(w, run(w, "results"))
    assert not [n for n in inputs_of(folder)["files"] if "k02x" in n]
    assert folder.joinpath("t5_runs.csv").is_file()


def test_tg_a_row_with_three_failed_attempts_reads_no_kills_csv(mk):
    """Item 1 and R2: row 8 has no valid attempt (no folder anywhere): `results` is accepted, its two files are not read and listed, and the
    profiles count it as an invalid row."""
    w = mk(invalid_row=8)
    folder = accepted(w, run(w, "results"))
    assert not [n for n in inputs_of(folder)["files"] if "k08" in n]
    rows = table(folder, "profiles.csv", T6.PROFILE_COLUMNS)
    assert rows and sum(int(r["invalid_row"]) for r in rows) > 0


def test_tg_a_refusal_leaves_nothing_in_the_results_root(mk):
    """I1 and R6: a refusal of the new reading (a missing `tests.csv`) leaves the results root empty."""
    w = mk()
    (w.score / "k03" / "tests.csv").unlink()
    out = run(w, "results")
    assert out.code == 2 and w.written() == []


# ====================================================================================================== item 2: the files written
def test_tg_results_writes_the_thirteen_files_beside_the_earlier_ones(qr):
    """Item 2: `results` writes also the thirteen files named, beside the thirty-one of cycles 2 and 5: forty-four in all, and nothing else."""
    folder = qr.folder()
    assert sorted(p.name for p in folder.iterdir()) == B.RESULTS_FILES
    assert set(B.QUALITY_FILES) <= {p.name for p in folder.iterdir()}
    assert qr.w.written(qr.a) == [folder.name]


FILE_LEVELS = {"t5_runs.csv": ("T5_grades", PRE, ""), "t5_rules.csv": ("T5_grades", PRE, ""), "t5_quality_per_kb.csv": ("T5", PRE, ""),
               "t5_validity.csv": ("T5_validity", DIAG, ""), "t5_coverage.csv": ("T5_validity", DIAG, ""),
               "t5_retained.csv": ("T5_retained_changed", POST, D21), "t5_retained_summary.csv": ("T5_retained_changed", POST, D21),
               "profiles.csv": ("mutant_profiles", POST, D20), "profiles_pairs.csv": ("mutant_profiles", POST, D20),
               "f4.csv": ("visible_bytes", PRE, "")}


@pytest.mark.parametrize("name", sorted(FILE_LEVELS))
def test_tg_each_table_carries_its_level_and_decision_date(src, name):
    """Items 3-8, 10, R7, M14: `level` and `decision_date` first; T5's runs and rules `T5_grades` (preregistered exploratory), quality per kB `T5`,
    validity and coverage `T5_validity` (instrument diagnostic), the retained tests `T5_retained_changed` (post-registration, 2026-12-21), the
    profiles `mutant_profiles` (post-registration, 2026-12-20), `f4.csv` `visible_bytes` (preregistered exploratory); the module functions ask
    `label` for that indicator, the command writes its level and date."""
    indicator, level, date = FILE_LEVELS[name]
    rows = src.rows(name)
    want = src.level(indicator, level, date)
    assert all((r["level"], r["decision_date"]) == want for r in rows), (name, want)


def test_tg_the_gq_rows_carry_the_level_of_their_kind(src):
    """Item 4, R7, M14: the rows `G` and `Q` are `T5` (preregistered exploratory); the crosses and `Q given G` are `gq_crosses` (post-registration,
    2026-12-14)."""
    rows = src.rows("t5_gq.csv")
    for r in rows:
        if r["analysis"] in ("G", "Q"):
            assert (r["level"], r["decision_date"]) == src.level("T5", PRE, ""), r["analysis"]
        else:
            assert (r["level"], r["decision_date"]) == src.level("gq_crosses", POST, D14), r["analysis"]
    assert {r["analysis"] for r in rows} == {"G", "Q", "G x Q", "G x lower grade", "G x zero kills above floor", "Q given G"}


def test_tg_the_module_returns_exactly_the_nine_tables_of_items_3_to_7_and_10():
    """Items 3-7 and 10: `quality.outputs` is {file name: rows} of `t5_runs.csv`, `t5_rules.csv`, `t5_gq.csv`, `t5_quality_per_kb.csv`,
    `t5_validity.csv`, `t5_coverage.csv`, `t5_retained.csv`, `t5_retained_summary.csv` and `f4.csv`, and the profiles of item 8 are `mutants.outputs`'."""
    out = quality.outputs(T6.quality_runs(T6.facts()), stub_label)
    assert set(out) == set(T6.QUALITY_TABLES)
    out = mutants.outputs(**T6.mutant_inputs(T6.facts()), label=stub_label)
    assert set(out) == {"profiles.csv", "profiles_pairs.csv"}


# ====================================================================================================== items 3-7 and 10: T5 and its companions
def test_tg_t5_runs_every_column_of_every_valid_run(src):
    """Item 3: `t5_runs.csv`, per valid run in schedule order, from `score.json`: grade and test quality (`score`), killed, floor, reference and
    mutants (`score.overall`), the uncapped normalised score, covered, breadth, depth, the normalised score without assertions, the discrepancies and
    the timeouts of each branch counted; grades A-F with no E, an F with no eligible test, floats as written."""
    rows = src.rows("t5_runs.csv")
    want = T6.run_rows(src.facts)
    same(rows, want, T6.RUN_COLUMNS, "t5_runs.csv")
    assert {r["grade"] for r in rows} == {"A", "B", "C", "D", "F"} and len(rows) == 22


def test_tg_t5_runs_hand_values_of_two_runs(src):
    """Item 3, by hand: run 3 (A: 11 mutants killed of 12, floor 4, reference 10: normalised 7/6 uncapped, 1.1666666666666667; the without-assertions
    branch 10 killed, 1.0, written `1` by `describe.text`; two primary discrepancies; one timeout without assertions) and run 9 (F: no eligible test,
    killed at the floor, scores 0 written `0`)."""
    rows = {r["row"]: r for r in src.rows("t5_runs.csv")}
    got = {c: rows["3"][c] for c in T6.RUN_COLUMNS[2:]}
    assert got == {"key": "k03", "row": "3", "block": "1", "condition": "A", "grade": "A", "test_quality": "yes", "killed": "11", "floor": "4",
                   "reference": "10", "mutants": "12", "normalised": "1.1666666666666667", "covered": "2", "breadth": "2",
                   "depth": "1.1666666666666667", "normalised_without_asserts": "1", "discrepancies": "2",
                   "discrepancies_without_asserts": "0", "timeouts": "0", "timeouts_without_asserts": "1"}
    got = {c: rows["9"][c] for c in T6.RUN_COLUMNS[2:]}
    assert got == {"key": "k09", "row": "9", "block": "3", "condition": "A", "grade": "F", "test_quality": "no", "killed": "4", "floor": "4",
                   "reference": "10", "mutants": "12", "normalised": "0", "covered": "0", "breadth": "2", "depth": "0",
                   "normalised_without_asserts": "0", "discrepancies": "2", "discrepancies_without_asserts": "0", "timeouts": "0",
                   "timeouts_without_asserts": "1"}


def test_tg_t5_rules_per_run_and_rule_sorted(src):
    """Item 3: `t5_rules.csv`, per valid run and rule of `score.rules` sorted (the score file lists Nouns, Adverbs, Contract; the table Adverbs,
    Contract, Nouns): killed, floor, reference, mutants, normalised, breadth, covered (the two booleans as yes and no), 66 rows."""
    rows = src.rows("t5_rules.csv")
    same(rows, T6.rule_rows(src.facts), T6.RULE_COLUMNS, "t5_rules.csv")
    assert len(rows) == 66 and [r["rule"] for r in rows[:3]] == ["Adverbs", "Contract", "Nouns"]


def test_tg_t5_rules_hand_values_of_one_run(src):
    """Item 3, by hand: run 3's three rules: Adverbs 3 killed of floor 1 reference 3, normalised 1 (breadth, covered); Contract 4 killed of 1 and 3,
    1.5 uncapped (no breadth, covered); Nouns 4 of 2 and 4, 1 (breadth, covered); each rule has four mutants."""
    rows = [r for r in src.rows("t5_rules.csv") if r["row"] == "3"]
    got = [(r["rule"], r["killed"], r["floor"], r["reference"], r["mutants"], r["normalised"], r["breadth"], r["covered"]) for r in rows]
    assert got == [("Adverbs", "3", "1", "3", "4", "1", "yes", "yes"), ("Contract", "4", "1", "3", "4", "1.5", "no", "yes"),
                   ("Nouns", "4", "2", "4", "4", "1", "yes", "yes")]
    assert all((r["key"], r["condition"]) == ("k03", "A") for r in rows)


def test_tg_a_normalised_score_that_score_could_not_give_stays_empty():
    """R8, item 3: a rule's `normalised` null in `score.json` (a zero denominator) is written empty, never `0`; the run's other cells are as written."""
    fs = T6.facts()
    fs[3]["score"]["score"]["rules"]["Contract"]["normalised"] = None
    out = quality.outputs(T6.quality_runs(fs), stub_label)
    assert set(out) == set(T6.QUALITY_TABLES)
    row = next(r for r in map(txt, out["t5_rules.csv"]) if r["row"] == "3" and r["rule"] == "Contract")
    assert row["normalised"] == "" and row["killed"] == "4"


GQ_LITERAL = {
    "A": [("G", None, None, "2", "3", "5", "0.6666666666666666", "governed_completion unknown (2)"),
          ("Q", None, None, "2", "4", "5", "0.5", "test_quality unknown (1)"),
          ("G x Q", "yes", "yes", "1", "3", "5", "", "governed_completion unknown (2); test_quality unknown (1)"),
          ("G x Q", "yes", "no", "1", "3", "5", "", "governed_completion unknown (2); test_quality unknown (1)"),
          ("G x Q", "no", "yes", "0", "3", "5", "", "governed_completion unknown (2); test_quality unknown (1)"),
          ("G x Q", "no", "no", "1", "3", "5", "", "governed_completion unknown (2); test_quality unknown (1)"),
          ("G x lower grade", "yes", "yes", "1", "3", "5", "", "governed_completion unknown (2)"),
          ("G x lower grade", "yes", "no", "1", "3", "5", "", "governed_completion unknown (2)"),
          ("G x lower grade", "no", "yes", "1", "3", "5", "", "governed_completion unknown (2)"),
          ("G x lower grade", "no", "no", "0", "3", "5", "", "governed_completion unknown (2)"),
          ("G x zero kills above floor", "yes", "yes", "0", "3", "5", "", "governed_completion unknown (2)"),
          ("G x zero kills above floor", "yes", "no", "2", "3", "5", "", "governed_completion unknown (2)"),
          ("G x zero kills above floor", "no", "yes", "1", "3", "5", "", "governed_completion unknown (2)"),
          ("G x zero kills above floor", "no", "no", "0", "3", "5", "", "governed_completion unknown (2)"),
          ("Q given G", None, None, "1", "2", "2", "0.5", "")],
    "B-md": [("G", None, None, "0", "0", "6", "not applicable", "governed_completion unknown (6)"),
             ("Q", None, None, "2", "5", "6", "0.4", "test_quality unknown (1)"),
             *[("G x Q", g, v, "0", "0", "6", "", "governed_completion unknown (6); test_quality unknown (1)") for g in ("yes", "no") for v in ("yes", "no")],
             *[("G x lower grade", g, v, "0", "0", "6", "", "governed_completion unknown (6)") for g in ("yes", "no") for v in ("yes", "no")],
             *[("G x zero kills above floor", g, v, "0", "0", "6", "", "governed_completion unknown (6)") for g in ("yes", "no") for v in ("yes", "no")],
             ("Q given G", None, None, "0", "0", "0", "not applicable", "")],
    "C": [("G", None, None, "3", "5", "5", "0.6", ""),
          ("Q", None, None, "0", "0", "5", "not applicable", "test_quality unknown (5)"),
          *[("G x Q", g, v, "0", "0", "5", "", "test_quality unknown (5)") for g in ("yes", "no") for v in ("yes", "no")],
          ("G x lower grade", "yes", "yes", "1", "5", "5", "", ""), ("G x lower grade", "yes", "no", "2", "5", "5", "", ""),
          ("G x lower grade", "no", "yes", "2", "5", "5", "", ""), ("G x lower grade", "no", "no", "0", "5", "5", "", ""),
          ("G x zero kills above floor", "yes", "yes", "1", "5", "5", "", ""), ("G x zero kills above floor", "yes", "no", "2", "5", "5", "", ""),
          ("G x zero kills above floor", "no", "yes", "1", "5", "5", "", ""), ("G x zero kills above floor", "no", "no", "1", "5", "5", "", ""),
          ("Q given G", None, None, "0", "0", "3", "not applicable", "test_quality unknown (3)")],
    "B-hook": [("G", None, None, "3", "6", "6", "0.5", ""), ("Q", None, None, "3", "6", "6", "0.5", ""),
               ("G x Q", "yes", "yes", "2", "6", "6", "", ""), ("G x Q", "yes", "no", "1", "6", "6", "", ""),
               ("G x Q", "no", "yes", "1", "6", "6", "", ""), ("G x Q", "no", "no", "2", "6", "6", "", ""),
               ("G x lower grade", "yes", "yes", "1", "6", "6", "", ""), ("G x lower grade", "yes", "no", "2", "6", "6", "", ""),
               ("G x lower grade", "no", "yes", "2", "6", "6", "", ""), ("G x lower grade", "no", "no", "1", "6", "6", "", ""),
               ("G x zero kills above floor", "yes", "yes", "1", "6", "6", "", ""), ("G x zero kills above floor", "yes", "no", "2", "6", "6", "", ""),
               ("G x zero kills above floor", "no", "yes", "1", "6", "6", "", ""), ("G x zero kills above floor", "no", "no", "2", "6", "6", "", ""),
               ("Q given G", None, None, "2", "3", "3", "0.6666666666666666", "")]}


def test_tg_gq_by_hand_for_each_condition(src):
    """Item 4, by hand (the A, B-hook, B-md and C worlds of the facts): A has two runs with `governed_completion` unknown (one of them with
    `test_quality` unknown too, counted under each reason); B-hook is all known; B-md has no known G (empty denominators `not applicable`, N of `Q given
    G` zero); C has no known Q (`not applicable`, `Q given G` with N 3 and n 0). The rows of a condition: `G`, `Q`, four of each cross in the order
    yes/yes, yes/no, no/yes, no/no, `Q given G`; conditions in the frozen order. `g` and `value` of the single-variable rows and of `Q given G` are
    not asserted (the record leaves them open)."""
    rows = src.rows("t5_gq.csv")
    assert [r["condition"] for r in rows] == [c for c in CONDS for _ in range(15)]
    for cond, literal in GQ_LITERAL.items():
        mine = [r for r in rows if r["condition"] == cond]
        assert len(mine) == len(literal) == 15, cond
        for r, (analysis, g, value, count, n, big_n, rate, excluded) in zip(mine, literal):
            assert (r["analysis"], r["count"], r["n"], r["N"], r["rate"], r["excluded"]) == (analysis, count, n, big_n, rate, excluded), (cond, analysis, g, value, r)
            if g is not None:
                assert (r["g"], r["value"]) == (g, value), (cond, analysis, g, value)


def test_tg_gq_every_row_against_the_facts(src):
    """Item 4: the sixty rows of `t5_gq.csv` against the record's words applied to the facts (the reference of the builders), in order."""
    rows = src.rows("t5_gq.csv")
    want = T6.gq_rows(src.facts)
    assert len(want) == 60
    same(rows, want, T6.GQ_COLUMNS, "t5_gq.csv")


def test_tg_gq_uses_measures_csv_for_g_and_q_and_the_scores_grade_for_the_crosses(src):
    """Item 4: G is `measures.csv`'s `governed_completion` and Q its `test_quality`, not `score.json`'s: run 21 has Q unknown in measures.csv while
    its score says `no` (grade D): it counts under `test_quality unknown (1)` and in no cross with Q (A's `G x Q` has n 3, not 4); and run 5 (C, G
    `no`, grade D) is a lower grade in `G x lower grade` (no/yes) although C's Q is unknown for every run."""
    rows = src.rows("t5_gq.csv")
    a = {(r["analysis"], r["g"], r["value"]): r for r in rows if r["condition"] == "A"}
    assert a[("G x Q", "no", "no")]["count"] == "1" and a[("G x Q", "yes", "no")]["count"] == "1" and a[("G x Q", "yes", "yes")]["n"] == "3"
    assert [r["excluded"] for r in rows if r["condition"] == "A" and r["analysis"] == "Q"] == ["test_quality unknown (1)"]
    c = {(r["analysis"], r["g"], r["value"]): r for r in rows if r["condition"] == "C"}
    assert c[("G x lower grade", "no", "yes")]["count"] == "2" and c[("G x Q", "no", "yes")]["count"] == "0"


def test_tg_gq_with_a_condition_of_one_unknown_run_is_not_applicable():
    """Item 4, empty denominators: a condition whose every run has both G and Q unknown gives `not applicable` for `G` and `Q`, `Q given G` with
    N 0, and zero counts in each cross whose n is 0 (the unit function, one condition)."""
    fs = T6.facts()
    for r, f in fs.items():
        if T6.cond_of(r) == "A":
            f["mover"] = {"governed_completion": "unknown", "test_quality": "unknown"}
    out = quality.outputs(T6.quality_runs(fs), stub_label)
    assert set(out) == set(T6.QUALITY_TABLES)
    rows = [txt(r) for r in out["t5_gq.csv"] if r["condition"] == "A"]
    one = {r["analysis"]: r for r in rows if r["analysis"] in ("G", "Q", "Q given G")}
    assert one["G"]["rate"] == "not applicable" and one["G"]["n"] == "0" and one["G"]["N"] == "5"
    assert one["Q"]["rate"] == "not applicable"
    assert one["Q given G"]["N"] == "0" and one["Q given G"]["rate"] == "not applicable"
    cross = {(r["analysis"], r["g"], r["value"]): r for r in rows if r["analysis"] == "G x Q"}
    assert cross[("G x Q", "yes", "yes")]["excluded"] == "governed_completion unknown (5); test_quality unknown (5)"
    assert cross[("G x Q", "yes", "yes")]["n"] == "0" and cross[("G x Q", "no", "no")]["count"] == "0"


QPK_LITERAL = {"A": ("3", "2", "1.5", "0.5", "2", "undefined: no test-code bytes (1); undefined: score not known (1)"),
               "B-hook": ("3", "3", "1", "0.25", "3",
                          "unavailable: extract.json had no score (1); undefined: no test-code bytes (1); undefined: test-code bytes unavailable (1)"),
               "B-md": ("4", "2", "1.25", "0.5", "2.5", "undefined: no test-code bytes (2)"),
               "C": ("5", "0", "1", "0.125", "4", "")}


def test_tg_quality_per_kb_median_and_range_by_condition(src):
    """Item 5: `t5_quality_per_kb.csv`, per condition: n and missing, the median and the range of the known values (no quartiles), and the others as
    `<availability>: <cause> (<k>)` sorted as strings (`unavailable` before `undefined`) and joined by `; `; by hand for the four conditions (an
    even count gives 1.25, a whole float is written as digits, the same cause twice is `(2)`)."""
    rows = src.rows("t5_quality_per_kb.csv")
    assert [r["condition"] for r in rows] == list(CONDS)
    for r in rows:
        assert (r["n"], r["missing"], r["median"], r["min"], r["max"], r["not_available"]) == QPK_LITERAL[r["condition"]], r["condition"]
    assert "q1" not in rows[0] and "q3" not in rows[0]
    same(rows, T6.qpk_rows(src.facts), T6.QPK_COLUMNS, "t5_quality_per_kb.csv")


def test_tg_quality_per_kb_of_a_condition_with_no_known_value_is_unavailable():
    """Item 5, R8: a condition whose every `quality_per_kb` is undefined has n 0, its median, min and max `unavailable` (never 0) and every cause
    counted."""
    fs = T6.facts()
    for r, f in fs.items():
        if T6.cond_of(r) == "C":
            f["ex"]["quality_per_kb"] = m_undefined("no test-code bytes")
    out = quality.outputs(T6.quality_runs(fs), stub_label)
    assert set(out) == set(T6.QUALITY_TABLES)
    row = next(r for r in map(txt, out["t5_quality_per_kb.csv"]) if r["condition"] == "C")
    assert (row["n"], row["missing"], row["median"], row["min"], row["max"], row["not_available"]) == (
        "0", "5", "unavailable", "unavailable", "unavailable", "undefined: no test-code bytes (5)")


def m_undefined(cause: str) -> dict:
    return B.m(None, "undefined", cause)


def test_tg_t5_validity_every_column_of_every_valid_run(src):
    """Item 6: `t5_validity.csv`, per valid run: the eight `tests` counts, the assertion counts, unresolved, the collection errors' paths sorted and
    joined by spaces, the diagnostic tests listed, and from `tests.csv`'s new tests only: the exclusions by reason with counts, the xpassed and xfailed
    tests, the original outcomes (an empty outcome as `not run`). The retained tests of `tests.csv` (reason xpassed, outcome failed) never count."""
    rows = src.rows("t5_validity.csv")
    same(rows, T6.validity_rows(src.facts), T6.VALIDITY_COLUMNS, "t5_validity.csv")
    assert len(rows) == 22


def test_tg_t5_validity_hand_values(src):
    """Item 6, by hand: run 3 (pattern 0: two failed, one xfailed, one xpassed among six new tests; two retained that must not count; no collection
    error), run 5 (pattern 2: two tests with no outcome, no exclusion; two collection errors written `tests/test_a.py tests/test_z.py`) and run 7
    (pattern 1: unstable and timeout, five passed and one timeout)."""
    rows = {r["row"]: r for r in src.rows("t5_validity.csv")}
    r3 = rows["3"]
    assert (r3["new"], r3["collected"], r3["not_collected"], r3["counted"], r3["eligible"], r3["retained"], r3["retained_changed"], r3["displaced"]) == (
        "6", "5", "1", "4", "3", "4", "0", "1")
    assert (r3["asserts_total"], r3["asserts_found"], r3["asserts_eligible"], r3["unresolved"], r3["collection_errors"], r3["diagnostic_listed"]) == (
        "23", "13", "3", "0", "", "1")
    assert (r3["exclusions"], r3["xpassed"], r3["xfailed"], r3["original_outcomes"]) == (
        "failed (2); xfailed (1); xpassed (1)", "1", "1", "failed (2); passed (2); xfailed (1); xpassed (1)")
    r5 = rows["5"]
    assert (r5["collection_errors"], r5["exclusions"], r5["xpassed"], r5["xfailed"], r5["original_outcomes"]) == (
        "tests/test_a.py tests/test_z.py", "", "0", "0", "not run (2); passed (4)")
    assert (r5["retained"], r5["retained_changed"]) == ("", "")
    r7 = rows["7"]
    assert (r7["exclusions"], r7["xpassed"], r7["xfailed"], r7["original_outcomes"], r7["unresolved"]) == (
        "timeout (1); unstable (1)", "0", "0", "passed (5); timeout (1)", "1")


def test_tg_t5_coverage_overall_then_each_rule_sorted(src):
    """Item 6: `t5_coverage.csv`, per valid run and scope (`overall`, then each rule sorted): availability, branches, covered, cause; a run whose
    coverage is unavailable (run 11) or not applicable (the four runs with no eligible test) gives one `overall` row with its availability and
    cause and no counts. 18 runs x 4 scopes + 5 single rows."""
    rows = src.rows("t5_coverage.csv")
    same(rows, T6.coverage_rows(src.facts), T6.COVERAGE_COLUMNS, "t5_coverage.csv")
    assert len(rows) == 17 * 4 + 5
    one = {r["row"]: r for r in rows if r["row"] in ("11", "9")}
    assert (one["11"]["scope"], one["11"]["availability"], one["11"]["branches"], one["11"]["covered"], one["11"]["cause"]) == (
        "overall", "unavailable", "", "", "coverage.py: no data")
    assert (one["9"]["scope"], one["9"]["availability"], one["9"]["branches"], one["9"]["cause"]) == ("overall", "not applicable", "", "no eligible test")
    r3 = [(r["scope"], r["availability"], r["branches"], r["covered"], r["cause"]) for r in rows if r["row"] == "3"]
    assert r3 == [("overall", "available", "43", "33", ""), ("Adverbs", "available", "12", "9", ""), ("Contract", "available", "9", "6", ""),
                  ("Nouns", "available", "20", "16", "")]


def test_tg_retained_tests_per_run_with_the_missing_ones(src):
    """Item 7, R15, reporting: `t5_retained.csv`, per valid run: `retained` and `retained_changed` (each an integer or the run is `missing`),
    `availability`. Row 8 lacks `retained_changed`, rows 2, 7, 4, 5, 10, 17, 23 lack one or both: `missing`; a zero is a zero (rows 3, 6, 9, 11, 20)."""
    rows = src.rows("t5_retained.csv")
    same(rows, T6.retained_rows(src.facts), T6.RETAINED_COLUMNS, "t5_retained.csv")
    by = {r["row"]: r for r in rows}
    assert (by["3"]["retained"], by["3"]["retained_changed"], by["3"]["availability"]) == ("4", "0", "available")
    assert (by["14"]["retained"], by["14"]["retained_changed"], by["14"]["availability"]) == ("6", "3", "available")
    assert (by["8"]["retained_changed"], by["8"]["availability"]) == ("", "missing")
    assert (by["2"]["retained"], by["2"]["retained_changed"], by["2"]["availability"]) == ("", "", "missing")
    assert sorted(r["row"] for r in rows if r["availability"] == "missing") == sorted(["8", "2", "7", "4", "5", "10", "17", "23"])


def test_tg_retained_summary_sums_over_the_available_runs_and_counts_the_missing(src):
    """Item 7, reporting: `t5_retained_summary.csv`, per condition: runs, available, missing and the sum of `retained_changed` over the available
    runs: A 0 (a sum of zeros is `0`), B-hook 2+0+3+1+4 = 10 over five, B-md 1+2+0+6 = 9 over four, C `unavailable` with no run available (never
    0)."""
    rows = src.rows("t5_retained_summary.csv")
    assert [(r["condition"], r["runs"], r["available"], r["missing"], r["retained_changed"]) for r in rows] == [
        ("A", "5", "5", "0", "0"), ("B-hook", "6", "5", "1", "10"), ("B-md", "6", "4", "2", "9"), ("C", "5", "0", "5", "unavailable")]


def test_tg_retained_tests_are_counted_by_test_id_within_runs_without_a_cross():
    """Item 7: the summary has no cross with task completion, no deduplication across runs, no percentage: its columns are the record's five."""
    out = quality.outputs(T6.quality_runs(T6.facts()), stub_label)
    assert set(out) == set(T6.QUALITY_TABLES)
    assert all(set(r) >= set(T6.RETAINED_SUMMARY_COLUMNS) for r in out["t5_retained_summary.csv"])
    assert not any("percent" in k or "task" in k for r in out["t5_retained_summary.csv"] for k in r)


def test_tg_f4_csv_per_valid_run(src):
    """Item 10: `f4.csv`, per valid run: `visible_text_bytes` (extract's value when known, else empty), `availability` and `cause` as extract wrote
    them, `grade` (`score.grade`); the unavailable run 21 and the unknown run 23 have an empty value and their cause."""
    rows = src.rows("f4.csv")
    same(rows, T6.f4_rows(src.facts), T6.F4_COLUMNS, "f4.csv")
    by = {r["row"]: r for r in rows}
    assert (by["21"]["visible_text_bytes"], by["21"]["availability"], by["21"]["cause"], by["21"]["grade"]) == (
        "", "unavailable", "visible.csv cannot be read", "D")
    assert (by["23"]["visible_text_bytes"], by["23"]["availability"], by["23"]["cause"], by["23"]["grade"]) == ("", "unknown", "classification unknown", "F")
    assert (by["11"]["visible_text_bytes"], by["11"]["availability"], by["11"]["cause"], by["11"]["grade"]) == ("300", "available", "", "A")
    assert by["9"]["visible_text_bytes"] == "0"


def test_tg_every_t5_table_is_in_the_runs_order_and_the_conditions_order(src):
    """Items 2-7: runs in schedule order and conditions in the frozen `CONDITIONS` order in every table of T5."""
    order = [B.key_of(r) for r, *_ in T6.valid_rows()]
    for name in ("t5_runs.csv", "t5_validity.csv", "t5_retained.csv", "f4.csv"):
        assert [r["key"] for r in src.rows(name)] == order, name
    for name in ("t5_quality_per_kb.csv", "t5_retained_summary.csv"):
        assert [r["condition"] for r in src.rows(name)] == list(CONDS), name
    keys = []
    for r in src.rows("t5_rules.csv"):
        if r["key"] not in keys:
            keys.append(r["key"])
    assert keys == order


# ====================================================================================================== item 8: the profiles
def test_tg_profiles_every_row_against_the_facts(src):
    """Item 8, R16, M12: `profiles.csv`: the eight mutants outside the floor (the four floor mutants of the bank never appear), rules sorted
    (Adverbs, Contract, Nouns) and the bank's string order within each rule ("70:" before "7:", "10:" before "9:"), each over the four conditions in
    the frozen order: scheduled, killed, survived, evaluable, rate, timeout, no_eligible_tests, unknown, invalid_row, from `kills.csv`'s `first`
    alone (`repeat` and `af_first` of the files are the opposite and a timeout)."""
    rows = src.rows("profiles.csv")
    assert len(rows) == 32
    assert [r["mutant"] for r in rows[::4]] == T6.PROFILE_ORDER
    assert [r["rule"] for r in rows[::4]] == ["Adverbs"] * 3 + ["Contract"] * 3 + ["Nouns"] * 2
    assert [r["condition"] for r in rows] == list(CONDS) * 8
    same(rows, T6.profile_rows(src.facts), T6.PROFILE_COLUMNS, "profiles.csv")


def test_tg_profiles_hand_values_of_chosen_mutants(src):
    """Item 8, by hand (the kills strings of the facts): 12:core/NumberReplacer:2 in C is K 3, S 1, N 4, rate 0.75, one row with no eligible test (23),
    one invalid (15); in B-hook K 3, S 2, N 5, rate 0.6, one row with no eligible test (8). 7:core/NumberReplacer:4 in C has one timeout (5) and a rate of
    2/3. 7:core/NumberReplacer:5 in C has one unknown (row 4, an empty `first` with eligible tests) and a rate of 1 written `1`.
    30:core/AddNot:0 in B-md has five timeouts and one row with no eligible test: N 0, rate `unavailable`; in A it is killed in rows 6, 19 and 21,
    survived in row 3, with row 9 without eligible tests and row 16 invalid: 3 of 4, 0.75."""
    rows = {(r["mutant"], r["condition"]): r for r in src.rows("profiles.csv")}

    def cells(mutant, cond):
        r = rows[(mutant, cond)]
        return tuple(r[c] for c in ("scheduled", "killed", "survived", "evaluable", "rate", "timeout", "no_eligible_tests", "unknown", "invalid_row"))
    assert cells("12:core/NumberReplacer:2", "C") == ("6", "3", "1", "4", "0.75", "0", "1", "0", "1")
    assert cells("12:core/NumberReplacer:2", "B-hook") == ("6", "3", "2", "5", "0.6", "0", "1", "0", "0")
    assert cells("7:core/NumberReplacer:4", "C") == ("6", "2", "1", "3", "0.6666666666666666", "1", "1", "0", "1")
    assert cells("7:core/NumberReplacer:5", "C") == ("6", "3", "0", "3", "1", "0", "1", "1", "1")
    assert cells("30:core/AddNot:0", "B-md") == ("6", "0", "0", "0", "unavailable", "5", "1", "0", "0")
    assert cells("30:core/AddNot:0", "A") == ("6", "3", "1", "4", "0.75", "0", "1", "0", "1")


def test_tg_profiles_categories_sum_to_the_scheduled_rows(src):
    """Item 8, M12: the six categories (killed, survived, timeout, no eligible tests, unknown, invalid row) sum to `scheduled` in every row, and
    `evaluable` is killed plus survived."""
    rows = src.rows("profiles.csv")
    assert len(rows) == 32
    for r in rows:
        parts = [int(r[c]) for c in ("killed", "survived", "timeout", "no_eligible_tests", "unknown", "invalid_row")]
        assert sum(parts) == int(r["scheduled"]) == 6, r
        assert int(r["evaluable"]) == int(r["killed"]) + int(r["survived"])


def test_tg_profiles_invalid_rows_and_unknown_are_kept_apart(src):
    """Item 8: rows 15 (C) and 16 (A) are invalid rows (`measures.csv` `valid` not `yes`): every mutant has one `invalid_row` in A and one in C and
    none in B-hook and B-md; an empty `first` with eligible tests is `unknown` (rows 4, 11, 17: three in all), never absence."""
    rows = src.rows("profiles.csv")
    for r in rows:
        assert r["invalid_row"] == ("1" if r["condition"] in ("A", "C") else "0"), r
    assert sum(int(r["unknown"]) for r in rows) == 3
    assert {(r["mutant"], r["condition"]) for r in rows if r["unknown"] == "1"} == {
        ("7:core/NumberReplacer:5", "C"), ("10:core/NumberReplacer:1", "B-hook"), ("70:core/NumberReplacer:0", "C")}


def test_tg_profiles_pairs_every_row_against_the_facts(src):
    """Item 8, R16: `profiles_pairs.csv`, per mutant in the profiles' order: C against B-hook over the blocks evaluable (killed or survived) on both
    sides: both, c_only, b_hook_only, neither, their sum as `pairs`, the excluded blocks and the reasons by side in M12's order."""
    rows = src.rows("profiles_pairs.csv")
    assert len(rows) == 8 and [r["mutant"] for r in rows] == T6.PROFILE_ORDER
    same(rows, T6.pair_rows(src.facts), T6.PAIR_COLUMNS, "profiles_pairs.csv")
    for r in rows:
        assert int(r["pairs"]) == sum(int(r[c]) for c in ("both", "c_only", "b_hook_only", "neither"))
        assert int(r["pairs"]) + int(r["excluded_blocks"]) == 6


def test_tg_profiles_pairs_hand_values(src):
    """Item 8, by hand: 12:core/NumberReplacer:2: blocks 1, 3, 5 both killed, block 2 (B-hook has no eligible test), 4 (C invalid) and 6 (C has no
    eligible test) excluded: `C no eligible tests (1); C invalid row (1); B-hook no eligible tests (1)` (M12's order within a side, C before B-hook).
    7:core/NumberReplacer:4: two both, one neither (block 5), and block 2 non-evaluable on both sides (C timeout, B-hook no eligible tests) counted
    under each side: `C timeout (1); C no eligible tests (1); C invalid row (1); B-hook no eligible tests (1)`."""
    rows = {r["mutant"]: r for r in src.rows("profiles_pairs.csv")}
    a = rows["12:core/NumberReplacer:2"]
    assert (a["rule"], a["both"], a["c_only"], a["b_hook_only"], a["neither"], a["pairs"], a["excluded_blocks"], a["excluded"]) == (
        "Adverbs", "3", "0", "0", "0", "3", "3", "C no eligible tests (1); C invalid row (1); B-hook no eligible tests (1)")
    b = rows["7:core/NumberReplacer:4"]
    assert (b["rule"], b["both"], b["c_only"], b["b_hook_only"], b["neither"], b["pairs"], b["excluded_blocks"], b["excluded"]) == (
        "Contract", "2", "0", "0", "1", "3", "3", "C timeout (1); C no eligible tests (1); C invalid row (1); B-hook no eligible tests (1)")


def mini_inputs() -> dict:
    """A one-block world of four rows (A 1, B-hook 2, B-md 3, C 4), the third invalid, over a bank of three mutants, one in the floor: a (rule R),
    b (R), c (S, floor)."""
    ids = ["a:x:0", "b:x:0", "c:x:0"]
    bank = {"ids": ids, "rule": {"a:x:0": "R", "b:x:0": "R", "c:x:0": "S"}, "floor": {"a:x:0": False, "b:x:0": False, "c:x:0": True}}

    def kills(a, b):
        return [{"mutant": "a:x:0", "rule": "R", "floor": "no", "first": a, "repeat": "", "af_first": "", "af_repeat": ""},
                {"mutant": "b:x:0", "rule": "R", "floor": "no", "first": b, "repeat": "", "af_first": "", "af_repeat": ""},
                {"mutant": "c:x:0", "rule": "S", "floor": "yes", "first": "survived", "repeat": "", "af_first": "", "af_repeat": ""}]

    def score(row, cond, eligible):
        return {"key": f"k{row:02d}", "row": str(row), "block": "1", "condition": cond, "status": "scored", "tests": {"eligible": eligible}}
    schedule = [{"row": str(r), "block": "1", "position": str(r), "condition": c} for r, c in ((1, "A"), (2, "B-hook"), (3, "B-md"), (4, "C"))]
    measures = [{"row": "1", "block": "1", "condition": "A", "valid": "yes"}, {"row": "2", "block": "1", "condition": "B-hook", "valid": "yes"},
                {"row": "3", "block": "1", "condition": "B-md", "valid": "no"}, {"row": "4", "block": "1", "condition": "C", "valid": "yes"}]
    return dict(schedule=schedule, measures=measures, bank=bank,
                kills={"k01": kills("", ""), "k02": kills("killed", ""), "k04": kills("timeout", "survived")},
                scores={"k01": score(1, "A", 0), "k02": score(2, "B-hook", 2), "k04": score(4, "C", 1)})


def test_tg_profiles_each_category_on_a_four_row_world():
    """Item 8, M12, by hand: an empty `first` is `no eligible tests` only when `score.json`'s `tests.eligible` is 0 (row 1) and `unknown` otherwise
    (row 2's mutant b; row 4 has eligible tests); a killed, a survived and a timeout row; a row whose `measures.csv` `valid` is `no` is `invalid row`
    and has neither kills nor score; the floor mutant c and its rule S never appear; `scheduled` is 1 per condition; rate 1 (written `1`), 0 (`0`),
    `unavailable` at N 0. Pairs: a: C timeout against B-hook killed excludes the block (`C timeout (1)`); b: C survived against B-hook unknown excludes
    it (`B-hook unknown (1)`)."""
    out = mutants.outputs(**mini_inputs(), label=stub_label)
    assert set(out) == {"profiles.csv", "profiles_pairs.csv"}
    rows = [txt(r) for r in out["profiles.csv"]]
    got = [(r["rule"], r["mutant"], r["condition"], r["scheduled"], r["killed"], r["survived"], r["evaluable"], r["rate"], r["timeout"],
            r["no_eligible_tests"], r["unknown"], r["invalid_row"]) for r in rows]
    assert got == [("R", "a:x:0", "A", "1", "0", "0", "0", "unavailable", "0", "1", "0", "0"),
                   ("R", "a:x:0", "B-hook", "1", "1", "0", "1", "1", "0", "0", "0", "0"),
                   ("R", "a:x:0", "B-md", "1", "0", "0", "0", "unavailable", "0", "0", "0", "1"),
                   ("R", "a:x:0", "C", "1", "0", "0", "0", "unavailable", "1", "0", "0", "0"),
                   ("R", "b:x:0", "A", "1", "0", "0", "0", "unavailable", "0", "1", "0", "0"),
                   ("R", "b:x:0", "B-hook", "1", "0", "0", "0", "unavailable", "0", "0", "1", "0"),
                   ("R", "b:x:0", "B-md", "1", "0", "0", "0", "unavailable", "0", "0", "0", "1"),
                   ("R", "b:x:0", "C", "1", "0", "1", "1", "0", "0", "0", "0", "0")]
    assert all((r["level"], r["decision_date"]) == ("level of mutant_profiles", "date of mutant_profiles") for r in rows)
    pairs = [txt(r) for r in out["profiles_pairs.csv"]]
    got = [(r["rule"], r["mutant"], r["both"], r["c_only"], r["b_hook_only"], r["neither"], r["pairs"], r["excluded_blocks"], r["excluded"]) for r in pairs]
    assert got == [("R", "a:x:0", "0", "0", "0", "0", "0", "1", "C timeout (1)"), ("R", "b:x:0", "0", "0", "0", "0", "0", "1", "B-hook unknown (1)")]


def test_tg_profiles_use_first_alone_and_the_valid_attempt_of_each_scheduled_row():
    """Item 8, reporting: only `first` is read (never `repeat` or the assertion-free verdicts), and a row's category comes from its valid attempt
    (the key whose score names the row): the same world with `repeat`, `af_first` and `af_repeat` all set to `killed` gives the same tables."""
    base = mutants.outputs(**mini_inputs(), label=stub_label)
    assert set(base) == {"profiles.csv", "profiles_pairs.csv"} and base["profiles.csv"]
    other = mini_inputs()
    for rows in other["kills"].values():
        for r in rows:
            r.update(repeat="killed", af_first="killed", af_repeat="killed")
    again = mutants.outputs(**other, label=stub_label)
    assert [txt(r) for r in again["profiles.csv"]] == [txt(r) for r in base["profiles.csv"]]
    assert [txt(r) for r in again["profiles_pairs.csv"]] == [txt(r) for r in base["profiles_pairs.csv"]]


def big_bank() -> dict:
    """188 mutants in six rules, 34 of them in the floor: the frozen bank's shape."""
    ids = [f"{100 + i}:core/Op:{i}" for i in range(188)]
    floor = {i: n % 5 == 0 and n < 170 for n, i in enumerate(ids)}                      # 34 of the first 170
    assert sum(floor.values()) == 34
    return {"ids": sorted(ids), "rule": {i: f"Rule {n % 6}" for n, i in enumerate(ids)}, "floor": floor}


def test_tg_profiles_hold_the_154_ids_outside_the_floor_of_a_188_bank():
    """Acceptance 5, R16: over a bank of 188 mutants with 34 in the floor, `profiles.csv` has 154 mutants x four conditions, none of the floor, each
    once, grouped by rule sorted and by id inside a rule; `profiles_pairs.csv` has 154 rows."""
    bank = big_bank()
    schedule = [{"row": str(r), "block": "1", "position": str(r), "condition": c} for r, c in ((1, "A"), (2, "B-hook"), (3, "B-md"), (4, "C"))]
    measures = [{"row": str(r), "block": "1", "condition": c, "valid": "yes"} for r, c in ((1, "A"), (2, "B-hook"), (3, "B-md"), (4, "C"))]
    kills = {f"k{r:02d}": [{"mutant": i, "rule": bank["rule"][i], "floor": "yes" if bank["floor"][i] else "no", "first": "killed", "repeat": "killed",
                            "af_first": "", "af_repeat": ""} for i in bank["ids"]] for r in (1, 2, 3, 4)}
    scores = {f"k{r:02d}": {"key": f"k{r:02d}", "row": str(r), "block": "1", "condition": c, "status": "scored", "tests": {"eligible": 3}}
              for r, c in ((1, "A"), (2, "B-hook"), (3, "B-md"), (4, "C"))}
    out = mutants.outputs(schedule, measures, kills, scores, bank, stub_label)
    assert set(out) == {"profiles.csv", "profiles_pairs.csv"}
    rows = [txt(r) for r in out["profiles.csv"]]
    outside = sorted((i for i in bank["ids"] if not bank["floor"][i]), key=lambda i: (bank["rule"][i], i))
    assert len(outside) == 154 and len(rows) == 154 * 4
    assert [r["mutant"] for r in rows[::4]] == outside
    assert all(r["killed"] == "1" and r["rate"] == "1" and r["scheduled"] == "1" for r in rows)
    pairs = [txt(r) for r in out["profiles_pairs.csv"]]
    assert [r["mutant"] for r in pairs] == outside and all(r["both"] == "1" and r["pairs"] == "1" and r["excluded"] == "" for r in pairs)


# ====================================================================================================== items 9 and 10: the figures
def parse(text: str):
    assert isinstance(text, str) and text.strip(), "the function returned no document"
    return T.ET.fromstring(text.encode("utf-8"))


def heatmap_root(src: Src):
    if src.mode == "e2e":
        return T.parse_svg(src.ran.folder() / "heatmap.svg")
    return parse(svg.heatmap_svg([{"level": "x", "decision_date": "", **r} for r in T6.profile_rows(src.facts)]))


def check_heatmap(root, profiles: list[dict]) -> None:
    expect = T6.heatmap_expect(profiles)
    rules = T.cls(root, "g", "rule")
    assert [g.get("data-rule") for g in rules] == [r for r, _ in expect]
    for g, (rule, mutants_) in zip(rules, expect):
        groups = T.cls(g, "g", "mutant")
        assert [x.get("data-mutant") for x in groups] == [i for i, _ in mutants_], rule
        for mg, (ident, cells) in zip(groups, mutants_):
            rects = [e for e in T.walk(mg, "rect") if (e.get("class") or "").split()[:1] == ["cell"]]
            assert [e.get("data-condition") for e in rects] == [c for c, *_ in cells], ident
            assert [t.text for t in T.cls(mg, "text", "n")] == [str(n) for _, _, n, _ in cells], ident
            for e, (cond, k, n, step) in zip(rects, cells):
                if n == 0:
                    assert e.get("class") == "cell missing" and e.get("fill") == "#ffffff" and e.get("data-step") is None, (ident, cond)
                else:
                    assert e.get("class") == "cell" and e.get("data-k") == str(k) and e.get("data-n") == str(n), (ident, cond)
                    assert e.get("data-step") == str(step) and e.get("fill") == T6.BLUES[step], (ident, cond, e.attrib)
            assert len(T.cls(mg, "path", "cross")) == sum(n == 0 for _, _, n, _ in cells), ident
    scales = T.cls(root, "g", "scale")
    assert len(scales) == 1
    steps = T.cls(scales[0], "rect", "step")
    assert [(e.get("data-step"), e.get("fill")) for e in steps] == [(str(i), c) for i, c in enumerate(T6.BLUES)]


def test_tg_heatmap_groups_cells_steps_colours_and_missing_marks(src):
    """Item 9, M13, R23: `heatmap.svg` (parsed): a `g.rule` per rule in the profiles' order, per mutant a `g.mutant`, per condition in the frozen order
    a `rect.cell` with `data-k`, `data-n`, `data-step` = min(8, floor(9K/N)) and the ColorBrewer Blues fill of that step, a `text.n` holding N; with N 0
    the class is `cell missing`, the fill `#ffffff`, no `data-step`, and a `path.cross`; a `g.scale` of the nine steps."""
    root = heatmap_root(src)
    check_heatmap(root, T6.profile_rows(src.facts))
    cells = [e for e in T.walk(root, "rect") if e.get("class") == "cell missing"]
    assert len(cells) == 1
    assert len(T.cls(root, "path", "cross")) == 1 and len(T.cls(root, "text", "n")) == 32


def test_tg_heatmap_hand_cells(src):
    """Item 9, by hand: 12:core/NumberReplacer:2 in C is K 3, N 4: step floor(27/4) = 6, fill #2171b5; in B-hook K 3, N 5: step 5, #4292c6;
    7:core/NumberReplacer:5 in C is K 3, N 3: floor(9) = 9, capped at 8, #08306b; 30:core/AddNot:0 in B-md is N 0: missing; the eight mutants stand in
    three rule groups (Adverbs 3, Contract 3, Nouns 2)."""
    root = heatmap_root(src)
    cell = {}
    for g in T.cls(root, "g", "mutant"):
        for e in T.walk(g, "rect"):
            if (e.get("class") or "").startswith("cell"):
                cell[(g.get("data-mutant"), e.get("data-condition"))] = e
    assert (cell[("12:core/NumberReplacer:2", "C")].get("data-step"), cell[("12:core/NumberReplacer:2", "C")].get("fill")) == ("6", "#2171b5")
    assert (cell[("12:core/NumberReplacer:2", "B-hook")].get("data-step"), cell[("12:core/NumberReplacer:2", "B-hook")].get("fill")) == ("5", "#4292c6")
    assert (cell[("7:core/NumberReplacer:5", "C")].get("data-step"), cell[("7:core/NumberReplacer:5", "C")].get("fill")) == ("8", "#08306b")
    assert cell[("30:core/AddNot:0", "B-md")].get("class") == "cell missing"
    assert [len(T.cls(g, "g", "mutant")) for g in T.cls(root, "g", "rule")] == [3, 3, 2]


STEP_ROWS = [("R1", "m1", [(0, 5), (1, 9), (8, 9), (1, 1)]), ("R1", "m2", [(1, 2), (2, 3), (3, 4), (1, 3)]),
             ("R2", "m3", [(0, 0), (4, 5), (5, 8), (7, 8)])]


def step_profiles() -> list[dict]:
    out = []
    for rule, ident, cells in STEP_ROWS:
        for cond, (k, n) in zip(CONDS, cells):
            out.append({"level": "x", "decision_date": "", "rule": rule, "mutant": ident, "condition": cond, "scheduled": "9", "killed": str(k),
                        "survived": str(n - k), "evaluable": str(n), "rate": "unavailable" if n == 0 else str(F(k, n)), "timeout": "0",
                        "no_eligible_tests": "0", "unknown": "0", "invalid_row": str(9 - n)})
    return out


def test_tg_heatmap_function_steps_on_the_one_scale():
    """Item 9: `svg.heatmap_svg(rows)` over rows of `profiles.csv`: steps min(8, floor(9K/N)) on exact boundaries (K/N = 0: 0; 1/9: 1; 8/9: 8; 1/1:
    capped at 8; 1/2: 4; 2/3: 6; 3/4: 6; 1/3: 3 exactly; 4/5: 7; 5/8: 5; 7/8: 7), a missing cell for N 0 whatever its K, one scale; the document parses."""
    rows = step_profiles()
    root = parse(svg.heatmap_svg(rows))
    check_heatmap(root, rows)
    steps = {(g.get("data-mutant"), e.get("data-condition")): e.get("data-step") for g in T.cls(root, "g", "mutant") for e in T.walk(g, "rect")
             if (e.get("class") or "") == "cell"}
    assert steps == {("m1", "A"): "0", ("m1", "B-hook"): "1", ("m1", "B-md"): "8", ("m1", "C"): "8", ("m2", "A"): "4", ("m2", "B-hook"): "6",
                     ("m2", "B-md"): "6", ("m2", "C"): "3", ("m3", "B-hook"): "7", ("m3", "B-md"): "5", ("m3", "C"): "7"}


def test_tg_heatmap_is_deterministic():
    """I2, R23: the same rows give the same document twice."""
    rows = step_profiles()
    first = svg.heatmap_svg(rows)
    assert first.strip() and first == svg.heatmap_svg(rows)


def f4_root(src: Src):
    if src.mode == "e2e":
        return T.parse_svg(src.ran.folder() / "f4.svg")
    return parse(svg.f4_svg([{"level": "x", "decision_date": "", **r} for r in T6.f4_rows(src.facts)]))


def check_f4(root, rows: list[dict]) -> None:
    geo = T6.f4_geometry(rows)
    panels = T.cls(root, "g", "panel")
    assert [p.get("data-condition") for p in panels] == [c for c in CONDS if c in geo["panels"]]
    for p in panels:
        cond = p.get("data-condition")
        want = geo["panels"][cond]
        points = T.cls(p, "circle", "point")
        got = {(c.get("data-grade"), int(c.get("data-bytes"))): int(c.get("data-n")) for c in points}
        assert len(points) == len(got) == len(want["points"]), cond
        assert got == want["points"], cond
        for c in points:
            grade, bytes_ = c.get("data-grade"), int(c.get("data-bytes"))
            assert float(c.get("cx")) == 40 + 40 * T6.GRADES.index(grade), (cond, grade)
            assert c.get("cy") == T6.f4_y(bytes_, geo["max"]), (cond, grade, bytes_)
        assert sorted(t.text for t in T.cls(p, "text", "multiplicity")) == sorted(str(n) for n in want["points"].values() if n > 1), cond
        assert sorted(t.get("data-key") for t in T.cls(p, "text", "unknown")) == sorted(want["unknown"]), cond


def test_tg_f4_panels_points_axes_multiplicities_and_unknown_runs(src):
    """Item 10, R22: `f4.svg` (parsed): a `g.panel` per condition in the frozen order; per distinct (grade, bytes) of a panel one `circle.point` with
    `data-grade`, `data-bytes`, `data-n`; x = 40 + 40 i for the grades A, B, C, D, F; y = 20 + 200 (max - v)/max over the known values of every panel
    (max 300 here), two decimals; a `text.multiplicity` holding the count when above 1; each run whose bytes are not known a `text.unknown` with its
    key, apart from the points."""
    root = f4_root(src)
    check_f4(root, T6.f4_rows(src.facts))
    assert sum(len(T.cls(p, "circle", "point")) for p in T.cls(root, "g", "panel")) == 18      # 4 + 5 + 5 + 4 distinct (grade, bytes)
    assert sorted(t.get("data-key") for t in T.cls(root, "text", "unknown")) == ["k21", "k23"]


def test_tg_f4_hand_coordinates_and_multiplicities(src):
    """Item 10, by hand (max 300): B-hook: grades A at 300 twice (runs 11, 18): one point at x 40, y 20.00, data-n 2, a multiplicity `2`; D at 80
    (run 14): x 160, y 166.67; C at 80 (run 24): x 120, y 166.67; F at 0 (run 8): x 200, y 220.00; B at 120 (run 1): x 80, y 140.00. B-md: D at 200
    twice (runs 7, 20): x 160, y 86.67, data-n 2. A: run 21's bytes are unavailable: a `text.unknown` `k21` in A's panel and no point for it; the
    runs 3 (A, 120) and 19 (B, 120) are two points, one per grade."""
    root = f4_root(src)
    panels = {p.get("data-condition"): p for p in T.cls(root, "g", "panel")}

    def points(cond):
        return {(c.get("data-grade"), c.get("data-bytes")): (c.get("cx"), c.get("cy"), c.get("data-n")) for c in T.cls(panels[cond], "circle", "point")}
    hook = points("B-hook")
    assert {k: (float(v[0]), v[1], v[2]) for k, v in hook.items()} == {
        ("A", "300"): (40.0, "20.00", "2"), ("D", "80"): (160.0, "166.67", "1"), ("C", "80"): (120.0, "166.67", "1"), ("F", "0"): (200.0, "220.00", "1"),
        ("B", "120"): (80.0, "140.00", "1")}
    assert [t.text for t in T.cls(panels["B-hook"], "text", "multiplicity")] == ["2"]
    md = points("B-md")
    assert (float(md[("D", "200")][0]), md[("D", "200")][1], md[("D", "200")][2]) == (160.0, "86.67", "2")
    a = points("A")
    assert set(a) == {("A", "120"), ("B", "120"), ("C", "80"), ("F", "0")}
    assert [t.get("data-key") for t in T.cls(panels["A"], "text", "unknown")] == ["k21"]
    assert [t.get("data-key") for t in T.cls(panels["C"], "text", "unknown")] == ["k23"]


def f4_row(key, cond, grade, value, availability="available", cause="") -> dict:
    return {"level": "x", "decision_date": "", "key": key, "row": key[1:], "condition": cond, "visible_text_bytes": "" if value is None else str(value),
            "availability": availability, "cause": cause, "grade": grade}


def test_tg_f4_function_with_every_known_value_zero_puts_everything_at_y_120():
    """Item 10: `svg.f4_svg(rows)` over rows of `f4.csv`: with max 0 every y is 120.00 (never a division by zero); the panels hold their points and
    one unknown; the document parses."""
    rows = [f4_row("k01", "A", "F", 0), f4_row("k02", "A", "F", 0), f4_row("k03", "B-hook", "D", 0), f4_row("k04", "B-md", "C", None, "unavailable", "x"),
            f4_row("k05", "C", "B", 0)]
    root = parse(svg.f4_svg(rows))
    check_f4(root, rows)
    points = T.cls(root, "circle", "point")
    assert len(points) == 3 and {c.get("cy") for c in points} == {"120.00"}


def test_tg_f4_function_grades_x_axis_has_no_e_and_the_values_set_the_common_y():
    """Item 10: the x axis is the grades A, B, C, D, F at 40, 80, 120, 160, 200 (no E); the y axis is common to the panels: one panel's 100 and
    another's 400 map to 170.00 and 20.00 whatever each panel's own maximum (A's panel holds only 100s)."""
    rows = [f4_row("k01", "A", "A", 100), f4_row("k02", "A", "B", 100), f4_row("k03", "A", "C", 100), f4_row("k04", "A", "D", 100),
            f4_row("k05", "A", "F", 100), f4_row("k06", "C", "A", 400), f4_row("k07", "B-hook", "A", 400), f4_row("k08", "B-md", "A", 400)]
    root = parse(svg.f4_svg(rows))
    check_f4(root, rows)
    panels = {p.get("data-condition"): p for p in T.cls(root, "g", "panel")}
    a = {c.get("data-grade"): (float(c.get("cx")), c.get("cy")) for c in T.cls(panels["A"], "circle", "point")}
    assert a == {"A": (40.0, "170.00"), "B": (80.0, "170.00"), "C": (120.0, "170.00"), "D": (160.0, "170.00"), "F": (200.0, "170.00")}
    assert [(float(c.get("cx")), c.get("cy")) for c in T.cls(panels["C"], "circle", "point")] == [(40.0, "20.00")]


def test_tg_f4_is_deterministic():
    """I2, R23: the same rows give the same document twice."""
    rows = [f4_row("k01", "A", "A", 10), f4_row("k02", "A", "A", 10), f4_row("k03", "C", "F", None, "unknown", "y")]
    first = svg.f4_svg(rows)
    assert first.strip() and first == svg.f4_svg(rows)


def test_tg_m12_and_m13_constants():
    """M12, M13: `mutants.CATEGORIES` are the six categories in M12's order; `svg.BLUES` is ColorBrewer Blues with nine classes as the record lists
    them."""
    assert tuple(mutants.CATEGORIES) == T6.CATEGORIES
    assert tuple(svg.BLUES) == T6.BLUES


# ====================================================================================================== I1 and I2
def test_tg_i2_two_runs_into_two_roots_give_byte_identical_files(qr):
    """I2, section 9 item 10: the same inputs give the same bytes: every one of the forty-four files of two runs of `results` into two roots, the
    heatmap and F4 included."""
    a, b = qr.folder(0), qr.folder(1)
    assert sorted(p.name for p in a.iterdir()) == B.RESULTS_FILES == sorted(p.name for p in b.iterdir())
    for name in B.RESULTS_FILES:
        assert (a / name).read_bytes() == (b / name).read_bytes(), name


def test_tg_i1_results_leaves_every_input_unchanged(tmp_path, template):
    """I1: the study, the five releases and the roots have the same bytes, names and links after `results` of the quality world; the folder holds
    the forty-four files."""
    w = T6.make_world(tmp_path / "x", template)
    before = B.tree_state(*w.input_roots())
    folder = accepted(w, run(w, "results"))
    assert B.tree_state(*w.input_roots()) == before
    assert sorted(p.name for p in folder.iterdir()) == B.RESULTS_FILES


def test_tg_a_consistent_small_world_is_accepted_and_writes_the_tables(mk):
    """The eight-row world of the earlier cycles, with the default `kills.csv` and `tests.csv` of its attempts, is accepted by `results` and writes
    the forty-four files; the profiles hold the eight rows' categories (the failed attempt of row 2 never read)."""
    w = mk()
    folder = accepted(w, run(w, "results"))
    assert sorted(p.name for p in folder.iterdir()) == B.RESULTS_FILES
    rows = table(folder, "profiles.csv", T6.PROFILE_COLUMNS)
    assert len(rows) == 8 * 4 and {r["scheduled"] for r in rows} == {"2"}
    runs = table(folder, "t5_runs.csv", T6.RUN_COLUMNS)
    assert [r["key"] for r in runs] == [B.key_of(r) for r, *_ in B.SCHEDULE]


def test_tg_i4_missing_unknown_undefined_not_applicable_and_zero_stay_apart(qr):
    """I4, R8: in the written tables an unknown stays `unknown`, a missing run `missing`, an empty subset `unavailable` or `not applicable`, a zero
    `0`: C's retained sum is `unavailable` while A's is `0`; B-md's `G` rate is `not applicable` while its `Q given G` count is `0`; a mutant with N 0
    has rate `unavailable` and a zero killed."""
    folder = qr.folder()
    summary = {r["condition"]: r for r in table(folder, "t5_retained_summary.csv", T6.RETAINED_SUMMARY_COLUMNS)}
    assert (summary["C"]["retained_changed"], summary["A"]["retained_changed"]) == ("unavailable", "0")
    gq = [r for r in table(folder, "t5_gq.csv", T6.GQ_COLUMNS) if r["condition"] == "B-md"]
    assert gq[0]["rate"] == "not applicable" and gq[-1]["count"] == "0" and gq[-1]["rate"] == "not applicable"
    prof = {(r["mutant"], r["condition"]): r for r in table(folder, "profiles.csv", T6.PROFILE_COLUMNS)}
    cell = prof[("30:core/AddNot:0", "B-md")]
    assert (cell["killed"], cell["evaluable"], cell["rate"]) == ("0", "0", "unavailable")
    f4 = {r["key"]: r for r in table(folder, "f4.csv", T6.F4_COLUMNS)}
    assert (f4["k09"]["visible_text_bytes"], f4["k21"]["visible_text_bytes"]) == ("0", "")
