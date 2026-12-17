"""Regression tests of specs/review_packages.md, `build --pass 2` detail 9 (pseudonyms), for the empty value that check 9's
second run found on the pilot (17 December 2026): a `bootUUID` of "" was taken as an identifier and its pseudonym was written
between every two characters of every text. "An empty `bootUUID` or image value is no identifier and stays." Written by the main session from
the record, not by a blind subagent (as test_spec_shift_regression.py)."""
from __future__ import annotations

import os
import re
from pathlib import Path

import packages_builders as B
from packages_builders import M, template_repo  # noqa: F401  (fixtures)

SPEC = Path(os.environ.get("LEX_SPEC") or B.REPO / "specs" / "review_packages.md")
SPEC_TEXTS = (
    "The values of `bootUUID` become `boot-1`, and those of `processImageUUID`, `senderImageUUID` and `imageUUID`, one kind, "
    "`image-` and their rank, wherever they occur.",
    "Pseudonyms are taken after masking and before the times. An empty `bootUUID` or image value is no identifier and stays "
    "(found at check 9's second run, 17 December 2026).",
)
IMAGE = "4C4C4433-5555-3144-A1B2-C3D4E5F60718"
BOOT = "0D3B6E8A-1F2C-4A5B-9C8D-7E6F5A4B3C2D"


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def test_pseudonym_regression_data_matches_the_spec():
    text = norm(SPEC.read_text(encoding="utf-8"))
    missing = [t for t in SPEC_TEXTS if norm(t) not in text]
    assert not missing, f"the record no longer holds: {missing}"


def test_pseudonym_regression_an_empty_boot_or_image_value_is_no_identifier(M):
    values = [{"bootUUID": "", "processImageUUID": "", "senderImageUUID": IMAGE, "eventMessage": "abc"}]
    maps = M.pseudonym_maps(values)
    assert maps.get("image") == {IMAGE: "image-1"}, maps
    assert "" not in maps.get("boot", {}) and "" not in maps.get("image", {}), maps


def test_pseudonym_regression_texts_stay_whole_beside_an_empty_value(M):
    line = {"bootUUID": "", "imageUUID": "", "processID": 4242, "eventMessage": "Sandbox: python3(4242) deny(1) file-write-data x",
            "raw": '{"type":"system","note":"abc"}'}
    out = M.pseudonymise(line, M.pseudonym_maps([line]))
    assert out == {"bootUUID": "", "imageUUID": "", "processID": 1000,
                   "eventMessage": "Sandbox: python3(1000) deny(1) file-write-data x", "raw": '{"type":"system","note":"abc"}'}


def test_pseudonym_regression_a_real_boot_value_beside_an_empty_one_is_replaced_wherever_it_occurs(M):
    lines = [{"bootUUID": ""}, {"bootUUID": BOOT, "eventMessage": f"booted {BOOT} ok"}]
    maps = M.pseudonym_maps(lines)
    assert maps.get("boot") == {BOOT: "boot-1"}, maps
    assert [M.pseudonymise(x, maps) for x in lines] == [{"bootUUID": ""}, {"bootUUID": "boot-1", "eventMessage": "booted boot-1 ok"}]
