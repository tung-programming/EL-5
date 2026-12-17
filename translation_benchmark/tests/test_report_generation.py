from openpyxl import load_workbook
import pytest

from ..common import DATA, LANGUAGES, digest, dump, load, read, save
from ..evaluation.human_evaluation import WEIGHTS, listening, reviews
from ..scripts.evaluate_results import evaluate
from ..scripts.export_review_sheet import export
from ..scripts.generate_plots import generate
from ..scripts.generate_report import report


def fixture_run(out):
    path = DATA/"english_explanations.csv"
    meta = dict(model="mock", model_revision="fixture", device="cpu", precision="fp32",
                model_size_mb=1, loading_s=1, cold_ms=1, batch_size=1, sessions=[],
                identity={"dataset_sha256":digest(path)})
    dump(out/"benchmark_manifest.json", meta)
    save(out/"raw_translations.csv", [
        {**r, "model_revision":"fixture", "target_language":lang, "translated_text":text,
         "latency_ms":1, "peak_ram_mb":1, "peak_vram_mb":"", "reserved_vram_mb":"", "status":"success"}
        for r in read(path)[:1] for lang,text in
        [("kannada","ಎರಡೂ ಬದಿಗಳಿಗೆ 2 ಸೇರಿಸಿ."), ("hindi","दोनों तरफ 2 जोड़िए।")]])
    export(out,42)


def test_round_trip(tmp_path):
    out = tmp_path
    fixture_run(out)
    evaluate(out)
    assert read(out/"classification_metrics.csv")[0]["status"].startswith("pending")
    assert read(out/"confusion_matrices.csv")==[]
    folder = out/"review"
    path = folder/"blinded_translation_review.xlsx"
    book = load_workbook(path)
    for lang in LANGUAGES:
        sheet = book[lang]
        inputs = dict.fromkeys(WEIGHTS,5)
        inputs.update(reviewer_id="A", validity="valid", critical_error="no", review_status="approved",
                      voice="test", tts_engine="test", speech_rate=1)
        for c in sheet[1]:
            if c.value in inputs:
                sheet.cell(2,c.column).value = inputs[c.value]
        ref = folder/f"{lang}_reference_review.csv"
        rows = read(ref)
        rows[0].update(reference_translation="test reference only", reviewer_id="B", review_status="approved")
        save(ref, rows)
    book.save(path)
    book.close()
    path = folder/"validity_challenge_review.csv"
    rows = read(path)
    for r in rows:
        r.update(reviewer_id="B", review_status="approved", ground_truth_validity="valid")
    save(path, rows)
    export(out,42)
    evaluate(out)
    generate(out)
    report(out)
    assert (out/"plots/confusion_matrices_combined.png").exists()
    assert (out/"plots/challenge_confusion_matrices.svg").exists()
    assert len(read(out/"confusion_matrices.csv")) == 24
    assert load(out/"hindi_results.json")["summary"]["references"]==1
    assert read(out/"classification_metrics.csv")[1]["reviewed_samples"]=="80"
    assert read(out/"human_evaluation_results.csv")[0]["weighted_score"]=="100.0"
    assert "## Validator" in (out/"benchmark_report.md").read_text(encoding="utf8")
    book = load_workbook(out/"nllb_translation_benchmark.xlsx",read_only=True)
    assert book.sheetnames[0]=="Summary"
    assert book["Hindi translations"].max_row==2
    book.close()


def test_multiple_reviewers(tmp_path):
    fixture_run(tmp_path)
    folder = tmp_path/"review"
    book = load_workbook(folder/"blinded_translation_review.xlsx")
    raw = read(tmp_path/"raw_translations.csv")
    for who, label in [("a","valid"),("b","invalid")]:
        for c in book["hindi"][1]:
            values = dict(reviewer_id=who,validity=label,critical_error="no",review_status="approved",
                          error_category="Other",severity="Minor",notes="test")
            if c.value in values:
                book["hindi"].cell(2,c.column).value=values[c.value]
        book.save(folder/f"blinded_translation_review_{who}.xlsx")
    book.close()
    summary, ratings, agreement = reviews(folder, raw)
    assert len(ratings)==2 and agreement[0]["agreement"]==0
    assert summary["hindi","E001"]["validity"]==""
    raw[1]["translated_text"]="stale"
    with pytest.raises(ValueError):
        reviews(folder, raw)


def test_listening_profiles(tmp_path):
    fixture_run(tmp_path)
    folder = tmp_path/"review"
    raw = read(tmp_path/"raw_translations.csv")
    path = folder/"hindi_listening.csv"
    rows = read(path)
    rows[0].update(learner_code="L01", tts_engine="test", voice="A", speech_rate="1",
                   response="test", correct="no")
    save(path, rows)
    assert listening(folder, raw, [])[1]["comprehension_pct"] == 0
    save(path, [*rows, dict(rows[0], learner_code="L02", voice="B")])
    with pytest.raises(ValueError):
        listening(folder, raw, [])
