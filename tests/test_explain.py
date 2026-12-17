"""Phase 1 explanation tests; these do not perform verification."""

from engine.explain import build_explanation, explain_step
from engine.verifier import VerificationResult


def test_valid_explanation_without_inference():
    result = build_explanation("valid")

    expected = "Correct. Both equations have the same real solution set."
    assert result == {"concise": expected, "detailed": expected}


def test_valid_explanation_uses_supplied_verified_inference():
    result = build_explanation(
        "valid",
        verification={"status": "valid"},
        inference={
            "operation": "subtract",
            "operand": 5,
            "applied_to": "both sides",
        },
    )

    expected = "Correct. You subtracted 5 from both sides."
    assert result["concise"] == expected
    # Phase 2: the detailed level adds why the step works.
    assert result["detailed"].startswith(expected + " ")
    assert "balanced" in result["detailed"]


def test_invalid_explanation_without_mistake_classification():
    result = build_explanation("invalid")

    expected = "Not correct. Your equation does not have the same solutions as the previous one."
    assert result == {"concise": expected, "detailed": expected}
    assert "error" not in result["concise"]


def test_invalid_explanation_uses_only_verified_solution_values():
    verification = VerificationResult(
        status="invalid",
        previous_solutions="{3}",
        current_solutions="{10/3}",
        reason="different exact sets",
    )

    result = build_explanation("invalid", verification=verification)

    assert result["concise"] == "Not correct. The previous equation has x = 3, but yours has x = 10/3."
    assert "FiniteSet" not in result["concise"]


def test_unverified_solution_values_are_not_included():
    result = build_explanation(
        "invalid",
        verification={"previous_solutions": "{3}", "current_solutions": "{7}"},
    )

    assert "x = 3" not in result["concise"]
    assert "x = 7" not in result["concise"]


def test_unknown_fallback_is_safe():
    result = build_explanation("unknown")

    expected = "I cannot determine whether this step is correct."
    assert result == {"concise": expected, "detailed": expected}


def test_missing_optional_fields_use_safe_fallbacks():
    valid = build_explanation("valid", inference={})
    invalid = build_explanation("invalid", verification={"status": "invalid"})

    assert valid["concise"] == "Correct. Both equations have the same real solution set."
    assert "does not have the same solutions" in invalid["concise"]


def test_inference_inconsistent_with_verification_is_not_used():
    result = build_explanation(
        "valid",
        verification={"status": "invalid"},
        inference={
            "operation": "subtract",
            "operand": 5,
            "applied_to": "both sides",
        },
    )

    assert result["concise"] == "Correct. Both equations have the same real solution set."
    assert "subtracted" not in result["concise"]


def test_unsupported_operation_is_not_invented():
    result = build_explanation(
        "valid",
        inference={
            "operation": "complete_the_square",
            "operand": "x",
            "applied_to": "both sides",
        },
    )

    assert result["concise"] == "Correct. Both equations have the same real solution set."
    assert "square" not in result["concise"]


def test_zero_multiplier_or_divisor_is_not_described_as_valid():
    for operation in ("multiply", "divide"):
        result = build_explanation(
            "valid",
            inference={
                "operation": operation,
                "operand": 0,
                "applied_to": "both sides",
            },
        )

        assert result["concise"] == "Correct. Both equations have the same real solution set."
        assert "by 0" not in result["concise"]


def test_invalid_mistake_data_does_not_trigger_phase_two_template():
    result = build_explanation(
        "invalid",
        mistake={"label": "lost_solution"},
    )

    assert "lost a solution" not in result["concise"]
    assert "does not have the same solutions" in result["concise"]


def test_shared_response_has_concise_and_detailed_strings():
    result = build_explanation("unknown")

    assert list(result) == ["concise", "detailed"]
    assert isinstance(result["concise"], str)
    assert isinstance(result["detailed"], str)
    assert result["detailed"] == result["concise"]


def test_explain_step_adapts_valid_verification_result():
    verification = VerificationResult(
        status="valid",
        previous_solutions="{3}",
        current_solutions="{3}",
        reason="same set",
    )

    result = explain_step(verification)

    assert result["concise"] == "Correct. Both equations have the same real solution set."


def test_explain_step_adapts_invalid_verification_result():
    verification = VerificationResult(
        status="invalid",
        previous_solutions="{3}",
        current_solutions="{10/3}",
        reason="different sets",
    )

    result = explain_step(verification)

    assert result["concise"] == "Not correct. The previous equation has x = 3, but yours has x = 10/3."


