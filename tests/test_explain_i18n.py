"""Hindi and Kannada step-checker text (engine/explain_i18n.py).

One test per row of docs/language_audit.md §5 step 7, plus golden files of the
full Hindi and Kannada text for the 47 cases in tests/cases.csv. After an
intended wording change, regenerate them with:

    EXPLAIN_I18N_GOLDEN_UPDATE=1 python -m pytest tests/test_explain_i18n.py

and review the diff, ideally with the native-speaker reviewer
(docs/checker_i18n.md). Nothing here makes a network call.
"""

from __future__ import annotations

import csv
import json
import os
import re
from collections import Counter
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app
from engine import explain, explain_i18n
from engine.explore_i18n import _TEXT as EXPLORER_TEXT
from engine.parser import ERROR_TEMPLATES, ParseError, parse
from engine.spoken import WORDS, speakable

HERE = Path(__file__).parent
LANGS = explain_i18n.LANGUAGES
GOLDEN = {lang: HERE / "golden" / f"explanations_{lang.split('-')[0]}.json" for lang in LANGS}
UPDATE = os.environ.get("EXPLAIN_I18N_GOLDEN_UPDATE") == "1"
SCRIPT = {"hi-IN": re.compile(r"[ऀ-ॿ]"), "kn-IN": re.compile(r"[ಀ-೿]")}
NUMBER = re.compile(r"\d+(?:\.\d+)?")
# English kept on purpose: "x = {value}" and the variable's own name.
NO_SCRIPT = {"solution", "parse.symbol.x"}

with (HERE / "cases.csv").open(encoding="utf-8", newline="") as stream:
    CASES = list(csv.DictReader(stream))

client = TestClient(app)


def check(case, lang=None):
    body = {"previous": case["previous_step"], "current": case["current_step"]}
    if lang:
        body["lang"] = lang
    response = client.post("/api/check-step", json=body)
    response.raise_for_status()
    return response.json()


@pytest.fixture(scope="module")
def results():
    """{(case_id, lang): response}, English included."""
    return {(c["case_id"], lang): check(c, lang) for c in CASES for lang in ("en-IN",) + LANGS}


def placeholders(text):
    return sorted(re.findall(r"\{(\w*)\}", text))


# ---- the catalog ---------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_every_sentence_has_a_translation(lang):
    """Forgotten sentences. "note.raw" wraps unknown English warnings, so it stays English."""
    english = explain_i18n.english_catalog()
    missing = sorted(set(english) - set(explain_i18n.TEXT[lang]) - {"note.raw"})
    assert missing == []
    assert sorted(set(explain_i18n.TEXT[lang]) - set(english)) == []


@pytest.mark.parametrize("lang", LANGS)
def test_each_translation_has_exactly_the_english_placeholders(lang):
    """A placeholder translated or dropped ({ऑपरेंड}, as the spike saw)."""
    english = explain_i18n.english_catalog()
    wrong = {key: (placeholders(english[key]), placeholders(text))
             for key, text in explain_i18n.TEXT[lang].items()
             if placeholders(english[key]) != placeholders(text)}
    assert wrong == {}


@pytest.mark.parametrize("lang", LANGS)
def test_no_translation_is_stale(lang):
    """English edited after the translation. Fix the translation, then run
    scripts/explain_i18n_sources.py LANG KEY... to record its new source."""
    assert explain_i18n.stale(lang) == []


@pytest.mark.parametrize("lang", LANGS)
def test_every_translation_is_in_its_own_script(lang):
    bad = [key for key, text in explain_i18n.TEXT[lang].items()
           if key not in NO_SCRIPT and not SCRIPT[lang].search(text)]
    assert bad == []


@pytest.mark.parametrize("lang", LANGS)
def test_maths_words_are_the_explorers(lang):
    """A student hears the same word for "minus" in the explorer and the checker."""
    read, words = EXPLORER_TEXT[lang]["read"], WORDS[lang]
    for operator, word in (("Add", "plus"), ("Sub", "minus"), ("Mul", "times"),
                           ("Div", "over"), ("Equation", "equals")):
        assert read[operator] == "{a} " + words[word] + " {b}", operator
    assert read["neg"] == words["negative"] + " {a}"
    assert EXPLORER_TEXT[lang]["variables"]["x"] == words["x"]
    for operation, word in (("add", "plus"), ("subtract", "minus"), ("multiply", "times"), ("divide", "over")):
        assert explain_i18n.TEXT[lang][f"calc.{operation}"] == "{before} " + words[word] + " {operand}"


