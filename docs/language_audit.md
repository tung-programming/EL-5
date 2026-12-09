# Audit: Hindi and Kannada, current level and the step-checker plan

Owner of this audit: Member 4
Date: 9 December 2026
Related: `docs/explorer_audit.md` (explorer fixes), `docs/explorer_hindi_audit.md` (the Hindi failure), `docs/i18n_spike.md` (Sarvam measurements), `docs/i18n_review.md` (review guide).

## Summary

- **The explorer is multilingual; the step checker is not.** The explorer's spoken text, its keyboard messages and its voices work in Hindi and Kannada, and the tests cover them. Everything the step checker says is English only: the verdict and explanation, the page's messages around it, parser errors and the "x cannot be 0" warnings. So is the voice that reads them.
- **None of the Hindi or Kannada wording has been reviewed by a native speaker.** That is the biggest open risk for both parts. A wrong maths term in a teaching sentence is worse than English.
- **Recommendation for the step checker:** a reviewed, hand-maintained catalog of whole sentences in Python, the same approach as the explorer. Machine translation would be used only offline, to draft the first version. Do not translate at request time: the spike showed it can corrupt placeholders and change numbers, and it would send student input to an outside service.
- **The main engineering work is in `engine/explain.py`.** It builds sentences from English fragments ("You" + "subtracted 5 from" + "the right side"), which cannot be translated piece by piece. It needs to be split into two steps: decide what to say (a message id and its values), then render it in a language. The 93 English golden checks already in the repo make this refactor safe.

## 1. Current implementation level

Levels: **Done** (works and is tested), **Done, unreviewed** (works; wording not checked by a native speaker), **Partly**, **Not started**.

### 1.1 Expression explorer

| Area | Level | Where | Evidence |
|---|---|---|---|
| Spoken text of every part (quick, detailed, context) in Hindi and Kannada | Done, unreviewed | `engine/explore_i18n.py` (`_HI`, `_KN`), `app.py` `lang` | `tests/test_explore_i18n.py`; golden output for 12 equations in `tests/golden/explorer_hi.json`, `explorer_kn.json` |
| Keyboard messages (help, first/last, no parent, missing text) | Done, unreviewed | `static/explorer_language.js` | `tests/js/explorer_language.test.js` |
| E / H / K language keys, language menu, keeping focus when switching | Done | `static/app.js`, `static/explorer_keys.js` | JS tests; Chrome checks |
| X shortcut (can be turned off, ignored inside the explorer) | Done | `static/explorer_page.js` `isExploreShortcut` | JS tests; Chrome checks |
| Voice choice: wait for voices, prefer the computer's Hindi/Kannada voice | Done | `ExplorerPage.pickVoice`, `waitForVoices` | JS tests; Chrome on the reporting Mac: Lekha (hi-IN), Soumya (kn-IN) |
| Hindi/Kannada text never goes to an English voice | Done (fixed today) | `ExplorerPage.speechLanguage`; More detail / Repeat keep the explorer language | JS tests; Chrome: `hi-IN | Lekha` after Escape |
| Sarvam server voice when the computer has none | Done, unconfigured | `engine/explorer_speech.py`, `/api/explorer-speech` | Works only with `SARVAM_API_KEY`. This Mac has no `.env`, so it is off here |
| Protection from Chrome translating the explorer | Done (fixed today) | `translate="no"` on the explorer and its live region | Unconfirmed on the reporter's browser (Hindi audit H4) |
| Warning when an old server answers in English | Done | `fetchExplorerTree` in `static/app.js` | Chrome against port 8765 |
| Visible labels and buttons of the explorer panel | Not started | `static/index.html` | English: "Expression explorer", "Explore (X)", "More detail" |
| Parser errors shown in the explorer | Not started | `engine/parser.py` | English, also when Hindi is chosen |
| Screen-reader test (NVDA) | Not started | | Audit item A5 |
| Native-speaker review | Not started | | Audit item B10 |

### 1.2 Step checker

