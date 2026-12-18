// One audio channel for the whole app, ported from static/app.js.
//
// Explorer text: the server's Sarvam voice first, in every language
// (/api/explorer-speech), sent a few sentences at a time; this computer's
// voice takes over from where Sarvam stopped after an error, a voice limit or
// 4 s without an answer, and for the rest of the visit when the server has no
// voice (no SARVAM_API_KEY). Checker results: the Sarvam voice first
// (/api/check-speech), the browser's voice after a failure or 4 s. Other
// short messages (language names): this computer's voice.
// Every new announcement or cancel bumps one token, so a late answer from an
// older request never talks over a newer one.
import { ExplorerPage } from "./legacy.js";

const SERVER_VOICE_DELAY = 250; // ms; rapid arrow presses fetch only where the student stops
const RESULT_VOICE_TIMEOUT = 4000; // ms
const AUDIO_CACHE_SIZE = 64;
const CHARS_PER_SECOND = 14; // at rate 1; a first guess, corrected by each sentence spoken
const PROGRESS_INTERVAL = 50; // ms
const SERVER_CHUNK = 400; // characters per explorer voice request (the server takes 1000)

let speechToken = 0;
let voicesPromise = null;
let serverVoiceUnavailable = false; // after a 404 or 503, for this visit
let resultVoiceUnavailable = false;
let serverTimer = 0;
let pendingAudio = null;
let serverAudio = null;
let audioUrl = "";
const audioCache = new Map(); // "lang|text" -> Blob, oldest first
const serverRequests = new Map(); // "lang|text" -> Promise<Blob>, while in flight
// Speech that reports where it is (speakTracked): at most one at a time.
let tracked = null; // {token, onProgress, onDone, finished}
let progressTimer = 0;
let charsPerSecond = CHARS_PER_SECOND;

let rate = 1;
// Where the "Reading aloud with …" notes and voice errors go:
// note({ target: "explorer" | "result" | "app", error, key, values })
// key and values name a message in lib/uiText.js, so the page shows it in the
// page's language (values.lang is the voice's language, values.detail a key).
let note = () => {};

export function setRate(value) {
  rate = Number(value) || 1;
}

export function onNote(fn) {
  note = fn || (() => {});
}

export function speechAvailable() {
  return "speechSynthesis" in window && typeof window.SpeechSynthesisUtterance === "function";
}

/** Changes whenever speech starts or is cancelled: a caller that waits can
 *  check nothing else was said in the meantime. */
export function speechTurn() {
  return speechToken;
}

export function cancelSpeech() {
  const stopped = tracked;
  speechToken++;
  window.clearInterval(progressTimer);
  window.clearTimeout(serverTimer);
  if (pendingAudio) pendingAudio.abort();
  if (serverAudio) serverAudio.pause();
  if (audioUrl) URL.revokeObjectURL(audioUrl);
  pendingAudio = serverAudio = null;
  audioUrl = "";
  if (speechAvailable()) window.speechSynthesis.cancel();
  finishTracked(stopped, false);
}

// ---- Position while speaking -----------------------------------------------
//
// speakTracked() calls onProgress(charIndex) as the voice moves through the
// text and onDone(completed) once: true when it was read to the end, false
// when it was cancelled, replaced by other speech, or could not be played.
// The browser's voice reads one sentence at a time and says exactly where it
// is when it fires word boundaries; otherwise the position is estimated from
// the time spoken. A recorded Sarvam clip is followed by its playback time.

function startTracked(token, track) {
  if (!track) return null;
  tracked = { ...track, token, finished: false };
  return tracked;
}

function reportProgress(t, index) {
  if (t && !t.finished && t.token === speechToken && t.onProgress) t.onProgress(index);
}

function finishTracked(t, completed) {
  if (!t || t.finished) return;
  t.finished = true;
  if (tracked === t) tracked = null;
  if (t.token === speechToken) {
    window.clearInterval(progressTimer);
    if (!completed) t.onUnavailable?.();
  }
  if (t.onDone) t.onDone(completed);
}

