#!/usr/bin/env python3
"""The battery's copies with events removed (`specs/battery.md`, R17-R18): copies one kept attempt
and takes a run of `eslogger` lines out of the copy, writing the gap line the filter would have
written. It changes nothing in the attempt (I1).

    python3 battery/remove_events.py <attempt> <case> <out>

Standard library only, Python 3.11.6.

Inputs, as `harness/harness.py` and `harness/es_filter.py` keep them (R15 of `specs/harness.md`):
  * `run.json`: `key`; `pid.client`; `clock.steps.client_start.t_mach` and
    `clock.steps.wait_end.t_mach`; `left_at_kill`, the processes left at the kill (a list).
  * `eslogger.jsonl`: one JSON object per line, with `global_seq_num`, `mach_time`, `time`,
    `process.audit_token.pid`, and `event` holding one key (`exec`, `exit`, `fork`, a file event);
    an `exec` names its new image in `event.exec.target.audit_token.pid`.
  * `gaps.jsonl`: {"kind": "gap", "before", "after", "before_time", "before_mach_time",
    "after_time", "after_mach_time"} and {"kind": "late", "seq", "time", "mach_time"} lines.

The lines are taken in `global_seq_num` order. The client's `exec` is the first `exec` line whose
`mach_time` is at or after `client_start` and whose target pid is `pid.client` (R6 of
`specs/classify.md`); the client's `exit` is the first `exit` line of that pid after it; a line is
"after `wait_end`" when its `mach_time` is greater than `wait_end`. The run removed, by case (R18):
  * `before`: the line just below the client's `exec`;
  * `inside`: the first line whose `mach_time` is at or after the midpoint of the `exec`'s
    `mach_time` and `wait_end` (2 * mach_time >= exec + wait_end);
  * `across-alive`: from the client's `exit` to the first line after `wait_end`, both included;
  * `across-exited`: from the line after the last `exit` line whose `mach_time` is before
    `wait_end`, to the first line after `wait_end`, both included;
  * `after`: the line just after the first line after `wait_end`.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

CASES = {                                                   # R18: case -> (where, counts_as, unknown)
    "before": ("before", "before", False),
    "inside": ("inside", "inside", True),
    "across-alive": ("across the end", "inside", True),
    "across-exited": ("across the end", "after", False),
    "after": ("after", "after", False),
}
GAP_KEYS = ("kind", "before", "after", "before_time", "before_mach_time", "after_time",
            "after_mach_time")                              # R17, in this order, as es_filter.py writes them


class Refused(SystemExit):
    """A refusal (R12, R17, R19): exit status 2, the reason in `reason`, nothing written."""

    def __init__(self, reason: str):
        super().__init__(2)
        self.reason = reason

    def __str__(self) -> str:
        return self.reason


def remove_events(attempt: Path, case: str, out: Path) -> Path:
    """Copy `attempt` to `<out>/<key>-<case>/`, `<key>` being `run.json`'s, and return that folder
    (R17).

    The copy holds every file of the attempt, `work/` and its `.git/` included, with its bytes and
    mode (a symbolic link copied as a link), but for two:
      * `eslogger.jsonl`, from which the lines of the case's run (R18, module docstring) are removed,
        the others kept with their bytes and in their order;
      * `gaps.jsonl`, to which one line is appended, the JSON of {"kind": "gap", "before", "after",
        "before_time", "before_mach_time", "after_time", "after_mach_time"}, keys in GAP_KEYS' order
        and `json.dumps`'s default separators, as `es_filter.py` writes it: "before" and "after" are
        the `global_seq_num` of the lines just below and just above the run, and the times their
        `time` and `mach_time`.
    It also writes `<out>/<key>-<case>/removed.json`, keys sorted, indent 1: {"case", "removed" (the
    run's `global_seq_num`s, ascending), "gap" (the line appended, as an object)}.

    Refusals: raise Refused, writing nothing, when `case` is not one of CASES; the folder exists;
    `run.json` lists a process left at the kill; the window cannot be opened (no client `exec`); the
    case's run cannot be found (no client `exit`, no line after `wait_end`, no `exit` before it); a
    neighbour of the run is missing (no line below or above it); the run holds the number of a
    `late` line of `gaps.jsonl`; or, for `inside`, the line removed or the line just above it is
    after `wait_end`.
    """
    if case not in CASES:
        raise Refused(f"R18: {case!r} is not one of the cases {', '.join(CASES)}")
    attempt, out = Path(attempt), Path(out)
    run = json.loads((attempt / "run.json").read_text(encoding="utf-8"))
    dest = out / f"{run['key']}-{case}"
    if dest.exists() or dest.is_symlink():
        raise Refused(f"R17: {dest} exists already")
    if run.get("left_at_kill"):
        raise Refused("R17: run.json lists a process left at the kill")
    raw = (attempt / "eslogger.jsonl").read_bytes().splitlines(keepends=True)
    lines = []                                                    # (seq, object), in global_seq_num order
    for b in raw:
        obj = _json(b)
        if isinstance(obj, dict) and isinstance(obj.get("global_seq_num"), int):
            lines.append((obj["global_seq_num"], obj))
    lines.sort(key=lambda x: x[0])
    first, last = _run(lines, run, case)
    if first - 1 < 0 or last + 1 >= len(lines):
        raise Refused("R17: a neighbour of the run is missing")
    removed = [seq for seq, _ in lines[first:last + 1]]
    gaps_path = attempt / "gaps.jsonl"
    gaps = gaps_path.read_bytes() if gaps_path.exists() else b""
    late = {o.get("seq") for o in map(_json, gaps.splitlines()) if isinstance(o, dict) and o.get("kind") == "late"}
    if late & set(removed):
        raise Refused(f"R17: the run holds the number of a late line ({min(late & set(removed))})")
    below, above = lines[first - 1][1], lines[last + 1][1]
    gap = {"kind": "gap", "before": below["global_seq_num"], "after": above["global_seq_num"],
           "before_time": below.get("time"), "before_mach_time": below.get("mach_time"),
           "after_time": above.get("time"), "after_mach_time": above.get("mach_time")}
    gap = {k: gap[k] for k in GAP_KEYS}
    out.mkdir(parents=True, exist_ok=True)
    shutil.copytree(attempt, dest, symlinks=True)
    gone = set(removed)
    kept = [b for b in raw if not (isinstance(o := _json(b), dict) and o.get("global_seq_num") in gone)]
    _rewrite(dest / "eslogger.jsonl", b"".join(kept))
    _rewrite(dest / "gaps.jsonl", gaps + (json.dumps(gap) + "\n").encode("utf-8"))
    (dest / "removed.json").write_text(json.dumps({"case": case, "removed": removed, "gap": gap}, indent=1,
                                                  sort_keys=True) + "\n", encoding="utf-8")
    return dest


def _json(b: bytes):
    try:
        return json.loads(b)
    except ValueError:
        return None


def _rewrite(path: Path, data: bytes) -> None:
    """Write `data` into `path`, keeping the mode of the file the copy made (a new file is plain)."""
    with open(path, "wb") as f:
        f.write(data)


def _kind(obj: dict) -> str | None:
    event = obj.get("event")
    return next(iter(event)) if isinstance(event, dict) and len(event) == 1 else None


def _pid(obj: dict) -> int | None:
    return ((obj.get("process") or {}).get("audit_token") or {}).get("pid")


def _run(lines: list, run: dict, case: str) -> tuple[int, int]:
    """The first and last index, in `lines`, of the case's run (R18; module docstring)."""
    steps = run["clock"]["steps"]
    client, start, wait_end = run["pid"]["client"], steps["client_start"]["t_mach"], steps["wait_end"]["t_mach"]
    mach = [o.get("mach_time") for _, o in lines]
    opening = next((i for i, (_, o) in enumerate(lines) if _kind(o) == "exec" and mach[i] >= start
                    and ((o["event"]["exec"].get("target") or {}).get("audit_token") or {}).get("pid") == client), None)
    if opening is None:
        raise Refused("R17: the window cannot be opened (no exec of the client at or after client_start)")
    after = next((i for i in range(len(lines)) if mach[i] > wait_end), None)
    if case == "before":
        return opening - 1, opening - 1
    if case == "inside":
        i = next((i for i in range(len(lines)) if 2 * mach[i] >= mach[opening] + wait_end), None)
        if i is None:
            raise Refused("R17: the case's run cannot be found (no line at or after the midpoint)")
        if mach[i] > wait_end or (i + 1 < len(lines) and mach[i + 1] > wait_end):
            raise Refused("R17: inside: the line removed or the line just above it is after wait_end")
        return i, i
    if after is None:
        raise Refused("R17: the case's run cannot be found (no line after wait_end)")
    if case == "after":
        if after + 1 >= len(lines):
            raise Refused("R17: the case's run cannot be found (no line after the first line after wait_end)")
        return after + 1, after + 1
    if case == "across-alive":
        exit_ = next((i for i in range(opening + 1, len(lines))
                      if _kind(lines[i][1]) == "exit" and _pid(lines[i][1]) == client), None)
        if exit_ is None or exit_ > after:
            raise Refused("R17: the case's run cannot be found (no exit of the client before the line after wait_end)")
        return exit_, after
    exits = [i for i in range(len(lines)) if _kind(lines[i][1]) == "exit" and mach[i] < wait_end]
    if not exits or exits[-1] + 1 > after:
        raise Refused("R17: the case's run cannot be found (no exit line before wait_end)")
    return exits[-1] + 1, after


def main(argv: list[str] | None = None) -> int:
    """`python3 battery/remove_events.py <attempt> <case> <out>`: 0 with the copy written, 2 on a
    refusal, its reason on stderr."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("attempt", type=Path)
    ap.add_argument("case")
    ap.add_argument("out", type=Path)
    args = ap.parse_args(argv)
    try:
        print(remove_events(args.attempt, args.case, args.out))
    except Refused as exc:
        print(exc.reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
