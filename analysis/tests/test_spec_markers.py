"""Regression tests of specs/review_packages.md, `build --pass 1` detail 9 (lines and semantic preservation, R7, D4), for
`scan_markers` in analysis/review_packages.py. Written by the main session from the author's reproduction of 16 December 2026:
`x = 1\\f\\ny = 2 # receipt\\n` was masked as `x = 1\\f\\n# [masked]y = 2 # receipt\\n`, since `str.splitlines` ends a line at
the form feed and `tokenize` does not, so the comment's position pointed at another line and `y = 2` became a comment.
Synthetic sources only; the module comes from the temporary repository of packages_builders."""
from __future__ import annotations

import ast
import io
import itertools
import re
import tokenize
from pathlib import Path

import pytest

import packages_builders as B
from packages_builders import M, template_repo  # noqa: F401  (fixtures)

REPO = B.REPO
SPEC = Path(__import__("os").environ.get("LEX_SPEC") or REPO / "specs" / "review_packages.md")

SPEC_TEXTS = (
    "A file's lines are those ended by LF, as `io.StringIO(text).readlines()` reads them, the reader `tokenize` uses; "
    "flags and evidence references count them from 1.",
    "In a `.py` file only the text of `COMMENT` tokens is masked, at the positions `tokenize` gives on those lines.",
    "The masked file must give the same tokens but the comments (type, string and start; for the line end that follows a "
    "comment, its line only, since the comment's length may change), and, when the original parses, the same syntax tree "
    "(`ast.dump` with attributes).",
    "When it would not, or the file does not tokenize, the file is kept as it was and every marker in it, in a comment or "
    "not, is flagged.",
)

# the characters str.splitlines ends a line at, and tokenize does not
SEPARATORS = {"form feed": "\f", "vertical tab": "\v", "x1c": "\x1c", "x1d": "\x1d", "x1e": "\x1e", "x85": "\x85",
              "u2028": " ", "u2029": " "}


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def code_tokens(text: str) -> list[tuple]:
    """(type, string, start) of every token but the comments; for the line end that follows a comment, (type, string,
    its line), since masking may change the comment's length."""
    out, after_comment = [], False
    for t in tokenize.generate_tokens(io.StringIO(text).readline):
        if t.type == tokenize.COMMENT:
            after_comment = True
            continue
        if after_comment and t.type in (tokenize.NEWLINE, tokenize.NL):
            out.append((t.type, t.string, t.start[0]))
        else:
            out.append((t.type, t.string, t.start))
        after_comment = False
    return out


def tree(text: str) -> str:
    return ast.dump(ast.parse(text), include_attributes=True)


def comments(text: str) -> list[str]:
    return [t.string for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type == tokenize.COMMENT]


def test_markers_data_matches_the_spec():
    spec = norm(SPEC.read_text(encoding="utf-8"))
    for text in SPEC_TEXTS:
        assert norm(text) in spec, text[:90]


def test_markers_the_authors_reproduction_masks_the_comment_and_keeps_the_code(M):
    src = "x = 1\f\ny = 2 # receipt\n"
    got, flags = M.scan_markers("t.py", src, ["receipt"])
    assert got == "x = 1\f\ny = 2 # [masked]\n"
    assert flags == []
    assert tree(got) == tree(src)


@pytest.mark.parametrize("sep", SEPARATORS.values(), ids=SEPARATORS.keys())
def test_markers_a_separator_inside_a_string_keeps_the_tokens_and_the_tree(M, sep):
    src = f"s = 'a{sep}b'\ny = 2  # a receipt here\ndef f():\n    return s  # hook\n"
    got, flags = M.scan_markers("t.py", src, ["receipt", "hook"])
    assert got == src.replace("# a receipt here", "# a [masked] here").replace("# hook", "# [masked]")
    assert flags == []
    assert code_tokens(got) == code_tokens(src) and tree(got) == tree(src)


