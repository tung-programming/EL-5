import pytest

from ..common import DATA, digest, load, read
from ..scripts.prepare_dataset import make_dataset, validate


def test_corpus():
    rows = make_dataset()
    validate(rows)
    assert len(rows) == 200
    assert digest(DATA/"english_explanations.csv") == load(DATA/"dataset_manifest.json")["sha256"]
    assert [r["english_text"] for r in rows] == [r["english_text"] for r in read(DATA/"english_explanations.csv")]
    rows[-1]["english_text"] = rows[0]["english_text"].upper()
    with pytest.raises(ValueError, match="Duplicate"):
        validate(rows)


@pytest.mark.parametrize("lang", ["kannada","hindi"])
def test_challenge(lang):
    rows = [r for r in read(DATA/"validity_challenge.csv") if r["language"] == lang]
    assert len(rows) == 100 and sum(bool(r["error_category"]) for r in rows)==50
    assert not any(r["ground_truth_validity"] for r in rows)
    dev, held = [{r["english_text"] for r in rows if r["split"]==s} for s in ("development","held_out")]
    assert dev.isdisjoint(held) and len(held)==40