| Area | Level | Where | Notes |
|---|---|---|---|
| Verdict and explanation (concise and detailed) | **Not started**: English only | `engine/explain.py` (Member 3) | Built from English fragments; see 3.1 |
| Messages around the result ("Now type the step after…", "Try this step again", "You solved it", "New problem…", "Type the previous equation first", "Checking the step…", "Could not check the step") | **Not started** | `static/app.js` `showResult`, submit handler (Member 5) | About 12 strings |
| Status line ("VALID:", "INVALID:") | **Not started** | `static/app.js` `setStatus` | |
| Parser errors ("There is no equals sign…") | **Not started** | `engine/parser.py` `ERROR_TEMPLATES` (Member 1) | 21 templates, each with a stable `kind`, so a catalog is straightforward |
| Zero-divisor warning ("x cannot be 0 here, because…") | **Not started** | `engine/verifier.py` `_zero_divisors` (Member 3) | Returned as a finished English sentence, so it cannot be translated later |
| Voice for results | English only | `announceResult` → `speak(text)` with `en-IN` | If Hindi text arrived, the safety net would send it to a Hindi voice |
| Screen-reader region for results | English only | `#result-announcement` has no `lang` | NVDA and other screen readers choose the voice from `lang` |
| API | **Not started** | `POST /api/check-step` has no `lang` | |
| English baseline to protect a refactor | **Done** | `tests/golden/explanations_en.json`, `tests/test_explain_golden.py` | 47 API cases + 46 function fixtures, captured at `d17df37` |
| Sarvam translation and speech experiment | **Done** | `scripts/i18n_spike.py`, `docs/i18n_spike.md` | Chose a drafting model; listening review pending |
| Draft glossary (10 terms per language) | Done, unreviewed | `scripts/spike_inputs/terms.json` | |

### 1.3 Project state

- **Tests on this branch:** 2179 Python tests and 108 JS tests pass, plus 16 browser scenarios in Chrome.
- **Nothing on `member_4` is committed.** It changes files owned by other members: `app.py`, `static/app.js` and `static/index.html` (Member 5), and `README.md` and `docs/api.md`. Agree on those changes with Member 5 before the pull request.
- **The old server on port 8765** (PID 91618, started 13 November) is still running. It answers Hindi and Kannada in English. Stop it before testing.
- **The page says "Explorer language".** A student who picks Hindi will reasonably expect the whole tool to speak Hindi. Today only the explorer does.

## 2. What has to be translated for the step checker

| Source | What | Approx. count | Owner |
|---|---|---|---|
| `engine/explain.py` | Valid steps: 4 operations, swap, 5 kinds of rewrite, combined, fallbacks and 3 teaching sentences | ~15 sentences | Member 3 |
| `engine/explain.py` | Invalid steps: 10 mistake types. Most have a "with full evidence" and a "plain" variant, and the verb changes with the operation (added to / subtracted from / multiplied by / divided by), plus a teaching tip each | ~55 sentences | Member 3 |
| `engine/explain.py` | Solution sets ("has solutions x = -2 or x = 2", "has no real solutions", "is true for every real x"), "Note:" | ~6 phrases | Member 3 |
| `engine/explain.py` `_math` | Maths read aloud inside sentences: "squared", "cubed", "to the power of", "minus", "times", "divided by", √, × | ~10 words | Member 3, using the explorer's word tables |
| `engine/verifier.py` | Zero-divisor warning | 1 sentence | Member 3 |
| `engine/parser.py` | Parser errors, plus "after "…"" and "at the start" | 21 sentences + 2 fragments | Member 1 |
| `static/app.js` | Page messages and status words | ~12 strings | Member 5 |

In total that is **about 110 sentences per language**. The exact list comes out of step 1 of the plan (section 5). The spike's `scripts/spike_inputs/templates.txt` already holds 38 representative ones.

## 3. Why the step checker cannot simply be "translated"

### 3.1 Sentences are assembled from English pieces

```python
# engine/explain.py, _one_side_only
f"{_INCORRECT} You {s.did('the ' + s.other)} but not the {s.side}. {s.should_be()}"
# s.did()      -> "subtracted 5 from the right side"
# s.should_be() -> "The left side should be 14 minus 5, which is 9, not 10."
```

Translating "subtracted 5 from" and "the right side" separately cannot produce correct Hindi or Kannada:
- Both languages put the verb last.
- The postposition changes with the verb: Hindi "से घटाया" (subtracted from) but "में जोड़ा" (added to); Kannada "-ಇಂದ ಕಳೆ" but "-ಗೆ ಕೂಡಿಸು".
- Kannada attaches case endings to the word before. After a digit, that reads badly aloud. The explorer avoids it with "5 ಎಂಬುದನ್ನು".

So every sentence a student can hear has to exist **whole** in each language, with only values (numbers, maths) filled in. For example, there need to be four "one side only" sentences, one per operation, not one English sentence with a verb slot.

### 3.2 Maths inside sentences is English

`_math` turns `2*x**2` into "2x squared", and the explanations say "14 minus 5". In Hindi the same must come out as "14 घटा 5", and "2x squared" in the explorer's Hindi words. The explorer already has these word tables (`_HI["read"]`, `_KN["read"]` in `engine/explore_i18n.py`). The step checker should use the same tables, so a student hears the same word for "minus" in both parts.

### 3.3 Messages that arrive as finished English

The verifier's warning arrives as a finished sentence. The parser's messages are already rendered, although `ParseError` keeps `kind` and `details`. To be rendered in another language, both have to hand over **values**, not sentences.

## 4. Options for the step checker

