// Explorer messages in English, Hindi and Kannada (static/explorer_language.js)
// and the message ids the keyboard module attaches to them.
// Owner: Member 4. See docs/explorer_audit.md (B9, C3).
const test = require("node:test");
const assert = require("node:assert/strict");
const EL = require("../../static/explorer_language.js");
const EK = require("../../static/explorer_keys.js");
const trees = require("./explorer_trees.json");

const FIXED_IDS = ["HELP", "NO_PARENT", "FIRST", "LAST", "ONLY", "AT_ROOT", "LEFT", "LEAF",
  "MISSING_DETAILED", "MISSING_CONTEXT"];
const SCRIPT = { "hi-IN": /[ऀ-ॿ]/, "kn-IN": /[ಀ-೿]/ };
const key = (k, extra) => Object.assign({ key: k }, extra || {});

test("Hindi and Kannada have every fixed message, in their own script", () => {
  for (const lang of ["hi-IN", "kn-IN"]) {
    for (const id of FIXED_IDS.concat(["OPEN", "GUIDE", "NAME"])) {
      const text = EL.message(lang, id, { name: "X" });
      assert.ok(text, lang + " " + id);
      assert.match(text, SCRIPT[lang], lang + " " + id);
      assert.doesNotMatch(text, /\{\w+\}|undefined/, lang + " " + id);
    }
  }
});

test("Every fixed message of the keyboard module carries an id", () => {
  const tree = structuredClone(trees["3x+5=14"]);
  tree.children[0].children[1].spoken_context = ""; // force a missing-context message
  const c = EK.createController(tree);
  const seen = {};
  const press = (k) => { const r = c.handleKey(key(k)); if (r.announceKey) seen[r.announceKey.id] = r; return r; };
  press("ArrowUp"); press("Home"); press("?");
  press("ArrowDown"); press("ArrowLeft"); // Left side: the first part
  press("ArrowRight"); press("ArrowRight"); // Right side: the last part
  press("ArrowDown"); // the right side 14 has nothing inside it
  press("ArrowLeft"); press("ArrowDown"); press("ArrowRight"); press("c"); // 5: no context
  press("Escape");
  for (const id of ["NO_PARENT", "AT_ROOT", "HELP", "FIRST", "LAST", "LEAF", "MISSING_CONTEXT", "LEFT"]) {
    assert.ok(seen[id], id);
  }
  assert.equal(seen.LEAF.announceKey.name, "Right side");
  // The node's own text has no id: it is already in the explorer language.
  const own = EK.createController(structuredClone(trees["3x+5=14"])).handleKey(key("i"));
  assert.equal(own.announceKey, null);
});

test("Fixed messages are translated by id, not by their English wording", () => {
  assert.equal(EL.announce("hi-IN", "anything", { id: "FIRST" }), EL.message("hi-IN", "FIRST"));
  assert.equal(EL.announce("kn-IN", "Right side has nothing inside it.", { id: "LEAF", name: "ಬಲಭಾಗ 14" }),
    "ಬಲಭಾಗ 14 ಒಳಗೆ ಬೇರೆ ಯಾವುದೇ ಭಾಗ ಇಲ್ಲ.");
  // the node's own text passes through unchanged
  assert.equal(EL.announce("hi-IN", "गुणांक 3", null), "गुणांक 3");
  // English keeps the module's wording and adds the language keys to the help
  assert.equal(EL.announce("en-IN", "This is the first part at this level.", { id: "FIRST" }),
    "This is the first part at this level.");
  assert.ok(EL.announce("en-IN", EK.HELP_TEXT, { id: "HELP" }).endsWith("E: English. H: Hindi. K: Kannada."));
  // an unknown id falls back to the English text instead of going silent
  assert.equal(EL.announce("hi-IN", "Some new message.", { id: "NOT_TRANSLATED_YET" }), "Some new message.");
});

test("E, H and K map to the three languages; other keys do not", () => {
  assert.equal(EL.languageForKey("e"), "en-IN");
  assert.equal(EL.languageForKey("H"), "hi-IN");
  assert.equal(EL.languageForKey("k"), "kn-IN");
  for (const k of ["x", "i", "c", "r", "Enter", "", null]) assert.equal(EL.languageForKey(k), null);
});

test("The help in every language names the language keys", () => {
  for (const lang of ["hi-IN", "kn-IN"]) {
    const help = EL.announce(lang, EK.HELP_TEXT, { id: "HELP" });
    for (const k of ["E", "H", "K", "I", "C", "R", "Escape"]) assert.ok(help.includes(k), lang + " " + k);
  }
  assert.deepEqual(EL.EXTRA_HELP.map((p) => p[0]), ["E", "H", "K"]);
});

test("The Hindi and Kannada opening reads the whole equation, then how to start", () => {
  const tree = structuredClone(trees["3x+5=14"]);
  tree.spoken_detailed = "पूरा समीकरण।";
  const opening = EL.opening(tree, "hi-IN");
  assert.ok(opening.startsWith(EL.message("hi-IN", "OPEN")));
  assert.ok(opening.includes("पूरा समीकरण।"));
  assert.ok(opening.endsWith(EL.message("hi-IN", "GUIDE")));
  const english = EL.opening(structuredClone(trees["2(x+3)=12"]), "en-IN");
  assert.ok(english.startsWith("You are at the whole equation. Start inside the brackets."));
  assert.ok(english.includes("question mark"));
});

test("The visible key list of a view includes the page's language keys", () => {
  const { makeDoc } = require("./fake_dom.js");
  const { doc, container } = makeDoc();
  const view = EK.createView(container, structuredClone(trees["3x+5=14"]), {
    document: doc, onExit() {}, schedule: (fn) => fn(), extraHelpItems: EL.EXTRA_HELP,
  });
  const items = view.helpPanel.children[0].children.map((li) => li.textContent);
  assert.equal(items.length, EK.HELP_ITEMS.length + 3);
  assert.equal(items[items.length - 1], "K: switch the explorer to Kannada.");
});

test("A view passes the message id to the page's localizer", () => {
  const { makeDoc } = require("./fake_dom.js");
  const { doc, container } = makeDoc();
  const calls = [];
  const view = EK.createView(container, structuredClone(trees["3x+5=14"]), {
    document: doc, onExit() {}, schedule: (fn) => fn(),
    localizeAnnouncement: (text, k) => { calls.push(k && k.id); return EL.announce("kn-IN", text, k); },
  });
  view.open();
  container.dispatch("keydown", { key: "ArrowUp" });
  assert.deepEqual(calls, [null, "NO_PARENT"]);
  assert.equal(view.liveRegion.textContent, EL.message("kn-IN", "NO_PARENT"));
});
