// One audio channel for the whole app, ported from static/app.js.
//
// Explorer text: a voice on this computer first, in every language; the
// server's Sarvam voice only for Hindi or Kannada when the computer has none
// (docs/explorer_audit.md A1, A2). Checker results: the Sarvam voice first
// (/api/check-speech), the browser's voice after a failure or 4 s.
// Every new announcement or cancel bumps one token, so a late answer from an
// older request never talks over a newer one.
import { ExplorerPage } from "./legacy.js";

const SERVER_VOICE_DELAY = 250; // ms; rapid arrow presses fetch only where the student stops
const RESULT_VOICE_TIMEOUT = 4000; // ms
const AUDIO_CACHE_SIZE = 64;

let speechToken = 0;
let voicesPromise = null;
let serverVoiceUnavailable = false; // after a 404 or 503, for this visit
let resultVoiceUnavailable = false;
let serverTimer = 0;
let pendingAudio = null;
let serverAudio = null;
let audioUrl = "";
const audioCache = new Map(); // "lang|text" -> Blob, oldest first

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

export function cancelSpeech() {
  speechToken++;
  window.clearTimeout(serverTimer);
  if (pendingAudio) pendingAudio.abort();
  if (serverAudio) serverAudio.pause();
  if (audioUrl) URL.revokeObjectURL(audioUrl);
  pendingAudio = serverAudio = null;
  audioUrl = "";
  if (speechAvailable()) window.speechSynthesis.cancel();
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

function speakInBrowser(text, lang, voice) {
  const utterance = new window.SpeechSynthesisUtterance(text);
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

function playBlob(blob, token, onPlay, onBlocked) {
  if (token !== speechToken) return;
  if (audioUrl) URL.revokeObjectURL(audioUrl);
  audioUrl = URL.createObjectURL(blob);
  serverAudio = new Audio(audioUrl);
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
export function playRecordings(urls) {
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

/** Speak `text` in `lang`. A local voice first; Sarvam for hi/kn without one. */
export function speak(text, lang = "en-IN", target = "explorer") {
  if (!text) return;
  cancelSpeech();
  // Hindi or Kannada script never goes to an English voice (audit H3).
  lang = ExplorerPage().speechLanguage(text, lang);
  const token = speechToken;
  voicesReady().then((voices) => {
    if (token !== speechToken) return;
    const voice = ExplorerPage().pickVoice(voices, lang);
    if (voice || (lang === "en-IN" && speechAvailable())) {
      readingNote(target, voice);
      speakInBrowser(text, lang, voice);
    } else if (lang !== "en-IN" && !serverVoiceUnavailable) {
      scheduleServerVoice(text, lang, token, target);
    } else {
      voiceUnavailable(target, lang, lang === "en-IN" ? "" : "detailServerToo");
    }
  });
}

function scheduleServerVoice(text, lang, token, target) {
  const key = lang + "|" + text;
  const play = (blob) => playBlob(blob, token,
    () => note({ target, key: "voiceSarvam", values: { lang } }),
    () => voiceUnavailable(target, lang, "detailBlocked"));
  if (audioCache.has(key)) {
    play(audioCache.get(key));
    return;
  }
  window.clearTimeout(serverTimer);
  serverTimer = window.setTimeout(async () => {
    if (token !== speechToken) return;
    const request = new AbortController();
    pendingAudio = request;
    try {
      const response = await fetch("/api/explorer-speech", {
        method: "POST",
        signal: request.signal,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, lang }),
      });
      if (!response.ok) {
        if (response.status === 404 || response.status === 503) serverVoiceUnavailable = true;
        const details = { 404: "detailServerMissing", 429: "detailLimit", 503: "detailNoKey" };
        throw new Error(details[response.status] || "detailFailed");
      }
      const blob = await response.blob();
      cacheAudio(key, blob);
      if (token === speechToken) play(blob);
    } catch (error) {
      if (!request.signal.aborted && token === speechToken) {
        voiceUnavailable(target, lang, error.message.startsWith("detail") ? error.message : "detailFailed");
      }
    } finally {
      if (pendingAudio === request) pendingAudio = null;
    }
  }, SERVER_VOICE_DELAY);
}

// ---- Checker results ---------------------------------------------------------

/** Read a checker result: Sarvam first, then the browser's voice. */
export function speakResult(text, lang = "en-IN") {
  if (!text) return;
  cancelSpeech();
  const token = speechToken;
  const key = lang + "|" + text;
  if (audioCache.has(key)) playResult(audioCache.get(key), text, lang, token);
  else if (resultVoiceUnavailable) speakResultInBrowser(text, lang, token);
  else fetchResultVoice(text, lang, token, key);
}

async function fetchResultVoice(text, lang, token, key) {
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
    playResult(blob, text, lang, token);
  } catch {
    // A cancel bumps speechToken (say nothing); a timeout does not (fall back).
    if (token === speechToken) speakResultInBrowser(text, lang, token);
  } finally {
    window.clearTimeout(timer);
    if (pendingAudio === request) pendingAudio = null;
  }
}

function playResult(blob, text, lang, token) {
  playBlob(blob, token,
    () => note({ target: "result", key: "voiceSarvam", values: { lang } }),
    () => speakResultInBrowser(text, lang, token));
}

function speakResultInBrowser(text, lang, token) {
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
    speakInBrowser(text, lang, voice);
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
