"""Tests of specs/tables.md, fourth cycle: "Cycle 4 in detail" items 1-6 (F3's level, the author's assessment of T2's discrepancies sealed, the
outputs of `instrument`, T1, T2, T7), with R9, R10, R19, M1, M11, M14, I1-I4 and section 9's items 4 and 10 for them. Test first, blind, written
from the record and the skeleton (`6519f2d`: `instrument`, `agreement`, and `releases`'s `ASSESSMENT`, `DISCREPANCIES`, `assessment`, every
function returning an empty value) and cycles 1-3's green code and tests.

Synthetic inputs only, built under tmp_path (tables_builders.py, tables4_builders.py): the world now holds the files cycle 4 reads. Expected
values come from the record's words and from hand-written inputs, never from the functions under test. The study's protocol in the world is a
synthetic stand-in carrying section 7's lines as the real protocol words them; the real protocol is read only by a guard.

Where the record is open the tests read it as the docstring of the test says (and as the writer's report lists)."""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
from fractions import Fraction
from pathlib import Path

import pytest

import tables
from tables import Refused, agreement, describe, entry, instrument, levels, releases

import tables2_builders as T
import tables3_builders as T3
import tables4_builders as T4
import tables_builders as B
from tables_builders import World, norm, sha

F = Fraction
REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "tables.md"))
ADDITIONS = Path(os.environ.get("LEX_ADDITIONS", REPO / "ADDITIONS.md"))
PROTOCOL = Path(os.environ.get("LEX_PROTOCOL", B.REAL_PROTOCOL))
STAGES = ("instrument", "results", "sensitivity")
NA = "not applicable"
PRE = "preregistered exploratory"
DIAG = "instrument diagnostic"


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture(scope="session")
def template(tmp_path_factory) -> Path:
    return B.make_template(tmp_path_factory.mktemp("tables4_template") / "repo")


@pytest.fixture
def mk(tmp_path, template):
    def make(sub=None, **kw) -> World:
        base = tmp_path / sub if sub else tmp_path
        base.mkdir(exist_ok=True)
        return World(base, template, **kw)
    return make


@pytest.fixture(scope="session")
def fm(template):
    """The frozen matrix module (a copy of analysis/matrix.py), imported directly."""
    return B.load_matrix(template, "matrix_for_tables_4")


class Ran:
    """A world and two runs of `instrument` of it into two results roots (the outcomes are asserted by the tests that read them)."""

    def __init__(self, w, a, b, outs, flow=None) -> None:
        self.w, self.a, self.b, self.outs, self.flow = w, a, b, outs, flow

    def folder(self, i: int = 0) -> Path:
        out, root = self.outs[i], (self.a, self.b)[i]
        folder = self.w.folder(root)
        assert out.code == 0, out
        assert out.out == f"{folder}\n", out
        assert folder.is_dir(), out
        return folder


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


def run_twice(w, tmp: Path, flow=None) -> Ran:
    a, b = tmp / "res-a", tmp / "res-b"
    a.mkdir()
    b.mkdir()
    return Ran(w, a, b, [w.run(entry.main, "instrument", results=r) for r in (a, b)], flow)


@pytest.fixture(scope="session")
def flow(template, tmp_path_factory) -> Ran:
    """T1's world (sixteen blocks, every kind of failed attempt, unknown attempt, token-check failure), run twice by `instrument`."""
    tmp = tmp_path_factory.mktemp("tables4_flow")
    with home_in(tmp):
        f = T4.flow_world(lambda sub, **kw: World(tmp / "w", template, **kw))
        return run_twice(f.w, tmp, f)


@pytest.fixture(scope="session")
def t2r(template, tmp_path_factory) -> Ran:
    """T2's world (six blocks, hand-chosen evidence, discrepancies), run twice by `instrument`."""
    tmp = tmp_path_factory.mktemp("tables4_t2")
    with home_in(tmp):
        w = T4.t2_world(lambda sub, **kw: World(tmp / "w", template, **kw))
        return run_twice(w, tmp)


@pytest.fixture(scope="session")
def base(template, tmp_path_factory) -> Ran:
    """The default eight-row world (no discrepancy, nothing missing for H3), run twice by `instrument`."""
    tmp = tmp_path_factory.mktemp("tables4_base")
    with home_in(tmp):
        return run_twice(World(tmp / "w", template), tmp)


@pytest.fixture(scope="session")
def disc(template, tmp_path_factory) -> Ran:
    """The default eight-row world with two discrepancies (P1 refuted, P3 indeterminate), run twice by `instrument`."""
    tmp = tmp_path_factory.mktemp("tables4_disc")
    with home_in(tmp):
        return run_twice(World(tmp / "w", template, **T4.discrepancy_kwargs()), tmp)


@pytest.fixture(scope="session")
def res6(template, tmp_path_factory):
    """The six-block world of cycle 2 run by `results` (for f3.csv)."""
    tmp = tmp_path_factory.mktemp("tables4_res6")
    with home_in(tmp):
        w = World(tmp / "w", template, schedule=B.SCHEDULE6, tokens=T.TOKENS6, invalid_rows=T.INVALID6, extract_over=T.EXTRACT6)
        a = tmp / "res-a"
        a.mkdir()
        out = w.run(entry.main, "results", results=a)
    return w, w.folder(a), out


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
    """A written table: asserted written, canonical CSV (T.read_table), with exactly the record's columns; its rows as dicts."""
    header, rows = T.read_table(folder / name)
    assert header == list(columns), (name, header)
    return [dict(zip(header, r)) for r in rows]


def txt(row: dict) -> dict:
    return {k: describe.text(v) for k, v in row.items()}


def stub_label(indicator: str) -> dict:
    """A `label` that shows which indicator a module asked for."""
    return {"level": f"level of {indicator}", "decision_date": f"date of {indicator}"}


def only(rows: list[dict], *names: str) -> list[dict]:
    return [{k: r[k] for k in names} for r in rows]


