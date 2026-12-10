// Tests for frontend/src/lib/languageRing.js: the singly circular list that
// the L key walks. Run: node --test tests/js/*.test.js (Node 22+).
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const { createRing, LANGUAGES } = require("../../frontend/src/lib/languageRing.js");

const codes = (ring, n) => Array.from({ length: n }, () => ring.next().code);

test("starts on English and walks English → Hindi → Kannada → English", () => {
  const ring = createRing();
  assert.equal(ring.current.code, "en-IN");
  assert.deepEqual(codes(ring, 4), ["hi-IN", "kn-IN", "en-IN", "hi-IN"]);
});

test("the last language wraps to the first: there is no end", () => {
  const ring = createRing();
  ring.moveTo("kn-IN");
  assert.equal(ring.next().code, "en-IN");
  assert.equal(codes(ring, 300).length, 300);
});

test("each language carries its own-script name to speak", () => {
  assert.deepEqual(LANGUAGES.map((l) => l.name), ["English", "हिन्दी", "ಕನ್ನಡ"]);
});

test("moveTo restores a saved language, and ignores an unknown one", () => {
  const ring = createRing();
  assert.equal(ring.moveTo("hi-IN"), true);
  assert.equal(ring.current.code, "hi-IN");
  assert.equal(ring.moveTo("ta-IN"), false);
  assert.equal(ring.current.code, "hi-IN");
  assert.equal(ring.next().code, "kn-IN");
});

test("toArray lists every language once from the current one", () => {
  const ring = createRing();
  ring.moveTo("kn-IN");
  assert.deepEqual(ring.toArray().map((l) => l.code), ["kn-IN", "en-IN", "hi-IN"]);
});

test("a one-language ring points to itself; an empty ring is refused", () => {
  const ring = createRing([{ code: "en-IN", name: "English" }]);
  assert.equal(ring.next().code, "en-IN");
  assert.throws(() => createRing([]));
});
