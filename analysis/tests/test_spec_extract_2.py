"""Tests of specs/extraction.md for analysis/extract.py, second part: R9-R10 and "R9-R10 in detail" (items 1-6), checks 6 and 7 of
section 8 (the injected text; the input tokens, times and turns), and check 2 and I4 as they apply to them. Test first, blind, written
from the record and the skeleton (`00b7e60`: contracts returning empty values). Synthetic attempts, classify and score folders are built
under tmp_path (extract_builders.py, extract2_builders.py) in a study repository of the test's own; the command runs as
`main(argv, setup=Setup(repo=<that repository>))` with HOME moved to a temporary folder and `--results` under tmp_path. Expected values
come from the record's words, never from the module's functions. Where the record does not name how `readings` nests its readings, the
tests look the named readings up by name below the top (`find`) and the lines' clocks by value (`holds`); `time_measures` is given the
flat dictionary of the record's names. Nothing here says that later files or measures are absent."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

import extract_builders as B
import extract2_builders as X
from extract_builders import E, b, measure, tree
from extract2_builders import MISSING, asst, attachment, blob, csv_cells, find, holds, hook, instructions, irow, msg, result_event, sums, tb, usage

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "extraction.md"))
KEY = "k0000001"
P = "claude-config/projects/p1/s1.jsonl"
P2 = "claude-config/projects/p1/s2.jsonl"
SS = "SessionStart:startup"
TOKENS = ["input_tokens", "cache_creation_input_tokens", "cache_creation_5m_input_tokens", "cache_creation_1h_input_tokens",
          "cache_read_input_tokens"]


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


def missing(m, cause: str, availability: str = "unavailable") -> bool:
    """A measure that is missing with that cause (its provenance is not asserted): availability, null value, cause."""
    return isinstance(m, dict) and m.get("availability") == availability and m.get("value") is None and m.get("cause") == cause


def unavailable(m: dict, availability: str = "unavailable") -> bool:
    """A measure that is missing, not 0: its availability, a null value and a cause that is a text."""
    return (isinstance(m, dict) and m.get("availability") == availability and m.get("value") is None
            and isinstance(m.get("cause"), str) and m.get("cause") != "")


# ------------------------------------------------------------------------------------------------ the guards
SENTENCES = [
    "each `attachment` entry is one injection of kind `attachment.type`",
    "neither ever stands in for the other (P5)",
    "a kind outside the list is `unavailable`, cause `kind not listed`",
    "cause `no block` or `several blocks`, when not exactly one does",
    "Denial messages are the results the agent received for the seen denials of classify's `denials.csv` (D10)",
    "`hook_success`, `sandbox_instructions` and `skill_listing` `content`",
    "`instructions` the `content` of each element of `files`",
    "`mcp_instructions_delta` every string at any depth of `addedBlocks`",
    "`silent_turn_reminder` and `model` `text`; `edited_text_file` `snippet`; `date` `date`",
    "cause `text field missing`",
    "A text block is an object with `type` `text` and a text `text`, at any depth of an `api-request-blob` entry, inside a message whose "
    "`role` is `user` or `system`, or in the list under a `system` key; blocks with the same text are one",
    "for a kind not listed, every text at any depth of the attachment but its `type`",
    "`unavailable`, cause `shared block`, when another is; `no block`, `several blocks`, or `no text` when every field is empty",
    "its `rendered_bytes` is `not applicable`, cause `a tool result`",
    "`announcement` (`hook_success` whose `hookEvent` is `SessionStart`)",
    "`source` (`<record file>:<line>` from 1, or `denials.csv:<row>` from 1, every row of `denials.csv` counted)",
    "`content_bytes` the sum over its injections where available, `content_unavailable` and `rendered_unavailable` the counts where not "
    "(`shared block` included; `not applicable` counts with neither), and `rendered_bytes` the bytes of the blocks every injection of which is "
    "of that kind (resp. category), each block once",
    "`unavailable`, cause `no client record` or `denials.csv cannot be read`",
    "each line of `stream.jsonl` is `{\"t_mono\", \"t_wall\", \"t_mach\", \"t_mach_cont\", \"raw\"}`; its event is `raw` parsed",
    "The `init` line is the first whose event has `type` `system` and `subtype` `init`; the `result` line the last whose event has `type` "
    "`result`",
    "With no such file, every R9 and R10 measure read from it is `unavailable`, cause `no client record`",
    "a line that does not parse as an object is skipped",
    "each `message.id` once",
    "a count whose check fails is `unknown` alone",
    "`output_tokens` is `score.json`'s `measures.output_tokens`",
    "`(t_mach of client_exit - t_mach of client_start) * numer / denom / 1e6`",
    "`startup_ms`, the `init` line's `t_mach` less `client_start`'s",
    "A measure whose reading is absent is `unavailable`, cause `no result line` or `<reading> missing`",
    "A negative derived time is `unavailable`, cause `negative residual`",
    "recorded as a discrepancy (both readings, their difference) and the measure is `unavailable`, cause `negative residual`, never clipped to 0",
    "`{\"measure\", \"readings\": {name: value}, \"difference\"}`",
    "`hook_cost_ms`, a value `{hook: {\"count\", \"total_ms\"}}`",
    "the text under `raw` of a line of `stream.jsonl`",
    "a line whose `raw` is no text or does not parse is skipped",
    "no `result` line: `unavailable`",
    "Reasoning and output tokens are `score.json`'s, copied",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_ey_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences these tests are built on (whitespace normalised)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_ey_guard_the_skeletons_new_constants_are_the_records_values():
    """Guard: the skeleton's new constants are the record's names and values, and the record names them."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    assert E.INJECTED_COLUMNS == ("order", "source", "kind", "category", "hook", "content_bytes", "content_availability", "content_cause",
                                  "rendered_bytes", "rendered_availability", "rendered_cause")
    assert all(f"`{c}`" in text for c in E.INJECTED_COLUMNS)
    assert E.CATEGORIES == ("announcement", "CLAUDE.md", "hook output", "denial", "client record", "reminder")
    assert all(f"`{c}`" in text for c in E.CATEGORIES)
    assert set(E.TEXT_FIELDS) == {"hook_success", "instructions", "sandbox_instructions", "skill_listing", "mcp_instructions_delta",
                                  "silent_turn_reminder", "model", "edited_text_file", "date", "environment", "deferred_tools_delta",
                                  "session_context"}
    assert all(f"`{k}`" in text for k in E.TEXT_FIELDS)
    assert {k: E.TEXT_FIELDS[k] for k in ("hook_success", "sandbox_instructions", "skill_listing")} == {
        "hook_success": "content", "sandbox_instructions": "content", "skill_listing": "content"}
    assert (E.TEXT_FIELDS["silent_turn_reminder"], E.TEXT_FIELDS["model"], E.TEXT_FIELDS["edited_text_file"], E.TEXT_FIELDS["date"]) == \
        ("text", "text", "snippet", "date")
    assert E.TEXT_FIELDS["mcp_instructions_delta"] == "addedBlocks" and "`addedBlocks`" in text
    assert E.TEXT_FIELDS["instructions"] == "files[].content" and "`files`" in text
    assert set(E.TOKEN_MEASURES) == set(TOKENS)
    assert all(f"`{n}`" in text for n in TOKENS)
    assert E.TOKEN_MEASURES == {"input_tokens": ("input_tokens",), "cache_creation_input_tokens": ("cache_creation_input_tokens",),
                                "cache_creation_5m_input_tokens": ("cache_creation", "ephemeral_5m_input_tokens"),
                                "cache_creation_1h_input_tokens": ("cache_creation", "ephemeral_1h_input_tokens"),
                                "cache_read_input_tokens": ("cache_read_input_tokens",)}
    assert "`cache_creation.ephemeral_5m_input_tokens`" in text and "`cache_creation.ephemeral_1h_input_tokens`" in text
    assert E.CLIENT_STEPS == ("client_start", "client_exit", "wait_end") and all(f"`{s}`" in text for s in E.CLIENT_STEPS)
    assert E.CLOCKS == ("t_mono", "t_wall", "t_mach", "t_mach_cont") and all(f'"{c}"' in text for c in E.CLOCKS)


def test_ey_guard_the_layouts_the_second_cycle_builders_copy_are_the_modules():
    """Guard: the clocks and the steps the builders write are those of harness.py, and score.py reads the stream's `raw`."""
    spec = importlib.util.spec_from_file_location("harness_for_extract2_guard", REPO / "harness" / "harness.py")
    harness = importlib.util.module_from_spec(spec)
    sys.modules["harness_for_extract2_guard"] = harness
    spec.loader.exec_module(harness)
    assert tuple(harness.default_clock()) == E.CLOCKS
    assert set(harness.mach_timebase()) == {"numer", "denom"}
    source = (REPO / "harness" / "harness.py").read_text(encoding="utf-8")
    for step in E.CLIENT_STEPS:
        assert f'marks["{step}"]' in source or f'marks = {{"{step}"' in source, step
    assert set(B.kept_line("{}")) == {"t_mono", "t_wall", "t_mach", "t_mach_cont", "raw"}
    assert set(B.clk(1)) == set(E.CLOCKS)
    assert 'json.loads(line).get("raw")' in (REPO / "analysis" / "score.py").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------------ stream_events (detail 1)
