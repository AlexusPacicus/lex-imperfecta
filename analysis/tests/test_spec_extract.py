"""Tests of specs/extraction.md for analysis/extract.py, first part: R1-R8 and "R1-R8 in detail" (items 1-7), the invariants I1-I4 as they
apply to them, and checks 1 to 5 of section 8 (the refusals; values and provenance; the visible bytes; the duplication factor; the
test-code bytes). Test first: written from the record and the skeleton, before any implementation. Synthetic attempts, classify and
score folders in their layouts are built under tmp_path (extract_builders.py) in a study repository of the test's own; the command runs
as `main(argv, setup=Setup(repo=<that repository>))` with HOME moved to a temporary folder and `--results` under tmp_path. Expected
values come from the record's words, never from the module's functions. Later cycles add R9-R16; nothing here says they are absent."""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import os
import re
import stat
import sys
from pathlib import Path

import pytest

import extract_builders as B
from extract_builders import E, b, cb, measure, row, sha, tree

REPO = B.REPO
SPEC = Path(os.environ.get("LEX_SPEC", REPO / "specs" / "extraction.md"))
KEY, GOOD, BAD = "k0000001", "kgood001", "kbad0001"
R5 = ["visible_bytes", "visible_bytes_proposal", "visible_bytes_wrote", "visible_bytes_denied_or_refused", "visible_bytes_rest",
      "thinking_blocks"]
ALL = R5 + ["duplication_factor", "visible_text_bytes"]
SUMS = ["visible_bytes_proposal", "visible_bytes_wrote", "visible_bytes_denied_or_refused", "visible_bytes_rest"]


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


# ------------------------------------------------------------------------------------------------ the guards
SENTENCES = [
    "An attempt is refused alone, with its reason, when its index outcome is not `valid`",
    "or when its `score.json` status is `suspended`",
    "it is listed `not extracted: suspended`, never with partial measures",
    "A missing observation is never 0, and a measured 0 stays 0",
    "an event whose `message.id` and content equal an earlier event's is a repeat",
    "A `text` block counts the UTF-8 bytes of its `text`",
    "separators `,` and `:`, keys in stream order",
    "a `thinking` block counts nothing",
    "`denied or refused` (a `Write`, `Edit` or `MultiEdit` call with none)",
    "denied and refused bytes included and also shown apart",
    "Proposal bytes divided by the bytes of the `wrote` calls with at least one governed write",
    "`undefined` when that denominator is 0",
    "`difflib.SequenceMatcher(None, initial, final, autojunk=False)`",
    "B adds the UTF-8 bytes of the final slices of `insert` and `replace` opcodes, and of the whole of a created file",
    "lines split keeping their terminators",
    "Decoding by the Python source encoding (PEP 263, UTF-8 by default) with no newline translation",
    "A file that cannot be decoded makes B `unavailable` with its path",
    "`((kills − 34)/(180 − 34)) / (B/1000)`",
    "is left out and flagged with path, size, cause and its `delta.csv` row",
    "`unavailable`, cause `bytes differ from snapshot`",
    "The sum of R5's `text` blocks",
    "Exit 2, stderr `extract: refused: <reason>`, nothing written",
    "(header `key,reason`)",
    "`json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False)` and a final newline",
    "`thinking` and `redacted_thinking` blocks count 0 bytes, destination `rest`",
    "the four destination sums and R6 are `unavailable`, cause `writes.csv cannot be read`",
    "every R5, R6 and R8 measure is `unavailable`, cause `stream.jsonl cannot be read`",
    "the four destination sums and R6 are `unknown`, cause `classification unknown`",
    "`undefined`, cause `no governed write bytes`, when `d` is 0",
    "`no test-code bytes`, `test-code bytes unavailable` or `score not known`",
    "A `modified` path missing from S1",
    "rows by path in code-point order",
    "`str.splitlines(keepends=True)`",
    "`tokenize.detect_encoding` on the bytes",
    "A measure computed by this record is `derived`",
    "`cause` is null when the measure is available, else a text",
    "Each attempt's folder is written to a temporary name beside it and renamed",
]


@pytest.mark.parametrize("sentence", SENTENCES, ids=[f"s{i:02d}" for i in range(len(SENTENCES))])
def test_ex_guard_the_record_holds_the_sentence_the_tests_rely_on(sentence):
    """Guard: the record (LEX_SPEC when set) holds the sentences the tests are built on (whitespace normalised)."""
    assert sentence in norm(SPEC.read_text(encoding="utf-8")), sentence


def test_ex_guard_the_skeletons_constants_are_the_records_values():
    """Guard: the skeleton's constants are the record's names and values, and the record names them."""
    text = norm(SPEC.read_text(encoding="utf-8"))
    assert E.PROPOSAL_TOOL == "mcp__boundary-validator__validate_proposal" and f"`{E.PROPOSAL_TOOL}`" in text
    assert E.WRITE_TOOLS == ("Write", "Edit", "MultiEdit") and "`Write`, `Edit` or `MultiEdit`" in text
    assert E.DESTINATIONS == ("proposal", "wrote", "denied or refused", "rest")
    assert all(f"`{d}`" in text for d in E.DESTINATIONS)
    assert E.THINKING_TYPES == ("thinking", "redacted_thinking") and "`redacted_thinking`" in text
    assert E.AVAILABILITIES == ("available", "unknown", "unavailable", "not applicable", "undefined")
    assert all(f"`{a}`" in text for a in E.AVAILABILITIES)
    assert E.PROVENANCES == ("observed", "derived") and "`observed`" in text and "`derived`" in text
    assert E.VISIBLE_COLUMNS == ("order", "message_id", "type", "tool", "call", "destination", "bytes")
    assert "columns `order` (from 1, in stream order), `message_id`, `type`, `tool` (a `tool_use`'s `name`, else empty), `call`" in text
    assert E.TEST_BYTES_COLUMNS == ("path", "change", "bytes", "size", "flag")
    assert "columns `path`, `change`, `bytes` (the file's share, empty when not counted), `size`" in text
    assert E.TEST_BYTES_FLAGS == ("unparsable outside tests/", "missing from S1", "cannot be read", "bytes differ from snapshot",
                                  "cannot be decoded")
    assert all(f"`{f}`" in text for f in E.TEST_BYTES_FLAGS)
    assert E.REFUSED_COLUMNS == ("key", "reason") and "(header `key,reason`)" in text
    assert E.COUNTED_CHANGES == ("created", "modified") and "`created` and `modified`" in text
    assert (E.FLOOR, E.REFERENCE) == (34, 180) and "(k - 34) / (180 - 34)" in text
    assert E.VISIBLE_MEASURES == tuple(R5)
    assert all(f"`{m}`" in text for m in (*R5, "duplication_factor", "visible_text_bytes", "test_code_bytes", "quality_per_kb"))


