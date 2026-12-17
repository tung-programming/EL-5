from sklearn.metrics import confusion_matrix, precision_recall_fscore_support
import numpy as np

LABELS = ["valid", "invalid", "unknown"]


def ratio(n, d):
    return n / d if d else None


def classify(pairs):
    reviewed = [(t, p) for t, p in pairs if t in LABELS[:2]]
    if any(p not in LABELS for t, p in reviewed):
        raise ValueError("Unexpected prediction")
    total = len(reviewed)
    report = dict(reviewed_samples=total, status="evaluated" if total else "pending human review")
    if not total:
        return report, {}
    truth, pred = zip(*reviewed)
    raw = confusion_matrix(truth, pred, labels=LABELS)[:2].tolist()
    (tp, fn, u1), (fp, tn, u2) = raw
    decided = total - u1 - u2
    report.update(TP=tp, TN=tn, FP=fp, FN=fn, unknown=u1+u2, unknown_rate=(u1+u2)/total,
                  coverage=decided/total, accuracy=ratio(tp+tn, decided),
                  conservative_accuracy=(tp+tn)/total, specificity=ratio(tn, tn+fp),
                  false_acceptance_rate=ratio(fp, fp+tn), false_rejection_rate=ratio(fn, tp+fn))
    y = [(t, p) for t, p in reviewed if p != "unknown"]
    metrics = precision_recall_fscore_support([t for t, p in y], [p for t, p in y],
                                             labels=LABELS[:2], zero_division=np.nan) if y else np.full((3,2), np.nan)
    for name, values in zip(["precision", "recall", "f1_score"], metrics[:3]):
        for prefix, v in zip(["", "invalid_", "macro_"], [*values, np.mean(values)]):
            report[prefix+name] = None if np.isnan(v) else float(v)
    return report, dict(raw=raw, normalized=[[ratio(n, sum(r)) for n in r] for r in raw],
                        decided=[r[:2] for r in raw])