def test_ey_stream_events_gives_the_clocks_and_the_event_of_each_line_whose_raw_parses_to_an_object():
    init = B.kept_line(B.INIT, 0, t_mach=11)
    a = B.kept_line(B.assistant("m1", B.text("x")), 1, t_mach=22)
    bare = json.dumps({"type": "assistant", "message": {"id": "m2", "content": []}})
    only_mach = json.dumps({"t_mach": 33, "raw": json.dumps({"type": "result"})})
    lines = [json.dumps(init), "not json", "[1]", bare, json.dumps(dict(a, raw=5)), json.dumps(dict(a, raw=None)),
             json.dumps(dict(a, raw={"type": "result"})), json.dumps(dict(a, raw="[1]")), json.dumps(dict(a, raw="{not json")),
             json.dumps(dict(a, raw="")), json.dumps(a), only_mach, ""]
    got = [(c, e) for c, e in E.stream_events(lines)]
    assert got == [({k: init[k] for k in E.CLOCKS}, B.INIT), ({k: a[k] for k in E.CLOCKS}, B.assistant("m1", B.text("x"))),
                   ({"t_mach": 33}, {"type": "result"})]


def test_ey_stream_events_keeps_every_event_in_order_whatever_its_type_and_does_not_deduplicate():
    events = [B.INIT, B.assistant("m1", B.text("one")), B.assistant("m1", B.text("one")), B.user_result("t"), B.RESULT,
              {"type": "rate_limit_event"}, B.RESULT]
    got = E.stream_events(B.kept_lines(events))
    assert [e for _, e in got] == events
    assert [c["t_mach"] for c, _ in got] == [5_000_000_000 + 1000 * i for i in range(len(events))]


# ------------------------------------------------------------------------------------------------ client_record (detail 2)
def test_ey_client_record_reads_every_jsonl_of_the_projects_in_name_order_with_its_source_and_skips_what_is_no_object(tmp_path):
    att = tmp_path / "att"
    rec = att / "claude-config" / "projects"
    files = {"p2/a.jsonl": [{"n": "p2a1"}], "p1/s2.jsonl": [{"n": "s2-1"}, {"n": "s2-2"}],
             "p1/s10.jsonl": ["not json", {"n": "s10-2"}, "[1, 2]", "42", "", {"n": "s10-6"}, '"text"', "null", "{broken"],
             "p1/notes.txt": [{"n": "txt"}], "p1/deeper/x.jsonl": [{"n": "deep"}], "top.jsonl": [{"n": "top"}]}
    for rel, lines in files.items():
        B._write(rec, rel, X.dumps(lines))
    got = [(s, e["n"]) for s, e in E.client_record(att)]
    assert got == [("claude-config/projects/p1/s10.jsonl:2", "s10-2"), ("claude-config/projects/p1/s10.jsonl:6", "s10-6"),
                   ("claude-config/projects/p1/s2.jsonl:1", "s2-1"), ("claude-config/projects/p1/s2.jsonl:2", "s2-2"),
                   ("claude-config/projects/p2/a.jsonl:1", "p2a1")]
    assert E.client_record(tmp_path / "no-such-attempt") == [] and E.client_record(att / "claude-config") == []
    assert [e for _, e in E.client_record(att)] != []


# ------------------------------------------------------------------------------------------------ injections: kinds, categories, order
def test_ey_injections_one_row_per_attachment_then_per_denial_with_its_kind_category_hook_and_source():
    entries = [("claude-config/projects/p1/s1.jsonl:1", {"type": "queue-operation"}),
               ("claude-config/projects/p1/s1.jsonl:2", hook("hi ñ", "SessionStart", "SessionStart:resume")),
               ("claude-config/projects/p1/s1.jsonl:3", hook("out", "PreToolUse", "PreToolUse:Write")),
               ("claude-config/projects/p1/s1.jsonl:4", hook("nameless", "PostToolUse", None)),
               ("claude-config/projects/p1/s1.jsonl:5", hook("no event", None, "H:x")),
               ("claude-config/projects/p1/s1.jsonl:6", instructions("one", "två")),
               ("claude-config/projects/p1/s1.jsonl:7", attachment("date", date="2026-12-18")),
               ("claude-config/projects/p1/s1.jsonl:8", attachment("skill_listing", content="skills")),
               ("claude-config/projects/p1/s1.jsonl:9", attachment("sandbox_instructions", content="sandbox")),
               ("claude-config/projects/p1/s1.jsonl:10", attachment("edited_text_file", snippet="def f(): pass")),
               ("claude-config/projects/p1/s1.jsonl:11", attachment("silent_turn_reminder", text="quiet")),
               ("claude-config/projects/p1/s1.jsonl:12", {"type": "user", "message": {"role": "user", "content": "attachment"}})]
    # D10: the injected denials are the seen rows of the hook, the kit or the client, their bytes those of the result the agent received
    # (not classify's first line); a row of another kind, or unseen, is none.
    denials = [{"kind": "gate", "call": "t1", "seen": "true", "text": "Denied first line", "hook": ""},
               {"kind": "apart", "call": "t3", "seen": "true", "text": "apart"},
               {"kind": "permission", "call": "t2", "seen": "true", "text": "Refused"}]
    got = E.injections(entries, denials, {"t1": "Denied: ñ\nand the rest", "t2": "Refused for good", "t3": "apart"})
    nb = ("unavailable", "no block")
    assert [{c: r[c] for c in E.INJECTED_COLUMNS} for r in got] == [
        irow(1, "claude-config/projects/p1/s1.jsonl:2", "hook_success", "announcement", "SessionStart:resume", b("hi ñ"), nb),
        irow(2, "claude-config/projects/p1/s1.jsonl:3", "hook_success", "hook output", "PreToolUse:Write", b("out"), nb),
        irow(3, "claude-config/projects/p1/s1.jsonl:4", "hook_success", "hook output", "", b("nameless"), nb),
        irow(4, "claude-config/projects/p1/s1.jsonl:5", "hook_success", "hook output", "H:x", b("no event"), nb),
        irow(5, "claude-config/projects/p1/s1.jsonl:6", "instructions", "CLAUDE.md", "", b("one") + b("två"), nb),
        irow(6, "claude-config/projects/p1/s1.jsonl:7", "date", "reminder", "", b("2026-12-18"), nb),
        irow(7, "claude-config/projects/p1/s1.jsonl:8", "skill_listing", "reminder", "", b("skills"), nb),
        irow(8, "claude-config/projects/p1/s1.jsonl:9", "sandbox_instructions", "reminder", "", b("sandbox"), nb),
        irow(9, "claude-config/projects/p1/s1.jsonl:10", "edited_text_file", "reminder", "", b("def f(): pass"), nb),
        irow(10, "claude-config/projects/p1/s1.jsonl:11", "silent_turn_reminder", "reminder", "", b("quiet"), nb),
        irow(11, "denials.csv:1", "denial", "denial", "", b("Denied: ñ\nand the rest"), ("not applicable", "a tool result")),
        irow(12, "denials.csv:3", "denial", "denial", "", b("Refused for good"), ("not applicable", "a tool result"))]
    assert all(isinstance(r["order"], int) for r in got)
    assert all(isinstance(r["content_bytes"], int) and not isinstance(r["content_bytes"], bool) for r in got)


def test_ey_injections_the_content_bytes_of_each_kind_are_the_utf8_bytes_of_the_text_fields_of_the_record():
    kinds = [("mcp", attachment("mcp_instructions_delta", addedBlocks=["aé", {"x": "bcd", "y": ["ef", {"z": "g"}]}, 5, None, True]),
              b("aé") + 3 + 2 + 1),
             ("instructions two files", instructions("Regla uno.\n", "Regla dos é"), b("Regla uno.\n") + b("Regla dos é")),
             ("instructions one file", instructions("日本"), 6), ("model", attachment("model", text="é🙂"), 6),
             ("date", attachment("date", date="2026-12-18"), 10), ("snippet", attachment("edited_text_file", snippet="é"), 2),
             ("hook empty content", hook(""), 0), ("instructions with an empty file", instructions("", "ab"), 2),
             ("skill listing, other fields ignored", attachment("skill_listing", content="abc", names=["long list of names"]), 3)]
    got = E.injections([(f"f:{i}", e) for i, (_, e, _) in enumerate(kinds, 1)], [])
    assert len(got) == len(kinds)
    for (name, _, expected), r in zip(kinds, got):
        assert (r["content_bytes"], r["content_availability"], r["content_cause"]) == (expected, "available", ""), name


