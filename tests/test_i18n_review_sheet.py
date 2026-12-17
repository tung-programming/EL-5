"""The review sheet lists every checker sentence with its {slots} intact."""
import re

from engine.explain_i18n import TEXT, english_catalog
from scripts import i18n_review_sheet as sheet


def test_one_row_per_sentence_with_matching_slots():
    rows = sheet.rows()
    assert len(rows) == len(set(TEXT["hi-IN"]) | set(TEXT["kn-IN"]))
    english = english_catalog()
    for row in rows:
        assert set(row) == set(sheet.COLUMNS)
        assert row["english"] == english[row["key"]]
        slots = sorted(re.findall(r"\{(\w*)\}", row["english"]))
        for name in ("hindi", "kannada"):
            assert sorted(re.findall(r"\{(\w*)\}", row[name])) == slots, (row["key"], name)


def test_flagged_rows_come_first():
    flagged = [bool(r["flags"]) for r in sheet.rows()]
    assert flagged == sorted(flagged, reverse=True)