def test_explain_step_adapts_unknown_verification_result():
    verification = VerificationResult(
        status="unknown",
        previous_solutions="unknown",
        current_solutions="unknown",
        reason="out of scope",
    )

    assert explain_step(verification) == build_explanation("unknown")


def test_explain_step_accepts_status_dictionary():
    assert explain_step({"status": "valid"}) == build_explanation("valid")
    assert explain_step({"status": "invalid"}) == build_explanation("invalid")


def test_explain_step_handles_missing_or_unsupported_verification():
    assert explain_step(None) == build_explanation("unknown")
    assert explain_step({"status": "not-a-status"}) == build_explanation("unknown")


def test_explain_step_accepts_inference_none():
    verification = VerificationResult(
        status="valid",
        previous_solutions="{3}",
        current_solutions="{3}",
        reason="same set",
    )

    assert explain_step(verification, inference=None) == build_explanation(
        "valid", verification=verification
    )


def test_explain_step_matches_build_explanation_for_equivalent_inputs():
    verification = {"status": "valid"}
    inference = {
        "operation": "subtract",
        "operand": "5",
        "applied_to": "both_sides",
    }

    adapted = explain_step(verification, inference, mistake=None)
    direct = build_explanation("valid", verification, inference, mistake=None)

    assert adapted == direct


# ---- Phase 2 templates ----------------------------------------------------------

from engine.parser import parse
from engine.verifier import verify_step
from engine.infer import infer_operation
from engine.mistakes import detect_mistake


def _explain(previous, current):
    old, new = parse(previous), parse(current)
    verification = verify_step(old, new)
    inference = infer_operation(old, new)
    mistake = detect_mistake(old, new, inference, verification)
    return explain_step(verification, inference, mistake)


def test_arithmetic_error_names_the_operation_and_numbers():
    result = _explain("3x = 9", "x = 2")
    assert result["concise"] == "Not correct. Dividing both sides by 3 was right, but 9 divided by 3 is 3, not 2."
    assert "Only the arithmetic on the right side needs fixing." in result["detailed"]
    assert "The previous equation has x = 3, but yours has x = 2." in result["detailed"]


def test_one_side_only_says_which_side_was_missed():
    concise = _explain("3x + 5 = 14", "3x = 14")["concise"]
    assert concise == ("Not correct. You subtracted 5 from the left side but not the right. "
                       "The right side should be 14 minus 5, which is 9.")


def test_sign_error_points_at_the_sign():
    result = _explain("x + 5 = 9", "x = 14")
    assert result["concise"] == ("Not correct. Check the sign. You subtracted 5 on the left, "
                                 "so the right side is 9 minus 5, which is 4, not 14.")
    assert "It looks like you added 5 on the right instead." in result["detailed"]


def test_wrong_inverse_op_names_both_operations():
    concise = _explain("2x = 8", "x = 6")["concise"]
    assert concise == ("Not correct. You divided the left side by 2, but subtracted 2 on the right. "
                       "The right side should be 8 divided by 2, which is 4.")


def test_structural_mistakes_show_the_correct_form():
    assert "should be 2x + 6, not 2x + 3" in _explain("2(x + 3) = 10", "2x + 3 = 10")["concise"]
    assert "should be 5x, not 6x" in _explain("2x + 3x = 20", "6x = 20")["concise"]
    assert "x squared + 2x + 1, not x squared + 1" in _explain("(x + 1)^2 = 9", "x^2 + 1 = 9")["concise"]


def test_solution_mistakes_name_the_solution():
    assert _explain("x^2 = x", "x = 1")["concise"] == \
        "Not correct. You divided by x, which could be zero, so you lost x = 0."
    assert _explain("x^2 = 4", "x = 2")["concise"] == (
        "Not correct. You lost a solution. The previous equation has x = -2 or x = 2, but yours has x = 2.")
    assert _explain("x = 2", "x^2 = 4")["concise"] == (
        "Not correct. Your equation now has an extra solution. The previous equation has x = 2, but yours has x = -2 or x = 2.")


