"""Counts the words of a text."""


def count_words(text: str) -> int:
    """The number of words of `text`, split on whitespace."""
    return len(text.split())
