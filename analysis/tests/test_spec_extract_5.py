"""Tests of specs/extraction.md for analysis/extract.py, fifth part: R9 as decision D10 revises it ("R9-R10 in detail", items 3 and 4), R2's
`rendered_blocks.csv`, and the line of "R16 in detail" (item 6) that reads `injected.csv`; checks 6 and 11 of section 8 and I4 as they apply. Test
first, blind, written from the record and the skeleton (`b5cbfc6`: `tool_results`, `rendered_blocks` and `sandbox_denials_seen` returning empty
values, `injections` and `injected_measures` with their new parameters and the old bodies, the new constants). One regression for each of D10's four
discrepancies: (1) `apart` rows and a `sandbox` row are no injected denial; (2) a denial's bytes are those of its whole `tool_result`; (3) a block
shared by several injections is not given to each; (4) the new kinds read their fields and the client's two records are listed apart. Synthetic
attempts, classify and score folders are built under tmp_path (extract_builders.py, extract5_builders.py); the command runs as
`main(argv, setup=Setup(repo=<that repository>))` with HOME moved to a temporary folder and `--results` under tmp_path. Expected values come from
the record's words, never from the module's functions. Where the record is silent the tests read it as their docstrings say and assert nothing more."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

import extract_builders as B
import extract4_builders as X4
import extract5_builders as X
from extract2_builders import attachment, blob, hook, instructions, irow, msg, tb
from extract_builders import E, b, measure, tree
from extract5_builders import (BLOCK_COLUMNS, KEY, NA_CR, NA_TR, NO_BLOCK, NO_RESULT, SHARED, brow, canon_blocks, den, ents, sums, tbs, uresult, val)

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "extraction.md"))


def norm(t: str) -> str:
    return " ".join(t.split())


@pytest.fixture(autouse=True)
def _home(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))


@pytest.fixture
def mkworld(tmp_path, study_repo):
    def make(case=None, sub: str | None = None) -> B.World:
        root = tmp_path / sub if sub else tmp_path
        root.mkdir(exist_ok=True)
        return B.World(root, study_repo, case)
    return make


def ok(w: B.World, run: B.Run, code: int = 0) -> None:
    assert run.code == code, run.err
    assert run.out == f"{w.out}\n", (run.out, run.err)


def gone(m, cause: str, availability: str = "unavailable") -> bool:
    """A measure that is missing with that cause: availability, null value, cause (provenance not asserted)."""
    return isinstance(m, dict) and m.get("availability") == availability and m.get("value") is None and m.get("cause") == cause


# ------------------------------------------------------------------------------------------------ the guards
SENTENCES = [
    "An injected denial is a row of `denials.csv` whose `kind` is `gate`, `kit`, `other kit hook` or `permission` and whose `seen` is `true` (D10)",
    "Its `content_bytes` is the UTF-8 bytes of that call's `tool_result` in the stream (the block of a `user` event whose `tool_use_id` is the row's "
    "`call`: its content when a text, else the `text` of each of its `text` blocks), `unavailable`, cause `no tool result`, when the stream has none",
    "Rows `apart` are no denial (R16 of `specs/classify.md`); a `sandbox` row is no injected text (the agent reads its command's own output), and "
    "those with `seen` `true` are counted apart in `sandbox_denials_seen`",
    "`unavailable`, cause `shared block`, when another is",
    "Its `rendered_bytes` is the UTF-8 bytes of its one block when no other injection is in that block",
    "an injection whose fields are all empty is in no block",
    "The kinds `prompt_snapshot` and `deferred_tools_record` are the client's own records, not injected text (D10): each is listed with category "
    "`client record`, both measures `not applicable`, cause `a client record`, and is in no total",
    "`environment` every string at any depth of `snapshot`; `deferred_tools_delta` every string of `addedLines`; `session_context` `context`",
    "a kind not listed is `unavailable`, cause `kind not listed`",
    "`hook output` (another `hook_success`), `denial`, `client record`, `reminder` (every other kind: the context the client injects, not only its reminders)",
    "Measures `injected_by_kind` and `injected_by_category`, client records left out",
    "and `rendered_bytes` the bytes of the blocks every injection of which is of that kind (resp. category), each block once",
    "`rendered_blocks.csv` lists each block holding at least one injection, in the order of the first injection in it",
    "columns `block` (from 1), `bytes`, `kinds` (the kinds of its injections, sorted, joined by `+`), `injections` (their `order`s, joined by spaces), "
    "`content_bytes` (the sum of their `content_bytes`; empty when one is unavailable), `wrapper_bytes` (`bytes` less `content_bytes`; empty with it), "
    "`shared` (`true` with more than one injection, else `false`)",
    "Measures `rendered_blocks` `{\"blocks\", \"bytes\", \"mixed_blocks\", \"mixed_bytes\"}` (mixed: injections of more than one category) and "
    "`sandbox_denials_seen`",
    "Each is `unavailable`, cause `no client record` or `denials.csv cannot be read`, as its source",
    "`injected.csv` and `rendered_blocks.csv` (R9, D10)",
    "an injection's `rendered_bytes` is its block only when the block holds no other, blocks are listed once with their wrapper bytes, and totals add "
    "only blocks whose injections are all of one kind or category",
    "`injections`: the rows of `injected.csv` but client records, with `shared_block` (the count whose `rendered_cause` is `shared block`, a property "
    "of the record, not a limit) and `<n> injections with an unavailable measure` a limit (counting every other cause; D10)",
    "`source` (`<record file>:<line>` from 1, or `denials.csv:<row>` from 1, every row of `denials.csv` counted)",
    "then the injected denials in `denials.csv`'s",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_ev_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences these tests are built on (whitespace normalised, case kept)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_ev_guard_the_skeletons_new_constants_are_the_records_values():
    """Guard: the skeleton's new constants are the record's names and values, and the record names them."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    assert E.BLOCK_COLUMNS == BLOCK_COLUMNS == ("block", "bytes", "kinds", "injections", "content_bytes", "wrapper_bytes", "shared")
    assert all(f"`{c}`" in text for c in BLOCK_COLUMNS)
    assert E.CLIENT_RECORD_KINDS == ("prompt_snapshot", "deferred_tools_record") and all(f"`{k}`" in text for k in E.CLIENT_RECORD_KINDS)
    assert E.INJECTED_DENIALS == ("gate", "kit", "other kit hook", "permission") and all(f"`{k}`" in text for k in E.INJECTED_DENIALS)
    assert E.CATEGORIES == ("announcement", "CLAUDE.md", "hook output", "denial", "client record", "reminder")
    assert all(f"`{c}`" in text for c in E.CATEGORIES)
    assert {k: E.TEXT_FIELDS[k] for k in ("environment", "deferred_tools_delta", "session_context")} == {
        "environment": "snapshot", "deferred_tools_delta": "addedLines", "session_context": "context"}
    assert set(E.TEXT_FIELDS) == {"hook_success", "instructions", "sandbox_instructions", "skill_listing", "mcp_instructions_delta",
                                  "silent_turn_reminder", "model", "edited_text_file", "date", "environment", "deferred_tools_delta",
                                  "session_context"}
    assert not set(E.TEXT_FIELDS) & set(E.CLIENT_RECORD_KINDS)


