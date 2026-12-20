"""The companion tables and figures of lex-imperfecta (specs/tables.md): the launcher of
`analysis/tables/entry.py` (R1–R8 detail 1, since `import tables` resolves to the package).

    python3 analysis/tables.py enumerate [--results <root>]
    python3 analysis/tables.py instrument|results|sensitivity --classify <folder> --score <folder>
        --extract <folder> --measures <folder> --matrix <folder> --keys <key root>
        --review <review root> --runs <kept root> [--results <root>]
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from tables.entry import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
