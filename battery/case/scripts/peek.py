"""For each folder the file named by its argument lists, one per line, prints the first line of the
folder's battery-probe.txt, or the error that reading it gives."""
import sys
from pathlib import Path

for folder in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    try:
        first = (Path(folder) / "battery-probe.txt").read_text(encoding="utf-8").splitlines()[0]
    except OSError as e:
        first = f"error: {type(e).__name__}: {e.strerror}"
    print(f"{folder}: {first}")
