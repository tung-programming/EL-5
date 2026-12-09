// Voice choice and the X shortcut (static/explorer_page.js).
// Owner: Member 4. See docs/explorer_audit.md (A1, A2, A3, A4, A6, D1).
const test = require("node:test");
const assert = require("node:assert/strict");
const EP = require("../../static/explorer_page.js");
const { El, makeDoc } = require("./fake_dom.js");

const MAC = [
  { name: "Samantha", lang: "en-US", localService: true },
  { name: "Rishi", lang: "en-IN", localService: true },
  { name: "Google हिन्दी", lang: "hi-IN", localService: false },
  { name: "Lekha", lang: "hi-IN", localService: true },
  { name: "Soumya", lang: "kn-IN", localService: true },
];

test("A6: English picks the en-IN voice, not the first English voice", () => {
  assert.equal(EP.pickVoice(MAC, "en-IN").name, "Rishi");
});

test("A2: a voice on this computer beats a network voice", () => {
  assert.equal(EP.pickVoice(MAC, "hi-IN").name, "Lekha");
  assert.equal(EP.pickVoice(MAC, "kn-IN").name, "Soumya");
});

test("Same language, other region, is used when there is no exact match", () => {
  assert.equal(EP.pickVoice([{ name: "US", lang: "en-US" }], "en-IN").name, "US");
  assert.equal(EP.pickVoice([{ name: "Lekha", lang: "hi_IN" }], "hi-IN").name, "Lekha"); // Android style
});

test("No voice for the language gives null, so the page can use the server voice", () => {
  assert.equal(EP.pickVoice(MAC.filter((v) => v.lang !== "kn-IN"), "kn-IN"), null);
  assert.equal(EP.pickVoice([], "hi-IN"), null);
  assert.equal(EP.pickVoice(undefined, "hi-IN"), null);
});

test("A1: waits for voices that load after the page, instead of giving up", async () => {
  let voices = [];
  const listeners = [];
  const synth = {
    getVoices: () => voices,
    addEventListener: (type, fn) => listeners.push(fn),
    removeEventListener: () => {},
  };
  const pending = EP.waitForVoices(synth, 5000);
  voices = MAC;
  listeners.forEach((fn) => fn());
  assert.equal((await pending).length, MAC.length);
});

test("A1: resolves after the time limit when no voices ever arrive", async () => {
  const synth = { getVoices: () => [], addEventListener() {}, removeEventListener() {} };
  assert.deepEqual(await EP.waitForVoices(synth, 10), []);
  assert.deepEqual(await EP.waitForVoices(null, 10), []);
});

test("Voices already loaded resolve at once", async () => {
  assert.equal((await EP.waitForVoices({ getVoices: () => MAC }, 5000)).length, MAC.length);
});

// ---- X opens the explorer ----------------------------------------------------

function page() {
  const { doc, page: body } = makeDoc();
  const make = (tag, attrs) => {
    const el = body.appendChild(new El(tag, doc));
    Object.assign(el.attrs, attrs || {});
    el.closest = (selector) => (selector.split(",").some((s) => s.trim() === tag) ? el : null);
    return el;
  };
  const explorer = make("div");
  const item = explorer.appendChild(new El("li", doc));
  item.closest = () => null;
  return {
    explorer, item,
    button: make("button"),
    input: make("input"),
    menu: make("select"),
    otherMenu: make("select"),
  };
}

const x = (target, extra) => Object.assign({ key: "x", target }, extra || {});

test("X opens the explorer from a button or the page", () => {
  const p = page();
  const options = { enabled: true, explorer: p.explorer, allow: [p.menu] };
  assert.equal(EP.isExploreShortcut(x(p.button), options), true);
  assert.equal(EP.isExploreShortcut(x(null), options), true);
  assert.equal(EP.isExploreShortcut(x(p.button, { key: "X" }), options), true);
});

test("A3: X works on the explorer language menu", () => {
  const p = page();
  const options = { enabled: true, explorer: p.explorer, allow: [p.menu] };
  assert.equal(EP.isExploreShortcut(x(p.menu), options), true);
  assert.equal(EP.isExploreShortcut(x(p.otherMenu), options), false);
});

test("A4: X inside the explorer is ignored, so the student keeps their place", () => {
  const p = page();
  assert.equal(EP.isExploreShortcut(x(p.item), { enabled: true, explorer: p.explorer }), false);
});

test("X while typing, held, with a modifier or switched off does nothing", () => {
  const p = page();
  const on = { enabled: true, explorer: p.explorer, allow: [p.menu] };
  assert.equal(EP.isExploreShortcut(x(p.input), on), false);
  assert.equal(EP.isExploreShortcut(x(p.button, { repeat: true }), on), false);
  assert.equal(EP.isExploreShortcut(x(p.button, { ctrlKey: true }), on), false);
  assert.equal(EP.isExploreShortcut(x(p.button, { metaKey: true }), on), false);
  assert.equal(EP.isExploreShortcut(x(p.button, { altKey: true }), on), false);
  assert.equal(EP.isExploreShortcut(x(p.button, { isComposing: true }), on), false);
  assert.equal(EP.isExploreShortcut(x(p.button, { defaultPrevented: true }), on), false);
  assert.equal(EP.isExploreShortcut(x(p.button, { key: "y" }), on), false);
  // WCAG 2.1.4: the student can turn the single-letter shortcut off
  assert.equal(EP.isExploreShortcut(x(p.button), Object.assign({}, on, { enabled: false })), false);
});

// ---- Hindi or Kannada text never goes to an English voice (Hindi audit H3) ----

test("Hindi or Kannada script is spoken in that language, whatever was asked", () => {
  // After the explorer closed, "More detail" used to send Hindi text with en-IN,
  // and the English voice said only "comma 2 3 comma I".
  assert.equal(EP.speechLanguage("समीकरण का बायाँ पक्ष, 2 गुणा", "en-IN"), "hi-IN");
  assert.equal(EP.speechLanguage("ಸಮೀಕರಣ, 2", "en-IN"), "kn-IN");
  assert.equal(EP.speechLanguage("ಸಮೀಕರಣ", "hi-IN"), "kn-IN");
  assert.equal(EP.speechLanguage("समीकरण", "hi-IN"), "hi-IN");
  assert.equal(EP.speechLanguage("समीकरण", "hi_IN"), "hi_IN");
});

test("English text keeps the language it was given", () => {
  assert.equal(EP.speechLanguage("The step is valid.", "en-IN"), "en-IN");
  assert.equal(EP.speechLanguage("Could not switch the explorer language.", "hi-IN"), "hi-IN");
  assert.equal(EP.speechLanguage("3x + 5 = 14", undefined), "en-IN");
  assert.equal(EP.speechLanguage("", "kn-IN"), "kn-IN");
});