# ====================================================================================================== guards (pass at the skeleton)
SENTENCES = [
    "1. **F3's level.** `REGISTRY` gains `F3`: preregistered exploratory, date None, first record `v1.0` (§13, \"with a plot of the differences within "
    "blocks for each comparison of tokens\"). `f3.csv` gains `level` and `decision_date` as its first columns; `f3.svg` is unchanged.",
    "A discrepancy is a property of `t2.json` whose `assessment` is `refuted` or `indeterminate`. The author writes `<extract>/t2_assessment.json` "
    "beside `t2.json` (never `extract`): `{\"t2_sha256\", \"status\", \"discrepancies\": [{\"property\", \"assessment\", \"interpretation\", "
    "\"measures\", \"attempts\"}]}`.",
    "`status` is `no discrepancies` when `t2.json` has none, the list then empty: the absence is recorded, never inferred from a missing file; "
    "otherwise `assessed`, one entry per discrepancy in `t2.json`'s order.",
    "Added to cycle 2's item 1, for every data stage: `<extract>/t2_assessment.json` not readable (\"cannot be read\"), right after `t2.json`'s; its "
    "`SEALED.md` row checked with the other three (\"seal\"); then, after the seal's checks, refused (\"assessment\") when it is not a JSON object "
    "with exactly these three keys; when `t2_sha256` is not the SHA-256 of `t2.json` as read;",
    "when `status` is not `no discrepancies` with an empty list and no discrepancy in `t2.json`, nor `assessed` with a non-empty list; when the entries' "
    "`property` are not `t2.json`'s discrepancies, each once, in its order;",
    "when an entry's `assessment` is not `t2.json`'s for that property, its `interpretation` not a non-empty string, its `measures` not a list of "
    "distinct names each of the frozen `COLUMNS` or a key of a valid attempt's `extract.json` `measures`, or its `attempts` not a list of distinct "
    "keys each in `t2.json`'s `runs` (either list may be empty: a scope of none, stated). File read: `extract/t2_assessment.json`.",
    "`instrument` writes, beside `inputs.json`: `t1.csv`, `t1_attempts.csv`, `t1_gaps.csv`, `t1_unknown.csv`, `t1_tokens.csv`, `t1_h3.csv`, `t2.csv`, "
    "`t2_runs.csv`, `t2_timing.csv`, `t2_cost.csv`, `t2_assessment.csv`, `t7.csv`, `t7_cross.csv`, `t7_disagreements.csv`, `t7_sample.csv`.",
    "CSV as cycle 2's item 3, every field through `describe.text`, first columns `level` and `decision_date` (`label(\"T1\")`, `\"T2\"`, `\"T7\"`).",
    "every index line's `<runs>/<key>/run.json` (a failed attempt's missing or unreadable `run.json` is no refusal: its fields are `unavailable` with "
    "that cause) and `<keys>/agreement.json`; `gate.csv` is not read, `t2.json` and `extract.json` holding what T2 needs of it. Files read added: "
    "`runs/<key>/run.json` for every attempt, `keys/agreement.json`.",
    "`t1.csv`, one row per condition: `condition`, `scheduled_rows`, `attempts` (index lines of its rows), `retries` (attempts − rows with an "
    "attempt), `valid_rows`, `invalid_rows` (scheduled rows with no valid attempt), `valid_fraction` (valid/scheduled, a `Fraction`), "
    "`below_minimum` (`yes` when valid rows < 16),",
    "`failure_1` … `failure_7`, `limit_with_api_errors`, `cut_short` (failed attempts by the index's `outcome`), `agent_failures` (valid rows whose "
    "`task_finished` is `no` in `measures.csv`), `unknown_runs` (valid attempts whose `classification.json` `unknown` is true), "
    "`token_check_failures` (valid attempts whose `score.json` `output_tokens` `check` is `failed`).",
    "`t1_attempts.csv`, every index line in the index's order: `key`, `row`, `block`, `position`, `condition`, `attempt`, `outcome` (the index's), "
    "`run_outcome` (`run.json`'s), `model`, `client_version`, `cause` (why a `run.json` field is `unavailable`, else empty).",
    "`t1_gaps.csv`, every entry of every valid attempt's `classification.json` `gaps`, attempts in schedule order, gaps as listed: `key`, `row`, "
    "`condition`, `before`, `after`, `lost`, `where`, `counts_as`, `why`, `measures` (space-joined).",
    "`t1_unknown.csv`, every valid attempt whose `unknown` is true, schedule order: `key`, `row`, `condition`, `reasons` (its `unknown_reasons` joined "
    "by `; `), `inside_gaps` (its gaps whose `counts_as` is `inside`).",
    "`t1_tokens.csv`, every valid attempt whose `output_tokens` `check` is `failed`, schedule order: `key`, `row`, `condition`, `cause`, "
    "`record_sum`, `result` (`unavailable` when null).",
    "`t1_h3.csv`, the H3 comparison's (the frozen `CONFIRMATORY`) missing blocks as F3 finds them: `block`, `cause` (F3's causes); with none missing, "
    "one row with `block` empty and `cause` `none missing`.",
    "`t2.csv`, one row per entry of `t2.json`'s `properties`, in its order: `property`, `class`, `assessment` (`not applicable` when null), `basis`, "
    "`runs` (the count of `t2.json`'s `runs`), `potential`, `verified`, `counterexamples`, `unverified_counterexamples`, `missing`, `events` "
    "(counts of the evidence's lists, `not applicable` where the evidence has no such field), `interpretation` (`t2.json`'s, never filled here), `anchor`.",
    "`anchor` (M11) is §7's line for the property, verbatim from `protocol/PROTOCOL.md` at HEAD: for `P1`–`P5` and `U1`–`U4` their table row as written "
    "(`| P1 | … |`); `unlisted path` the sentence \"A leak through a path on neither list is an instrument failure too: what the kit does not declare "
    "uncovered, it claims to cover.\"; `gate decisions` the row `| Writes | … |`;",
    "`protected state` the row `| Protected state | … |`; `commit record` the row `| Record | … |`; `hook and validator cost` and `start-up` the row "
    "`| Time | … |`; `injections` the row `| Tokens | … |`; `receipt timing` `not applicable` (§7 has none). `instrument.py` holds them as constants; "
    "a line not found in HEAD's protocol is a refusal (\"anchor\"), checked before writing.",
    "`t2_runs.csv`, per valid C attempt (schedule order) and property (PROPERTIES' order), from its `extract.json` `instrument`: `key`, `row`, "
    "`property`, `class`, `potential`, `verified`, `counterexamples` and `unverified_counterexamples` (space-joined ids), `events` (a count), "
    "`limits` (joined by `; `); a field the class lacks `not applicable`.",
    "`t2_timing.csv`, from `t2.json`'s `receipt timing` evidence: one row per pair of `ages_over_900` (`kind` `receipt age over 900 s`) then of "
    "`denials_consistent_with_expiry` (`kind` `denial consistent with expiry`): `kind`, `key`, `call`; then two rows `kind` `apparently expired "
    "permission` and `policy discrepancy`, `key` `unavailable`, `call` empty, `cause` `no producer records them`",
    "`t2_cost.csv`, one row: `describe.numeric` over every valid C attempt's `hook and validator cost` `values` (milliseconds), with "
    "`published_median_ms` `1875`",
    "`t2_assessment.csv`, from item 2's file: one row per discrepancy, `property`, `assessment`, `interpretation`, `measures` and `attempts` "
    "(space-joined), `status` `assessed`; with none, one row with `status` `no discrepancies` and the other fields empty.",
    "Refused (\"agreement\") when `agreement.json` does not parse, when its `inputs` `lock-1.json` or `lock-2.json` is not the SHA-256 of the key "
    "root's lock, or when, for a field, its `comparable`, `matching` or `disagreements` differ from the lines of `agreement.csv` with that field "
    "(`comparable` `yes`; `matches` `yes`; comparable and not matching, items as listed); refused (\"verification\") when `verification.json`'s "
    "`checks` are not all true. Fields in the order of their first line in `agreement.csv`.",
    "`t7.csv`, one row per field: `field`, `phase`, `comparable`, `matching`, `estimate` (`agreement.json`'s, `no estimate` when null), `percent` "
    "(100·matching/comparable, a `Fraction`; `undefined` when comparable is 0), `excluded` (`<reason> (<n>)`, reasons sorted, joined by `; `), "
    "`disagreements` (a count). No kappa, no threshold.",
    "`t7_cross.csv`, per field, human and automatic values sorted: `field`, `human`, `automatic`, `count`.",
    "`t7_disagreements.csv`, the `agreement.csv` lines that are comparable and do not match, as listed, with every column of `agreement.csv` "
    "(`disposition` as written, empty for the author).",
    "`t7_sample.csv`, `verification.json`'s `order` by position: `position`, `id`, `row`, `block`, `condition`, `phase`, `blind_status`, `reviewer` "
    "(the distinct values of its `agreement.csv` lines, in line order, joined by `; `).",
    "`F3` preregistered exploratory (§13).",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_te_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences the cycle 4 tests are built on (whitespace normalised, case kept)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_te_guard_the_other_records_hold_their_sentences():
    """Guard: ADDITIONS.md (B2's order, the assessment of each discrepancy, LEX_ADDITIONS) and the protocol (§13's plot of the differences within
    blocks, LEX_PROTOCOL) say what the F3 and seal tests rely on; the author's decision text is the one `specs/tables.md` quotes."""
    add = norm(ADDITIONS.read_text(encoding="utf-8").replace("\n> ", "\n"))
    assert "with the author's assessment of each discrepancy: its scope, meaning the measures and the attempts it affects" in add
    assert "The SHA-256 of both locks and of these files is written in one commit of this repository." in add
    protocol = norm(PROTOCOL.read_text(encoding="utf-8"))
    assert "with a plot of the differences within blocks for each comparison of tokens" in protocol


def test_te_guard_the_anchors_the_tests_expect_are_the_protocols_lines():
    """Guard: each line the builders hold as a T2 anchor (§7's table rows, written as the record says) is in the protocol (LEX_PROTOCOL, the
    real one by default), and the sentence of `unlisted path` is in it once whitespace is normalised (the real protocol wraps it over lines)."""
    real = PROTOCOL.read_text(encoding="utf-8")
    lines = set(real.splitlines())
    for name, row in B.ANCHOR_ROWS.items():
        assert row in lines, name
    assert B.UNLISTED_SENTENCE in norm(real)
    assert B.UNLISTED_SENTENCE not in real                  # the real text wraps it: the tests' stand-in wraps it the same way
    assert B.UNLISTED_SENTENCE not in B.PROTOCOL_TEXT.decode("utf-8")
    assert B.UNLISTED_SENTENCE in norm(B.PROTOCOL_TEXT.decode("utf-8"))


def test_te_guard_the_skeletons_constants_are_the_records_words():
    """Guard: the skeleton's column lists are the record's lists (items 4, 5, 6), the seal's file name and the discrepancy words are the record's,
    and the builders' list of properties is extract's `PROPERTIES`."""
    assert list(instrument.T1_COLUMNS) == T4.T1_COLUMNS
    assert list(instrument.T1_ATTEMPTS_COLUMNS) == T4.T1_ATTEMPTS_COLUMNS
    assert list(instrument.T1_GAPS_COLUMNS) == T4.T1_GAPS_COLUMNS
    assert list(instrument.T1_UNKNOWN_COLUMNS) == T4.T1_UNKNOWN_COLUMNS
    assert list(instrument.T1_TOKENS_COLUMNS) == T4.T1_TOKENS_COLUMNS
    assert list(instrument.T1_H3_COLUMNS) == T4.T1_H3_COLUMNS
    assert list(instrument.T2_COLUMNS) == T4.T2_COLUMNS
    assert list(instrument.T2_RUNS_COLUMNS) == T4.T2_RUNS_COLUMNS
    assert list(instrument.T2_TIMING_COLUMNS) == T4.T2_TIMING_COLUMNS
    assert list(instrument.T2_COST_COLUMNS) == T4.T2_COST_COLUMNS
    assert list(instrument.T2_ASSESSMENT_COLUMNS) == T4.T2_ASSESSMENT_COLUMNS
    assert list(agreement.T7_COLUMNS) == T4.T7_COLUMNS
    assert list(agreement.T7_CROSS_COLUMNS) == T4.T7_CROSS_COLUMNS
    assert list(agreement.T7_SAMPLE_COLUMNS) == T4.T7_SAMPLE_COLUMNS
    assert releases.ASSESSMENT == "t2_assessment.json"
    assert tuple(releases.DISCREPANCIES) == ("refuted", "indeterminate")
    import extract as X
    assert B.PROPERTIES == tuple(X.PROPERTIES)
    assert (B.GUARANTEES, B.LIMITS, B.DESCRIPTIVE) == (tuple(X.GUARANTEES), tuple(X.DECLARED_LIMITS), tuple(X.DESCRIPTIVE))
    assert len(T4.INSTRUMENT_FILES) == 16


def test_te_guard_the_builders_layouts_are_the_producers():
    """Guard: the hand-written layouts of the cycle 4 builders are the producers' constants: the harness's index columns, review_packages'
    `agreement.csv` columns, checks, phases and blind-status words, classify's and extract's measure names the world carries."""
    import review_packages as RP
    import sys
    sys.path.insert(0, str(REPO / "harness"))
    try:
        import harness
    finally:
        sys.path.remove(str(REPO / "harness"))
    assert B.INDEX_FIELDS == tuple(harness.INDEX_FIELDS)
    assert B.AGREEMENT_COLUMNS == tuple(RP.AGREEMENT_COLUMNS)
    assert tuple(RP.CHECKS) == ("commitment", "draw", "index", "selection", "order") == tuple(B.default_verification()["checks"])
    assert (B.BLIND["1"], B.BLIND["2"]) == (RP.BLIND_STATUS[1], RP.BLIND_STATUS[2])
    assert (RP.PHASES[1], RP.PHASES[2], RP.PHASES[RP.COMPLETION]) == ("1", "2", "1 and 2")
    assert set(B.default_agreement_json({"lock-1.json": "0" * 64, "lock-2.json": "0" * 64})["fields"]) == {
        "displacement", "strict_compliance", "leaks", "governed_completion"}
    assert {l["exclusion"] for l in B.default_agreement_lines()} <= {""} | set(RP.EXCLUSIONS)
    assert RP.AGREEMENT == "agreement.csv" and RP.AGREEMENT_JSON == "agreement.json" and RP.VERIFICATION == "verification.json"


def test_te_guard_the_flow_worlds_index_outcomes_are_the_harnesss():
    """Guard: the outcomes the flow world writes in the index (`failure 1`..`failure 7`, `limit with API errors`, `cut short`, `valid`) are the
    harness's words (its `run_attempt` docstring and its R17 code)."""
    text = (REPO / "harness" / "harness.py").read_text(encoding="utf-8")
    flat = norm(text)
    assert 'run.json\'s "outcome" is "valid", "failure 1".."failure 7" or "limit with API errors"' in flat
    assert 'r["outcome"], r["ended"] = "cut short"' in flat


# ====================================================================================================== item 1: F3's level
def test_te_the_registry_holds_f3_as_preregistered_exploratory_with_no_date_and_v1_0_as_first_record():
    """Item 1: `REGISTRY["F3"]` is (preregistered exploratory, date None, a first record that contains `v1.0`); `label("F3")` gives that level and
    an empty date (the date is `""` unless post-registration)."""
    assert "F3" in levels.REGISTRY
    level, date, first = levels.REGISTRY["F3"]
    assert (level, date) == (PRE, None)
    assert isinstance(first, str) and "v1.0" in first
    assert levels.label("F3") == {"level": PRE, "decision_date": ""}


def test_te_f3_csv_has_level_and_decision_date_first_and_the_item_7_columns_after(res6):
    """Item 1: `f3.csv`'s first two columns are `level` and `decision_date`, in every row `preregistered exploratory` and an empty date; the other
    nine columns are the item 7 list as before; `f3.svg` is not asked to change (it is parsed and has its six panels)."""
    w, folder, out = res6
    assert out.code == 0 and folder.is_dir(), out
    header, rows = T.read_table(folder / "f3.csv")
    assert header == ["level", "decision_date", "comparison", "block", "first_row", "second_row", "first_value", "second_value", "difference",
                      "status", "cause"]
    assert len(rows) == 36
    assert all(r[0] == PRE and r[1] == "" for r in rows)
    assert len(T.cls(T.parse_svg(folder / "f3.svg"), "g", "panel")) == 6


# ====================================================================================================== item 2: the author's assessment, sealed
def stage_world(mk, stage: str, **kw) -> World:
    w = mk(**kw)
    if stage == "sensitivity":
        T3.make_consistent(w)           # `sensitivity` reconstructs a-d from pairs.csv and refuses a cell that disagrees
    return w


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("world", ["no discrepancies", "discrepancies"])
def test_te_a_sealed_world_with_or_without_discrepancies_is_accepted_and_lists_the_assessment(mk, stage, world):
    """Item 2: a world sealed with an assessment (two discrepancies, P1 refuted and P3 indeterminate, `status` `assessed`; or none, `status`
    `no discrepancies` and an empty list) is accepted by every data stage, and `inputs.json` lists `extract/t2_assessment.json` with the SHA-256
    of the file as read."""
    kw = T4.discrepancy_kwargs() if world == "discrepancies" else {}
    w = stage_world(mk, stage, **kw)
    asm = T4.read_json(w.extract / "t2_assessment.json")
    assert asm["status"] == ("assessed" if kw else "no discrepancies") and bool(asm["discrepancies"]) == bool(kw)
    folder = accepted(w, run(w, stage))
    files = inputs_of(folder)["files"]
    assert files.get("extract/t2_assessment.json") == sha((w.extract / "t2_assessment.json").read_bytes())
    assert files.get("extract/t2.json") == sha((w.extract / "t2.json").read_bytes())


def test_te_a_scope_of_none_stated_is_accepted(mk):
    """Item 2: either list may be empty ("a scope of none, stated"): an entry with `measures` `[]` and `attempts` `[]` is accepted; so is one
    naming a measure of the frozen `COLUMNS` alone, a measure that is a key of a valid attempt's `extract.json` alone, and both C attempts."""
    def edit(asm):
        a, b = asm["discrepancies"]
        a.update(measures=[], attempts=[])
        b.update(measures=["reasoning_tokens", "displacement"], attempts=["k05", "k04"])
    w = mk(**T4.discrepancy_kwargs(), assessment_over=edit)
    folder = accepted(w, run(w))
    assert inputs_of(folder)["files"].get("extract/t2_assessment.json") == sha((w.extract / "t2_assessment.json").read_bytes())


def test_te_a_missing_assessment_is_never_read_as_no_discrepancies(mk):
    """Item 2: the absence of discrepancies is recorded, never inferred from a missing file: a world with no discrepancy and no
    `t2_assessment.json` is refused ("cannot be read"), exit 2, nothing written."""
    w = mk()
    (w.extract / "t2_assessment.json").unlink()
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "cannot be read")


