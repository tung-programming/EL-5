# Audit: Hindi in the expression explorer

Owner: Member 4
Date: 9 December 2026
Follows: `docs/explorer_audit.md` (the general explorer audit). This document covers only the reports that Hindi does not work while Kannada does.

## Summary

Three Hindi failures were reported on the same Mac:
- Explore does nothing.
- Only "comma, 2, 3, comma, I" is heard.
- Hindi "isn't working at all".

The page code, the server and the Mac's Hindi voice were each tested separately and work. The failures come from four causes, all of which are now fixed or detected:

| # | Cause | Hindi-specific? | Status |
|---|---|---|---|
| H1 | Chrome lists no voices for a moment after the page loads; the old page gave up | No, but Hindi was tried first | Fixed in the general audit (A1) |
| H2 | A second, month-old copy of the app is still running on port 8765. It answers Hindi requests in English | No | The page now detects it and says so. The old server still has to be stopped |
| H3 | After leaving the explorer, **More detail** and **Repeat** spoke the Hindi text with the English voice. That voice reads only the digits and punctuation: "comma, 2, 3, comma, I" | Affects Hindi and Kannada | **Fixed**; reproduced before and after |
| H4 | Chrome offers to translate Hindi pages into English on this machine (Kannada is on its "never translate" list). Translating rewrites the explorer's Hindi text into English | **Yes** | The explorer is now marked "do not translate". Not yet confirmed on the reporting machine |

What is left needs the reporter's browser: see section F.

## A. What was reported

| When | Report | Page version at the time |
|---|---|---|
| 1 | "In Kannada the explorer kinda works with the I key, but in Hindi when I pressed explore, it isn't actually doing it" | Before the explorer audit |
| 2 | "When I press Hindi explorer, all I hear is comma 2 3 comma i, something something" | After the explorer audit |
| 3 | "Hindi just isn't working at all; Kannada is working when I type explorer" | After the old-server check |

## B. What was tested, and the evidence

All tests ran on the reporting Mac, in Google Chrome (the same browser and version), against the running app. Speech was muted or recorded to files, so the results come from Chrome's speech events, not from listening.

| Check | Method | Result |
|---|---|---|
| The Mac's Hindi voice works | `say -v Lekha` the Hindi opening into a file | 11.3 s of audio: Lekha reads the Devanagari |
| What an English voice does with Hindi | The same text with Rishi and Samantha | 1.6 s: they skip the Devanagari and read only commas, digits and the "I". **This matches report 2 exactly** |
| Voices Chrome offers for Hindi | `speechSynthesis.getVoices()`, with and without Google's online voices | Lekha (on the computer) and Google हिन्दी (online). Kannada: Soumya. The default voice is Rishi (English) |
| Voice the page chooses | Page code, in Chrome | Lekha for Hindi, Soumya for Kannada |
| Words Chrome actually speaks | Chrome's word-boundary events while the explorer opens in Hindi | "समीकरण / अन्वेषक। / पूरा / समीकरण। / यह / बताता / है …": Hindi words, in a headless and a normal Chrome window |
| Server on port 8000 | `POST /api/parse-expression` with `lang: hi-IN` | Hindi tree |
| Server on port 8765 | The same request | **English tree**: the server was started on 13 November, before Hindi existed, without `--reload` |
| More detail / Repeat after Escape | Chrome, Hindi explorer, move, Escape, then each button | **Before the fix:** `en-IN | Rishi | समीकरण का बायाँ पक्ष…`. **After:** `hi-IN | Lekha | …` |
| Chrome translate settings on the reporting machine | Chrome preferences | Translation on. Never translate: English, Kannada. Hindi translation has been accepted before. Hindi is not a preferred language, so Chrome offers to translate Hindi but never Kannada |
| Extensions | The installed extensions' code | One extension runs on every page. It only listens for messages: no key or speech handling. Ruled out |
| Screen reader | Process list | VoiceOver is not running |

## C. Causes in detail

### H1. Voices not loaded yet (fixed earlier)

Before the explorer audit, the page looked up a Hindi voice without waiting for Chrome to load its voices. It also asked the Sarvam server first, which returns 503 without a key. On the first try after loading the page, nothing was spoken. Fixed in the general audit, A1 and A2: the page waits up to 1.5 s for the voices, and uses the computer's voice first. This is the most likely cause of report 1.

### H2. The old server on port 8765

`uvicorn app:app --port 8765` has been running since 13 November without `--reload`. It serves today's page files, which are read from disk on every request. Its Python code, though, is the version loaded at startup. It ignores `lang` and returns English, and it has no speech endpoint. On that port:
- Hindi and Kannada show English text.
- Lekha or Soumya read "The whole equation…".

