"""Run the Phase 0 experiment. Default invocation only inventories synthetic inputs."""

import argparse
import base64
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from html import escape
import json
import math
import os
from pathlib import Path
import random
import re
import time
import unicodedata

import httpx
from fastapi.testclient import TestClient

from app import app
from tests.explorer_fixtures import ALL_FIXTURES


ROOT = Path(__file__).resolve().parents[1]
INPUTS = Path(__file__).with_name("spike_inputs")
CACHE = ROOT / ".cache/i18n-spike"
TERMS = json.loads((INPUTS / "terms.json").read_text(encoding="utf-8"))
NUMBER = re.compile(r"[+\-−–]?(?:\d+/\d+|\d*\.\d+|\d+)")
TOKEN = re.compile(r"\{[A-Za-z_]\w*\}|⟨N\d+⟩")
MODELS = ("sarvam-translate:v1", "mayura:v1", "sarvam-105b")
SPEAKERS = {"bulbul:v3": "shubh", "bulbul:v4-flash": "shubh_enhi_ads"}
MATHS = ("x = 3", "x = 10/3", "2.5", "√5", "3 × x", "−4")
PASSAGES = {
    "hi-IN": (
        "पहला समीकरण सुनिए। x = 3। फिर से सुनिए। x = 3। "
        "अब भिन्न वाला समीकरण सुनिए। x = 10/3। दोबारा। x = 10/3। "
        "अब दशमलव संख्या सुनिए। 2.5। फिर से। 2.5। "
        "अब वर्गमूल सुनिए। √5। दोबारा। √5। "
        "अब गुणा का व्यंजक सुनिए। 3 × x। फिर से। 3 × x। "
        "अंत में ऋणात्मक संख्या सुनिए। −4। दोबारा। −4।"
    ),
    "kn-IN": (
        "ಮೊದಲ ಸಮೀಕರಣವನ್ನು ಕೇಳಿ. x = 3. ಮತ್ತೊಮ್ಮೆ ಕೇಳಿ. x = 3. "
        "ಈಗ ಭಿನ್ನರಾಶಿ ಇರುವ ಸಮೀಕರಣವನ್ನು ಕೇಳಿ. x = 10/3. ಮತ್ತೊಮ್ಮೆ. x = 10/3. "
        "ಈಗ ದಶಮಾಂಶ ಸಂಖ್ಯೆಯನ್ನು ಕೇಳಿ. 2.5. ಮತ್ತೊಮ್ಮೆ. 2.5. "
        "ಈಗ ವರ್ಗಮೂಲವನ್ನು ಕೇಳಿ. √5. ಮತ್ತೊಮ್ಮೆ. √5. "
        "ಈಗ ಗುಣಾಕಾರದ ರೂಪವನ್ನು ಕೇಳಿ. 3 × x. ಮತ್ತೊಮ್ಮೆ. 3 × x. "
        "ಕೊನೆಯದಾಗಿ ಋಣ ಸಂಖ್ಯೆಯನ್ನು ಕೇಳಿ. −4. ಮತ್ತೊಮ್ಮೆ. −4."
    ),
}


def settings():
    local = {}
    env_path = ROOT / ".env"
    if env_path.is_file():
        for line in env_path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                local[key.strip()] = value.strip().strip("\"'")
    return {**local, **os.environ}


def masked(source):
    parts = []
    end = 0
    for i, match in enumerate(NUMBER.finditer(source), 1):
        parts.extend((source[end:match.start()], f"⟨N{i}⟩"))
        end = match.end()
    return "".join(parts) + source[end:]


def numbers(source):
    normalized = "".join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in source)
    return Counter(NUMBER.findall(normalized.replace("−", "-").replace("–", "-")))


def spoken(node):
    for field in ("spoken_quick", "spoken_detailed", "spoken_context"):
        if node[field]:
            yield node[field]
    for child in node["children"]:
        yield from spoken(child)


def corpus():
    templates = (INPUTS / "templates.txt").read_text(encoding="utf-8").splitlines()
    trees = []
    with TestClient(app) as client:
        for source, _ in ALL_FIXTURES.values():
            response = client.get("/api/parse-expression", params={"text": source})
            response.raise_for_status()
            trees.append(list(dict.fromkeys(spoken(response.json()))))
    # Include each available glossary term, then sample across all fixture trees.
    samples = {}
    for term in TERMS["hi-IN"]:
        example = next((s for tree in trees for s in tree if term in s.lower()), None)
        if example:
            samples[example] = None
    rng = random.Random(42)
    for tree in trees:
        candidates = [s for s in tree if s not in samples]
        if candidates:
            samples[rng.choice(candidates)] = None
    remaining = sorted({s for tree in trees for s in tree} - samples.keys())
    samples.update(dict.fromkeys(rng.sample(remaining, 30 - len(samples))))
    return templates, list(samples)[:30], trees


