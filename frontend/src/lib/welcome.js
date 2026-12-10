// The welcome a student hears on entering Algebra Studio, in the page's
// language: every new tab opens in English, so welcome_en.mp3. The Hindi and
// Kannada welcomes play when the student first switches to them with L, before
// typing anything (App.jsx, nextLanguage). Any key pressed while it plays
// stops the welcome (the key then does its usual job). Pre-recorded MP3s
// (assets/audio, Sarvam Bulbul v3, speaker "shubh", the app's own voice;
// scripts in docs/welcome_announcement.md), so starting the app or hearing
// the welcome makes no server or Sarvam call.
//
// Once per browser session. Browsers block sound before the first click or
// key press, so if the first try is blocked the welcome waits for the
// student's first key or click, unless that key was one of the app's own
// (L, Q, E, ?, explorer keys) or Escape: the student is already busy.
// It plays on key *up*, after Tab has moved focus, because focusing a box
// silences speech.
import { WELCOME_AUDIO } from "./recordings.js";
import { cancelSpeech, playRecordings, writeLive } from "./speech.js";
import { ui } from "./uiText.js";

const HEARD = "welcome-heard";
let started = false; // module-wide: React StrictMode and re-renders run effects again

function heard() {
  try {
    return sessionStorage.getItem(HEARD) === "yes";
  } catch {
    return false;
  }
}

function markHeard() {
  try {
    sessionStorage.setItem(HEARD, "yes");
  } catch {
    // private mode: the welcome may play again on reload
  }
}

/** Start the welcome once. `current()` gives {lang, mode, liveRegion} at the
 *  moment it plays. */
export function startWelcome(current) {
  if (started || heard()) return;
  started = true;

  async function play() {
    const { lang, mode, liveRegion } = current();
    if (mode !== "speech") {
      // Read aloud is off: the screen reader speaks, never a second voice.
      // One live message in the page's language (a reader voices one
      // language per message).
      writeLive(liveRegion, ui(lang, "welcome"), lang);
      markHeard();
      return true;
    }
    const sequence = playRecordings([WELCOME_AUDIO[lang] || WELCOME_AUDIO["en-IN"]]);
    const ok = await sequence.started;
    if (ok) {
      markHeard();
      stopOnAnyKey(sequence);
    }
    return ok;
  }

  play().then((ok) => {
    if (!ok) waitForGesture(play);
  });
}

// Capture phase on window: runs before the app's own key handlers, so the
// welcome is silenced first and L, ?, a checked step … then speak as usual.
// Does nothing once the welcome has ended or been cut off another way.
function stopOnAnyKey(sequence) {
  function onKey() {
    window.removeEventListener("keydown", onKey, true);
    if (sequence.active()) cancelSpeech();
  }
  window.addEventListener("keydown", onKey, true);
}

function waitForGesture(play) {
  let appKey = false;
  const stop = () => {
    window.removeEventListener("keydown", onKeyDown);
    window.removeEventListener("keyup", onKeyUp);
    window.removeEventListener("pointerup", onPointerUp);
  };
  // On window, so it runs after the app's own key handlers have marked the key.
  function onKeyDown(event) {
    appKey = event.defaultPrevented || event.key === "Escape";
  }
  function onKeyUp() {
    stop();
    if (!appKey) play();
  }
  function onPointerUp() {
    stop();
    play();
  }
  window.addEventListener("keydown", onKeyDown);
  window.addEventListener("keyup", onKeyUp);
  window.addEventListener("pointerup", onPointerUp);
}