@pytest.mark.parametrize("entry", [attachment("hook_success", hookEvent="SessionStart"),
                                   attachment("hook_success", hookEvent="SessionStart", content=None),
                                   attachment("hook_success", hookEvent="SessionStart", content=5),
                                   attachment("hook_success", hookEvent="SessionStart", content=["a"]),
                                   attachment("instructions"), attachment("instructions", files="text"),
                                   attachment("instructions", files=[{"path": "a"}]),
                                   attachment("model", content="wrong field"), attachment("date"), attachment("edited_text_file", text="x"),
                                   attachment("mcp_instructions_delta"), attachment("silent_turn_reminder")],
                         ids=["no content", "null content", "number content", "list content", "no files", "files not a list",
                              "file without content", "model with content", "no date",
                              "snippet missing", "no addedBlocks", "no text"])
def test_ey_injections_a_listed_kind_whose_field_is_missing_or_no_text_has_no_content_bytes_not_zero(entry):
    got = E.injections([("f:1", entry)], [])
    assert len(got) == 1
    assert (got[0]["content_bytes"], got[0]["content_availability"], got[0]["content_cause"]) == ("", "unavailable", "text field missing")


# ------------------------------------------------------------------------------------------------ injections: rendered bytes
T = "Contents of CLAUDE.md:\n\nRegla uno.\n"
RENDERED = [
    # (id, attachment, entries after it, expected rendered: bytes or (availability, cause))
    ("wrapper kept", hook("Regla ñ", "PreToolUse", "H:a"), [blob(messages=[msg("user", "A <wrap>Regla ñ</wrap> B")])], b("A <wrap>Regla ñ</wrap> B")),
    ("no block", hook("nowhere"), [blob(messages=[msg("user", "something else")])], ("unavailable", "no block")),
    ("no blob at all", hook("nowhere"), [{"type": "user"}], ("unavailable", "no block")),
    ("two blocks, two texts", hook("twice"), [blob(messages=[msg("user", "x twice"), msg("system", "twice y")])],
     ("unavailable", "several blocks")),
    ("two blocks in two requests", hook("twice"), [blob(messages=[msg("user", "x twice")]), blob(messages=[msg("user", "y twice")])],
     ("unavailable", "several blocks")),
    ("the same block twice in one request", hook("once"), [blob(messages=[msg("user", "see once", "see once")])], b("see once")),
    ("the same block in two requests", hook("once"), [blob(messages=[msg("user", "see once")]), blob(messages=[msg("user", "see once")])],
     b("see once")),
    ("one block among others that do not hold it", hook("once"), [blob(messages=[msg("user", "no", "the once block", "nor")])],
     b("the once block")),
    ("a block under the system key", hook("sys text"), [blob(system=["prefix sys text suffix"])], b("prefix sys text suffix")),
    ("a block under a system message", hook("sys text"), [blob(messages=[msg("system", "m sys text")])], b("m sys text")),
    ("a block only in an assistant message", hook("said"), [blob(messages=[msg("assistant", "it said so")])], ("unavailable", "no block")),
    ("an assistant message and a user one", hook("said"), [blob(messages=[msg("assistant", "it said so"), msg("user", "you said it")])],
     b("you said it")),
    ("deep in a user message", hook("deep"),
     [blob(messages=[{"role": "user", "content": [{"type": "tool_result", "content": [tb("a deep one")]}]}])], b("a deep one")),
    ("deep under another key of the blob", hook("deep"),
     [{"type": "api-request-blob", "a": {"b": [{"c": {"role": "user", "content": [tb("far deep")]}}]}}], b("far deep")),
    ("not a text block: another type", hook("typed"),
     [blob(messages=[{"role": "user", "content": [{"type": "input_text", "text": "typed here"}]}])], ("unavailable", "no block")),
    ("not a text block: the text is not a text", hook("typed"),
     [blob(messages=[{"role": "user", "content": [{"type": "text", "text": ["typed here"]}]}])], ("unavailable", "no block")),
    ("not a text block: a plain string content", hook("plain"), [blob(messages=[{"role": "user", "content": "plain text here"}])],
     ("unavailable", "no block")),
    ("not an api-request-blob entry", hook("outside"),
     [{"type": "user", "message": {"role": "user", "content": [tb("outside the blob")]}}], ("unavailable", "no block")),
    ("two files in one block", instructions("Regla uno.\n", "Regla dos"), [blob(messages=[msg("user", "A Regla uno.\n..Regla dos Z")])],
     b("A Regla uno.\n..Regla dos Z")),
    ("two files, no block holds both", instructions("alpha", "omega"), [blob(messages=[msg("user", "alpha only", "omega only")])],
     ("unavailable", "no block")),
    ("two files, one block holds both and one holds a file", instructions("alpha", "omega"),
     [blob(messages=[msg("user", "omega only", "both alpha omega")])], b("both alpha omega")),
    ("a kind not listed: every text at any depth but its type", attachment("foo_kind", a="alpha", n={"c": ["beta", {"d": "gamma"}]}, k=5),
     [blob(messages=[msg("user", "alpha beta", "x alpha beta gamma y")])], b("x alpha beta gamma y")),
    ("a kind not listed, no block holds all", attachment("foo_kind", a="alpha", n={"c": "beta"}), [blob(messages=[msg("user", "alpha", "beta")])],
     ("unavailable", "no block")),
    ("every field empty", hook(""), [blob(messages=[msg("user", "anything")])], ("unavailable", "no text")),
]


@pytest.mark.parametrize("name, att, after, expected", RENDERED, ids=[r[0] for r in RENDERED])
def test_ey_injections_rendered_bytes_are_those_of_the_one_text_block_that_holds_the_text_fields(name, att, after, expected):
    entries = [("f:1", att)] + [(f"f:{i}", e) for i, e in enumerate(after, 2)]
    got = E.injections(entries, [])
    assert len(got) == 1
    r = got[0]
    if isinstance(expected, int):
        assert (r["rendered_bytes"], r["rendered_availability"], r["rendered_cause"]) == (expected, "available", "")
    else:
        assert (r["rendered_bytes"], r["rendered_availability"], r["rendered_cause"]) == ("", expected[0], expected[1])


def test_ey_injections_the_block_is_looked_for_in_the_whole_record_not_only_after_the_attachment():
    entries = [("f:1", blob(messages=[msg("user", "before: late text")])), ("f:2", hook("late text"))]
    got = E.injections(entries, [])
    assert [(r["rendered_bytes"], r["rendered_availability"]) for r in got] == [(b("before: late text"), "available")]


def test_ey_injections_the_content_does_not_stand_in_for_the_rendered_bytes_nor_the_reverse():
    entries = [("f:1", hook("kept text")), ("f:2", hook("not found")), ("f:3", attachment("foo_kind", a="alpha")),
               ("f:4", blob(messages=[msg("user", "W kept text W", "alpha")]))]
    got = E.injections(entries, [])
    assert [(r["content_bytes"], r["content_availability"], r["rendered_bytes"], r["rendered_availability"]) for r in got] == [
        (9, "available", b("W kept text W"), "available"), (9, "available", "", "unavailable"),
        ("", "unavailable", b("alpha"), "available")]


# ------------------------------------------------------------------------------------------------ injected_measures
def _row(kind, category, content, rendered, order=1) -> dict:
    return irow(order, f"s:{order}", kind, category, "", content, rendered)


def test_ey_injected_measures_sum_each_measure_where_it_is_available_and_count_where_it_is_not():
    na = ("not applicable", "a tool result")
    nb = ("unavailable", "no block")
    kl = ("unavailable", "kind not listed")
    # D10: rendered_bytes of a kind (category) are the bytes of the blocks all of whose injections are of it, each block once; the two
    # `hook output` injections that share a block (rows 2 and 3, "shared block") bring that block's bytes, though neither has them of its own.
    shared = ("unavailable", "shared block")
    rows = [_row("hook_success", "announcement", 10, 30, 1), _row("hook_success", "hook output", 5, shared, 2),
            _row("hook_success", "hook output", 7, shared, 3), _row("instructions", "CLAUDE.md", 20, 25, 4),
            _row("date", "reminder", 0, 2, 5), _row("foo", "reminder", kl, 9, 6), _row("model", "reminder", 3, nb, 7),
            _row("denial", "denial", 4, na, 8), _row("denial", "denial", 6, na, 9)]

    def blk(n, nbytes, kinds, orders, content):
        return {"block": n, "bytes": nbytes, "kinds": kinds, "injections": orders, "content_bytes": content, "wrapper_bytes": nbytes - content,
                "shared": "true" if " " in orders else "false"}
    blocks = [blk(1, 30, "hook_success", "1", 10), blk(2, 12, "hook_success", "2 3", 12), blk(3, 25, "instructions", "4", 20),
              blk(4, 2, "date", "5", 0), blk(5, 9, "foo", "6", 0)]
    got = E.injected_measures(rows, blocks)
    assert got.get("injected_by_kind") == measure({
        "hook_success": sums(3, 22, 0, 42, 2), "instructions": sums(1, 20, 0, 25, 0), "date": sums(1, 0, 0, 2, 0),
        "foo": sums(1, 0, 1, 9, 0), "model": sums(1, 3, 0, 0, 1), "denial": sums(2, 10, 0, 0, 0)})
    assert got.get("injected_by_category") == measure({
        "announcement": sums(1, 10, 0, 30, 0), "hook output": sums(2, 12, 0, 12, 2), "CLAUDE.md": sums(1, 20, 0, 25, 0),
        "reminder": sums(3, 3, 1, 11, 1), "denial": sums(2, 10, 0, 0, 0)})