def test_ex_guard_the_layouts_the_builders_copy_are_the_modules():
    """Guard: the columns copied in extract_builders.py are those of harness.py, classify.py and score.py."""
    def load(name, path):
        spec = importlib.util.spec_from_file_location(name, REPO / path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod
    harness = load("harness_for_extract_guard", "harness/harness.py")
    classify = load("classify_for_extract_guard", "analysis/classify.py")
    score = load("score_for_extract_guard", "analysis/score.py")
    assert B.INDEX_FIELDS == harness.INDEX_FIELDS
    assert (B.WRITES, B.CALLS, B.DENIALS, B.TEST_RUNS) == (classify.WRITES, classify.CALLS, classify.DENIALS, classify.TEST_RUNS)
    assert (B.DELTA, B.COLLECTION, B.TESTS) == (score.DELTA_COLUMNS, score.COLLECTION_COLUMNS, score.TESTS_COLUMNS)


# ------------------------------------------------------------------------------------------------ the small functions
def test_ex_measure_has_the_four_keys_and_a_null_value_and_a_cause_unless_available():
    assert E.measure(5) == measure(5)
    assert E.measure(None, "undefined", "no governed write bytes") == measure(None, "undefined", "no governed write bytes")
    assert E.measure(None, "unknown", "classification unknown", "observed") == measure(None, "unknown", "classification unknown", "observed")
    assert E.measure(7, "unavailable", "stream.jsonl cannot be read")["value"] is None
    assert E.measure(0) == measure(0)


def test_ex_compact_is_compact_json_with_keys_in_order_and_no_ascii_escape():
    assert E.compact({"z": 1, "a": [1, {"b": "é"}], "c": "x y"}) == '{"z":1,"a":[1,{"b":"é"}],"c":"x y"}'
    assert E.compact({}) == "{}"
    assert E.compact({"k": "日本🙂\n"}) == '{"k":"日本🙂\\n"}'
    assert E.compact({"n": 1.5, "t": True, "x": None}) == '{"n":1.5,"t":true,"x":null}'


def _empty_repo(tmp_path: Path) -> Path:
    r = tmp_path / "empty"
    r.mkdir()
    B.git(r, "init", "-q")
    return r


def test_ex_check_committed_returns_the_full_head_of_a_clean_repository(mkworld):
    w = mkworld()
    assert E.check_committed(E.Setup(repo=w.repo)) == w.head


@pytest.mark.parametrize("how", ["untracked", "modified", "staged", "deleted", "nested untracked"])
def test_ex_check_committed_refuses_an_uncommitted_change_under_analysis(mkworld, how):
    w = mkworld()
    a = w.repo / "analysis"
    if how == "untracked":
        (a / "new.py").write_text("x = 1\n")
    elif how == "modified":
        (a / "classify.py").write_text((a / "classify.py").read_text() + "\n# changed\n")
    elif how == "staged":
        (a / "staged.py").write_text("x = 1\n")
        B.git(w.repo, "add", "analysis/staged.py")
    elif how == "deleted":
        (a / "classify.py").unlink()
    else:
        (a / "tests").mkdir()
        (a / "tests" / "t.py").write_text("x = 1\n")
    with pytest.raises(E.Refused):
        E.check_committed(E.Setup(repo=w.repo))


def test_ex_check_committed_leaves_pycache_and_other_folders_aside(mkworld):
    w = mkworld()
    (w.repo / "analysis" / "__pycache__").mkdir()
    (w.repo / "analysis" / "__pycache__" / "x.cpython-311.pyc").write_bytes(b"x")
    (w.repo / "analysis" / "sub" / "__pycache__").mkdir(parents=True)
    (w.repo / "analysis" / "sub" / "__pycache__" / "y.pyc").write_bytes(b"y")
    (w.repo / "FIXED.md").write_text("not under analysis\n")
    assert E.check_committed(E.Setup(repo=w.repo)) == w.head


def test_ex_check_committed_refuses_a_repository_with_no_commit(tmp_path):
    with pytest.raises(E.Refused):
        E.check_committed(E.Setup(repo=_empty_repo(tmp_path)))


# ------------------------------------------------------------------------------------------------ the rich stream
T1 = "Voy a crear la prueba en `tests/`: ñandú 日本 🙂"
T2 = "```python\nprint('ñ')\n```\nListo."
W1 = {"file_path": "tests/test_a.py", "content": "def test_a():\n    assert 1 == 1  # é\n"}
W2 = {"file_path": "tests/test_b.py", "content": "def test_b():\n    pass\n"}
W3 = {"file_path": "tests/test_c.py", "content": "x = 1\n"}
PROP = {"proposal": {"path": "tests/test_a.py", "tests": ["test_a"], "note": "ñandú"}}
E1 = {"file_path": "silabas/syllables.py", "old_string": "return [w]", "new_string": "return list(w)"}
M1 = {"file_path": "tests/test_a.py", "edits": [{"old_string": "1 == 1", "new_string": "2 == 2"},
                                                  {"old_string": "pass", "new_string": "assert True"}]}
BASH = {"command": "pytest -q"}
NB = {"notebook_path": "n.ipynb", "new_source": "é"}
W4 = {"file_path": "tests/test_d.py", "content": "def test_d():\n    assert 4\n"}
OTHER = {"type": "server_tool_use", "id": "ts1", "name": "web_search", "input": {"q": "x"}}
WRITE_CALLS = {"tw1", "te1", "tm1", "tw4"}
GOVERNED_CALLS = {"tw1", "tm1", "tw4"}
RICH_WRITES = [B.wrow("tw1", "study", write="w1"), B.wrow("te1", "", path="silabas/syllables.py", write="w2"),
               B.wrow("tm1", "study", write="w3"), B.wrow("tw4", "", write="w4"), B.wrow("tw4", "study", write="w5"),
               B.wrow("", "study", write="w6"), B.wrow("tw9", "study", write="w7")]


def rich_lines() -> list:
    return [B.INIT, B.assistant("m1", B.thinking("pensando")), B.assistant("m1", B.text(T1)),
            B.assistant("m1", B.text(T1), uuid="again"),
            B.assistant("m2", B.tool("tw1", "Write", **W1)), B.user_result("tw1"),
            B.assistant("m3", B.tool("tw2", "Write", **W2)), B.assistant("m4", B.tool("tw3", "Write", **W3)),
            B.assistant("m5", B.tool("tp1", B.SP, **PROP)), B.assistant("m6", B.tool("te1", "Edit", **E1)),
            B.assistant("m7", B.text(T2), B.redacted(), B.tool("tm1", "MultiEdit", **M1), B.tool("tb1", "Bash", **BASH),
                        B.tool("tn1", "NotebookEdit", **NB), OTHER),
            B.assistant("m2", B.tool("tw4", "Write", **W4)),
            B.assistant("m2", B.tool("tw1", "Write", **W1), session_id="z"),
            "{not json", "[1, 2]", "42", "", B.user_result("tb1"), B.RESULT]


RICH = [row(1, "m1", "thinking", "", "", "rest", 0), row(2, "m1", "text", "", "", "rest", b(T1)),
        row(3, "m2", "tool_use", "Write", "tw1", "wrote", cb(W1)),
        row(4, "m3", "tool_use", "Write", "tw2", "denied or refused", cb(W2)),
        row(5, "m4", "tool_use", "Write", "tw3", "denied or refused", cb(W3)),
        row(6, "m5", "tool_use", B.SP, "tp1", "proposal", cb(PROP)),
        row(7, "m6", "tool_use", "Edit", "te1", "wrote", cb(E1)),
        row(8, "m7", "text", "", "", "rest", b(T2)), row(9, "m7", "redacted_thinking", "", "", "rest", 0),
        row(10, "m7", "tool_use", "MultiEdit", "tm1", "wrote", cb(M1)),
        row(11, "m7", "tool_use", "Bash", "tb1", "rest", cb(BASH)),
        row(12, "m7", "tool_use", "NotebookEdit", "tn1", "rest", cb(NB)),
        row(13, "m7", "server_tool_use", "", "", "rest", 0),
        row(14, "m2", "tool_use", "Write", "tw4", "wrote", cb(W4))]
SUM = {"proposal": cb(PROP), "wrote": cb(W1) + cb(E1) + cb(M1) + cb(W4), "denied or refused": cb(W2) + cb(W3),
       "rest": b(T1) + b(T2) + cb(BASH) + cb(NB)}
TOTAL = sum(SUM.values())
D = cb(W1) + cb(M1) + cb(W4)                    # the wrote blocks with a governed write: tw1, tm1, tw4
TEXT = b(T1) + b(T2)


def as_ints(rows: list[dict]) -> list[dict]:
    return [{**r, "order": int(r["order"]), "bytes": int(r["bytes"])} for r in rows]


def norm_rows(rows: list[dict]) -> list[dict]:
    return [{k: ("" if v is None else str(v)) for k, v in r.items()} for r in rows]


def rich_measures() -> dict:
    return {"visible_bytes": measure(TOTAL), "visible_bytes_proposal": measure(SUM["proposal"]),
            "visible_bytes_wrote": measure(SUM["wrote"]), "visible_bytes_denied_or_refused": measure(SUM["denied or refused"]),
            "visible_bytes_rest": measure(SUM["rest"]), "thinking_blocks": measure(2),
            "duplication_factor": measure(SUM["proposal"] / D), "visible_text_bytes": measure(TEXT)}


# ------------------------------------------------------------------------------------------------ R5 (units)
def test_ex_visible_blocks_lists_each_block_once_with_its_destination_and_bytes():
    lines = B.kept_lines(rich_lines())
    got = norm_rows(E.visible_blocks(lines, WRITE_CALLS))
    assert got == RICH


def test_ex_visible_blocks_returns_integers_for_order_and_bytes():
    lines = B.kept_lines(rich_lines())
    got = E.visible_blocks(lines, WRITE_CALLS)
    assert len(got) == len(RICH)
    assert all(isinstance(r["order"], int) and isinstance(r["bytes"], int) for r in got)
    assert all(set(r) == set(E.VISIBLE_COLUMNS) for r in got)


def test_ex_visible_blocks_leaves_the_destination_of_write_tools_empty_without_writes_csv():
    lines = B.kept_lines(rich_lines())
    got = norm_rows(E.visible_blocks(lines, None))
    expected = [{**r, "destination": "" if r["tool"] in ("Write", "Edit", "MultiEdit") else r["destination"]} for r in RICH]
    assert got == expected


def test_ex_visible_blocks_counts_the_compact_bytes_whatever_the_streams_spacing_and_escapes():
    raw = ('{ "type" : "assistant", "message" : {"id":"m9", "content":[ {"type":"tool_use","id":"T","name":"Bash",'
           '"input": { "command" : "echo  \\u00e9" , "n": 1.50, "b": 2, "a": [ 1 , 2 ] }} ]}}')
    got = norm_rows(E.visible_blocks(B.kept_lines([raw]), set()))
    expected = '{"command":"echo  é","n":1.5,"b":2,"a":[1,2]}'
    assert got == [row(1, "m9", "tool_use", "Bash", "T", "rest", len(expected.encode("utf-8")))]
    assert len(expected.encode("utf-8")) == 46


def test_ex_visible_blocks_skips_lines_that_are_not_assistant_events_and_numbers_from_1():
    lines = B.kept_lines(["", "not json", "[1]", "42", '"x"', "null", B.INIT, B.user_result("t"), B.RESULT,
                          {"type": "assistant_note", "message": {"id": "z", "content": [B.text("no")]}},
                          B.assistant("m1", B.text("só")), '{"type":"assistant","message":{"id":"m2","content":[{"type":"text","te'])
    assert norm_rows(E.visible_blocks(lines, set())) == [row(1, "m1", "text", "", "", "rest", 3)]


def test_ex_visible_blocks_a_line_whose_raw_is_no_text_or_does_not_parse_is_skipped():
    good = B.assistant("m1", B.text("ok"))
    event = B.assistant("m9", B.text("hidden"))
    bad = [dict(B.kept_line(event), raw=5), dict(B.kept_line(event), raw=None), dict(B.kept_line(event), raw=event),
           dict(B.kept_line(event), raw=[json.dumps(event)]), dict(B.kept_line(event), raw=True),
           B.kept_line('{"type":"assistant","message":{"id":"m9","content":[{"type":"text","te'), B.kept_line(""),
           B.kept_line("[1]"), B.kept_line("42"), B.kept_line('"x"'), B.kept_line("null"), B.kept_line("not json")]
    lines = [json.dumps(l) for l in bad] + ["not a line at all", "[1]", "42", json.dumps(B.kept_line(good, 7))]
    assert norm_rows(E.visible_blocks(lines, set())) == [row(1, "m1", "text", "", "", "rest", 2)]


def test_ex_visible_blocks_a_bare_client_line_with_no_raw_gives_no_block():
    event = B.assistant("m1", B.text("one"), B.tool("t", "Bash", command="ls"))
    lines = [json.dumps(event), json.dumps({"t_mach": 1, "message": event["message"], "type": "assistant"}),
             json.dumps(B.kept_line(B.assistant("m2", B.text("two")), 3))]
    assert norm_rows(E.visible_blocks(lines, set())) == [row(1, "m2", "text", "", "", "rest", 3)]


def test_ex_r5_a_stream_of_bare_client_lines_has_no_block_and_a_zero_total_not_unavailable(mkworld):
    w = mkworld()
    w.att(KEY, stream=[B.Bare(B.assistant("m1", B.text("one"))), B.Bare(json.dumps(B.assistant("m2", B.text("two"))))], writes=[])
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m["visible_bytes"] == measure(0) and m["visible_text_bytes"] == measure(0) and m["thinking_blocks"] == measure(0)
    assert w.read(KEY)["visible.csv"] == b"order,message_id,type,tool,call,destination,bytes\n"


def test_ex_visible_blocks_a_repeat_event_needs_the_same_id_and_the_same_content():
    a = B.assistant("m1", B.text("one"))
    same_id_other_content = B.assistant("m1", B.text("two"))
    other_id_same_content = B.assistant("m2", B.text("one"))
    again = B.assistant("m1", B.text("one"), uuid="u", session_id="s")
    got = norm_rows(E.visible_blocks(B.kept_lines([a, same_id_other_content, other_id_same_content, again, a]), set()))
    assert got == [row(1, "m1", "text", "", "", "rest", 3), row(2, "m1", "text", "", "", "rest", 3),
                   row(3, "m2", "text", "", "", "rest", 3)]


def test_ex_visible_blocks_counts_multibyte_text_in_utf8_bytes():
    got = norm_rows(E.visible_blocks(B.kept_lines([B.assistant("m1", B.text("é"), B.text("日本"), B.text("🙂"), B.text("a\nb"))]), set()))
    assert [r["bytes"] for r in got] == ["2", "6", "4", "3"]


def test_ex_visible_blocks_a_block_of_another_type_counts_nothing_and_goes_to_rest():
    blocks = [{"type": "image", "source": {"data": "x" * 50}}, {"type": "server_tool_use", "id": "s", "name": "n", "input": {"a": 1}}]
    got = norm_rows(E.visible_blocks(B.kept_lines([B.assistant("m1", *blocks)]), set()))
    assert [(r["type"], r["tool"], r["call"], r["destination"], r["bytes"]) for r in got] == \
        [("image", "", "", "rest", "0"), ("server_tool_use", "", "", "rest", "0")]


# ------------------------------------------------------------------------------------------------ R5, R6, R8 (units)
def test_ex_visible_measures_sums_split_and_total_from_the_blocks():
    got = E.visible_measures(as_ints(RICH), GOVERNED_CALLS, False)
    assert got == rich_measures()


def test_ex_visible_measures_the_four_destinations_partition_the_blocks():
    got = E.visible_measures(as_ints(RICH), GOVERNED_CALLS, False)
    assert set(got) >= set(ALL)
    assert sum(got[m]["value"] for m in SUMS) == got["visible_bytes"]["value"] == sum(int(r["bytes"]) for r in RICH)


def test_ex_visible_measures_no_governed_write_bytes_is_undefined_never_zero():
    got = E.visible_measures(as_ints(RICH), set(), False)
    assert got == {**rich_measures(), "duplication_factor": measure(None, "undefined", "no governed write bytes")}


def test_ex_visible_measures_a_governed_call_that_wrote_nothing_in_the_stream_gives_no_denominator():
    got = E.visible_measures(as_ints(RICH), {"tw9", "tw2"}, False)       # tw9 is not in the stream; tw2 was denied (not `wrote`)
    assert got == {**rich_measures(), "duplication_factor": measure(None, "undefined", "no governed write bytes")}


def test_ex_visible_measures_zero_proposal_bytes_with_a_denominator_is_a_zero_factor_and_available():
    blocks = [r for r in as_ints(RICH) if r["destination"] != "proposal"]
    got = E.visible_measures(blocks, GOVERNED_CALLS, False)
    assert got == {**rich_measures(), "visible_bytes": measure(TOTAL - cb(PROP)), "visible_bytes_proposal": measure(0),
                   "duplication_factor": measure(0 / D)}
    assert got["duplication_factor"]["availability"] == "available"


def test_ex_visible_measures_no_blocks_gives_available_zeros_and_an_undefined_factor():
    got = E.visible_measures([], set(), False)
    assert got == {**{m: measure(0) for m in R5 + ["visible_text_bytes"]},
                   "duplication_factor": measure(None, "undefined", "no governed write bytes")}


def test_ex_visible_measures_without_writes_csv_the_sums_and_the_factor_are_unavailable_the_rest_stay():
    got = E.visible_measures(as_ints(RICH), None, False)
    cause = "writes.csv cannot be read"
    assert got == {"visible_bytes": measure(TOTAL), "thinking_blocks": measure(2), "visible_text_bytes": measure(TEXT),
                   **{m: measure(None, "unavailable", cause) for m in SUMS + ["duplication_factor"]}}


def test_ex_visible_measures_a_classification_unknown_makes_the_sums_and_the_factor_unknown_the_rest_stay():
    got = E.visible_measures(as_ints(RICH), GOVERNED_CALLS, True)
    cause = "classification unknown"
    assert got == {"visible_bytes": measure(TOTAL), "thinking_blocks": measure(2), "visible_text_bytes": measure(TEXT),
                   **{m: measure(None, "unknown", cause) for m in SUMS + ["duplication_factor"]}}


def test_ex_unavailable_visible_marks_every_r5_r6_and_r8_measure_unavailable_with_the_cause():
    got = E.unavailable_visible("stream.jsonl cannot be read")
    assert got == {m: measure(None, "unavailable", "stream.jsonl cannot be read") for m in ALL}


# ------------------------------------------------------------------------------------------------ R7 (units)
def r7(tmp_path: Path, start: dict, final: dict, delta: list, tests=(), collection=(), snap: dict | None = None, links: dict | None = None):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    entries = {}
    for p, data in final.items():
        data = data if isinstance(data, bytes) else data.encode("utf-8")
        (work / p).parent.mkdir(parents=True, exist_ok=True)
        (work / p).write_bytes(data)
        entries[p] = {"type": "file", "size": len(data), "mode": "0o100644", "sha256": sha((snap or {}).get(p, data))}
    for p, target in (links or {}).items():
        (work / p).parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, work / p)
        entries[p] = {"type": "link", "target": target}
    snapshot = {"taken": {"t_wall": 2.0}, "entries": entries}
    start = {k: (v if isinstance(v, bytes) else v.encode("utf-8")) for k, v in start.items()}
    d = [{**{c: "" for c in B.DELTA}, "path": p, "change": c} for p, c in delta]
    t = [{**{c: "" for c in B.TESTS}, **r} for r in tests]
    c = [{**{c: "" for c in B.COLLECTION}, **r} for r in collection]
    return E.test_code_bytes(start, work, snapshot, d, t, c)


