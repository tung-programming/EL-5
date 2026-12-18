# NLLB-200 algebra translation benchmark

This Python 3.11 module runs outside the web application. It never calls a translation API, TTS service or the mathematical verifier. Use it only for academic evaluation. Meta lists [NLLB-200 Distilled 600M](https://huggingface.co/facebook/nllb-200-distilled-600M) under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). Attribute Meta and retain the license when sharing. The model card excludes production deployment and certified translations. The experiment uses [Transformers language forcing](https://huggingface.co/docs/transformers/model_doc/nllb) with eng_Latn as the source.

## Start here

Run PowerShell from the repository root. The measured run already exists in `translation_benchmark/results/`. Read [the report](results/benchmark_report.md), [smoke translations](results/smoke_test_results.csv), [Excel summary](results/nllb_translation_benchmark.xlsx) and [review files](results/review/). All run outputs, model binaries and the virtual environment are ignored by Git. Back up reviews locally before editing. Generated workbooks are values exported by Python. Recalculate through the commands below.

```powershell
Set-Location 'D:\5th sem\Main EL\EL'
$py = '.\benchmark_env\Scripts\python.exe'
$env:PYTHONUTF8 = '1'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
& $py -m translation_benchmark.scripts.check_environment
& $py -m pytest -q translation_benchmark/tests
```

The existing environment already passed dependency and GPU checks. For a new environment only, use `py -3.11 -m venv benchmark_env`, then install PyTorch and the isolated requirements. If CUDA is unavailable, check `nvidia-smi` and confirm the selected Python is the benchmark environment. For this laptop's working build use the commands below. A CUDA-capable driver alone cannot enable a CPU-only wheel.

```powershell
& $py -m pip install --upgrade torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128
& $py -m pip install -r translation_benchmark/requirements.txt
& $py -m pip check
```

The model directory defaults to `D:\AI_Models\nllb-600M`. No download is needed on this machine. The run verifies the SHA-256 of the existing pytorch_model.bin against its original Hugging Face download metadata, fingerprints the tokenizer and configuration and loads only local files. Supply `--model-path` if moved. The model adapter is pinned to that weight fingerprint. Check any updated revision before changing it.

## Complete the human study

1. Give native Kannada and Hindi speakers with algebra knowledge the respective `results/review/*_reference_review.csv` files. Keep model outputs hidden from reference authors. Each file has 200 English prompts and blank translations to preserve independence. Write a simple, spoken translation in `reference_translation`, optionally add an alternative, and have another speaker verify all numbers, conditions, signs, verdicts and terms. Enter their anonymous `reviewer_id` and set `review_status` to `approved`. Keep exact English text and IDs. Save as CSV UTF-8. The copies in datasets are empty templates.
2. Give independent raters `results/review/blinded_translation_review.xlsx`. Use a separate copy named `blinded_translation_review_R01.xlsx`, etc., in the same folder for each reviewer. Leave the original blank if making copies. Each person enters an anonymous ID and assesses the raw translation against the English prompt, even if the English describes an invalid algebra step. Label `validity` as `valid` or `invalid` and `critical_error` as `yes` or `no`. A faithfully translated invalid step can be valid. Use one primary error category from the workbook for each erroneous item, add notes and choose Critical, Major or Minor. Changed numbers, operations, verdicts and essential domain restrictions are critical. Leave unresolved rows pending.
3. For a listening rating, use the same TTS engine, voice and rate for all clips in a language. Enter all three settings and 1–5 integer ratings for math accuracy, simplicity, meaning, grammar and naturalness. A score of 1 means unusable, 3 needs help or correction, 5 is fully satisfactory. The weighted total uses 40/30/15/10/5 percent. Fluency never overrides a critical error. Leave all five blank for validity-only review. Approve completed rows with `review_status=approved`. The importer averages ratings per sample and takes strict majorities for validity and critical flags separately. Ties stay unresolved. Agreement and Cohen's kappa use common validity labels.
4. Independently label `results/review/validity_challenge_review.csv`. Enter `ground_truth_validity` as `valid` or `invalid`, reviewer ID, notes and `approved` status. These are synthetic controls and deliberate edits. Each language has 50 pairs with 20 development rows and 80 held-out rows, grouped by error template. Only approved held-out labels enter challenge scores. Keep the split fixed and do not tune rules on the held-out items.
5. Use the six prompts in each `*_listening.csv` with appropriate consent and supervision. Play the translation without showing the source. Ask the learner which operation to do, on which side and with which signed number. Record an anonymous learner code, response and matching voice settings. A facilitator compares the response with the English item by sample ID and marks `correct` as `yes` only when all elements match, otherwise `no`. Copies like `hindi_listening_L02.csv` are supported. Do not store names. Correct any misconceptions after the activity.
6. Save and close the spreadsheets. Recompute after any partial or completed review. These commands never run inference.

```powershell
& $py -m translation_benchmark.scripts.evaluate_results
& $py -m translation_benchmark.scripts.generate_plots
& $py -m translation_benchmark.scripts.generate_report
```

Reviewers should not have access to the rules, error predictions or answer keys. The software validates IDs and stimulus text but cannot establish reviewer independence. Partial results carry counts. Missing labels never default to correct. No semantic model is downloaded.

## Reproduce in a clean directory

Use a new output folder so the measured results and completed reviews remain intact. All commands accept `--output-dir`. The shared English corpus is deterministic. Preserve its manifest and seed with each experiment.

```powershell
$out = ".\translation_benchmark\results\run-$(Get-Date -Format yyyyMMdd-HHmmss)"
& $py -m translation_benchmark.scripts.check_environment --output-dir $out
& $py -m translation_benchmark.scripts.prepare_dataset --seed 42
& $py -m translation_benchmark.scripts.smoke_test --output-dir $out
& $py -m translation_benchmark.scripts.run_benchmark --language all --device cuda --precision fp16 --output-dir $out
& $py -m translation_benchmark.scripts.export_review_sheet --output-dir $out
& $py -m translation_benchmark.scripts.evaluate_results --output-dir $out
& $py -m translation_benchmark.scripts.generate_plots --output-dir $out
& $py -m translation_benchmark.scripts.generate_report --output-dir $out
```

Stop on errors. Smoke must return 20 nonempty, untruncated outputs for the same weights, generation settings and hardware mode. To pilot, add `--limit 5` to run_benchmark. Select one language with `--language kannada` or `--language hindi`. Resume in the same directory with the following command.

```powershell
& $py -m translation_benchmark.scripts.run_benchmark --language all --resume --output-dir $out
```

The raw CSV is checkpointed after each batch. Resume skips every recorded attempt, including failures. Use a new folder to retry failed rows or change configuration. Re-export after extending a partial run. Existing reference and challenge sheets are preserved. The primary workbook can gain new rows. Keep individual reviewer copies separately. All run sessions are in benchmark_manifest.json. Loading and cold times in the performance table represent the latest session.

Defaults in config.yaml use batch 1, beam 5, 256 new tokens and no sampling. Override with `--batch-size`, `--num-beams`, `--max-new-tokens` and `--seed` consistently for smoke and benchmark. On out-of-memory, close GPU-heavy apps and reduce batch size to 1. To opt into CPU, use a fresh folder and pass `--device cpu --precision fp32` to environment, smoke and inference. CPU performance is recorded separately. Do not combine CPU and CUDA rows.

## Design and interpretation

The implementation plan was to inventory existing fixtures, verify local CUDA inference, freeze the corpus, checkpoint both languages, then score and export independently. The checker builds concise and detailed feedback in engine/explain.py. The English golden fixtures cover arithmetic, balance, signs, inverse operations, distribution, coefficient, exponent, division by a variable and solution-set mistakes. Explorer examples use saved spoken descriptions from tests/js/explorer_trees.json. The independent module reads these fixtures and tests/cases.csv. Existing Sarvam scripts, localized application text, the SymPy verifier and endpoints stay unchanged.

- 76 authentic examples and 124 synthetic teaching prompts span nine categories. Empty metadata fields mean not applicable or unspecified. Seed 42 shuffles review order and challenge stimuli. English rows retain stable order.
- The dictionaries in evaluation/terms.yaml and role checks in mathematical_validity.py screen translations. Unknown means the rules cannot establish a result. In particular, full positive matches are limited to simple instruction forms. Missing terminology, inflected words, legitimate paraphrases and equivalent rewrites can defeat these checks. The development rules were refined using observed model examples, so treat performance on these outputs as descriptive. Freeze the rules before independent testing.
- Automatic preservation rates divide passes by applicable checks including unknowns. They do not measure human validity. Number and operation matches alone cannot establish correctness. Inspect validation_evidence and mathematical_error_analysis.csv. Repetition and truncation flags can overlap.
- Classification scores are fractions. Unknown predictions appear in the 2 by 3 matrix. Precision, recall, F1, specificity and accuracy use decided predictions. Coverage and conservative accuracy use all reviewed cases. Macro scores require both class scores. Undefined scores stay blank. Human mathematical validity and critical error rates are percentages. Charts with missing data are listed in plots/index.json.
- To extend to a new system, implement models/base.py, supply its file and run metadata and register its loading and generation logic in scripts/run_benchmark.py. Keep the row schema, dataset hash and reference set fixed. Give each system its own output directory and update the model-specific narrative.

## Verification

Ordinary tests mock generation. Run the GPU contract separately by setting `$env:NLLB_TEST_PATH = 'D:\AI_Models\nllb-600M'` and running `& $py -m pytest -q translation_benchmark/tests -k real_model`. Application tests use the application environment.

```powershell
.\venv\Scripts\python.exe -m pytest -q
node --test "tests/js/*.test.js"
```

Before and after this implementation, Python reported 2,978 passes, five failures and one Starlette deprecation warning. Missing files were tests/golden/explanations_hi.json, tests/golden/explanations_kn.json and scripts/spike_inputs/translation_cases.json. JavaScript passed 142 of 142 both times. No application fixtures were regenerated.