def test_ey_injected_measures_of_a_record_with_no_injection_is_an_available_empty_value_not_unavailable():
    # D10 adds the measure `rendered_blocks`, which is a measured zero here, so the result is no longer just the two totals.
    got = E.injected_measures([], [])
    assert got.get("injected_by_kind") == measure({}) and got.get("injected_by_category") == measure({})
    assert got.get("rendered_blocks") == measure({"blocks": 0, "bytes": 0, "mixed_blocks": 0, "mixed_bytes": 0})


# ------------------------------------------------------------------------------------------------ token_measures (detail 5)
U1, U2, U3 = usage(10, 100, 1000, 60, 40, 5), usage(7, 0, 500, 0, 0, 6), usage(3, 20, 0, 20, 0, 7)
SUMS = {"input_tokens": 20, "cache_creation_input_tokens": 120, "cache_creation_5m_input_tokens": 80,
        "cache_creation_1h_input_tokens": 40, "cache_read_input_tokens": 1500}
RESULT_OK = result_event(usage(20, 120, 1500, 80, 40, 18))


def entries_of(*items) -> list:
    return [(f"f:{i}", e) for i, e in enumerate(items, 1)]


def test_ey_token_measures_sum_the_five_counts_over_the_assistant_entries_each_id_once_and_check_them_against_the_result():
    entries = entries_of(asst("m1", U1), {"type": "user"}, asst("m1", U1), asst("m2", U2), asst("m3", U3), asst("m2", dict(U2)),
                         {"type": "attachment", "attachment": {"type": "date"}, "message": {"id": "m9", "usage": usage(99, 99, 99, 9, 9)}})
    measures, checks = E.token_measures(entries, RESULT_OK)
    assert {n: measures.get(n) for n in TOKENS} == {n: measure(v) for n, v in SUMS.items()}
    assert {n: checks.get(n) for n in TOKENS} == {n: {"record_sum": v, "result": v, "check": "equal"} for n, v in SUMS.items()}


def test_ey_token_measures_a_count_whose_check_fails_is_unknown_alone_and_the_others_are_kept():
    entries = entries_of(asst("m1", U1), asst("m2", U2), asst("m3", U3))
    r = result_event(usage(20, 120, 1499, 80, 40, 18))
    measures, checks = E.token_measures(entries, r)
    assert unavailable(measures.get("cache_read_input_tokens"), "unknown")
    assert checks.get("cache_read_input_tokens") == {"record_sum": 1500, "result": 1499, "check": "failed"}
    assert {n: measures.get(n) for n in TOKENS if n != "cache_read_input_tokens"} == {n: measure(v) for n, v in SUMS.items()
                                                                                   if n != "cache_read_input_tokens"}
    assert all(checks.get(n)["check"] == "equal" for n in TOKENS if n != "cache_read_input_tokens")
    for name in TOKENS:                    # each count fails alone
        bad = {"input_tokens": 21, "cache_creation_input_tokens": 121, "cache_creation_5m_input_tokens": 81,
               "cache_creation_1h_input_tokens": 41, "cache_read_input_tokens": 1501}[name]
        u = usage(20, 120, 1500, 80, 40)
        if name.startswith("cache_creation_5m"):
            u["cache_creation"]["ephemeral_5m_input_tokens"] = bad
        elif name.startswith("cache_creation_1h"):
            u["cache_creation"]["ephemeral_1h_input_tokens"] = bad
        else:
            u[name] = bad
        measures, _ = E.token_measures(entries, result_event(u))
        assert [n for n in TOKENS if measures.get(n)["availability"] == "unknown"] == [name], name
        assert all(measures.get(n)["availability"] == "available" for n in TOKENS if n != name)


def test_ey_token_measures_with_no_result_line_the_sums_stand_and_the_check_is_unavailable():
    measures, checks = E.token_measures(entries_of(asst("m1", U1), asst("m2", U2), asst("m3", U3)), None)
    assert {n: measures.get(n) for n in TOKENS} == {n: measure(v) for n, v in SUMS.items()}
    assert {n: checks.get(n) for n in TOKENS} == {n: {"record_sum": v, "result": None, "check": "unavailable"} for n, v in SUMS.items()}


def test_ey_token_measures_an_id_with_two_counts_makes_that_count_unknown_and_not_the_others():
    entries = entries_of(asst("m1", U1), asst("m2", U2), asst("m3", U3), asst("m2", usage(8, 0, 500, 0, 0, 6)))
    measures, checks = E.token_measures(entries, RESULT_OK)
    assert unavailable(measures.get("input_tokens"), "unknown")
    assert {n: measures.get(n) for n in TOKENS if n != "input_tokens"} == {n: measure(v) for n, v in SUMS.items() if n != "input_tokens"}
    assert set(checks) >= set(TOKENS)


def test_ey_token_measures_a_result_line_with_no_count_for_one_leaves_that_count_unknown_and_the_others_kept():
    u = usage(20, 120, 1500, 80, 40, 18)
    del u["cache_read_input_tokens"]
    measures, checks = E.token_measures(entries_of(asst("m1", U1), asst("m2", U2), asst("m3", U3)), result_event(u))
    assert unavailable(measures.get("cache_read_input_tokens"), "unknown")
    assert checks.get("cache_read_input_tokens")["result"] is None and checks.get("cache_read_input_tokens")["record_sum"] == 1500
    assert {n: measures.get(n) for n in TOKENS if n != "cache_read_input_tokens"} == {
        n: measure(v) for n, v in SUMS.items() if n != "cache_read_input_tokens"}


def test_ey_token_measures_a_sum_of_zero_is_a_measured_zero_that_stays_zero():
    z = usage(0, 0, 0, 0, 0, 4)
    measures, checks = E.token_measures(entries_of(asst("m1", z), asst("m2", dict(z))), result_event(usage(0, 0, 0, 0, 0, 8)))
    assert {n: measures.get(n) for n in TOKENS} == {n: measure(0) for n in TOKENS}
    assert all(checks.get(n) == {"record_sum": 0, "result": 0, "check": "equal"} for n in TOKENS)


# ------------------------------------------------------------------------------------------------ readings (detail 6)
C0, C1, C2, CW = B.clk(24_000_000_000, 1), B.clk(24_090_000_000, 2), B.clk(24_100_000_000, 3), B.clk(24_095_000_000, 4)
CI, CR = B.clk(24_003_000_000, 5), B.clk(24_092_000_000, 6)
RUN = {"key": KEY, "clock": {"timebase": {"numer": 125, "denom": 3},
                             "steps": {"assembled": B.clk(1), "client_start": C0, "client_exit": C1, "wait_end": C2, "final_commit": CW}}}
RES = {"type": "result", "subtype": "success", "duration_ms": 9000, "duration_api_ms": 1500, "num_turns": 4,
       "usage": usage(1, 2, 3, 1, 1, 1)}
HOOKS = [("p1/s1.jsonl", 2, hook("a", "SessionStart", SS, 120)), ("p1/s1.jsonl", 3, hook("b", "PreToolUse", "PreToolUse:Write", 40)),
         ("p1/s1.jsonl", 4, hook("c", "PreToolUse", "PreToolUse:Write", 15))]


def test_ey_readings_keeps_each_reading_as_read_with_the_four_clocks_and_the_hooks_with_their_source():
    entries = [(f"claude-config/projects/{f}:{n}", e) for f, n, e in HOOKS] + [("claude-config/projects/p1/s1.jsonl:5", asst("m1", U1))]
    got = E.readings(RUN, CI, (CR, RES), entries)
    assert find(got, "timebase") == {"numer": 125, "denom": 3}
    assert (find(got, "client_start"), find(got, "client_exit"), find(got, "wait_end")) == (C0, C1, C2)
    assert holds(got, CI) and holds(got, CR)
    assert (find(got, "duration_ms"), find(got, "duration_api_ms"), find(got, "num_turns")) == (9000, 1500, 4)
    assert find(got, "hooks") == [{"source": "claude-config/projects/p1/s1.jsonl:2", "hook": SS, "duration_ms": 120},
                                  {"source": "claude-config/projects/p1/s1.jsonl:3", "hook": "PreToolUse:Write", "duration_ms": 40},
                                  {"source": "claude-config/projects/p1/s1.jsonl:4", "hook": "PreToolUse:Write", "duration_ms": 15}]