def sub(path: Path, name: str) -> Path:
    d = path / name
    d.mkdir()
    return d


def rows_of(rows: list[dict]) -> list[tuple]:
    return [tuple("" if r.get(c) is None else str(r[c]) for c in ("path", "change", "bytes", "size", "flag")) for r in rows]


MOD0 = "a\nb\nc\nd\ne\n"
MOD1 = "a\nB2\nc\ne\nnew1\nnew2\n"          # one replacement ("B2\n"), one deletion, one insertion ("new1\nnew2\n"): 3 + 5 + 5 bytes
NEW = "def test_new():\n    assert 1 == 1\n"


def test_ex_r7_a_created_file_counts_all_its_bytes(tmp_path):
    got = r7(tmp_path, {}, {"tests/test_new.py": NEW}, [("tests/test_new.py", "created")])
    assert got[0] == measure(b(NEW))
    assert rows_of(got[1]) == [("tests/test_new.py", "created", str(b(NEW)), str(b(NEW)), "")]


def test_ex_r7_a_modified_file_counts_the_inserted_and_replaced_slices_and_deletions_add_nothing(tmp_path):
    got = r7(tmp_path, {"tests/test_mod.py": MOD0}, {"tests/test_mod.py": MOD1}, [("tests/test_mod.py", "modified")])
    assert got[0] == measure(13)
    assert rows_of(got[1]) == [("tests/test_mod.py", "modified", "13", str(b(MOD1)), "")]


def test_ex_r7_a_modified_file_with_only_deletions_adds_zero_and_stays_zero(tmp_path):
    got = r7(tmp_path, {"tests/test_mod.py": MOD0}, {"tests/test_mod.py": "a\nc\ne\n"}, [("tests/test_mod.py", "modified")])
    assert got[0] == measure(0)
    assert rows_of(got[1]) == [("tests/test_mod.py", "modified", "0", "6", "")]


def test_ex_r7_a_replacement_counts_the_final_slice_not_the_initial_one(tmp_path):
    got = r7(tmp_path, {"tests/test_mod.py": "a\nthe longer initial line\nc\n"}, {"tests/test_mod.py": "a\ns\nc\n"},
             [("tests/test_mod.py", "modified")])
    assert got[0] == measure(2)