**Fixed in the page:** when the server answers a Hindi or Kannada request in English, Explore stops and says: "The server answered in English, so it is running old code. Stop it, start it again with: uvicorn app:app --reload, then refresh this page."

**Still to do:** stop that server (close its terminal, or `kill 91618`), and use `http://localhost:8000`.

### H3. Hindi text spoken by the English voice: "comma, 2, 3, comma, I"

**Mechanism:**
1. The page remembers the selected part's detailed text for **More detail**. After Escape, the explorer is hidden.
2. The button then treated that text as a step-checker result, which is always spoken in English.
3. **Repeat** then repeated it in English too.
4. The English voice (Rishi) skips Devanagari, so the student hears "comma … 2 … 3 … comma … I". The "I" comes from "I दबाएँ" ("press I").

**Fix:**
- The page now records where each detail came from. Explorer text is always spoken in the explorer's language, even after the explorer is closed.
- As a safety net, `ExplorerPage.speechLanguage` sends any text written in Devanagari to a Hindi voice, and any text in Kannada script to a Kannada voice, whatever language the caller asked for. Text in either script can no longer reach an English voice.

**Verified:** in Chrome, both buttons now speak `hi-IN | Lekha`. Tests are in `tests/js/explorer_page.test.js` ("Hindi or Kannada script is spoken in that language…").

### H4. Chrome translating the Hindi explorer (the Hindi-only difference)

On the reporting machine, Chrome is set never to translate Kannada, but it offers to translate Hindi, and a Hindi translation has been accepted before. When Chrome translates a page:
- it replaces the visible text with English, including the explorer's labels and the hidden announcement region that screen readers read;
- it keeps translating new text as it appears.

A student who chose Hindi would then see and hear English. Kannada is never translated. This fits "Hindi isn't working, Kannada is".

**Fix:** the explorer tree and its announcement region now carry `translate="no"` and `class="notranslate"`, which Chrome respects. The rest of the page can still be translated.

**Not yet confirmed:** automated Chrome cannot show the translate bar, so this needs the reporter's browser. Chrome's translate icon in the address bar shows whether the page is translated.

### Ruled out

- **The Mac's Hindi voice.** Lekha speaks the text in Chrome and with `say`.
- **The Hindi text.** Lekha speaks every word, and the text length is far below any limit.
- **The installed extension that runs on every page.** It doesn't handle keys or speech.
- **VoiceOver.** It isn't running.

## D. Possible causes that only the reporter's browser can show

| Possibility | What would show it | Fix |
|---|---|---|
| The tab is on port 8765 | The address bar; the page says "The server answered in English…" when Explore is pressed | Use `localhost:8000`; stop the old server |
| Announcements is set to Screen reader, with no screen reader running. The page then writes to the screen-reader region and says nothing | The Announcements setting on the page | Choose Read aloud |
| Chrome is translating the page (H4) | The translate icon in the address bar | Show original; Chrome menu → Translate → Never translate Hindi |
| The page is an old copy from the browser cache | The page source should load `app.js?v=15` | Cmd+Shift+R |
| Lekha speaks correctly, but the Hindi is hard to follow by ear | The line under the status names Lekha (hi-IN) | Wording and speed, for the native-speaker review (B10 of the general audit) |

## E. The speech check (removed)

A temporary **Check Hindi and Kannada speech** button tested the browser it ran in. It reported the server, the page version, whether Chrome was translating, the voice each language got, and the words that voice actually spoke. On the reporting Mac it reported Lekha and Soumya speaking Hindi and Kannada words, and it flagged the old server on port 8765 as "answered in English". It was removed at the project owner's request. The line under the explorer status, "Reading aloud with Lekha (hi-IN, on this computer)", remains as the visible check.

## F. Next steps

1. Stop the old server on port 8765, open `http://localhost:8000`, and press Cmd+Shift+R.
2. If Chrome's translate icon in the address bar shows the page as translated, choose Show original, and set Chrome never to translate Hindi.
3. Open the explorer in Hindi. The line under the status should read "Reading aloud with Lekha (hi-IN, on this computer)."
4. If Lekha is named and speaks Hindi, but Hindi is still hard to follow, the problem is the wording or the speaking rate, not the code. Take it to the native-speaker review.

## G. Changes made for this audit

| File | Change |
|---|---|
| `static/app.js` | **More detail** and **Repeat** keep the explorer's language (H3). Any Hindi or Kannada script goes to a matching voice (H3). The old server is detected (H2). The "Reading aloud with …" line |
| `static/explorer_page.js` | `speechLanguage(text, lang)` |
| `static/index.html` | `translate="no"` on the explorer and its announcement region (H4) |
| `tests/js/explorer_page.test.js` | Tests for `speechLanguage` |

Checks after the changes: 2179 Python tests, 108 JS tests, and 16 browser scenarios in Chrome on the reporting Mac all pass.