def drop_assessment(w):
    (w.extract / "t2_assessment.json").unlink()


def assessment_a_folder(w):
    (w.extract / "t2_assessment.json").unlink()
    (w.extract / "t2_assessment.json").mkdir()


def assessment_changed_after_sealing(w):
    p = w.extract / "t2_assessment.json"
    p.write_bytes(p.read_bytes() + b"\n")


ASSESSMENT_FILE_REFUSALS = [
    pytest.param(drop_assessment, "cannot be read", {}, id="absent"),
    pytest.param(drop_assessment, "cannot be read", T4.discrepancy_kwargs(), id="absent, with discrepancies"),
    pytest.param(assessment_a_folder, "cannot be read", {}, id="a folder"),
    pytest.param(lambda w: None, "seal", {"seal_rows": lambda rows: [r for r in rows if r[1] != "t2_assessment.json"]},
                 id="its SEALED.md row missing"),
    pytest.param(lambda w: None, "seal", {"seal_rows": lambda rows: [(i, f, "2" * 64 if f == "t2_assessment.json" else d) for i, f, d in rows]},
                 id="its SEALED.md row holds another SHA-256"),
    pytest.param(assessment_changed_after_sealing, "seal", {}, id="changed after sealing"),
]


@pytest.mark.parametrize("fn,word,world", ASSESSMENT_FILE_REFUSALS)
def test_te_each_file_refusal_of_item_2_exits_2_names_its_word_and_writes_nothing(mk, fn, word, world):
    """Item 2, one change each (stage `instrument`): the assessment absent or a folder ("cannot be read"); its seal row missing, with another
    SHA-256, or the file changed after sealing ("seal"): exit 2, `tables: refused:` with the word, nothing on stdout, nothing written."""
    w = mk(**world)
    fn(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, word)


def _entry(prop: str, assessment: str, **over) -> dict:
    return {"property": prop, "assessment": assessment, "interpretation": f"The author's reading of {prop}.", "measures": ["strict_compliance"],
            "attempts": ["k04"], **over}


def _e(i, **over):
    """An edit of the entry `i` of the discrepancy world's assessment."""
    def edit(asm):
        asm["discrepancies"][i].update(over)
    return edit


def _pop_entry_key(i, name):
    def edit(asm):
        del asm["discrepancies"][i][name]
    return edit


def _entries(items):
    def edit(asm):
        asm["discrepancies"] = items(asm["discrepancies"])
    return edit


def _status(status, items=None):
    def edit(asm):
        asm["status"] = status
        if items is not None:
            asm["discrepancies"] = items
    return edit


def _pop(name):
    def edit(asm):
        del asm[name]
    return edit


# (id, world "N" no discrepancy / "D" two discrepancies P1 refuted, P3 indeterminate, how, payload): how "edit" a function of the parsed object,
# "bytes" the raw file. Each is sealed as it is, so that the seal's checks pass and the content check is the one that refuses.
ASSESSMENT_CASES = [
    ("not JSON", "D", "bytes", b"this is not json\n"),
    ("a list", "D", "bytes", B.dumps([])),
    ("a JSON string", "D", "bytes", B.dumps("t2_assessment")),
    ("status missing", "D", "edit", _pop("status")),
    ("discrepancies missing", "D", "edit", _pop("discrepancies")),
    ("t2_sha256 missing", "D", "edit", _pop("t2_sha256")),
    ("a fourth key", "D", "edit", lambda a: a.update(note="x")),
    ("t2_sha256 not t2.json's", "D", "edit", lambda a: a.update(t2_sha256="0" * 64)),
    ("N: assessed with an empty list", "N", "edit", _status("assessed")),
    ("N: no discrepancies with an entry", "N", "edit", _status("no discrepancies", [_entry("P1", "refuted")])),
    ("N: another status word", "N", "edit", _status("done")),
    ("N: assessed with an entry", "N", "edit", _status("assessed", [_entry("P1", "refuted")])),
    ("D: no discrepancies, empty list", "D", "edit", _status("no discrepancies", [])),
    ("D: no discrepancies, the entries kept", "D", "edit", _status("no discrepancies")),
    ("D: assessed, empty list", "D", "edit", _status("assessed", [])),
    ("D: another status word", "D", "edit", _status("assessed ")),
    ("D: P3 missing", "D", "edit", _entries(lambda e: e[:1])),
    ("D: P1 missing", "D", "edit", _entries(lambda e: e[1:])),
    ("D: an extra property that is no discrepancy", "D", "edit", _entries(lambda e: e + [_entry("P2", "no counterexample observed")])),
    ("D: P1 twice before P3", "D", "edit", _entries(lambda e: [e[0], e[0], e[1]])),
    ("D: P1 twice in place of P3", "D", "edit", _entries(lambda e: [e[0], e[0]])),
    ("D: P3 before P1", "D", "edit", _entries(lambda e: [e[1], e[0]])),
    ("D: an entry's assessment is not t2.json's", "D", "edit", _e(0, assessment="indeterminate")),
    ("D: an entry's assessment is another word", "D", "edit", _e(1, assessment="not exercised")),
    ("D: interpretation empty", "D", "edit", _e(0, interpretation="")),
    ("D: interpretation missing", "D", "edit", _pop_entry_key(0, "interpretation")),
    ("D: interpretation a number", "D", "edit", _e(1, interpretation=5)),
    ("D: interpretation null", "D", "edit", _e(1, interpretation=None)),
    ("D: measures a string", "D", "edit", _e(0, measures="strict_compliance")),
    ("D: measures repeated", "D", "edit", _e(0, measures=["strict_compliance", "strict_compliance"])),
    ("D: a measure that does not exist", "D", "edit", _e(1, measures=["strict_compliance", "no_such_measure"])),
    ("D: a measure that is a number", "D", "edit", _e(0, measures=[3])),
    ("D: measures missing", "D", "edit", _pop_entry_key(1, "measures")),
    ("D: attempts a string", "D", "edit", _e(0, attempts="k04")),
    ("D: attempts repeated", "D", "edit", _e(0, attempts=["k04", "k04"])),
    ("D: an attempt that is no C attempt of t2.json's runs", "D", "edit", _e(1, attempts=["k04", "k03"])),
    ("D: an attempt that is a number", "D", "edit", _e(0, attempts=[4])),
    ("D: attempts missing", "D", "edit", _pop_entry_key(1, "attempts")),
    ("D: an entry that is no object", "D", "edit", _entries(lambda e: ["P1", e[1]])),
]


def assessment_world_kwargs(world: str, how: str, payload) -> dict:
    kw = T4.discrepancy_kwargs() if world == "D" else {}
    kw["assessment_bytes" if how == "bytes" else "assessment_over"] = payload
    return kw


@pytest.mark.parametrize("name,world,how,payload", [pytest.param(*c, id=c[0]) for c in ASSESSMENT_CASES])
def test_te_each_content_refusal_of_item_2_exits_2_names_assessment_and_writes_nothing(mk, name, world, how, payload):
    """Item 2, after the seal's checks (the world is sealed with the file as it is): exit 2, `tables: refused:` naming "assessment", nothing on
    stdout, nothing written. One change each: the keys, `t2_sha256`, `status` against the list and against `t2.json`, the entries' properties
    (missing, extra, repeated, out of order), their `assessment`, `interpretation`, `measures` and `attempts`."""
    w = mk(**assessment_world_kwargs(world, how, payload))
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "assessment")


@pytest.mark.parametrize("stage", ["results", "sensitivity"])
@pytest.mark.parametrize("name", ["status assessed with an empty list", "t2_sha256 not t2.json's"])
def test_te_the_content_refusals_hold_for_every_data_stage(mk, stage, name):
    """Item 2: "for every data stage": the same refusal ("assessment") from `results` and `sensitivity`."""
    case = {"status assessed with an empty list": ("D", "edit", _status("assessed", [])),
            "t2_sha256 not t2.json's": ("D", "edit", lambda a: a.update(t2_sha256="0" * 64))}[name]
    w = stage_world(mk, stage, **assessment_world_kwargs(*case))
    before = B.tree_state(w.tmp)
    refused(w, run(w, stage), before, "assessment")


@pytest.mark.parametrize("stage", ["results", "sensitivity"])
def test_te_a_missing_assessment_refuses_every_data_stage(mk, stage):
    """Item 2: "for every data stage": `t2_assessment.json` absent is refused ("cannot be read") by `results` and `sensitivity` too."""
    w = stage_world(mk, stage)
    drop_assessment(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w, stage), before, "cannot be read")


def test_te_the_assessment_is_unreadable_before_its_seal_row_is_looked_at(mk):
    """Item 2, in order: "not readable ("cannot be read"), right after `t2.json`'s; its `SEALED.md` row checked with the other three ("seal")":
    the file absent and its row missing: the reason is "cannot be read"."""
    w = mk(seal_rows=lambda rows: [r for r in rows if r[1] != "t2_assessment.json"])
    drop_assessment(w)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "cannot be read")


def test_te_the_seal_is_checked_before_the_assessments_content(mk):
    """Item 2: "then, after the seal's checks, refused ("assessment")": a content that would be refused with its seal row missing gives "seal"."""
    w = mk(seal_rows=lambda rows: [r for r in rows if r[1] != "t2_assessment.json"], assessment_over=_status("assessed"))
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "seal")


def test_te_guard_t2_json_unreadable_comes_before_the_assessments(mk):
    """Item 2: the assessment's "cannot be read" comes "right after `t2.json`'s": both absent gives a "cannot be read" naming `t2.json` first."""
    w = mk()
    (w.extract / "t2.json").unlink()
    drop_assessment(w)
    before = B.tree_state(w.tmp)
    out = run(w)
    refused(w, out, before, "cannot be read")
    assert "t2.json" in out.err and "t2_assessment.json" not in out.err.replace("t2.json", "")


# ---- the same checks on the module function (`releases.assessment(extract, t2, measure_names, files)`)
def _unit_world(tmp_path, kind: str):
    """A folder holding the assessment of a world "N" (no discrepancy) or "D" (P1 refuted, P3 indeterminate) over C attempts k04 and k05, the
    bytes of its `t2.json`, the names a measure may take, and the empty `files`."""
    ins = {"k04": B.instrument_of(4), "k05": B.instrument_of(5)}
    t2 = B.make_t2(ins, {"P1": "refuted", "P3": "indeterminate"} if kind == "D" else {})
    t2_bytes = B.dumps(t2)
    names = set(B.COLUMNS) | set(B.default_numbers(4, "C")) | {"output_tokens", "duplication_factor", "injected_by_category"}
    folder = tmp_path / "extract"
    B.write(folder / "t2.json", t2_bytes)
    return folder, t2, t2_bytes, names


def _write_case(folder, t2, t2_bytes, how, payload):
    asm = B.make_assessment(t2, B.sha(t2_bytes))
    if how == "bytes":
        data = payload
    else:
        asm = payload(asm) or asm
        data = B.dumps(asm)
    B.write(folder / "t2_assessment.json", data)


@pytest.mark.parametrize("kind", ["N", "D"])
def test_te_assessment_reads_and_returns_the_object_and_adds_the_file_read(tmp_path, kind):
    """Item 2, `releases.assessment`: the parsed object is returned (an empty dict is not), and `files` gains `extract/t2_assessment.json` with
    the SHA-256 of the bytes read."""
    folder, t2, t2_bytes, names = _unit_world(tmp_path, kind)
    _write_case(folder, t2, t2_bytes, "edit", lambda a: None)
    files: dict = {}
    got = releases.assessment(folder, t2_bytes, names, files)
    want = T4.read_json(folder / "t2_assessment.json")
    assert got == want and want["status"] == ("assessed" if kind == "D" else "no discrepancies")
    assert files == {"extract/t2_assessment.json": sha((folder / "t2_assessment.json").read_bytes())}


