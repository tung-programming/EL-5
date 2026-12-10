"""Exact English explanation wording, from the commit named in the golden file.

Valid and unknown wording dates from d17df37. Wrong-step (invalid) wording was
rewritten for listening in dec9.md §1: "Not correct." first, then the fix with
the numbers, in at most 3 short sentences. After an intended wording change,
regenerate the golden file with:

    EXPLAIN_GOLDEN_UPDATE=1 python -m pytest tests/test_explain_golden.py

and review the diff by hand: only the entries you meant to change may move.
"""

import csv
import json
import os
from pathlib import Path

import pytest
import httpx
from fastapi.testclient import TestClient

from app import app
from engine import explain


HERE = Path(__file__).parent
GOLDEN_PATH = HERE / "golden/explanations_en.json"
GOLDEN = json.loads(GOLDEN_PATH.read_text(encoding="utf-8"))
UPDATE = os.environ.get("EXPLAIN_GOLDEN_UPDATE") == "1"
with (HERE / "cases.csv").open(encoding="utf-8", newline="") as stream:
    CASES = {row["case_id"]: row for row in csv.DictReader(stream)}


@pytest.fixture(autouse=True)
def offline_english_baseline(monkeypatch):
    def unexpected_connection(*args, **kwargs):
        pytest.fail("The English explanation baseline attempted a network connection")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unexpected_connection)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", unexpected_connection)


@pytest.fixture(scope="module", autouse=True)
def write_golden_after_update():
    """With EXPLAIN_GOLDEN_UPDATE=1, the tests below record instead of compare."""
    yield
    if UPDATE:
        GOLDEN_PATH.write_text(json.dumps(GOLDEN, indent=2, ensure_ascii=False) + "\n",
                               encoding="utf-8")


def _check(actual, stored, store):
    if UPDATE:
        store(actual)
    else:
        assert actual == stored


@pytest.mark.parametrize("case_id", GOLDEN["cases"])
def test_default_api_explanation(case_id):
    case = CASES[case_id]
    with TestClient(app) as client:
        response = client.post("/api/check-step", json={
            "previous": case["previous_step"], "current": case["current_step"],
        })
    response.raise_for_status()
    explanation = response.json()["explanation"]
    actual = {key: explanation[key] for key in ("concise", "detailed")}
    _check(actual, GOLDEN["cases"][case_id], lambda value: GOLDEN["cases"].__setitem__(case_id, value))


@pytest.mark.parametrize("fixture", GOLDEN["fixtures"], ids=lambda row: row["test"])
def test_english_explanation_fixture(fixture):
    function = getattr(explain, fixture["function"])
    actual = function(**fixture["arguments"])
    _check(actual, fixture["expected"], lambda value: fixture.__setitem__("expected", value))