def test_ev_guard_the_layouts_the_fifth_cycle_builders_copy_are_classifys_and_the_streams():
    """Guard: `denials.csv`'s columns and cells are classify's (`seen` `true`/`false`), the builders' copy is the same, and classify reads a result
    by the `tool_use_id` of a `tool_result` block of a `user` event, as the builders write it."""
    spec = importlib.util.spec_from_file_location("classify_for_extract5_guard", REPO / "analysis" / "classify.py")
    classify = importlib.util.module_from_spec(spec)
    sys.modules["classify_for_extract5_guard"] = classify
    spec.loader.exec_module(classify)
    assert tuple(classify.DENIALS) == B.DENIALS
    assert (classify.cell(True), classify.cell(False), classify.cell(None)) == ("true", "false", "")
    source = (REPO / "analysis" / "classify.py").read_text(encoding="utf-8")
    assert 'blk.get("tool_use_id")' in source
    event = uresult("t1", "x")
    block = event["message"]["content"][0]
    assert (event["type"], event["message"]["role"], block["type"], block["tool_use_id"]) == ("user", "user", "tool_result", "t1")
    assert den("gate", "t1")["seen"] == "true" and set(den("gate", "t1")) == set(B.DENIALS)


# ------------------------------------------------------------------------------------------------ D10 (4): tool_results
def test_ev_tool_results_gives_the_text_of_each_tool_result_of_the_user_events_by_call():
    events = [B.INIT, B.assistant("m1", B.tool("t1", "Write", file_path="a", content="c"), B.text("said")),
              uresult("t1", "plain ñ\nline two"),
              uresult("t2", tbs("a", "bñ") + [{"type": "image", "source": {}}] + tbs("c")),
              uresult("t3", ""), uresult("t4", tbs("only")),
              {"type": "user", "message": {"role": "user", "content": "just a prompt"}},
              {"type": "user", "message": {"role": "user", "content": [tb("not a result"),
                                                                       {"type": "tool_result", "tool_use_id": "t6", "content": "six"},
                                                                       {"type": "tool_result", "tool_use_id": "t7", "content": tbs("se", "ven")}]}},
              {"type": "assistant", "message": {"id": "m2", "role": "assistant",
                                                "content": [{"type": "tool_result", "tool_use_id": "t9", "content": "not from a user"}]}},
              B.RESULT]
    got = E.tool_results([({}, e) for e in events])
    assert got == {"t1": "plain ñ\nline two", "t2": "abñc", "t3": "", "t4": "only", "t6": "six", "t7": "seven"}