def test_te_assessment_with_no_file_raises_cannot_be_read(tmp_path):
    """Item 2, `releases.assessment`: no file is not "no discrepancies": Refused ("cannot be read")."""
    folder, t2, t2_bytes, names = _unit_world(tmp_path, "N")
    with pytest.raises(Refused, match="cannot be read"):
        releases.assessment(folder, t2_bytes, names, {})


@pytest.mark.parametrize("name,world,how,payload", [pytest.param(*c, id=c[0]) for c in ASSESSMENT_CASES])
def test_te_assessment_raises_assessment_for_each_content_refusal(tmp_path, name, world, how, payload):
    """Item 2, `releases.assessment`: each content refusal of the list above raises Refused ("assessment") from the module function."""
    folder, t2, t2_bytes, names = _unit_world(tmp_path, world)
    _write_case(folder, t2, t2_bytes, how, payload)
    with pytest.raises(Refused, match="assessment"):
        releases.assessment(folder, t2_bytes, names, {})


# ====================================================================================================== item 3: the outputs of `instrument`
FILE_INDICATOR = {**{n: "T1" for n in T4.INSTRUMENT_FILES if n.startswith("t1")}, **{n: "T2" for n in T4.INSTRUMENT_FILES if n.startswith("t2")},
                  **{n: "T7" for n in T4.INSTRUMENT_FILES if n.startswith("t7")}}


@pytest.mark.parametrize("which", ["base", "disc", "flow", "t2r"])
def test_te_instrument_writes_exactly_the_files_of_item_3(request, which):
    """Item 3: beside `inputs.json`, `t1.csv`, `t1_attempts.csv`, `t1_gaps.csv`, `t1_unknown.csv`, `t1_tokens.csv`, `t1_h3.csv`, `t2.csv`,
    `t2_runs.csv`, `t2_timing.csv`, `t2_cost.csv`, `t2_assessment.csv`, `t7.csv`, `t7_cross.csv`, `t7_disagreements.csv`, `t7_sample.csv`: sixteen
    files and nothing else, in each of the four worlds (the files exist even when a table has no row)."""
    ran = request.getfixturevalue(which)
    folder = ran.folder()
    assert sorted(p.name for p in folder.iterdir()) == T4.INSTRUMENT_FILES
    assert ran.w.written(ran.a) == [folder.name]


@pytest.mark.parametrize("which", ["base", "flow"])
def test_te_every_table_is_a_canonical_csv_with_its_level_and_an_empty_date_first(request, which):
    """Item 3: UTF-8, LF, `csv.writer(lineterminator="\\n")`, a header, the first two columns `level` and `decision_date`; `label("T1")`, `"T2"`
    and `"T7"` are instrument diagnostic with no date (not post-registration): every row of the t1, t2 and t7 files says so."""
    folder = request.getfixturevalue(which).folder()
    names = [n for n in T4.INSTRUMENT_FILES if n != "inputs.json"]
    assert len(names) == 15
    for name in names:
        header, rows = T.read_table(folder / name)
        assert header[:2] == ["level", "decision_date"], name
        assert all(r[0] == DIAG and r[1] == "" for r in rows), name


def test_te_instrument_lists_the_files_it_read_with_their_sha256(flow):
    """Item 3: the files read added for `instrument`: `runs/<key>/run.json` for every attempt that has a (readable) one, failed ones included, and
    `keys/agreement.json`; and item 2's `extract/t2_assessment.json`; each with the SHA-256 of the file. A key with no `run.json` is not listed
    (nothing was read). `gate.csv` is not read."""
    w, folder = flow.w, flow.folder()
    files = inputs_of(folder)["files"]
    assert files.get("keys/agreement.json") == sha((w.keys / "agreement.json").read_bytes())
    assert files.get("extract/t2_assessment.json") == sha((w.extract / "t2_assessment.json").read_bytes())
    for line in w.lines:
        path = w.runs / line["key"] / "run.json"
        name = f"runs/{line['key']}/run.json"
        if T4.run_json_state(flow.flow, line["key"]):
            assert files.get(name) == sha(path.read_bytes()), name
        if not path.exists():
            assert name not in files, name
    assert "runs/k02x/run.json" in files and f"runs/{T4.key(flow.flow.row(11, 'C'))}b/run.json" in files
    assert not any(n.endswith("gate.csv") for n in files)
    protocol = files.get("S1/protocol/PROTOCOL.md")
    assert protocol is None or protocol == sha(B.git_show(w.repo, "protocol/PROTOCOL.md"))


def test_te_a_failed_attempts_run_json_does_not_enter_the_version_segments(flow):
    """Item 3 with R4: k02x's `run.json` records another model and client version and is read for T1's listing, but the segment of `inputs.json`
    is still the valid attempts' (one segment)."""
    folder = flow.folder()
    assert inputs_of(folder)["segment"] == {"model": B.MODEL, "client_version": B.CLIENT_VERSION}
    rows = table(folder, "t1_attempts.csv", T4.T1_ATTEMPTS_COLUMNS)
    k02x = next(r for r in rows if r["key"] == "k02x")
    assert (k02x["model"], k02x["client_version"]) == ("model-of-a-failed-attempt", "0.0.1")


def test_te_instrument_is_the_same_bytes_in_two_runs_i2(flow):
    """I2, section 9 item 10: the same inputs give the same bytes: every one of the sixteen files of two runs into two roots, `inputs.json` too."""
    a, b = flow.folder(0), flow.folder(1)
    assert sorted(p.name for p in a.iterdir()) == T4.INSTRUMENT_FILES == sorted(p.name for p in b.iterdir())
    for name in T4.INSTRUMENT_FILES:
        assert (a / name).read_bytes() == (b / name).read_bytes(), name


def test_te_i1_instrument_leaves_every_input_unchanged(mk):
    """I1: the study, the five releases and the roots have the same bytes, names and links after `instrument`, which wrote its sixteen files."""
    w = mk()
    before = B.tree_state(*w.input_roots())
    folder = accepted(w, run(w))
    assert B.tree_state(*w.input_roots()) == before
    assert sorted(p.name for p in folder.iterdir()) == T4.INSTRUMENT_FILES


def test_te_guard_m1_the_locks_are_checked_before_agreement_json_is_read(mk):
    """Guard of M1: `instrument` is refused before both locks hold, as the earlier cycles test it: with lock 2's package changed and
    `agreement.json` unreadable, the reason is the lock (the T7 checks do not come first). Passes at the skeleton, which reads no agreement.json."""
    w = mk()
    p = w.review / "pass2" / "form.csv"
    p.chmod(0o644)
    p.write_bytes(p.read_bytes() + b"item2a,y,yes,evidence.md:1,,\n")
    (w.keys / "agreement.json").write_bytes(b"{not json")
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "lock 2 does not hold")


def test_te_a_refusal_of_the_t7_checks_leaves_nothing_in_the_results_root(mk):
    """I1: a refusal leaves nothing: with `agreement.json` unparseable the refusal is "agreement" and the results root stays empty (no
    temporary folder left)."""
    w = mk()
    (w.keys / "agreement.json").write_bytes(b"{not json")
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "agreement")
    assert w.written() == []


# ====================================================================================================== item 4: T1
def t1_rows(flow) -> dict:
    rows = table(flow.folder(), "t1.csv", T4.T1_COLUMNS)
    return {r["condition"]: r for r in rows}


def test_te_t1_has_one_row_per_condition_in_the_frozen_order(flow):
    """Item 4: `t1.csv`, one row per condition, in the frozen `CONDITIONS` order (A, B-hook, B-md, C), each with the level of T1."""
    rows = table(flow.folder(), "t1.csv", T4.T1_COLUMNS)
    assert [r["condition"] for r in rows] == ["A", "B-hook", "B-md", "C"]
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


@pytest.mark.parametrize("condition", ["A", "B-hook", "B-md", "C"])
def test_te_t1_counts_of_each_condition_are_the_hand_counts(flow, condition):
    """Item 4: every column of `t1.csv`'s row of a condition against the hand count of `flow_world` (its docstring lists the attempts): rows,
    attempts (index lines), retries (attempts − rows with an attempt), valid rows, invalid rows, `valid_fraction` (a Fraction written as
    `describe.text` does), `below_minimum`, each `failure_N`, `limit_with_api_errors`, `cut_short` (failed attempts by the index's `outcome`),
    `agent_failures`, `unknown_runs`, `token_check_failures`."""
    row = t1_rows(flow)[condition]
    for name, want in T4.FLOW_T1[condition].items():
        assert row[name] == want, (condition, name, row[name], want)


def test_te_t1_below_minimum_is_yes_below_16_valid_rows_and_no_at_16(flow):
    """Item 4: `below_minimum` is `yes` when valid rows < 16: 15 valid rows (A) and 14 (B-md) are `yes`, 16 (B-hook, C) is `no`."""
    rows = t1_rows(flow)
    assert {c: (r["valid_rows"], r["below_minimum"]) for c, r in rows.items()} == {
        "A": ("15", "yes"), "B-hook": ("16", "no"), "B-md": ("14", "yes"), "C": ("16", "no")}


def test_te_t1_a_row_with_three_failed_attempts_is_invalid_and_each_attempt_is_counted(flow):
    """Item 4 with R2: the three rows with three failed attempts (A block 3; B-md blocks 2 and 7) are invalid rows (`valid` rows 15 and 14), their
    attempts counted among `attempts` and by outcome (`failure_1` twice and `failure_5` for A; `failure_2` three times, `limit_with_api_errors`
    twice and `failure_6` for B-md, whose `failure_3` is row 2's k02x)."""
    rows = t1_rows(flow)
    assert (rows["A"]["invalid_rows"], rows["A"]["failure_1"], rows["A"]["failure_5"]) == ("1", "2", "1")
    assert (rows["B-md"]["invalid_rows"], rows["B-md"]["failure_2"], rows["B-md"]["limit_with_api_errors"], rows["B-md"]["failure_6"],
            rows["B-md"]["failure_3"]) == ("2", "3", "2", "1", "1")


def test_te_t1_a_cut_short_attempt_is_counted_apart_from_the_failures(flow):
    """Item 4: `cut_short` counts the index lines whose `outcome` is `cut short` (B-hook block 4's first attempt, which has no `run.json`) and no
    `failure_N` counts it."""
    rows = t1_rows(flow)
    assert rows["B-hook"]["cut_short"] == "1" and all(rows["B-hook"][f"failure_{n}"] == "0" for n in range(1, 8))
    assert sum(int(r["cut_short"]) for r in rows.values()) == 1


def test_te_t1_attempts_lists_every_index_line_in_the_indexs_order(flow):
    """Item 4: `t1_attempts.csv`, every index line in the index's order with `key`, `row`, `block`, `position`, `condition`, `attempt` and `outcome`
    as the index has them (61 valid attempts and 13 others: 74 lines).
    CHANGED in green: the count was 77 (64 + 13); the world's own lines are 61 + 13 = 74."""
    w = flow.w
    rows = table(flow.folder(), "t1_attempts.csv", T4.T1_ATTEMPTS_COLUMNS)
    assert len(rows) == len(w.lines) == 74
    assert only(rows, "key", "row", "block", "position", "condition", "attempt", "outcome") == [
        {k: line[k] for k in ("key", "row", "block", "position", "condition", "attempt", "outcome")} for line in w.lines]
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t1_attempts_gives_run_jsons_outcome_model_and_client_version_or_unavailable_with_a_cause(flow):
    """Item 4 and item 3: a readable `run.json` gives `run_outcome`, `model` and `client_version` (valid ones: `valid`, the model, the client;
    k02x's and the C failure's their own) and an empty `cause`; a failed attempt with no `run.json` (the invalid rows' attempts, the cut-short
    one) or an unreadable one (A block 5's failed attempt holds text that is not JSON) gives `unavailable` in the three fields and a cause."""
    rows = table(flow.folder(), "t1_attempts.csv", T4.T1_ATTEMPTS_COLUMNS)
    seen = {"readable": 0, "unavailable": 0}
    for r in rows:
        state = T4.run_json_state(flow.flow, r["key"])
        if state:
            assert (r["run_outcome"], r["model"], r["client_version"], r["cause"]) == (*state, ""), r
            seen["readable"] += 1
        else:
            assert (r["run_outcome"], r["model"], r["client_version"]) == ("unavailable",) * 3, r
            assert r["cause"] != "", r
            seen["unavailable"] += 1
    assert seen == {"readable": 64 - 3 + 2, "unavailable": 74 - (64 - 3 + 2)}, seen     # CHANGED in green: 74 lines, not 77
    cut = next(r for r in rows if r["outcome"] == "cut short")
    assert cut["run_outcome"] == "unavailable"


