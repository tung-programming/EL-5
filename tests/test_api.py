"""API end-to-end tests.

Owner: Member 5
See plan.md §13
"""

from fastapi.testclient import TestClient

import app as api
from app import app


client = TestClient(app)


def test_health_endpoint_reports_ok():
	response = client.get("/api/health")

	assert response.status_code == 200
	payload = response.json()
	assert payload["status"] == "ok"
	assert payload["service"] == "algebra-step-checker"


def test_rules_endpoint_lists_supported_contracts():
	response = client.get("/api/rules")

	assert response.status_code == 200
	payload = response.json()
	assert "operations" in payload
	assert "mistake_labels" in payload
	assert "subtract" in payload["operations"]


def test_check_step_valid_case_uses_verifier_and_inference():
	response = client.post(
		"/api/check-step",
		json={"previous_equation": "3x + 5 = 14", "current_equation": "3x = 9"},
	)

	assert response.status_code == 200
	payload = response.json()
	assert payload["status"] == "valid"
	assert payload["mistake"] is None
	assert payload["inference"]["operation"] == "subtract"
	assert payload["explanation"]["concise"].startswith("Correct")


def test_check_step_invalid_case_reports_mistake_evidence():
	response = client.post(
		"/api/check-step",
		json={"previous_equation": "x + 3 = 7", "current_equation": "x = 5"},
	)

	assert response.status_code == 200
	payload = response.json()
	assert payload["status"] == "invalid"
	assert payload["mistake"] is not None
	assert payload["explanation"]["concise"].startswith("Not correct.")


def test_check_step_explanation_has_spoken_text_with_maths_in_words():
	response = client.post(
		"/api/check-step",
		json={"previous_equation": "x + 5 = 9", "current_equation": "x = 14"},
	)

	assert response.status_code == 200
	explanation = response.json()["explanation"]
	assert set(explanation) == {"concise", "detailed", "lang", "spoken"}
	assert explanation["lang"] == "en-IN"
	assert set(explanation["spoken"]) == {"concise", "detailed", "equation"}
	assert explanation["spoken"]["equation"] == "x equals 14"
	assert explanation["spoken"]["concise"].startswith("Not correct.")
	assert "x equals 4, but yours has x equals 14" in explanation["spoken"]["detailed"]
	assert "=" not in explanation["spoken"]["detailed"]


def test_check_step_valid_explanation_also_has_spoken_text():
	payload = client.post(
		"/api/check-step",
		json={"previous_equation": "3x + 5 = 14", "current_equation": "3x = 9"},
	).json()

	assert payload["explanation"]["spoken"]["concise"] == payload["explanation"]["concise"]


def test_parse_expression_returns_explorer_tree_for_equation():
	response = client.post(
		"/api/parse-expression",
		json={"expression": "2(x + 3) = 12"},
	)

	assert response.status_code == 200
	payload = response.json()
	assert payload["type"] == "Equation"
	assert payload["children"]
	assert payload["spoken_quick"]


def test_parse_expression_passes_real_parser_ast_to_explorer(monkeypatch):
	calls = []
	original_parse = api.parse

	def tracked_parse(text):
		calls.append(text)
		return original_parse(text)

	monkeypatch.setattr(api, "parse", tracked_parse)
	response = client.post("/api/parse-expression", json={"expression": "2(x + 3) = 10"})

	assert response.status_code == 200
	assert calls == ["2(x + 3) = 10"]
	tree = response.json()
	left, right = tree["children"]
	assert tree["type"] == "Equation"
	assert left["type"] == "Mul"
	assert left["children"][0]["type"] == "Number"
	assert left["children"][0]["value"] == "2"
	group = left["children"][1]
	assert group["type"] == "Group"
	assert group["spoken_quick"] == "Group containing x plus three"
	addition = group["children"][0]
	assert addition["type"] == "Add"
	assert [(node["type"], node["value"]) for node in addition["children"]] == [
		("Variable", "x"),
		("Number", "3"),
	]
	assert (right["type"], right["value"]) == ("Number", "10")


def test_parse_expression_returns_a_new_tree_for_a_different_expression():
	first = client.post("/api/parse-expression", json={"expression": "2(x + 3) = 10"}).json()
	second = client.post("/api/parse-expression", json={"expression": "3x + 5 = 14"}).json()

	assert first["children"][0]["type"] == "Mul"
	assert second["children"][0]["type"] == "Add"
	assert second["children"][0]["children"][0]["type"] == "Mul"
	assert second["children"][0]["children"][1]["value"] == "5"
	assert second["children"][1]["value"] == "14"


