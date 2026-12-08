"""Exact English wording from d17df37, captured before catalog work."""

import csv
import json
from pathlib import Path

import pytest
import httpx
from fastapi.testclient import TestClient

from app import app
from engine import explain


HERE = Path(__file__).parent
GOLDEN = json.loads((HERE / "golden/explanations_en.json").read_text(encoding="utf-8"))
with (HERE / "cases.csv").open(encoding="utf-8", newline="") as stream:
    CASES = {row["case_id"]: row for row in csv.DictReader(stream)}


@pytest.fixture(autouse=True)
def offline_english_baseline(monkeypatch):
    def unexpected_connection(*args, **kwargs):
        pytest.fail("The English explanation baseline attempted a network connection")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", unexpected_connection)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", unexpected_connection)


@pytest.mark.parametrize("case_id", GOLDEN["cases"])
def test_default_api_explanation(case_id):
    case = CASES[case_id]
    with TestClient(app) as client:
        response = client.post("/api/check-step", json={
            "previous": case["previous_step"], "current": case["current_step"],
        })
    response.raise_for_status()
    explanation = response.json()["explanation"]
    assert {key: explanation[key] for key in ("concise", "detailed")} == GOLDEN["cases"][case_id]


@pytest.mark.parametrize("fixture", GOLDEN["fixtures"], ids=lambda row: row["test"])
def test_english_explanation_fixture(fixture):
    function = getattr(explain, fixture["function"])
    actual = function(**fixture["arguments"])
    assert actual == fixture["expected"]
