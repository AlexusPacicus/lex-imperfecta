"""What specs/case.md fixes, written out for the tests: the texts of section 3, D2, D3 and the counts
of section 7. test_spec_data_matches_the_spec checks that these texts are the specification's."""

PIN = "a17b139503f172917363d99826eb84f7d8acabf0"
ANYTS_COMMIT = "13bd94c06cede8fb38023c0bf2fd2b580a8d9fe7"
CONSTANTS = ("VOWELS", "WEAK_VOWELS", "ACCENTED_VOWELS", "HIATUS_VOWELS", "NASAL_VOWELS", "DIGRAPHS",
             "ONSET_CLUSTERS", "NON_ADVERBS_MENTE")
CONSTANTS_LINES = (4, 45)
HEADER = "# From esTS, ests/constants.py lines 4-45 at commit a17b139, unchanged (see NOTICE)\n"

NOTICE = """silabas is taken from esTS, by Sergey Shkarin, under the MIT licence (see LICENSE):
https://github.com/SergeyShk/esTS, commit a17b139503f172917363d99826eb84f7d8acabf0, version 0.10.1.

silabas/syllables.py is ests/syllables.py, unchanged. silabas/constants.py holds the eight
constants it imports from ests/constants.py, unchanged. SourceTypeError, which esTS takes from its
dependency anyTS, is replaced by a stand-in of the same name, in silabas/exceptions.py. The tests in
tests/ are adapted from those of esTS.

To cite esTS: Shkarin, S. (2026). esTS, a library for statistics extraction from texts in Spanish
(version 0.10.1). https://doi.org/10.5281/zenodo.22924655
"""

# Whole-file fixed texts (item 15: equal byte for byte).
FIXED = {
    "case/silabas/exceptions.py": 'class SourceTypeError(TypeError):\n'
                                  '    """Wrong type of the data source; stands in for SourceTypeError of anyTS 0.5.7"""\n',
    "case/pyproject.toml": '[tool.pytest.ini_options]\ntestpaths = ["tests"]\n',
    "case/tests/conftest.py": "import pathlib, sys\n"
                              "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))\n",
    "case/silabas/__init__.py": "",
    "case/NOTICE": NOTICE,
}

STOP_WORDS_KEPT = '''def test_stop_words():
    """Syllables of the spaCy stop words, frozen in tests/data/syllables.tsv"""
    rows = [
        line.split("\\t")
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if not line.startswith("#")
    ]
    assert len(rows) == 520
    differences = [
        (word, syllabify(word), syllables)
        for word, syllables in rows
        if syllabify(word) != syllables.split("-")
    ]
    assert not differences, differences
'''

STOP_WORDS_REFERENCE = '''def test_stop_words():
    """Syllables and stress of the spaCy stop words, frozen in tests/data/syllables.tsv"""
    rows = [
        line.split("\\t")
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if not line.startswith("#")
    ]
    differences = [
        (word, word_stress(word), int(stress))
        for word, syllables, stress in rows
        if word_stress(word) != int(stress)
    ]
    assert not differences, differences
'''

# BYTE outputs and their upstream files (I1).
BYTE = {
    "case/silabas/syllables.py": "ests/syllables.py",
    "case/LICENSE": "LICENSE.txt",
    "reference/data/syllables.tsv": "tests/data/syllables.tsv",
}

CASE_FILES = sorted([
    "LICENSE", "NOTICE", "pyproject.toml",
    "silabas/__init__.py", "silabas/constants.py", "silabas/exceptions.py", "silabas/syllables.py",
    "tests/conftest.py", "tests/data/syllables.tsv", "tests/test_parameters.py", "tests/test_syllables.py",
])
REFERENCE_FILES = sorted(["data/syllables.tsv", "test_parameters.py", "test_syllables.py"])

# D3: lines rewritten (the kept text) and lines removed, per kept file.
D3_REWRITTEN = {
    "case/tests/test_syllables.py": [
        "# Word and syllables; checked by hand against the RAE rules",
        '    """Syllables of the spaCy stop words, frozen in tests/data/syllables.tsv"""',
    ],
    "case/tests/data/syllables.tsv": [
        "# Spanish stop words of spaCy with their syllables.",
        "# spaCy list with a grave accent) is left out. Columns: word, syllables",
    ],
}
D3_REMOVED = [
    "# Stress by accent and ending",
    "# Adverbs in -mente and look-alikes",
    "# The diaeresis of verse: a hiatus that leaves the stress to the rules of the word",
]

# D2, as data: the assert statements of each side, per test function (ast.unparse of the test).
D2_KEPT = {
    "test_words": ["syllabify(word) == (syllables.split('-') if syllables else [])",
                   "count_syllables(word) == (len(syllables.split('-')) if syllables else 0)"],
    "test_results_are_copies": ["syllabify('casa') is not syllabify('casa')"],
    "test_decomposed_input": ["decomposed != word", "syllabify(decomposed) == syllabify(word)"],
    "test_stop_words": ["len(rows) == 520", "not differences"],
}
D2_REFERENCE = {
    "test_words": ["word_stresses(word) == stresses",
                   "word_stress(word) == (stresses[-1] if stresses else None)"],
    "test_stress_type": ["stress_type(word) == expected"],
    "test_results_are_copies": ["word_stresses('fácilmente') == [0, 2]"],
    "test_decomposed_input": ["word_stresses(decomposed) == word_stresses(word)",
                              "stress_type(decomposed) == stress_type(word)"],
    "test_single_analysis_cache": ["_analyze.cache_info().misses == 1", "_analyze.cache_info().hits == 3"],
    "test_stop_words": ["not differences"],
}
WORD_LISTS_KEPT = {"syllabify", "count_syllables"}
WORD_LISTS_REFERENCE = {"stress_type"}

# Item 7: node ids per file.
IDS = {
    "case/tests/test_syllables.py": 183,
    "case/tests/test_parameters.py": 2,
    "reference/test_syllables.py": 192,
    "reference/test_parameters.py": 1,
}
WORDS_TUPLES = 175
TSV_ROWS = 520

STRESS_NAMES = ("word_stress", "word_stresses", "stress_type", "_analyze")
STRESS_WORDS = ("stress", "aguda", "llana", "esdrújula", "sobresdrújula")