def test_ey_readings_a_reading_that_is_absent_is_null_not_zero_and_not_left_out():
    got = E.readings(None, None, None, [])
    for name in ("timebase", "client_start", "client_exit", "wait_end", "duration_ms", "duration_api_ms", "num_turns"):
        assert find(got, name) is None, name
    got = E.readings({"clock": {"timebase": {"numer": 1, "denom": 1}, "steps": {"client_start": C0}}}, None, None, [])
    assert find(got, "client_start") == C0 and find(got, "client_exit") is None and find(got, "wait_end") is None
    assert find(got, "timebase") == {"numer": 1, "denom": 1} and find(got, "duration_api_ms") is None
    got = E.readings(RUN, CI, (CR, {"type": "result"}), [])
    assert (find(got, "duration_ms"), find(got, "duration_api_ms"), find(got, "num_turns")) == (None, None, None)
    assert holds(got, CR)


# ------------------------------------------------------------------------------------------------ time_measures (detail 6)
def found(numer=125, denom=3, start=24_000_000_000, exit_=24_090_000_000, init=24_003_000_000, api=1500, turns=4, hooks=()) -> dict:
    """The record's readings under the record's names (flat)."""
    return {"timebase": {"numer": numer, "denom": denom}, "client_start": B.clk(start, 1), "client_exit": B.clk(exit_, 2),
            "wait_end": B.clk(exit_ + 1000, 3), "init": None if init is None else B.clk(init, 5), "result": B.clk(exit_ - 1000, 6),
            "duration_ms": 9000, "duration_api_ms": api, "num_turns": turns, "hooks": list(hooks)}


@pytest.mark.parametrize("numer, denom, start, exit_, init, api",
                         [(125, 3, 24_000_000_000, 24_090_000_000, 24_003_000_000, 1500),
                          (1, 1, 7_000_000_000, 11_000_000_000, 7_250_000_000, 1000),
                          (1, 1, 5, 5, 5, 0)], ids=["125/3", "1/1", "all zero"])
def test_ey_time_measures_are_the_records_formulas_on_the_mach_clock_and_the_timebase(numer, denom, start, exit_, init, api):
    got, discrepancies = E.time_measures(found(numer, denom, start, exit_, init, api, 4))
    local = (exit_ - start) * numer / denom / 1e6
    assert got.get("local_time_ms") == measure(local)
    assert got.get("api_time_ms") == measure(api, provenance="observed")
    assert got.get("rest_of_local_time_ms") == measure(local - api)
    assert got.get("startup_ms") == measure((init - start) * numer / denom / 1e6)
    assert got.get("turns") == measure(4, provenance="observed")
    assert discrepancies == []


def test_ey_time_measures_a_known_value_of_each_derived_time():
    got, _ = E.time_measures(found())
    assert [(got.get(n) or {}).get("value") for n in ("local_time_ms", "rest_of_local_time_ms", "startup_ms")] == [3750.0, 2250.0, 125.0]


def test_ey_time_measures_a_negative_residual_is_unavailable_and_recorded_as_a_discrepancy_never_clipped():
    got, discrepancies = E.time_measures(found(1, 1, 1_000_000_000, 3_000_000_000, 1_000_000_000 - 5_000_000, 2500))
    assert got.get("local_time_ms") == measure(2000.0)
    assert missing(got.get("rest_of_local_time_ms"), "negative residual") and missing(got.get("startup_ms"), "negative residual")
    by = {d["measure"]: d for d in discrepancies}
    assert set(by) == {"rest_of_local_time_ms", "startup_ms"} and len(discrepancies) == 2
    assert sorted(by["rest_of_local_time_ms"]["readings"].values()) == [2000.0, 2500]
    assert by["rest_of_local_time_ms"]["difference"] == -500.0
    assert by["startup_ms"]["difference"] < 0 and len(by["startup_ms"]["readings"]) == 2


def test_ey_time_measures_a_negative_local_time_is_unavailable_too():
    got, discrepancies = E.time_measures(found(1, 1, 3_000_000_000, 1_000_000_000, 3_000_000_000, 100))
    assert missing(got.get("local_time_ms"), "negative residual")
    assert [d["measure"] for d in discrepancies if d["measure"] == "local_time_ms"] == ["local_time_ms"]


def test_ey_time_measures_with_no_result_line_the_api_time_and_the_turns_are_unavailable_but_not_the_local_time_and_start_up():
    f = found()
    f.update(result=None, duration_ms=None, duration_api_ms=None, num_turns=None)
    got, discrepancies = E.time_measures(f)
    assert missing(got.get("api_time_ms"), "no result line") and missing(got.get("turns"), "no result line")
    assert unavailable(got.get("rest_of_local_time_ms"))
    assert got.get("local_time_ms") == measure(3750.0) and got.get("startup_ms") == measure(125.0)
    assert discrepancies == []


@pytest.mark.parametrize("missing", ["client_start", "client_exit", "timebase", "init"])
def test_ey_time_measures_a_missing_reading_makes_what_needs_it_unavailable_with_a_cause_never_zero(missing):
    f = found()
    f[missing] = None
    got, discrepancies = E.time_measures(f)
    needs = {"client_start": ["local_time_ms", "rest_of_local_time_ms", "startup_ms"], "client_exit": ["local_time_ms", "rest_of_local_time_ms"],
             "timebase": ["local_time_ms", "rest_of_local_time_ms", "startup_ms"], "init": ["startup_ms"]}[missing]
    for name in needs:
        assert unavailable(got.get(name)), name
    assert missing in got[needs[0]]["cause"] or missing == "timebase"
    assert got.get("api_time_ms") == measure(1500, provenance="observed") and got.get("turns") == measure(4, provenance="observed")
    assert discrepancies == []


def test_ey_time_measures_the_hook_cost_is_the_count_and_the_total_of_each_durationms_by_hook_name():
    hooks = [{"source": "f:2", "hook": SS, "duration_ms": 120}, {"source": "f:3", "hook": "PreToolUse:Write", "duration_ms": 40},
             {"source": "f:4", "hook": "PreToolUse:Write", "duration_ms": 15}, {"source": "f:5", "hook": "Stop", "duration_ms": 0}]
    got, _ = E.time_measures(found(hooks=hooks))
    assert got.get("hook_cost_ms") == measure({SS: {"count": 1, "total_ms": 120}, "PreToolUse:Write": {"count": 2, "total_ms": 55},
                                            "Stop": {"count": 1, "total_ms": 0}})


def test_ey_time_measures_a_record_with_no_hook_has_an_available_empty_hook_cost_and_no_record_has_none():
    got, _ = E.time_measures(found(hooks=[]))
    assert got.get("hook_cost_ms") == measure({})
    f = found()
    f["hooks"] = None
    got, _ = E.time_measures(f)
    assert missing(got.get("hook_cost_ms"), "no client record")


# ------------------------------------------------------------------------------------------------ the end to end world (R9, check 6)
SS_TXT = "Actuarii: sesión activa ñ"
MD1, MD2 = "Regla uno.\n", "Regla dos é"
DATE, MODEL_TXT, HOOK_TXT = "2026-12-18", "Model note", "hook says no"
WRAP_SS = f"<system-reminder>\nSessionStart:startup hook success: {SS_TXT}\n</system-reminder>"
WRAP_MD = f"Contents of CLAUDE.md (project instructions):\n\n{MD1}\nContents of b.md:\n\n{MD2}\n"
SYS_DATE = f"Today's date is {DATE}."
HOOK_A, HOOK_B = f"PreToolUse:Write hook says: {HOOK_TXT}", f"{HOOK_TXT} (second copy)"
FOO_BLK = "foo kind: alpha / beta"
ASSISTANT_BLK = f"{MODEL_TXT} appears here"
# D10: the injected denials are the seen rows of the hook, the kit or the client; their bytes are those of the tool result in the stream
# (D1 has three lines, classify's `text` only the first), not classify's text.
D1, D2 = "Denied: tests/x.py ñ\nthe agent read this line too", "Refused: silabas/y.py"
DENIALS = [{"kind": "gate", "call": "t1", "path": "tests/x.py", "text": "Denied: tests/x.py ñ", "seen": "true"},
           {"kind": "kit", "call": "t2", "path": "silabas/y.py", "text": "Refused: silabas/y.py", "seen": "true"}]