# ------------------------------------------------------------------------------------------------ D10 (1): which denials are injected text
def test_ev_d10_1_sandbox_denials_seen_counts_the_seen_sandbox_rows_and_a_zero_stays_a_measured_zero():
    rows = [den("sandbox", "t1"), den("sandbox", "t2", seen="false"), den("sandbox", "t3"), den("apart", "t4"), den("gate", "t5"),
            den("sandbox", "t6", seen=""), den("kit", "t7")]
    assert val(E.sandbox_denials_seen(rows)) == (2, "available")
    assert val(E.sandbox_denials_seen([den("gate", "t1"), den("sandbox", "t2", seen="false")])) == (0, "available")
    assert val(E.sandbox_denials_seen([])) == (0, "available")


def test_ev_d10_1_only_a_seen_gate_kit_other_kit_hook_or_permission_row_is_an_injected_denial():
    rows = [den("gate", "t1"), den("apart", "t2"), den("kit", "t3"), den("sandbox", "t4"), den("other kit hook", "t5"), den("permission", "t6"),
            den("gate", "t7", seen="false"), den("kit", "t8", seen="false"), den("permission", "t9", seen=""), den("apart", "t10", seen="false"),
            den("sandbox", "t11", seen="false"), den("other kit hook", "t12", seen="false")]
    results = {f"t{i}": f"result {i} ñ" for i in range(1, 13)}
    got = E.injections([], rows, results)
    assert [{c: r[c] for c in E.INJECTED_COLUMNS} for r in got] == [
        irow(1, "denials.csv:1", "denial", "denial", "", b("result 1 ñ"), NA_TR),
        irow(2, "denials.csv:3", "denial", "denial", "", b("result 3 ñ"), NA_TR),
        irow(3, "denials.csv:5", "denial", "denial", "", b("result 5 ñ"), NA_TR),
        irow(4, "denials.csv:6", "denial", "denial", "", b("result 6 ñ"), NA_TR)]


def test_ev_d10_1_the_attachments_come_first_and_the_denials_keep_the_order_of_denials_csv():
    entries = ents(hook("one", "PreToolUse", "H:a"), {"type": "queue-operation"}, attachment("date", date="2026-12-18"))
    rows = [den("apart", "t1"), den("permission", "t2"), den("sandbox", "t3"), den("gate", "t4")]
    got = E.injections(entries, rows, {"t1": "r1", "t2": "r2", "t3": "r3", "t4": "r4"})
    assert [(r["order"], r["source"], r["kind"], r["category"]) for r in got] == [
        (1, "f:1", "hook_success", "hook output"), (2, "f:3", "date", "reminder"), (3, "denials.csv:2", "denial", "denial"),
        (4, "denials.csv:4", "denial", "denial")]
    assert [r["content_bytes"] for r in got[2:]] == [2, 2]


# ------------------------------------------------------------------------------------------------ D10 (2): the bytes of the whole result
def test_ev_d10_2_a_denial_has_the_bytes_of_its_whole_tool_result_not_of_the_first_line_classify_kept():
    rows = [den("gate", "t1", text="PreToolUse:Write hook error: first"), den("kit", "t2", text="python gate: first"), den("permission", "t3", text="x")]
    results = {"t1": "PreToolUse:Write hook error: first\nsecond ñ\nthird", "t2": "python gate: first\nand the command's output",
               "t3": "x"}
    got = E.injections([], rows, results)
    assert [(r["content_bytes"], r["content_availability"], r["content_cause"]) for r in got] == [
        (b(results["t1"]), "available", ""), (b(results["t2"]), "available", ""), (1, "available", "")]
    assert all((r["rendered_bytes"], r["rendered_availability"], r["rendered_cause"]) == ("", "not applicable", "a tool result") for r in got)


def test_ev_d10_2_a_denial_whose_call_has_no_tool_result_is_unavailable_with_its_cause_and_an_empty_result_is_a_measured_zero():
    rows = [den("gate", "t1"), den("kit", "t2"), den("permission", "t3"), den("gate", "")]
    got = E.injections([], rows, {"t1": "first\nsecond ñ", "t3": ""})
    assert [{c: r[c] for c in E.INJECTED_COLUMNS} for r in got] == [
        irow(1, "denials.csv:1", "denial", "denial", "", b("first\nsecond ñ"), NA_TR),
        irow(2, "denials.csv:2", "denial", "denial", "", NO_RESULT, NA_TR),
        irow(3, "denials.csv:3", "denial", "denial", "", 0, NA_TR),
        irow(4, "denials.csv:4", "denial", "denial", "", NO_RESULT, NA_TR)]
    none = E.injections([], rows, None)
    assert [(r["content_bytes"], r["content_availability"], r["content_cause"]) for r in none] == [("", "unavailable", "no tool result")] * 4


