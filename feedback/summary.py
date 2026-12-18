"""Summarize perceived explanation quality from the local feedback database."""

from contextlib import closing

from .storage import connect

GROUPS = ("language", "feature", "explanation_type", "operation_type", "mistake_category", "translation_source")


def counts(good, bad):
    total = good + bad
    positive = 100 * good / total if total else 0
    negative = 100 * bad / total if total else 0
    return f"Total {total} | Good {good} ({positive:.2f}%) | Bad {bad} ({negative:.2f}%)"


def summary():
    with closing(connect()) as db:
        db.execute("BEGIN")
        tally = "COUNT(CASE WHEN rating='good' THEN 1 END), COUNT(CASE WHEN rating='bad' THEN 1 END)"
        lines = [counts(*db.execute(f"SELECT {tally} FROM feedback").fetchone())]
        for field in GROUPS:
            rows = db.execute(
                f"SELECT {field}, {tally} FROM feedback WHERE {field} IS NOT NULL "
                f"GROUP BY {field} ORDER BY {field}"
            )
            lines.append(f"\n{field}")
            lines.extend(f"  {key}  {counts(good, bad)}" for key, good, bad in rows)
        return "\n".join(lines)


if __name__ == "__main__":
    print(summary())
