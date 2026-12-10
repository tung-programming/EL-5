// The ? key's help: every key the app handles, grouped by where it works.
// The same list is shown on screen (components/KeyHelp.jsx) and played as a
// pre-recorded MP3 (assets/audio/help_*.mp3, no Sarvam call), in the page's
// language. helpSpeech() is the exact text that was recorded: it is still
// what screen readers get, and tests/js/key_help.test.js fails if it changes
// without the recordings being redone (docs/welcome_announcement.md).
// Descriptions live in lib/uiText.js.
//
// Inside the explorer tree, ? keeps its own shorter list
// (static/explorer_keys.js): the tree handles the key first.
import { ui } from "./uiText.js";

const EVERYWHERE = ["helpEverywhere", [
  ["Q", "keyQ"],
  ["E", "keyE"],
  ["L", "keyL"],
  ["?", "keyQuestion"],
  ["Tab", "keyTab"],
  ["Shift+Tab", "keyShiftTab"],
]];
const CHECKER = ["helpChecker", [
  ["Return", "keyReturnCheck"],
]];
const EXPLORER = ["helpExplorer", [
  ["Return", "keyReturnExplore"],
  ["Down", "keyDown"],
  ["Up", "keyUp"],
  ["Space", "keySpace"],
  ["I", "keyI"],
  ["C", "keyC"],
  ["R", "keyR"],
  ["Home", "keyHome"],
  ["Escape", "keyEscape"],
]];

// Key names a voice would misread, said in words instead.
const SPOKEN = {
  "?": "spokenQuestion",
  Up: "spokenUp",
  Down: "spokenDown",
  Space: "spokenSpace",
  "Shift+Tab": "spokenShiftTab",
};

/** [titleKey, [[key, descriptionKey], …]] groups: keys that work everywhere,
 *  then the step checker's, then the explorer's. A fixed order, so one
 *  recording per language matches it. */
export function helpGroups() {
  return [EVERYWHERE, CHECKER, EXPLORER];
}

/** The whole list as one text to read aloud in `lang`. */
export function helpSpeech(lang) {
  const end = lang === "hi-IN" ? "।" : ".";
  const parts = [ui(lang, "helpIntro")];
  for (const [title, keys] of helpGroups()) {
    parts.push(ui(lang, title) + end);
    for (const [key, id] of keys) {
      const name = SPOKEN[key] ? ui(lang, SPOKEN[key]) : key;
      parts.push(`${name}: ${ui(lang, id)}${end}`);
    }
  }
  return parts.join(" ");
}