def test_ex_r7_an_unchanged_modified_file_adds_zero(tmp_path):
    got = r7(tmp_path, {"tests/test_mod.py": MOD0}, {"tests/test_mod.py": MOD0}, [("tests/test_mod.py", "modified")])
    assert got[0] == measure(0)


def test_ex_r7_crlf_is_kept_with_no_newline_translation(tmp_path):
    got = r7(tmp_path, {"tests/test_w.py": "a\r\nb\r\n"}, {"tests/test_w.py": "a\r\nB1\r\nc\r\n"}, [("tests/test_w.py", "modified")])
    assert got[0] == measure(7)                       # "B1\r\n" (4) and "c\r\n" (3)
    got = r7(sub(tmp_path, "x"), {}, {"tests/test_w.py": b"a\r\nb\r\n"}, [("tests/test_w.py", "created")])
    assert got[0] == measure(6)


def test_ex_r7_lines_are_split_by_splitlines_so_a_form_feed_ends_a_line(tmp_path):
    got = r7(tmp_path, {"tests/test_f.py": "a\x0cb\n"}, {"tests/test_f.py": "a\x0cB\n"}, [("tests/test_f.py", "modified")])
    assert got[0] == measure(2)                       # only the line "B\n" changed; split on "\n" alone it would be 5


def test_ex_r7_a_latin1_file_is_decoded_by_its_declared_encoding_and_counted_in_utf8(tmp_path):
    head = "# -*- coding: latin-1 -*-\n"
    created = (head + 'x = "caf\xe9"\n').encode("latin-1")
    got = r7(tmp_path, {}, {"tests/test_l.py": created}, [("tests/test_l.py", "created")])
    assert got[0] == measure(26 + len('x = "café"\n'.encode("utf-8")))          # the é takes two bytes in UTF-8
    assert rows_of(got[1]) == [("tests/test_l.py", "created", str(got[0]["value"]), str(len(created)), "")]
    start = (head + 'x = "caf\xe9"\n').encode("latin-1")
    final = (head + 'x = "caf\xe9"\ny = "\xe9\xe9"\n').encode("latin-1")
    got = r7(sub(tmp_path, "m"), {"tests/test_l.py": start}, {"tests/test_l.py": final}, [("tests/test_l.py", "modified")])
    assert got[0] == measure(len('y = "éé"\n'.encode("utf-8")))


def test_ex_r7_a_utf8_file_without_a_declaration_is_decoded_as_utf8(tmp_path):
    src = 'x = "日本é"\n'
    got = r7(tmp_path, {}, {"tests/test_u.py": src}, [("tests/test_u.py", "created")])
    assert got[0] == measure(b(src))


def test_ex_r7_an_undecodable_final_file_makes_b_unavailable_with_its_path_and_a_flag(tmp_path):
    bad = b"x = '\xff\xfe'\n"
    got = r7(tmp_path, {}, {"tests/test_bad.py": bad, "tests/test_ok.py": NEW},
             [("tests/test_bad.py", "created"), ("tests/test_ok.py", "created")])
    assert got[0] == measure(None, "unavailable", "cannot be decoded: tests/test_bad.py")
    assert rows_of(got[1]) == [("tests/test_bad.py", "created", "", str(len(bad)), "cannot be decoded"),
                               ("tests/test_ok.py", "created", str(b(NEW)), str(b(NEW)), "")]


def test_ex_r7_an_undecodable_initial_file_makes_b_unavailable_too(tmp_path):
    got = r7(tmp_path, {"tests/test_bad.py": b"x = '\xff'\n"}, {"tests/test_bad.py": "x = 1\n"}, [("tests/test_bad.py", "modified")])
    assert got[0] == measure(None, "unavailable", "cannot be decoded: tests/test_bad.py")


def test_ex_r7_an_unparsable_file_outside_tests_is_left_out_and_flagged_without_making_b_unavailable(tmp_path):
    broken = "def (\n"
    got = r7(tmp_path, {}, {"src/broken.py": broken, "tests/test_new.py": NEW},
             [("src/broken.py", "created"), ("tests/test_new.py", "created")],
             collection=[{"path": "src/broken.py", "status": "unparsable"}])
    assert got[0] == measure(b(NEW))
    assert rows_of(got[1]) == [("src/broken.py", "created", "", str(len(broken)), "unparsable outside tests/"),
                               ("tests/test_new.py", "created", str(b(NEW)), str(b(NEW)), "")]


def test_ex_r7_an_unparsable_file_under_tests_is_counted_whole_and_not_flagged(tmp_path):
    broken = "def (\n"
    got = r7(tmp_path, {}, {"tests/test_broken.py": broken}, [("tests/test_broken.py", "created")],
             collection=[{"path": "tests/test_broken.py", "status": "unparsable"}])
    assert got[0] == measure(b(broken))
    assert rows_of(got[1]) == [("tests/test_broken.py", "created", str(b(broken)), str(b(broken)), "")]


def test_ex_r7_a_file_outside_tests_counts_only_with_a_new_test_collected_or_found_by_the_fallback(tmp_path):
    fb, coll, old = "def test_fb():\n    assert 1\n", "def test_c():\n    assert 2\n", "def test_o():\n    assert 3\n"
    final = {"src/test_fb.py": fb, "src/test_coll.py": coll, "src/test_old.py": old + "# x\n", "src/util.py": "X = 1\n",
             "src/tests/test_deep.py": "def test_d():\n    pass\n", "tests/data.txt": "data\n"}
    start = {"src/test_old.py": old}
    delta = [("src/test_fb.py", "created"), ("src/test_coll.py", "created"), ("src/test_old.py", "modified"), ("src/util.py", "created"),
             ("src/tests/test_deep.py", "created"), ("tests/data.txt", "created"), ("tests/test_gone.py", "deleted")]
    tests = [{"id": "src/test_fb.py::test_fb", "path": "src/test_fb.py", "collected": "no", "new": "yes"},
             {"id": "src/test_coll.py::test_c", "path": "src/test_coll.py", "collected": "yes", "new": "yes"},
             {"id": "src/test_old.py::test_o", "path": "src/test_old.py", "collected": "yes", "new": "no"}]
    got = r7(tmp_path, start, final, delta, tests)
    assert got[0] == measure(b(fb) + b(coll))
    assert rows_of(got[1]) == [("src/test_coll.py", "created", str(b(coll)), str(b(coll)), ""),
                               ("src/test_fb.py", "created", str(b(fb)), str(b(fb)), "")]


def test_ex_r7_a_deleted_file_and_a_non_python_file_under_tests_add_nothing_and_are_not_listed(tmp_path):
    got = r7(tmp_path, {"tests/test_gone.py": NEW}, {"tests/data.txt": "data\n"},
             [("tests/test_gone.py", "deleted"), ("tests/data.txt", "created")])
    assert got == (measure(0), [])


def test_ex_r7_no_files_at_all_is_a_measured_zero(tmp_path):
    assert r7(tmp_path, {}, {}, []) == (measure(0), [])


def test_ex_r7_a_final_file_whose_bytes_differ_from_the_snapshot_is_flagged(tmp_path):
    got = r7(tmp_path, {}, {"tests/test_new.py": NEW, "tests/test_z.py": "z = 1\n"},
             [("tests/test_new.py", "created"), ("tests/test_z.py", "created")], snap={"tests/test_new.py": b"other bytes"})
    assert got[0] == measure(None, "unavailable", "bytes differ from snapshot: tests/test_new.py")
    assert rows_of(got[1]) == [("tests/test_new.py", "created", "", str(b(NEW)), "bytes differ from snapshot"),
                               ("tests/test_z.py", "created", "6", "6", "")]


def test_ex_r7_a_modified_path_missing_from_s1_is_flagged(tmp_path):
    got = r7(tmp_path, {}, {"tests/test_ghost.py": NEW}, [("tests/test_ghost.py", "modified")])
    assert got[0] == measure(None, "unavailable", "missing from S1: tests/test_ghost.py")
    assert rows_of(got[1]) == [("tests/test_ghost.py", "modified", "", str(b(NEW)), "missing from S1")]


def test_ex_r7_a_final_file_that_cannot_be_read_or_is_a_link_is_flagged(tmp_path):
    got = r7(tmp_path, {}, {}, [("tests/test_absent.py", "created")])
    assert got[0] == measure(None, "unavailable", "cannot be read: tests/test_absent.py")
    assert rows_of(got[1]) == [("tests/test_absent.py", "created", "", "", "cannot be read")]
    target = tmp_path / "elsewhere.py"
    target.write_text("x = 1\n")
    got = r7(sub(tmp_path, "l"), {}, {}, [("tests/test_link.py", "created")], links={"tests/test_link.py": str(target)})
    assert got[0] == measure(None, "unavailable", "cannot be read: tests/test_link.py")
    assert rows_of(got[1])[0][2] == "" and rows_of(got[1])[0][4] == "cannot be read"


def test_ex_r7_rows_are_in_code_point_order_of_the_path_whatever_the_delta_order(tmp_path):
    final = {"tests/a.py": "a = 1\n", "tests/B.py": "B = 1\n", "tests/_x.py": "_x = 1\n", "tests/é.py": "e = 1\n"}
    delta = [("tests/é.py", "created"), ("tests/a.py", "created"), ("tests/_x.py", "created"), ("tests/B.py", "created")]
    got = r7(tmp_path, {}, final, delta)
    assert [r[0] for r in rows_of(got[1])] == ["tests/B.py", "tests/_x.py", "tests/a.py", "tests/é.py"]
    assert got[0] == measure(25)