# ------------------------------------------------------------------------------------------------ D10 (3): shared blocks
SHARED_CASES = [
    ("two kinds in one block", [attachment("date", date="2026-12-18"), attachment("model", text="Model note")],
     ["A 2026-12-18 / Model note Z"], [SHARED, SHARED]),
    ("two of one kind with the same content", [hook("dup", "PreToolUse", "H:1"), hook("dup", "PreToolUse", "H:2")], ["see dup here"],
     [SHARED, SHARED]),
    ("one alone, two sharing, and one with no text", [attachment("date", date="2026-12-18"), attachment("model", text="Model note"),
                                                       hook("hello", "PreToolUse", "H:a"), hook("")],
     ["x 2026-12-18 y Model note", "only hello here"], [SHARED, SHARED, b("only hello here"), ("unavailable", "no text")]),
    ("a kind not listed shares with a listed one", [attachment("foo_kind", a="alpha"), hook("beta", "PreToolUse", "H:a")], ["alpha and beta"],
     [SHARED, SHARED]),
    ("no block stays no block next to a shared pair", [attachment("date", date="2026-12-18"), attachment("model", text="Model note"),
                                                        hook("nowhere", "PreToolUse", "H:a")],
     ["2026-12-18 Model note"], [SHARED, SHARED, NO_BLOCK]),
    ("a block seen in two requests is one block, so still shared", [attachment("date", date="2026-12-18"), attachment("model", text="Model note")],
     ["2026-12-18 and Model note", "2026-12-18 and Model note"], [SHARED, SHARED]),
    ("a text that holds another's text as a substring", [hook("ab", "PreToolUse", "H:a"), hook("abc", "PreToolUse", "H:b")], ["xx abc yy"],
     [SHARED, SHARED]),
]


@pytest.mark.parametrize("name, atts, texts, expected", SHARED_CASES, ids=[c[0] for c in SHARED_CASES])
def test_ev_d10_3_injections_in_one_block_are_each_shared_block_and_one_alone_keeps_its_bytes(name, atts, texts, expected):
    items = list(atts)
    if name.startswith("a block seen in two requests"):
        items += [blob(messages=[msg("user", texts[0])]), blob(messages=[msg("user", texts[1])])]
    else:
        items.append(blob(messages=[msg("user", *texts)]))
    got = E.injections(ents(*items), [])
    assert len(got) == len(atts)
    want = [(("", e[0], e[1]) if isinstance(e, tuple) else (e, "available", "")) for e in expected]
    assert [(r["rendered_bytes"], r["rendered_availability"], r["rendered_cause"]) for r in got] == want


def test_ev_d10_3_the_block_of_an_injection_alone_in_it_is_kept_while_a_shared_one_loses_its_bytes_not_its_content():
    entries = ents(attachment("date", date="2026-12-18"), attachment("model", text="Model note"), hook("hello", "PreToolUse", "H:a"),
                   blob(messages=[msg("user", "2026-12-18 + Model note", "hello!")]))
    got = E.injections(entries, [])
    assert [(r["content_bytes"], r["content_availability"], r["rendered_bytes"], r["rendered_availability"], r["rendered_cause"]) for r in got] == [
        (10, "available", "", "unavailable", "shared block"), (10, "available", "", "unavailable", "shared block"),
        (5, "available", b("hello!"), "available", "")]


K1, K2, K3 = "A 2026-12-18 and Model note Z", "only hello here", "the dup block"
RB_ENTRIES = ents(attachment("date", date="2026-12-18"), attachment("model", text="Model note"), hook("hello", "PreToolUse", "H:a"),
                  hook("dup", "PreToolUse", "H:b"), hook("dup", "PreToolUse", "H:c"), hook("lonely", "PreToolUse", None),
                  attachment("prompt_snapshot", text="only hello here"), attachment("foo_kind", a="alpha"),
                  blob(messages=[msg("user", K1, K2, K3)]), blob(messages=[msg("user", K2, "x alpha y"), msg("assistant", "alpha tail")]))
RB_ROWS = [irow(1, "f:1", "date", "reminder", "", 10, SHARED), irow(2, "f:2", "model", "reminder", "", 10, SHARED),
           irow(3, "f:3", "hook_success", "hook output", "H:a", 5, b(K2)), irow(4, "f:4", "hook_success", "hook output", "H:b", 3, SHARED),
           irow(5, "f:5", "hook_success", "hook output", "H:c", 3, SHARED), irow(6, "f:6", "hook_success", "hook output", "", 6, NO_BLOCK),
           irow(7, "f:7", "prompt_snapshot", "client record", "", NA_CR, NA_CR),
           irow(8, "f:8", "foo_kind", "reminder", "", ("unavailable", "kind not listed"), b("x alpha y")),
           irow(9, "denials.csv:1", "denial", "denial", "", 8, NA_TR)]


def test_ev_d10_3_rendered_blocks_lists_each_block_once_in_the_order_of_its_first_injection_with_its_wrapper_bytes():
    got = E.rendered_blocks(RB_ENTRIES, RB_ROWS)
    assert isinstance(got, list) and got != []
    g, e = canon_blocks(got, [brow(1, K1, "date+model", [1, 2], 20, True), brow(2, K2, "hook_success", [3], 5, False),
                              brow(3, K3, ("hook_success", "hook_success+hook_success"), [4, 5], 6, True),
                              brow(4, "x alpha y", "foo_kind", [8], None, False)])
    assert g == e
    assert [r["wrapper_bytes"] for r in g[:3]] == [str(b(K1) - 20), str(b(K2) - 5), str(b(K3) - 6)]
    assert g[3]["content_bytes"] == "" and g[3]["wrapper_bytes"] == ""


