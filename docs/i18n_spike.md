# Multilingual explanations and speech experiment

## Scope and baseline

The experiment sends English templates and synthetic explorer fixtures to Sarvam in Hindi and Kannada. All calls originate in the experiment script. The web app and SymPy verdict path run independently. The reference English output was captured at commit `d17df37` from all 47 CSV cases and 46 calls across the 28 explanation tests.

## Reproduce on Windows

Use the virtual environment and dependencies from the [project setup](../README.md#run-and-verify-on-windows). Run these commands from the repository root.

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_explain_golden.py tests/test_i18n_spike.py
.\.venv\Scripts\python.exe -m scripts.i18n_spike
```

The second command inventories 38 representative whole explanation templates, 30 distinct fixture strings and 17 complete explorer trees. The runner samples real API output across the checked-in fixtures with a fixed seed and includes examples for the glossary terms that occur. A first full live run schedules 620 text calls, 24 short speech calls and four spoken passages. An additional dictionary generates a second set of short recordings for its language. The offline inventory makes zero paid calls.

For live measurements, put `SARVAM_API_KEY` in the project-root `.env` or set it in the environment. The environment takes precedence. The script sends requests to `https://api.sarvam.ai`. Git ignores the key file, individual request results and recordings.

```powershell
.\.venv\Scripts\python.exe -m scripts.i18n_spike --live --section text
.\.venv\Scripts\python.exe -m scripts.i18n_spike --live --section speech
.\.venv\Scripts\python.exe -m scripts.i18n_spike --live --section passages
.\.venv\Scripts\python.exe -m scripts.i18n_spike --report
Start-Process .\.cache\i18n-spike\listen.html
```

Each successful trial saves a record under `.cache/i18n-spike/`. An interrupted live run resumes from files matching the request content. After a 429, allow the provider’s rate window to recover before resuming. A 402 requires available workspace credit. The offline `--report` command verifies the presence of every expected record and recording and rebuilds `summary-all.json` and the listening sheet. To verify a subset, pass `--report --section speech` or `--report --section text`.

## How to read the measurements

- **Single strings.** Each model sees the same 38 template strings and 30 explorer strings. The 24 explorer strings containing numbers are also translated with numbered tokens. The structured chat request supplies draft glossary terms and disables reasoning. Formal translation and Mayura code-mixed translation use individual REST requests.
- **Whole trees.** Each language gets one raw and one masked structured chat request for each complete tree. Identical fields within that request share an ID. The summary reports wall-clock latency from the HTTP call through receipt of its body, excluding local pacing. p50 and p95 use nearest rank. With 17 trees, the p95 is the slowest measured tree.
- **Quality.** A placeholder passes when its spelling and occurrence count match, with reordering allowed. The numbers check normalizes Unicode decimal digits and minus signs and compares multisets, preserving repeated values, decimals and fractions. Read the `passed` and `eligible` counts together. A count of zero eligible fields gives no evidence. Glossary counts measure occurrences of candidate target terms. The `english_terms` counts separately track English terms retained in code-mixed output. Review the source and target together to detect changes in meaning.
- **Cost.** The report estimates pay-as-you-go charges before tax from characters or returned token usage. The template-group total covers these 38 entries. A complete expanded production catalog will have a different total. For single-string translation the cold-tree cost averages the unique fields in each of the 17 trees. For whole-tree chat use the mean cost per request. Billing rates can change. [Sarvam pricing](https://docs.sarvam.ai/api/getting-started/pricing)

## Single-string results, 9 December 2026

The two placeholder columns count complete strings with every token preserved, including repeated occurrences. Raw numbers count complete raw explorer fields. Glossary and English term counts cover the 42 eligible term occurrences across the 30 raw explorer fields. The last column estimates the cost of translating all 38 sample templates with individual calls.

| Language | Model | Named slots | Numbered slots | Raw numbers | Glossary | English terms | Raw p50 / p95 (s) | 38 templates (₹) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Hindi | Formal translate | 2/17 | 24/24 | 24/24 | 41/42 | 0/42 | 0.704 / 1.031 | 6.564 |
| Hindi | Mayura code-mixed | 16/17 | 24/24 | 24/24 | 0/42 | 40/42 | 0.765 / 1.141 | 6.564 |
| Hindi | Structured chat | 17/17 | 24/24 | 24/24 | 42/42 | 0/42 | 0.343 / 0.562 | 0.090 |
| Kannada | Formal translate | 10/17 | 23/24 | 24/24 | 30/42 | 0/42 | 0.813 / 1.328 | 6.564 |
| Kannada | Mayura code-mixed | 17/17 | 24/24 | 23/24 | 0/42 | 42/42 | 0.813 / 1.063 | 6.564 |
| Kannada | Structured chat | 17/17 | 24/24 | 24/24 | 42/42 | 0/42 | 0.344 / 0.516 | 0.093 |

**Catalog drafting.** Structured chat preserved the named slots in all 17 eligible templates in each language. Keep it as the drafting model and have native speakers review each entry. For comparison, formal translation rendered the literal Hindi placeholder `{operand}` as `{ऑपरेंड}` in a subtraction explanation. Such a string fails interpolation even if the surrounding maths reads correctly.

**Explorer masking.** Numbered tokens passed the plan’s 95% threshold for the formal model in both languages (100% Hindi and 95.8% Kannada). Use masking with per-field validation and whole-node English fallback. The Kannada result is one sample above the rejection boundary. A single missing or duplicated token must still reject that field.

**Cold-tree cost.** Using the pay-as-you-go text price and deduplicating within each fixture tree gives a mean of ₹5.95 raw and ₹6.26 masked, before any cross-tree cache hits. Longer token spellings increase the character count on a cold request. Any future savings from masking depend on measured cache reuse.

## Whole-tree results and explorer decision

| Language | Input | Trees | p50 (s) | p95 (s) | Number or token checks | Mean ₹/tree |
|---|---|---:|---:|---:|---:|---:|
| Hindi | Raw | 17 | 1.735 | 3.110 | 387/387 number multisets | 0.0355 |
| Hindi | Masked | 17 | 2.015 | 3.125 | 373/374 token sets | 0.0411 |
| Kannada | Raw | 17 | 1.703 | 3.938 | 386/387 number multisets | 0.0362 |
| Kannada | Masked | 17 | 1.735 | 3.407 | 374/374 token sets | 0.0422 |

**Select individual masked fields with `sarvam-translate:v1` in formal mode for both languages.** Whole-tree chat exceeded the 1.5-second p95 budget in both. It also duplicated a numbered token in one Hindi field. In a Kannada group label, chat converted the English word “two” into the digit 2. Even intact tokens can accompany new digits, so check the restored output and retain English when validation fails.

One additional Hindi raw-tree attempt timed out after 45 seconds. The runner resumed on the same fixture. The table uses one completed measurement for each tree and excludes that first failed attempt. The offline report reconciled 620 text trials and 28 audio trials. Their estimated total was ₹87.21 before tax. Billing for the timed-out attempt is unknown. The numbers above measure provider calls; production endpoint latency under load still requires an implementation and a separate test.

## Speech

The live run produced 24 short MP3 recordings, six expressions per language per model. The six-request p95 values were 0.890 s (Hindi v3), 0.421 s (Hindi v4 Flash), 0.672 s (Kannada v3) and 0.359 s (Kannada v4 Flash). Each model used its default speaker.

After the project owner found the isolated clips too short for listening, four additional recordings put the same six expressions in spoken sentences with each expression repeated. Hindi v3 runs for 29.5 seconds and Hindi v4 Flash for 30.0 seconds. Kannada v3 runs for 29.9 seconds and Kannada v4 Flash for 33.2 seconds. FFmpeg decoded all 28 files through the end. The listening sheet presents the long tracks first. The native-speaker pronunciation assessment and any resulting dictionary entries are pending. Use the [listening and catalog review guide](i18n_review.md).

The current REST guide documents `enable_preprocessing` as optional. This experiment omits it on both models. It supplies `language_code`, requests MP3 explicitly and passes the optional pronunciation dictionary in `dict_id`. [Sarvam speech REST reference](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/rest-api)

## Workspace data retention

On 9 December 2026 the project owner waived the proposed dashboard change for this project. The effective workspace retention remains unverified. Only synthetic fixtures were transmitted during this experiment. Sarvam documents workspace defaults and Model APIs overrides under **Settings → Workspace → Data policy**. Its use of these inputs for training remains an open question. [Sarvam data retention](https://docs.sarvam.ai/api/platform/data-retention)