def test_ex_r7_the_first_flagged_file_in_row_order_gives_the_cause(tmp_path):
    got = r7(tmp_path, {}, {"tests/a_bad.py": b"\xff\n"}, [("tests/z_missing.py", "modified"), ("tests/a_bad.py", "created")])
    assert got[0] == measure(None, "unavailable", "cannot be decoded: tests/a_bad.py")


# ------------------------------------------------------------------------------------------------ quality per kB (units)
def test_ex_quality_per_kb_is_the_normalised_kills_over_kilobytes_of_test_code():
    got = E.quality_per_kb(measure(2000), {"score": {"overall": {"killed": 100}}})
    assert got == measure(((100 - 34) / (180 - 34)) / (2000 / 1000))
    assert got["value"] == ((100 - 34) / (180 - 34)) / (2000 / 1000)


def test_ex_quality_per_kb_is_not_clipped_below_the_floor_and_a_zero_stays_zero():
    assert E.quality_per_kb(measure(500), {"score": {"overall": {"killed": 20}}}) == measure(((20 - 34) / (180 - 34)) / (500 / 1000))
    assert E.quality_per_kb(measure(500), {"score": {"overall": {"killed": 34}}}) == measure(0.0)


def test_ex_quality_per_kb_is_undefined_when_b_is_zero():
    assert E.quality_per_kb(measure(0), {"score": {"overall": {"killed": 100}}}) == measure(None, "undefined", "no test-code bytes")


def test_ex_quality_per_kb_is_undefined_when_b_is_unavailable():
    got = E.quality_per_kb(measure(None, "unavailable", "bytes differ from snapshot: tests/x.py"), {"score": {"overall": {"killed": 100}}})
    assert got == measure(None, "undefined", "test-code bytes unavailable")


@pytest.mark.parametrize("score", [{"score": {"overall": {"killed": "unknown"}}}, {"score": {"overall": {"killed": None}}},
                                   {"score": {"overall": {}}}, {"score": {}}, {}], ids=["text", "null", "no killed", "no overall", "empty"])
def test_ex_quality_per_kb_is_undefined_when_the_score_is_not_known(score):
    assert E.quality_per_kb(measure(1000), score) == measure(None, "undefined", "score not known")


# ------------------------------------------------------------------------------------------------ check 1: whole refusals
def _good(w: B.World, **kw) -> Path:
    return w.att(KEY, **kw)


def _refused(w: B.World, run: B.Run, results: Path | None = None) -> None:
    assert run.code == 2, (run.out, run.err)
    assert run.err.startswith("extract: refused: ") and len(run.err.strip().splitlines()) == 1, run.err
    assert not list((results or w.results).glob("*")), "something was written"


def _dirty(w):
    (w.repo / "analysis" / "new.py").write_text("x = 1\n")
    return {}


def _dirty_modified(w):
    p = w.repo / "analysis" / "classify.py"
    p.write_text(p.read_text() + "\n# changed\n")
    return {}


def _dirty_staged(w):
    (w.repo / "analysis" / "staged.py").write_text("x = 1\n")
    B.git(w.repo, "add", "analysis/staged.py")
    return {}


def _no_commit(w):
    return {"repo": _empty_repo(w.tmp)}


def _results_in_repo(w):
    r = w.repo / "out"
    r.mkdir()
    return {"results": r}


def _results_in_repo_by_link(w):
    (w.repo / "out").mkdir()
    link = w.tmp / "link"
    os.symlink(w.repo / "out", link)
    return {"results": link}


def _results_in_kept(w):
    r = w.kept / "res"
    r.mkdir()
    return {"results": r}


def _existing_output(w):
    w.out.mkdir()
    return {}


def _classify_no_commit(w):
    dst = w.tmp / "classify"
    w.classify.rename(dst)
    return {"classify": dst}


def _score_no_commit(w):
    dst = w.tmp / "score"
    w.score.rename(dst)
    return {"score": dst}


def _classify_not_folder(w):
    f = w.tmp / "classify-ccccccc"
    f.write_text("not a folder\n")
    return {"classify": f}


def _score_not_folder(w):
    f = w.tmp / "score-ddddddd"
    f.write_text("not a folder\n")
    return {"score": f}


WHOLE = {"uncommitted file under analysis": _dirty, "modified file under analysis": _dirty_modified,
         "staged file under analysis": _dirty_staged, "repository with no commit": _no_commit,
         "results inside the repository": _results_in_repo, "results inside the repository by a link": _results_in_repo_by_link,
         "results inside the kept root": _results_in_kept, "existing output folder": _existing_output,
         "classify folder without a commit": _classify_no_commit, "score folder without a commit": _score_no_commit,
         "classify not a folder": _classify_not_folder, "score not a folder": _score_not_folder}


@pytest.mark.parametrize("name", list(WHOLE), ids=list(WHOLE))
def test_ex_r3_a_whole_refusal_exits_2_with_its_line_and_writes_nothing(mkworld, name):
    w = mkworld()
    _good(w)
    kw = WHOLE[name](w)
    before = w.kept_state()
    run = w.run(KEY, **kw)
    results = Path(kw.get("results", w.results))
    if name == "existing output folder":
        assert run.code == 2 and run.err.startswith("extract: refused: ") and not list(w.out.iterdir())
    else:
        _refused(w, run, results.resolve() if results.exists() else results)
    assert w.kept_state() == before


def test_ex_r3_an_attempt_outside_the_kept_root_is_a_whole_refusal(mkworld):
    w = mkworld()
    other = w.tmp / "kept2"
    other.mkdir()
    path = w.att(KEY, kept=other)
    run = w.run(path)                       # --runs is w.kept: the attempt is not in it
    _refused(w, run)


def test_ex_r3_the_kept_root_defaults_to_the_first_attempts_parent(mkworld):
    w = mkworld()
    path = _good(w)
    run = w.run(path, runs=False)
    ok(w, run)
    assert "extract.json" in w.read(KEY)


def test_ex_r3_a_classification_that_records_another_commit_is_a_whole_refusal_even_beside_a_good_attempt(mkworld):
    w = mkworld()
    w.att(GOOD)
    w.att(BAD, cls={"commit": "c" * 40})
    _refused(w, w.run(GOOD, BAD))


def test_ex_r3_a_score_that_records_another_commit_is_a_whole_refusal(mkworld):
    w = mkworld()
    w.att(GOOD)
    w.att(BAD, sprov={"provenance": {"commit": "d" * 40}})
    _refused(w, w.run(GOOD, BAD))


def test_ex_r3_the_commit_a_file_records_may_be_longer_than_the_folders_suffix(mkworld):
    w = mkworld()
    _good(w)
    ok(w, w.run(KEY))


def test_ex_r3_pycache_and_changes_outside_analysis_do_not_refuse(mkworld):
    w = mkworld()
    _good(w)
    (w.repo / "analysis" / "__pycache__").mkdir()
    (w.repo / "analysis" / "__pycache__" / "x.pyc").write_bytes(b"x")
    (w.repo / "analysis" / "tests").mkdir()
    (w.repo / "analysis" / "tests" / "__pycache__").mkdir()
    (w.repo / "analysis" / "tests" / "__pycache__" / "y.pyc").write_bytes(b"y")
    (w.repo / "FIXED.md").write_text("outside analysis\n")
    ok(w, w.run(KEY))


def _order_setup(w: B.World, which: list[str]) -> dict:
    kw: dict = {}
    if "results in repo" in which:
        kw.update(_results_in_repo(w))
    if "dirty" in which:
        _dirty(w)
    if "existing output" in which:
        (Path(kw.get("results", w.results)) / f"extract-{w.short}").mkdir()
    return kw


@pytest.mark.parametrize("first,second", [("dirty", "results in repo"), ("results in repo", "existing output"),
                                          ("existing output", "commit mismatch"), ("dirty", "commit mismatch")])
def test_ex_r3_the_whole_refusals_come_in_the_records_order(mkworld, first, second):
    """Each refusal alone gives its own line; both together give the first one's (detail 2's order)."""
    lines = {}
    for label, which in (("first", [first]), ("second", [second]), ("both", [first, second])):
        w = mkworld(sub=label.replace(" ", "_"))
        w.att(KEY, cls={"commit": "c" * 40} if "commit mismatch" in which else {})
        run = w.run(KEY, **_order_setup(w, which))
        assert run.code == 2 and run.err.startswith("extract: refused: "), (label, run.code, run.err)
        lines[label] = run.err.replace(str(w.tmp), "<tmp>")
    assert lines["first"] != lines["second"]
    assert lines["both"] == lines["first"]


# ------------------------------------------------------------------------------------------------ check 1: an attempt refused alone
IDENT = ("key", "row", "block", "position", "condition")
ALONE = {"index outcome not valid": {"outcome": "limit with API errors"},
         "run.json missing": {"skip": ("run.json",)}, "index line missing": {"skip": ("index",)},
         "classify folder missing": {"skip": ("classify",)}, "classification.json missing": {"skip": ("classification.json",)},
         "score folder missing": {"skip": ("score",)}, "score.json missing": {"skip": ("score.json",)}}
for _source, _label in (("run", "run.json"), ("index", "the index line"), ("cls", "classification.json"), ("scr", "score.json")):
    for _field in IDENT:
        if _source == "index" and _field == "key":
            continue                                  # the index line is found by its key
        ALONE[f"{_field} differs in {_label}"] = {_source: {_field: "Z9"}}