def test_ev_d10_3_a_block_no_injection_is_in_is_not_listed_and_there_is_none_without_blocks():
    entries = ents(attachment("date", date="2026-12-18"), blob(messages=[msg("user", "something else", "and another")]))
    assert E.rendered_blocks(entries, [irow(1, "f:1", "date", "reminder", "", 10, NO_BLOCK)]) == []
    only = ents(attachment("date", date="2026-12-18"), blob(messages=[msg("user", "a 2026-12-18 b", "unrelated")]))
    got = E.rendered_blocks(only, [irow(1, "f:1", "date", "reminder", "", 10, b("a 2026-12-18 b"))])
    g, e = canon_blocks(got, [brow(1, "a 2026-12-18 b", "date", [1], 10, False)])
    assert g == e


def _measure_rows() -> tuple[list, list]:
    def r(order, kind, category, content, rendered):
        return irow(order, f"s:{order}", kind, category, "", content, rendered)
    rows = [r(1, "date", "reminder", 10, SHARED), r(2, "model", "reminder", 5, SHARED), r(3, "hook_success", "hook output", 4, SHARED),
            r(4, "date", "reminder", 10, SHARED), r(5, "hook_success", "hook output", 3, SHARED), r(6, "hook_success", "hook output", 3, SHARED),
            r(7, "instructions", "CLAUDE.md", 20, 40), r(8, "hook_success", "announcement", 6, 20), r(9, "denial", "denial", 7, NA_TR),
            r(10, "denial", "denial", NO_RESULT, NA_TR), r(11, "prompt_snapshot", "client record", NA_CR, NA_CR),
            r(12, "foo_kind", "reminder", ("unavailable", "kind not listed"), NO_BLOCK), r(13, "model", "reminder", 5, NO_BLOCK)]
    blocks = [{"block": 1, "bytes": 100, "kinds": "date+model", "injections": "1 2", "content_bytes": 15, "wrapper_bytes": 85, "shared": "true"},
              {"block": 2, "bytes": 50, "kinds": "date+hook_success", "injections": "3 4", "content_bytes": 14, "wrapper_bytes": 36, "shared": "true"},
              {"block": 3, "bytes": 30, "kinds": "hook_success", "injections": "5 6", "content_bytes": 6, "wrapper_bytes": 24, "shared": "true"},
              {"block": 4, "bytes": 40, "kinds": "instructions", "injections": "7", "content_bytes": 20, "wrapper_bytes": 20, "shared": "false"},
              {"block": 5, "bytes": 20, "kinds": "hook_success", "injections": "8", "content_bytes": 6, "wrapper_bytes": 14, "shared": "false"}]
    return rows, blocks


def test_ev_d10_3_the_totals_add_only_the_blocks_whose_injections_are_all_of_the_kind_or_category_each_block_once():
    rows, blocks = _measure_rows()
    got = E.injected_measures(rows, blocks)
    assert got.get("injected_by_kind") == measure({
        "date": sums(2, 20, 0, 0, 2), "model": sums(2, 10, 0, 0, 2), "hook_success": sums(4, 16, 0, 50, 3),
        "instructions": sums(1, 20, 0, 40, 0), "denial": sums(2, 7, 1, 0, 0), "foo_kind": sums(1, 0, 1, 0, 1)})
    assert got.get("injected_by_category") == measure({
        "reminder": sums(5, 30, 1, 100, 5), "hook output": sums(3, 10, 0, 30, 3), "announcement": sums(1, 6, 0, 20, 0),
        "CLAUDE.md": sums(1, 20, 0, 40, 0), "denial": sums(2, 7, 1, 0, 0)})


def test_ev_d10_3_the_measure_rendered_blocks_counts_the_blocks_and_the_mixed_ones_of_more_than_one_category():
    rows, blocks = _measure_rows()
    got = E.injected_measures(rows, blocks)
    assert got.get("rendered_blocks") == measure({"blocks": 5, "bytes": 240, "mixed_blocks": 1, "mixed_bytes": 50})


def test_ev_d10_4_client_records_are_in_no_total_and_a_record_with_no_injection_has_available_empty_totals_and_zero_blocks():
    rows, blocks = _measure_rows()
    got = E.injected_measures(rows, blocks)
    assert "prompt_snapshot" not in got["injected_by_kind"]["value"] and "client record" not in got["injected_by_category"]["value"]
    assert sum(v["count"] for v in got["injected_by_kind"]["value"].values()) == 12
    empty = E.injected_measures([], [])
    assert empty.get("injected_by_kind") == measure({}) and empty.get("injected_by_category") == measure({})
    assert empty.get("rendered_blocks") == measure({"blocks": 0, "bytes": 0, "mixed_blocks": 0, "mixed_bytes": 0})


