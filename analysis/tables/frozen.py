"""specs/tables.md R1–R8 detail 4: `analysis/matrix.py` from HEAD, checked against FIXED.md."""
from __future__ import annotations

import hashlib
import subprocess
import sys
import types
from pathlib import Path

from tables import Refused

GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    import os
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          env={**os.environ, **GIT_ENV})


def head_file(repo: Path, path: str) -> bytes | None:
    """The bytes of `path` in HEAD's tree, None when HEAD has no such blob."""
    done = git(repo, "cat-file", "blob", f"HEAD:{path}")
    return done.stdout if done.returncode == 0 else None


def load(repo: Path):
    """`analysis/matrix.py` at HEAD of `repo`, its SHA-256 equal to FIXED.md's row (FIXED.md read
    from HEAD), compiled in memory with `__file__` the absolute `<repo>/analysis/matrix.py`, no
    bytecode written. Returns (module, {"matrix_sha256", "margin_sha256"}); raises Refused
    ("FIXED.md") otherwise."""
    from score import fixed_items                   # FIXED.md's rows, as score R17 reads them
    repo = Path(repo).resolve()
    source = head_file(repo, "analysis/matrix.py")
    fixed = head_file(repo, "FIXED.md")
    items = fixed_items(fixed.decode("utf-8", "replace")) if fixed is not None else {}
    if source is None or items.get("analysis/matrix.py") != sha256(source):
        raise Refused("analysis/matrix.py at HEAD has another SHA-256 than FIXED.md's, or FIXED.md has no row for it")
    margin = head_file(repo, "protocol/margin.py")
    if margin is None:
        raise Refused("protocol/margin.py is not in HEAD")
    name = f"matrix_for_tables_{sha256(source)[:12]}"
    module = types.ModuleType(name)
    module.__file__ = str(repo / "analysis" / "matrix.py")
    sys.modules[name] = module                      # its dataclasses look their module up
    before = sys.dont_write_bytecode
    sys.dont_write_bytecode = True                  # matrix's _load_margin imports margin.py
    try:
        exec(compile(source, module.__file__, "exec"), module.__dict__)
    finally:
        sys.dont_write_bytecode = before
    return module, {"matrix_sha256": sha256(source), "margin_sha256": sha256(margin),
                    "files": {"S1/analysis/matrix.py": sha256(source), "S1/FIXED.md": sha256(fixed),
                              "S1/protocol/margin.py": sha256(margin)}}
