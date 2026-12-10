// Step-checker page messages in English, Hindi and Kannada (static/checker_language.js).
const test = require("node:test");
const assert = require("node:assert/strict");
const CL = require("../../static/checker_language.js");

const IDS = ["NAME", "STATUS_valid", "STATUS_invalid", "STATUS_unknown", "NOW_TYPE", "SOLVED",
  "TRY_AGAIN", "CHANGE_STEP", "NEW_PROBLEM", "TYPE_NEXT", "TYPE_PREVIOUS", "CHECKING",
  "CHECK_FAILED_STATUS", "CHECK_FAILED", "DRAFT"];
const SCRIPT = { "hi-IN": /[ऀ-ॿ]/, "kn-IN": /[ಀ-೿]/ };
const placeholders = (text) => (text.match(/\{\w+\}/g) || []).sort();

test("Hindi and Kannada have every page message, in their own script", () => {
  for (const lang of ["hi-IN", "kn-IN"]) {
    for (const id of IDS) {
      const text = CL.packs[lang][id];
      assert.ok(text, lang + " " + id);
      assert.match(text, SCRIPT[lang], lang + " " + id);
      assert.doesNotMatch(text.replace(/\{\w+\}/g, ""), /[A-Za-z]/, lang + " " + id + " has English");
    }
  }
});

test("Every translation has the English placeholders", () => {
  for (const lang of ["hi-IN", "kn-IN"]) {
    for (const id of IDS) {
      assert.deepEqual(placeholders(CL.packs[lang][id]), placeholders(CL.packs["en-IN"][id]), lang + " " + id);
    }
  }
});

test("English keeps today's wording and shows no draft note", () => {
  assert.equal(CL.message("en-IN", "TRY_AGAIN"), "Try this step again.");
  assert.equal(CL.message("en-IN", "NOW_TYPE", { eq: "x = 4" }), "Now type the step after x = 4.");
  assert.equal(CL.message("en-IN", "STATUS_invalid"), "INVALID");
  assert.equal(CL.message("en-IN", "DRAFT"), "");
});

test("Values are filled in, and an unknown language is English", () => {
  assert.equal(CL.message("hi-IN", "NOW_TYPE", { eq: "x = 4" }), "अब x = 4 के बाद का चरण लिखें।");
  assert.equal(CL.message("fr-FR", "TRY_AGAIN"), "Try this step again.");
  assert.equal(CL.message("kn-IN", "NO_SUCH_ID"), "");
});

test("A server message counts as Hindi or Kannada only when it is written in that script", () => {
  assert.equal(CL.languageOf("पिछला समीकरण खाली नहीं हो सकता।", "hi-IN"), "hi-IN");
  assert.equal(CL.languageOf("Failed to fetch", "hi-IN"), "en-IN");
  assert.equal(CL.languageOf("ಹಿಂದಿನ ಸಮೀಕರಣ ಖಾಲಿ ಇರಬಾರದು.", "kn-IN"), "kn-IN");
  assert.equal(CL.languageOf("पिछला", "kn-IN"), "en-IN");
  assert.equal(CL.languageOf("anything", "en-IN"), "en-IN");
});
