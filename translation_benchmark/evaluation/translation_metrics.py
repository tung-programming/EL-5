import unicodedata

from sacrebleu.metrics import BLEU, CHRF, TER


def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def quality(rows, references):
    pairs = []
    for row in rows:
        ref = references.get(row["sample_id"])
        if not ref or ref["review_status"] != "approved" or not ref["reviewer_id"].strip():
            continue
        primary = normalize(ref["reference_translation"])
        if not primary or ref["english_text"] != row["english_text"]:
            raise ValueError("Missing or stale reference for " + row["sample_id"])
        if row["status"] in ("success", "truncated"):
            pairs.append((normalize(row["translated_text"]), primary,
                          normalize(ref["alternative_reference"]) or primary))
    scores = {"count": len(pairs), "signatures": {}}
    if pairs:
        hyp, primary, alt = zip(*pairs)
        refs = [primary] if primary == alt else [primary, alt]
        for name, metric in [("BLEU", BLEU(tokenize="13a")), ("chrF++", CHRF(word_order=2)), ("TER", TER())]:
            scores[name] = metric.corpus_score(hyp, refs).score
            scores["signatures"][name] = str(metric.get_signature())
        scores["Exact match (%)"] = 100 * sum(h in (p, a) for h, p, a in pairs) / len(pairs)
    return scores