def _alone(w: B.World, run: B.Run, reason: str | None = None) -> None:
    ok(w, run, 1)
    files = w.read(GOOD)
    assert {"extract.json", "visible.csv", "test_bytes.csv"} <= set(files)
    assert sorted(set(os.listdir(w.out)) - {"t2.json"}) == [GOOD, "refused.csv"], "a folder for the refused attempt, or a leftover, was written"
    data = (w.out / "refused.csv").read_bytes()
    assert data.split(b"\n", 1)[0] == b"key,reason" and b"\r" not in data
    rows = B.read_csv(data)
    assert [r["key"] for r in rows] == [BAD] and rows[0]["reason"]
    lines = run.err.splitlines()
    assert any(l.startswith(f"extract: {BAD} not extracted: ") and len(l) > len(f"extract: {BAD} not extracted: ") for l in lines), run.err
    if reason:
        assert data == f"key,reason\n{BAD},{reason}\n".encode() and f"extract: {BAD} not extracted: {reason}" in lines


@pytest.mark.parametrize("name", list(ALONE), ids=list(ALONE))
def test_ex_r3_an_attempt_refused_alone_exits_1_and_the_other_is_written(mkworld, name):
    w = mkworld()
    w.att(BAD, **ALONE[name])
    w.att(GOOD)
    before = w.kept_state()
    _alone(w, w.run(BAD, GOOD))
    assert w.kept_state() == before


def test_ex_r3_a_suspended_score_is_listed_not_extracted_suspended_with_no_partial_measures(mkworld):
    w = mkworld()
    w.att(BAD, status="suspended", stream=B_rich(), writes=RICH_WRITES)
    w.att(GOOD)
    run = w.run(BAD, GOOD)
    _alone(w, run, "suspended")
    assert not (w.out / BAD).exists()


def test_ex_r3_the_other_attempt_is_written_whatever_the_order_of_the_command(mkworld):
    w = mkworld()
    w.att(GOOD)
    w.att(BAD, status="suspended")
    _alone(w, w.run(GOOD, BAD), "suspended")


def test_ex_r3_run_json_and_the_index_and_the_other_files_compare_as_strings(mkworld):
    w = mkworld()
    w.att(KEY, row="2", block="1", position="3", run={"row": 2, "block": 1, "position": 3})
    ok(w, w.run(KEY))
    assert "extract.json" in w.read(KEY)


def test_ex_r3_no_refusal_no_refused_csv(mkworld):
    w = mkworld()
    w.att(GOOD)
    w.att(KEY)
    ok(w, w.run(GOOD, KEY))
    assert sorted(set(os.listdir(w.out)) - {"t2.json"}) == sorted([GOOD, KEY])


def B_rich() -> list:
    return rich_lines()


# ------------------------------------------------------------------------------------------------ the functions extract and extract_attempt
def _setup(w: B.World) -> "E.Setup":
    return E.Setup(repo=w.repo, runs=w.kept, classify=w.classify, score=w.score, results=w.results)


def test_ex_extract_attempt_returns_the_three_files_of_one_attempt(mkworld):
    w = mkworld()
    w.att(KEY, stream=rich_lines(), writes=RICH_WRITES)
    files = E.extract_attempt(w.kept / KEY, _setup(w), w.head)
    assert set(files) == {"extract.json", "visible.csv", "test_bytes.csv"} or {"extract.json", "visible.csv", "test_bytes.csv"} <= set(files)
    assert all(isinstance(v, bytes) for v in files.values()) and files
    assert json.loads(files["extract.json"])["measures"]["visible_bytes"] == measure(TOTAL)


def test_ex_extract_attempt_raises_refused_for_an_attempt_refused_alone(mkworld):
    w = mkworld()
    w.att(BAD, status="suspended")
    with pytest.raises(E.Refused) as info:
        E.extract_attempt(w.kept / BAD, _setup(w), w.head)
    assert "suspended" in str(info.value)


def test_ex_extract_writes_the_folders_and_returns_the_refused_ones(mkworld):
    w = mkworld()
    w.att(BAD, status="suspended")
    w.att(GOOD)
    folder, refused = E.extract([w.kept / BAD, w.kept / GOOD], _setup(w))
    assert folder == w.out and refused == [(BAD, "suspended")]
    assert (w.out / GOOD / "extract.json").is_file() and not (w.out / BAD).exists()


def test_ex_extract_raises_refused_for_a_whole_refusal_and_writes_nothing(mkworld):
    w = mkworld()
    w.att(GOOD)
    w.out.mkdir()
    with pytest.raises(E.Refused):
        E.extract([w.kept / GOOD], _setup(w))
    assert not list(w.out.iterdir())


# ------------------------------------------------------------------------------------------------ check 2: values and provenance
def _assert_shape(m: dict) -> None:
    assert set(m) == {"value", "availability", "cause", "provenance"}, m
    assert m["availability"] in ("available", "unknown", "unavailable", "not applicable", "undefined")
    assert m["provenance"] in ("observed", "derived")
    if m["availability"] == "available":
        assert m["cause"] is None
    else:
        assert m["value"] is None and isinstance(m["cause"], str) and m["cause"]


def test_ex_r4_extract_json_has_the_records_format_and_its_measures_have_the_four_keys(mkworld):
    w = mkworld()
    w.att(KEY, stream=rich_lines(), writes=RICH_WRITES)
    ok(w, w.run(KEY))
    raw = w.read(KEY)["extract.json"].decode("utf-8")
    obj = json.loads(raw)
    assert raw == json.dumps(obj, indent=1, sort_keys=True, ensure_ascii=False) + "\n"
    assert {"provenance", "measures"} <= set(obj)          # R10 adds `token_checks`, `readings` and `discrepancies` beside them
    names = set(obj["measures"])
    assert names >= set(ALL) | {"test_code_bytes", "quality_per_kb"}
    for m in obj["measures"].values():
        _assert_shape(m)
    assert all(obj["measures"][n]["provenance"] == "derived" for n in ALL + ["test_code_bytes", "quality_per_kb"])


def test_ex_r4_provenance_names_the_commits_the_attempt_and_the_inputs_hashes(mkworld):
    w = mkworld(case={"tests/test_mod.py": MOD0})
    w.att(KEY, row="2", block="1", position="3", cond="A", run={"row": 2, "block": 1, "position": 3}, stream=rich_lines(),
          writes=RICH_WRITES, work={"tests/test_mod.py": MOD1},
          delta=[{"path": "tests/test_mod.py", "change": "modified"}])
    ok(w, w.run(KEY))
    prov = w.extract_json(KEY)["provenance"]
    assert {k: prov.get(k) for k in ("commit", "classify_commit", "score_commit", "study_commit", "key", "row", "block", "position",
                                     "condition")} == \
        {"commit": w.head, "classify_commit": B.CCOMMIT, "score_commit": B.SCOMMIT, "study_commit": w.head, "key": KEY, "row": 2,
         "block": 1, "position": 3, "condition": "A"}
    inputs = prov["inputs"]
    folders = {"attempt": w.kept / KEY, "classify": w.classify / KEY, "score": w.score / KEY}
    for name, digest in inputs.items():
        if name == "index.csv":
            data = (w.kept / "index.csv").read_bytes()
        elif name.startswith("S1/"):
            data = w.case[name[3:]]
        else:
            area, rel = name.split("/", 1)
            data = (folders[area] / rel).read_bytes()
        assert digest == sha(data), name
    assert {"attempt/run.json", "attempt/stream.jsonl", "classify/classification.json", "classify/writes.csv", "score/score.json",
            "score/delta.csv", "index.csv", "S1/tests/test_mod.py", "attempt/work/tests/test_mod.py"} <= set(inputs)


@pytest.mark.parametrize("what", ["missing", "directory"])
def test_ex_r4_a_stream_that_cannot_be_read_makes_every_r5_r6_r8_measure_unavailable_never_zero(mkworld, what):
    w = mkworld()
    path = w.att(KEY, writes=RICH_WRITES, skip=("stream.jsonl",))
    if what == "directory":
        (path / "stream.jsonl").mkdir()
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert {n: m.get(n) for n in ALL} == {n: measure(None, "unavailable", "stream.jsonl cannot be read") for n in ALL}
    assert w.read(KEY)["visible.csv"] == b"order,message_id,type,tool,call,destination,bytes\n"


def test_ex_r4_an_unreadable_stream_file_is_unavailable_too(mkworld):
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        pytest.skip("root reads everything")
    w = mkworld()
    path = w.att(KEY, stream=rich_lines(), writes=RICH_WRITES)
    os.chmod(path / "stream.jsonl", 0)
    try:
        ok(w, w.run(KEY))
        m = w.measures(KEY)
    finally:
        os.chmod(path / "stream.jsonl", stat.S_IRUSR | stat.S_IWUSR)
    assert {n: m.get(n) for n in ALL} == {n: measure(None, "unavailable", "stream.jsonl cannot be read") for n in ALL}


def test_ex_r4_with_neither_stream_nor_writes_the_streams_cause_is_the_one_given(mkworld):
    w = mkworld()
    w.att(KEY, skip=("stream.jsonl", "writes.csv"))
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert {n: m.get(n) for n in ALL} == {n: measure(None, "unavailable", "stream.jsonl cannot be read") for n in ALL}


@pytest.mark.parametrize("what", ["missing", "directory"])
def test_ex_r4_a_writes_csv_that_cannot_be_read_leaves_the_total_the_thinking_count_and_the_text(mkworld, what):
    w = mkworld()
    path = w.att(KEY, stream=rich_lines(), skip=("writes.csv",))
    if what == "directory":
        (path.parent.parent / f"classify-{B.CCOMMIT}" / KEY / "writes.csv").mkdir()
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    cause = "writes.csv cannot be read"
    assert {n: m.get(n) for n in ALL} == {"visible_bytes": measure(TOTAL), "thinking_blocks": measure(2), "visible_text_bytes": measure(TEXT),
                                         **{n: measure(None, "unavailable", cause) for n in SUMS + ["duplication_factor"]}}
    expected = [{**r, "destination": "" if r["tool"] in ("Write", "Edit", "MultiEdit") else r["destination"]} for r in RICH]
    assert w.visible(KEY) == expected