@pytest.mark.parametrize("sep", SEPARATORS.values(), ids=SEPARATORS.keys())
def test_markers_a_separator_inside_a_triple_quoted_string_keeps_the_tokens_and_the_tree(M, sep):
    src = f"s = '''one{sep}two\nthree'''\nt = 3  # receipt\n"
    got, flags = M.scan_markers("t.py", src, ["receipt"])
    assert got == src.replace("# receipt", "# [masked]")
    assert flags == [] and code_tokens(got) == code_tokens(src) and tree(got) == tree(src)


@pytest.mark.parametrize("sep", SEPARATORS.values(), ids=SEPARATORS.keys())
def test_markers_flags_count_lines_ended_by_lf_in_a_py_file(M, sep):
    src = f"s = 'a{sep}b'\ny = 'receipt'\n"
    got, flags = M.scan_markers("t.py", src, ["receipt"])
    assert got == src
    assert flags == [{"line": 2, "marker": "receipt"}]


@pytest.mark.parametrize("sep", SEPARATORS.values(), ids=SEPARATORS.keys())
def test_markers_flags_count_lines_ended_by_lf_in_a_file_that_is_not_python(M, sep):
    text = f"id,path\na{sep}b,x\nt::test_receipt,y\n"
    got, flags = M.scan_markers("outcomes.csv", text, ["receipt"])
    assert got == text
    assert flags == [{"line": 3, "marker": "receipt"}]


SOURCES = {
    "form feed as indentation": "\fy = 2  # receipt\n",
    "form feed between statements": "x = 1\f\n\fy = 2 # receipt\nz = 3 # hook\n",
    "crlf line ends": "x = 1\r\ny = 2 # receipt\r\n",
    "a marker in a string beside a comment": "x = 'receipt'  # receipt\n",
    "a hash inside a string": "x = '# receipt'\ny = 1  # receipt\n",
    "continuation lines": "x = (1 +  # receipt\n     2)  # hook\n",
    "a comment alone on a line": "# receipt and hook\nx = 1\n",
    "a decorator and a test name": "@pytest.mark.x  # receipt\ndef test_hook():\n    assert 1  # boundary\n",
    "tabs": "if True:\n\tx = 1\t# receipt\n",
    "a docstring holding a marker": 'def f():\n    """receipt"""  # receipt\n    return 1\n',
    "no final newline": "x = 1  # receipt",
    "two comments with separators": "a = 'p\x85q'  # receipt\nb = 'r s'  # hook\n",
}


@pytest.mark.parametrize("src", SOURCES.values(), ids=SOURCES.keys())
def test_markers_masking_keeps_every_token_but_the_comments_and_the_syntax_tree(M, src):
    got, flags = M.scan_markers("t.py", src, ["receipt", "hook", "boundary"])
    assert code_tokens(got) == code_tokens(src)
    assert tree(got) == tree(src)
    assert not any(re.search("receipt|hook|boundary", c, re.IGNORECASE) for c in comments(got))
    lines = io.StringIO(got).readlines()
    for f in flags:
        assert re.search(f["marker"], lines[f["line"] - 1], re.IGNORECASE), (f, lines)


def test_markers_a_file_whose_masking_cannot_be_shown_to_keep_the_tree_is_kept_as_it_was(M, monkeypatch):
    """The syntax trees are made to differ (each `ast.dump` gives a new value): the file stays as it was and every marker,
    in a comment or not, is flagged."""
    counter = itertools.count()
    monkeypatch.setattr(ast, "dump", lambda *a, **k: f"tree {next(counter)}")
    src = "x = 'hook'\ny = 2  # receipt\n"
    got, flags = M.scan_markers("t.py", src, ["receipt", "hook"])
    assert got == src
    assert sorted((f["line"], f["marker"]) for f in flags) == [(1, "hook"), (2, "receipt")]


def test_markers_a_file_that_does_not_tokenize_is_kept_and_every_marker_flagged(M):
    src = "x = '''never closed  # receipt\ny = 1  # hook\n"
    got, flags = M.scan_markers("t.py", src, ["receipt", "hook"])
    assert got == src
    assert sorted((f["line"], f["marker"]) for f in flags) == [(1, "receipt"), (2, "hook")]
