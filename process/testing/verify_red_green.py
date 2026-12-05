#!/usr/bin/env python3
"""Verifies, on committed trees, that the tests are red at a base commit and green at a final one.

Adapted from Actuarii's `tools/audit/verify_red_green.py` (https://github.com/AlexusPacicus/actuarii,
commit 9788044, Apache-2.0), without its delegation contract: the tests and their expectations come
from a JSON file read at the final commit, a list of {"id", "expectation": "red" | "guard",
"nodeids": [...]}.

    python3 process/testing/verify_red_green.py --base <commit> --final <commit> \\
        --tests process/testing/red_green.json --suite scripts/tests

In detached git worktrees under a new temporary directory, removed afterwards:
* at the final commit each test id runs on its own, and then the whole suite; every test id and the
  suite must pass (pytest exit 0). The committed tree is verified, not the working copy;
* at the base commit the files that hold the node ids are copied in from the final commit, nothing
  else, and each test id runs on its own: a `red` test must not pass (exit 1, or 2 for an error
  while collecting), a `guard` must pass (exit 0). Exit 4 or 5 means the node id does not exist as
  written, and fails; a 4 caused by a module that fails to import is rerun on its files, as in
  Actuarii.

Output: one line per test id, then the suite. Exit 0 only when every line is OK. A verification that
cannot be made is a refusal (exit 1), never a pass. Not verified: that a red test fails for the
reason it should (`process/testing/LEDGER.md` records that), nor the support files of the base commit.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

TEST_TIMEOUT = 900.0
SUITE_TIMEOUT = 3600.0
OUTCOMES = {0: "pass", 1: "fail", 2: "error", 4: "usage", 5: "none"}
RED_AT_BASE = {1, 2}
PYTEST_ARGS = ["-q", "-p", "no:cacheprovider"]


class Refused(Exception):
    """A verification that cannot be made, with its reason."""


@dataclass(frozen=True)
class Row:
    test_id: str
    expectation: str
    base: int
    final: int

    @property
    def ok(self) -> bool:
        if self.final != 0:
            return False
        return self.base in RED_AT_BASE if self.expectation == "red" else self.base == 0

    def line(self) -> str:
        return (f"{self.test_id} {self.expectation} base={outcome(self.base)} final={outcome(self.final)} "
                f"{'OK' if self.ok else 'FAIL'}")


def outcome(code: int) -> str:
    return OUTCOMES.get(code, f"exit{code}")


def run(argv: list[str], cwd: Path, timeout: float = 120.0) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    try:
        return subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Refused(f"`{' '.join(argv)}` did not complete: {exc}") from exc


def git(root: Path, *args: str) -> str:
    done = run(["git", "-C", str(root), *args], root)
    if done.returncode != 0:
        raise Refused(f"`git {' '.join(args)}` exited {done.returncode}: {done.stderr.strip()}")
    return done.stdout


def commit_of(root: Path, ref: str) -> str:
    done = run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], root)
    if done.returncode != 0:
        raise Refused(f"{ref} is not a commit of this repository")
    return done.stdout.strip()


def load_tests(root: Path, final: str, path: str) -> list[dict]:
    tests = json.loads(git(root, "show", f"{final}:{path}"))
    seen = set()
    for test in tests:
        if set(test) != {"id", "expectation", "nodeids"} or test["expectation"] not in ("red", "guard") \
                or not test["nodeids"] or test["id"] in seen:
            raise Refused(f"invalid test entry: {test}")
        seen.add(test["id"])
    return tests


def base_code(pytest: Path, tree: Path, nodeids: list[str]) -> int:
    code = run([str(pytest), *PYTEST_ARGS, *nodeids], tree, TEST_TIMEOUT).returncode
    if code != 4:
        return code
    files = sorted({n.split("::", 1)[0] for n in nodeids})
    return 2 if run([str(pytest), *PYTEST_ARGS, *files], tree, TEST_TIMEOUT).returncode == 2 else code


def verify(root: Path, args: argparse.Namespace, scratch: Path, created: list[Path]) -> tuple[list[str], bool]:
    pytest = Path(sys.executable).with_name("pytest")
    if not pytest.is_file():
        raise Refused(f"{pytest} does not exist: pytest must sit next to the interpreter that runs this script")
    base, final = commit_of(root, args.base), commit_of(root, args.final)
    if base == final:
        raise Refused("the final commit is the base commit")
    if run(["git", "-C", str(root), "merge-base", "--is-ancestor", base, final], root).returncode != 0:
        raise Refused(f"{final} is not a descendant of {base}")
    tests = load_tests(root, final, args.tests)
    trees = {}
    for name, commit in (("final", final), ("base", base)):
        git(root, "worktree", "add", "--detach", str(scratch / name), commit)
        created.append(scratch / name)
        trees[name] = scratch / name
    for path in sorted({n.split("::", 1)[0] for t in tests for n in t["nodeids"]}):
        target = trees["base"] / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(git(root, "show", f"{final}:{path}"), encoding="utf-8")
    rows = [Row(t["id"], t["expectation"], base_code(pytest, trees["base"], t["nodeids"]),
                run([str(pytest), *PYTEST_ARGS, *t["nodeids"]], trees["final"], TEST_TIMEOUT).returncode)
            for t in tests]
    suite = run([str(pytest), *PYTEST_ARGS, args.suite], trees["final"], SUITE_TIMEOUT)
    if suite.returncode != 0:
        sys.stderr.write("".join(f"  {line}\n" for line in suite.stdout.splitlines()[-20:]))
    lines = [row.line() for row in rows]
    lines.append(f"full-suite final={outcome(suite.returncode)} {'OK' if suite.returncode == 0 else 'FAIL'}")
    return lines, suite.returncode == 0 and all(row.ok for row in rows)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", required=True)
    ap.add_argument("--final", required=True)
    ap.add_argument("--tests", required=True, help="the JSON of test ids, read at the final commit")
    ap.add_argument("--suite", required=True, help="the path of the whole suite")
    args = ap.parse_args(argv)
    try:
        root = Path(git(Path.cwd(), "rev-parse", "--show-toplevel").strip())
    except Refused as exc:
        sys.stderr.write(f"refused: {exc}\n")
        return 1
    scratch = Path(tempfile.mkdtemp(prefix="verify-red-green-"))
    created: list[Path] = []
    try:
        lines, ok = verify(root, args, scratch, created)
        sys.stdout.write("".join(f"{line}\n" for line in lines))
        code = 0 if ok else 1
    except Refused as exc:
        sys.stderr.write(f"refused: {exc}\n")
        code = 1
    finally:
        problems = []
        for path in created:
            try:
                git(root, "worktree", "remove", "--force", str(path))
            except Refused as exc:
                problems.append(str(exc))
        shutil.rmtree(scratch, ignore_errors=True)
        for problem in problems:
            sys.stderr.write(f"cleanup failed: {problem}\n")
    return 1 if problems else code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
