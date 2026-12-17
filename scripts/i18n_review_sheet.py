"""Write the review sheet for the hand-written Hindi and Kannada checker sentences.

    python scripts/i18n_review_sheet.py
    python scripts/i18n_review_sheet.py --out somewhere.csv

One row per sentence of engine/explain_i18n.py: the English, the current
Hindi and Kannada, Sarvam's translation as a second opinion (where
scripts/sarvam_translation_eval.py has cached one), and empty columns for the
reviewer. Rows with automatic hints in `flags` come first. The file is UTF-8
with a BOM so Excel shows Devanagari and Kannada; Google Sheets opens it too.
See docs/i18n_review.md for how to fill it in.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.explain_i18n import TEXT, english_catalog, sentence  # noqa: E402
from scripts.sarvam_translation_eval import mask, unmask  # noqa: E402

INPUTS = ROOT / "scripts/spike_inputs"
REPORTS = ROOT / ".cache/sarvam-eval"
OUT = ROOT / "docs/review/explain_i18n_review.csv"
LANGS = {"hi-IN": "hindi", "kn-IN": "kannada"}
SHORT = {"hi-IN": "hi", "kn-IN": "kn"}
# Words the catalog uses consistently that are not in the spike glossary.
EXTRA_TERMS = {"hi-IN": {"side": "पक्ष", "bracket": "कोष्ठक"},
               "kn-IN": {"side": "ಭಾಗ", "bracket": "ಆವರಣ"}}
COLUMNS = ["key", "english",
           "hindi", "hindi_sarvam", "hindi_ok", "hindi_fix",
           "kannada", "kannada_sarvam", "kannada_ok", "kannada_fix",
           "flags", "notes"]
LOW_SIMILARITY = 40
# A {slot} with a Kannada letter straight after it: a case ending glued to a
# number or expression, which the voice can read badly (docs/i18n_review.md).
KANNADA_SUFFIX = re.compile(r"\}[ಀ-೿]")


def sample_values():
    """Example values for the {slots}, so the reviewer can picture the sentence."""
    cases = json.loads((INPUTS / "translation_cases.json").read_text(encoding="utf-8"))["cases"]
    return {c["key"]: c["values"] for c in cases}


def sarvam_rows():
    """{lang: {key: row}} from the eval reports, if they have been run."""
    found = {}
    for lang in LANGS:
        path = REPORTS / f"report-{lang}.json"
        if path.is_file():
            rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
            found[lang] = {r["key"]: r for r in rows}
    return found


def sarvam_template(row, english):
    """Sarvam's answer with the {slots} put back, if it was made from today's English."""
    masked, names = mask(english)
    if not row or row.get("sent") != masked or "sarvam_raw" not in row:
        return ""
    return unmask(row["sarvam_raw"], names) or "(Sarvam lost a placeholder) " + row["sarvam_raw"]


def flags_for(key, english, texts, sarvam, terms):
    flags = []
    for lang, text in texts.items():
        short = SHORT[lang]
        if text is None:
            flags.append(f"{short}: missing or out of date")
            continue
        for term, word in {**terms[lang], **EXTRA_TERMS[lang]}.items():
            if re.search(rf"\b{re.escape(term)}s?\b", english, re.I) and word not in text:
                flags.append(f"{short}: '{term}' is not the glossary word {word}")
        row = sarvam.get(lang, {}).get(key)
        if (row and row.get("sent") == mask(english)[0] and row.get("chrf") is not None
                and row["chrf"] < LOW_SIMILARITY):
            flags.append(f"{short}: Sarvam phrased it very differently, check which is clearer")
    kannada = texts.get("kn-IN")
    if kannada and KANNADA_SUFFIX.search(kannada):
        flags.append("kn: ending glued to a {value}, listen to it")
    return flags


def rows():
    english_all = english_catalog()
    values = sample_values()
    sarvam = sarvam_rows()
    terms = json.loads((INPUTS / "terms.json").read_text(encoding="utf-8"))
    out = []
    for key in sorted(set(TEXT["hi-IN"]) | set(TEXT["kn-IN"])):
        english = english_all.get(key)
        if english is None:
            continue
        texts = {lang: sentence(lang, key, english) for lang in LANGS}
        row = {"key": key, "english": english}
        for lang, name in LANGS.items():
            row[name] = texts[lang] or ""
            row[f"{name}_sarvam"] = sarvam_template(sarvam.get(lang, {}).get(key), english)
            row[f"{name}_ok"] = row[f"{name}_fix"] = ""
        row["flags"] = "; ".join(flags_for(key, english, texts, sarvam, terms))
        sample = values.get(key)
        row["notes"] = ("e.g. " + ", ".join(f"{k} = {v}" for k, v in sample.items())) if sample else ""
        out.append(row)
    out.sort(key=lambda r: (r["flags"] == "", r["key"]))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    table = rows()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(table)
    flagged = sum(bool(r["flags"]) for r in table)
    print(f"{len(table)} sentences, {flagged} flagged, written to {args.out}")


if __name__ == "__main__":
    main()
