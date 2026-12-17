import argparse
import csv
import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "datasets"
LANGUAGES = {"kannada": "kan_Knda", "hindi": "hin_Deva"}


def arguments(inference=False):
    defaults = yaml.safe_load((ROOT / "config.yaml").read_text())
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "results")
    parser.add_argument("--seed", type=int, default=defaults["seed"])
    if inference:
        parser.add_argument("--model-path", type=Path, default=defaults["model_path"])
        parser.add_argument("--language", choices=["all", *LANGUAGES], default="all")
        parser.add_argument("--device", choices=["cuda", "cpu"], default=defaults["device"])
        parser.add_argument("--precision", choices=["fp16", "fp32"], default=defaults["precision"])
        parser.add_argument("--resume", action="store_true")
        parser.add_argument("--limit", type=int)
        for key in ("batch_size", "num_beams", "max_new_tokens"):
            parser.add_argument("--" + key.replace("_", "-"), type=int, default=defaults[key])
    a = parser.parse_args()
    if inference:
        if a.device == "cpu" and a.precision != "fp32":
            parser.error("CPU requires --precision fp32")
        if min(a.batch_size, a.num_beams, a.max_new_tokens, a.limit if a.limit is not None else 1) < 1:
            parser.error("Use positive limits and generation parameters.")
    a.output_dir.mkdir(parents=True, exist_ok=True)
    return a


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(path, rows, columns=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns or list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)
    temp.replace(path)


def dump(path, data):
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf8")
    temp.replace(path)


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))