def test_parse_expression_reports_parser_errors_as_bad_requests():
	response = client.post("/api/parse-expression", json={"expression": "2x + = 10"})

	assert response.status_code == 400
	assert "missing" in response.json()["detail"].lower()


# ---- explorer language (docs/explorer_audit.md C1; added by Member 4) ----------


def _explorer_nodes(tree):
	yield tree
	for child in tree["children"]:
		yield from _explorer_nodes(child)


def test_parse_expression_defaults_to_english():
	default = client.post("/api/parse-expression", json={"expression": "3x + 5 = 14"}).json()
	explicit = client.post("/api/parse-expression", json={"expression": "3x + 5 = 14", "lang": "en-IN"}).json()

	assert default == explicit
	assert default["children"][0]["children"][0]["children"][0]["spoken_quick"] == "Coefficient 3"


def test_parse_expression_returns_hindi_and_kannada_with_the_same_ids():
	english = client.post("/api/parse-expression", json={"expression": "2(x + 3) = 12"}).json()
	for lang, script in (("hi-IN", "ऀ"), ("kn-IN", "ಀ")):
		response = client.post("/api/parse-expression", json={"expression": "2(x + 3) = 12", "lang": lang})
		assert response.status_code == 200
		tree = response.json()
		assert [n["id"] for n in _explorer_nodes(tree)] == [n["id"] for n in _explorer_nodes(english)]
		for node in _explorer_nodes(tree):
			assert any(script <= ch <= chr(ord(script) + 0x7F) for ch in node["spoken_quick"]), node


def test_parse_expression_rejects_an_unknown_language():
	response = client.post("/api/parse-expression", json={"expression": "3x + 5 = 14", "lang": "fr-FR"})

	assert response.status_code == 400
	assert "lang" in response.json()["detail"]


def test_required_invalid_step_is_decided_by_verifier():
	response = client.post(
		"/api/check-step",
		json={"previous_equation": "3x + 5 = 14", "current_equation": "3x = 10"},
	)

	assert response.status_code == 200
	result = response.json()
	assert result["status"] == "invalid"
	assert result["mistake"] == {
		"label": "arithmetic_error",
		"expected": "9",
		"got": "10",
		"location": "right_side",
		"operation": "subtract",
		"operand": "5",
		"before": "14",
	}


def test_check_step_answers_in_hindi_and_kannada():
	for lang, verdict, step in (("hi-IN", "गलत।", "एक्स बराबर 5"), ("kn-IN", "ತಪ್ಪು.", "ಎಕ್ಸ್ ಸಮ 5")):
		payload = client.post(
			"/api/check-step",
			json={"previous_equation": "x + 3 = 7", "current_equation": "x = 5", "lang": lang},
		).json()

		assert payload["status"] == "invalid"
		assert payload["mistake"]["label"] == "arithmetic_error"
		assert payload["explanation"]["lang"] == lang
		assert payload["explanation"]["concise"].startswith(verdict)
		assert payload["explanation"]["spoken"]["equation"] == step


def test_check_step_language_does_not_change_the_verdict():
	english = client.post("/api/check-step", json={"previous": "x^2 = 4", "current": "x = 2"}).json()
	for lang in ("hi-IN", "kn-IN"):
		other = client.post("/api/check-step", json={"previous": "x^2 = 4", "current": "x = 2", "lang": lang}).json()
		assert {k: other[k] for k in ("status", "inference", "mistake")} == \
			{k: english[k] for k in ("status", "inference", "mistake")}


def test_check_step_rejects_an_unknown_language():
	response = client.post("/api/check-step", json={"previous": "x = 1", "current": "x = 1", "lang": "fr-FR"})

	assert response.status_code == 400
	assert "en-IN, hi-IN, kn-IN" in response.json()["detail"]


def test_parse_errors_are_in_the_chosen_language():
	english = client.post("/api/check-step", json={"previous": "3x + 5", "current": "x = 3"})
	hindi = client.post("/api/check-step", json={"previous": "3x + 5", "current": "x = 3", "lang": "hi-IN"})

	assert english.status_code == hindi.status_code == 400
	assert english.json()["detail"] == (
		"The previous equation is not valid algebra: There is no equals sign. An equation needs exactly one.")
	assert hindi.json()["detail"].startswith("पिछला समीकरण सही बीजगणित नहीं है: बराबर का चिह्न नहीं है।")