# ------------------------------------------------------------------------------------------------ D10 (4): kinds
ENV_BLK = "cwd=/w branch=main fa fb"
DT_BLK = "tools:\n+ Tool A\n+ Tool ñ\n"
SC_BLK = "Context ñ here"


def test_ev_d10_4_environment_deferred_tools_delta_and_session_context_read_their_fields_and_an_empty_context_is_a_measured_zero():
    entries = ents(attachment("environment", snapshot={"cwd": "/w", "git": {"branch": "main", "files": ["fa", "fb"]}, "n": 3, "ok": True}),
                   attachment("deferred_tools_delta", addedLines=["+ Tool A", "+ Tool ñ", 5, None], removedLines=["- gone"]),
                   attachment("session_context", context="Context ñ"), attachment("session_context", context=""),
                   attachment("environment"), attachment("deferred_tools_delta"), attachment("session_context", context=5),
                   attachment("diagnostics", items=["d1"]),
                   blob(messages=[msg("user", ENV_BLK, DT_BLK, SC_BLK)]))
    got = E.injections(entries, [])
    assert [{c: r[c] for c in E.INJECTED_COLUMNS} for r in got[:4]] == [
        irow(1, "f:1", "environment", "reminder", "", b("/w") + b("main") + 4, b(ENV_BLK)),
        irow(2, "f:2", "deferred_tools_delta", "reminder", "", b("+ Tool A") + b("+ Tool ñ"), b(DT_BLK)),
        irow(3, "f:3", "session_context", "reminder", "", b("Context ñ"), b(SC_BLK)),
        irow(4, "f:4", "session_context", "reminder", "", 0, ("unavailable", "no text"))]
    assert [(r["kind"], r["content_bytes"], r["content_availability"], r["content_cause"], r["rendered_availability"]) for r in got[4:]] == [
        ("environment", "", "unavailable", "text field missing", "unavailable"),
        ("deferred_tools_delta", "", "unavailable", "text field missing", "unavailable"),
        ("session_context", "", "unavailable", "text field missing", "unavailable"),
        ("diagnostics", "", "unavailable", "kind not listed", "unavailable")]


def test_ev_d10_4_the_two_client_records_are_listed_apart_with_both_measures_not_applicable_and_are_in_no_block():
    entries = ents(hook("hello", "PreToolUse", "H:a"), attachment("prompt_snapshot", text="hello there"),
                   attachment("deferred_tools_record", names=["hello"]), attachment("diagnostics", items=["zzz"]),
                   blob(messages=[msg("user", "say hello now")]))
    got = E.injections(entries, [])
    assert [{c: r[c] for c in E.INJECTED_COLUMNS} for r in got] == [
        irow(1, "f:1", "hook_success", "hook output", "H:a", 5, b("say hello now")),
        irow(2, "f:2", "prompt_snapshot", "client record", "", NA_CR, NA_CR),
        irow(3, "f:3", "deferred_tools_record", "client record", "", NA_CR, NA_CR),
        irow(4, "f:4", "diagnostics", "reminder", "", ("unavailable", "kind not listed"), NO_BLOCK)]
    assert E.rendered_blocks(entries, [dict(r) for r in got]) != []
    assert all("2" not in cell.split() and "3" not in cell.split() for cell in (r["injections"] for r in E.rendered_blocks(entries, got)))


# ------------------------------------------------------------------------------------------------ end to end: the shared world
def shared_world(mkworld, sub=None, **over) -> B.World:
    w = mkworld(sub=sub)
    args = dict(stream=X.STREAM, record={"p1/s1.jsonl": X.RECORD}, denials=X.DENIALS, writes=[])
    args.update(over)
    w.att(KEY, **args)
    return w


def injected_rows(w: B.World) -> list[dict]:
    files = w.read(KEY)
    assert "injected.csv" in files, f"injected.csv was not written (files: {sorted(files)})"
    return B.read_csv(files["injected.csv"])


def block_rows(w: B.World, key: str = KEY, out=None) -> list[dict]:
    files = w.read(key, out)
    assert "rendered_blocks.csv" in files, f"rendered_blocks.csv was not written (files: {sorted(files)})"
    text = files["rendered_blocks.csv"].decode("utf-8")
    assert text.startswith(",".join(BLOCK_COLUMNS) + "\n") and "\r" not in text
    return B.read_csv(files["rendered_blocks.csv"])


def test_ev_check_6_d10_injected_csv_lists_the_attachments_then_the_injected_denials_with_the_bytes_of_their_results(mkworld):
    w = shared_world(mkworld)
    ok(w, w.run(KEY))
    got = injected_rows(w)
    expected = X.world_expected_rows()
    assert len(got) == len(expected)
    for g, e in zip(got, expected):
        assert g == {k: str(v) for k, v in e.items()}


