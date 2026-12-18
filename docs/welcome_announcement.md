# Welcome announcement

The spoken welcome a student hears on entering Algebra Studio, in English,
Kannada and Hindi, played back to back.

**Status:** recorded and playing in the app. The Hindi and Kannada are not yet
reviewed by a native speaker (same as `docs/checker_i18n.md`).

## Recordings

| Language | File | Length |
|---|---|---|
| English (`en-IN`) | `frontend/src/assets/audio/welcome_en.mp3` | 14.0 s |
| Kannada (`kn-IN`) | `frontend/src/assets/audio/welcome_kn.mp3` | 18.1 s |
| Hindi (`hi-IN`) | `frontend/src/assets/audio/welcome_hi.mp3` | 16.6 s |

Generated once (2026-12-10) through the app's own `/api/check-speech`
endpoint, so they use exactly the app's voice: Sarvam `bulbul:v3`, speaker
`shubh`, MP3 (128 kbps, mono, 22.05 kHz), default pace. Vite bundles them into
`frontend/dist/assets/` on `npm run build`.

To re-record after changing a script: run the server with `SARVAM_API_KEY` set,
then for each language:

```
curl -X POST localhost:8000/api/check-speech -H 'Content-Type: application/json' \
  --data-binary @welcome_kn.json -o frontend/src/assets/audio/welcome_kn.mp3
```

where `welcome_kn.json` is `{"text": "<script>", "lang": "kn-IN"}`. Also update
the `welcome` text in `frontend/src/lib/uiText.js`, which is what screen-reader
users get.

## Key help (?) recordings

| Language | File | Length |
|---|---|---|
| English (`en-IN`) | `frontend/src/assets/audio/help_en.mp3` | 37.7 s |
| Kannada (`kn-IN`) | `frontend/src/assets/audio/help_kn.mp3` | 46.2 s |
| Hindi (`hi-IN`) | `frontend/src/assets/audio/help_hi.mp3` | 39.4 s |

Same voice and settings as the welcome. Each one is the exact text of
`recordedHelp(lang)` in `frontend/src/lib/keyHelp.js` (keys that work
everywhere, then the step checker's, then the explorer's). Pressing ? plays
the file for the page's language, then reads the feedback keys using the
cached multilingual voice. Pressing ? again starts it over. Escape or any
other spoken action stops it. With Read aloud off, the complete
`helpSpeech(lang)` text goes to the screen reader.

`tests/js/key_help.test.js` stores a hash of each recorded text. If the key
list or its wording changes, that test fails until the language is re-recorded
and its hash updated.

Re-recording note: Kannada help takes Sarvam about 6 s, longer than the
server's 5 s limit in `engine/check_speech.py`, so `help_kn.mp3` was requested
from Sarvam directly with the same body (`bulbul:v3`, `shubh`, `mp3`,
`kn-IN`) and a longer timeout.

## How it plays (`frontend/src/lib/welcome.js`)

- English, then Kannada, then Hindi, back to back (about 49 s at normal
  speed), whatever language is selected.
- Any key pressed while it plays (L, ?, Tab, a letter …) stops the whole
  welcome, and the key then does its usual job. Once the welcome has ended,
  keys no longer affect speech.
- Once per browser tab session (`sessionStorage["welcome-heard"]`), and only
  once per page load however often React renders. To hear it again, open the
  page in a new tab, or run `sessionStorage.removeItem("welcome-heard")` in
  the console and reload.
- Read aloud on: the MP3s play on the app's one audio channel
  (`playRecordings` in `lib/speech.js`), so L, ?, a checked step or focusing a
  box stops them. Read aloud off: the welcome text in the page's language goes
  to the screen reader instead; no second voice.
- Browsers block sound until the first click or key press. If the first try is
  blocked, the welcome plays after the student's first key (on key up, after
  Tab has moved focus) or click. If that first key is one of the app's own (L,
  Q, E, ?, explorer keys) or Escape, the welcome is skipped for this page load.
- No server or Sarvam call: the MP3s are static files.

## Scripts (as recorded)

### English (`en-IN`)

```
Welcome to Algebra Studio! Here, you can explore algebra and solve equations step by step. Press L to change the language between English, Kannada and Hindi. And at any time, press the question mark key to hear all the keyboard shortcuts and accessibility keys.
```

### Kannada (`kn-IN`)

```
ಆಲ್ಜೀಬ್ರಾ ಸ್ಟುಡಿಯೋಗೆ ಸ್ವಾಗತ! ಇಲ್ಲಿ ನೀವು ಬೀಜಗಣಿತವನ್ನು ಕಲಿಯಬಹುದು ಮತ್ತು ಸಮೀಕರಣಗಳನ್ನು ಹಂತ ಹಂತವಾಗಿ ಬಿಡಿಸಬಹುದು. ಇಂಗ್ಲಿಷ್, ಕನ್ನಡ ಮತ್ತು ಹಿಂದಿ ಭಾಷೆಗಳ ನಡುವೆ ಬದಲಾಯಿಸಲು L ಒತ್ತಿ. ಎಲ್ಲಾ ಕೀಬೋರ್ಡ್ ಶಾರ್ಟ್‌ಕಟ್‌ಗಳು ಮತ್ತು ಪ್ರವೇಶಸೌಲಭ್ಯ ಕೀಗಳ ಬಗ್ಗೆ ಕೇಳಲು ಯಾವಾಗ ಬೇಕಾದರೂ ಪ್ರಶ್ನಾರ್ಥಕ ಚಿಹ್ನೆ (?) ಒತ್ತಿ.
```

### Hindi (`hi-IN`)

```
अल्जेब्रा स्टूडियो में आपका स्वागत है! यहाँ आप बीजगणित सीख सकते हैं और समीकरणों को चरण-दर-चरण हल कर सकते हैं। अंग्रेज़ी, कन्नड़ और हिंदी के बीच भाषा बदलने के लिए L दबाएँ। सभी कीबोर्ड शॉर्टकट और एक्सेसिबिलिटी कुंजियों के बारे में सुनने के लिए किसी भी समय प्रश्नचिह्न (?) दबाएँ।
```
