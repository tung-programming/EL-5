"""Tests for the phrase tags behind dynamic highlighting.

Owner: Member 4
engine/marks.py, and the "spoken_runs" that engine/explore.py,
engine/explore_i18n.py and app.py put on every explorer node.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

import app as app_module
from engine.explore import build_explorer_tree
from engine.explore_i18n import LANGUAGES, localize_tree
from engine.marks import CLOSE, OPEN, SEP, cap, drop_prefix, first_word, mark, op, plain, to_runs
from tests.explorer_fixtures import FIXTURES

FIELDS = ("quick", "detailed", "context")
MARKERS = (OPEN, SEP, CLOSE)


def nodes(tree):
    yield tree
    for child in tree["children"]:
        yield from nodes(child)


def find(tree, node_id):
    return next(n for n in nodes(tree) if n["id"] == node_id)


def runs_for(text_runs, words):
    """The target stacks of every run whose text contains `words`."""
    return [targets for text, targets in text_runs if words in text]


# ---- engine/marks.py ---------------------------------------------------------


def test_unmarked_text_is_one_run_with_no_target():
    assert to_runs("Equation") == ("Equation", [["Equation", []]])
    assert to_runs("") == ("", [])


def test_nested_marks_give_outer_to_inner_targets():
    text = "It is " + mark("a", "the group " + mark("b", "x") + " " + op("c", "plus") + " 3")
    assert to_runs(text) == (
        "It is the group x plus 3",
        [
            ["It is ", []],
            ["the group ", ["a"]],
            ["x", ["a", "b"]],
            [" ", ["a"]],
            ["plus", ["a", "op:c"]],
            [" 3", ["a"]],
        ],
    )


def test_the_same_target_twice_in_a_row_is_listed_once():
    assert to_runs(mark("a", mark("a", "x")))[1] == [["x", ["a"]]]


def test_empty_text_or_no_target_adds_no_mark():
    assert mark("a", "") == "" and mark(None, "x") == "x" and op(None, "x") == "x"


@pytest.mark.parametrize("bad", [OPEN + "a", OPEN + "a" + SEP + "x", "x" + CLOSE, SEP])
def test_unbalanced_marks_are_rejected(bad):
    with pytest.raises(ValueError):
        to_runs(bad)


def test_string_helpers_see_only_the_spoken_text():
    text = mark("n1", "negative " + mark("n2", "3"))
    assert cap(text) == mark("n1", "Negative " + mark("n2", "3"))
    assert first_word(text) == "negative"
    assert plain(drop_prefix(mark("g", "the group " + mark("x", "x")), "the ")) == "group x"
    assert to_runs(drop_prefix(mark("g", "the group " + mark("x", "x")), "the "))[1] == [
        ["group ", ["g"]],
        ["x", ["g", "x"]],
    ]
    with pytest.raises(ValueError):
        drop_prefix("a group", "the ")


# ---- runs on every node --------------------------------------------------------


def english(name):
    return build_explorer_tree(FIXTURES[name][1])


ALL_TREES = [(name, "en-IN") for name in FIXTURES] + [
    (name, lang) for name in FIXTURES for lang in LANGUAGES
]


@pytest.mark.parametrize("name,lang", ALL_TREES)
def test_runs_join_to_the_spoken_text_and_name_real_nodes(name, lang):
    tree = english(name) if lang == "en-IN" else localize_tree(english(name), lang)
    ids = {n["id"] for n in nodes(tree)}
    for node in nodes(tree):
        for field in FIELDS:
            text = node["spoken_" + field]
            runs = node["spoken_runs"][field]
            assert "".join(t for t, _ in runs) == text
            assert not any(m in text for m in MARKERS)
            for t, targets in runs:
                assert t
                for target in targets:
                    assert target.removeprefix("op:") in ids, (node["id"], field, target)


def test_whole_equation_tags_each_side_and_the_equals_sign():
    root = english("2(x+3)=12")
    runs = root["spoken_runs"]["detailed"]
    assert runs_for(runs, "has the same value as") == [["op:n0"]]
    assert runs_for(runs, "the left side, ") == [["n0.0"]]
    assert runs_for(runs, "the right side, 12") == [["n0.1"]]
    assert runs_for(runs, "the group ") == [["n0.0", "n0.0.1"]]
    assert runs_for(runs, "times") == [["n0.0", "op:n0.0"]]
    assert ["n0.0", "n0.0.0"] in [targets for text, targets in runs if text == "2"]


def test_explaining_the_group_tags_its_inner_parts_and_its_multiplier():
    group = find(english("2(x+3)=12"), "n0.0.1")
    runs = group["spoken_runs"]["detailed"]
    assert ["n0.0.1.0", "n0.0.1.0.0"] in [targets for text, targets in runs if text == "x"]
    assert runs_for(runs, "multiplied by") == [["op:n0.0"]]
    assert runs_for(runs, "the multiplier 2") == [["n0.0.0"]]


def test_coefficient_text_tags_the_variable_it_multiplies():
    coefficient = find(english("3x+5=14"), "n0.0.0.0")
    assert [["n0.0.0.1"]] in [
        [targets] for text, targets in coefficient["spoken_runs"]["detailed"] if text == "x"
    ]


@pytest.mark.parametrize("lang", LANGUAGES)
def test_translated_operator_words_are_tagged_with_their_operator(lang):
    root = localize_tree(english("2(x+3)=12"), lang)
    targets = [t for _, stack in root["spoken_runs"]["detailed"] for t in stack]
    assert "op:n0.0.1.0" in targets  # the "plus" inside the group
    assert "n0.0.1" in targets and "n0.1" in targets


def test_the_api_group_name_tags_the_group_content():
    client = TestClient(app_module.app)
    tree = client.post("/api/parse-expression", json={"expression": "2(x + 3) = 12"}).json()
    group = find(tree, "n0.0.1")
    assert group["spoken_quick"] == "Group containing x plus three"
    assert group["spoken_runs"]["quick"] == [["Group containing ", []], ["x plus three", ["n0.0.1.0"]]]
    for node in nodes(tree):
        for field in FIELDS:
            assert "".join(t for t, _ in node["spoken_runs"][field]) == node["spoken_" + field]
