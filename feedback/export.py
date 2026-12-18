"""Local UTF-8 CSV export. With no output path, print to the terminal."""

import argparse
import csv
import sys
from contextlib import closing
from pathlib import Path

from .storage import connect, database_path


def export(stream):
    with closing(connect()) as db:
        rows = db.execute("SELECT * FROM feedback ORDER BY timestamp_utc, feedback_id")
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(column[0] for column in rows.description)
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=["csv"], default="csv")
    parser.add_argument("--output", type=Path)
    path = parser.parse_args().output
    if path is None:
        export(sys.stdout)
    else:
        if path.suffix.lower() != ".csv" or path.resolve() == database_path().resolve():
            parser.error("Choose a separate .csv file")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf-8", newline="") as stream:
            export(stream)


if __name__ == "__main__":
    main()
