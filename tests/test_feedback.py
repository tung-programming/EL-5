"""Feedback tests always use a private, temporary database."""
import csv
import io
from contextlib import closing
from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app import app
from feedback import api
from feedback.export import export
from feedback.storage import connect
from feedback.summary import summary


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("ALGEBRA_FEEDBACK_DB", str(tmp_path / "test.sqlite3"))
    api.recent.clear()
    yield
    api.recent.clear()


client = TestClient(app)


def payload(**fields):
    return dict({
        "feedback_id": str(uuid4()), "explanation_id": str(uuid4()), "anonymous_session_id": str(uuid4()),
        "rating": "good", "language": "en-IN", "feature": "step_checker", "explanation_type": "quick",
        "verification_verdict": "invalid", "mistake_category": "arithmetic_error",
        "operation_type": "subtract", "translation_source": "original", "speech_provider": "sarvam",
    }, **fields)


def post(data):
    return client.post("/api/feedback", json=data)


def rows():
    with closing(connect()) as db:
        return [dict(row) for row in db.execute("SELECT * FROM feedback")]


@pytest.mark.parametrize("language", ["en-IN", "hi-IN", "kn-IN"])
@pytest.mark.parametrize("rating", ["good", "bad"])
def test_persist(language, rating):
    data = payload(language=language, rating=rating)
    with TestClient(app) as first:
        assert first.post("/api/feedback", json=data).json()["success"] is True
    with TestClient(app) as second:
        assert second.post("/api/feedback", json=data).json()["duplicate"]
    row, = rows()
    assert row.items() >= data.items()
    assert row["application_version"] == app.version
    assert datetime.fromisoformat(row["timestamp_utc"]).utcoffset() == timedelta()
    assert row["translation_model"] is None
    assert set(row) == set(data) | {
        "timestamp_utc", "application_version", "translation_model", "explorer_node_id", "explorer_node_role",
    }


@pytest.mark.parametrize("fields", [
    {"rating": "okay"}, {"rating": 1}, {"language": "ta-IN"}, {"feature": "other"},
    {"explanation_type": "context"}, {"feedback_id": "person@example.com"}, {"anonymous_session_id": None},
    {"equation": "x=7"}, {"api_key": "secret"}, {"operation_type": "x=1"}, {"mistake_category": "private"},
    {"explorer_node_id": "n0"}, {"translation_model": "guess"}, {"speech_provider": "unknown"},
    {"feature": "expression_explorer"}, {"timestamp_utc": "now"},
])
def test_reject(fields):
    assert post(payload(**fields)).status_code == 422
    assert not rows()


def test_duplicates():
    first = payload()
    assert post(first).json()["success"]
    assert post({**first, "feedback_id": str(uuid4()), "rating": "bad"}).json()["duplicate"]
    assert post({**first, "explanation_id": str(uuid4())}).status_code == 409
    assert rows()[0]["rating"] == "good"
    assert post(payload(anonymous_session_id=first["anonymous_session_id"])).json()["success"]
    assert post(payload(explanation_id=first["explanation_id"])).json()["success"]
    assert len(rows()) == 3


def test_unwritable(monkeypatch, tmp_path):
    monkeypatch.setenv("ALGEBRA_FEEDBACK_DB", str(tmp_path))
    response = post(payload())
    assert response.status_code == 503
    assert response.json() == {"detail": "Feedback unavailable."}


def test_limits_and_no_download():
    assert client.get("/api/feedback").status_code == 405
    assert post(payload(extra="a" * 4096)).status_code == 413
    assert client.post("/api/feedback", headers={"sec-fetch-site": "cross-site"}, json=payload()).status_code == 403
    assert client.post("/api/feedback", content="{", headers={"content-type": "application/json"}).status_code == 422
    for _ in range(60):
        post({})
    assert post(payload()).status_code == 429
    assert not rows()


def test_cli_reports():
    assert "Total 0 | Good 0 (0.00%) | Bad 0 (0.00%)" in summary()
    assert post(payload()).json()["success"]
    assert post(payload()).json()["success"]
    explorer = payload(
        feature="expression_explorer", language="kn-IN", explanation_type="context", rating="bad",
        verification_verdict=None, operation_type=None, mistake_category=None, translation_source="catalogue",
        explorer_node_id="n0.1", explorer_node_role="right_side",
    )
    assert post(explorer).json()["success"]
    report = summary()
    assert "Total 3 | Good 2 (66.67%) | Bad 1 (33.33%)" in report
    for key in ["kn-IN", "context", "expression_explorer", "catalogue"]:
        assert key + "  Total 1 | Good 0 (0.00%) | Bad 1 (100.00%)" in report
    for key in ["en-IN", "quick", "step_checker", "subtract", "arithmetic_error", "original"]:
        assert key + "  Total 2 | Good 2" in report
    stream = io.StringIO()
    export(stream)
    records = list(csv.DictReader(io.StringIO(stream.getvalue())))
    assert len(records) == 3
    assert set(records[0]) == set(rows()[0])
    assert records[-1]["explorer_node_id"] == "n0.1"
