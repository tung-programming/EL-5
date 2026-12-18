// The ? key's help: every key the app handles, grouped by where it works.
// The original list is a pre-recorded MP3 (assets/audio/help_*.mp3).
// The cached speech channel adds feedbackHelp() in the page's language.
// recordedHelp() is the exact text that was recorded, before
// the feedback keys. tests/js/key_help.test.js fails if it changes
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

const FEEDBACK = ["helpFeedback", [
  ["U", "feedbackGood"],
  ["D", "feedbackBad"],
  ["Esc", "keyCancelFeedback"],
]];

export function helpGroups(shortcuts = true) {
  if (!shortcuts) return [EVERYWHERE, CHECKER, EXPLORER];
  return [[EVERYWHERE[0], [...EVERYWHERE[1], ["A", "keyA"]]], CHECKER, EXPLORER, FEEDBACK];
}

export function recordedHelp(lang) {
  const end = lang === "hi-IN" ? "।" : ".";
  const parts = [ui(lang, "helpIntro")];
  for (const [title, keys] of helpGroups(false)) {
    parts.push(ui(lang, title) + end);
    for (const [key, id] of keys) {
      const name = SPOKEN[key] ? ui(lang, SPOKEN[key]) : key;
      parts.push(`${name}: ${ui(lang, id)}${end}`);
    }
  }
  return parts.join(" ");
}

export function feedbackHelp(lang, shortcuts = true) {
  const t = (key) => ui(lang, key);
  if (!shortcuts) return t("feedbackTitle") + ". " + t("feedbackTab");
  return [
    t("spokenA") + ". " + t("keyA"),
    t("helpFeedback"),
    ...FEEDBACK[1].map(([key, label]) => t(key === "Esc" ? "spokenEscape" : "spoken" + key) + ". " + t(label)),
    "",
  ].join(lang === "hi-IN" ? "। " : ". ").trim();
}

export function helpSpeech(lang, shortcuts = true) {
  return recordedHelp(lang) + " " + feedbackHelp(lang, shortcuts);
}
