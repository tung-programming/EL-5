"""Only opaque identifiers and closed sets of metadata enter the dataset."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, UUID4, model_validator


class Feedback(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feedback_id: UUID4
    explanation_id: UUID4
    anonymous_session_id: UUID4
    rating: Literal["good", "bad"]
    language: Literal["en-IN", "hi-IN", "kn-IN"]
    feature: Literal["step_checker", "expression_explorer"]
    explanation_type: Literal["quick", "detailed", "context", "opening"]
    verification_verdict: Literal["valid", "invalid", "unknown"] | None = None
    operation_type: Literal[
        "add", "subtract", "multiply", "divide", "swap_sides", "rewrite", "combined", "unknown"
    ] | None = None
    mistake_category: Literal[
        "one_side_only", "sign_error", "wrong_inverse_op", "arithmetic_error",
        "partial_distribution", "coefficient_error", "exponent_error",
        "divide_by_variable", "lost_solution", "extra_solution",
    ] | None = None
    explorer_node_id: str | None = Field(None, pattern=r"^n0(\.[01]){0,100}$")
    explorer_node_role: Literal[
        "equation", "left_side", "right_side", "coefficient", "variable", "constant",
        "operator", "group", "group_multiplier", "power", "base", "exponent", "fraction",
        "numerator", "denominator", "number",
    ] | None = None
    translation_source: Literal["original", "catalogue", "english_fallback"] | None = None
    speech_provider: Literal["browser", "sarvam", "screen_reader"] | None = None

    @model_validator(mode="after")
    def validate_context(self):
        if self.feature == "step_checker":
            if self.explanation_type not in ("quick", "detailed") or self.explorer_node_id or self.explorer_node_role:
                raise ValueError("Invalid checker context")
        elif not self.explorer_node_id or self.verification_verdict or self.operation_type or self.mistake_category:
            raise ValueError("Invalid explorer context")
        return self


def database_path():
    default = Path(__file__).resolve().parents[1] / "data" / "feedback.sqlite3"
    return Path(os.environ.get("ALGEBRA_FEEDBACK_DB", default))


SCHEMA = """
CREATE TABLE IF NOT EXISTS feedback (
    feedback_id TEXT PRIMARY KEY NOT NULL,
    explanation_id TEXT NOT NULL,
    anonymous_session_id TEXT NOT NULL,
    timestamp_utc TEXT NOT NULL,
    rating TEXT NOT NULL CHECK (rating IN ('good', 'bad')),
    language TEXT NOT NULL,
    feature TEXT NOT NULL,
    explanation_type TEXT NOT NULL,
    verification_verdict TEXT,
    operation_type TEXT,
    mistake_category TEXT,
    explorer_node_id TEXT,
    explorer_node_role TEXT,
    translation_source TEXT,
    translation_model TEXT,
    speech_provider TEXT,
    application_version TEXT,
    UNIQUE (anonymous_session_id, explanation_id)
)
"""


def connect():
    path = database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=3)
    try:
        db.execute(SCHEMA)
        db.row_factory = sqlite3.Row
        return db
    except Exception:
        db.close()
        raise


def save(feedback: Feedback, version: str) -> bool:
    """Commit before returning. False means this explanation was already rated."""
    values = feedback.model_dump(mode="json")
    values.update(timestamp_utc=datetime.now(timezone.utc).isoformat(), application_version=version)
    # Column names come exclusively from the model and server, never arbitrary JSON.
    columns = ", ".join(values)
    params = ", ".join(":" + key for key in values)
    with closing(connect()) as db, db:
        cursor = db.execute(
            f"INSERT INTO feedback ({columns}) VALUES ({params}) "
            "ON CONFLICT(anonymous_session_id, explanation_id) DO NOTHING", values
        )
        return cursor.rowcount == 1
