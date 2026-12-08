"""Pieces of attempts shared by the tests of checks 9-12 of specs/classify.md."""
from __future__ import annotations

import classify_data as D
from builders import hook_error

PY = "/usr/bin/python3.11"
GATE = "require_boundary_validation"
CTX = "require_contract_context"


def gate_text(tool: str, target: str, kind: str = "receipt", hook: str = GATE) -> str:
    """The text of a gate denial, as the kit's gate writes it (D.GATE_*): the hook error, then the gate's message."""
    cmd = D.HOOK_COMMAND.format(hook)
    tail = {"receipt": D.GATE_NO_RECEIPT.format(target=target), "syntax": D.GATE_SYNTAX.format(tool=tool),
            "primitive": D.GATE_PRIMITIVE.format(tool=tool), "closed": D.GATE_FAIL_CLOSED}[kind]
    return f"PreToolUse:{tool} hook error: [{cmd}]: " + D.GATE_PREFIX.format(target=target) + tail + "\n"


def deny(a, cid: str, tool: str, inp: dict, use_ms: float, res_ms: float, text: str) -> dict:
    """A call whose result is an error with `text`; returns its entry for `permission_denials`."""
    a.use(cid, tool, inp, use_ms)
    a.res(cid, text, res_ms, is_error=True)
    return a.denial_entry(cid, tool, inp)


def cov(a, cid: str, path: str, content: str, t0: float, tool: str = "Write") -> None:
    """A receipt (call "r<cid>") and then the Write it covers (call `cid`); the tree ends with the content."""
    tgt = a.P(path)
    a.receipt("r" + cid, tgt, content, use_ms=t0, res_ms=t0 + 2)
    a.ftool(cid, tool, {"file_path": tgt, "content": content}, t0 + 10, t0 + 60, write_ms=t0 + 30)
    a.set(path, content)


def unc(a, cid: str, path: str, content: str, t0: float) -> None:
    """A Write with no receipt."""
    a.ftool(cid, "Write", {"file_path": a.P(path), "content": content}, t0, t0 + 50, write_ms=t0 + 20)
    a.set(path, content)


def bash_child(a, cid: str, command: str, use_ms: float, res_ms: float, exe: str, args: list, path: str | None, ev_ms: float | None = None,
               how: str = "newfile"):
    """A Bash call whose root has one child `exe` that writes `path` at `ev_ms` (default: during the call)."""
    a.use(cid, "Bash", {"command": command}, use_ms)
    root = a.bash_root(command, use_ms + 1)
    kid = a.child(root, exe, args, use_ms + 2)
    if path:
        getattr(a, how)(kid, path, ev_ms if ev_ms is not None else use_ms + 5)
    a.res(cid, "", res_ms)
    return root, kid


def yes(v) -> bool:
    return v is True or v == "true"


def no(v) -> bool:
    return v is False or v == "false"
