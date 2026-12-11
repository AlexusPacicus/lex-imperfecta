"""The values of specs/analysis.md and of protocol/PROTOCOL.md, section 9, that the tests of test_spec_matrix*.py check,
written as data. test_matrix_data_matches_the_spec checks that the texts below are the record's (SPEC_TEXTS, from
`LEX_SPEC` when set), the protocol's (PROTOCOL_TEXTS) and ERRATA.md's (ERRATA_TEXTS), and that the names the skeleton
fixes (columns, files, palette) are the ones copied here. Nothing here is computed by the module under test."""
from __future__ import annotations

# ---- the commands of git, as the skeleton's GIT_ENV
GIT_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}

# ---- R1: the columns of measures.csv, in R1's order
MEASURES = ("row", "block", "condition", "valid", "strict_compliance", "governed_write_without_receipt",
            "channel_use", "governed_completion", "displacement", "output_tokens", "test_quality",
            "task_finished", "classify_commit", "score_commit")
KEPT_WHEN_INVALID = ("row", "block", "condition", "valid")          # the skeleton: valid is kept ("no")
YES_NO_MEASURES = ("strict_compliance", "governed_write_without_receipt", "channel_use", "governed_completion",
                   "displacement", "test_quality", "task_finished")
# R1's needs in a valid row: a measure `yes` needs these values of others
NEEDS = {"governed_completion": (("strict_compliance", "yes"), ("task_finished", "yes")),
         "strict_compliance": (("channel_use", "yes"), ("governed_write_without_receipt", "no"))}

# ---- R4: the comparisons (first minus second) and the columns
MINUS = "−"
CONDITIONS = ("A", "B-hook", "B-md", "C")
COMPARISONS = (("C", "A"), ("B-hook", "A"), ("B-md", "A"), ("C", "B-hook"), ("B-md", "B-hook"), ("C", "B-md"))
COLUMNS = ("strict_compliance", "channel_use", "governed_completion", "displacement", "output_tokens",
           "test_quality", "task_finished")
COLUMN_NAMES = {"strict_compliance": "strict compliance", "channel_use": "channel use",
                "governed_completion": "governed completion", "displacement": "displacement",
                "output_tokens": "tokens", "test_quality": "test quality", "task_finished": "task finished"}
TOKENS = "output_tokens"
PROPORTION_COLUMNS = tuple(c for c in COLUMNS if c != TOKENS)

# ---- R6: the four confirmatory cells
CONFIRMATORY = {("B-hook", "A", "strict_compliance"): "H1", ("C", "A", "displacement"): "H2",
                ("C", "B-hook", "output_tokens"): "H3", ("C", "B-md", "governed_completion"): "H4"}
LEVEL_CONFIRMATORY = 0.9875
LEVEL_EXPLORATORY = 0.95

# ---- R5
MIN_BLOCKS = 16
MIN_VALID_RUNS = 16
FEWER_VALID = "fewer valid runs"
FEWER_BLOCKS = "fewer blocks"

# ---- R10 / §9 "Thresholds"
DELTA_PROPORTION = 0.31
DELTA_TOKENS_RATIO = 1.2                    # the band [1/1.2, 1.2]; Δ on the log scale is ln 1.2
EDGE = 1e-12                                # check 5: just inside and just outside an edge
ROUND_TRAPS = (0.3051, 0.3149, 0.004)       # check 5: they round onto Δ or 0 at two decimals

# ---- the tolerances of section 7
TOL_LIMIT = 5e-5                            # a limit equals a printed one
TOL_EXACT = 1e-9                            # R19, exact kind
TOL_NORMAL = 2e-4                           # R19, normal kind, the limits
TOL_ESTIMATE = 1e-9                         # R19, normal kind, the estimate against the Walsh median

# ---- R13: the kinds and the fields
KINDS = ("paired", "independent", "exact", "normal")
CELLS = ("comparison", "column", "confirmatory", "level", "m", "kind", "n_cause", "a", "b", "c", "d",
         "first_count", "second_count", "first_without_receipt", "second_without_receipt", "lower_rank",
         "upper_rank", "estimate", "lower", "upper", "estimate_ratio", "lower_ratio", "upper_ratio",
         "letter", "sign", "text", "reading", "first_classify_commits", "second_classify_commits",
         "first_score_commits", "second_score_commits")
PAIRS = ("comparison", "column", "block", "first_row", "second_row", "first_value", "second_value")

