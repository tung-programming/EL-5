"""Hindi and Kannada explorer text (engine/explore_i18n.py).

Owner: Member 4. One test per problem in docs/explorer_audit.md section B, plus
golden files of the full text for 12 equations. After an intended wording
change, regenerate them with:

    EXPLORER_GOLDEN_UPDATE=1 python -m pytest tests/test_explore_i18n.py

and review the diff (ideally with the native-speaker reviewer, B10).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

import pytest

from engine.explore import build_explorer_tree
from engine.explore_i18n import LANGUAGES, localize_tree
from engine.parser import parse

HERE = Path(__file__).parent
GOLDEN = {lang: HERE / "golden" / f"explorer_{lang.split('-')[0]}.json" for lang in LANGUAGES}

EQUATIONS = [
    "3x + 5 = 14",
    "2(x + 3) = 12",
    "x^2 - 4 = 0",
    "(x+1)/2 = 3",
    "-3x = 6",
    "2(3(x+1)+4) = 30",
    "3(2x - 4) + 5(x + 1) = 7x - 3",
    "(x+1)/2 + (x-3)/4 = 5",
    "x^2 - 5x + 6 = 0",
    "-2(x - 3)^2 + 4 = -14",
    "3x^2 = 27",
    "x/4 = 2.5",
]
SCRIPT = {"hi-IN": re.compile(r"[ऀ-ॿ]"), "kn-IN": re.compile(r"[ಀ-೿]")}
FIELDS = ("spoken_quick", "spoken_detailed", "spoken_context")
WHOLE = {"hi-IN": "पूरे", "kn-IN": "ಇಡೀ"}
MINUS = {"hi-IN": "ऋण", "kn-IN": "ಋಣ"}


def english(equation: str) -> dict:
    return build_explorer_tree(parse(equation).to_dict())


def nodes(tree: dict):
    yield tree
    for child in tree["children"]:
        yield from nodes(child)


def find(tree: dict, node_id: str) -> dict:
    return next(n for n in nodes(tree) if n["id"] == node_id)


def side_of(node_id: str) -> str:
    return "left" if node_id.startswith("n0.0") else "right"


@pytest.fixture(scope="module")
def trees():
    return {
        (eq, lang): localize_tree(english(eq), lang) for eq in EQUATIONS for lang in LANGUAGES
    }


# ---- the tree itself is unchanged ---------------------------------------------


@pytest.mark.parametrize("equation", EQUATIONS)
@pytest.mark.parametrize("lang", LANGUAGES)
def test_same_ids_roles_and_shape_as_english(trees, equation, lang):
    """Switching language must not move the student's place."""
    def skeleton(tree):
        return [(n["id"], n["type"], n["role"], n["value"], len(n["children"])) for n in nodes(tree)]

    assert skeleton(trees[equation, lang]) == skeleton(english(equation))


@pytest.mark.parametrize("equation", EQUATIONS)
@pytest.mark.parametrize("lang", LANGUAGES)
def test_every_text_is_present_in_its_script_and_has_no_english(trees, equation, lang):
    for node in nodes(trees[equation, lang]):
        for field in FIELDS:
            text = node[field]
            assert text and SCRIPT[lang].search(text), (node["id"], field, text)
            assert not re.search(r"[A-Za-z{}]|None", text), (node["id"], field, text)


def test_input_tree_is_not_modified():
    tree = english("3x + 5 = 14")
    before = json.dumps(tree, sort_keys=True)
    localize_tree(tree, "hi-IN")
    assert json.dumps(tree, sort_keys=True) == before


def test_unsupported_language_is_rejected():
    with pytest.raises(ValueError, match="Unsupported explorer language"):
        localize_tree(english("3x + 5 = 14"), "ta-IN")


# ---- B1: each role keeps its own explanation ----------------------------------


@pytest.mark.parametrize("lang, word", [("hi-IN", "गुणांक"), ("kn-IN", "ಸಹಗುಣಕ")])
def test_coefficient_is_explained_as_a_coefficient(trees, lang, word):
    three = find(trees["3x + 5 = 14", lang], "n0.0.0.0")
    assert three["role"] == "coefficient"
    assert three["spoken_quick"] == f"{word} 3"
    assert word in three["spoken_detailed"] and "3" in three["spoken_detailed"]


@pytest.mark.parametrize("lang, bracket", [("hi-IN", "कोष्ठक"), ("kn-IN", "ಆವರಣ")])
def test_group_multiplier_multiplies_every_part_inside_the_brackets(trees, lang, bracket):
    two = find(trees["2(x + 3) = 12", lang], "n0.0.0")
    assert two["role"] == "group_multiplier"
    assert bracket in two["spoken_detailed"] and WHOLE[lang] in two["spoken_detailed"]


@pytest.mark.parametrize("lang, itself, square", [("hi-IN", "खुद से", "वर्ग"), ("kn-IN", "ಅದರಿಂದಲೇ", "ವರ್ಗ")])
def test_exponent_two_means_multiplied_by_itself(trees, lang, itself, square):
    tree = trees["x^2 - 4 = 0", lang]
    power, exponent = find(tree, "n0.0.0"), find(tree, "n0.0.0.1")
    assert exponent["role"] == "exponent" and itself in exponent["spoken_detailed"]
    assert power["role"] == "power" and square in power["spoken_detailed"]


# ---- B2: "whole" only next to a bracket ---------------------------------------