def test_valid_rewrites_swaps_and_combined_steps():
    assert _explain("2(x + 3) = 10", "2x + 6 = 10")["concise"] == \
        "Correct. You expanded the brackets on the left side."
    assert _explain("x + 2 = 5", "5 = x + 2")["concise"] == "Correct. You swapped the two sides."
    assert _explain("5x + 2 = 3x + 8", "2x = 6")["concise"] == "Correct. You subtracted 3x + 2 from both sides."
    assert _explain("x + 2 = 5", "2x = 6")["concise"] == "Correct. You did the same steps to both sides."


def test_zero_divisor_warning_is_in_the_detailed_text_only():
    result = _explain("1/x = 2", "1 = 2x")
    assert "cannot be 0" not in result["concise"]
    assert "Note: x cannot be 0 here, because the equation divides by x." in result["detailed"]


def test_mistake_without_operation_evidence_still_gives_the_numbers():
    result = build_explanation("invalid", mistake={
        "label": "arithmetic_error", "expected": "9", "got": "10", "location": "right_side"})
    assert result["concise"] == "Not correct. Check your arithmetic: the right side should be 9, not 10."


# ---- Wrong steps are short and clear when heard (dec9.md §1) ----------------------

import csv
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import app
from engine import explain
from engine.explain import _math

_HERE = Path(__file__).parent
with (_HERE / "cases.csv").open(encoding="utf-8", newline="") as _stream:
    _CASES = list(csv.DictReader(_stream))
_FIXTURES = json.loads((_HERE / "golden/explanations_en.json").read_text(encoding="utf-8"))["fixtures"]
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _api_invalid_results():
    client = TestClient(app)
    for case in _CASES:
        data = client.post("/api/check-step", json={
            "previous": case["previous_step"], "current": case["current_step"]}).json()
        if data["status"] == "invalid":
            # The response has no solution sets; the verifier gives them.
            verification = verify_step(parse(case["previous_step"]), parse(case["current_step"]))
            yield case["case_id"], data["explanation"], data["mistake"], vars(verification)


def _fixture_invalid_results():
    for row in _FIXTURES:
        result = getattr(explain, row["function"])(**row["arguments"])
        status = row["arguments"].get("status") or (row["arguments"].get("verification") or {}).get("status")
        if status == "invalid":
            yield row["test"], result, row["arguments"].get("mistake"), row["arguments"].get("verification")


_INVALID = list(_api_invalid_results()) + list(_fixture_invalid_results())


def test_every_wrong_step_case_is_covered():
    assert sum(1 for c in _CASES if c["expected_status"] == "invalid") <= len(_INVALID)
    assert len(_CASES) == 47


def _sentences(text):
    return len(re.findall(r"[.!?](?=\s|$)", text))


def _words(text):
    """Written words: "+" and "=" are not counted, numbers and "2x" are."""
    return len([t for t in text.split() if re.search(r"[A-Za-z0-9]", t)])


@pytest.mark.parametrize("name, explanation, mistake, verification", _INVALID, ids=[r[0] for r in _INVALID])
def test_wrong_step_concise_is_short_and_starts_with_the_verdict(name, explanation, mistake, verification):
    concise = explanation["concise"]
    assert concise.startswith("Not correct. ")
    assert _sentences(concise) <= 3, concise
    assert _words(concise) <= 28, concise
    assert "solution sets" not in concise
    assert "solution sets" not in explanation["detailed"]
    assert explanation["detailed"].startswith(concise)


_SET_LABELS = {"lost_solution", "extra_solution", "divide_by_variable"}


@pytest.mark.parametrize("name, explanation, mistake, verification", _INVALID, ids=[r[0] for r in _INVALID])
def test_wrong_step_numbers_come_from_the_mistake_evidence(name, explanation, mistake, verification):
    concise = explanation["concise"]
    evidence = [
        str(source.get(key) or "")
        for source in (mistake or {}, verification or {})
        for key in ("expected", "got", "operand", "before", "previous_solutions", "current_solutions")
    ]
    allowed = {n for text in evidence for n in _NUMBER.findall(text)}
    assert set(_NUMBER.findall(concise)) <= allowed, concise

    if not mistake or not isinstance(mistake.get("expected"), str):
        return
    label = mistake["label"]
    if label in _SET_LABELS:
        return  # those name solutions, checked by the line above
    assert _math(mistake["expected"]) in concise, concise
    # wrong_inverse_op drops "not 6" to stay short; the student can see their answer.
    if label != "wrong_inverse_op":
        assert _math(mistake["got"]) in concise, concise