BLOB1 = blob(system=[SYS_DATE], messages=[msg("user", WRAP_SS, WRAP_MD, HOOK_A, FOO_BLK), msg("system", HOOK_B), msg("assistant", ASSISTANT_BLK)])
BLOB2 = blob(messages=[msg("user", WRAP_SS)])
RECORD1 = [{"type": "queue-operation", "operation": "enqueue"},
           hook(SS_TXT, "SessionStart", SS, 120), "this is not json {",
           instructions(MD1, MD2), attachment("date", date=DATE), attachment("model", text=MODEL_TXT),
           hook(HOOK_TXT, "PreToolUse", "PreToolUse:Write", 40), attachment("foo_kind", a="alpha", b={"c": "beta"}),
           attachment("silent_turn_reminder", note="no text field"), BLOB1]
RECORD2 = [BLOB2, asst("m1", U1), asst("m2", U2), asst("m1", U1), asst("m3", U3)]


def stream_for(init_mach=24_003_000_000, result_mach=24_092_000_000, api=1500, turns=4, ures=None, with_result=True, ms=9000) -> list:
    out = [B.kept_line(B.INIT, 0, t_mach=init_mach)]
    out.append(B.kept_line(B.assistant("s1", B.text("hello")), 1))
    if with_result:
        out.append(B.kept_line(result_event(ures if ures is not None else usage(20, 120, 1500, 80, 40, 18), duration_ms=ms,
                                            duration_api_ms=api, num_turns=turns), 2, t_mach=result_mach))
    # the results the agent received for the injected denials (D10), after the lines other tests index by position
    for i, (call, text) in enumerate((("t1", D1), ("t2", D2)), start=3):
        out.append(B.kept_line({"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": call, "content": text, "is_error": True}]}}, i))
    return out


CLOCK = {"timebase": {"numer": 125, "denom": 3}, "steps": {"assembled": B.clk(1), "client_start": C0, "client_exit": C1, "wait_end": C2}}


def full_world(mkworld, **over):
    w = mkworld(sub=over.pop("sub", None))
    args = dict(stream=stream_for(), record={"p1/s1.jsonl": RECORD1, "p1/s2.jsonl": RECORD2}, denials=DENIALS, clock=CLOCK,
                scr={"measures": {"output_tokens": {"value": 777, "availability": "available", "provenance": "derived"}},
                     "output_tokens": {"value": 777, "reasoning": 55}}, writes=[])
    args.update(over)
    w.att(KEY, **args)
    return w


def expected_rows() -> list:
    nb, sev = ("unavailable", "no block"), ("unavailable", "several blocks")
    return [irow(1, f"{P}:2", "hook_success", "announcement", SS, b(SS_TXT), b(WRAP_SS)),
            irow(2, f"{P}:4", "instructions", "CLAUDE.md", "", b(MD1) + b(MD2), b(WRAP_MD)),
            irow(3, f"{P}:5", "date", "reminder", "", b(DATE), b(SYS_DATE)),
            irow(4, f"{P}:6", "model", "reminder", "", b(MODEL_TXT), nb),
            irow(5, f"{P}:7", "hook_success", "hook output", "PreToolUse:Write", b(HOOK_TXT), sev),
            irow(6, f"{P}:8", "foo_kind", "reminder", "", ("unavailable", "kind not listed"), b(FOO_BLK)),
            irow(7, f"{P}:9", "silent_turn_reminder", "reminder", "", ("unavailable", "text field missing"), ("unavailable", "no text")),
            irow(8, "denials.csv:1", "denial", "denial", "", b(D1), ("not applicable", "a tool result")),
            irow(9, "denials.csv:2", "denial", "denial", "", b(D2), ("not applicable", "a tool result"))]


def injected_rows(w: B.World) -> list[dict]:
    files = w.read(KEY)
    assert "injected.csv" in files, f"injected.csv was not written (files: {sorted(files)})"
    return B.read_csv(files["injected.csv"])


def check_rows(got: list[dict]) -> None:
    expected = expected_rows()
    assert len(got) == len(expected)
    for g, e in zip(got, expected):
        if e["kind"] == "silent_turn_reminder":              # the cause of "no text" is read leniently: a field missing, every field empty
            assert {k: v for k, v in g.items() if k != "rendered_cause"} == {k: csv_cells(e)[k] for k in g if k != "rendered_cause"}
            assert g["rendered_cause"] != ""
        else:
            assert g == csv_cells(e)


def test_ey_check_6_injected_csv_lists_each_injection_with_its_measures_in_the_records_columns(mkworld):
    w = full_world(mkworld)
    ok(w, w.run(KEY))
    files = w.read(KEY)
    assert "injected.csv" in files
    text = files["injected.csv"].decode("utf-8")
    assert text.startswith(",".join(E.INJECTED_COLUMNS) + "\n") and "\r" not in text
    rows = B.read_csv(files["injected.csv"])
    assert list(rows[0]) == list(E.INJECTED_COLUMNS) if rows else True
    check_rows(rows)


def test_ey_check_6_the_totals_by_kind_and_by_category_count_the_injections_where_each_measure_is_available(mkworld):
    w = full_world(mkworld)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    # D10: rendered_bytes of a kind are the bytes of the blocks all of whose injections are of it. The hook-output injection found in two
    # blocks (HOOK_A, HOOK_B: "several blocks", so unavailable of its own) is the only injection in each, so both blocks are listed and added
    # (read literally: the record does not say what a block holds when its one injection is in several blocks).
    assert m.get("injected_by_kind") == measure({
        "hook_success": sums(2, b(SS_TXT) + b(HOOK_TXT), 0, b(WRAP_SS) + b(HOOK_A) + b(HOOK_B), 1),
        "instructions": sums(1, b(MD1) + b(MD2), 0, b(WRAP_MD), 0),
        "date": sums(1, b(DATE), 0, b(SYS_DATE), 0), "model": sums(1, b(MODEL_TXT), 0, 0, 1), "foo_kind": sums(1, 0, 1, b(FOO_BLK), 0),
        "silent_turn_reminder": sums(1, 0, 1, 0, 1), "denial": sums(2, b(D1) + b(D2), 0, 0, 0)})
    assert m.get("injected_by_category") == measure({
        "announcement": sums(1, b(SS_TXT), 0, b(WRAP_SS), 0), "CLAUDE.md": sums(1, b(MD1) + b(MD2), 0, b(WRAP_MD), 0),
        "hook output": sums(1, b(HOOK_TXT), 0, b(HOOK_A) + b(HOOK_B), 1), "denial": sums(2, b(D1) + b(D2), 0, 0, 0),
        "reminder": sums(4, b(DATE) + b(MODEL_TXT), 2, b(SYS_DATE) + b(FOO_BLK), 2)})


def test_ey_check_6_a_block_repeated_across_two_requests_is_one_block_and_an_assistant_message_is_not_counted(mkworld):
    w = full_world(mkworld)
    ok(w, w.run(KEY))
    rows = {r["order"]: r for r in injected_rows(w)}
    assert (rows["1"]["rendered_availability"], rows["1"]["rendered_bytes"]) == ("available", str(b(WRAP_SS)))
    assert (rows["4"]["rendered_availability"], rows["4"]["rendered_cause"], rows["4"]["rendered_bytes"]) == ("unavailable", "no block", "")
    assert (rows["5"]["rendered_availability"], rows["5"]["rendered_cause"]) == ("unavailable", "several blocks")


def test_ey_check_6_the_content_and_the_rendered_bytes_are_kept_apart_in_the_csv_and_the_measures(mkworld):
    w = full_world(mkworld)
    ok(w, w.run(KEY))
    rows = {r["kind"]: r for r in injected_rows(w) if r["kind"] != "denial"}
    assert (rows["model"]["content_bytes"], rows["model"]["rendered_bytes"]) == (str(b(MODEL_TXT)), "")
    assert (rows["foo_kind"]["content_bytes"], rows["foo_kind"]["rendered_bytes"]) == ("", str(b(FOO_BLK)))
    assert int(rows["instructions"]["rendered_bytes"]) > int(rows["instructions"]["content_bytes"])


def test_ey_check_6_the_inputs_of_extract_json_hash_the_record_files_and_denials_csv_it_read(mkworld):
    w = full_world(mkworld)
    ok(w, w.run(KEY))
    inputs = w.extract_json(KEY).get("provenance", {}).get("inputs", {})
    folder = w.kept / KEY
    assert inputs.get(f"attempt/{P}") == B.sha((folder / P).read_bytes())
    assert inputs.get(f"attempt/{P2}") == B.sha((folder / P2).read_bytes())
    assert inputs.get("classify/denials.csv") == B.sha((w.classify / KEY / "denials.csv").read_bytes())


def test_ey_check_6_no_client_record_makes_every_measure_read_from_it_unavailable_never_zero(mkworld):
    w = mkworld()
    w.att(KEY, stream=stream_for(), denials=DENIALS, clock=CLOCK, writes=[])
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    for name in ("injected_by_kind", "injected_by_category", "hook_cost_ms", *TOKENS):
        assert name in m, name
        assert missing(m.get(name), "no client record"), name


