# Step checker in Hindi and Kannada

Implements the step-checker plan of [language_audit.md](language_audit.md) §5
(steps 1–5 and the tests of step 7). The explorer is not part of this work and
its files are unchanged.

**Status: draft.** Every Hindi and Kannada sentence below was drafted without a
native-speaker review. The page shows a "draft translation" note whenever
Hindi or Kannada is chosen. Step 6 of the audit (review, listening, NVDA,
Windows voices) is still to do.

## Decisions taken (audit §7)

| | Taken | Why |
|---|---|---|
| L1 | A separate **Checker language** menu in the checker panel, not one setting for the page | The explorer's menu and files belong to a teammate. Merging the two menus is a small follow-up once both sides agree |
| L2 | The **whole** explanation falls back to English when any sentence is missing or stale | One string, one language, so one voice reads it correctly |
| L3 | Spoken and announced text only; visible labels and buttons stay English | Audit recommendation |
| L4 | Drafted by hand from the final short English (dec9.md), sentence by sentence | Few enough sentences; no student text sent anywhere |
| L5 | Ships with a visible draft note in the chosen language | Audit recommendation, until step 6 is done |

## What is translated

| Text | Where | How |
|---|---|---|
| Verdicts and explanations (valid, wrong, unknown; concise and detailed) | `engine/explain_i18n.py` `_HI`, `_KN` | 113 whole sentences per language, one per catalog key |
| Zero-divisor note ("x cannot be 0 here…") | same | The verifier's English sentence is read back into values (`_ZERO_WARNING` in `engine/explain.py`); an unknown warning makes the explanation English |
| Parser errors and "cannot be blank" | same, keys `parse.*`, `api.*` | Built from `ParseError.kind`, its details and its raw snippets, never by translating the English. `engine/parser.py` gained one attribute, `ParseError.snippets` (Member 1's file; additive) |
| Maths read aloud | `engine/spoken.py` `WORDS` | The explorer's words (a test checks they still match) and x spelt एक्स / ಎಕ್ಸ್ |
| Page messages ("Try this step again", status words, "Checking the step…") | `static/checker_language.js` | 15 messages per language |

`engine/explain.py` now decides what to say as messages (a key and its values)
and renders them in one language. The English output is byte-identical to the
previous version: the 93 checks in `tests/golden/explanations_en.json` did not
change.

## How a check flows

1. The page sends `lang` from the Checker language menu to `/api/check-step`.
2. The server answers with `explanation.lang`: the requested language, or
   `en-IN` after a fallback. `explanation.spoken` is in the same language.
3. The page writes its own sentences in `explanation.lang`, sets `lang` on the
   status line and the screen-reader live region, and in Read aloud mode sends
   the spoken text to `/api/check-speech` with that `lang` (Sarvam, Bulbul v3,
   speaker `shubh`). Without Sarvam it uses the computer's Hindi or Kannada
   voice; it never gives Hindi or Kannada text to an English voice.

## Changing a translation

1. Edit the sentence in `engine/explain_i18n.py` (or `static/checker_language.js`).
   Keep every `{placeholder}` of the English. In Kannada, never glue a case
   ending to a number or placeholder: write `{operand} ಎಂಬುದನ್ನು`.
2. Record the English it was checked against:
   `python scripts/explain_i18n_sources.py hi-IN KEY [KEY ...]`
3. Regenerate the files reviewers read and look at the diff:
   `EXPLAIN_I18N_GOLDEN_UPDATE=1 python -m pytest tests/test_explain_i18n.py`
   (`tests/golden/explanations_hi.json`, `explanations_kn.json`).

When someone edits the English in `engine/explain.py`, the old translation is
treated as missing (that explanation becomes English) and
`test_no_translation_is_stale` names the key until a translator updates it.

## For the reviewer

Read `tests/golden/explanations_hi.json` / `_kn.json` next to
`tests/golden/explanations_en.json`, case by case. Check the meaning first: the
operation, the side, and correct versus wrong. Then the terms (पक्ष, हल, गुणांक;
ಭಾಗ, ಪರಿಹಾರ, ಸಹಗುಣಕ) against the students' textbooks, and finally listen to
each one with the Sarvam voice. Points to decide:

- The verdict words: सही / गलत and ಸರಿ / ತಪ್ಪು were chosen because they differ
  in their first sound, as "Correct" / "Not correct" do in English.
- `{calc}` reads like the explorer: "14 घटा 5", "14 ಕಳೆ 5".
- Hindi uses पक्ष for a side of the equation; Kannada uses ಎಡಭಾಗ / ಬಲಭಾಗ, as the explorer does.

## Not done

- Native-speaker review, listening checks and an NVDA session (audit step 6).
- One language menu for the whole page (L1), with the explorer's owner.
- Visible labels and buttons (L3).
