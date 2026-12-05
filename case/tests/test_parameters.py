"""The functions of the library check their counts and lists of words as the core does"""

import pytest

from silabas.exceptions import SourceTypeError
from silabas.syllables import count_syllables, syllabify

WORD_LISTS = {
    "syllabify": lambda: syllabify(None),
    "count_syllables": lambda: count_syllables(["gato"]),
}


@pytest.mark.parametrize("call", WORD_LISTS.values(), ids=WORD_LISTS)
def test_word_lists(call):
    with pytest.raises(SourceTypeError):
        call()