def test_ey_check_6_a_folder_of_the_projects_with_no_jsonl_is_no_client_record_too(mkworld):
    w = mkworld()
    path = w.att(KEY, stream=stream_for(), denials=DENIALS, clock=CLOCK, writes=[])
    (path / "claude-config" / "projects" / "p1").mkdir(parents=True)
    (path / "claude-config" / "projects" / "p1" / "notes.txt").write_text("x\n")
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert all(missing(m.get(n), "no client record") for n in ("injected_by_kind", *TOKENS))


@pytest.mark.parametrize("how", ["missing", "directory"])
def test_ey_check_6_a_denials_csv_that_cannot_be_read_makes_the_injected_measures_unavailable_and_nothing_else(mkworld, how):
    w = full_world(mkworld, skip=("denials.csv",))
    if how == "directory":
        (w.classify / KEY / "denials.csv").mkdir()
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    for name in ("injected_by_kind", "injected_by_category"):
        assert missing(m.get(name), "denials.csv cannot be read"), name
    assert {n: m.get(n) for n in TOKENS} == {n: measure(v) for n, v in SUMS.items()}
    assert (m.get("hook_cost_ms") or {}).get("availability") == "available"


def test_ey_check_2_a_record_with_no_injection_and_no_denial_has_available_empty_totals_and_a_header_alone(mkworld):
    w = mkworld()
    w.att(KEY, stream=stream_for(), record={"p1/s1.jsonl": [{"type": "queue-operation"}, asst("m1", U1)]}, denials=[], clock=CLOCK, writes=[])
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m.get("injected_by_kind") == measure({}) and m.get("injected_by_category") == measure({})
    assert w.read(KEY).get("injected.csv") == (",".join(E.INJECTED_COLUMNS) + "\n").encode("utf-8")


# ------------------------------------------------------------------------------------------------ the end to end world (R10, check 7)
def test_ey_check_7_the_five_counts_are_summed_each_id_once_and_checked_against_the_result_usage(mkworld):
    w = full_world(mkworld)
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    assert {n: obj["measures"].get(n) for n in TOKENS} == {n: measure(v) for n, v in SUMS.items()}
    assert {n: (obj.get("token_checks") or {}).get(n) for n in TOKENS} == {n: {"record_sum": v, "result": v, "check": "equal"} for n, v in SUMS.items()}


def test_ey_check_7_a_count_whose_check_fails_is_unknown_alone_and_the_others_are_kept(mkworld):
    w = full_world(mkworld, stream=stream_for(ures=usage(20, 120, 1499, 80, 40, 18)))
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    m = obj["measures"]
    assert unavailable(m.get("cache_read_input_tokens"), "unknown")
    assert {n: m.get(n) for n in TOKENS if n != "cache_read_input_tokens"} == {n: measure(v) for n, v in SUMS.items()
                                                                           if n != "cache_read_input_tokens"}
    assert (obj.get("token_checks") or {}).get("cache_read_input_tokens") == {"record_sum": 1500, "result": 1499, "check": "failed"}
    assert (obj.get("token_checks") or {}).get("input_tokens") == {"record_sum": 20, "result": 20, "check": "equal"}


def test_ey_check_7_with_no_result_line_the_sums_stand_and_the_check_is_unavailable(mkworld):
    w = full_world(mkworld, stream=stream_for(with_result=False))
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    assert {n: obj["measures"].get(n) for n in TOKENS} == {n: measure(v) for n, v in SUMS.items()}
    assert {n: (obj.get("token_checks") or {}).get(n) for n in TOKENS} == {n: {"record_sum": v, "result": None, "check": "unavailable"} for n, v in SUMS.items()}


def test_ey_check_7_an_id_with_two_counts_makes_that_count_unknown_and_not_the_others(mkworld):
    rec2 = [asst("m1", U1), asst("m2", U2), asst("m3", U3), asst("m2", usage(8, 0, 500, 0, 0, 6))]
    w = full_world(mkworld, record={"p1/s1.jsonl": RECORD1, "p1/s2.jsonl": rec2})
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert unavailable(m.get("input_tokens"), "unknown")
    assert {n: m.get(n) for n in TOKENS if n != "input_tokens"} == {n: measure(v) for n, v in SUMS.items() if n != "input_tokens"}


def test_ey_check_7_an_id_repeated_across_two_files_with_the_same_counts_counts_once(mkworld):
    w = mkworld()
    w.att(KEY, stream=stream_for(ures=usage(10, 100, 1000, 60, 40, 5)), clock=CLOCK, writes=[],
          record={"a/one.jsonl": [asst("m1", U1)], "b/two.jsonl": [asst("m1", U1)]})
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert {n: m.get(n) for n in TOKENS} == {"input_tokens": measure(10), "cache_creation_input_tokens": measure(100),
                                         "cache_creation_5m_input_tokens": measure(60), "cache_creation_1h_input_tokens": measure(40),
                                         "cache_read_input_tokens": measure(1000)}


def test_ey_check_7_output_and_reasoning_tokens_are_copied_from_score_json_as_observed(mkworld):
    w = full_world(mkworld)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m.get("output_tokens") == measure(777, provenance="observed")
    assert m.get("reasoning_tokens") == measure(55, provenance="observed")


def test_ey_check_7_a_reasoning_count_of_zero_stays_zero_and_a_missing_one_is_unavailable_not_zero(mkworld):
    w = full_world(mkworld, scr={"measures": {"output_tokens": {"value": 0, "availability": "available", "provenance": "derived"}},
                                 "output_tokens": {"value": 0, "reasoning": 0}})
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m.get("output_tokens") == measure(0, provenance="observed") and m.get("reasoning_tokens") == measure(0, provenance="observed")
    for sub, scr in (("absent", {}), ("null", {"measures": {"output_tokens": None}, "output_tokens": {"reasoning": None}}),
                     ("no reasoning", {"measures": {"output_tokens": {"value": 9, "availability": "available", "provenance": "derived"}},
                                       "output_tokens": {"value": 9}})):
        w2 = full_world(mkworld, sub=sub, scr=scr)
        ok(w2, w2.run(KEY))
        m2 = w2.measures(KEY)
        assert m2.get("reasoning_tokens") == measure(None, "unavailable", "not in score.json", "observed"), sub
        if sub != "no reasoning":
            assert m2.get("output_tokens") == measure(None, "unavailable", "not in score.json", "observed"), sub
        else:
            assert m2.get("output_tokens") == measure(9, provenance="observed")


def test_ey_check_7_the_readings_are_kept_as_read_with_the_clocks_of_run_json_and_of_the_init_and_result_lines(mkworld):
    w = full_world(mkworld)
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    assert "readings" in obj
    r = obj.get("readings")
    s = stream_for()
    init_clocks, result_clocks = {k: s[0][k] for k in E.CLOCKS}, {k: s[2][k] for k in E.CLOCKS}
    assert find(r, "timebase") == {"numer": 125, "denom": 3}
    assert (find(r, "client_start"), find(r, "client_exit"), find(r, "wait_end")) == (C0, C1, C2)
    assert holds(r, init_clocks) and holds(r, result_clocks)
    assert (find(r, "duration_ms"), find(r, "duration_api_ms"), find(r, "num_turns")) == (9000, 1500, 4)
    assert find(r, "hooks") == [{"source": f"{P}:2", "hook": SS, "duration_ms": 120},
                                {"source": f"{P}:7", "hook": "PreToolUse:Write", "duration_ms": 40}]


@pytest.mark.parametrize("numer, denom, start, delta, init_delta, api",
                         [(125, 3, 24_000_000_000, 90_000_000, 3_000_000, 1500), (1, 1, 7_000_000_000, 4_000_000_000, 250_000_000, 1000)],
                         ids=["125/3", "1/1"])
def test_ey_check_7_local_time_rest_and_start_up_come_from_the_mach_clock_and_the_timebase(mkworld, numer, denom, start, delta, init_delta, api):
    clock = {"timebase": {"numer": numer, "denom": denom},
             "steps": {"client_start": B.clk(start, 1), "client_exit": B.clk(start + delta, 2), "wait_end": B.clk(start + delta + 5, 3)}}
    w = full_world(mkworld, clock=clock, stream=stream_for(init_mach=start + init_delta, result_mach=start + delta - 1000, api=api))
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    m = obj["measures"]
    local = delta * numer / denom / 1e6
    assert m.get("local_time_ms") == measure(local)
    assert m.get("api_time_ms") == measure(api, provenance="observed")
    assert m.get("rest_of_local_time_ms") == measure(local - api)
    assert m.get("startup_ms") == measure(init_delta * numer / denom / 1e6)
    assert m.get("turns") == measure(4, provenance="observed")
    assert obj.get("discrepancies") == []


