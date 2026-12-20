"""The package of specs/tables.md (section 2): one module per source it reads."""


class Refused(Exception):
    """A refusal of R1–R8 detail 3: `entry.main` prints `tables: refused: <reason>` and exits 2;
    nothing is written."""