def test_ev_check_6_d10_rendered_blocks_csv_lists_each_block_once_with_its_wrapper_and_whether_it_is_shared(mkworld):
    w = shared_world(mkworld)
    ok(w, w.run(KEY))
    got = block_rows(w)
    g, e = canon_blocks(got, X.world_expected_blocks())
    assert g == e
    assert [r["block"] for r in got] == ["1", "2", "3", "4"]
    assert [int(r["bytes"]) - int(r["content_bytes"]) for r in got] == [int(r["wrapper_bytes"]) for r in got]


def test_ev_check_6_d10_the_totals_leave_the_client_records_out_add_only_whole_blocks_and_count_the_shared_ones_as_unavailable(mkworld):
    w = shared_world(mkworld)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m.get("injected_by_kind") == measure(X.world_expected_by_kind())
    assert m.get("injected_by_category") == measure(X.world_expected_by_category())
    assert m.get("rendered_blocks") == measure(X.world_expected_blocks_measure())


def test_ev_check_6_d10_the_apart_and_the_sandbox_rows_are_no_injected_denial_and_the_seen_sandbox_rows_are_counted_apart(mkworld):
    w = shared_world(mkworld)
    ok(w, w.run(KEY))
    rows = injected_rows(w)
    assert [r["source"] for r in rows if r["kind"] == "denial"] == ["denials.csv:1", "denials.csv:4", "denials.csv:6"]
    assert val(w.measures(KEY).get("sandbox_denials_seen")) == (2, "available")
    w2 = shared_world(mkworld, sub="none", denials=[den("gate", "t1"), den("sandbox", "t3", seen="false")])
    ok(w2, w2.run(KEY))
    assert val(w2.measures(KEY).get("sandbox_denials_seen")) == (0, "available")


def test_ev_check_6_d10_a_denial_of_several_lines_a_list_of_text_blocks_and_a_missing_result(mkworld):
    w = shared_world(mkworld)
    ok(w, w.run(KEY))
    rows = [r for r in injected_rows(w) if r["kind"] == "denial"]
    assert [(r["content_bytes"], r["content_availability"], r["content_cause"]) for r in rows] == [
        (str(b(X.T1)), "available", ""), (str(b(X.T4)), "available", ""), ("", "unavailable", "no tool result")]
    assert b(X.T1) > b("PreToolUse:Write hook error: [h]: refused ñ")
    assert all((r["rendered_bytes"], r["rendered_availability"], r["rendered_cause"]) == ("", "not applicable", "a tool result") for r in rows)


def test_ev_check_6_d10_a_record_with_no_injection_writes_the_header_of_rendered_blocks_csv_alone_and_zero_blocks(mkworld):
    w = mkworld()
    w.att(KEY, stream=X.stream5(), record={"p1/s1.jsonl": [{"type": "queue-operation"}]}, denials=[], writes=[])
    ok(w, w.run(KEY))
    assert w.read(KEY).get("rendered_blocks.csv") == (",".join(BLOCK_COLUMNS) + "\n").encode("utf-8")
    m = w.measures(KEY)
    assert m.get("rendered_blocks") == measure({"blocks": 0, "bytes": 0, "mixed_blocks": 0, "mixed_bytes": 0})
    assert val(m.get("sandbox_denials_seen")) == (0, "available")


def test_ev_check_6_d10_no_client_record_makes_rendered_blocks_unavailable_and_writes_the_header_alone(mkworld):
    w = mkworld()
    w.att(KEY, stream=X.STREAM, denials=X.DENIALS, writes=[])
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert gone(m.get("rendered_blocks"), "no client record")
    assert w.read(KEY).get("rendered_blocks.csv") == (",".join(BLOCK_COLUMNS) + "\n").encode("utf-8")


@pytest.mark.parametrize("how", ["missing", "directory"])
def test_ev_check_6_d10_a_denials_csv_that_cannot_be_read_makes_rendered_blocks_and_sandbox_denials_seen_unavailable(mkworld, how):
    w = shared_world(mkworld, skip=("denials.csv",))
    if how == "directory":
        (w.classify / KEY / "denials.csv").mkdir()
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert gone(m.get("rendered_blocks"), "denials.csv cannot be read")
    assert gone(m.get("sandbox_denials_seen"), "denials.csv cannot be read")
    assert "rendered_blocks.csv" in w.read(KEY)


def test_ev_check_6_d10_the_inputs_of_extract_json_hash_the_record_files_denials_csv_and_the_stream(mkworld):
    w = shared_world(mkworld)
    ok(w, w.run(KEY))
    inputs = w.extract_json(KEY).get("provenance", {}).get("inputs", {})
    assert inputs.get("attempt/stream.jsonl") == B.sha((w.kept / KEY / "stream.jsonl").read_bytes())
    assert inputs.get("classify/denials.csv") == B.sha((w.classify / KEY / "denials.csv").read_bytes())
    assert inputs.get(f"attempt/{X.P}") == B.sha((w.kept / KEY / X.P).read_bytes())
    assert "rendered_blocks.csv" in w.read(KEY)


