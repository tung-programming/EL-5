"""Measure how close Sarvam's translations are to the hand-written catalog.

Each hardcoded case (scripts/spike_inputs/translation_cases.json) names a
catalog key from engine/explain_i18n.py and the values for its {slots}. The
script translates the English template the way the i18n spike chose for the
app (docs/i18n_spike.md): mask each {slot} as a ⟨N1⟩ token, send the string to
sarvam-translate:v1 in formal mode, then put the slots back. If any token is
lost, the case fails, as the app would fall back to English. Otherwise both
templates are filled with str.format, as engine/explain.py `_fill` does, and
compared with chrF (character n-gram F-score, 0-100).

A close match (chrF >= threshold) passes. A low score alone is not a failure:
a correct translation in different words scores low too. Those cases go to a
meaning check (Sarvam's chat model, JUDGE), which passes a paraphrase and
fails only a wrong meaning, a wrong maths word or something missing.

    python -m scripts.sarvam_translation_eval --lang hi-IN
    python -m scripts.sarvam_translation_eval --lang kn-IN --threshold 50
    python -m scripts.sarvam_translation_eval --lang hi-IN --offline   # cached answers only
    python -m scripts.sarvam_translation_eval --lang hi-IN --no-judge  # similarity score only

Answers are cached in .cache/sarvam-eval/ (gitignored), so reruns cost nothing.
The report is written to .cache/sarvam-eval/report-<lang>.json.
"""

import argparse
from collections import Counter
from difflib import SequenceMatcher
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
import time
import unicodedata

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.explain_i18n import TEXT, english_catalog, sentence  # noqa: E402

CASES = Path(__file__).with_name("spike_inputs") / "translation_cases.json"
CACHE = ROOT / ".cache/sarvam-eval"
MODEL = "sarvam-translate:v1"
JUDGE = "sarvam-105b"
VERDICTS = ("same_meaning", "wrong")
JUDGE_PROMPT = (
    "You check translations of maths feedback for school students. Compare CANDIDATE with "
    "ENGLISH; REFERENCE is a correct translation for comparison. Answer same_meaning if a "
    "student would understand CANDIDATE the same way as ENGLISH, even with different words, "
    "synonyms, word order, formality or an English loanword. Answer wrong only if the meaning "
    "changes, something that matters is missing or added, a maths word is wrong (for example "
    "'sine' for 'sign'), or a student would be misled. Qualifiers matter: 'could be zero' is "
    "not 'zero', 'every' is not 'some', 'not the same as' is not 'not'. A more general verb for "
    "the same action (for example 'calculate' for 'work out') is fine. Give a short reason in English."
)
SLOT = re.compile(r"\{([A-Za-z_]\w*)\}")
TOKEN = re.compile(r"⟨N(\d+)⟩")


def settings():
    """Project .env, then the environment (which wins), as scripts/i18n_spike.py reads it."""
    import os
    local = {}
    env_path = ROOT / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                local[key.strip()] = value.strip().strip("\"'")
    return {**local, **os.environ}


# --------------------------------------------------------------------------
# Placeholders
# --------------------------------------------------------------------------

def mask(template):
    """'Add {operand} to {operand}' -> ('Add ⟨N1⟩ to ⟨N2⟩', ['operand', 'operand'])."""
    names = []

    def token(match):
        names.append(match.group(1))
        return f"⟨N{len(names)}⟩"

    return SLOT.sub(token, template), names


def unmask(text, names):
    """Put the {slots} back. Returns None unless every token survived exactly once."""
    found = Counter(TOKEN.findall(text))
    if found != Counter(str(i) for i in range(1, len(names) + 1)):
        return None
    return TOKEN.sub(lambda m: "{" + names[int(m.group(1)) - 1] + "}", text)


# --------------------------------------------------------------------------
# Similarity
# --------------------------------------------------------------------------

