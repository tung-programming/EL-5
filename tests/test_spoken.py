"""Maths in words for checker results read aloud (engine/spoken.py, dec9.md §2)."""

import csv
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app
from engine.spoken import speakable, spoken_explanation


@pytest.mark.parametrize("text, spoken", [
    ("x = 10/3", "x equals 10 over 3"),
    ("x = 4", "x equals 4"),
    ("-4", "negative 4"),
    ("which is 8, not -4.", "which is 8, not negative 4."),
    ("x = -2 or x = 2", "x equals negative 2 or x equals 2"),
    ("x = -1/2", "x equals negative 1 over 2"),
    ("2x - 8", "2x minus 8"),
    ("2x-8", "2x minus 8"),
    ("(x + 1) - 3", "(x plus 1) minus 3"),
    ("x squared - 1", "x squared minus 1"),
    ("2x + 6", "2x plus 6"),
    ("3 × x", "3 times x"),
    ("√5", "square root of 5"),
    ("x = -2√2", "x equals negative 2 times the square root of 2"),
    ("-x = 4", "negative x equals 4"),
    ("2.5", "2.5"),
])
def test_maths_is_said_in_words(text, spoken):
    assert speakable(text) == spoken


def test_english_words_and_plain_sentences_are_unchanged():
    for text in (
        "Correct. You subtracted 5 from both sides.",
        "Note: x cannot be 0 here, because the equation divides by x.",
        "A well-known x-intercept.",
        "9 minus 5 is 4, not 5.",
    ):
        assert speakable(text) == text


def test_a_whole_wrong_step_sentence():
    assert speakable(
        "Not correct. Check the sign. You added 6 on the left, so the right side "
        "is 2 plus 6, which is 8, not -4."
    ).endswith("which is 8, not negative 4.")
    assert speakable("Not correct. The previous equation has x = 7, but yours has x = 5/2.") == (
        "Not correct. The previous equation has x equals 7, but yours has x equals 5 over 2.")


def test_spoken_explanation_keeps_both_levels():
    assert spoken_explanation({"concise": "x = 1/2", "detailed": "x = -3"}) == {
        "concise": "x equals 1 over 2", "detailed": "x equals negative 3"}


# A symbol a voice reads badly, or a minus sign on a number or x.
_UNSPOKEN = re.compile(r"[=/×√]|-\s*(?=\d|x(?![a-z]))")

with (Path(__file__).parent / "cases.csv").open(encoding="utf-8", newline="") as _stream:
    _CASES = list(csv.DictReader(_stream))


@pytest.mark.parametrize("case", _CASES, ids=[c["case_id"] for c in _CASES])
def test_every_case_is_spoken_without_maths_symbols(case):
    with TestClient(app) as client:
        data = client.post("/api/check-step", json={
            "previous": case["previous_step"], "current": case["current_step"]}).json()
    for level in ("concise", "detailed"):
        spoken = data["explanation"]["spoken"][level]
        assert not _UNSPOKEN.search(spoken), spoken