/** Sentences of `text` with their start offsets. A full stop only ends a
 *  sentence before a space or the end, so "2.50" stays whole. */
export function sentences(text) {
  const out = [];
  let start = 0;
  for (let i = 0; i < text.length; i++) {
    if (!".!?।".includes(text[i])) continue;
    if (i + 1 < text.length && !/\s/.test(text[i + 1])) continue;
    let end = i + 1;
    while (end < text.length && /\s/.test(text[end])) end++;
    out.push({ start, text: text.slice(start, end) });
    start = end;
    i = end - 1;
  }
  if (start < text.length) out.push({ start, text: text.slice(start) });
  return out.filter((s) => s.text.trim());
}

function speakSentencesInBrowser(text, lang, voice, token, t, from = 0) {
  const parts = sentences(text).filter((part) => part.start >= from);
  const next = (i) => {
    if (token !== speechToken) return;
    if (i >= parts.length) {
      finishTracked(t, true);
      return;
    }
    const part = parts[i];
    const utterance = new window.SpeechSynthesisUtterance(part.text);
    utterance.lang = lang;
    if (voice) utterance.voice = voice;
    utterance.rate = rate;
    let began = 0;
    let exact = false; // this voice reports word boundaries
    utterance.onstart = () => {
      if (token !== speechToken) return;
      t.onProvider?.("browser");
      began = performance.now();
      reportProgress(t, part.start);
      window.clearInterval(progressTimer);
      progressTimer = window.setInterval(() => {
        if (exact || token !== speechToken) return;
        const spoken = ((performance.now() - began) / 1000) * charsPerSecond * rate;
        reportProgress(t, part.start + Math.min(part.text.length - 1, Math.floor(spoken)));
      }, PROGRESS_INTERVAL);
    };
    utterance.onboundary = (event) => {
      if (token !== speechToken || typeof event.charIndex !== "number") return;
      exact = true;
      reportProgress(t, part.start + event.charIndex);
    };
    utterance.onend = () => {
      if (token !== speechToken) return;
      window.clearInterval(progressTimer);
      const seconds = began ? (performance.now() - began) / 1000 : 0;
      // learn this voice's speed from a sentence long enough to measure
      if (seconds > 0.6 && part.text.length > 12) charsPerSecond = part.text.length / seconds / rate;
      next(i + 1);
    };
    utterance.onerror = () => {
      if (token === speechToken) finishTracked(t, false);
    };
    window.speechSynthesis.speak(utterance);
  };
  next(0);
}

// Chrome lists no voices until it has loaded them (A1): wait for them once.
function voicesReady() {
  if (!speechAvailable()) return Promise.resolve([]);
  const now = window.speechSynthesis.getVoices();
  if (now.length) return Promise.resolve(now);
  if (!voicesPromise) voicesPromise = ExplorerPage().waitForVoices(window.speechSynthesis, 1500);
  return voicesPromise;
}

function cacheAudio(key, blob) {
  audioCache.set(key, blob);
  while (audioCache.size > AUDIO_CACHE_SIZE) audioCache.delete(audioCache.keys().next().value);
}

function speakInBrowser(text, lang, voice, onProvider) {
  const utterance = new window.SpeechSynthesisUtterance(text);
  if (onProvider) utterance.onstart = () => onProvider("browser");
  utterance.lang = lang;
  if (voice) utterance.voice = voice;
  utterance.rate = rate;
  window.speechSynthesis.speak(utterance);
}

function readingNote(target, voice) {
  note(voice
    ? { target, key: "voiceReading", values: { voice: `${voice.name} (${voice.lang})` } }
    : { target, key: "voiceReadingDefault" });
}

function playBlob(blob, token, onPlay, onBlocked, onProvider) {
  if (token !== speechToken) return;
  if (audioUrl) URL.revokeObjectURL(audioUrl);
  audioUrl = URL.createObjectURL(blob);
  serverAudio = new Audio(audioUrl);
  serverAudio.onplaying = () => {
    if (token === speechToken) onProvider?.("sarvam");
  };
  onPlay();
  serverAudio.playbackRate = rate;
  serverAudio.play().catch(() => {
    if (token === speechToken) onBlocked();
  });
}

