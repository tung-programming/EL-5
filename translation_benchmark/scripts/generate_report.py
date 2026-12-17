from ..common import arguments, load, read


def value(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.4f}"
    return str(v).replace("|", "\\|").replace("\n"," ")


def table(rows, fields=None, empty="Pending independent review."):
    if not rows:
        return empty
    fields = fields or list(dict.fromkeys(k for r in rows for k in r))
    return "\n".join(["| "+" | ".join(k.replace("_", " ") for k in fields)+" |",
               "|"+"---|"*len(fields), *["| "+" | ".join(value(r.get(k)) for k in fields)+" |" for r in rows]])


def report(out):
    ev = load(out / "evaluation.json")
    data, config = ev["tables"], ev["config"]
    meta = load(out / "benchmark_manifest.json")
    ds = config["dataset"]
    plots = load(out / "plots/index.json") if (out / "plots/index.json").exists() else {}
    raw = read(out / "raw_translations.csv")
    smoke_path = out / "smoke_test_results.csv"
    smoke = read(smoke_path) if smoke_path.exists() else []
    unresolved = sum(r["auto_unknown"] for r in data["summary"])
    successful = sum(r["successes"] for r in data["summary"])
    reviewed = sum(r["reviewed"] for r in data["summary"])
    sections = ["# Local algebra translation study",
        "## Research question",
        "Can students rely on the mathematical instructions they hear in Kannada and Hindi? "
        "This experiment measures translation fidelity and runtime. Listening comprehension needs a separate student study.",
        "## Main findings",
        f"Of {len(raw)} attempted translations, {successful} finished with nonempty text and an end token. "
        f"The validator left {unresolved} unresolved ({unresolved/len(raw):.1%}). "
        f"Independent reviewers have resolved {reviewed} mathematical judgments. "
        "Completion and automatic preservation rates cannot establish translation accuracy.",
        *[f"**{r['language'].title()}** completed {r['successes']} of {r['attempts']} requests. "
          f"Median latency was {r['median_ms']:.0f} ms and the 95th percentile was {r['p95_ms']:.0f} ms."
          for r in data["performance_metrics"] if r["successes"]],
        "Start review with changed verdicts and unbalanced brackets. Check the repeated phrases and "
        "the expression explorer clips before playing them to learners.",
        "## Model and scope",
        "Meta’s [NLLB-200 Distilled 600M](https://huggingface.co/facebook/nllb-200-distilled-600M) "
        "is a multilingual encoder–decoder Transformer selected for evaluation on a low-memory laptop. "
        "The model card specifies CC BY-NC 4.0, with attribution and non-commercial use, and excludes production deployment. "
        "Algebra is a specialized use outside the general-domain training focus. No other model was evaluated. "
        "The checker’s mathematical verdicts remain unchanged.",
        "## Corpus and protocol",
        f"Version {ds['version']}, seed {ds['seed']}, SHA-256 {ds['sha256']}. "
        f"The 200 unique English explanations include {ds['authentic']} saved checker and explorer examples. "
        "The remaining prompts are authored exercises. Shared templates limit generalization.",
        table([dict(category=k, count=v) for k,v in ds["categories"].items()]),
        "The [Transformers generation procedure](https://huggingface.co/docs/transformers/model_doc/nllb) uses English eng_Latn "
        "and forces kan_Knda or hin_Deva. Inputs over 512 tokens raise an error. Missing end tokens flag truncation. "
        "Each saved output stays unchanged, including repetitions and partial sentences.",
        "## Run environment",
        table([dict(setting=k, observed=meta.get(k)) for k in
               "model model_revision os python torch transformers cuda_runtime gpu ram_mb vram_mb device precision batch_size generation".split()]),
        "## Kannada and Hindi results", table(data["summary"]),
        "Success requires nonempty output with a terminal token. Quality and human scores apply only to the indicated reviewed subset. "
        "An em dash indicates unavailable or undefined values.",
        table(data["translation_quality_metrics"]),
        "SacreBLEU measures corpus BLEU (13a), chrF++ (word order 2) and TER (lower is better) against approved references. "
        "Exact match uses NFC, collapsed whitespace and case-sensitive comparison with either approved wording. "
        "Truncated nonempty outputs remain eligible. Empty failures remain in performance counts.",
        "## Mathematical preservation",
        "Rule-based checks compare normalized numerals, signs, equations, terminology and clause roles. "
        "A full supported instruction pattern is required for automatic acceptance. Other wording can yield unknown. "
        "Pass percentages use all applicable checks including unknowns. Non-applicable checks are excluded. "
        "The human validity and critical error rates use resolved independent judgments.",
        table(data["category_validity"]),
        "## Validator classification",
        "Valid is positive. Rows are actual human labels and columns are validator predictions. "
        "False acceptance means an invalid translation was accepted. Coverage is the decided fraction. "
        "Decided metrics omit abstentions and conservative accuracy counts each abstention against accuracy. "
        "Normalized rows divide by actual class counts. Undefined rates stay blank. "
        "Challenge stimuli are synthetic, with separate development examples excluded from scoring.",
        table(data["classification_metrics"]), table(data["confusion_matrices"]),
        "## Error analysis",
        "Automatic flags are hypotheses. One translation can contribute several flags. Percentages use the flag count within each source and language.",
        table(data["error_distribution"], empty="No flags recorded."),
        table([dict(language=r["target_language"], sample=r["sample_id"], status=r["status"],
                    source=r["english_text"], excerpt=r["translated_text"][:90]) for r in raw if r["status"]!="success"],
              empty="All rows completed."),
        "See [individual errors](mathematical_error_analysis.csv) and [check evidence](mathematical_validity_results.csv).",
        "## Student understandability",
        "Native reviewers score mathematical accuracy, simplicity, meaning, grammar and spoken naturalness from 1 to 5 "
        "with weights 40, 30, 15, 10 and 5 percent. A critical error remains disqualifying regardless of fluency. "
        "Use one fixed voice, engine and rate per language. Listening responses are recorded separately from translation time.",
        table(data["reviewer_agreement"], empty="Pairwise agreement awaits overlapping reviewer labels."),
        table(data["comprehension_results"]),
        "## Computational performance",
        "Model size is the local inference payload. All memory and size fields marked mb are MiB. "
        "Loading excludes checksum and environment checks. Cold latency is the first warm-up request after loading. "
        "CUDA synchronization brackets generation including tokenization and decoding. Successful requests supply latency statistics. "
        "Batch time is divided by batch count. Throughput is successes per timed second across all attempts. "
        "Windows reports process peak working set. GPU allocation and reservation use PyTorch peaks. "
        "Timeout counts reflect raised timeouts. No TTS or external calls were timed.",
        table(data["performance_metrics"]), table(meta["sessions"]),
        "## Review status and limitations",
        "Each language needs 200 independent references and judgments for every generated output, plus approval of challenge labels. "
        "Only rows marked approved enter review-based metrics. Resolve reviewer ties before interpretation. "
        "A low rule coverage requires more human checks. Exact phrasing, code mixing, inflections, number words and "
        "equivalent equation rearrangements can confound the rules. A reviewer should check whether the denominator and "
        "other mathematical terms survive when listening. No deployment recommendation follows from these results.",
        "## Next comparison",
        "Freeze the corpus hash, independent references, challenge split and reviewer rubric. Add a model adapter in a separate "
        "run directory and compare the same examples under disclosed hardware settings.",
        "## Figures",
        *[f"![{name.replace('_',' ')}](plots/{name}.png)" for name in plots.get("generated", [])],
        "Skipped figures await independent review or sufficient data. "+", ".join(plots.get("skipped",{})),
        "## Smoke translations",
        table(smoke, ["sample_id","english_text","target_language","translated_text","latency_ms","peak_vram_mb","predicted_validity"],
              "Smoke results unavailable.")]
    (out / "benchmark_report.md").write_text("\n\n".join(sections)+"\n", encoding="utf8")
    print(out / "benchmark_report.md")


if __name__ == "__main__":
    report(arguments().output_dir)
