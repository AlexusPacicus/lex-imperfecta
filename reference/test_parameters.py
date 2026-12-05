"""The functions of the library check their counts and lists of words as the core does"""

import pytest

from silabas.exceptions import SourceTypeError
from silabas.syllables import stress_type

WORD_LISTS = {
    "stress_type": lambda: stress_type(5),
}


@pytest.mark.parametrize("call", WORD_LISTS.values(), ids=WORD_LISTS)
def test_word_lists(call):
    with pytest.raises(SourceTypeError):
        call()