@pytest.mark.parametrize("lang", LANGUAGES)
def test_whole_is_said_only_when_a_bracket_is_involved(trees, lang):
    for equation in ("3x + 5 = 14", "-3x = 6", "x^2 - 5x + 6 = 0", "3x^2 = 27"):
        for node in nodes(trees[equation, lang]):
            for field in FIELDS:
                assert WHOLE[lang] not in node[field], (equation, node["id"], field)


# ---- B3: quick text names the value -------------------------------------------


@pytest.mark.parametrize("lang, word", [("hi-IN", "गुणांक"), ("kn-IN", "ಸಹಗುಣಕ")])
def test_negative_coefficient_quick_text_includes_its_number(trees, lang, word):
    coefficient = find(trees["-3x = 6", lang], "n0.0.0")
    assert coefficient["role"] == "coefficient"
    assert coefficient["spoken_quick"] == f"{word} {MINUS[lang]} 3"


@pytest.mark.parametrize("lang", LANGUAGES)
def test_a_side_that_is_one_number_says_the_number(trees, lang):
    assert trees["-2(x - 3)^2 + 4 = -14", lang]["children"][1]["spoken_quick"].endswith(
        f"{MINUS[lang]} 14"
    )
    assert trees["3x + 5 = 14", lang]["children"][1]["spoken_quick"].endswith(" 14")


# ---- B4: negative numbers are "minus n" ---------------------------------------


@pytest.mark.parametrize("equation", EQUATIONS)
def test_negative_numbers_are_read_as_minus_not_opposite(trees, equation):
    for node in nodes(trees[equation, "hi-IN"]):
        for field in FIELDS:
            assert "विपरीत" not in node[field]
    for node in nodes(trees[equation, "kn-IN"]):
        for field in FIELDS:
            assert "ವಿರುದ್ಧ" not in node[field]


# ---- B5: brackets are spoken ---------------------------------------------------


@pytest.mark.parametrize("lang, opens, closes", [
    ("hi-IN", "कोष्ठक शुरू", "कोष्ठक समाप्त"),
    ("kn-IN", "ಆವರಣ ಪ್ರಾರಂಭ", "ಆವರಣ ಅಂತ್ಯ"),
])
def test_nested_brackets_open_and_close_in_order(trees, lang, opens, closes):
    text = trees["2(3(x+1)+4) = 30", lang]["spoken_detailed"]
    marks = re.findall(f"{opens}|{closes}", text)
    assert marks == [opens, opens, closes, closes]


# ---- B6: I and C say different things, and C gives the side --------------------


@pytest.mark.parametrize("equation", EQUATIONS)
@pytest.mark.parametrize("lang", LANGUAGES)
def test_detailed_and_context_differ(trees, equation, lang):
    for node in nodes(trees[equation, lang]):
        detailed, context = node["spoken_detailed"], node["spoken_context"]
        assert detailed != context and not detailed.endswith(context), node["id"]


@pytest.mark.parametrize("lang, left, right", [
    ("hi-IN", "बाएँ पक्ष", "दाएँ पक्ष"),
    ("kn-IN", "ಎಡಭಾಗ", "ಬಲಭಾಗ"),
])
def test_context_says_which_side_of_the_equation(trees, lang, left, right):
    tree = trees["3x + 5 = 14", lang]
    for node_id in ("n0.0.1", "n0.0.0.1"):  # the constant 5 and the variable x
        assert left in find(tree, node_id)["spoken_context"]
    tree = trees["-2(x - 3)^2 + 4 = -14", lang]
    assert right in find(tree, "n0.1.0")["spoken_context"]


# ---- B7: the whole equation reads as a sentence --------------------------------


@pytest.mark.parametrize("lang, phrase", [
    ("hi-IN", "बायाँ पक्ष, 3 एक्स धन 5, और दायाँ पक्ष, 14,"),
    ("kn-IN", "ಎಡಭಾಗ, 3 ಎಕ್ಸ್ ಕೂಡಿಸು 5, ಮತ್ತು ಬಲಭಾಗ, 14,"),
])
def test_whole_equation_names_both_sides(trees, lang, phrase):
    assert phrase in trees["3x + 5 = 14", lang]["spoken_detailed"]


# ---- B8: the variable's own name -----------------------------------------------


@pytest.mark.parametrize("lang, y", [("hi-IN", "वाई"), ("kn-IN", "ವೈ")])
def test_variable_is_read_by_its_own_name(lang, y):
    def leaf(type_, value, start):
        return {"type": type_, "value": value, "children": [], "span": [start, start + 1]}

    ast = {"type": "Equation", "children": [leaf("Variable", "y", 0), leaf("Number", "4", 2)],
           "span": [0, 3]}
    tree = localize_tree(build_explorer_tree(ast), lang)
    assert tree["children"][0]["spoken_quick"].endswith(y)
    assert y in tree["spoken_detailed"]


# ---- golden files ---------------------------------------------------------------


def _golden_payload(trees, lang):
    return {
        equation: {
            n["id"]: {field: n[field] for field in FIELDS} for n in nodes(trees[equation, lang])
        }
        for equation in EQUATIONS
    }


@pytest.mark.parametrize("lang", LANGUAGES)
def test_golden_text(trees, lang):
    actual = _golden_payload(trees, lang)
    path = GOLDEN[lang]
    if os.environ.get("EXPLORER_GOLDEN_UPDATE") == "1":
        path.write_text(json.dumps(actual, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    expected = json.loads(path.read_text(encoding="utf-8"))
    assert actual == expected