| | A. Reviewed catalog (recommended) | B. Translate at request time (Sarvam) | C. English text, Hindi voice | D. Generate with a language model |
|---|---|---|---|---|
| Numbers always correct | Yes: values are inserted by code | No: the spike saw duplicated tokens and an English word turned into a digit | Yes | No |
| Same answer every time; testable with golden files | Yes | No | Yes | No |
| Works offline / without a key | Yes | No | Yes | No |
| Extra delay | None | 0.3–1.3 s per string, p95 measured | None | Seconds |
| Cost | One-off drafting (₹0.09 for 38 templates with structured chat) | Per request | None | Per request |
| Student input leaves the server | No | Yes, and Sarvam's data retention is unverified (`docs/i18n_spike.md`) | No | Yes |
| Native-speaker review possible before students hear it | Yes, every sentence | No | n/a | No |
| Actually Hindi/Kannada for the student | Yes | Yes | **No**: a Hindi voice reading English is hard to follow | Yes |

**Recommendation: A, drafted with B offline.** Use `scripts/i18n_spike.py`'s structured-chat path to draft the catalog. It kept every placeholder in all 17 eligible templates in both languages. Commit the drafts marked as unreviewed, then have native speakers correct them. This matches the explorer (D2 of the explorer audit: translations live in Python next to the English) and the project rule that the correctness path is deterministic.

## 5. Recommended design and plan

### Step 1. Split `explain.py` into "decide" and "render" (Member 3, with Member 4)

`build_explanation` keeps its decisions. Instead of returning English strings, it returns a list of **messages**: an id and its values.

```python
[Message("invalid.one_side_only.subtract",
         side="left_side", other="right_side", operand="5", before="14", expected="9", got="10"),
 Message("tip.one_side_only")]
```

A renderer turns messages into text for one language:

```python
render(messages, "en-IN")  # exactly today's English
render(messages, "hi-IN")
```

- **Acceptance:** the 93 checks in `tests/test_explain_golden.py` still pass, byte for byte, and no other test changes. The refactor changes no wording.
- `build_explanation(...)` and `explain_step(...)` keep their signatures, and add an optional `lang="en-IN"`.

### Step 2. The catalog (Member 3 owns the English; Member 4 drafts Hindi and Kannada)

`engine/explain_i18n.py`, laid out like `engine/explore_i18n.py`:

```python
_HI = {
    "valid.subtract":  "सही। आपने दोनों पक्षों से {operand} घटाया।",
    "tip.balanced":    "दोनों पक्षों पर एक ही काम करने से समीकरण संतुलित रहता है, इसलिए हल नहीं बदलता।",
    ...
}
_KN = {
    "valid.subtract":  "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ.",
    ...
}
```

(The Hindi and Kannada lines above are drafts, to show the layout. They have not been reviewed.)

- **Terms:** side names, operation words and maths reading come from the same tables as the explorer: बायाँ पक्ष / दायाँ पक्ष, ಎಡಭಾಗ / ಬಲಭಾಗ, धन / घटा, ಕೂಡಿಸು / ಕಳೆ.
- **Kannada numbers:** keep the explorer's rule. No case ending is glued to a digit; use "ಎಂಬುದನ್ನು / ಎಂಬುದರಿಂದ / ಎಂಬುದಕ್ಕೆ".
- **Staleness check:** every translated entry records a short hash of the English sentence it was translated from. When the English changes, a test lists the entries that are now stale.
- **Missing or stale entry:** the **whole** explanation falls back to English, and the response says so (step 3). A sentence that mixes languages would be read by one voice in the wrong language.

### Step 3. API (Member 5)

- `POST /api/check-step` accepts optional `lang` (`en-IN` default, `hi-IN`, `kn-IN`), validated exactly like `/api/parse-expression`.
- `explanation` gains `lang`: the language the text is actually in. It can be `en-IN` after a fallback.
- Parse errors (400) return `detail` in the requested language, plus `kind`.
- **Additive only.** Clients that send no `lang` get today's response, so the English golden tests do not change. Update `docs/api.md` and `docs/contracts.md`.

### Step 4. Parser errors and warnings (Members 1 and 3)

- **Parser:** `ParseError` keeps the raw snippet values. Its fields "after "…"" and "at the start" are English today, so it should keep the values and add `message_in(lang)`, backed by a catalog keyed by `kind`. The English message stays the same.
- **Verifier:** `_zero_divisors` returns the values and the divisor alongside the sentence (for example `{"values": ["0"], "divisor": "x"}`), and the explanation renders the warning in the language.

### Step 5. The page (Member 5, with Member 4)

