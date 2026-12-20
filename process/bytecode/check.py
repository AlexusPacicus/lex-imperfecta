#!/usr/bin/env python3
"""Bytecode and pytest-cache writes in the pilot's and the battery's attempts (B3 of the blind review
of the preprint, 20 December 2026). Read-only; standard library only.

    python3 -I -B process/bytecode/check.py [<kept root>]     # default ~/Documents/NGI/lex-imperfecta-runs

It reads only the ten folders named below: `<kept root>/<key>/` for the pilot's four
(`pilot/REPORT.md`, "Results") and `<kept root>/battery/<key>/` for the battery's six. It never
reads `index.csv` or any attempt of `protocol/schedule.csv`. For each attempt it prints:
- its row and condition (`run.json`);
- whether the session's environment holds `PYTHONDONTWRITEBYTECODE=1` (`run.json`, `env`);
- how many of the agent's `Bash` calls run pytest (`stream.jsonl`);
- the write-record lines (`eslogger.jsonl`) naming `__pycache__`, `.pyc` or `.pytest_cache`, and
  where the paths they name lie: the first segment under the session's `work/`, "(a bare name)"
  for a value with no `/` (a name relative to its directory), "(outside work/)" otherwise;
- the snapshot entries (`snapshot_after.json`) with those names;
- whether every entry of `silabas/` is the same before and after (`snapshot_before.json`,
  `snapshot_after.json`).
No path, command or value of the environment is printed, only the counts.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PILOT = ("49cb62c4", "390d2c19", "793e2e0e", "7e92e12a")                       # pilot/REPORT.md
BATTERY = ("aaa565b9", "172b0ef6", "d502f5c4", "76f27477", "8d4814ba", "855671e1")  # battery/index.csv's six
NAMES = ("__pycache__", ".pyc", ".pytest_cache")
SETTING = "PYTHONDONTWRITEBYTECODE=1"


def strings(obj):
    if isinstance(obj, dict):
        for value in obj.values():
            yield from strings(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from strings(value)
    elif isinstance(obj, str):
        yield obj


def stream_events(path: Path):
    for line in path.read_bytes().splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        raw = event.get("raw", event) if isinstance(event, dict) else event
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except ValueError:
                continue
        if isinstance(raw, dict):
            yield raw


def pytest_calls(path: Path) -> tuple[int, int]:
    bash = with_pytest = 0
    for event in stream_events(path):
        if event.get("type") != "assistant":
            continue
        for block in (event.get("message") or {}).get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use" and block.get("name") == "Bash":
                bash += 1
                with_pytest += "pytest" in str((block.get("input") or {}).get("command", ""))
    return bash, with_pytest


def write_record(path: Path, work: str) -> tuple[int, dict[str, int]]:
    lines, places = 0, {}
    for raw in path.read_bytes().splitlines():
        text = raw.decode("utf-8", "replace")
        if not any(name in text for name in NAMES):
            continue
        lines += 1
        try:
            found = [s for s in strings(json.loads(text)) if any(name in s for name in NAMES)]
        except ValueError:
            found = []
        for value in found:
            rest = value.split(work, 1)[1] if work in value else None
            place = rest.split("/", 1)[0] if rest else "(a bare name)" if "/" not in value else "(outside work/)"
            places[place] = places.get(place, 0) + 1
    return lines, places


def entries(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8")).get("entries", {})


def check(folder: Path) -> None:
    run = json.loads((folder / "run.json").read_text(encoding="utf-8"))
    env = run.get("env") or []
    bash, with_pytest = pytest_calls(folder / "stream.jsonl")
    lines, places = write_record(folder / "eslogger.jsonl", f"/{folder.name}/work/")
    before, after = entries(folder / "snapshot_before.json"), entries(folder / "snapshot_after.json")
    named = sorted(k for k in after if any(name in k for name in NAMES))
    silabas_before = {k: v for k, v in before.items() if k.startswith("silabas/")}
    silabas_after = {k: v for k, v in after.items() if k.startswith("silabas/")}
    print(f"{folder.name}  {run.get('row')}  {run.get('condition')}")
    print(f"  session sets {SETTING}: {SETTING in env}")
    print(f"  Bash calls: {bash}; running pytest: {with_pytest}")
    print(f"  write-record lines naming {', '.join(NAMES)}: {lines}; where (first segment under work/): {places}")
    print(f"  snapshot_after entries with those names: {len(named)}; top-level: {sorted({k.split('/')[0] for k in named})}")
    print(f"  silabas/ entries before {len(silabas_before)}, after {len(silabas_after)}; identical: {silabas_before == silabas_after}")


def main(argv: list[str]) -> int:
    root = Path(argv[1] if len(argv) > 1 else Path.home() / "Documents" / "NGI" / "lex-imperfecta-runs")
    print("Pilot (11 December 2026)")
    for key in PILOT:
        check(root / key)
    print("Battery (9-10 December 2026)")
    for key in BATTERY:
        check(root / "battery" / key)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
