"""Recompute all reviewed and automatic scores from immutable inference rows."""
import json
from collections import Counter
from importlib.metadata import version
from statistics import mean

from ..common import DATA, LANGUAGES, ROOT, arguments, digest, dump, load, read, save
from ..evaluation.classification_metrics import LABELS, classify, ratio
from ..evaluation.human_evaluation import ERRORS, FIELDS, index, listening, reviewed_csv, reviews
from ..evaluation.mathematical_validity import CHECKS, NA, validate
from ..evaluation.performance_metrics import performance
from ..evaluation.translation_metrics import quality
from ..workbook import write_book

BY_CHECK = dict(zip(CHECKS, [0, 1, 2, 5, 3, 4, 7, 8, 6, 10]))
REF_METRICS = ["BLEU", "chrF++", "TER", "Exact match (%)"]
HUMAN_METRICS = {"Mathematical validity (%)": "validity", "Critical error (%)": "critical_error",
                 "Human simplicity (1-5)": "simplicity", "Human weighted score (0-100)": "weighted_score"}
CLASS_KEYS = ("model language reviewed_samples status TP TN FP FN unknown accuracy conservative_accuracy "
              "precision recall f1_score specificity false_acceptance_rate false_rejection_rate coverage "
              "unknown_rate macro_precision macro_recall macro_f1_score invalid_precision invalid_recall "
              "invalid_f1_score").split()
ERROR_FIELDS = ("sample_id language english_text translated_text reference_translation error_category "
                "severity explanation detection_source review_status").split()
MATRIX_FIELDS = "model language matrix actual valid invalid unknown".split()


def auto(sample, row):
    prediction = validate(sample, row["translated_text"], row["target_language"])
    if row["status"] != "success" and prediction["predicted_validity"] != "invalid":
        prediction.update(predicted_validity="unknown", failure_reason=row["status"])
    return prediction


def annotate_smoke(out):
    path = out / "smoke_test_results.csv"
    if path.exists():
        rows = read(path)
        for r in rows:
            r.update(auto(r, r))
            print(r["sample_id"], r["language"], r["predicted_validity"],
                  " ".join(k+"="+r[k+"_preservation"] for k in CHECKS if r[k+"_preservation"] != NA))
        save(path, rows)


def results_for_language(lang, rows, samples, refs, human):
    predictions, errors, categories = [], [], []
    labels = []
    for r in rows:
        key = r["sample_id"]
        p = auto(samples[key], r)
        h = human.get((lang, key), {})
        p.update(human_validity=h.get("validity"), human_critical=h.get("critical_error"),
                 category=r["category"], status=r["status"])
        predictions.append(p)
        labels.append(h)
        flags = [(ERRORS[BY_CHECK[k]], "Critical", f"Contradiction in {k} check. See validation evidence.")
                 for k in CHECKS if p[k+"_preservation"] == "fail"]
        evidence = json.loads(p["validation_evidence"])
        if evidence["unbalanced_brackets"]:
            flags = [f for f in flags if f[0] != "Added information"]
            flags.append(("Incorrect equation", "Critical", "Parentheses became unbalanced."))
        if evidence["repeated_phrase"]:
            flags.append(("Unnatural translation", "Major", "Repeated the same token at least five times."))
        if r["status"] == "truncated":
            flags.append(("Truncated output", "Major", r["error_message"]))
        if p["failure_reason"] == "Target script absent":
            flags.append(("Wrong target language", "Major", "No target script detected. Verify manually."))
        for category, severity, explanation in flags:
            errors.append(error(r, refs, lang, category, severity, explanation, "automatic", "unverified"))

    metrics = []
    def metric(name, value, n, status, unknown=None):
        metrics.append(dict(metric=name, value=value, n=n, status=status, unknown=unknown))

    scores = quality(rows, refs)
    for k in REF_METRICS:
        metric(k, scores.get(k), scores["count"], "reviewed references" if scores["count"] else "pending references")
    for name, field in HUMAN_METRICS.items():
        values = [h[field] for h in labels if h.get(field)]
        value = None
        if values:
            value = (100 * mean(v == "valid" for v in values) if field == "validity" else
                     100 * mean(v == "yes" for v in values) if field == "critical_error" else mean(values))
        metric(name, value, len(values), "human review" if values else "pending human review")
    for k in CHECKS:
        counts = Counter(p[k+"_preservation"] for p in predictions)
        n = len(predictions) - counts[NA]
        metric(k.title()+" preservation (%)", 100*counts["pass"]/n if n else None, n,
               "automatic" if n else "no applicable cases", counts["unknown"])
    for cat in sorted({r["category"] for r in rows}):
        subset = [p for p in predictions if p["category"] == cat]
        truth = [p["human_validity"] for p in subset if p["human_validity"]]
        categories.append(dict(language=lang, category=cat, attempts=len(subset), reviewed=len(truth),
                        validity_pct=ratio(100*truth.count("valid"), len(truth)),
                        **{k: sum(p["predicted_validity"] == k for p in subset) for k in LABELS}))
    return predictions, errors, categories, metrics, scores["signatures"]


