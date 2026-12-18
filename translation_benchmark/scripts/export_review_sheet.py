from random import Random

from openpyxl import load_workbook

from ..common import DATA, LANGUAGES, arguments, read, save
from ..evaluation.human_evaluation import ERRORS, FIELDS
from ..workbook import write_book


def export(out, seed):
    folder = out / "review"
    folder.mkdir(exist_ok=True)
    rng = Random(seed)
    for lang in LANGUAGES:
        path = folder / f"{lang}_reference_review.csv"
        if not path.exists():
            save(path, read(DATA / f"reference_{lang}.csv"))
    challenge = folder / "validity_challenge_review.csv"
    if not challenge.exists():
        rows = read(DATA / "validity_challenge.csv")
        for r in rows:
            r["error_category"] = ""
            del r["split"]
        save(challenge, rows)

    raw = read(out / "raw_translations.csv")
    path = folder / "blinded_translation_review.xlsx"
    fields = ["sample_id", "english_text", "translated_text", *FIELDS]
    existing = {}
    if path.exists():
        book = load_workbook(path, read_only=True)
        for lang in LANGUAGES:
            values = book[lang].values
            if list(next(values)) != fields:
                raise ValueError("Review columns changed. Preserve the original workbook.")
            for values_row in values:
                existing[lang, values_row[0]] = dict(zip(fields, values_row))
        book.close()
    previous_count = len(existing)
    tables = {}
    for lang in LANGUAGES:
        rows = []
        for r in raw:
            if r["target_language"] != lang or not r["translated_text"]:
                continue
            item = {k: r[k] for k in fields[:3]}
            previous = existing.pop((lang, r["sample_id"]), None)
            if previous and any(previous[k] != item[k] for k in item):
                raise ValueError("Changed translation. Preserve the original workbook.")
            rows.append(previous or dict(item, review_status="pending"))
        rng.shuffle(rows)
        tables[lang] = rows, fields
        test = folder / f"{lang}_listening.csv"
        if not test.exists() and rows:
            chosen = [r for r in rows if r["english_text"].startswith(("Add ", "Subtract ", "Divide ", "Multiply "))]
            save(test, [dict(sample_id=r["sample_id"], translated_text=r["translated_text"],
                      learner_code="", tts_engine="", voice="", speech_rate="", response="", correct="")
                        for r in chosen[:6]])
    if existing:
        raise ValueError("Missing prior results. Refusing to discard reviews.")
    tables["Error categories"] = ([dict(category=c) for c in ERRORS], ["category"])
    if not path.exists() or sum(len(tables[l][0]) for l in LANGUAGES) > previous_count:
        write_book(path, tables, FIELDS)
    print("Review files:", folder)


if __name__ == "__main__":
    a = arguments()
    export(a.output_dir, a.seed)
