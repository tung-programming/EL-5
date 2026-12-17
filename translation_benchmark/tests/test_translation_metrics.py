import pytest
from ..evaluation.translation_metrics import quality, normalize


def test_review_gate_and_alternative():
    assert normalize("A\u030A  b") == "Å b"
    r = dict(sample_id="A", english_text="English", translated_text="दोनों तरफ 5 जोड़िए।", status="success")
    ref = dict(english_text="English", reference_translation="दोनों तरफ 5 जोड़ें।",
               alternative_reference="दोनों तरफ 5 जोड़िए।", reviewer_id="R", review_status="pending")
    assert quality([r], {"A":ref})["count"]==0
    ref.update(review_status="approved")
    scores = quality([r], {"A":ref})
    assert scores["Exact match (%)"]==100 and scores["chrF++"]==pytest.approx(100)
    assert scores["TER"]==0 and scores["BLEU"]==pytest.approx(100)
