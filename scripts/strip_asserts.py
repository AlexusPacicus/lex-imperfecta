#!/usr/bin/env python3
"""Removes the assertions of test files (specs/bank.md, R5): writes the calling suite from
`reference/`, and transforms any test file the same way, for `score.py`.

    python3 scripts/strip_asserts.py --out <folder> <test file>...

Each `assert` statement and each `self.assert…` call becomes the evaluation of its expressions; a
test that expects an exception (`pytest.raises`, `assertRaises`) is dropped; any other check
(`raise AssertionError`, `pytest.fail`, `self.fail`) stays and is reported. Standard library only.
"""
from __future__ import annotations

import argparse
import ast
import os
import shutil
import sys
import tempfile
from pathlib import Path

EXPECTS_AN_EXCEPTION = {"raises", "assertRaises", "assertRaisesRegex"}


class StripError(Exception):
    """A file that cannot be transformed (it does not parse); nothing is written for it."""


def _expects_an_exception(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            func = sub.func
            name = func.attr if isinstance(func, ast.Attribute) else func.id if isinstance(func, ast.Name) else ""
            if name in EXPECTS_AN_EXCEPTION:
                return True
    return False


def _is_test(node: ast.AST) -> bool:
    return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test")


def _drop_tests(body: list[ast.stmt]) -> list[ast.stmt]:
    kept = []
    for node in body:
        if _is_test(node) and _expects_an_exception(node):
            continue
        if isinstance(node, ast.ClassDef):
            node.body = _drop_tests(node.body) or [ast.Pass()]
        kept.append(node)
    return kept


class _Strip(ast.NodeTransformer):
    def visit_Assert(self, node: ast.Assert) -> ast.stmt:
        self.generic_visit(node)
        value = node.test if node.msg is None else ast.Tuple(elts=[node.test, node.msg], ctx=ast.Load())
        return ast.copy_location(ast.Expr(value=value), node)

    def visit_Call(self, node: ast.Call) -> ast.expr:
        self.generic_visit(node)
        func = node.func
        if (isinstance(func, ast.Attribute) and func.attr.startswith("assert")
                and isinstance(func.value, ast.Name) and func.value.id == "self"):
            elts = [*node.args, *(k.value for k in node.keywords)]
            return ast.copy_location(ast.Tuple(elts=elts, ctx=ast.Load()), node)
        return node


def _other_checks(tree: ast.AST, name: str) -> list[str]:
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            if isinstance(exc, ast.Name) and exc.id == "AssertionError":
                found.append((node.lineno, "raise AssertionError"))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "fail":
            owner = node.func.value
            if isinstance(owner, ast.Name) and owner.id in ("pytest", "self"):
                found.append((node.lineno, f"{owner.id}.fail"))
    return [f"{name}:{line}: {what} left as it is" for line, what in sorted(found)]


def strip(source: str, name: str = "<test>") -> tuple[str, list[str]]:
    """The transformed source, and one report per check left as it is (`<name>:<line>: <what>`).

    Raises StripError when the source does not parse."""
    try:
        tree = ast.parse(source, filename=name)
    except SyntaxError as exc:
        raise StripError(f"{name}: does not parse: {exc}") from exc
    tree.body = _drop_tests(tree.body)
    reports = _other_checks(tree, name)
    tree = ast.fix_missing_locations(_Strip().visit(tree))
    return ast.unparse(tree) + "\n", reports


def write_calling(reference: Path, out: Path) -> list[str]:
    """Writes into `out` every `test_*.py` of `reference`, transformed, and copies `data/` unchanged.
    Returns the reports. Writes nothing if a file cannot be transformed (StripError)."""
    reference, out = Path(reference), Path(out)
    written, reports = {}, []
    for path in sorted(reference.glob("test_*.py")):
        source, found = strip(path.read_text(encoding="utf-8"), path.name)
        written[path.name] = source
        reports += found
    out.parent.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix=f".{out.name}-", dir=out.parent))
    try:
        for name, source in written.items():
            (scratch / name).write_text(source, encoding="utf-8")
        if (reference / "data").is_dir():
            shutil.copytree(reference / "data", scratch / "data")
        if out.exists():
            shutil.rmtree(out)
        os.replace(scratch, out)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return reports


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("files", nargs="+", type=Path)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    failed = False
    for path in a.files:
        try:
            source, reports = strip(path.read_text(encoding="utf-8"), path.name)
        except StripError as exc:
            print(f"strip_asserts: {exc}", file=sys.stderr)
            failed = True
            continue
        (a.out / path.name).write_text(source, encoding="utf-8")
        for report in reports:
            print(report)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
