"""specs/tables.md R17, R18 and "Cycle 2 in detail" items 4, 8, 9: R4 beside H3, the bytes beside H3, T6."""
from __future__ import annotations

R4_MEASURES = ("visible_bytes", "output_tokens", "reasoning_tokens")         # item 8
H3_BYTES_MEASURES = ("visible_bytes", "visible_bytes_proposal", "visible_bytes_wrote",
                     "visible_bytes_denied_or_refused", "visible_bytes_rest", "duplication_factor")   # item 8
T6_MEASURES = ("output_tokens", "reasoning_tokens", "input_tokens", "cache_creation_5m_input_tokens",
               "cache_creation_1h_input_tokens", "cache_read_input_tokens", "api_time_ms",
               "rest_of_local_time_ms", "turns")                             # item 9
INJECTED_FIELDS = ("count", "content_bytes", "content_unavailable", "rendered_bytes", "rendered_unavailable")
INJECTED_CATEGORIES = ("announcement", "CLAUDE.md", "hook output", "denial", "reminder")   # extract's, item 9
BESIDE = "H3: the official estimate in t3.csv, unchanged"                     # item 8


def r4(runs: list[dict], measures: list[dict], schedule: list[dict], h3_blocks: set, label) -> tuple[list, list]:
    """Item 8: (r4.csv's rows, r4_blocks.csv's rows). `runs` as item 4; `measures` measures.csv's rows;
    `h3_blocks` the blocks of H3's pairs.csv rows; `label` is levels.label."""
    return [], []


def h3_bytes(runs: list[dict], label) -> list[dict]:
    """Item 8: h3_bytes.csv's rows, valid C and B-hook runs in schedule order."""
    return []


def t6(runs: list[dict], label) -> list[dict]:
    """Item 9: t6.csv's rows, valid runs in schedule order."""
    return []


def t6_summary(rows: list[dict], label) -> list[dict]:
    """Item 9: t6_summary.csv's rows from t6.csv's rows."""
    return []