# ---- every case, in each language ----------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_case_is_answered_in_the_language(results, case, lang):
    explanation = results[(case["case_id"], lang)]["explanation"]
    assert explanation["lang"] == lang, "fell back to English"
    for level in ("concise", "detailed"):
        assert SCRIPT[lang].search(explanation[level])
        assert explanation["detailed"].startswith(explanation["concise"])


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_case_keeps_every_number(results, case, lang):
    """The same numbers as the English, as a multiset: word order may move them."""
    english = results[(case["case_id"], "en-IN")]["explanation"]
    other = results[(case["case_id"], lang)]["explanation"]
    for level in ("concise", "detailed"):
        assert Counter(NUMBER.findall(other[level])) == Counter(NUMBER.findall(english[level])), level


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_case_has_no_english_words_left(results, case, lang):
    explanation = results[(case["case_id"], lang)]["explanation"]
    for level in ("concise", "detailed"):
        assert re.findall(r"[A-Za-z]+", explanation[level].replace("x", " ")) == [], level


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_case_is_spoken_in_words(results, case, lang):
    """No maths symbol and no Latin letter reaches the voice, not even x."""
    spoken = results[(case["case_id"], lang)]["explanation"]["spoken"]
    for level in ("concise", "detailed", "equation"):
        assert not re.search(r"[=/×√^*+]|-\s*(?=\d|\()|[A-Za-z]", spoken[level]), spoken[level]


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("case", CASES, ids=[c["case_id"] for c in CASES])
def test_case_verdict_is_the_same_in_every_language(results, case, lang):
    english, other = results[(case["case_id"], "en-IN")], results[(case["case_id"], lang)]
    assert {k: other[k] for k in ("status", "inference", "mistake")} == \
        {k: english[k] for k in ("status", "inference", "mistake")}


def test_wrong_steps_start_with_the_wrong_word(results):
    """"Correct" and "wrong" differ in their first sound (dec9.md §1)."""
    first = {"hi-IN": ("सही।", "गलत।"), "kn-IN": ("ಸರಿ.", "ತಪ್ಪು.")}
    for case in CASES:
        for lang in LANGS:
            status = results[(case["case_id"], lang)]["status"]
            concise = results[(case["case_id"], lang)]["explanation"]["concise"]
            if status in ("valid", "invalid"):
                assert concise.split()[0] == first[lang][status == "invalid"], (case["case_id"], concise)


# ---- golden files ------------------------------------------------------------------


@pytest.mark.parametrize("lang", LANGS)
def test_golden_text(results, lang):
    """The full text reviewers read. Regenerate with EXPLAIN_I18N_GOLDEN_UPDATE=1."""
    actual = {case["case_id"]: {key: results[(case["case_id"], lang)]["explanation"][key]
                                for key in ("concise", "detailed")} for case in CASES}
    if UPDATE:
        GOLDEN[lang].write_text(json.dumps({"lang": lang, "status": "draft, not reviewed",
                                            "cases": actual}, indent=2, ensure_ascii=False) + "\n",
                                encoding="utf-8")
    golden = json.loads(GOLDEN[lang].read_text(encoding="utf-8"))
    assert golden["cases"] == actual


# ---- fallback: one language per explanation ----------------------------------------


def test_a_missing_sentence_makes_the_whole_explanation_english(monkeypatch):
    case = {"previous_step": "x + 5 = 9", "current_step": "x = 14"}  # sign error, with a tip
    english = check(case)["explanation"]
    monkeypatch.delitem(explain_i18n.TEXT["hi-IN"], "tip.sign")
    hindi = check(case, "hi-IN")["explanation"]
    assert hindi["lang"] == "en-IN"
    assert {k: hindi[k] for k in ("concise", "detailed", "spoken")} == \
        {k: english[k] for k in ("concise", "detailed", "spoken")}