@dataclass
class Trial:
    lang: str
    model: str
    group: str
    sample: str
    texts: dict
    dictionary: str = ""

    def request(self):
        if self.group in ("speech", "passage"):
            body = dict(text=self.texts["s0"], language_code=self.lang, model=self.model,
                        speaker=SPEAKERS[self.model], output_audio_codec="mp3")
            if self.dictionary:
                body["dict_id"] = self.dictionary
            return "/text-to-speech", body
        if self.model != "sarvam-105b":
            return "/translate", dict(input=self.texts["s0"], model=self.model,
                                      source_language_code="en-IN", target_language_code=self.lang,
                                      mode="code-mixed" if self.model == "mayura:v1" else "formal",
                                      numerals_format="international")
        schema = {"type": "object", "properties": {k: {"type": "string"} for k in self.texts},
                  "required": list(self.texts), "additionalProperties": False}
        prompt = (f"Translate each value into {self.lang} in native script. Preserve all maths, "
                  "numbers and every {name} and ⟨N1⟩ token exactly, including repetitions. "
                  "Use these maths terms when applicable: " + json.dumps(TERMS[self.lang], ensure_ascii=False))
        return "/v1/chat/completions", {
            "model": self.model, "temperature": 0.1, "reasoning_effort": None, "max_tokens": 8192,
            "messages": [{"role": "system", "content": prompt},
                         {"role": "user", "content": json.dumps(self.texts, ensure_ascii=False)}],
            "response_format": {"type": "json_schema", "json_schema": {
                "name": "translations", "strict": True, "schema": schema}},
        }


def trials(inputs, config, section):
    templates, samples, trees = inputs
    for lang in TERMS:
        if section in ("all", "text"):
            for model in MODELS:
                for group, sources in (("templates", templates), ("raw", samples), ("masked", samples)):
                    for i, source in enumerate(sources):
                        if group == "masked":
                            if not NUMBER.search(source):
                                continue
                            source = masked(source)
                        yield Trial(lang, model, group, str(i), {"s0": source})
            for i, tree in enumerate(trees):
                for group in ("tree_raw", "tree_masked"):
                    values = list(dict.fromkeys(masked(s) for s in tree)) if group == "tree_masked" else tree
                    yield Trial(lang, "sarvam-105b", group, str(i),
                                {f"s{j}": value for j, value in enumerate(values)})
        if section in ("all", "speech"):
            dictionary = config.get("SARVAM_DICT_" + lang[:2].upper())
            for model in SPEAKERS:
                for i, source in enumerate(MATHS):
                    for dict_id in (["", dictionary] if dictionary else [""]):
                        yield Trial(lang, model, "speech", str(i), {"s0": source}, dict_id)
        if section in ("all", "passages"):
            for model in SPEAKERS:
                yield Trial(lang, model, "passage", "0", {"s0": PASSAGES[lang]})


def evaluate(source, target, terms):
    src_tokens = Counter(TOKEN.findall(source))
    clean_source = TOKEN.sub("", source)
    present = [term for term in terms if term in source.lower()]
    return {
        "source": source, "target": target,
        "tokens_ok": (src_tokens == Counter(TOKEN.findall(target))) if src_tokens or TOKEN.search(target) else None,
        "numbers_ok": (numbers(clean_source) == numbers(TOKEN.sub("", target)))
                      if numbers(clean_source) or numbers(TOKEN.sub("", target)) else None,
        "glossary": {term: terms[term] in target for term in present},
        "english_terms": {term: term in target.lower() for term in present},
    }