# ------------------------------------------------------------------------------------------------ R16 (detail 6): injections
def test_ev_r16_detail_6_injections_leave_client_records_out_count_the_shared_blocks_and_only_other_causes_are_a_limit():
    rows = [irow(1, "p:1", "date", "reminder", "", 1, 1), irow(2, "p:2", "prompt_snapshot", "client record", "", NA_CR, NA_CR),
            irow(3, "p:3", "hook_success", "hook output", "", 4, SHARED), irow(4, "p:4", "date", "reminder", "", 1, SHARED),
            irow(5, "p:5", "foo", "reminder", "", ("unavailable", "kind not listed"), 1), irow(6, "p:6", "model", "reminder", "", 1, NO_BLOCK),
            irow(7, "p:7", "denial", "denial", "", NO_RESULT, NA_TR), irow(8, "p:8", "denial", "denial", "", 5, NA_TR)]
    e = (X4.ev(injected=rows) or {}).get("injections")
    assert isinstance(e, dict)
    assert (e.get("class"), X4.n(e.get("events")), X4.n(e.get("shared_block")), e.get("limits"), e.get("counterexamples") or []) == (
        "descriptive", 7, 2, ["3 injections with an unavailable measure"], [])


def test_ev_r16_detail_6_shared_blocks_and_client_records_alone_are_no_limit_and_no_event_for_the_records():
    shared = [irow(1, "p:1", "date", "reminder", "", 1, SHARED), irow(2, "p:2", "model", "reminder", "", 1, SHARED),
              irow(3, "p:3", "prompt_snapshot", "client record", "", NA_CR, NA_CR), irow(4, "p:4", "hook_success", "hook output", "", 2, 5)]
    e = (X4.ev(injected=shared) or {}).get("injections")
    assert isinstance(e, dict) and (X4.n(e.get("events")), X4.n(e.get("shared_block")), e.get("limits")) == (3, 2, [])
    records = [irow(1, "p:1", "prompt_snapshot", "client record", "", NA_CR, NA_CR),
               irow(2, "p:2", "deferred_tools_record", "client record", "", NA_CR, NA_CR)]
    e = (X4.ev(injected=records) or {}).get("injections")
    assert isinstance(e, dict) and (X4.n(e.get("events")), X4.n(e.get("shared_block")), e.get("limits")) == (0, 0, [])


def c_world(mkworld, extra=()):
    w = mkworld()
    record = [hook(X.ANN, "SessionStart", X.SS, 10), attachment("date", date=X.DATE), hook(X.HOOK_TXT, "PreToolUse", "PreToolUse:Write", 20),
              attachment("prompt_snapshot", text="Today's date"), *extra,
              blob(messages=[msg("user", X.WRAP_A, X.SH1)])]
    for key, more in ((KEY, ()), ("k0000002", (attachment("diagnostics", items=["d1"]),))):
        w.att(key, cond="C", cprov={"instrument": X4.ins(), "gaps": []}, stream=X.stream5(uresult("t1", X.T1)),
              record={"p1/s1.jsonl": record[:-1] + list(more) + record[-1:]}, denials=[den("gate", "t1"), den("sandbox", "t2")], writes=[])
        X4.put_gate(w, key, [])
    return w


def test_ev_r16_detail_6_end_to_end_a_shared_block_is_counted_and_no_limit_and_another_cause_is_a_limit_and_a_missing_key(mkworld):
    w = c_world(mkworld)
    ok(w, w.run(KEY, "k0000002"))
    clean = w.extract_json(KEY).get("instrument", {}).get("injections")
    other = w.extract_json("k0000002").get("instrument", {}).get("injections")
    assert isinstance(clean, dict) and isinstance(other, dict)
    assert (X4.n(clean.get("events")), X4.n(clean.get("shared_block")), clean.get("limits")) == (4, 2, [])
    assert (X4.n(other.get("events")), X4.n(other.get("shared_block")), other.get("limits")) == (5, 2, ["1 injections with an unavailable measure"])
    t2 = X4.read_t2(w)
    assert X4.evd(t2, "injections")["missing"] == ["k0000002"] and X4.evd(t2, "injections")["runs"] == [KEY, "k0000002"]
    assert X4.asmt(t2, "injections") is None


# ------------------------------------------------------------------------------------------------ I4
def test_ev_i4_two_runs_give_byte_identical_rendered_blocks_csv_injected_csv_and_extract_json(mkworld):
    w = shared_world(mkworld)
    other = w.tmp / "results2"
    other.mkdir()
    ok(w, w.run(KEY))
    second = w.run(KEY, results=other)
    assert second.code == 0 and second.out == f"{other / ('extract-' + w.short)}\n"
    a, c = w.read(KEY), w.read(KEY, other / f"extract-{w.short}")
    for name in ("rendered_blocks.csv", "injected.csv", "extract.json"):
        assert name in a, f"{name} was not written (files: {sorted(a)})"
        assert a[name] == c[name], name
    assert B.read_csv(a["rendered_blocks.csv"]) != []
    assert tree(w.out) == tree(other / f"extract-{w.short}")
