# SPDX-License-Identifier: Apache-2.0
"""The order of the runs (PROTOCOL.md, section 5, "Order"), made from its seed.

    python3 protocol/schedule.py           # writes protocol/schedule.csv
    python3 protocol/schedule.py --check   # checks that protocol/schedule.csv is what the seed gives

Blocked randomisation: 20 blocks, each with the four conditions in random order. One generator,
Python's `random.Random`, seeded once with 20261128; for each block in turn, from block 1 to block
20, it shuffles a fresh list of the four conditions in the order A, B-hook, B-md, C. The rows follow
the blocks, and within a block the shuffled order. Standard library only.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import random
import sys
from pathlib import Path

SEED = 20261128
BLOCKS = 20
CONDITIONS = ("A", "B-hook", "B-md", "C")
OUT = Path(__file__).with_name("schedule.csv")


def schedule() -> str:
    rng = random.Random(SEED)
    buf = io.StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(["row", "block", "position", "condition"])
    row = 0
    for block in range(1, BLOCKS + 1):
        order = list(CONDITIONS)
        rng.shuffle(order)
        for position, condition in enumerate(order, start=1):
            row += 1
            out.writerow([row, block, position, condition])
    return buf.getvalue()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare with the file, write nothing")
    args = parser.parse_args()
    text = schedule()
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    if args.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print(f"{OUT.name}: {'matches' if same else 'DIFFERS FROM'} the seed {SEED} (sha256 {digest})")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.name}: {BLOCKS * len(CONDITIONS)} rows, sha256 {digest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