def save_json(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def record_file(trial, folder):
    path, body = trial.request()
    digest = sha256(json.dumps([path, body], sort_keys=True).encode()).hexdigest()[:16]
    name = f"{trial.lang}-{trial.model.replace(':', '-')}-{trial.group}-{trial.sample}-{digest}"
    return folder / (name + ".json")


def cached_record(record_path):
    if record_path.exists():
        record = json.loads(record_path.read_text(encoding="utf-8"))
        if "audio" not in record or (record_path.parent / record["audio"]).is_file():
            return record


def timed_out_record(trial, seconds):
    return {"lang": trial.lang, "model": trial.model, "group": trial.group,
            "sample": trial.sample, "seconds": seconds, "outcome": "read_timeout",
            "estimated_inr": None, "ids_ok": False,
            "fields": [evaluate(s, "", TERMS[trial.lang]) for s in trial.texts.values()]}


def measure(client, trial, folder, previous_start):
    record_path = record_file(trial, folder)
    record = cached_record(record_path)
    if record is not None:
        return record
    path, body = trial.request()
    # Pace the entire run below 60 requests/min. Exclude this wait from latency.
    time.sleep(max(0, previous_start[0] + 1.1 - time.monotonic()))
    previous_start[0] = start = time.monotonic()
    try:
        response = client.post(path, json=body)
    except httpx.ReadTimeout:
        if trial.group in ("speech", "passage"):
            raise
        record = timed_out_record(trial, time.monotonic() - start)
        save_json(record_path, record)
        return record
    elapsed = time.monotonic() - start
    response.raise_for_status()
    data = response.json()
    record = {"lang": trial.lang, "model": trial.model, "group": trial.group,
              "sample": trial.sample, "seconds": elapsed, "request_id": data.get("request_id") or data.get("id")}
    if trial.group in ("speech", "passage"):
        audio_path = record_path.with_suffix(".mp3")
        audio = base64.b64decode(data["audios"][0], validate=True)
        if not audio:
            raise ValueError("Empty speech response")
        audio_path.write_bytes(audio)
        record.update(audio=audio_path.name, text=body["text"], dictionary=trial.dictionary,
                      estimated_inr=len(body["text"]) * (3 if trial.model == "bulbul:v3" else 2) / 1000)
    else:
        if trial.model == "sarvam-105b":
            outputs = json.loads(data["choices"][0]["message"]["content"])
            usage = data["usage"]
            cost = (usage["prompt_tokens"] * 10 + usage["completion_tokens"] * 25) / 1_000_000
        else:
            outputs = {"s0": data["translated_text"]}
            cost = len(body["input"]) * 2 / 1000
        if not isinstance(outputs, dict):
            raise ValueError("Expected a JSON object containing translations")
        record["estimated_inr"] = cost
        record["fields"] = [evaluate(source, outputs.get(k, "") if isinstance(outputs.get(k), str) else "",
                                     TERMS[trial.lang]) for k, source in trial.texts.items()]
        record["ids_ok"] = set(outputs) == set(trial.texts)
    save_json(record_path, record)
    return record


def summarize(records):
    groups = {}
    for record in records:
        key = "/".join(record[k] for k in ("lang", "model", "group"))
        groups.setdefault(key, []).append(record)
    summary = {}
    for key, rows in groups.items():
        times = sorted(row["seconds"] for row in rows)
        fields = [f for row in rows for f in row.get("fields", [])]
        stats = {metric: [f[metric] for f in fields if f[metric] is not None]
                 for metric in ("tokens_ok", "numbers_ok")}
        for metric in ("glossary", "english_terms"):
            stats[metric] = [ok for f in fields for ok in f[metric].values()]
        priced = [row["estimated_inr"] for row in rows if row["estimated_inr"] is not None]
        cost = sum(priced)
        summary[key] = {
            "requests": len(rows), "p50_s": times[math.ceil(len(times) * .5) - 1],
            "p95_s": times[math.ceil(len(times) * .95) - 1],
            "read_timeouts": sum(row.get("outcome") == "read_timeout" for row in rows),
            "unpriced_calls": len(rows) - len(priced),
            "estimated_inr": cost, "estimated_inr_per_request": cost / len(priced) if priced else None,
            "missing_or_extra_ids": sum(row.get("ids_ok") is False for row in rows),
            "empty_fields": sum(not f["target"].strip() for f in fields),
            **{metric: {"passed": sum(values), "eligible": len(values)} for metric, values in stats.items()},
        }
    return summary


def decision_rows(groups):
    """Use numbered explorer tokens for masking, named catalog slots have a separate score."""
    decisions = {}
    for lang in TERMS:
        formal = groups.get(f"{lang}/sarvam-translate:v1/masked")
        if not formal or not formal["tokens_ok"]["eligible"]:
            continue
        single = formal["tokens_ok"]
        single_rate = single["passed"] / single["eligible"]
        masked_input = single_rate >= .95
        group = "tree_masked" if masked_input else "tree_raw"
        batch = groups.get(f"{lang}/sarvam-105b/{group}")
        token_batch = groups.get(f"{lang}/sarvam-105b/tree_masked")
        if not batch or not token_batch or not token_batch["tokens_ok"]["eligible"]:
            continue
        tree_tokens = token_batch["tokens_ok"]
        tree_rate = tree_tokens["passed"] / tree_tokens["eligible"]
        use_chat = tree_rate >= single_rate and batch["p95_s"] <= 1.5
        decisions[lang] = {
            "mask_explorer_numbers": masked_input,
            "explorer_translation_model": "sarvam-105b" if use_chat else "sarvam-translate:v1",
            "single_field_token_survival": single_rate,
            "whole_tree_token_survival": tree_rate,
            "whole_tree_p95_s": batch["p95_s"],
        }
    return decisions


def cost_estimates(trees):
    # On both /translate models each unique uncached string is billed once.
    result = {}
    for mode in ("raw", "masked"):
        costs = []
        for tree in trees:
            unique = {masked(s) if mode == "masked" else s for s in tree}
            costs.append(sum(map(len, unique)) * 2 / 1000)
        result[mode] = {"trees": len(trees), "mean_tree_inr": sum(costs) / len(costs),
                        "min_tree_inr": min(costs), "max_tree_inr": max(costs)}
    return result


def listening_sheet(records, folder):
    clips = sorted((r for r in records if "audio" in r),
                   key=lambda r: (r["group"] != "passage", r["lang"], int(r["sample"]), r["model"], r["dictionary"]))
    if not clips:
        return
    rows = []
    for clip in clips:
        description = "All six expressions, each repeated" if clip["group"] == "passage" else clip["text"]
        label = " ".join((clip["lang"], description, clip["model"], clip["dictionary"]))
        rows.append(f'<tr><th scope="row">{escape(clip["lang"])}</th><td>{escape(description)}</td>'
                    f'<td>{escape(clip["model"])}</td><td>{escape(clip["dictionary"] or "Default")}</td>'
                    f'<td><audio controls preload="none" aria-label="{escape(label)}" '
                    f'src="{escape(clip["audio"])}"></audio></td></tr>')
    page = """<!doctype html>
<html lang="en"><meta charset="utf-8"><title>Maths pronunciation review</title>
<style>body{font:1.1rem system-ui;max-width:64rem;margin:2rem auto;padding:0 1rem}
th,td{padding:.5rem;text-align:left;border-bottom:1px solid #bbb}</style>
<h1>Maths pronunciation review</h1>
<p>Play each clip and record exactly what you heard, including the operator and every number.
Compare the two voices for the same expression. In the long tracks the order is
x = 3, x = 10/3, 2.5, √5, 3 × x, −4. Each expression plays twice.</p>
<table><caption>Hindi and Kannada recordings from the live experiment</caption>
<thead><tr><th>Language</th><th>Expression</th><th>Model</th><th>Dictionary</th><th>Recording</th></tr></thead>
<tbody>""" + "\n".join(rows) + "</tbody></table></html>"
    (folder / "listen.html").write_text(page, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--live", action="store_true", help="Send paid requests to Sarvam")
    action.add_argument("--report", action="store_true", help="Rebuild the report offline from completed trials")
    parser.add_argument("--section", choices=("all", "text", "speech", "passages"), default="all")
    args = parser.parse_args()
    inputs = corpus()
    config = settings()
    jobs = list(trials(inputs, config, args.section))
    print(f"{len(inputs[0])} templates, {len(inputs[1])} explorer samples, {len(inputs[2])} whole trees.")
    print(f"{len(jobs)} planned requests for both languages.")
    if args.report:
        records = [cached_record(record_file(job, CACHE)) for job in jobs]
        if None in records:
            parser.exit(1, f"{records.count(None)} trials missing. Use --live to collect them.\n")
    elif not args.live:
        print("Offline inventory complete. Pass --live to collect measurements.")
        return
    else:
        if not config.get("SARVAM_API_KEY"):
            parser.exit(2, "Set SARVAM_API_KEY in the project .env or environment first.\n")
        CACHE.mkdir(parents=True, exist_ok=True)
        records = []
        previous_start = [0.0]
        with httpx.Client(base_url="https://api.sarvam.ai", timeout=45,
                          headers={"api-subscription-key": config["SARVAM_API_KEY"]}) as client:
            for job in jobs:
                try:
                    records.append(measure(client, job, CACHE, previous_start))
                except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
                    problem = f"HTTP {exc.response.status_code}" if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__
                    parser.exit(1, f"{job.lang} {job.model} {job.group} {job.sample}: {problem}. "
                                "Completed trials are saved. Rerun to resume.\n")
    report = CACHE / f"summary-{args.section}.json"
    groups = summarize(records)
    save_json(report, {"groups": groups, "explorer_decisions": decision_rows(groups),
                       "translate_tree_cost_estimates": cost_estimates(inputs[2])})
    listening_sheet(records, CACHE)
    print(f"Measurements and per-field comparisons saved under {CACHE}. Summary: {report.name}")


if __name__ == "__main__":
    main()