- **One language setting:** rename "Explorer language" to **Language**. It applies to both the explorer and the step checker, and E/H/K keep working inside the explorer. This is decision L1 below.
- **Page messages:** move the ~12 strings from `showResult` and the submit handler into a message pack, next to the explorer's in `static/explorer_language.js`. Rename that file to `page_language.js` when this happens.
- **Requests:** send `lang` with every check.
- **Speech and screen readers:** speak the result in `explanation.lang`, and set `lang` on `#result-announcement` so screen readers switch voice.
- **Status line:** show the translated verdict word. The colour and icon stay the same.
- **Optional, later:** a "Hear in English" button that re-requests the same check with `en-IN`, for students and teachers who want to compare. `docs/i18n_review.md` already plans to test this.

### Step 6. Review and verification (whole team)

- **Native-speaker review:** run the 20 cases per language listed in `docs/i18n_review.md` against the generated golden files (step 7). Record the reviewer, the date and the English hash.
- **Listening:** check with Lekha/Soumya on Mac, with the Windows voices, and with the Sarvam voice. Note any number or symbol that is read wrongly, for example whether digits are read in Hindi or in English.
- **Screen reader:** one NVDA session in Hindi and in Kannada, covering both the explorer and a check.
- **Windows voices (unverified):** the team works on Windows. Whether Chrome on Windows has a Kannada voice is not verified. If it does not, Kannada needs `SARVAM_API_KEY` there, or it falls silent in Read-aloud mode. Check this early. It decides whether the Sarvam fallback is optional or required.

### Step 7. Tests to add

| Test | Catches |
|---|---|
| English golden (existing, 93 checks) unchanged | The refactor changing English |
| Every message id exists in `_HI` and `_KN` | Forgotten sentences |
| Each translation has exactly the placeholders of the English | `{operand}` translated or dropped, as the spike saw with `{ऑपरेंड}` |
| For every case, the numbers in the Hindi/Kannada output equal the numbers in the English, as a multiset | A changed or lost number |
| No Latin words left in Hindi/Kannada output except `x` | Untranslated English |
| Golden files `tests/golden/explanations_hi.json`, `explanations_kn.json` for the 47 cases, regenerated with an env flag like the explorer's | Silent wording changes; gives reviewers one file to read |
| Stale-hash test | English edited, translation not updated |
| API: `lang` accepted, 400 on unknown, `explanation.lang` set, fallback to English | Contract |
| JS: page messages exist in every language; result spoken in `explanation.lang` | English messages slipping in |
| Chrome: check a step in Hindi, confirm the boundary words are Hindi and the voice is Lekha | The "comma 2 3 comma I" class of bug |

### Order and size

| Order | Step | Owner | Size | Blocks |
|---|---|---|---|---|
| 1 | Decisions L1–L5 | Team | Short meeting | Everything |
| 2 | Split `explain.py` (step 1) | Member 3 + 4 | Largest code change; safe because of the golden checks | 3, 4 |
| 3 | Draft the catalog (step 2) | Member 4 | ~110 sentences × 2, drafted offline, then hand-checked | 6 |
| 4 | API `lang` (step 3) and page (step 5) | Member 5 | Small, mirrors `/api/parse-expression` | Students hearing it |
| 5 | Parser and verifier values (step 4) | Members 1, 3 | Small | Errors in the language |
| 6 | Review, listening, NVDA, Windows voices (step 6) | Team + reviewers | Depends on reviewer availability | Release |

Until step 6 is done, show Hindi and Kannada results with a visible "draft translation" note, or keep them behind a setting.

## 6. Risks

- **Teaching errors:** an unreviewed sentence can teach the wrong thing, for example a swapped operand or the wrong side. Reviewers must compare meaning, not just read the sentence.
- **Numbers read aloud:** voices may read "14" in English inside Hindi text, or read "-4" as a dash. Listen for it and decide whether to write numbers as words.
- **Review capacity:** about 110 sentences for the step checker, plus the 106 explorer entries already written, per language. Agree on reviewers early (explorer audit D4).
- **Drift:** later English edits silently leave Hindi and Kannada behind. The hash test makes this visible.
- **Cross-team files:** the plan touches every member's code. Agree on the message ids and the contract change (steps 1 and 3) before anyone starts writing translations.

## 7. Decisions for the team

- **L1. One language for the whole page,** or a separate language for the step checker. **Recommended: one.**
- **L2. Fallback:** the whole explanation falls back to English when any sentence is missing or stale, as recommended, or a per-sentence fallback.
- **L3. Visible labels and buttons:** translate them in this round, or only the spoken and announced text. **Recommended:** spoken and announced text first; labels later.
- **L4. Drafting:** machine-draft with the spike's structured chat, then review (recommended), or write by hand from the start.
- **L5. Release gate:** whether unreviewed Hindi and Kannada ship with a "draft translation" note, or stay hidden until the review is done.

Explorer-audit decisions D1 (X shortcut), D3 (when Sarvam is used) and D4 (who reviews) are still waiting for team confirmation and apply here too.