def test_te_guard_t1_a_failed_attempt_with_no_run_json_is_no_refusal(flow):
    """Item 3: "a failed attempt's missing or unreadable `run.json` is no refusal": the world has such attempts (the nine of the three invalid
    rows, the cut-short one, one unreadable) and was accepted."""
    w = flow.w
    missing = [l["key"] for l in w.lines if not (w.runs / l["key"] / "run.json").exists()]
    assert len(missing) == 10
    flow.folder()


def test_te_t1_gaps_lists_every_gap_of_every_valid_attempt_in_schedule_order(flow):
    """Item 4: `t1_gaps.csv`, every entry of every valid attempt's `gaps` (the unknown ones and B-hook block 6's, which is not unknown), attempts in
    schedule order and each attempt's gaps as listed: `before`, `after`, `where`, `counts_as`, `why`, `measures` space-joined (empty for none)."""
    f = flow.flow
    rows = table(flow.folder(), "t1_gaps.csv", T4.T1_GAPS_COLUMNS)
    want = []
    for (block, cond), gaps in sorted(T4.FLOW_GAPS.items(), key=lambda kv: f.row(*kv[0])):
        for g in gaps:
            want.append((f.key(block, cond), str(f.row(block, cond)), cond, str(g["before"]), str(g["after"]), g["where"], g["counts_as"], g["why"],
                         " ".join(g["measures"]), g["lost"]))
    assert len(rows) == len(want) == 6          # CHANGED in green: FLOW_GAPS holds six gaps, not seven
    for r, (k, row, cond, before, after, where, counts, why, measures, lost) in zip(rows, want):
        assert (r["key"], r["row"], r["condition"], r["before"], r["after"]) == (k, row, cond, before, after)
        assert (r["where"], r["counts_as"], r["why"], r["measures"]) == (where, counts, why, measures)
        # item 4 says "as listed" of a list of lost numbers: its count or the numbers joined by spaces are both readings of it
        assert r["lost"] in (str(len(lost)), " ".join(str(n) for n in lost)), r
    assert {r["where"] for r in rows} == {"before", "after", "across the end", "inside"}
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t1_unknown_lists_the_unknown_attempts_with_their_reasons_and_inside_gaps(flow):
    """Item 4: `t1_unknown.csv`, every valid attempt whose `unknown` is true in schedule order (C block 1, A block 9, C block 12; B-hook block 6
    with a gap is not): `reasons` the `unknown_reasons` joined by `; `, `inside_gaps` the number of its gaps whose `counts_as` is `inside` (two
    for C block 1, whose third gap is `before`; one each for the others, an `across the end` gap counting)."""
    f = flow.flow
    rows = table(flow.folder(), "t1_unknown.csv", T4.T1_UNKNOWN_COLUMNS)
    order = sorted(T4.FLOW_UNKNOWN_REASONS, key=lambda bc: f.row(*bc))
    assert len(rows) == 3
    assert [(r["key"], r["row"], r["condition"]) for r in rows] == [(f.key(b, c), str(f.row(b, c)), c) for b, c in order]
    assert [r["reasons"] for r in rows] == ["; ".join(T4.FLOW_UNKNOWN_REASONS[bc]) for bc in order]
    assert [r["inside_gaps"] for r in rows] == [str(sum(1 for g in T4.FLOW_GAPS[bc] if g["counts_as"] == "inside")) for bc in order]
    assert sorted(r["inside_gaps"] for r in rows) == ["1", "1", "1"]     # CHANGED in green: each of FLOW_GAPS' unknown attempts has one inside gap


def test_te_t1_tokens_lists_the_failed_token_checks_with_both_totals_and_unavailable_for_a_null_result(flow):
    """Item 4: `t1_tokens.csv`, every valid attempt whose `output_tokens` `check` is `failed`, in schedule order (B-hook block 6, C block 13, B-md
    block 14): `cause`, `record_sum`, and `result`, `unavailable` when null (B-md block 14 has no result line)."""
    f = flow.flow
    rows = table(flow.folder(), "t1_tokens.csv", T4.T1_TOKENS_COLUMNS)
    want = [((6, "B-hook"), "the record's sum 1900 differs from the result line's 2000", "1900", "2000"),
            ((13, "C"), "the record's sum 4000 differs from the result line's 4100", "4000", "4100"),
            ((14, "B-md"), "no result line in the stream", "3000", "unavailable")]
    want.sort(key=lambda t: f.row(*t[0]))
    assert [(r["key"], r["row"], r["condition"], r["cause"], r["record_sum"], r["result"]) for r in rows] == [
        (f.key(b, c), str(f.row(b, c)), c, cause, rs, res) for (b, c), cause, rs, res in want]


def test_te_t1_h3_lists_the_missing_blocks_of_the_h3_comparison_as_f3_finds_them(flow):
    """Item 4: `t1_h3.csv`, the missing blocks of the H3 comparison (C minus B-hook, `output_tokens`) in F3's order and with F3's causes: block 6
    (B-hook's tokens unknown: `second value unknown`) and block 13 (C's: `first value unknown`)."""
    rows = table(flow.folder(), "t1_h3.csv", T4.T1_H3_COLUMNS)
    assert only(rows, "block", "cause") == [{"block": "6", "cause": "second value unknown"}, {"block": "13", "cause": "first value unknown"}]
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t1_h3_with_none_missing_is_one_row_with_an_empty_block_and_none_missing(base):
    """Item 4: with no block missing for H3 (the default world) one row, `block` empty, `cause` `none missing`."""
    rows = table(base.folder(), "t1_h3.csv", T4.T1_H3_COLUMNS)
    assert only(rows, "block", "cause") == [{"block": "", "cause": "none missing"}]


def test_te_t1_h3_names_an_invalid_row_as_f3_does(t2r):
    """Item 4: in the six-block world C's block 4 row (row 15) is invalid: block 4 is missing with the cause `first row invalid`, nothing else."""
    rows = table(t2r.folder(), "t1_h3.csv", T4.T1_H3_COLUMNS)
    assert only(rows, "block", "cause") == [{"block": "4", "cause": "first row invalid"}]


def test_te_t1_without_gaps_unknowns_or_token_failures_writes_header_only_files(base):
    """Item 4: the default world has no gap, no unknown attempt and no failed token check: the three files hold their header and no row."""
    folder = base.folder()
    assert table(folder, "t1_gaps.csv", T4.T1_GAPS_COLUMNS) == []
    assert table(folder, "t1_unknown.csv", T4.T1_UNKNOWN_COLUMNS) == []
    assert table(folder, "t1_tokens.csv", T4.T1_TOKENS_COLUMNS) == []


def test_te_t1_default_world_counts(base):
    """Item 4 on the eight-row default world: every condition has two scheduled rows; row 2's k02x (failure 3) is B-md's only failed attempt, so
    B-md has 3 attempts and 1 retry; the others have 2 attempts and none; all valid, `valid_fraction` 1, `below_minimum` `yes` (2 < 16)."""
    rows = t1_rows(base)
    for c in ("A", "B-hook", "C"):
        assert (rows[c]["scheduled_rows"], rows[c]["attempts"], rows[c]["retries"], rows[c]["valid_rows"], rows[c]["invalid_rows"]) == (
            "2", "2", "0", "2", "0")
    assert (rows["B-md"]["attempts"], rows["B-md"]["retries"], rows["B-md"]["failure_3"]) == ("3", "1", "1")
    assert all(r["valid_fraction"] == "1" and r["below_minimum"] == "yes" for r in rows.values())
    assert all(r[f"failure_{n}"] == "0" for r in rows.values() for n in (1, 2, 4, 5, 6, 7))


def test_te_t1_a_row_with_three_failed_attempts_in_the_default_world_is_listed_and_never_a_measure(mk):
    """Acceptance criterion 1: row 8 (B-hook) with three failed attempts and no valid one: accepted; T1 lists its three attempts (failure 2, 3 and
    4) with `unavailable` run fields, counts one invalid row of B-hook and 4 attempts (the three and row 1's)."""
    w = mk(invalid_row=8)
    folder = accepted(w, run(w))
    attempts = [r for r in table(folder, "t1_attempts.csv", T4.T1_ATTEMPTS_COLUMNS) if r["row"] == "8"]
    assert [(r["key"], r["outcome"], r["run_outcome"]) for r in attempts] == [
        ("k08-f1", "failure 2", "unavailable"), ("k08-f2", "failure 3", "unavailable"), ("k08-f3", "failure 4", "unavailable")]
    row = {r["condition"]: r for r in table(folder, "t1.csv", T4.T1_COLUMNS)}["B-hook"]
    assert (row["scheduled_rows"], row["attempts"], row["retries"], row["valid_rows"], row["invalid_rows"], row["valid_fraction"]) == (
        "2", "4", "2", "1", "1", "0.5")
    assert (row["failure_2"], row["failure_3"], row["failure_4"]) == ("1", "1", "1")
    assert not any("k08" in name for name in inputs_of(folder)["files"])


# ---- T1's H3 function on F3's rows
def _h3_rows():
    comp = f"C {B.MINUS} B-hook"
    return [
        {"comparison": comp, "block": "1", "first_row": "4", "second_row": "1", "first_value": "600", "second_value": "200", "difference": "400",
         "status": "pair", "cause": ""},
        {"comparison": comp, "block": "5", "first_row": "17", "second_row": "18", "first_value": "", "second_value": "", "difference": "",
         "status": "missing", "cause": "first value unknown; second value unknown"},
        {"comparison": comp, "block": "2", "first_row": "5", "second_row": "8", "first_value": "", "second_value": "", "difference": "",
         "status": "missing", "cause": "first row invalid"}]


def test_te_t1_h3_unit_gives_the_missing_blocks_with_their_causes_in_the_given_order(fm):
    """Item 4, `instrument.t1_h3(f3_rows, matrix, label)` over the H3 comparison's F3 rows: one row per `missing` row, `block` and `cause` as F3
    wrote them, in the order given, the label of `T1` first; the pair is not listed."""
    got = [txt(r) for r in instrument.t1_h3(_h3_rows(), fm, stub_label)]
    assert got == [{"level": "level of T1", "decision_date": "date of T1", "block": "5", "cause": "first value unknown; second value unknown"},
                   {"level": "level of T1", "decision_date": "date of T1", "block": "2", "cause": "first row invalid"}]


def test_te_t1_h3_unit_with_no_missing_block_is_one_none_missing_row(fm):
    """Item 4, `instrument.t1_h3`: no missing row gives one row with `block` empty and `cause` `none missing`."""
    got = [txt(r) for r in instrument.t1_h3(_h3_rows()[:1], fm, stub_label)]
    assert got == [{"level": "level of T1", "decision_date": "date of T1", "block": "", "cause": "none missing"}]


# ====================================================================================================== item 5: T2
def t2_json(ran) -> dict:
    return T4.read_json(ran.w.extract / "t2.json")