function voiceUnavailable(target, lang, detail = "") {
  note({ target, error: true, key: "voiceMissing", values: { lang, detail } });
}

// ---- Recorded clips (the welcome) ---------------------------------------------

/** Play recorded MP3s shipped with the page one after another, on the same
 *  channel as all other speech, so any new announcement or cancel stops the
 *  whole sequence. No server call.
 *  Returns { started, active, cancelled }: `started` resolves true once the
 *  first clip plays, false if it did not (autoplay blocked, or cancelled
 *  first); `active()` is true while the sequence is still playing;
 *  `cancelled()` is true once other speech or a cancel has replaced it. */
export function playRecordings(urls, onEnd) {
  cancelSpeech();
  const token = speechToken;
  let finished = false;
  let resolveStarted;
  const started = new Promise((resolve) => {
    resolveStarted = resolve;
  });
  const next = (i) => {
    if (token !== speechToken || i >= urls.length) {
      finished = true;
      if (token === speechToken) onEnd?.();
      return;
    }
    const audio = new Audio(urls[i]);
    serverAudio = audio;
    audio.playbackRate = rate;
    audio.addEventListener("ended", () => next(i + 1), { once: true });
    audio.play().then(
      () => resolveStarted(true),
      () => {
        if (serverAudio === audio) serverAudio = null;
        finished = true;
        resolveStarted(false);
      },
    );
  };
  next(0);
  return { started, active: () => !finished && token === speechToken, cancelled: () => token !== speechToken };
}

// ---- Explorer text, language names and short messages ----------------------

/** Speak `text` in `lang`. Explorer text (target "explorer"): Sarvam first,
 *  then this computer's voice. Anything else: this computer's voice. */
export function speak(text, lang = "en-IN", target = "explorer") {
  speakWith(text, lang, target, null);
}

/** Speak explorer text and report where the voice is:
 *  track = { onProgress(charIndex), onDone(completed) } (see "Position while
 *  speaking" above). onDone is called exactly once. */
export function speakTracked(text, lang = "en-IN", track = {}) {
  speakWith(text, lang, "explorer", track || {});
}

// Same cached multilingual voice as the explorer. A cancellation invalidates
// the token, whereas an actual playback failure needs a live-region fallback.
export function speakFeedback(text, lang, onUnavailable) {
  speakWith(text, lang, "feedback", { onUnavailable });
}

/** Fetch the Sarvam voice for explorer text that will be said next (the
 *  guided reading's next step), so it plays without a wait. Nothing is said. */
export function prefetchSpeech(text, lang = "en-IN") {
  if (!text || serverVoiceUnavailable) return;
  lang = ExplorerPage().speechLanguage(text, lang);
  voiceChunks(text).forEach((chunk) => serverVoice(chunk.text.trim(), lang).catch(() => {}));
}

function speakWith(text, lang, target, track) {
  if (!text) {
    if (track && track.onDone) track.onDone(true);
    return;
  }
  cancelSpeech();
  // Hindi or Kannada script never goes to an English voice (audit H3).
  lang = ExplorerPage().speechLanguage(text, lang);
  const token = speechToken;
  const t = startTracked(token, track);
  if ((target === "explorer" || target === "feedback") && !serverVoiceUnavailable) speakWithServer(text, lang, token, target, t);
  else speakLocally(text, lang, token, target, t);
}

/** This computer's voice, from character `from` on (after Sarvam stopped
 *  there). `detail` says why Sarvam is not speaking, for the error note when
 *  this computer has no voice either. */
