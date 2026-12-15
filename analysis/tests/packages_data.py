"""The values of specs/review_packages.md (R1-R3, I1, I3; verification check 1 and the parts of check 7 that concern
`draw`) that the tests of test_spec_packages.py check, written as data. test_packages_data_matches_the_spec checks that the
texts below are the record's (from `LEX_SPEC` when set) and that the names the skeleton fixes are the ones copied here.
Nothing here is computed by the module under test."""
from __future__ import annotations

GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}

SEED = 20261206                                           # R3, §10
CONDITIONS = ("A", "B-hook", "B-md", "C")                 # R3: the draw's order
ROWS_PER_CONDITION = 20                                   # R3
SCHEDULE = "protocol/schedule.csv"
DRAW = "draw.json"
COMMITTED = ("analysis/", SCHEDULE)                       # R2
SCHEDULE_COLUMNS = ("row", "block", "position", "condition")
DRAW_FIELDS = ("commit", "permutations", "python", "schedule_sha256", "seed")   # R3, keys sorted

# the default roots of R1, relative to the home folder (the tests move the home folder to a temporary one)
KEY_ROOT_DEFAULT = ("Documents", "NGI", "lex-imperfecta-review-key")
REVIEW_ROOT_DEFAULT = ("Documents", "NGI", "lex-imperfecta-human-review")
KEPT_ROOT_DEFAULT = ("Documents", "NGI", "lex-imperfecta-runs")
RESULTS_ROOT_DEFAULT = ("Documents", "NGI", "lex-imperfecta-results")

# texts of the record, copied whole (whitespace is normalised before the comparison)
SPEC_TEXTS = (
    # R1
    "Both outside the repository, the kept root and the results root, and neither inside the other; "
    "checked by real path at every command.",
    "(default `~/Documents/NGI/lex-imperfecta-review-key/`)",
    "(default `~/Documents/NGI/lex-imperfecta-human-review/`)",
    # R2
    "each refusing (exit 2, nothing written) on an uncommitted change under `analysis/` or "
    "`protocol/schedule.csv`, a root of R1 out of place, or an output that exists:",
    "`draw`: R3. Reads only `protocol/schedule.csv`.",
    "Output to the terminal is limited to counts, hashes and refusals: no row, block, condition, opaque id mapping, "
    "path mapping, seed or automatic value is printed.",
    # R3
    "`random.Random(20261206)`, private to the command; for A, B-hook, B-md and C in that order, the condition's 20 "
    "row ids of `protocol/schedule.csv` (as integers) sorted ascending, and `rng.sample(ids, len(ids))` once per "
    "condition, never reseeded.",
    "Written to `<key root>/draw.json`: `{\"seed\": 20261206, \"schedule_sha256\", \"commit\", \"python\", "
    "\"permutations\": {condition: [row, ...]}}`, UTF-8, keys sorted, two-space indent, final newline.",
    "The command prints only the SHA-256 of `draw.json`",
    "A schedule whose conditions are not exactly the four, each with 20 distinct rows, is refused.",
    # I1, I3
    "Nothing in the kept root, the classify, score or results folders, or the repository changes.",
    "The same schedule gives the same `draw.json`;",
    # section 8, check 1
    "the draw reproduces and equals the permutations computed independently in the test; it reads nothing but the "
    "schedule; a schedule with a missing or extra condition, or 19 rows, is refused; the terminal shows only the hash.",
)