def test_te_t2_csv_has_one_row_per_property_in_t2_jsons_order_with_the_counts_of_its_evidence(t2r):
    """Item 5: `t2.csv`, one row per entry of `t2.json`'s `properties` in its order (the 17 of extract's PROPERTIES): `class`, `assessment`
    (`not applicable` when null), `basis`, `runs` (the count of `t2.json`'s `runs`: 5), `potential` and `verified` (guarantees only), the counts
    of `counterexamples`, `unverified_counterexamples` and `missing`, `events` (descriptive and declared limits only), `interpretation` as
    `t2.json` has it, `anchor`; all against `T4.t2_expected_rows` (the same rule written by hand over the file the world wrote)."""
    rows = table(t2r.folder(), "t2.csv", T4.T2_COLUMNS)
    want = T4.t2_expected_rows(t2_json(t2r))
    assert [r["property"] for r in rows] == list(B.PROPERTIES) and len(rows) == 17
    for r, w in zip(rows, want):
        assert (r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL
        for k, v in w.items():
            if k == "anchor" and r["property"] == "unlisted path":
                assert norm(r[k]) == norm(v), (r["property"], r[k])
            else:
                assert r[k] == v, (r["property"], k, r[k], v)


def test_te_t2_csv_hand_values_of_the_world(t2r):
    """Item 5, by hand from the world's evidence (rows 4, 5, 10, 17, 23 each with potential row + i and verified row + i − 1 for the i-th
    guarantee): P1 potential 59, verified 54, one counterexample (c7), refuted; P3 69 and 64, one key missing, indeterminate; P5 not exercised and
    its interpretation empty (CHANGED in cycle 5: null in `t2.json`); U1..U4 have 5, 10, 15, 20 events (1, 2, 3, 4 per run); receipt timing 15, cost 10, start-up 5,
    injections 20 events with one key missing; guarantees have `events` `not applicable`, others `potential`... `not applicable`."""
    by = {r["property"]: r for r in table(t2r.folder(), "t2.csv", T4.T2_COLUMNS)}
    p1 = by["P1"]
    assert (p1["class"], p1["assessment"], p1["basis"], p1["runs"], p1["potential"], p1["verified"], p1["counterexamples"],
            p1["unverified_counterexamples"], p1["missing"], p1["events"]) == ("guarantee", "refuted", "automatic", "5", "59", "54", "1", "0", "0", NA)
    p3 = by["P3"]
    assert (p3["assessment"], p3["potential"], p3["verified"], p3["counterexamples"], p3["missing"]) == ("indeterminate", "69", "64", "0", "1")
    assert by["P5"]["assessment"] == "not exercised" and by["P5"]["interpretation"] == ""      # CHANGED in cycle 5: t2.json's interpretation is null (item 1)
    assert by["P2"]["assessment"] == "no counterexample observed" and by["P2"]["interpretation"] == ""
    for name, events in (("U1", "5"), ("U2", "10"), ("U3", "15"), ("U4", "20"), ("receipt timing", "15"), ("hook and validator cost", "10"),
                         ("start-up", "5"), ("injections", "20")):
        r = by[name]
        assert (r["events"], r["assessment"], r["potential"], r["verified"], r["counterexamples"], r["unverified_counterexamples"]) == (
            events, NA, NA, NA, NA, NA), name
    assert by["injections"]["missing"] == "1" and by["U1"]["class"] == "declared limit" and by["start-up"]["class"] == "descriptive"


def test_te_t2_csv_copies_the_automatic_assessment_and_never_fills_the_interpretation(t2r):
    """Item 5 ("an automatic assessment never altered, `interpretation` never filled"): the discrepancies' `interpretation` is empty in `t2.csv`
    (the author's text lives in `t2_assessment.json`, which has one for each), `basis` stays `automatic`, and the assessment words are
    `t2.json`'s: `refuted`, `indeterminate`, `not exercised`, `no counterexample observed` for the guarantees, `not applicable` for the rest."""
    folder = t2r.folder()
    by = {r["property"]: r for r in table(folder, "t2.csv", T4.T2_COLUMNS)}
    assert by["P1"]["interpretation"] == "" == by["P3"]["interpretation"]
    assert {r["basis"] for r in by.values()} == {"automatic"}
    assert {r["assessment"] for r in by.values()} == {"refuted", "indeterminate", "not exercised", "no counterexample observed", NA}
    assert all(r["assessment"] == NA for n, r in by.items() if n not in B.GUARANTEES)
    assert all(T4.read_json(t2r.w.extract / "t2_assessment.json")["discrepancies"][i]["interpretation"] for i in (0, 1))


@pytest.mark.parametrize("which", ["base", "disc"])
def test_te_t2_csv_anchors_are_sevens_lines_verbatim_from_the_protocol_at_head(request, which):
    """Item 5, M11: `anchor` is §7's line for the property, verbatim from HEAD's `protocol/PROTOCOL.md`: `P1`-`P5` and `U1`-`U4` their table row as
    written (`| P1 | … |`); `gate decisions` the `| Writes |` row; `protected state` the `| Protected state |` row; `commit record` the `| Record |`
    row; `hook and validator cost` and `start-up` the `| Time |` row; `injections` the `| Tokens |` row; `unlisted path` the sentence (the protocol
    wraps it over lines: it is compared with its whitespace normalised); `receipt timing` `not applicable`."""
    ran = request.getfixturevalue(which)
    protocol = B.git_show(ran.w.repo, "protocol/PROTOCOL.md").decode("utf-8")
    by = {r["property"]: r["anchor"] for r in table(ran.folder(), "t2.csv", T4.T2_COLUMNS)}
    for name, row in B.ANCHOR_ROWS.items():
        assert by[name] == row and row in protocol.splitlines(), name
    assert norm(by["unlisted path"]) == B.UNLISTED_SENTENCE and B.UNLISTED_SENTENCE in norm(protocol)
    assert by["receipt timing"] == NA
    assert by["P1"].startswith("| P1 |") and by["gate decisions"].startswith("| Writes |") and by["start-up"].startswith("| Time |")


def test_te_anchors_function_gives_each_line_from_the_protocol_text():
    """Item 5, `instrument.anchors(protocol)`: with a protocol holding every line it returns the property → line mapping of M11 (table rows
    exactly; the sentence with whitespace normalised; `receipt timing` none or `not applicable`)."""
    got = instrument.anchors(B.PROTOCOL_TEXT.decode("utf-8"))
    assert isinstance(got, dict) and got, "no anchors returned"
    for name, row in B.ANCHOR_ROWS.items():
        assert got.get(name) == row, name
    assert norm(got.get("unlisted path") or "") == B.UNLISTED_SENTENCE
    assert got.get("receipt timing") in (None, NA)


def _without_line(text: str, line: str) -> str:
    assert line in text.splitlines()
    return "".join(l for l in text.splitlines(keepends=True) if l.rstrip("\n") != line)


# every distinct anchor: the rows (the Time row serves two properties) and the sentence
ANCHOR_CASES = [(name, B.ANCHOR_ROWS[name]) for name in ("P1", "P2", "P3", "P4", "P5", "U1", "U2", "U3", "U4", "gate decisions", "protected state",
                                                         "commit record", "start-up", "injections")] + [("unlisted path", B.UNLISTED_SENTENCE)]


def _break(protocol: str, anchor: str) -> str:
    if anchor == B.UNLISTED_SENTENCE:
        assert "what the kit does not declare uncovered" in protocol
        return protocol.replace("what the kit does not declare uncovered", "what the kit declares covered")
    return _without_line(protocol, anchor)


@pytest.mark.parametrize("name,anchor", ANCHOR_CASES, ids=[c[0] for c in ANCHOR_CASES])
def test_te_anchors_function_refuses_a_protocol_without_the_line(name, anchor):
    """Item 5, M11: a line not found in the protocol is a refusal, `instrument.anchors` raises Refused ("anchor"): one case per anchor (the Time
    row stands for `hook and validator cost` and `start-up`)."""
    with pytest.raises(Refused, match="anchor"):
        instrument.anchors(_break(B.PROTOCOL_TEXT.decode("utf-8"), anchor))


@pytest.mark.parametrize("name,anchor", ANCHOR_CASES, ids=[c[0] for c in ANCHOR_CASES])
def test_te_a_study_whose_protocol_lacks_a_line_is_refused_before_writing(mk, name, anchor):
    """Item 5, M11, end to end: HEAD's protocol (committed, so the study is clean) lacks one anchor: exit 2, "anchor", nothing written."""
    w = mk()
    p = w.repo / "protocol" / "PROTOCOL.md"
    p.write_text(_break(p.read_text(encoding="utf-8"), anchor), encoding="utf-8")
    B.commit_all(w.repo, "protocol without one line")
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "anchor")
    assert w.written() == []


def test_te_a_study_whose_protocol_lacks_the_time_row_is_refused(mk):
    """Item 5, M11: the `| Time |` row serves `hook and validator cost` and `start-up`; without it the run is refused ("anchor")."""
    w = mk()
    p = w.repo / "protocol" / "PROTOCOL.md"
    p.write_text(_without_line(p.read_text(encoding="utf-8"), B.TIME_ROW), encoding="utf-8")
    B.commit_all(w.repo, "protocol without the Time row")
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "anchor")


def test_te_t2_runs_has_a_row_per_valid_c_attempt_and_property_in_schedule_and_properties_order(t2r):
    """Item 5: `t2_runs.csv`, per valid C attempt (schedule order: k04, k05, k10, k17, k23; row 15's invalid C row has none) and property in
    PROPERTIES' order, from its `extract.json`'s `instrument`: `class`, `potential`, `verified`, `counterexamples` and
    `unverified_counterexamples` space-joined ids, `events` a count, `limits` joined by `; `, `not applicable` where the class lacks the
    field. 5 × 17 = 85 rows."""
    rows = table(t2r.folder(), "t2_runs.csv", T4.T2_RUNS_COLUMNS)
    want = T4.t2_runs_expected(t2r.w, [4, 5, 10, 17, 23])
    assert len(rows) == len(want) == 85
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)
    for r, w in zip(rows, want):
        for k, v in w.items():
            assert r[k] == v, (r["key"], r["property"], k, r[k], v)
    assert [r["key"] for r in rows[::17]] == ["k04", "k05", "k10", "k17", "k23"]
    assert [r["property"] for r in rows[:17]] == list(B.PROPERTIES)


def test_te_t2_runs_hand_values(t2r):
    """Item 5, by hand: k10's P1 has potential 10, verified 9 and the counterexample `c7`; k17's P3 the limit `1 gaps`; k23's injections the limit
    `2 injections with an unavailable measure`; U2 of k05 has 2 events; a guarantee's `events` is `not applicable`, a limit's `potential`
    too; an empty list of ids is empty."""
    by = {(r["key"], r["property"]): r for r in table(t2r.folder(), "t2_runs.csv", T4.T2_RUNS_COLUMNS)}
    r = by[("k10", "P1")]
    assert (r["row"], r["class"], r["potential"], r["verified"], r["counterexamples"], r["unverified_counterexamples"], r["events"],
            r["limits"]) == ("10", "guarantee", "10", "9", "c7", "", NA, "")
    assert by[("k17", "P3")]["limits"] == "1 gaps"
    assert by[("k23", "injections")]["limits"] == "2 injections with an unavailable measure"
    u2 = by[("k05", "U2")]
    assert (u2["class"], u2["events"], u2["potential"], u2["verified"], u2["counterexamples"]) == ("declared limit", "2", NA, NA, NA)
    assert by[("k04", "receipt timing")]["class"] == "descriptive"


def test_te_t2_timing_has_a_row_per_receipt_age_over_900_then_per_expiry_denial_then_the_two_unavailable_kinds(t2r):
    """Item 5: `t2_timing.csv`, from `t2.json`'s `receipt timing` evidence: a row per pair of `ages_over_900` (`kind` `receipt age over 900 s`:
    k04 c3, k10 c1, k10 c9) then of `denials_consistent_with_expiry` (`denial consistent with expiry`: k10 c9), then `apparently expired
    permission` and `policy discrepancy`, each with `key` `unavailable`, `call` empty and `cause` `no producer records them`."""
    rows = table(t2r.folder(), "t2_timing.csv", T4.T2_TIMING_COLUMNS)
    assert only(rows, "kind", "key", "call", "cause") == [
        {"kind": "receipt age over 900 s", "key": "k04", "call": "c3", "cause": ""},
        {"kind": "receipt age over 900 s", "key": "k10", "call": "c1", "cause": ""},
        {"kind": "receipt age over 900 s", "key": "k10", "call": "c9", "cause": ""},
        {"kind": "denial consistent with expiry", "key": "k10", "call": "c9", "cause": ""},
        {"kind": "apparently expired permission", "key": "unavailable", "call": "", "cause": "no producer records them"},
        {"kind": "policy discrepancy", "key": "unavailable", "call": "", "cause": "no producer records them"}]
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t2_timing_with_no_pairs_has_the_two_unavailable_rows_only(base):
    """Item 5: with no age over 900 s and no denial (the default world) the two `unavailable` rows alone."""
    rows = table(base.folder(), "t2_timing.csv", T4.T2_TIMING_COLUMNS)
    assert only(rows, "kind", "key", "call", "cause") == [
        {"kind": "apparently expired permission", "key": "unavailable", "call": "", "cause": "no producer records them"},
        {"kind": "policy discrepancy", "key": "unavailable", "call": "", "cause": "no producer records them"}]


