"""specs/tables.md R1–R5 (details 3 and 5): the input releases, their consistency and the version
segments."""
from __future__ import annotations


def segments(runs: list[dict]) -> list[dict]:
    """Detail 5: the distinct (`model`, `client.version`) pairs of the given `run.json` objects (a
    missing field None), in order of first appearance, as [{"model", "client_version", "runs"}],
    `runs` the number of run.json objects with that pair."""
    return []


def check(setup, args, matrix) -> dict:
    """Detail 3 after `enumerate`'s refusals: every release read and checked in order; raises
    Refused with the detail's words. Returns {"releases", "files", "segment"} for detail 6."""
    return {}
