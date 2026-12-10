"""Record which English sentence a Hindi or Kannada checker translation was made from.

Run this after writing or correcting a translation in engine/explain_i18n.py:

    python scripts/explain_i18n_sources.py hi-IN valid.add tip.balanced
    python scripts/explain_i18n_sources.py kn-IN --all

It stores a hash of each key's current English sentence in
engine/explain_i18n_sources.json. When the English later changes, the
translation is treated as missing (the whole explanation falls back to
English) and tests/test_explain_i18n.py lists the stale key, until a
translator updates it and runs this script again.

--all records every translated key of the language: use it only when all of
them have been checked against the current English.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine import explain_i18n  # noqa: E402


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("lang", choices=explain_i18n.LANGUAGES)
    parser.add_argument("keys", nargs="*")
    parser.add_argument("--all", action="store_true", help="record every translated key")
    args = parser.parse_args(argv)

    english = explain_i18n.english_catalog()
    translated = explain_i18n.TEXT[args.lang]
    keys = sorted(translated) if args.all else args.keys
    if not keys:
        parser.error("name the keys to record, or pass --all")
    unknown = [key for key in keys if key not in translated or key not in english]
    if unknown:
        parser.error("not translated or no English source: " + ", ".join(unknown))

    data = dict(explain_i18n.sources())
    entries = dict(data.get(args.lang, {}))
    for key in keys:
        entries[key] = explain_i18n.source_hash(english[key])
    data[args.lang] = dict(sorted(entries.items()))
    explain_i18n.SOURCES_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
    print(f"Recorded {len(keys)} {args.lang} source(s) in {explain_i18n.SOURCES_PATH.name}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
