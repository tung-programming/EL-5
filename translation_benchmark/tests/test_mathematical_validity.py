import pytest

from ..evaluation.mathematical_validity import validate


@pytest.mark.parametrize("source,target,lang,check,expected", [
    ("Subtract 5 from both sides.", "ಎರಡೂ ಬದಿಗಳಿಂದ ೫ ಅನ್ನು ಕಳೆಯಿರಿ.", "kannada", "number", "pass"),
    ("Subtract 5 from both sides.", "ಎರಡೂ ಬದಿಗಳಿಗೆ 5 ಸೇರಿಸಿ.", "kannada", "operation", "fail"),
    ("Add 3 to both sides.", "दोनों ओर चार जोड़िए।", "hindi", "number", "fail"),
    ("Divide both sides by negative 3.", "दोनों तरफ −३ से भाग दें।", "hindi", "sign", "pass"),
    ("Divide both sides by -3.", "दोनों तरफ 3 से भाग दें।", "hindi", "sign", "fail"),
    ("Read 2x + 5 = 15.", "२x + ५ = १५ पढ़ें।", "hindi", "equation", "pass"),
    ("Read x + 5 = 9.", "x − 5 = 9 ಓದಿ.", "kannada", "equation", "fail"),
    ("The step is valid.", "यह चरण अवैध है।", "hindi", "verdict", "fail"),
    ("The denominator cannot be zero.", "हर शून्य नहीं हो सकता।", "hindi", "domain", "pass"),
    ("The denominator cannot be zero.", "हर शून्य हो सकता है।", "hindi", "negation", "fail"),
    ("If x is positive, add 3.", "3 ಸೇರಿಸಿ.", "kannada", "condition", "unknown"),
    ("The left side is 2.", "ದ ಬಲಭಾಗ 2.", "kannada", "side", "fail"),
    ("Add 2 to both sides.", "दोनों ओर 2 जोड़िए और 5 घटाइए।", "hindi", "information", "fail"),
])
def test_checks(source, target, lang, check, expected):
    row = validate(dict(sample_id="A", english_text=source), target, lang)
    assert row[check+"_preservation"] == expected
    if expected=="fail":
        assert row["predicted_validity"]=="invalid"


def test_insufficient_evidence():
    s = dict(sample_id="A", english_text="Subtract 5 from both sides.")
    assert validate(s, "दोनों ओर से 5 घटाइए।", "hindi")["predicted_validity"]=="valid"
    for text in ("5", "दोनों ओर से 5 घटाइए और कुछ और करें।", "दोनों ओर 5"):
        assert validate(s, text, "hindi")["predicted_validity"]=="unknown"