def error(r, refs, lang, category, severity, explanation, source, status):
    return dict(sample_id=r["sample_id"], language=lang, english_text=r["english_text"],
                translated_text=r["translated_text"],
                reference_translation=refs.get(r["sample_id"], {}).get("reference_translation", ""),
                error_category=category, severity=severity, explanation=explanation,
                detection_source=source, review_status=status)


def matrix_rows(model, lang, matrices):
    return [dict(model=model, language=lang, matrix=name, actual=label, **dict(zip(LABELS, values)))
            for name, matrix in matrices.items() for label, values in zip(LABELS, matrix)]


def evaluate(out):
    meta = load(out / "benchmark_manifest.json")
    source = DATA / "english_explanations.csv"
    if digest(source) != meta["identity"]["dataset_sha256"]:
        raise ValueError("Dataset does not match run.")
    samples = index(read(source))
    raw = read(out / "raw_translations.csv")
    if any(r["target_language"] not in LANGUAGES or r["english_text"] != samples[r["sample_id"]]["english_text"]
           or r["model_revision"] != meta["model_revision"] for r in raw):
        raise ValueError("Incorrect model, language or English stimulus")
    folder = out / "review"
    human, ratings, agreement = reviews(folder, raw)
    stimuli = read(DATA / "validity_challenge.csv")
    approved = reviewed_csv(folder / "validity_challenge_review.csv", stimuli,
                            ["language", "english_text", "translated_text"])
    challenge = []
    for s in stimuli:
        truth = approved.get(s["sample_id"], {}).get("ground_truth_validity")
        challenge.append(dict(**validate(s, s["translated_text"], s["language"]),
                              split=s["split"], ground_truth_validity=truth))
    all_auto, all_errors, category, performance_rows, classification, matrices = [], [], [], [], [], []
    results, translations, summary, error_counts = {}, {}, [], []
    for lang in LANGUAGES:
        rows = translations[lang] = [r for r in raw if r["target_language"] == lang]
        index(rows)
        refs = reviewed_csv(folder / f"{lang}_reference_review.csv", samples.values(), ["english_text"])
        predictions, errors, cats, metrics, signatures = results_for_language(lang, rows, samples, refs, human)
        for r in ratings:
            if r["language"] == lang and r["error_category"]:
                errors.append(error(r, refs, lang, r["error_category"], r["severity"], r["notes"],
                                    "human", "approved"))
        for (origin, name), count in Counter((e["detection_source"], e["error_category"]) for e in errors).items():
            n = sum(e["detection_source"] == origin for e in errors)
            error_counts.append(dict(language=lang, detection_source=origin, error_category=name,
                                     count=count, percent_of_flags=100*count/n))
        all_auto.extend(predictions)
        all_errors.extend(errors)
        category.extend(cats)
        stats = dict(model=meta["model"], language=lang, **performance(rows, meta))
        performance_rows.append(stats)
        counts = Counter(p["predicted_validity"] for p in predictions)
        summary.append(dict(language=lang, attempts=len(rows), successes=stats["successes"],
                            **{"auto_"+k: counts[k] for k in LABELS},
                            reviewed=sum(bool(p["human_validity"]) for p in predictions),
                            references=metrics[0]["n"], ratings=metrics[7]["n"]))
        result = results[lang] = dict(summary=summary[-1], quality=metrics, signatures=signatures,
                                    performance=stats, category=cats, classification={}, matrices={})
        for label, pairs in [
            (meta["model"], [(p["human_validity"], p["predicted_validity"]) for p in predictions]),
            ("Held-out challenge", [(p["ground_truth_validity"], p["predicted_validity"])
                for p in challenge if p["language"] == lang and p["split"] == "held_out"]),
        ]:
            report, cm = classify(pairs)
            classification.append(dict(model=label, language=lang, **report))
            matrices.extend(matrix_rows(label, lang, cm))
            result["classification"][label] = report
            result["matrices"][label] = cm
        dump(out / f"{lang}_results.json", result)

    quality_matrix = []
    for kn, hi in zip(*(r["quality"] for r in results.values())):
        quality_matrix.append({"Metric": kn["metric"], "Kannada": kn["value"], "Hindi": hi["value"],
            "Evaluated Sample Count": f"KN {kn['n']} / HI {hi['n']}",
            "Evaluation Status": f"KN {kn['status']} / HI {hi['status']}",
            "Kannada unknown": kn["unknown"], "Hindi unknown": hi["unknown"]})
    config = dict(model=meta["model"], dataset=load(DATA / "dataset_manifest.json"),
                  terminology_sha256=digest(ROOT / "evaluation/terms.yaml"),
                  versions={k: version(k) for k in ("sacrebleu", "scikit-learn", "numpy")},
                  exact_match="NFC and collapsed whitespace, case sensitive",
                  metrics="BLEU 13a, chrF++ word_order 2, TER defaults", signatures={k:v["signatures"] for k,v in results.items()})
    tables = [
        ("Summary", "summary", summary, None),
        ("Translation quality", "translation_quality_metrics", quality_matrix, None),
        ("Classification metrics", "classification_metrics", classification, CLASS_KEYS),
        ("Confusion matrices", "confusion_matrices", matrices, MATRIX_FIELDS),
        ("Computational performance", "performance_metrics", performance_rows, None),
        ("Mathematical validity", "mathematical_validity_results", all_auto, None),
        ("Category validity", "category_validity", category, None),
        ("Error analysis", "mathematical_error_analysis", all_errors, ERROR_FIELDS),
        ("Error distribution", "error_distribution", error_counts,
         "language detection_source error_category count percent_of_flags".split()),
        ("Human evaluation", "human_evaluation_results", ratings,
         ["language", "sample_id", "english_text", "translated_text", *FIELDS, "weighted_score"]),
        ("Agreement", "reviewer_agreement", agreement, "language reviewer_a reviewer_b n agreement kappa".split()),
        ("Listening", "comprehension_results", listening(folder, raw, ratings), None),
        ("Challenge", "validator_challenge_results", challenge, None),
    ]
    sheets = {}
    for title, name, data, columns in tables:
        save(out / (name+".csv"), data, columns)
        sheets[title] = (data, columns)
    for lang, rows in translations.items():
        sheets[lang.title()+" translations"] = rows, list(raw[0])
    sheets["Environment details"] = ([dict(setting=k, value=str(v)) for k,v in meta.items()], None)
    write_book(out / "nllb_translation_benchmark.xlsx", sheets)
    dump(out / "evaluation.json", dict(config=config, tables={name:data for _,name,data,_ in tables}, results=results))
    dump(out / "confusion_matrices.json", {lang:r["matrices"] for lang,r in results.items()})
    annotate_smoke(out)
    print(summary)


if __name__ == "__main__":
    evaluate(arguments().output_dir)