def test_a_stale_sentence_makes_the_whole_explanation_english(monkeypatch):
    monkeypatch.setitem(explain.ENGLISH, "tip.balanced", explain.ENGLISH["tip.balanced"] + " (edited)")
    result = explain.explain_step({"status": "valid"}, {"operation": "subtract", "operand": "5",
                                                        "applied_to": "both_sides"}, lang="kn-IN")
    assert result["lang"] == "en-IN"
    assert result["concise"] == "Correct. You subtracted 5 from both sides."
    assert "tip.balanced" in explain_i18n.stale("kn-IN")


def test_an_unknown_warning_makes_the_whole_explanation_english():
    verification = {"status": "valid", "warnings": ["Something new the verifier says."]}
    result = explain.explain_step(verification, lang="hi-IN")
    assert result == {"concise": "Correct. Both equations have the same real solution set.",
                      "detailed": "Correct. Both equations have the same real solution set. "
                                  "Note: Something new the verifier says.",
                      "lang": "en-IN"}


def test_without_lang_the_result_is_unchanged_english():
    result = explain.explain_step({"status": "invalid"})
    assert result == {"concise": "Not correct. Your equation does not have the same solutions as the previous one.",
                      "detailed": "Not correct. Your equation does not have the same solutions as the previous one."}


# ---- warnings from the verifier ----------------------------------------------------


@pytest.mark.parametrize("lang, note", [
    ("hi-IN", "ध्यान दें: यहाँ x का मान 0 नहीं हो सकता, क्योंकि समीकरण में x से भाग दिया गया है।"),
    ("kn-IN", "ಗಮನಿಸಿ: ಇಲ್ಲಿ x ಎಂಬುದು 0 ಆಗಿರಲು ಸಾಧ್ಯವಿಲ್ಲ, ಏಕೆಂದರೆ ಸಮೀಕರಣದಲ್ಲಿ x ಎಂಬುದರಿಂದ ಭಾಗಿಸಲಾಗಿದೆ."),
])
def test_zero_divisor_note_is_translated(lang, note):
    response = check({"previous_step": "1/x = 2", "current_step": "1 = 2x"}, lang)
    assert response["explanation"]["detailed"].endswith(note)


def test_zero_divisor_note_with_two_values_and_an_expression():
    verification = {"status": "valid", "warnings": ["x cannot be -1 or 1 here, because the equation divides by x**2 - 1."]}
    assert explain.explain_step(verification, lang="hi-IN")["detailed"].endswith(
        "ध्यान दें: यहाँ x का मान -1 या 1 नहीं हो सकता, क्योंकि समीकरण में x का वर्ग - 1 से भाग दिया गया है।")
    # English keeps the verifier's own text.
    assert explain.explain_step(verification)["detailed"].endswith(
        "Note: x cannot be -1 or 1 here, because the equation divides by x**2 - 1.")


# ---- parser errors -------------------------------------------------------------------

BAD_INPUTS = {
    "empty": "   ", "too_long": "x" * 201 + "=1", "too_deep": "(" * 32 + "x" + ")" * 32 + "=1",
    "number_too_large": "1234567890 = x", "unsupported_exponent": "x^20 = 2",
    "variable_exponent": "x^x = 2", "power_too_large": "(10^10)^10 = x",
    "bad_symbol": "3y = 6", "bad_number": "1.2.3 = x", "no_equals": "3x + 5",
    "many_equals": "3x = 5 = 2", "empty_side": "= 5", "missing_operand": "3x + = 5",
    "double_sign": "--3 = x", "adjacent": "2 3 = x", "unclosed": "2(x + 3 = 5",
    "extra_close": "2x) = 5", "empty_brackets": "() = 5", "ambiguous_division": "1/2x = 3",
    "ambiguous_exponent": "2^3x = 8", "unexpected": "x = *3",
}
MORE_BAD_INPUTS = ["3x # 5 = 2", "3x[2] = 1", "3,5x = 2", "3x + 5 = ", "3x = 5)", "x = 2^-1x"]