def normalize(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def chrf(candidate, reference, order=6, beta=2.0):
    """chrF as sacrebleu computes it (whitespace ignored), 0-100."""
    cand = normalize(candidate).replace(" ", "")
    ref = normalize(reference).replace(" ", "")
    precisions, recalls = [], []
    for n in range(1, order + 1):
        c = Counter(cand[i:i + n] for i in range(len(cand) - n + 1))
        r = Counter(ref[i:i + n] for i in range(len(ref) - n + 1))
        if not c or not r:
            continue
        overlap = sum((c & r).values())
        precisions.append(overlap / sum(c.values()))
        recalls.append(overlap / sum(r.values()))
    if not precisions:
        return 100.0 if cand == ref else 0.0
    p = sum(precisions) / len(precisions)
    r = sum(recalls) / len(recalls)
    if p + r == 0:
        return 0.0
    b2 = beta * beta
    return 100 * (1 + b2) * p * r / (b2 * p + r)


def ratio(candidate, reference):
    return 100 * SequenceMatcher(None, normalize(candidate), normalize(reference)).ratio()


# --------------------------------------------------------------------------
# Sarvam
# --------------------------------------------------------------------------

def payload(text, lang):
    """The same body the i18n spike sends for the formal model."""
    return dict(input=text, model=MODEL, source_language_code="en-IN",
                target_language_code=lang, mode="formal", numerals_format="international")


def cached_post(client, prefix, path, body, pace, offline, read):
    """POST once per distinct body; the answer, read(data), is cached on disk."""
    file = CACHE / f"{prefix}-{sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]}.json"
    if file.is_file():
        return json.loads(file.read_text(encoding="utf-8"))
    if offline:
        return None
    for attempt in range(5):
        time.sleep(max(0, pace[0] - time.monotonic()))
        start = time.monotonic()
        pace[0] = start + pace[1]
        try:
            response = client.post(path, json=body)
        except httpx.TimeoutException:
            continue
        if response.status_code == 429 or response.status_code >= 500:
            time.sleep(2 ** attempt * 2)
            continue
        response.raise_for_status()
        record = {**read(response.json()), "seconds": round(time.monotonic() - start, 3)}
        CACHE.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        return record
    raise RuntimeError(f"Sarvam kept failing for {path}: {body}")


def translate(client, text, lang, pace, offline):
    return cached_post(client, lang, "/translate", payload(text, lang), pace, offline,
                       lambda data: {"input": text, "output": data["translated_text"]})


def judge_payload(row, lang):
    schema = {"type": "object", "additionalProperties": False, "required": ["verdict", "reason"],
              "properties": {"verdict": {"type": "string", "enum": list(VERDICTS)},
                             "reason": {"type": "string"}}}
    case = {"language": lang, "ENGLISH": row["english"], "REFERENCE": row["reference"],
            "CANDIDATE": row["sarvam"]}
    return {"model": JUDGE, "temperature": 0, "reasoning_effort": None, "max_tokens": 400,
            "messages": [{"role": "system", "content": JUDGE_PROMPT},
                         {"role": "user", "content": json.dumps(case, ensure_ascii=False)}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "verdict", "strict": True, "schema": schema}}}


def read_verdict(data):
    try:
        answer = json.loads(data["choices"][0]["message"]["content"])
        verdict = answer["verdict"] if answer.get("verdict") in VERDICTS else None
        return {"verdict": verdict, "reason": str(answer.get("reason", ""))}
    except (KeyError, IndexError, TypeError, ValueError):
        return {"verdict": None, "reason": "unreadable answer from the judge"}


def judge(client, row, lang, pace, offline):
    """Does Sarvam's sentence mean the same as the English? Updates row in place."""
    record = cached_post(client, f"judge-{lang}", "/v1/chat/completions", judge_payload(row, lang),
                         pace, offline, read_verdict)
    if record is None:
        row["reason"] += " (meaning not checked: offline)"
        return row
    row["verdict"] = record["verdict"]
    if record["verdict"] == "same_meaning":
        row.update(result="pass", how="same meaning, different wording", reason=record["reason"])
    else:
        row.update(result="fail", how="wrong meaning" if record["verdict"] else "judge error",
                   reason=record["reason"])
    return row


# --------------------------------------------------------------------------
# Run
# --------------------------------------------------------------------------

def evaluate(case, lang, record, threshold):
    english = english_catalog()[case["key"]]
    reference_template = sentence(lang, case["key"], english)
    masked, names = mask(english)
    row = {"key": case["key"], "english": english.format(**case["values"]), "sent": masked}
    if reference_template is None:
        return {**row, "result": "skip", "reason": "no up-to-date catalog translation"}
    reference = reference_template.format(**case["values"])
    row["reference"] = reference
    if record is None:
        return {**row, "result": "skip", "reason": "not cached (offline)"}
    row["sarvam_raw"] = record["output"]
    row["seconds"] = record["seconds"]
    template = unmask(record["output"], names)
    if template is None:
        return {**row, "result": "fail", "how": "placeholder lost", "reason": "placeholder lost or changed",
                "placeholders_ok": False, "chrf": None, "ratio": None}
    candidate = template.format(**case["values"])
    score = chrf(candidate, reference)
    return {**row, "sarvam": candidate, "placeholders_ok": True,
            "chrf": round(score, 1), "ratio": round(ratio(candidate, reference), 1),
            "result": "pass" if score >= threshold else "fail",
            "how": "close wording" if score >= threshold else "low similarity",
            "reason": "" if score >= threshold else f"chrF {score:.1f} < {threshold}"}


