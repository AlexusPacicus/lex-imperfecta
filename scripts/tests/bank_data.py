"""What specs/bank.md fixes, written out for its tests: D1's table, the fates, the count of section 3's
hashes, and the FIXED.md hashes of the inputs. test_bank_01 checks D1 against the specification's text."""

RULES = ("General rule", "Adverbs in -mente", "Classification", "Hyphenated compounds", "Contract")

D1_LINES = {
    "General rule": ((342, 352),),
    "Adverbs in -mente": ((194, 196), (357, 360)),
    "Classification": ((163, 163),),
    "Hyphenated compounds": ((189, 189), (198, 198)),
    "Contract": ((112, 112), (161, 161), (180, 180), (191, 192)),
}

D1_MUTANTS = {
    "General rule": 93,
    "Adverbs in -mente": 67,
    "Classification": 26,
    "Hyphenated compounds": 12,
    "Contract": 14,
}

FATES = ("bank", "timeout", "equivalent", "calling")
SUITES = ("kept", "reference", "calling", "kept_calling")
OUTCOMES = ("killed", "survived", "timeout")
SECTION_3_HASHES = 8

FIXED_HASHES = {
    "case/silabas/": "0ff54163087257aa213c5216db3565d1670f67ed075af53682239c9192e6c752",
    "reference/": "e80d875ff8ca0ba01021cd14166803920cccb0addb59ae5d3ab3952d1235a941",
}

COSMIC_RAY = "~/.venvs/lex-mutation/bin/cosmic-ray"
