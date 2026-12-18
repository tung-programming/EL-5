// Tests for frontend/src/lib/keyHelp.js: the list the ? key shows and reads.
// Run: node --test tests/js/*.test.js (Node 22+).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { helpGroups, helpSpeech, recordedHelp, feedbackHelp } = require("../../frontend/src/lib/keyHelp.js");
const { LANGUAGES } = require("../../frontend/src/lib/languageRing.js");
const { createHash } = require("node:crypto");
const { statSync } = require("node:fs");
const { join } = require("node:path");

// recordedHelp() is played from pre-recorded MP3s, so its text is frozen. These
// are SHA-1 prefixes of the exact texts recorded on 2026-12-10. If one fails,
// the wording changed: re-record that language's help_*.mp3
// (docs/welcome_announcement.md), then update its hash here.
const RECORDED = {
  "en-IN": ["145570bfc5be", "help_en.mp3"],
  "kn-IN": ["b67236d49009", "help_kn.mp3"],
  "hi-IN": ["a108e7ce7911", "help_hi.mp3"],
};
const AUDIO = join(__dirname, "../../frontend/src/assets/audio");

const DEVANAGARI = /[ऀ-ॿ]/;
const KANNADA = /[ಀ-೿]/;

test("lists every key the app handles", () => {
  const keys = helpGroups().flatMap(([, list]) => list.map(([key]) => key));
  for (const key of ["Q", "E", "L", "?", "Tab", "Shift+Tab", "Return", "Down", "Up", "Space", "I", "C", "R", "Home", "Escape"]) {
    assert.ok(keys.includes(key), `missing ${key}`);
  }
});

test("keeps one fixed order (one recording per language)", () => {
  assert.deepEqual(helpGroups().map(([title]) => title), ["helpEverywhere", "helpChecker", "helpExplorer", "helpFeedback"]);
  assert.deepEqual(helpGroups()[3][1].map(([key]) => key), ["U", "D", "Esc"]);
  assert.ok(helpGroups()[0][1].some(([key]) => key === "A"));
});

for (const { code } of LANGUAGES) {
  test(`${code}: the text is still the one recorded in ${RECORDED[code][1]}`, () => {
    const hash = createHash("sha1").update(recordedHelp(code)).digest("hex").slice(0, 12);
    assert.equal(hash, RECORDED[code][0], "help text changed: re-record " + RECORDED[code][1]);
    assert.ok(statSync(join(AUDIO, RECORDED[code][1])).size > 10000, "recording missing");
  });

  test(`${code}: whole text, no missing words, fits the server voice`, () => {
    const text = helpSpeech(code);
    // The server voice (engine/explorer_speech.py) takes at most 1000 characters.
    assert.ok(recordedHelp(code).length <= 1000 && feedbackHelp(code).length <= 1000);
    assert.equal(text, recordedHelp(code) + " " + feedbackHelp(code));
    assert.match(feedbackHelp(code), /Good explanation|अच्छी व्याख्या|ಉತ್ತಮ ವಿವರಣೆ/);
    // A catalog key left unfilled would show up as a camelCase word.
    assert.doesNotMatch(text, /\b(help|key|spoken)[A-Z]\w*/);
    assert.doesNotMatch(text, /\?/, "? is said in words");
    if (code === "hi-IN") assert.match(text, DEVANAGARI);
    if (code === "kn-IN") assert.match(text, KANNADA);
  });
}
