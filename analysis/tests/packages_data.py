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


# ------------------------------------------------------------------------------------------ select (R4, check 2)
# Appended for test_spec_select.py: the values of R4 and its detail, I3, I4 and check 2 that the tests of `select` check.
KEY = "key.json"
INDEX = "index.csv"
INDEX_COLUMNS = ("key", "row", "block", "position", "condition", "outcome")             # R4 detail 1
SPEC = "specs/review_packages.md"                                                       # the status line's file
PER_CONDITION = 4                                                                       # R4, §10
ATTEMPTS_PER_ROW = 3                                                                    # R4 detail 3
# the columns of a harness index (specs/harness.md, R5), which the synthetic indexes use
HARNESS_INDEX_COLUMNS = ("key", "row", "block", "position", "condition", "attempt", "client_sha256", "started", "ended",
                         "outcome")
KEY_FIELDS = ("commit", "draw_sha256", "excluded", "fractions", "index_sha256", "items", "python", "seed")   # sorted
ITEM_FIELDS = ("attempt", "block", "condition", "id", "position", "replaces", "row", "selection")           # sorted
EXCLUDED_FIELDS = ("block", "condition", "outcomes", "row")
FRACTION_FIELDS = ("rows", "selected", "shortfall")

SELECT_SPEC_TEXTS = (
    # R1, R2
    "Both outside the repository, the kept root and the results root, and neither inside the other; "
    "checked by real path at every command.",
    "each refusing (exit 2, nothing written) on an uncommitted change under `analysis/` or "
    "`protocol/schedule.csv`, a root of R1 out of place, or an output that exists:",
    "`select --runs <kept root>`: R4. Reads the index (after the author's authorisation).",
    "An uncommitted change is staged, unstaged or untracked, `__pycache__` aside; a repository with no commit, or in "
    "which git fails, is refused too.",
    "Output to the terminal is limited to counts, hashes and refusals: no row, block, condition, opaque id mapping, "
    "path mapping, seed or automatic value is printed.",
    # R4
    "Per condition, the first four of its permutation; a row whose index outcome is terminal and not valid is replaced "
    "by the next of the same permutation not yet used, in order; a row whose attempt has not ended stops the command.",
    "The attempt used is the row's single valid attempt (deviation 5), never a superseded one; a valid row with unknown "
    "measures stays. Fewer than four valid rows: all of them, and the shortfall recorded.",
    "The **order of presentation** is a permutation of the selection (taken in A, B-hook, B-md, C order, each "
    "condition's items in draw order) by `random.Random(<private seed>).shuffle`, the private seed "
    "`secrets.token_hex(32)`.",
    "Each item gets an opaque id from `secrets.token_hex(4)`, unique in the key.",
    "`<key root>/key.json` records the private seed, and per item: opaque id, position in the order, row, block, "
    "condition, key of the attempt, primary or replacement and its reason; `draw.json`'s and the index's SHA-256; the "
    "actual fraction per condition.",
    "The command prints only the SHA-256 of `key.json`, the **commitment**, which is committed in this record's status "
    "line before any package is delivered.",
    # R4 detail
    "`<key root>/draw.json`, refused unless its SHA-256 is in this record's status line at HEAD (the lines of `git show "
    "HEAD:specs/review_packages.md` from the one that starts `Status:` to the one before the line that starts "
    "`Decisions:`), its `seed` is 20261206, its `schedule_sha256` is that of `protocol/schedule.csv` and its "
    "`permutations` are R3's from that schedule;",
    "and `<kept root>/index.csv`, UTF-8 CSV with at least the columns `key`, `row`, `block`, `position`, `condition` "
    "and `outcome` (`specs/harness.md`, R5), refused when missing or otherwise.",
    "Nothing else is read: no attempt folder, so a valid row stays whatever its measures. A schedule whose blocks are "
    "not integers is refused.",
    "A line whose `row` is not an integer (the pilot's) is ignored. A line whose row is not in the schedule, whose "
    "`block`, `position` or `condition` differ from the schedule's, or whose `key` is empty or repeats, is refused.",
    "*valid* when exactly one line has the outcome `valid` and every line has an outcome, the attempt used being that "
    "line's `key` and the others superseded; *terminal and not valid* when it has three lines, each with an outcome, "
    "none `valid`; *not ended* otherwise: a line without an outcome, or fewer than three lines and none valid (no "
    "line, and an attempt cut short, included: D1). More than three lines, or more than one `valid`, is refused.",
    "Per condition, its permutation in order: a valid row is taken while fewer than four are taken; a row terminal and "
    "not valid is excluded; a row not ended stops the command; the rows after the fourth taken are not examined. A "
    "row taken from the permutation's first four places is `primary`; one taken from a later place is a "
    "`replacement` of the earliest excluded primary not yet replaced. An excluded row of the reserve replaces nothing.",
    "**`key.json`,** UTF-8, keys sorted, two-space indent, final newline: `{\"commit\", \"draw_sha256\", \"index_sha256\", "
    "\"python\", \"seed\", \"items\", \"excluded\", \"fractions\"}`. `commit` is HEAD; `seed` the private seed, 64 "
    "lowercase hexadecimal characters;",
    "`items` sorted by position, each `{\"id\", \"position\", \"row\", \"block\", \"condition\", \"attempt\", "
    "\"selection\", \"replaces\"}`, with `id` 8 lowercase hexadecimal characters, `position` from 1, `row`, `block` "
    "and `replaces` integers, `replaces` null for a primary, `selection` `primary` or `replacement`;",
    "`excluded` in A, B-hook, B-md, C order and each condition's in draw order, each `{\"row\", \"block\", "
    "\"condition\", \"outcomes\"}`, the row's outcomes in the index's order; `fractions` `{condition: {\"selected\", "
    "\"rows\": 20, \"shortfall\"}}`, the shortfall 4 minus the selected, never below 0.",
    "The selection shuffled is the list of taken rows in A, B-hook, B-md, C order, each condition's in the order "
    "taken; the shuffle is `random.Random(seed).shuffle` with `seed` the 64-character string, and an item's position "
    "is its place after it, from 1.",
    "**Refusals,** nothing written: `key.json` exists, or a check above fails. A refusal names no row, block, "
    "condition, attempt key or seed, only counts.",
    # I3, I4
    "the same draw and index give the same selection; the same selection and private seed give the same order. Two "
    "`select` runs give different seeds and opaque ids.",
    "Every selected item is in the order once; replacements stay in their condition.",
    # section 8, check 2
    "R4, I3, I4: an invalid primary replaced from its own reserve; a row with several attempts takes its valid one; a "
    "valid row with unknown measures stays; a condition with three valid rows records a shortfall; no duplicate; an "
    "unfinished row stops `select`; the order reproduces from the seed and differs between two seeds; the commitment "
    "is the key's hash; `select` refuses a draw not in the status line or not reproduced, an index line outside the "
    "schedule, a repeated key, four lines or two valid ones for a row, and names no row in a refusal; it reads no "
    "attempt folder. Red: a cross-condition replacement, a superseded attempt, a lost unknown, a hidden shortfall, a "
    "public order, a row printed.",
)