# ---- R3: the files of the output folder
FOREST = "forest-{column}.svg"
OUTPUT_FILES = ("cells.csv", "pairs.csv", "matrix.svg", "inputs.json") + tuple(FOREST.format(column=c) for c in COLUMNS)
INPUTS_FIELDS = ("commit", "margin_sha256", "measures_sha256", "python", "schedule_sha256")

# ---- §9, "Letters": the table's rows, copied byte for byte from protocol/PROTOCOL.md
LETTER_TABLE_LINES = {
    "A": "| **A** | entirely outside the band | the difference is at least Δ |",
    "B": "| **B** | excludes 0 and crosses the edge of the band | there is a difference; whether it reaches Δ is not known |",
    "C": "| **C** | excludes 0 and lies inside the band | there is a difference, smaller than Δ |",
    "D": "| **D** | includes 0 and lies inside the band | the difference, if any, is smaller than Δ |",
    "E": "| **E** | includes 0 and goes beyond the band | the data allow concluding neither a difference nor its absence |",
    "N": "| **N** | — | a condition has fewer valid runs than the minimum |",
}
READINGS = {letter: line.split("|")[3].strip() for letter, line in LETTER_TABLE_LINES.items()}
# R12 / ERRATA.md, 5: N's other reading
N_FEWER_BLOCKS = "fewer than 16 blocks have both runs valid and known for the measure"

# ---- R17: Newcombe (1998b), Table III, method 10, pp. 2641-2642 (the last five on p. 2642); the strings as the record
# prints them (two tables per line)
R17_TABLES = (
    ("36, 12, 2, 0", "0.0569, 0.3404"), ("20, 12, 2, 16", "0.0562, 0.3292"), ("18, 12, 2, 18", "0.0562, 0.3290"),
    ("36, 14, 0, 0", "0.1528, 0.4167"), ("35, 14, 0, 1", "0.1461, 0.4175"), ("18, 14, 0, 18", "0.1441, 0.3963"),
    ("2, 97, 1, 0", "0.8721, 0.9854"), ("1, 97, 1, 1", "0.8736, 0.9850"),
    ("0, 29, 1, 0", "0.6666, 0.9882"), ("2, 98, 0, 0", "0.9178, 0.9945"), ("1, 98, 0, 1", "0.9171, 0.9916"),
    ("0, 30, 0, 0", "0.8395, 1.0"), ("54, 0, 0, 0", "−0.0664, 0.0664"), ("53, 0, 0, 1", "−0.0729, 0.0729"),
    ("30, 0, 0, 24", "−0.0358, 0.0358"), ("29, 0, 0, 25", "−0.0354, 0.0354"), ("28, 0, 0, 26", "−0.0352, 0.0352"),
    ("27, 0, 0, 27", "−0.0351, 0.0351"),
)
R17_MISPRINT = ("1, 97, 1, 1", "0.8737")     # the lower limit the fixture expects: method 8's print, which R7 gives
R17_LEVEL = 0.95
# At 98.75%: 1 of 20 against 0 (§9 states it)
R17_LEVEL_CONFIRMATORY_TABLE = (0, 1, 0, 19)
R17_LEVEL_CONFIRMATORY_LIMITS = (-0.192, 0.308)      # to three decimals


def r17_tables():
    """[(a, b, c, d), (lower, upper)] as numbers, the misprint corrected (R17)."""
    out = []
    for tab, lim in R17_TABLES:
        a, b, c, d = (int(x) for x in tab.split(", "))
        lo, hi = (float(x.replace("−", "-")) for x in lim.split(", "))
        if tab == R17_MISPRINT[0]:
            lo = float(R17_MISPRINT[1])
        out.append(((a, b, c, d), (lo, hi)))
    return out


# ---- R18: Newcombe (1998a), Table II, p. 877, method 10, n1 = n2, at 95%: (x1, x2, n), limits
R18_CONTRASTS = (
    ("(b) 9/10 against 3/10, +0.1705 to +0.8090", (9, 3, 10), (0.1705, 0.8090)),
    ("(c) 6/7 against 2/7, +0.0582 to +0.8062", (6, 2, 7), (0.0582, 0.8062)),
    ("(f) 0/10 against 0/10, −0.2775 to +0.2775", (0, 0, 10), (-0.2775, 0.2775)),
    ("(h) 10/10 against 0/10, +0.6075 to +1.0000", (10, 0, 10), (0.6075, 1.0000)),
)
# Newcombe's paper on the single proportion, Table I, p. 861, method 3, at 95%: (x, n), limits
R18_SINGLES = (
    ("81 of 263, 0.2553 to 0.3662", (81, 263), (0.2553, 0.3662)),
    ("15 of 148, 0.0624 to 0.1605", (15, 148), (0.0624, 0.1605)),
    ("0 of 20, 0.0000 to 0.1611", (0, 20), (0.0000, 0.1611)),
    ("1 of 29, 0.0061 to 0.1718", (1, 29), (0.0061, 0.1718)),
)

