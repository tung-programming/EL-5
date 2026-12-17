"""Atomic per-batch checkpoints. Smoke runs use the same adapter and measurement path."""
import json
from datetime import datetime, timezone
from time import perf_counter

import psutil
import torch

from ..common import DATA, LANGUAGES, arguments, digest, dump, load, read, save
from ..models.nllb import NLLB, inspect_files
from .check_environment import environment

SMOKE = [
    "Subtract 5 from both sides of the equation.",
    "Divide both sides by negative 3.",
    "The current algebraic step is invalid.",
    "The denominator cannot be zero.",
    "Dividing both sides by x may remove a valid solution.",
    "Combine the like terms on the left-hand side.",
    "Expand the brackets using the distributive property.",
    "The coefficient of x is negative 3.",
    "The two equations have the same solution set.",
    "The system could not determine whether this step is valid.",
]


def sync(device):
    if device == "cuda":
        torch.cuda.synchronize()


def measure(model, batch, lang, meta):
    device = meta["device"]
    if device == "cuda":
        torch.cuda.reset_peak_memory_stats()
    process = psutil.Process()
    ram = process.memory_info().rss
    sync(device)
    start = perf_counter()
    error = status = ""
    try:
        results = model.batch([s["english_text"] for s in batch], lang)
        sync(device)
        if len(results) != len(batch):
            raise ValueError("Unexpected output count")
    except Exception as exc:
        error = f"{type(exc).__name__}: {exc}"
        status = "timeout" if isinstance(exc, TimeoutError) else "failed"
        results = [("", False)] * len(batch)
    elapsed = (perf_counter() - start) * 1000
    mem = process.memory_info()
    peak = getattr(mem, "peak_wset", max(ram, mem.rss))
    for sample, (text, truncated) in zip(batch, results):
        outcome = status or ("truncated" if truncated else "success" if text.strip() else "failed")
        yield dict(sample_id=sample["sample_id"], category=sample["category"],
                   model=meta["model"], model_revision=meta["model_revision"],
                   source_language="eng_Latn", target_language=lang, english_text=sample["english_text"],
                   translated_text=text, device=device, precision=meta["precision"],
                   latency_ms=elapsed / len(batch), batch_latency_ms=elapsed, batch_count=len(batch),
                   peak_ram_mb=peak / 2**20,
                   peak_vram_mb=torch.cuda.max_memory_allocated() / 2**20 if device == "cuda" else None,
                   reserved_vram_mb=torch.cuda.max_memory_reserved() / 2**20 if device == "cuda" else None,
                   generation_config=json.dumps(meta["generation"]), status=outcome,
                   error_message=error or {"truncated": "No EOS before token limit",
                                           "failed": "Empty translation"}.get(outcome, ""))


def remaining(samples, rows, lang, resume):
    done = {r["sample_id"] for r in rows if r["target_language"] == lang}
    if not resume and any(s["sample_id"] in done for s in samples):
        raise ValueError("Results already exist. Use --resume or a fresh --output-dir.")
    return [s for s in samples if s["sample_id"] not in done]


def check_smoke(path, identity):
    if not all((path / name).exists() for name in ("smoke_manifest.json", "smoke_test_results.csv")):
        raise FileNotFoundError("Run translation_benchmark.scripts.smoke_test in this output directory first.")
    meta = load(path / "smoke_manifest.json")
    rows = read(path / "smoke_test_results.csv")
    expected = {(lang, text) for lang in LANGUAGES for text in SMOKE}
    passed = {(r["target_language"], r["english_text"]) for r in rows
              if r["status"] == "success" and r["translated_text"].strip()}
    if meta["identity"] != identity or passed != expected or len(rows) != len(expected):
        raise ValueError("Run smoke_test successfully with these settings first.")


def run(a, smoke=False):
    out = a.output_dir
    model = NLLB(a)
    meta = environment(a) | inspect_files(a.model_path)
    identity = dict(files=meta["files"], device=a.device, precision=a.precision,
                    generation=model.generation, batch_size=a.batch_size, seed=a.seed,
                    torch=meta["torch"], transformers=meta["transformers"])
    if smoke:
        samples = [dict(sample_id=f"S{i:02}", english_text=t, category="smoke")
                   for i, t in enumerate(SMOKE, 1)]
        path, manifest = out / "smoke_test_results.csv", out / "smoke_manifest.json"
        rows = []
    else:
        check_smoke(out, identity)
        source = DATA / "english_explanations.csv"
        samples = read(source)[:a.limit]
        identity["dataset_sha256"] = digest(source)
        if load(DATA / "dataset_manifest.json")["sha256"] != identity["dataset_sha256"]:
            raise ValueError("Dataset changed. Check dataset_manifest.json.")
        path, manifest = out / "raw_translations.csv", out / "benchmark_manifest.json"
        rows = read(path) if path.exists() else []
    sessions = []
    if rows:
        previous = load(manifest)
        if previous["identity"] != identity:
            raise ValueError("Different run configuration. Choose another --output-dir.")
        sessions = previous["sessions"]
    languages = list(LANGUAGES) if smoke or a.language == "all" else [a.language]
    todo = {lang: remaining(samples, rows, lang, a.resume) for lang in languages}
    if not any(todo.values()):
        for lang in languages:
            subset = [r for r in rows if r["target_language"] == lang]
            if subset:
                save(out / f"{lang}_translations.csv", subset)
        print("All requested rows already recorded.")
        return
    meta.update(identity=identity, generation=model.generation, batch_size=a.batch_size, sessions=sessions)
    torch.manual_seed(a.seed)
    try:
        start = perf_counter()
        model.load()
        sync(a.device)
        loading = perf_counter() - start
        print("Loaded", meta["model"], model.ids, loading, "seconds", flush=True)
        start = perf_counter()
        model.translate("Add two to both sides.", languages[0])
        sync(a.device)
        cold = (perf_counter() - start) * 1000
        sessions.append(dict(started=datetime.now(timezone.utc).isoformat(), loading_s=loading,
                             cold_ms=cold, languages=languages, first_row=len(rows) + 1))
        meta.update(language_ids=model.ids, loading_s=loading, cold_ms=cold)
        dump(manifest, meta)
        for lang, pending in todo.items():
            for i in range(0, len(pending), a.batch_size):
                group = list(measure(model, pending[i:i + a.batch_size], lang, meta))
                rows.extend(group)
                save(path, rows)
                if not smoke:
                    save(out / f"{lang}_translations.csv", [r for r in rows if r["target_language"] == lang])
                if smoke or len(rows) % 20 == 0:
                    for r in group:
                        print(len(rows), lang, r["english_text"], r["translated_text"],
                              round(r["latency_ms"]), "ms", r["peak_vram_mb"], "MiB",
                              r["status"], r["error_message"], flush=True)
                if any("out of memory" in r["error_message"].lower() for r in group):
                    raise RuntimeError("OOM recorded. Free VRAM, use batch 1 or explicitly select CPU FP32.")
    finally:
        model.unload()
    if smoke:
        check_smoke(out, identity)


if __name__ == "__main__":
    run(arguments(True))