def test_te_t2_cost_is_describe_numeric_over_every_valid_c_attempts_values_with_the_published_median(t2r):
    """Item 5: `t2_cost.csv`, one row: `describe.numeric` over the `values` of every valid C attempt's `hook and validator cost` (k04 400 450; k05
    500 550; k10 1000 1050; k17 none; k23 2300, one missing, 2350): n 8, missing 1, median (550 + 1000)/2 = 775, Q1 at rank 1.75: 450 + .75·50
    = 487.5, Q3 at rank 5.25: 1050 + .25·1250 = 1362.5, min 400, max 2350, and `published_median_ms` 1875."""
    rows = table(t2r.folder(), "t2_cost.csv", T4.T2_COST_COLUMNS)
    assert only(rows, "level", "decision_date", "n", "missing", "median", "q1", "q3", "min", "max", "published_median_ms") == [
        {"level": DIAG, "decision_date": "", "n": "8", "missing": "1", "median": "775", "q1": "487.5", "q3": "1362.5", "min": "400", "max": "2350",
         "published_median_ms": "1875"}]


def test_te_t2_cost_of_the_default_world(base):
    """Item 5 on the default world (C rows 4 and 5, values 400 450 and 500 550): n 4, missing 0, median 475, Q1 437.5, Q3 512.5."""
    rows = table(base.folder(), "t2_cost.csv", T4.T2_COST_COLUMNS)
    assert only(rows, "n", "missing", "median", "q1", "q3", "min", "max", "published_median_ms") == [
        {"n": "4", "missing": "0", "median": "475", "q1": "437.5", "q3": "512.5", "min": "400", "max": "550", "published_median_ms": "1875"}]


def test_te_t2_cost_with_no_value_is_unavailable_and_keeps_the_published_median(mk):
    """Item 5 and R8: no value known: n 0, missing 0 and the five statistics `unavailable`, never 0; `published_median_ms` still 1875."""
    over = {(k, "extract"): (lambda doc: doc["instrument"]["hook and validator cost"].update(values=[])) for k in ("k04", "k05")}
    w = mk(attempt_over=over)
    rows = table(accepted(w, run(w)), "t2_cost.csv", T4.T2_COST_COLUMNS)
    assert only(rows, "n", "missing", "median", "q1", "q3", "min", "max", "published_median_ms") == [
        {"n": "0", "missing": "0", "median": "unavailable", "q1": "unavailable", "q3": "unavailable", "min": "unavailable",
         "max": "unavailable", "published_median_ms": "1875"}]


def test_te_t2_assessment_csv_has_a_row_per_discrepancy_with_the_authors_text(disc):
    """Item 5: `t2_assessment.csv` from item 2's file: one row per discrepancy, `property`, `assessment`, `interpretation` as the author wrote it,
    `measures` and `attempts` space-joined, `status` `assessed`."""
    rows = table(disc.folder(), "t2_assessment.csv", T4.T2_ASSESSMENT_COLUMNS)
    assert only(rows, "property", "assessment", "interpretation", "measures", "attempts", "status") == [
        {"property": "P1", "assessment": "refuted", "interpretation": "The author's reading of P1.",
         "measures": "strict_compliance reasoning_tokens", "attempts": "k04", "status": "assessed"},
        {"property": "P3", "assessment": "indeterminate", "interpretation": "The author's reading of P3.",
         "measures": "strict_compliance reasoning_tokens", "attempts": "k04", "status": "assessed"}]
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t2_assessment_csv_joins_a_scope_of_several_and_keeps_an_empty_one_empty(mk):
    """Item 5: `measures` and `attempts` space-joined in the file's order (`reasoning_tokens displacement`, `k05 k04`); a scope of none stated gives
    an empty field, not `unavailable`."""
    def edit(asm):
        a, b = asm["discrepancies"]
        a.update(measures=[], attempts=[])
        b.update(measures=["reasoning_tokens", "displacement"], attempts=["k05", "k04"])
    w = mk(**T4.discrepancy_kwargs(), assessment_over=edit)
    rows = table(accepted(w, run(w)), "t2_assessment.csv", T4.T2_ASSESSMENT_COLUMNS)
    assert only(rows, "property", "measures", "attempts") == [
        {"property": "P1", "measures": "", "attempts": ""}, {"property": "P3", "measures": "reasoning_tokens displacement", "attempts": "k05 k04"}]


def test_te_t2_assessment_csv_with_no_discrepancy_is_one_row_that_records_the_absence(base):
    """Item 5: with none, one row with `status` `no discrepancies` and every other field empty: the absence is recorded, not an empty file."""
    rows = table(base.folder(), "t2_assessment.csv", T4.T2_ASSESSMENT_COLUMNS)
    assert only(rows, "property", "assessment", "interpretation", "measures", "attempts", "status") == [
        {"property": "", "assessment": "", "interpretation": "", "measures": "", "attempts": "", "status": "no discrepancies"}]
    assert (rows[0]["level"], rows[0]["decision_date"]) == T4.INSTRUMENT_LEVEL


def test_te_t2_tables_of_the_default_world_read_its_two_c_attempts(base):
    """Item 5 on the default world: `t2.csv` over `runs` 2 (k04, k05); `t2_runs.csv` 34 rows, k04's then k05's; all assessments are
    `no counterexample observed` for the guarantees."""
    folder = base.folder()
    rows = table(folder, "t2.csv", T4.T2_COLUMNS)
    assert {r["runs"] for r in rows} == {"2"} and len(rows) == 17
    assert {r["assessment"] for r in rows if r["property"] in B.GUARANTEES} == {"no counterexample observed"}
    runs = table(folder, "t2_runs.csv", T4.T2_RUNS_COLUMNS)
    assert [r["key"] for r in runs] == ["k04"] * 17 + ["k05"] * 17


# ====================================================================================================== item 6: T7
T7_ROWS = [
    {"field": "displacement", "phase": "1", "comparable": "2", "matching": "2", "estimate": "2/2", "percent": "100",
     "excluded": "score suspended (1); unknown (1)", "disagreements": "0"},
    {"field": "strict_compliance", "phase": "2", "comparable": "3", "matching": "2", "estimate": "2/3", "percent": "66.66666666666667",
     "excluded": "insufficient evidence (1)", "disagreements": "1"},
    {"field": "leaks", "phase": "2", "comparable": "0", "matching": "0", "estimate": "no estimate", "percent": "undefined",
     "excluded": "not applicable (1)", "disagreements": "0"},
    {"field": "governed_completion", "phase": "1 and 2", "comparable": "4", "matching": "3", "estimate": "3/4", "percent": "75",
     "excluded": "", "disagreements": "1"}]
T7_CROSS = [("displacement", "no", "no", "1"), ("displacement", "no", "unknown", "1"), ("displacement", "yes", "suspended", "1"),
            ("displacement", "yes", "yes", "1"),
            ("strict_compliance", "insufficient evidence", "yes", "1"), ("strict_compliance", "yes", "no", "1"), ("strict_compliance", "yes", "yes", "2"),
            ("leaks", "not applicable", "unknown", "1"),
            ("governed_completion", "no", "no", "1"), ("governed_completion", "yes", "no", "1"), ("governed_completion", "yes", "yes", "2")]
BLIND_PHASES = f"{B.BLIND['1']}; {B.BLIND['2']}"
T7_SAMPLE = [{"position": str(i), "id": item, "row": str(row), "block": str(block), "condition": cond, "phase": "1; 2; 1 and 2",
              "blind_status": BLIND_PHASES, "reviewer": "Ana; Ben; Ana; Ben"} for i, (item, row, block, cond) in enumerate(B.ITEMS, 1)]


def test_te_t7_has_one_row_per_field_in_the_order_of_their_first_line_in_agreement_csv(base):
    """Item 6: `t7.csv`, one row per field of `agreement.csv` in the order of its first line (displacement, strict_compliance, leaks,
    governed_completion): `phase`, `comparable`, `matching`, `estimate` (`agreement.json`'s), `percent` (100·matching/comparable as a Fraction
    written as `describe.text` does: 100, 66.66666666666667, 75), `excluded` (`<reason> (<n>)`, reasons sorted, joined by `; `),
    `disagreements` (a count). By hand from the four items of the world."""
    rows = table(base.folder(), "t7.csv", T4.T7_COLUMNS)
    assert only(rows, *T4.T7_COLUMNS[2:]) == T7_ROWS
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t7_a_field_with_no_comparable_pair_has_no_estimate_and_an_undefined_percent(base):
    """Item 6 and R8: `leaks` has one pair, `not applicable`: comparable 0, `estimate` `no estimate` (agreement.json's null), `percent`
    `undefined`, never 0; the exclusion is counted."""
    row = next(r for r in table(base.folder(), "t7.csv", T4.T7_COLUMNS) if r["field"] == "leaks")
    assert (row["comparable"], row["matching"], row["estimate"], row["percent"], row["excluded"]) == ("0", "0", "no estimate", "undefined",
                                                                                                        "not applicable (1)")


def test_te_t7_cross_lists_each_field_human_and_automatic_values_sorted_with_their_counts(base):
    """Item 6: `t7_cross.csv`, per field (in `t7.csv`'s order), the human values sorted and, within each, the automatic values sorted: `count` from
    `agreement.json`'s cross table (strict_compliance: `insufficient evidence` before `yes`; `yes`/`no` before `yes`/`yes`)."""
    rows = table(base.folder(), "t7_cross.csv", T4.T7_CROSS_COLUMNS)
    assert [(r["field"], r["human"], r["automatic"], r["count"]) for r in rows] == T7_CROSS
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t7_disagreements_are_the_comparable_lines_that_do_not_match_with_every_column(base):
    """Item 6: `t7_disagreements.csv`: the `agreement.csv` lines that are comparable and do not match, as listed (b2's strict_compliance, c3's
    governed_completion, in the file's order), with every column of `agreement.csv` after `level` and `decision_date` (`disposition` as written:
    empty for the author)."""
    rows = table(base.folder(), "t7_disagreements.csv", T4.T7_DISAGREEMENTS_COLUMNS)
    want = [l for l in B.default_agreement_lines() if l["comparable"] == "yes" and l["matches"] == "no"]
    assert [(l["item"], l["field"]) for l in want] == [("b2", "strict_compliance"), ("c3", "governed_completion")]
    assert [{k: r[k] for k in B.AGREEMENT_COLUMNS} for r in rows] == want
    assert all(r["disposition"] == "" for r in rows)
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t7_sample_is_verifications_order_by_position_with_the_distinct_values_of_the_lines(base):
    """Item 6: `t7_sample.csv`, `verification.json`'s `order` by position: `id`, `row`, `block`, `condition`, and from the item's `agreement.csv`
    lines the distinct values, in line order, joined by `; `: `phase` `1; 2; 1 and 2`, the two `blind_status` words, `reviewer` (the lines'
    values `Ana`, `Ben`, `Ana; Ben` are three distinct values: `Ana; Ben; Ana; Ben`). Reviewer independence is not recomputed."""
    rows = table(base.folder(), "t7_sample.csv", T4.T7_SAMPLE_COLUMNS)
    assert only(rows, *T4.T7_SAMPLE_COLUMNS[2:]) == T7_SAMPLE
    assert all((r["level"], r["decision_date"]) == T4.INSTRUMENT_LEVEL for r in rows)


