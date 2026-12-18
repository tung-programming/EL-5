from collections import Counter, defaultdict
from itertools import combinations
from statistics import mean

from openpyxl import load_workbook
from sklearn.metrics import cohen_kappa_score

from ..common import LANGUAGES, read

WEIGHTS = dict(math_accuracy=40, simplicity=30, meaning=15, grammar=10, naturalness=5)
FIELDS = ["reviewer_id", "validity", "critical_error", *WEIGHTS, "error_category", "severity",
          "notes", "tts_engine", "voice", "speech_rate", "review_status"]
ERRORS = ["Incorrect number", "Incorrect numerical sign", "Incorrect operation",
          "Incorrect validity verdict", "Missing negation", "Incorrect equation",
          "Missing mathematical condition", "Incorrect domain restriction", "Incorrect side of equation",
          "Missing information", "Added information", "Unnatural translation", "Difficult terminology",
          "Wrong target language", "Truncated output", "Other"]


def index(rows):
    items = {r["sample_id"]: r for r in rows}
    if len(items) != len(rows):
        raise ValueError("Duplicate sample IDs")
    return items


def reviewed_csv(path, originals, fields):
    allowed = index(originals)
    result = {}
    if not path.exists():
        return result
    for key, r in index(read(path)).items():
        if r["review_status"] != "approved":
            continue
        if not r["reviewer_id"].strip() or any(allowed[key][k] != r[k] for k in fields):
            raise ValueError("Missing reviewer or changed stimulus " + key)
        if "ground_truth_validity" in r and r["ground_truth_validity"] not in ("valid", "invalid"):
            raise ValueError("Invalid challenge label " + key)
        result[key] = r
    return result


def reviews(folder, raw):
    expected = {(r["target_language"], r["sample_id"]): r for r in raw}
    grouped = defaultdict(dict)
    settings = {}
    ratings = []
    for path in folder.glob("blinded_translation_review*.xlsx"):
        book = load_workbook(path, read_only=True)
        for lang in LANGUAGES:
            if lang not in book.sheetnames:
                continue
            rows = book[lang].values
            header = next(rows)
            for values in rows:
                r = {k: str(v).strip() if v is not None else "" for k, v in zip(header, values)}
                if r["review_status"] != "approved":
                    continue
                key = (lang, r["sample_id"])
                reviewer = r["reviewer_id"]
                if (key not in expected or any(expected[key][k].strip() != r[k] for k in
                    ("english_text", "translated_text")) or not reviewer or reviewer in grouped[key]):
                    raise ValueError(f"Stale, duplicate or anonymous approval {key}")
                if r["validity"] not in ("valid", "invalid") or r["critical_error"] not in ("yes", "no"):
                    raise ValueError(f"Specify validity and critical_error {key}")
                if r["critical_error"] == "yes" and r["validity"] == "valid":
                    raise ValueError(f"Critical error conflicts with validity {key}")
                if r["validity"] == "invalid" or r["error_category"]:
                    if (r["error_category"] not in ERRORS or r["severity"] not in ("Critical", "Major", "Minor")
                            or not r["notes"] or (r["severity"] == "Critical") != (r["critical_error"] == "yes")):
                        raise ValueError(f"Check error category, severity and notes {key}")
                if any(r[k] for k in WEIGHTS):
                    profile = tuple(r[k] for k in ("tts_engine", "voice", "speech_rate"))
                    if not all(profile) or settings.setdefault(lang, profile) != profile:
                        raise ValueError(f"Missing or inconsistent TTS settings {key}")
                    for k in WEIGHTS:
                        r[k] = int(r[k])
                        if not 1 <= r[k] <= 5:
                            raise ValueError(f"Rating outside 1 to 5 {key}")
                    r["weighted_score"] = sum(r[k]*w/5 for k, w in WEIGHTS.items())
                grouped[key][reviewer] = r
                ratings.append(dict(language=lang, **r))
        book.close()
    summaries = {}
    for key, group in grouped.items():
        summary = dict(reviewers=len(group))
        for k in ("validity", "critical_error"):
            counts = Counter(r[k] for r in group.values())
            label, count = counts.most_common(1)[0]
            summary[k] = label if count > len(group)/2 else ""
        for k in [*WEIGHTS, "weighted_score"]:
            values = [r[k] for r in group.values() if r.get(k)]
            if values:
                summary[k] = mean(values)
        summaries[key] = summary
    agreement = []
    for lang in LANGUAGES:
        groups = [g for (l, _), g in grouped.items() if l == lang]
        for x, y in combinations(sorted({k for g in groups for k in g}), 2):
            overlap = [(g[x]["validity"], g[y]["validity"]) for g in groups if x in g and y in g]
            if overlap:
                a, b = zip(*overlap)
                agreement.append(dict(language=lang, reviewer_a=x, reviewer_b=y, n=len(a),
                    agreement=mean(i == j for i, j in overlap),
                    kappa=float(cohen_kappa_score(a, b)) if len(set(a+b)) > 1 else None))
    return summaries, ratings, agreement


def listening(folder, raw, ratings):
    """Import scored responses. Never score a learner from string similarity."""
    output = []
    for lang in LANGUAGES:
        stimuli = index([r for r in raw if r["target_language"] == lang])
        profiles = {tuple(r[k] for k in ("tts_engine", "voice", "speech_rate"))
                    for r in ratings if r["language"] == lang and "weighted_score" in r}
        attempts = {}
        for path in folder.glob(f"{lang}_listening*.csv"):
            for r in read(path):
                if not r["correct"].strip():
                    continue
                key = (r["learner_code"].strip(), r["sample_id"])
                profiles.add(tuple(r[k].strip() for k in ("tts_engine", "voice", "speech_rate")))
                if (key in attempts or not key[0] or not r["response"].strip() or
                        r["translated_text"] != stimuli[key[1]]["translated_text"] or
                        r["correct"] not in ("yes", "no") or len(profiles) != 1 or not all(next(iter(profiles)))):
                    raise ValueError(f"Invalid listening result or inconsistent voice settings for {key}")
                attempts[key] = r["correct"] == "yes"
        output.append(dict(language=lang, responses=len(attempts), learners=len({k[0] for k in attempts}),
                           correct=sum(attempts.values()) if attempts else None,
                           comprehension_pct=100*mean(attempts.values()) if attempts else None,
                           status="scored" if attempts else "pending learner responses"))
    return output