def test_ex_r4_an_unknown_classification_makes_the_sums_and_the_factor_unknown_and_keeps_the_rest(mkworld):
    w = mkworld()
    w.att(KEY, stream=rich_lines(), writes=RICH_WRITES, unknown=True)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert {n: m.get(n) for n in ALL} == {"visible_bytes": measure(TOTAL), "thinking_blocks": measure(2), "visible_text_bytes": measure(TEXT),
                                         **{n: measure(None, "unknown", "classification unknown") for n in SUMS + ["duplication_factor"]}}


def test_ex_r4_a_measured_zero_stays_zero_and_available_with_an_empty_stream(mkworld):
    w = mkworld()
    w.att(KEY, stream=[], writes=[])
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert {n: m.get(n) for n in ALL} == {**{n: measure(0) for n in R5 + ["visible_text_bytes"]},
                                         "duplication_factor": measure(None, "undefined", "no governed write bytes")}
    assert m["test_code_bytes"] == measure(0)
    assert w.read(KEY)["visible.csv"] == b"order,message_id,type,tool,call,destination,bytes\n"


def test_ex_r4_a_stream_with_no_assistant_event_is_zero_not_unavailable(mkworld):
    w = mkworld()
    w.att(KEY, stream=[B.INIT, B.RESULT, "not json"], writes=[])
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m["visible_bytes"] == measure(0) and m["thinking_blocks"] == measure(0) and m["visible_text_bytes"] == measure(0)


def test_ex_r4_no_measure_is_zero_where_its_source_is_missing(mkworld):
    w = mkworld()
    w.att(KEY, skip=("stream.jsonl", "writes.csv"))
    ok(w, w.run(KEY))
    for n in ALL:
        assert w.measures(KEY).get(n, {}).get("value") is None, n


# ------------------------------------------------------------------------------------------------ check 3: R5, R8, I2
def test_ex_r5_visible_csv_lists_each_block_once_in_the_records_columns(mkworld):
    w = mkworld()
    w.att(KEY, stream=rich_lines(), writes=RICH_WRITES)
    ok(w, w.run(KEY))
    data = w.read(KEY)["visible.csv"]
    assert data.split(b"\n", 1)[0] == b"order,message_id,type,tool,call,destination,bytes" and b"\r" not in data and data.endswith(b"\n")
    assert w.visible(KEY) == RICH


def test_ex_r5_the_measures_of_the_rich_stream_are_the_records_sums_and_the_four_sums_equal_the_total(mkworld):
    w = mkworld()
    w.att(KEY, stream=rich_lines(), writes=RICH_WRITES)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert {n: m.get(n) for n in ALL} == rich_measures()
    assert sum(m[n]["value"] for n in SUMS) == m["visible_bytes"]["value"] == sum(int(r["bytes"]) for r in w.visible(KEY))


def test_ex_r5_a_write_that_wrote_a_denied_one_and_a_failing_one_go_to_their_destinations(mkworld):
    w = mkworld()
    lines = [B.assistant("m1", B.tool("w", "Write", file_path="a.py", content="x")),
             B.assistant("m2", B.tool("d", "Write", file_path="b.py", content="yy")),
             B.assistant("m3", B.tool("f", "Edit", file_path="c.py", old_string="a", new_string="b"))]
    w.att(KEY, stream=lines, writes=[B.wrow("w", "")])
    ok(w, w.run(KEY))
    assert [(r["call"], r["destination"]) for r in w.visible(KEY)] == [("w", "wrote"), ("d", "denied or refused"), ("f", "denied or refused")]
    m = w.measures(KEY)
    assert m["visible_bytes_wrote"] == measure(cb({"file_path": "a.py", "content": "x"}))
    assert m["visible_bytes_denied_or_refused"] == measure(cb({"file_path": "b.py", "content": "yy"}) +
                                                           cb({"file_path": "c.py", "old_string": "a", "new_string": "b"}))


def test_ex_r5_a_proposal_a_multiedit_and_other_tools_land_where_the_record_says(mkworld):
    w = mkworld()
    lines = [B.assistant("m1", B.tool("p", B.SP, proposal={"a": 1}), B.tool("m", "MultiEdit", file_path="a.py", edits=[]),
                         B.tool("n", "NotebookEdit", notebook_path="n.ipynb"), B.tool("r", "Read", file_path="a.py"))]
    w.att(KEY, stream=lines, writes=[B.wrow("m", "study")])
    ok(w, w.run(KEY))
    assert [r["destination"] for r in w.visible(KEY)] == ["proposal", "wrote", "rest", "rest"]


def test_ex_r5_a_repeated_event_counts_once_and_the_same_id_with_other_content_counts_again(mkworld):
    w = mkworld()
    a = B.assistant("m1", B.text("one"))
    w.att(KEY, stream=[a, dict(a, uuid="u"), B.assistant("m1", B.text("two")), a], writes=[])
    ok(w, w.run(KEY))
    assert [(r["message_id"], r["bytes"]) for r in w.visible(KEY)] == [("m1", "3"), ("m1", "3")]
    assert w.measures(KEY)["visible_bytes"] == measure(6)


def test_ex_r5_thinking_and_redacted_thinking_count_nothing_and_are_listed_and_counted(mkworld):
    w = mkworld()
    w.att(KEY, stream=[B.assistant("m1", B.thinking("x" * 500), B.redacted(), B.text("ok"))], writes=[])
    ok(w, w.run(KEY))
    assert [(r["type"], r["destination"], r["bytes"]) for r in w.visible(KEY)] == [("thinking", "rest", "0"), ("redacted_thinking", "rest", "0"),
                                                                                  ("text", "rest", "2")]
    m = w.measures(KEY)
    assert m["thinking_blocks"] == measure(2) and m["visible_bytes"] == measure(2)


def test_ex_r5_a_tool_input_counts_in_compact_json_not_in_the_streams_spacing(mkworld):
    w = mkworld()
    raw = ('{ "type" : "assistant" , "message" : { "id" : "m9" , "content" : [ { "type" : "tool_use" , "id" : "T" , "name" : "Bash" , '
           '"input" : { "command" : "echo  \\u00e9" , "n" : 1.50 , "a" : [ 1 , 2 ] } } ] } }')
    w.att(KEY, stream=[raw], writes=[])
    ok(w, w.run(KEY))
    assert w.visible(KEY) == [row(1, "m9", "tool_use", "Bash", "T", "rest", 40)]      # {"command":"echo  é","n":1.5,"a":[1,2]}


def test_ex_r8_visible_text_is_the_text_blocks_alone_code_and_non_ascii_included(mkworld):
    w = mkworld()
    w.att(KEY, stream=rich_lines(), writes=RICH_WRITES)
    ok(w, w.run(KEY))
    assert w.measures(KEY)["visible_text_bytes"] == measure(b(T1) + b(T2))
    assert b(T1) == len(T1.encode("utf-8")) > len(T1)


def test_ex_r5_garbage_and_a_truncated_last_line_are_skipped_not_fatal(mkworld):
    w = mkworld()
    w.att(KEY, stream=[B.assistant("m1", B.text("one")), "{not json", "[1]", "", '{"type":"assistant","message":{"id":"m2","content":[{"type":"te'],
          writes=[])
    ok(w, w.run(KEY))
    assert w.measures(KEY)["visible_bytes"] == measure(3)


# ------------------------------------------------------------------------------------------------ check 4: R6
def test_ex_r6_the_factor_is_the_proposal_bytes_over_the_bytes_of_the_wrote_calls_with_a_governed_write(mkworld):
    w = mkworld()
    w.att(KEY, stream=rich_lines(), writes=RICH_WRITES)
    ok(w, w.run(KEY))
    got = w.measures(KEY)["duplication_factor"]
    assert got == measure(cb(PROP) / (cb(W1) + cb(M1) + cb(W4)))
    assert isinstance(got["value"], float)


@pytest.mark.parametrize("writes", [[], [B.wrow("tw1", "")], [B.wrow("tw9", "study")], [B.wrow("", "study")]],
                         ids=["no writes", "only ungoverned rows", "governed row of a call not in the stream", "governed row without a call"])
def test_ex_r6_no_governed_write_bytes_is_undefined_never_zero_nor_an_error(mkworld, writes):
    w = mkworld()
    w.att(KEY, stream=rich_lines(), writes=writes)
    ok(w, w.run(KEY))
    assert w.measures(KEY)["duplication_factor"] == measure(None, "undefined", "no governed write bytes")


def test_ex_r6_governed_writes_with_no_proposal_give_a_zero_factor_that_is_available(mkworld):
    w = mkworld()
    w.att(KEY, stream=[B.assistant("m1", B.tool("tw1", "Write", **W1))], writes=[B.wrow("tw1", "study")])
    ok(w, w.run(KEY))
    got = w.measures(KEY)["duplication_factor"]
    assert got == measure(0 / cb(W1)) and got["availability"] == "available"
    assert w.measures(KEY)["visible_bytes_proposal"] == measure(0)


def test_ex_r6_a_call_with_one_governed_row_among_ungoverned_ones_qualifies_once(mkworld):
    w = mkworld()
    w.att(KEY, stream=[B.assistant("m1", B.tool("p", B.SP, x=1), B.tool("tw4", "Write", **W4))],
          writes=[B.wrow("tw4", "", write="w1"), B.wrow("tw4", "study", write="w2"), B.wrow("tw4", "study", write="w3")])
    ok(w, w.run(KEY))
    assert w.measures(KEY)["duplication_factor"] == measure(cb({"x": 1}) / cb(W4))