def test_bad_inputs_cover_every_error_kind():
    kinds = set()
    for text in BAD_INPUTS.values():
        with pytest.raises(ParseError) as caught:
            parse(text)
        kinds.add(caught.value.kind)
    assert kinds == set(ERROR_TEMPLATES)


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("text", list(BAD_INPUTS.values()) + MORE_BAD_INPUTS)
def test_parse_error_is_written_whole_in_the_language(lang, text):
    with pytest.raises(ParseError) as caught:
        parse(text)
    error = caught.value
    message = explain_i18n.parse_error_message(error, lang)
    assert message and SCRIPT[lang].search(message)
    # The student's own text and every number stay exactly as in English.
    template = ERROR_TEMPLATES[error.kind]
    for name in ("before", "upto"):
        if "{" + name + "}" in template and error.snippets[name]:
            assert error.snippets[name] in message, name
    assert Counter(NUMBER.findall(message)) == Counter(NUMBER.findall(error.message))
    assert not re.search(r"\b(?:after|start|the)\b", message)


def test_parse_error_detail_from_the_api():
    english = client.post("/api/check-step", json={"previous": "x = 1", "current": "3y = 6"})
    kannada = client.post("/api/check-step", json={"previous": "x = 1", "current": "3y = 6", "lang": "kn-IN"})
    assert english.json()["detail"] == ('The current equation is not valid algebra: I don\'t understand "y" '
                                        'after "3". Only the letter x can be used as the variable.')
    assert kannada.json()["detail"] == ('ಪ್ರಸ್ತುತ ಸಮೀಕರಣ ಸರಿಯಾದ ಬೀಜಗಣಿತವಲ್ಲ: "3" ನಂತರ ಇರುವ "y" ನನಗೆ ಅರ್ಥವಾಗಲಿಲ್ಲ. '
                                        'ಚರಾಕ್ಷರವಾಗಿ x ಅಕ್ಷರವನ್ನು ಮಾತ್ರ ಬಳಸಬಹುದು.')


def test_blank_equation_is_translated():
    response = client.post("/api/check-step", json={"previous": "  ", "current": "x = 1", "lang": "hi-IN"})
    assert response.status_code == 400
    assert response.json()["detail"] == "पिछला समीकरण खाली नहीं हो सकता।"


def test_unknown_hint_makes_the_error_english():
    error = ParseError("bad_symbol", 1, "3$", symbol="$", hint=" A new hint.")
    assert explain_i18n.parse_error_message(error, "hi-IN") is None
    assert explain_i18n.parse_error_message(error, "en-IN") == error.message


def test_explorer_errors_stay_english():
    """/api/parse-expression belongs to the explorer and is not changed."""
    response = client.post("/api/parse-expression", json={"expression": "3x +", "lang": "hi-IN"})
    assert response.status_code == 400
    assert response.json()["detail"].startswith("The expression equation is not valid algebra:")


# ---- speech words ----------------------------------------------------------------------


@pytest.mark.parametrize("lang, text, spoken", [
    ("hi-IN", "x = 10/3", "एक्स बराबर 10 बटा 3"),
    ("hi-IN", "-4", "ऋण 4"),
    ("hi-IN", "2x - 8", "2 एक्स घटा 8"),
    ("hi-IN", "x^2 + 1 = 5", "एक्स का वर्ग धन 1 बराबर 5"),
    ("hi-IN", "√5", "5 का वर्गमूल"),
    ("hi-IN", "3 × x", "3 गुणा एक्स"),
    ("hi-IN", "यह (x + 1) है।", "यह (एक्स धन 1) है।"),
    ("kn-IN", "x = 10/3", "ಎಕ್ಸ್ ಸಮ 10 ಭಾಗಿಸು 3"),
    ("kn-IN", "-4", "ಋಣ 4"),
    ("kn-IN", "2x - 8", "2 ಎಕ್ಸ್ ಕಳೆ 8"),
    ("kn-IN", "x^3", "ಎಕ್ಸ್ ಘನ"),
    ("kn-IN", "2√2", "2 ಗುಣಿಸು 2 ವರ್ಗಮೂಲ"),
    ("en-IN", "x^2 = 4", "x squared equals 4"),
])
def test_speakable_in_each_language(lang, text, spoken):
    assert speakable(text, lang) == spoken