def summary(rows, threshold):
    scored = [r for r in rows if r["result"] != "skip"]
    with_slots = [r for r in scored if "⟨N" in r["sent"]]
    chrfs = sorted(r["chrf"] for r in scored if r["chrf"] is not None)
    seconds = sorted(r["seconds"] for r in scored)

    def pct(xs, q):
        return xs[min(len(xs) - 1, int(q * len(xs)))] if xs else None

    return {
        "cases": len(rows),
        "scored": len(scored),
        "skipped": len(rows) - len(scored),
        "pass": sum(r["result"] == "pass" for r in scored),
        "fail": sum(r["result"] == "fail" for r in scored),
        "pass_rate": round(100 * sum(r["result"] == "pass" for r in scored) / len(scored), 1) if scored else None,
        "threshold_chrf": threshold,
        "pass_close_wording": sum(r.get("how") == "close wording" for r in scored),
        "pass_same_meaning": sum(r.get("how") == "same meaning, different wording" for r in scored),
        "fail_placeholder": sum(r.get("how") == "placeholder lost" for r in scored),
        "fail_wrong_meaning": sum(r.get("how") == "wrong meaning" for r in scored),
        "fail_low_similarity_unjudged": sum(r.get("how") == "low similarity" for r in scored),
        "judge_errors": sum(r.get("how") == "judge error" for r in scored),
        "placeholder_survival": f"{sum(r.get('placeholders_ok') is True for r in with_slots)}/{len(with_slots)}",
        "chrf_mean": round(sum(chrfs) / len(chrfs), 1) if chrfs else None,
        "chrf_median": pct(chrfs, 0.5),
        "chrf_min": chrfs[0] if chrfs else None,
        "ratio_mean": round(sum(r["ratio"] for r in scored if r["ratio"] is not None) / len(chrfs), 1) if chrfs else None,
        "pass_at": {t: sum(c >= t for c in chrfs) for t in (30, 40, 50, 60, 70)},
        "latency_p50_s": pct(seconds, 0.5),
        "latency_p95_s": pct(seconds, 0.95),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--lang", choices=sorted(TEXT), required=True)
    parser.add_argument("--threshold", type=float, default=50.0, help="chrF needed to pass (default 50)")
    parser.add_argument("--pace", type=float, default=2.2, help="seconds between requests (default 2.2)")
    parser.add_argument("--offline", action="store_true", help="use cached answers only, send nothing")
    parser.add_argument("--no-judge", action="store_true",
                        help="fail every low-similarity case instead of checking its meaning")
    args = parser.parse_args(argv)

    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    key = settings().get("SARVAM_API_KEY", "")
    if not key and not args.offline:
        parser.exit(2, "Set SARVAM_API_KEY in the project .env or environment first.\n")

    rows = []
    pace = [0.0, args.pace]
    with httpx.Client(base_url="https://api.sarvam.ai", timeout=45,
                      headers={"api-subscription-key": key}) as client:
        for case in cases:
            english = english_catalog()[case["key"]]
            record = translate(client, mask(english)[0], args.lang, pace, args.offline)
            row = evaluate(case, args.lang, record, args.threshold)
            if row.get("how") == "low similarity" and not args.no_judge:
                judge(client, row, args.lang, pace, args.offline)
            rows.append(row)
            score = "  -  " if row.get("chrf") is None else f"{row['chrf']:5.1f}"
            print(f"{row['result'].upper():4}  chrF {score}  {row['key']:40} {row.get('how', '')}", flush=True)

    stats = summary(rows, args.threshold)
    CACHE.mkdir(parents=True, exist_ok=True)
    report = CACHE / f"report-{args.lang}.json"
    report.write_text(json.dumps({"lang": args.lang, "model": MODEL,
                                 "judge": None if args.no_judge else JUDGE, "summary": stats, "rows": rows},
                                 ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(stats, indent=1))
    print(f"Report: {report}")


if __name__ == "__main__":
    main()