function speakLocally(text, lang, token, target, t, detail = "", from = 0) {
  voicesReady().then((voices) => {
    if (token !== speechToken) return;
    const voice = ExplorerPage().pickVoice(voices, lang);
    if (voice || (lang === "en-IN" && speechAvailable())) {
      readingNote(target, voice);
      if (t) speakSentencesInBrowser(text, lang, voice, token, t, from);
      else speakInBrowser(text.slice(from), lang, voice);
    } else {
      voiceUnavailable(target, lang, detail || (lang === "en-IN" ? "" : "detailServerToo"));
      finishTracked(t, false);
    }
  });
}

/** Sentences grouped into pieces of at most SERVER_CHUNK characters (a longer
 *  sentence is a piece of its own), with their start offsets. */
export function voiceChunks(text) {
  const out = [];
  for (const sentence of sentences(text)) {
    const last = out[out.length - 1];
    if (last && last.text.length + sentence.text.length <= SERVER_CHUNK) last.text += sentence.text;
    else out.push({ start: sentence.start, text: sentence.text });
  }
  return out;
}

const SERVER_DETAILS = { 404: "detailServerMissing", 429: "detailLimit", 503: "detailNoKey" };

/** The Sarvam clip for `text`: from the cache, the request already on its way,
 *  or a new request. Rejects with Error(detail key). */
function serverVoice(text, lang) {
  const key = lang + "|" + text;
  if (audioCache.has(key)) return Promise.resolve(audioCache.get(key));
  if (serverRequests.has(key)) return serverRequests.get(key);
  const request = fetch("/api/explorer-speech", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, lang }),
  })
    .then(async (response) => {
      if (!response.ok) {
        // no key, or an old server: use this computer's voice for the visit
        if (response.status === 404 || response.status === 503) serverVoiceUnavailable = true;
        throw new Error(SERVER_DETAILS[response.status] || "detailFailed");
      }
      const blob = await response.blob();
      cacheAudio(key, blob);
      return blob;
    })
    .catch((error) => {
      throw new Error(String(error.message).startsWith("detail") ? error.message : "detailFailed");
    })
    .finally(() => serverRequests.delete(key));
  serverRequests.set(key, request);
  return request;
}

/** Sarvam, a piece at a time; the next pieces are fetched while one plays.
 *  The highlight follows each clip's playback time. Any failure, or a piece
 *  not there within 4 s, hands the rest of the text to this computer's voice. */
function speakWithServer(text, lang, token, target, t) {
  const chunks = voiceChunks(text);
  if (!chunks.length) {
    finishTracked(t, true);
    return;
  }
  let handedOver = false;
  const handOver = (i, detail) => {
    if (token !== speechToken || handedOver) return;
    handedOver = true;
    window.clearInterval(progressTimer);
    if (serverAudio) serverAudio.pause();
    speakLocally(text, lang, token, target, t, detail, chunks[i].start);
  };
  let pending = null;
  const play = (i) => {
    if (token !== speechToken || handedOver) return;
    if (i >= chunks.length) {
      finishTracked(t, true);
      return;
    }
    const chunk = chunks[i];
    const timer = window.setTimeout(() => handOver(i, ""), RESULT_VOICE_TIMEOUT);
    pending[i].then(
      (blob) => {
        window.clearTimeout(timer);
        if (token !== speechToken || handedOver) return;
        if (audioUrl) URL.revokeObjectURL(audioUrl);
        audioUrl = URL.createObjectURL(blob);
        const audio = new Audio(audioUrl);
        serverAudio = audio;
        audio.onplaying = () => {
          if (token === speechToken && !handedOver) t?.onProvider?.("sarvam");
        };
        audio.playbackRate = rate;
        if (i === 0) note({ target, key: "voiceSarvam", values: { lang } });
        reportProgress(t, chunk.start);
        window.clearInterval(progressTimer);
        progressTimer = window.setInterval(() => {
          if (token !== speechToken || !Number.isFinite(audio.duration) || !audio.duration) return;
          const at = Math.floor((audio.currentTime / audio.duration) * chunk.text.length);
          reportProgress(t, chunk.start + Math.min(chunk.text.length - 1, at));
        }, PROGRESS_INTERVAL);
        audio.addEventListener("ended", () => {
          if (token !== speechToken || handedOver) return;
          window.clearInterval(progressTimer);
          play(i + 1);
        }, { once: true });
        audio.addEventListener("error", () => handOver(i, "detailFailed"), { once: true });
        audio.play().catch(() => handOver(i, "detailBlocked"));
      },
      (error) => {
        window.clearTimeout(timer);
        handOver(i, error.message);
      },
    );
  };
  const start = () => {
    if (token !== speechToken) return;
    pending = chunks.map((chunk) => serverVoice(chunk.text.trim(), lang));
    pending.forEach((p) => p.catch(() => {})); // each failure is handled when its turn comes
    play(0);
  };
  const cached = chunks.every((chunk) => audioCache.has(lang + "|" + chunk.text.trim()));
  if (cached) {
    start();
  } else {
    // rapid arrow presses fetch only where the student stops
    window.clearTimeout(serverTimer);
    serverTimer = window.setTimeout(start, target === "feedback" ? 0 : SERVER_VOICE_DELAY);
  }
}

