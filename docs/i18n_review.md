# Maths language and speech review

The Hindi and Kannada entries in the spike glossary are candidate terms. A native speaker familiar with the students’ maths curriculum should record the textbook title, language, edition, chapter and page for each approved term. Record acceptable inflections and whether students normally use an English loanword. An exact substring match in the experiment is a screening statistic.

For a Hindi example, Class 7 *गणित प्रकाश*, chapter 4, uses बीजगणितीय व्यंजक for an algebraic expression and discusses opening brackets. For Kannada, the Class 7 Kannada-medium mathematics volumes provide a starting point for the terminology review. [NCERT Class 7, chapter 4](https://ncert.nic.in/textbook/pdf/ghgp104.pdf) · [Kannada-medium mathematics volumes](https://pathyapustaka.in/kn/class-7/kannada-medium/mathematics/)

## Listen to the speech samples

After running the speech and passage experiments, open the listening sheet in the same directory as its MP3 files. Start with the four tracks marked “All six expressions, each repeated”. They run for about half a minute each. Use the short clips below them to isolate a disputed sound. The sheet also includes any short recordings made with a pronunciation dictionary.

```powershell
Start-Process .\.cache\i18n-spike\listen.html
```

For each recording, write down what you hear before checking the intended maths. Pay particular attention to the equality sign in `x = 3`, the numerator and denominator in `x = 10/3`, the decimal point in `2.5`, the square root in `√5`, multiplication in `3 × x`, and the minus sign in `−4`. Include the language, model, sample, dictionary ID if used, observed reading, proposed correction, reviewer and date.

For an incorrect reading, create a pronunciation entry with the reviewer’s preferred spelling, set `SARVAM_DICT_HI` or `SARVAM_DICT_KN` in the project `.env`, and rerun the speech section. Compare the two recordings of the same expression. The runner keeps the original clips. [Sarvam pronunciation dictionaries](https://docs.sarvam.ai/api/api-guides-tutorials/text-to-speech/pronunciation-dictionary)

## Review sheet for the checker sentences

`docs/review/explain_i18n_review.csv` lists every Hindi and Kannada sentence the checker shows, next to its English. Open it in Excel or Google Sheets. Rebuild it after any catalog change with `python scripts/i18n_review_sheet.py`.

- Rows with something in `flags` come first. A flag is only a hint: a glossary word is missing, or Sarvam phrased it very differently. Check those rows first, then the rest.
- `hindi_sarvam` and `kannada_sarvam` show Sarvam's translation as a second opinion, where one has been fetched with `scripts/sarvam_translation_eval.py`. Use whichever wording a student would understand better. Ours is not automatically right.
- For each sentence, write `y` in `hindi_ok` / `kannada_ok` if it is right as it is. Otherwise write `n` and put the corrected sentence in `hindi_fix` / `kannada_fix`.
- Keep every `{slot}` exactly as it appears in the English, including repeats. `notes` gives example values so you can picture the sentence.
- Send the filled sheet back. Each fix is copied into `engine/explain_i18n.py`, its source is recorded with `scripts/explain_i18n_sources.py`, and the Hindi and Kannada golden files are regenerated for review.

## Review a catalog before launch

- Read the whole concise and detailed explanation aloud. Confirm that the verdict, operation, affected side and direction agree with the English source. A swapped operand can change the lesson even when the numbers match.
- Check each placeholder, including repeated values. Substitute a negative number, a fraction, a decimal and a multi-term expression. In Kannada, listen to case endings attached to numbers, such as `{operand}-ರಿಂದ`. Reword the complete sentence if the voice reads the suffix poorly.
- Check that parser errors quote the original input and the expected correction is intelligible by ear. Compare “at the start” and “after” errors.
- Listen using NVDA on Windows, TalkBack on Android and the selected Bulbul voice. Record the platform, voice and speed. Check the language switch on an English fallback, repeat, stop and “hear in English”.
- Record initials and the current English source hash only after the translation and spoken examples have passed review.

## Twenty end-to-end cases per language

Use the following IDs from `tests/cases.csv`. Read both explanation levels and compare them with the English baseline. Record the result against each case for each language.

| Behaviour to listen for | Cases |
|---|---|
| Correct and incorrect arithmetic, both sides | FOUND_001, FOUND_002, FOUND_003, FOUND_004 |
| Expansion, division and switching sides | FOUND_005, FOUND_008, FOUND_009 |
| Negative numbers and signs | M3_010, M3_013 |
| Partial distribution and like terms | M3_014, M3_016, M3_017 |
| Factorisation and powers | M3_019, M3_031 |
| Missing, additional or excluded solution | M3_024, M3_025, M3_027 |
| Unknown verdict, missed side and wrong inverse | M3_032, M3_034, M3_035 |

## Explorer wording

The explorer's Hindi and Kannada text is in the `_HI` and `_KN` tables of `engine/explore_i18n.py`; the keyboard messages (help, boundaries) are in `static/explorer_language.js`. The full output for 12 equations is in `tests/golden/explorer_hi.json` and `tests/golden/explorer_kn.json`: review those, change the tables, then regenerate with `EXPLORER_GOLDEN_UPDATE=1 python -m pytest tests/test_explore_i18n.py` and review the diff. Terms to confirm first: धन / घटा for plus and minus, अचर पद, गुणक, ಚರಾಕ್ಷರ, ಕೂಡಿಸು / ಕಳೆ for plus and minus, ಸ್ಥಿರ ಪದ, and the "ಎಂಬುದರಿಂದ" construction used to avoid case endings on digits.