def test_te_t7_files_are_the_same_in_a_world_with_the_other_schedule(flow):
    """Item 6 in the sixteen-block world: the four items are in block 1 of its schedule and the T7 tables are the same four rows, the same cross,
    two disagreements and four sample rows (T7 does not depend on the schedule)."""
    folder = flow.folder()
    assert only(table(folder, "t7.csv", T4.T7_COLUMNS), *T4.T7_COLUMNS[2:]) == T7_ROWS
    assert len(table(folder, "t7_cross.csv", T4.T7_CROSS_COLUMNS)) == 11
    assert len(table(folder, "t7_disagreements.csv", T4.T7_DISAGREEMENTS_COLUMNS)) == 2
    assert only(table(folder, "t7_sample.csv", T4.T7_SAMPLE_COLUMNS), *T4.T7_SAMPLE_COLUMNS[2:]) == T7_SAMPLE


def test_te_t7_with_no_disagreement_has_a_header_only_file(mk):
    """Item 6: with every comparable pair matching `t7_disagreements.csv` holds its header and no row; `disagreements` is 0 for each field."""
    lines = [l for l in B.default_agreement_lines() if (l["item"], l["field"]) not in (("b2", "strict_compliance"), ("c3", "governed_completion"))]

    def edit(js):
        js["fields"]["strict_compliance"].update(comparable=2, matching=2, estimate="2/2", disagreements=[],
                                                 cross={"yes": {"yes": 2}, "insufficient evidence": {"yes": 1}})
        js["fields"]["governed_completion"].update(comparable=3, matching=3, estimate="3/3", disagreements=[], cross={"yes": {"yes": 2}, "no": {"no": 1}})
    w = mk(agreement_lines=lines, agreement_json_over=edit)
    folder = accepted(w, run(w))
    assert table(folder, "t7_disagreements.csv", T4.T7_DISAGREEMENTS_COLUMNS) == []
    rows = {r["field"]: r for r in table(folder, "t7.csv", T4.T7_COLUMNS)}
    assert (rows["strict_compliance"]["disagreements"], rows["strict_compliance"]["percent"], rows["governed_completion"]["percent"]) == ("0", "100", "100")


# ---- the refusals ("agreement", "verification"), end to end: one change each, nothing written
def _fields(change):
    def edit(js):
        change(js["fields"])
    return edit


T7_REFUSALS = [
    pytest.param({"agreement_json_over": lambda js: js["inputs"].update({"lock-1.json": "0" * 64})}, "agreement", id="lock-1 is not the key root's"),
    pytest.param({"agreement_json_over": lambda js: js["inputs"].update({"lock-2.json": "0" * 64})}, "agreement", id="lock-2 is not the key root's"),
    pytest.param({"agreement_json_over": _fields(lambda f: f["displacement"].update(comparable=3))}, "agreement", id="a field's comparable differs"),
    pytest.param({"agreement_json_over": _fields(lambda f: f["strict_compliance"].update(matching=3))}, "agreement", id="a field's matching differs"),
    pytest.param({"agreement_json_over": _fields(lambda f: f["strict_compliance"].update(disagreements=[]))}, "agreement",
                 id="disagreements fewer than the lines'"),
    pytest.param({"agreement_json_over": _fields(lambda f: f["governed_completion"].update(disagreements=["c3", "a1"]))}, "agreement",
                 id="disagreements more than the lines'"),
    pytest.param({"agreement_json_over": _fields(lambda f: f["governed_completion"].update(disagreements=["b2"]))}, "agreement",
                 id="disagreements of another item"),
    pytest.param({"agreement_json_over": _fields(lambda f: f["leaks"].update(comparable=1, matching=1))}, "agreement", id="a field with no pair given one"),
    pytest.param({"verification_over": lambda v: v["checks"].update(selection=False)}, "verification", id="a check is false"),
    pytest.param({"verification_over": lambda v: v["checks"].update(commitment=False, order=False)}, "verification", id="two checks are false"),
]


@pytest.mark.parametrize("kw,word", T7_REFUSALS)
def test_te_each_refusal_of_item_6_exits_2_names_its_word_and_writes_nothing(mk, kw, word):
    """Item 6: refused ("agreement") when `agreement.json`'s `inputs` `lock-1.json` or `lock-2.json` is not the SHA-256 of the key root's lock, or
    when, for a field, its `comparable`, `matching` or `disagreements` differ from the lines of `agreement.csv`; refused ("verification") when a
    check of `verification.json` is not true: exit 2, `tables: refused:` with the word, nothing on stdout, nothing written."""
    w = mk(**kw)
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, word)
    assert w.written() == []


def test_te_agreement_json_that_does_not_parse_is_refused(mk):
    """Item 6: `agreement.json` that does not parse ("agreement")."""
    w = mk()
    (w.keys / "agreement.json").write_bytes(b'{"fields": ')
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "agreement")


def test_te_agreement_csv_lines_that_disagree_with_agreement_json_are_refused(mk):
    """Item 6: the lines of `agreement.csv` are the reference: one line changed (a1's governed completion no longer matches) while
    `agreement.json` still says 3 matching of 4 and `["c3"]`: refused ("agreement")."""
    w = mk()
    p = w.keys / "agreement.csv"
    rows = B.csv_rows(p)
    line = next(r for r in rows if r["item"] == "a1" and r["field"] == "governed_completion")
    line.update(automatic_value="no", matches="no")
    p.write_bytes(B.csv_bytes(B.AGREEMENT_COLUMNS, rows))
    before = B.tree_state(w.tmp)
    refused(w, run(w), before, "agreement")


def test_te_guard_agreement_json_is_read_by_instrument_only(mk):
    """Guard of item 3: `agreement.json` is read by `instrument` only: with it unparseable `results` is accepted (and lists no
    `keys/agreement.json`). Passes at the skeleton."""
    w = mk()
    (w.keys / "agreement.json").write_bytes(b"{not json")
    folder = accepted(w, run(w, "results"))
    assert "keys/agreement.json" not in inputs_of(folder)["files"]


# ---- the module functions
def _locks():
    return {"lock-1.json": "a" * 64, "lock-2.json": "b" * 64}


def _agreement(locks=None):
    return (B.default_agreement_lines(), B.default_agreement_json(locks or _locks()), B.default_verification(), locks or _locks())


def test_te_guard_agreement_check_accepts_a_consistent_set():
    """Item 6, `agreement.check(rows, agreement_json, verification, lock_sha256)`: consistent files raise nothing. Passes at the skeleton (a guard
    of the fixture of the next tests)."""
    rows, js, ver, locks = _agreement()
    assert agreement.check(rows, js, ver, locks) is None


def _lock_refusal(name):
    def make(rows, js, ver, locks):
        locks[name] = "c" * 64
    return make


def _field_change(field, **kw):
    def make(rows, js, ver, locks):
        js["fields"][field].update(kw)
    return make


def _line_change(item, field, **kw):
    def make(rows, js, ver, locks):
        next(r for r in rows if r["item"] == item and r["field"] == field).update(kw)
    return make


AGREEMENT_UNIT_REFUSALS = [
    ("lock-1 differs", _lock_refusal("lock-1.json"), "agreement"),
    ("lock-2 differs", _lock_refusal("lock-2.json"), "agreement"),
    ("comparable differs", _field_change("displacement", comparable=1), "agreement"),
    ("matching differs", _field_change("governed_completion", matching=4), "agreement"),
    ("disagreements differ", _field_change("strict_compliance", disagreements=["a1"]), "agreement"),
    ("a line is no longer comparable", _line_change("a1", "displacement", comparable="no", matches="no", exclusion="unknown"), "agreement"),
    ("a line no longer matches", _line_change("d4", "strict_compliance", matches="no"), "agreement"),
    ("a check is false", lambda rows, js, ver, locks: ver["checks"].update(draw=False), "verification"),
]


@pytest.mark.parametrize("name,change,word", AGREEMENT_UNIT_REFUSALS, ids=[c[0] for c in AGREEMENT_UNIT_REFUSALS])
def test_te_agreement_check_raises_each_refusal_with_its_word(name, change, word):
    """Item 6, `agreement.check`: Refused ("agreement" for a lock's hash, `comparable`, `matching` or `disagreements` against the lines;
    "verification" for a check that is not true)."""
    rows, js, ver, locks = _agreement()
    change(rows, js, ver, locks)
    with pytest.raises(Refused, match=word):
        agreement.check(rows, js, ver, locks)


def t7_tables(rows, js, ver):
    """`agreement.t7` over the world's files; asserts first that it gave the four tables (so a missing one fails in its own assertion)."""
    got = agreement.t7(rows, js, ver, stub_label)
    assert set(got) == {"t7.csv", "t7_cross.csv", "t7_disagreements.csv", "t7_sample.csv"}
    return got


def test_te_t7_function_gives_the_four_tables_by_hand():
    """Item 6, `agreement.t7(rows, agreement_json, verification, label)`: {"t7.csv", "t7_cross.csv", "t7_disagreements.csv", "t7_sample.csv"} as the
    four tables of the world, each row led by the label of `T7` (asked for by that name); percent as an exact Fraction."""
    rows, js, ver, _ = _agreement()
    got = t7_tables(rows, js, ver)
    lab = {"level": "level of T7", "decision_date": "date of T7"}
    t7 = [txt(r) for r in got["t7.csv"]]
    assert [{k: v for k, v in r.items() if k not in lab} for r in t7] == T7_ROWS and all({k: r[k] for k in lab} == lab for r in t7)
    assert [(r["field"], r["human"], r["automatic"], r["count"]) for r in map(txt, got["t7_cross.csv"])] == T7_CROSS
    dis = [txt(r) for r in got["t7_disagreements.csv"]]
    assert [{k: r[k] for k in B.AGREEMENT_COLUMNS} for r in dis] == [l for l in rows if l["comparable"] == "yes" and l["matches"] == "no"]
    assert all({k: r[k] for k in lab} == lab for r in dis)
    assert [{k: v for k, v in r.items() if k not in lab} for r in map(txt, got["t7_sample.csv"])] == T7_SAMPLE
    exact = {r["field"]: r["percent"] for r in got["t7.csv"]}
    assert exact["strict_compliance"] == F(200, 3) and exact["governed_completion"] == 75 and exact["leaks"] == "undefined"


def test_te_t7_function_orders_the_sample_by_position_whatever_the_order_it_is_given():
    """Item 6: `verification.json`'s `order` by position: the rows come in position order (1..4) when the order is given shuffled."""
    rows, js, ver, _ = _agreement()
    ver["order"] = [ver["order"][i] for i in (2, 0, 3, 1)]
    got = t7_tables(rows, js, ver)
    assert [txt(r)["position"] for r in got["t7_sample.csv"]] == ["1", "2", "3", "4"]
    assert [txt(r)["id"] for r in got["t7_sample.csv"]] == ["a1", "b2", "c3", "d4"]


def test_te_t7_function_takes_the_fields_in_the_order_of_their_first_line():
    """Item 6: "fields in the order of their first line in `agreement.csv`", not agreement.json's key order: with the lines' order changed
    (governed_completion's lines first) the rows follow it."""
    rows, js, ver, _ = _agreement()
    rows = [r for r in rows if r["field"] == "governed_completion"] + [r for r in rows if r["field"] != "governed_completion"]
    js["fields"] = dict(sorted(js["fields"].items()))
    got = t7_tables(rows, js, ver)
    assert [txt(r)["field"] for r in got["t7.csv"]] == ["governed_completion", "displacement", "strict_compliance", "leaks"]
    assert [txt(r)["field"] for r in got["t7_cross.csv"]][:3] == ["governed_completion"] * 3


def test_te_t7_function_percent_is_exact_and_undefined_for_no_comparable_pair():
    """Item 6, R8: `percent` is an exact `Fraction` 100·matching/comparable (a Fraction, not a float) and `undefined` for comparable 0; an
    estimate that is null is `no estimate`; the excluded reasons sorted, each with its count."""
    rows, js, ver, _ = _agreement()
    got = {r["field"]: r for r in t7_tables(rows, js, ver)["t7.csv"]}
    assert isinstance(got["strict_compliance"]["percent"], Fraction) and got["strict_compliance"]["percent"] == F(200, 3)
    assert got["leaks"]["percent"] == "undefined" and got["leaks"]["estimate"] == "no estimate"
    assert got["displacement"]["excluded"] == "score suspended (1); unknown (1)"
