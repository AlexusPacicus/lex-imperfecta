#!/usr/bin/env python3
"""The battery's copies with events removed (`specs/battery.md`, R17-R18): copies one kept attempt
and takes a run of `eslogger` lines out of the copy, writing the gap line the filter would have
written. It changes nothing in the attempt (I1).

    python3 battery/remove_events.py <attempt> <case> <out>

INTERFACE SKELETON. `remove_events` below has its contract in its docstring and does nothing: it
writes nothing and returns the folder it would write. Standard library only, Python 3.11.6.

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
    neighbour of the run is missing (no line below or above it); or the run holds the number of a
    `late` line of `gaps.jsonl`.
    """
    return Path(out) / f"-{case}"


def main(argv: list[str] | None = None) -> int:
    """`python3 battery/remove_events.py <attempt> <case> <out>`: 0 with the copy written, 2 on a
    refusal, its reason on stderr."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("attempt", type=Path)
    ap.add_argument("case")
    ap.add_argument("out", type=Path)
    ap.parse_args(argv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