def test_ey_check_7_the_first_init_line_and_the_last_result_line_are_the_ones_read(mkworld):
    s = stream_for()
    stream = [B.kept_line(B.INIT, 0, t_mach=24_003_000_000), B.kept_line(B.INIT, 1, t_mach=24_050_000_000), s[1],
              B.kept_line(result_event(usage(1, 1, 1, 1, 1), duration_ms=1, duration_api_ms=111, num_turns=1), 3, t_mach=24_060_000_000),
              B.kept_line({"type": "system", "subtype": "other"}, 4), s[2], B.kept_line({"type": "rate_limit_event"}, 6)]
    w = full_world(mkworld, stream=stream)
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    m = obj["measures"]
    assert m.get("startup_ms") == measure((24_003_000_000 - 24_000_000_000) * 125 / 3 / 1e6)
    assert m.get("api_time_ms") == measure(1500, provenance="observed") and m.get("turns") == measure(4, provenance="observed")
    assert holds(obj.get("readings"), {k: stream[0][k] for k in E.CLOCKS}) and holds(obj.get("readings"), {k: s[2][k] for k in E.CLOCKS})
    assert not holds(obj.get("readings"), {k: stream[1][k] for k in E.CLOCKS})


def test_ey_check_7_a_negative_residual_is_recorded_as_a_discrepancy_and_unavailable_never_clipped(mkworld):
    clock = {"timebase": {"numer": 1, "denom": 1},
             "steps": {"client_start": B.clk(1_000_000_000, 1), "client_exit": B.clk(3_000_000_000, 2), "wait_end": B.clk(3_000_001_000, 3)}}
    w = full_world(mkworld, clock=clock, stream=stream_for(init_mach=1_000_000_000 - 5_000_000, result_mach=2_999_000_000, api=2500))
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    m = obj["measures"]
    assert m.get("local_time_ms") == measure(2000.0)
    assert missing(m.get("rest_of_local_time_ms"), "negative residual") and missing(m.get("startup_ms"), "negative residual")
    by = {d["measure"]: d for d in obj.get("discrepancies")}
    assert set(by) == {"rest_of_local_time_ms", "startup_ms"} and len(obj.get("discrepancies")) == 2
    assert sorted(by["rest_of_local_time_ms"]["readings"].values()) == [2000.0, 2500]
    assert by["rest_of_local_time_ms"]["difference"] == -500.0 and by["startup_ms"]["difference"] < 0
    assert m.get("api_time_ms") == measure(2500, provenance="observed")


def test_ey_check_7_a_killed_session_has_no_result_line_so_the_api_time_and_the_turns_are_unavailable(mkworld):
    w = full_world(mkworld, stream=stream_for(with_result=False))
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    m = obj["measures"]
    assert missing(m.get("api_time_ms"), "no result line") and missing(m.get("turns"), "no result line")
    assert unavailable(m.get("rest_of_local_time_ms"))
    assert m.get("local_time_ms") == measure(3750.0) and m.get("startup_ms") == measure(125.0)
    r = obj.get("readings")
    assert (find(r, "duration_ms"), find(r, "duration_api_ms"), find(r, "num_turns")) == (None, None, None)
    assert holds(r, {k: stream_for()[0][k] for k in E.CLOCKS}) and obj.get("discrepancies") == []


def test_ey_check_7_the_hook_cost_is_the_count_and_total_of_the_durations_by_hook_name(mkworld):
    rec = [hook("a", "SessionStart", SS, 120), hook("b", "PreToolUse", "PreToolUse:Write", 40), {"type": "x"},
           hook("c", "PreToolUse", "PreToolUse:Write", 15), hook("d", "Stop", "Stop", 0), attachment("date", date=DATE, durationMs=999)]
    w = mkworld()
    w.att(KEY, stream=stream_for(), clock=CLOCK, record={"p1/s1.jsonl": rec}, writes=[])
    ok(w, w.run(KEY))
    obj = w.extract_json(KEY)
    assert obj["measures"].get("hook_cost_ms") == measure({SS: {"count": 1, "total_ms": 120}, "PreToolUse:Write": {"count": 2, "total_ms": 55},
                                                       "Stop": {"count": 1, "total_ms": 0}})
    assert find(obj.get("readings"), "hooks") == [{"source": f"{P}:1", "hook": SS, "duration_ms": 120},
                                              {"source": f"{P}:2", "hook": "PreToolUse:Write", "duration_ms": 40},
                                              {"source": f"{P}:4", "hook": "PreToolUse:Write", "duration_ms": 15},
                                              {"source": f"{P}:5", "hook": "Stop", "duration_ms": 0}]


# ------------------------------------------------------------------------------------------------ check 2 for R9-R10
def test_ey_check_2_missing_sources_give_unavailable_with_a_cause_never_zero(mkworld):
    w = mkworld()
    w.att(KEY, skip=("stream.jsonl",), writes=[])
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    for name in ("injected_by_kind", "injected_by_category", "hook_cost_ms", *TOKENS):
        assert missing(m.get(name), "no client record"), name
    for name in ("api_time_ms", "turns", "local_time_ms", "rest_of_local_time_ms", "startup_ms"):
        assert unavailable(m.get(name)), name
    for name in ("output_tokens", "reasoning_tokens"):
        assert m.get(name) == measure(None, "unavailable", "not in score.json", "observed")
    r = w.extract_json(KEY).get("readings")
    assert (find(r, "client_start"), find(r, "client_exit"), find(r, "wait_end"), find(r, "timebase")) == (None, None, None, None)
    assert find(r, "duration_api_ms") is None


def test_ey_check_2_a_run_json_with_no_clock_leaves_the_local_time_and_start_up_unavailable_and_keeps_the_rest(mkworld):
    w = full_world(mkworld, clock=None)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    for name in ("local_time_ms", "rest_of_local_time_ms", "startup_ms"):
        assert unavailable(m.get(name)), name
    assert m.get("api_time_ms") == measure(1500, provenance="observed") and m.get("turns") == measure(4, provenance="observed")
    assert {n: m.get(n) for n in TOKENS} == {n: measure(v) for n, v in SUMS.items()}


def test_ey_check_2_a_stream_with_no_init_line_leaves_the_start_up_unavailable_and_keeps_the_local_time(mkworld):
    w = full_world(mkworld, stream=stream_for()[1:])
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert unavailable(m.get("startup_ms")) and "init" in m.get("startup_ms")["cause"]
    assert m.get("local_time_ms") == measure(3750.0) and m.get("api_time_ms") == measure(1500, provenance="observed")


def test_ey_check_2_a_measured_zero_stays_zero_and_available(mkworld):
    clock = {"timebase": {"numer": 1, "denom": 1},
             "steps": {"client_start": B.clk(5_000_000, 1), "client_exit": B.clk(5_000_000, 2), "wait_end": B.clk(5_000_000, 3)}}
    z = usage(0, 0, 0, 0, 0, 0)
    w = mkworld()
    w.att(KEY, stream=stream_for(init_mach=5_000_000, result_mach=5_000_000, api=0, turns=0, ures=z, ms=0), clock=clock, writes=[],
          record={"p1/s1.jsonl": [hook("h", "Stop", "Stop", 0), asst("m1", z)]},
          scr={"measures": {"output_tokens": {"value": 0, "availability": "available", "provenance": "derived"}},
               "output_tokens": {"value": 0, "reasoning": 0}})
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m.get("api_time_ms") == measure(0, provenance="observed") and m.get("turns") == measure(0, provenance="observed")
    assert m.get("local_time_ms") == measure(0.0) and m.get("rest_of_local_time_ms") == measure(0.0) and m.get("startup_ms") == measure(0.0)
    assert m.get("hook_cost_ms") == measure({"Stop": {"count": 1, "total_ms": 0}})
    assert {n: m.get(n) for n in TOKENS} == {n: measure(0) for n in TOKENS}
    assert m.get("output_tokens") == measure(0, provenance="observed") and m.get("reasoning_tokens") == measure(0, provenance="observed")
    assert w.extract_json(KEY).get("discrepancies") == []


# ------------------------------------------------------------------------------------------------ I1, I4
def test_ey_i4_the_same_inputs_give_byte_identical_extract_json_and_injected_csv_in_two_results_roots(mkworld):
    w = full_world(mkworld)
    other = w.tmp / "results2"
    other.mkdir()
    first = w.run(KEY)
    ok(w, first)
    second = w.run(KEY, results=other)
    assert second.code == 0 and second.out == f"{other / ('extract-' + w.short)}\n"
    a, c = w.read(KEY), w.read(KEY, other / f"extract-{w.short}")
    assert "injected.csv" in a and "extract.json" in a
    assert a["extract.json"] == c["extract.json"] and a["injected.csv"] == c["injected.csv"]
    assert json.loads(a["extract.json"])["measures"].get("injected_by_kind", {}).get("value")
    assert tree(w.out) == tree(other / f"extract-{w.short}")