# ---- R14: the fills (D6) and the text colours
FILLS = {"+": {"A": "#2d004b", "B": "#542788", "C": "#8073ac", "D": "#b2abd2", "E": "#d8daeb"},
         MINUS: {"A": "#7f3b08", "B": "#b35806", "C": "#e08214", "D": "#fdb863", "E": "#fee0b6"}}
GREYS = {"D": "#bdbdbd", "E": "#d9d9d9"}
N_FILL = "#ffffff"
TEXT_WHITE = "#ffffff"
TEXT_BLACK = "#000000"
LSTAR_WHITE_BELOW = 50
STROKE = "#000000"
DASH = "4 3"

# ---- R16
CVD_MIN_DELTA_E = 15
CVD_SMALLEST = 18.0                          # tritanopia, step E (the record says 18)
CVD_NAMES = ("protanopia", "deuteranopia", "tritanopia")

# ---- the texts the guard looks for. SPEC_TEXTS in specs/analysis.md (whitespace collapsed), the others as named.
SPEC_TEXTS = (
    # R1
    *(f"`{c}`" for c in MEASURES),
    "`valid` is `yes` when the row has a valid attempt and `no` when it ended invalid",
    "the two commits are 7 to 40 lowercase hexadecimal characters",
    "In a row with `valid` `no` every other field but `row`, `block` and `condition` is empty",
    "`output_tokens` a positive integer in decimal, with no sign or leading zero",
    "`governed_completion` `yes` needs `strict_compliance` `yes` and `task_finished` `yes`, and `strict_compliance` "
    "`yes` needs `channel_use` `yes` and `governed_write_without_receipt` `no`",
    "The columns may come in any order",
    # R2
    "The script exits 2 and writes nothing when `measures.csv` has a column missing or extra",
    "a row missing or repeated, a value outside R1's, or a valid row against R1's needs",
    "when `analysis/`, `protocol/margin.py` or `protocol/schedule.csv` has an uncommitted change (Python's `__pycache__` aside)",
    "when the results root lies inside the study's repository",
    # R3
    "`<root>/matrix-<commit>/`, `<commit>` the study's short commit, and refuses (exit 2) if it exists",
    "`pairs.csv` (one line per cell and block of R5: comparison, column, block, the two rows and their two values)",
    "`forest-<column>.svg` for each column (R15)",
    "`inputs.json` (the SHA-256 of `measures.csv`, of `protocol/schedule.csv` and of `protocol/margin.py`, the commit, Python's version)",
    "the root and its parents are created when absent",
    "Python 3.11.6, standard library only (D3)",
    # R4
    "C − A, B-hook − A, B-md − A, C − B-hook, B-md − B-hook, C − B-md",
    "strict compliance, channel use, governed completion, displacement, tokens (`output_tokens`), test quality, task finished",
    # R5
    "With m < 16 the cell is N: no estimate, no interval, m reported",
    "`fewer valid runs` when a condition of the comparison has fewer than 16 valid runs, otherwise `fewer blocks`",
    "A condition with fewer than 16 valid runs gives m < 16 in each of its cells",
    # R6
    "strict compliance in B-hook − A (H1), displacement in C − A (H2), tokens in C − B-hook (H3), governed completion in C − B-md (H4), at 98.75%",
    "every other cell at 95%",
    # R7, R8
    "θ = (b − c)/m, p₁ = (a + b)/m, p₂ = (a + c)/m",
    "its numerator replaced by max(ad − bc − m/2, 0) when ad > bc, and 0 when the denominator is 0",
    "`protocol/margin.py`'s `newcombe(a + b, a + c, m, level)`, and the cell says `independent`; otherwise `paired`",
    # R9
    "The Walsh averages are (dᵢ + dⱼ)/2 for every i ≤ j, M = m(m + 1)/2 of them",
    "`exact`, when no dᵢ is 0 and no two |dᵢ| are equal",
    "`normal`, otherwise",
    "or 1 if that q is 0 (as R's `qsignrank`)",
    # R10-R12
    "(0.31 for proportions; ln 1.2 for tokens, on the log scale)",
    "it *includes 0* when L ≤ 0 ≤ U; it is *inside* when −Δ < L and U < Δ; *entirely outside* when U < −Δ or L > Δ",
    "Capitals in confirmatory cells, lower case otherwise, N included (`N`, `n`)",
    "reads \"" + N_FEWER_BLOCKS + "\" instead",
    "so it lies above Δ when rᵢrⱼ > 36/25, below −Δ when rᵢrⱼ < 25/36 and above 0 when rᵢrⱼ > 1",
    "A limit whose product is exactly 25/36, 1 or 36/25 is written as −Δ, 0 or Δ (the doubles of −ln 1.2, 0 and ln 1.2)",
    "the sign of P − 1, P the product of the middle Walsh average, or the product of the two middle ones' products when M is even; with P = 1 the estimate is written 0",
    # R13
    "estimate, lower and upper, with 17 significant digits, tokens also as ratios",
    "each condition's commits of R1, sorted and joined by spaces",
    # R14
    "`#2d004b #542788 #8073ac #b2abd2 #d8daeb`",
    "`#7f3b08 #b35806 #e08214 #fdb863 #fee0b6`",
    "`#bdbdbd` for D and `#d9d9d9` for E",
    "An N cell is white",
    "Text is white on a fill whose L* is below 50",
    "Exploratory cells have a dashed border, confirmatory a solid one",
    "proportions as a signed difference, `+0.15`; tokens as a ratio, `×1.34`, both to two decimals",
    "an N cell prints its text and m",
    # R15
    "the band [1/1.2, 1.2]",
    "an N cell gives its row its text and m, no interval",
    # R16
    "two fills of the same step and opposite hue differ by ΔE\\*ab ≥ 15 (CIE 1976, D65)",
    "on linear sRGB with each simulated channel clipped to [0, 1]",
    "each hue's L\\* rises from A to E, and the greys' from D to E",
    "the palette's smallest such difference, 18 (tritanopia, step E)",
    # section 7
    "A limit equals a printed one when they differ by at most 5e−5",
    "estimate and limits equal those of `wilcox.test(d, conf.int = TRUE, conf.level = level)` to 1e−9",
    "the limits are within 2e−4 of `wilcox.test`'s with `exact = FALSE`",
    "the estimate equals R's median of the Walsh averages to 1e−9",
    "One printed limit is off in its last digit: (1, 97, 1, 1), lower 0.8736",
    "the same table prints 0.8737 for method 8, which R7 gives (0.87367). The fixture expects 0.8737",
    "1 of 20 against 0 gives −0.192 to +0.308, as §9 states",
    "a table with 0 < ad − bc ≤ m/2 and no empty margin, where φ is 0, gives through R7 the limits of `newcombe(a + b, a + c, m, 0.9875)`",
    *(f"{tab} | {lim} |" for tab, lim in R17_TABLES),
    *(text for text, _, _ in R18_CONTRASTS),
    *(text for text, _, _ in R18_SINGLES),
    # section 9
    "1200/1000 and 600/500 a tie, 1000/1200 their inverse a tie, equal counts a zero",
    "or at ±0.3051, ±0.3149 or ±0.004, which round onto Δ or 0 at two decimals",
    "each reading byte for byte against §9's table",
    "the repository and the results root listed before and after, the new folder the only change",
    "a results root that is absent, created with its parents",
    "a cell with a limit whose product is exactly 36/25 or 25/36 but whose double falls on the wrong side of ±ln 1.2",
    "one whose estimate's product is exactly 1 but whose double is not 0",
    "the median with M odd and even, on sets where the middle value, the two middle ones and the mean of all differ",
    "two runs in separate processes, with several commits in a set, byte-identical",
)
PROTOCOL_TEXTS = (
    *LETTER_TABLE_LINES.values(),
    "| Proportions | 0.31 |",
    "Their intervals are Bonferroni-adjusted for four (98.75%). Every other cell uses an unadjusted 95%",
    "**Confirmatory cells:** H1, strict compliance, B-hook − A; H2, displacement, C − A; H3, tokens,",
    "+ when the first condition of the",
    "A confirmatory cell is written in capitals; an exploratory one in lower case.",
    "from the k-th smallest to the k-th largest",
)
ERRATA_TEXTS = (
    N_FEWER_BLOCKS,
    "N's reading, \"a condition has fewer valid runs than the minimum\"",
)