// ---- Checker results ---------------------------------------------------------

/** Read a checker result: Sarvam first, then the browser's voice. */
export function speakResult(text, lang = "en-IN", onProvider) {
  if (!text) return;
  cancelSpeech();
  const token = speechToken;
  const key = lang + "|" + text;
  if (audioCache.has(key)) playResult(audioCache.get(key), text, lang, token, onProvider);
  else if (resultVoiceUnavailable) speakResultInBrowser(text, lang, token, onProvider);
  else fetchResultVoice(text, lang, token, key, onProvider);
}

async function fetchResultVoice(text, lang, token, key, onProvider) {
  const request = new AbortController();
  pendingAudio = request;
  const timer = window.setTimeout(() => request.abort(), RESULT_VOICE_TIMEOUT);
  try {
    const response = await fetch("/api/check-speech", {
      method: "POST",
      signal: request.signal,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text, lang }),
    });
    if (!response.ok) {
      if (response.status === 404 || response.status === 503) resultVoiceUnavailable = true;
      throw new Error(`Server voice: HTTP ${response.status}`);
    }
    const blob = await response.blob();
    cacheAudio(key, blob);
    playResult(blob, text, lang, token, onProvider);
  } catch {
    // A cancel bumps speechToken (say nothing); a timeout does not (fall back).
    if (token === speechToken) speakResultInBrowser(text, lang, token, onProvider);
  } finally {
    window.clearTimeout(timer);
    if (pendingAudio === request) pendingAudio = null;
  }
}

function playResult(blob, text, lang, token, onProvider) {
  playBlob(blob, token,
    () => note({ target: "result", key: "voiceSarvam", values: { lang } }),
    () => speakResultInBrowser(text, lang, token, onProvider), onProvider);
}

function speakResultInBrowser(text, lang, token, onProvider) {
  const noVoice = (detail) => note({ target: "result", error: true, key: "voiceNoneResult", values: { lang, detail } });
  if (!speechAvailable()) {
    noVoice("detailNoBrowserVoice");
    return;
  }
  voicesReady().then((voices) => {
    if (token !== speechToken) return;
    const voice = ExplorerPage().pickVoice(voices, lang);
    // English can use the default voice; Hindi or Kannada text must never go
    // to an English voice, which would read only its digits.
    if (!voice && lang !== "en-IN") {
      noVoice("detailNoLangVoice");
      return;
    }
    readingNote("result", voice);
    speakInBrowser(text, lang, voice, onProvider);
  });
}

// ---- Screen-reader live regions ----------------------------------------------

/** Clear, then write, so the same text twice is still announced. */
export function writeLive(region, text, lang) {
  if (!region || !text) return;
  if (lang) region.lang = lang;
  region.textContent = "";
  const spokenLang = region.lang;
  window.setTimeout(() => {
    if (region.lang === spokenLang) region.textContent = text;
  }, 40);
}
