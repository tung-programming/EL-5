import pytest
from ..evaluation.classification_metrics import classify


def test_confusion():
    good, bad = "valid", "invalid"
    scores, cm = classify([(good,good)]*2+[(bad,good),(good,bad),(bad,bad),(bad,"unknown")])
    assert cm["raw"] == [[2,1,0],[1,1,1]]
    assert cm["decided"] == [[2,1],[1,1]]
    assert cm["normalized"][0][0]==2/3
    assert scores["coverage"]==5/6 and scores["conservative_accuracy"]==.5
    assert scores["accuracy"]==.6 and scores["unknown_rate"]==1/6
    for k in ("precision","recall","f1_score"):
        assert scores[k] == pytest.approx(2/3)


@pytest.mark.parametrize("pairs", [[], [(None,"unknown")], [("","valid")]])
def test_no_ground_truth(pairs):
    report, cm = classify(pairs)
    assert not cm and report["reviewed_samples"]==0


def test_undefined():
    a, _ = classify([("valid","unknown")])
    assert a["accuracy"] is None and a["conservative_accuracy"]==0
    a, _ = classify([("valid","valid")])
    assert a["specificity"] is None and a["invalid_precision"] is None