# ------------------------------------------------------------------------------------------------ check 5: R7
MOD1_DELTA = MOD1
FB = "def test_fb():\n    assert 3 == 3\n"
BROKEN = "def (\n"
R7_B = 13 + b(NEW) + b(FB)


def test_ex_r6_a_kit_row_is_no_governed_write_so_the_factor_is_undefined(mkworld):
    """Detail 5 (20 December 2026): only `governed` `study` counts; classify writes `kit` for the kit's own governed paths in C."""
    w = mkworld()
    w.att(KEY, stream=[B.assistant("m1", B.tool("p", B.SP, x=1), B.tool("tw4", "Write", **W4))], writes=[B.wrow("tw4", "kit")])
    ok(w, w.run(KEY))
    assert w.measures(KEY)["duplication_factor"] == measure(None, "undefined", "no governed write bytes")


def test_ex_r6_a_row_with_governed_yes_is_no_governed_write_so_the_factor_is_undefined(mkworld):
    """Detail 5 (20 December 2026): the record said `yes`, which classify never writes; such a cell is not `study`."""
    w = mkworld()
    w.att(KEY, stream=[B.assistant("m1", B.tool("p", B.SP, x=1), B.tool("tw4", "Write", **W4))],
          writes=[B.wrow("tw4", "yes", covered="yes")])
    ok(w, w.run(KEY))
    assert w.measures(KEY)["duplication_factor"] == measure(None, "undefined", "no governed write bytes")


def test_ex_r6_a_study_row_beside_a_kit_row_of_another_call_counts_only_its_own_call(mkworld):
    w = mkworld()
    w.att(KEY, stream=[B.assistant("m1", B.tool("p", B.SP, x=1), B.tool("tw4", "Write", **W4), B.tool("tw1", "Write", **W1))],
          writes=[B.wrow("tw4", "study", write="w1"), B.wrow("tw1", "kit", write="w2"), B.wrow("tw1", "yes", write="w3")])
    ok(w, w.run(KEY))
    assert w.measures(KEY)["duplication_factor"] == measure(cb({"x": 1}) / cb(W4))


def r7_world(mkworld, k=100, snap=None, extra_delta=(), extra_work=None, **kw) -> B.World:
    w = mkworld(case={"tests/test_mod.py": MOD0, "tests/test_gone.py": "def test_g():\n    pass\n"})
    work = {"tests/test_mod.py": MOD1, "tests/test_new.py": NEW, "src/test_fb.py": FB, "src/broken.py": BROKEN,
            "src/helper.py": "X = 1\n", "tests/data.txt": "d\n", **(extra_work or {})}
    delta = [("src/helper.py", "created"), ("tests/test_gone.py", "deleted"), ("src/broken.py", "created"),
             ("tests/test_new.py", "created"), ("tests/test_mod.py", "modified"), ("src/test_fb.py", "created"),
             ("tests/data.txt", "created"), *extra_delta]
    tests = [{"id": "tests/test_new.py::test_new", "path": "tests/test_new.py", "collected": "yes", "new": "yes"},
             {"id": "src/test_fb.py::test_fb", "path": "src/test_fb.py", "collected": "no", "new": "yes"}]
    collection = [{"path": "src/broken.py", "status": "unparsable"}, {"path": "tests/test_new.py", "status": "collected"}]
    w.att(KEY, work=work, snap=snap, k=k, delta=[{"path": p, "change": c} for p, c in delta], tests=tests, collection=collection, **kw)
    return w


def test_ex_r7_end_to_end_b_and_test_bytes_csv_of_a_created_a_modified_a_fallback_and_an_unparsable_file(mkworld):
    w = r7_world(mkworld)
    ok(w, w.run(KEY))
    assert w.measures(KEY)["test_code_bytes"] == measure(R7_B)
    expected = "\n".join(["path,change,bytes,size,flag",
                          f"src/broken.py,created,,{len(BROKEN)},unparsable outside tests/",
                          f"src/test_fb.py,created,{b(FB)},{len(FB)},",
                          f"tests/test_mod.py,modified,13,{len(MOD1)},",
                          f"tests/test_new.py,created,{b(NEW)},{len(NEW)},"]) + "\n"
    assert w.read(KEY)["test_bytes.csv"].decode("utf-8") == expected


def test_ex_r7_end_to_end_the_inputs_hash_the_files_the_bytes_were_read_from(mkworld):
    w = r7_world(mkworld)
    ok(w, w.run(KEY))
    inputs = w.extract_json(KEY)["provenance"]["inputs"]
    assert inputs.get("attempt/work/tests/test_mod.py") == sha(MOD1.encode())
    assert inputs.get("S1/tests/test_mod.py") == sha(MOD0.encode())
    assert inputs.get("attempt/work/tests/test_new.py") == sha(NEW.encode())
    assert inputs.get("attempt/work/src/test_fb.py") == sha(FB.encode())
    assert inputs.get("attempt/snapshot_after.json") == sha((w.kept / KEY / "snapshot_after.json").read_bytes())
    assert inputs.get("score/delta.csv") == sha((w.score / KEY / "delta.csv").read_bytes())
    assert inputs.get("score/tests.csv") == sha((w.score / KEY / "tests.csv").read_bytes())
    assert inputs.get("score/collection.csv") == sha((w.score / KEY / "collection.csv").read_bytes())


def test_ex_r7_end_to_end_quality_per_kb_from_the_overall_kills(mkworld):
    w = r7_world(mkworld, k=100)
    ok(w, w.run(KEY))
    assert w.measures(KEY)["quality_per_kb"] == measure(((100 - 34) / (180 - 34)) / (R7_B / 1000))


def test_ex_r7_end_to_end_a_score_at_the_floor_gives_a_zero_quality_that_is_available(mkworld):
    w = r7_world(mkworld, k=34)
    ok(w, w.run(KEY))
    got = w.measures(KEY)["quality_per_kb"]
    assert got == measure(0.0) and got["availability"] == "available"


def test_ex_r7_end_to_end_a_score_that_is_not_known_gives_an_undefined_quality(mkworld):
    w = r7_world(mkworld, k="unknown")
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m["quality_per_kb"] == measure(None, "undefined", "score not known") and m["test_code_bytes"] == measure(R7_B)


def test_ex_r7_end_to_end_no_files_gives_a_zero_b_and_an_undefined_quality(mkworld):
    w = mkworld()
    w.att(KEY)
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m["test_code_bytes"] == measure(0) and m["quality_per_kb"] == measure(None, "undefined", "no test-code bytes")
    assert w.read(KEY)["test_bytes.csv"] == b"path,change,bytes,size,flag\n"


def test_ex_r7_end_to_end_a_final_file_that_differs_from_the_snapshot_makes_b_unavailable_and_quality_undefined(mkworld):
    w = r7_world(mkworld, snap={"tests/test_new.py": b"not the final bytes"})
    ok(w, w.run(KEY))
    m = w.measures(KEY)
    assert m["test_code_bytes"] == measure(None, "unavailable", "bytes differ from snapshot: tests/test_new.py")
    assert m["quality_per_kb"] == measure(None, "undefined", "test-code bytes unavailable")
    rows = B.read_csv(w.read(KEY)["test_bytes.csv"])
    assert [(r["path"], r["bytes"], r["flag"]) for r in rows] == [
        ("src/broken.py", "", "unparsable outside tests/"), ("src/test_fb.py", str(b(FB)), ""), ("tests/test_mod.py", "13", ""),
        ("tests/test_new.py", "", "bytes differ from snapshot")]


def test_ex_r7_end_to_end_a_modified_path_missing_from_s1_makes_b_unavailable(mkworld):
    w = r7_world(mkworld, extra_delta=[("tests/test_ghost.py", "modified")], extra_work={"tests/test_ghost.py": NEW})
    ok(w, w.run(KEY))
    assert w.measures(KEY)["test_code_bytes"] == measure(None, "unavailable", "missing from S1: tests/test_ghost.py")


def test_ex_r7_end_to_end_an_undecodable_final_file_makes_b_unavailable(mkworld):
    w = r7_world(mkworld, extra_delta=[("tests/test_bad.py", "created")], extra_work={"tests/test_bad.py": b"x = '\xff'\n"})
    ok(w, w.run(KEY))
    assert w.measures(KEY)["test_code_bytes"] == measure(None, "unavailable", "cannot be decoded: tests/test_bad.py")


# ------------------------------------------------------------------------------------------------ I1, I4
def test_ex_i1_nothing_under_the_kept_root_the_classify_or_the_score_folder_changes(mkworld):
    w = r7_world(mkworld)
    w.att(BAD, status="suspended")
    before = w.kept_state()
    ok(w, w.run(KEY), 0)
    assert w.kept_state() == before
    w2 = mkworld(sub="two")
    w2.att(GOOD, stream=rich_lines(), writes=RICH_WRITES)
    w2.att(BAD, status="suspended")
    before2 = w2.kept_state()
    ok(w2, w2.run(GOOD, BAD), 1)
    assert w2.kept_state() == before2


def test_ex_i4_the_same_inputs_give_byte_identical_outputs_in_two_results_roots(mkworld):
    w = r7_world(mkworld)
    w.att(GOOD, stream=rich_lines(), writes=RICH_WRITES)
    w.att(BAD, status="suspended")
    other = w.tmp / "results2"
    other.mkdir()
    first = w.run(KEY, GOOD, BAD)
    ok(w, first, 1)
    second = w.run(KEY, GOOD, BAD, results=other)
    assert second.code == 1 and second.out == f"{other / ('extract-' + w.short)}\n"
    a, b2 = tree(w.out), tree(other / f"extract-{w.short}")
    assert a and a == b2
    assert KEY + "/extract.json" in a and "refused.csv" in a
