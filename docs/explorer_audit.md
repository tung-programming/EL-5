# Explorer implementation audit: Hindi, Kannada and the E/H/K/X keys

Owner: Member 4
Date: 9 December 2026
Scope: the expression explorer after commit `8bfa2a4` ("Hindi and kannada added"). Files involved: `engine/explore.py` (Member 4), `static/explorer_language.js`, `static/app.js`, `static/explorer_keys.js`, `engine/explorer_speech.py` (Member 5's area), and `docs/keyboard_guide.md`.

## Implementation status (9 December 2026)

| Item | Status | Where | Checked by |
|---|---|---|---|
| A1 voices loaded late | Fixed | `static/explorer_page.js` `waitForVoices`, `static/app.js` `voicesReady` | `tests/js/explorer_page.test.js`; Chrome check |
| A2 server asked first | Fixed: computer voice first, Sarvam only without one, 250 ms delay, cache, stop after 404/503 | `static/app.js` speech section | Chrome: 0 Sarvam requests with Lekha/Soumya; 1 request when no Kannada voice |
| A3 X on the language menu | Fixed | `isExploreShortcut` (`allow`) | JS test; Chrome check |
| A4 X inside the explorer | Fixed | `isExploreShortcut` (`explorer`) | JS test; Chrome check |
| A5 screen-reader letter keys | Partly: X can be turned off (WCAG 2.1.4); behaviour documented | `static/index.html`, `docs/keyboard_guide.md` | **Open:** NVDA session |
| A6 stray `?`, English voice | Fixed: message rewritten; en-IN voice preferred | `static/app.js`, `pickVoice` | JS test |
| B1–B8 Hindi and Kannada wording | Fixed: role-aware text from `engine/explore_i18n.py` | `engine/explore_i18n.py` | `tests/test_explore_i18n.py` (one test per item) |
| B9 English messages in Hindi/Kannada | Fixed for every keyboard message (ids). Parser errors and the visual status line stay in English | `static/explorer_keys.js` `announceKey`, `static/explorer_language.js` | `tests/js/explorer_language.test.js` |
| B10 native-speaker review | **Open** | wording in the `_TEXT` tables of `engine/explore_i18n.py` and `static/explorer_language.js` | golden files `tests/golden/explorer_hi.json`, `explorer_kn.json` |
| C1 two engines | Fixed: API `lang`, one role logic | `app.py`, `engine/explore_i18n.py` | `tests/test_api.py` |
| C2 tests | Fixed | 108 Python + 21 JS tests added | `pytest`, `node --test tests/js/` |
| C3 keys not in the spec | Fixed | `docs/keyboard_guide.md` §2 and "Explorer language"; `extraHelpItems` | JS test; Chrome check |
| D1 X shortcut | Decided as option (b): kept, ignored inside the explorer, can be turned off | | Team to confirm |
| D2 where translations live | Python (`engine/explore_i18n.py`) | | |
| D3 when Sarvam is used | Only when the computer has no voice | | Team to confirm |

Not changed: the English explorer text. The English quick text stays short by design (`tests/test_explore.py` pins it to three words), so "Left side" still does not name its content in English. Hindi and Kannada match English, except that a side holding a single number also gives the number ("दायाँ पक्ष 14").

## Summary

The explorer opens and can be navigated in all three languages. Two kinds of problem keep it from working well:

1. **It sometimes opens silently or doesn't open at all.** This comes from how speech is chosen and how the X key is handled (section A). It explains the report that Hindi "isn't actually doing it".
2. **The Hindi and Kannada text is generated separately from the English, and it is less accurate.** It loses the coefficient, multiplier and exponent explanations. Moving with the arrows announces only the type of part, not its content (section B).

Each problem below has an ID, the evidence, the fix, and a check that it's done. The order of work is in section E.

## How this was tested

- **Content in all three languages.** We dumped the quick (Space), detailed (I) and context (C) text for every node of 12 equations. The equations were run through the real `/api/parse-expression` and then through `ExplorerLanguage.localize`.
- **Real browser.** We drove the live page in Google Chrome on macOS with Playwright, using the Mac's own voices: Rishi (en-IN), Lekha (hi-IN) and Soumya (kn-IN). Speech was muted, and every `speak`, `start`, `end` and `error` event was logged.
- **No `SARVAM_API_KEY` was set.** That is the default setup on a team member's machine.
- **Existing tests:** `node --test tests/js/` gives 93 passed.

In that clean Chrome session, Hindi and Kannada behaved the same way. Explore opened the tree, moved focus to the whole equation, and Lekha (Hindi) or Soumya (Kannada) began reading. So Hindi is not broken in every case. It fails under the conditions in A1 to A4, which depend on timing and on where focus is. **For whoever reported the bug:** note the grey status line under the Announcements box when it fails. That text tells us which of A1 to A4 it was.

## A. Why Explore sometimes does nothing (fix first)

### A1. The fallback voice is looked up before the browser has loaded its voices (confirmed)
- **Where:** `static/app.js`, `speak()` and `playServerVoice()`.
- **Evidence:** Chrome returns an empty list from `speechSynthesis.getVoices()` until it fires `voiceschanged`. That can take a moment after page load, and longer on a first visit. The code never waits for the event. When we simulated the empty list, Explore in Hindi spoke nothing. The status line then showed: "Voice playback unavailable. Check the server?s Sarvam key, connection and credits."
- **Why it looks like a Hindi bug:** Hindi and Kannada always go through this fallback (see A2). English uses the browser voice more directly. Whichever language is tried first after loading the page is the one that fails.
- **Fix:** add a `voicesReady()` promise that resolves on `voiceschanged` or after about 1.5 s. Await it before picking a voice. Also show an accurate message ("No Hindi voice found on this computer") instead of blaming the Sarvam key.
- **Done when:** a fresh page load followed immediately by Explore in Hindi is heard every time.

### A2. Hindi and Kannada always ask the server first, even when the computer has a voice (confirmed)
- **Where:** `static/app.js` `speak()` sends every non-English announcement to `POST /api/explorer-speech` and falls back to the browser only after that fails.
- **Evidence:** with no key, every arrow press, I, C and R makes a request that returns 503 before anything is spoken. Each press waits on that round trip.
  - **With a key:** the server allows 30 requests a minute per user and 120 overall (`engine/explorer_speech.py`), and waits up to 5 s for each one. Fast arrowing reaches "Voice limit reached".
  - **The guide says the opposite:** `docs/keyboard_guide.md` ("Live explorer language") says the server voice is used only when the computer has no Hindi or Kannada voice.
- **Fix:** use the browser voice first when one exists for the language. Use Sarvam only when none does. Remember a 503 for the rest of the session so the page stops asking. When Sarvam is used, fetch the quick texts of the current node's neighbours in advance, so arrow moves play straight from the cache.
- **Done when:** with no key on a Mac, the browser makes no `/api/explorer-speech` requests. With a key, holding the arrow down never produces a 429.

### A3. X does nothing while focus is on the language menu (confirmed)
- **Where:** `static/app.js`, the page-wide keydown handler for X, which ignores keys pressed on `input, textarea, select`.
- **Evidence:** pick Hindi in the "Explorer language" menu with the keyboard, then press X. The explorer stays hidden and the status line keeps saying "Enter an equation and select Explore." This is the most natural way to "choose Hindi, then explore", so it is the likeliest match for the bug report.
- **Fix:** depends on decision D1. At minimum, move focus to the Explore button after the language changes. Or keep X, and accept it on the language menu because X isn't one of the menu's letters.
- **Done when:** choosing a language from the keyboard and then pressing X opens the explorer.

### A4. X inside the explorer throws away your position (confirmed)
- **Where:** the same X handler. The tree doesn't handle X, so the event reaches the page-wide handler.
- **Evidence:** after moving down to "Multiplier 2", pressing X re-parses the expression and moves focus back to "Equation". The opening announcement plays again, and the student loses their place.
- **Fix:** ignore X while focus is inside `#explorer`. This is one condition in the handler.
- **Done when:** X inside the tree does nothing and focus stays put.

### A5. Screen readers take the single-letter keys first (by design; not yet tested with NVDA)
- **What happens:** in NVDA's browse mode, E, H, K and X already mean "next edit field, heading, link and checkbox". NVDA keeps those keys, so X never reaches the page for screen-reader users, who are the people this feature is for. Inside the tree, NVDA normally switches to focus mode, so E/H/K probably work there. That still needs to be checked.
- **Accessibility rule:** WCAG 2.1.4 (Character Key Shortcuts) applies to a single-letter shortcut that works across the whole page, like X. The user must be able to turn it off or remap it, or it must work only while its component has focus. E/H/K pass because they only work inside the tree. X fails.
- **Fix:** see decision D1.
- **Done when:** decision D1 is implemented and one NVDA session is recorded in `docs/accessibility_checklist.md`.

### A6. Small fixes in the same code
- The error message contains a stray `?` instead of an apostrophe ("server?s"), at `static/app.js:114`.
- The English voice is chosen by its first two letters ("en"), so it can pick an American voice instead of Rishi (en-IN). Match the full language code first.

## B. What Hindi and Kannada students actually hear

All examples are real output. The English column is the existing text from `engine/explore.py`.

### B1. The roles are lost: coefficient, multiplier and exponent all become "a fixed number"
`localize()` rebuilds every text from the node's *type* (Add, Mul, Number…) and ignores its *role*, which is the main thing the explorer teaches.

| Part | English | Hindi now (and what it means) |
|---|---|---|
| 3 in `3x` | "3 is the coefficient of x… the term means 3 times x" | "यहाँ 3 एक निश्चित संख्या है" (3 is a fixed number here) |
| 2 in `2(x+3)` | "multiplies every part inside the brackets… not a coefficient" | "यहाँ 2 एक निश्चित संख्या है" |
| 2 in `x^2` | "x is multiplied by itself… not a constant or a coefficient" | "2 is a fixed number. It is the exponent of x." |
| `x^2` | "x squared means x times x" | "the exponent says which power of the base to take" |

**Fix:** write one Hindi and one Kannada template for every sentence `explore.py` produces, keyed by role (see C1).

### B2. Wrong wording for every multiplication
"इसका पूरे एक्स से गुणा होता है" means "it is multiplied by the **whole** x". "Whole" is only right next to a bracket. Kannada has the same mistake ("ಇಡೀ ಮೌಲ್ಯ"). **Fix:** say "whole" only when the other factor is a group.

### B3. Arrow moves announce only the type of part, not its content
When focus moves, the screen reader reads the quick text. In Hindi and Kannada, every part that contains other parts is announced by its type alone:

- left side: "बायाँ पक्ष"
- brackets: "कोष्ठक"
- power: "घात"
- multiplication: "गुणा"
- right side of `= -14`: "दायाँ पक्ष", without the value

The worst case is the coefficient in `-3x`, announced as "गुणांक" with no number. The student has to press I on every part to find out where they are. English has the same gap for "Left side" and "Right side".

**Fix:** a short version of the content in every quick text, e.g. "बायाँ पक्ष: 3x जोड़ 5" or "गुणांक ऋण 3". Long contents are cut off at a set length.

### B4. Negative numbers are read as "the opposite of 2"
`-2(x-3)^2` gives "(2 की विपरीत संख्या)". `= -14` gives "(14 की विपरीत संख्या)". Students say "ऋण 2" / "ಋಣ 2". **Fix:** a negated number is read as "ऋण n" / "ಋಣ n". "Opposite of" is kept for negating a whole expression.

### B5. You can't tell where brackets start and end by ear
`2(3(x+1)+4)` is read as "((3 और (एक्स और 1 का योग) का गुणनफल) और 4 का योग)". The brackets in the text are not spoken, so the nesting is lost. English already solves this with "the group … end group" (`END_GROUP` in `explore.py`). **Fix:** use spoken group starts and ends, as English does.

### B6. I and C say the same thing, and C never says which side you're on
- For numbers and the variable, the I text is the generic sentence with the C text stuck on the end. Pressing C repeats the last half of I.
- C never says whether the part is on the left or right side. English C does ("It is part of the left side of the equation").
- The `context` function in each language pack is never called.

**Fix:** follow English: I explains what the part means, C explains where it sits.

### B7. The whole-equation text is joined awkwardly and repeats itself
- **Awkward join:** the root's I text is "बाईं ओर, " followed by the left side's *instruction* sentence ("…में 5 जोड़ने पर इस भाग का मान मिलता है").
- **Repetition:** the opening announcement is the same text plus the key guide. Pressing I or R right after opening repeats the opening almost word for word.

**Fix:** template the whole-equation sentence the way `explore.py` does: "the left side, …, has the same value as the right side, …".

### B8. Every variable is read as "एक्स" / "ಎಕ್ಸ್"
`p.x` is used for every variable, whatever its name. **Fix:** read the variable's own name. Map x, y and z to their spoken forms, and fall back to the letter itself.

### B9. Some messages stay in English
These are spoken in English inside a Hindi or Kannada session:
- "There is no detailed explanation for…" and "There is no context for…"
- parser errors
- the status line
- "Voice playback unavailable"

The current approach also matches English messages by exact text in `localizeAnnouncement`, so any change to the English wording silently breaks the translation. **Fix:** keep messages in a table keyed by ID, not by English text.

### B10. Nobody has reviewed the terms yet
`docs/i18n_review.md` already says the Hindi and Kannada terms are candidates. A native speaker who knows the Class 7 textbooks should approve them before release. Examples to check:
- अचर पद
- बाहरी गुणक
- ಚರಾಕ್ಷರ
- ಕೂಡಿಸು vs ಸಂಕಲನ

## C. Structure and tests

### C1. Two explanation engines that will drift apart
English is written in Python (`engine/explore.py`, with 1,900+ tests). Hindi and Kannada are a second, simpler engine in JavaScript (`static/explorer_language.js`). Every improvement to the English has to be redone in the JS, and it hasn't been: that is the cause of B1 to B8.

**Fix (recommended):**
- `build_explorer_tree(ast, lang="en-IN")` builds all three languages from the same role logic, using translated sentence templates.
- `/api/parse-expression` accepts a `lang` field.
- Switching with E/H/K fetches the tree for the new language and swaps in its text. Node IDs are the same in every language, so focus stays where it is.
- `explorer_language.js` shrinks to the help and boundary messages.
- `docs/contracts.md` and `docs/api.md` must be updated for the new `lang` field, and the team told (README rule).

### C2. Tests don't cover Hindi, Kannada or speech
- `tests/js/explorer_language.test.js` has a handful of checks.
- No golden output exists for Hindi or Kannada. English has `tests/golden/explanations_en.json`.
- No test covers voice selection, the X key or the language keys.

**Fix:** add `tests/golden/explorer_hi.json` and `explorer_kn.json` for the 12 audit equations, plus tests for every confirmed bug in A1 to A4.

### C3. E/H/K are not part of the keyboard spec
They appear only in a paragraph added to the end of `docs/keyboard_guide.md`. The key table in §2 doesn't list them, and neither does the English `?` help list (`HELP_ITEMS` in `explorer_keys.js`). How they behave has never been specified:
- what is announced on a switch, and in which language
- whether a held key repeats
- what happens in Screen reader mode

**Fix:** add them to §2 and §4 and to `HELP_ITEMS`, write down the agreed behaviour, and test it.

## D. Decisions for the team

- **D1. What to do with the page-wide X shortcut.** Options:
  - (a) Remove it and keep the Explore button and Enter in the expression box. **Recommended**: it's simplest and fixes A3, A4 and A5.
  - (b) Keep it, ignore it inside the explorer, and add a setting to turn it off.
  - (c) Change it to Alt+Shift+X.
- **D2. Where translations live:** in Python with the English, as C1 recommends, or kept in JS.
- **D3. When Sarvam is used:** only when the computer has no voice, as A2 recommends, or always, for a consistent voice. If always, the request limit and pre-fetching have to be redesigned.
- **D4. Who reviews the terms** in B10, and by when.

## E. Implementation order

| Phase | Items | Files | Result |
|---|---|---|---|
| 1. Make it work | A1, A2, A3, A4, A6 | `static/app.js`, `engine/explorer_speech.py` | Explore always opens and speaks in all three languages, with or without a Sarvam key |
| 2. Keys | D1, A5, C3 | `static/app.js`, `static/explorer_keys.js`, `docs/keyboard_guide.md`, tests | E/H/K/X are specified, in the help, tested, and meet WCAG 2.1.4 |
| 3. Content | C1, then B1 to B9 | `engine/explore.py`, `app.py`, `static/explorer_language.js`, contracts | Hindi and Kannada say what English says, and arrow moves name the content |
| 4. Verify | C2, B10, NVDA session | `tests/`, `docs/i18n_review.md`, `docs/accessibility_checklist.md` | Golden tests, native-speaker approval, one recorded screen-reader session |

Phases 1 and 2 change `static/app.js`, which is Member 5's file. Agree on the change with Member 5 before opening the pull request.

## F. Already fine

- Text length is fine: across 12 equations, the longest Hindi or Kannada text was 440 characters, well under the server's 1000-character limit.
- Language switching keeps focus on the same node and updates both the visible labels and the screen-reader labels.
- The language choice and the announcement mode are remembered between visits.
