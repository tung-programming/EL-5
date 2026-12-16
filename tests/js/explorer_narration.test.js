// Dynamic highlighting and the guided reading: static/explorer_narration.js,
// and the parts of static/explorer_keys.js and explorer_language.js it uses.
// Owner: Member 4. Run: node --test tests/js/
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const N = require("../../static/explorer_narration.js");
const EL = require("../../static/explorer_language.js");
const EK = require("../../static/explorer_keys.js");
const TREES = require("./explorer_trees.json");
const { makeDoc } = require("./fake_dom.js");

const tree = (name) => structuredClone(TREES[name]);
// 2(x+3)=12:  n0 Equation; n0.0 Left side (Mul) -> n0.0.0 multiplier 2,
// n0.0.1 Group -> n0.0.1.0 Add -> n0.0.1.0.0 x, n0.0.1.0.1 3; n0.1 Right side 12
const T = tree("2(x+3)=12");
const INDEX = N.indexTree(T);
const node = (id) => INDEX.get(id);

/** [[spoken text, target], ...] of a segment list, as the voice moves through it. */
function lit(segments) {
  const text = N.joined(segments);
  return N.timeline(segments).map((r) => [text.slice(r.start, r.end), r.target]);
}

// ---- the phrase-level rule ------------------------------------------------

test("a group inside a bigger phrase lights as one block", () => {
  assert.equal(N.displayTarget(["n0.0", "n0.0.1", "n0.0.1.0", "n0.0.1.0.0"], "n0", INDEX), "n0.0.1");
  assert.equal(N.displayTarget(["n0.0", "n0.0.1", "n0.0.1.0", "op:n0.0.1.0"], "n0", INDEX), "n0.0.1");
});

test("on the group itself, its inner parts light one by one", () => {
  assert.equal(N.displayTarget(["n0.0.1", "n0.0.1.0", "n0.0.1.0.0"], "n0.0.1", INDEX), "n0.0.1.0.0");
  assert.equal(N.displayTarget(["n0.0.1.0", "op:n0.0.1.0"], "n0.0.1", INDEX), "op:n0.0.1.0");
});

test("outside a block the innermost part lights; unmarked text is about the owner", () => {
  assert.equal(N.displayTarget(["n0.0", "n0.0.0"], "n0", INDEX), "n0.0.0");
  assert.equal(N.displayTarget(["n0.0", "op:n0.0"], "n0", INDEX), "op:n0.0");
  assert.equal(N.displayTarget(["op:n0"], "n0", INDEX), "op:n0");
  assert.equal(N.displayTarget([], "n0.0.1", INDEX), "n0.0.1");
  assert.equal(N.displayTarget(["n0.0.1"], "n0", INDEX), "n0.0.1"); // a block that is the innermost
});

test("a whole side is never one block, even when it is a power", () => {
  const t = tree("x^2+3=7"); // n0.0 is Add; build a side that is a Pow by hand
  t.children[0] = { id: "n0.0", type: "Pow", role: "left_side", children: [
    { id: "n0.0.0", type: "Variable", role: "variable", children: [] },
    { id: "n0.0.1", type: "Number", role: "exponent", children: [] }] };
  const index = N.indexTree(t);
  assert.equal(N.displayTarget(["n0.0", "n0.0.0"], "n0", index), "n0.0.0");
});

// ---- the example from the request: 2(x + 3) = 12 ---------------------------

test("reading the whole equation lights the left side's parts, then =, then 12", () => {
  const steps = lit(N.segmentsOf(T, "detailed", INDEX));
  const targets = steps.map((s) => s[1]);
  // in speaking order: the left side, 2, times, (x + 3) as one block, =, 12
  const order = ["n0.0", "n0.0.0", "op:n0.0", "n0.0.1", "op:n0", "n0.1"];
  let at = -1;
  for (const t of order) {
    const i = targets.indexOf(t, at + 1);
    assert.ok(i > at, t + " after " + order[order.indexOf(t) - 1]);
    at = i;
  }
  assert.ok(!targets.includes("n0.0.1.0.0"), "x is not lit on its own inside the bracket");
  assert.deepEqual(steps.find((s) => s[1] === "op:n0"), ["has the same value as ", "op:n0"]);
  assert.equal(N.joined(N.segmentsOf(T, "detailed", INDEX)), T.spoken_detailed);
});

test("the timeline gives spaces and punctuation to the part before them", () => {
  const line = N.timeline([["2", "a"], [" ", "b"], ["times", "c"], [", ", null], ["x", "a"], ["x", "a"]]);
  assert.deepEqual(line, [
    { start: 0, end: 2, target: "a" },
    { start: 2, end: 9, target: "c" },
    { start: 9, end: 11, target: "a" },
  ]);
  assert.equal(N.targetAt(line, 0), "a");
  assert.equal(N.targetAt(line, 3), "c");
  assert.equal(N.targetAt(line, 99), "a");
  assert.equal(N.targetAt([], 0), null);
});

test("a node without runs (an older server) lights itself for the whole text", () => {
  const n = structuredClone(node("n0.0.0"));
  delete n.spoken_runs;
  assert.deepEqual(N.segmentsOf(n, "detailed", INDEX), [[n.spoken_detailed, "n0.0.0"]]);
  n.spoken_runs = { detailed: [["stale", []]] }; // runs that do not match the text are ignored
  assert.deepEqual(N.segmentsOf(n, "detailed", INDEX), [[n.spoken_detailed, "n0.0.0"]]);
});

// ---- the opening -----------------------------------------------------------

test("the opening pieces join to the opening, in every language", () => {
  for (const name of Object.keys(TREES)) {
    for (const lang of ["en-IN", "hi-IN", "kn-IN"]) {
      const t = tree(name);
      const pieces = EL.openingPieces(t, lang);
      assert.equal(pieces.map((p) => p.text).join(""), EL.opening(t, lang), name + " " + lang);
      assert.equal(N.joined(N.segmentsOfPieces(pieces, N.indexTree(t))), EL.opening(t, lang));
    }
  }
});

test("the English opening of 2(x + 3) = 12 lights the brackets, 2, = and 12", () => {
  const segs = lit(N.segmentsOfPieces(EL.openingPieces(T, "en-IN"), INDEX));
  const about = (words) => segs.find((s) => s[0].includes(words))[1];
  assert.equal(about("Start inside the brackets"), "n0.0.1");
  assert.equal(about("The equals sign"), "op:n0");
  assert.equal(about("Here the right side is 12"), "n0.1");
  assert.ok(segs.some((s) => s[0].startsWith("2") && s[1] === "n0.0.0"));
});

// ---- the guided reading ----------------------------------------------------

test("the guided reading: the whole equation, every part by name, then back", () => {
  const steps = N.buildTour(T, "en-IN", null, EL);
  assert.deepEqual(steps.map((s) => s.select),
    ["n0", "n0.0", "n0.0.0", "n0.0.1", "n0.0.1.0", "n0.0.1.0.0", "n0.0.1.0.1", "n0.1", "n0"]);
  assert.ok(steps[0].text.startsWith(EL.tour("en-IN", "TOUR_HINT")));
  assert.ok(steps[0].text.includes("Start inside the brackets"));
  assert.ok(steps[0].text.endsWith(EL.tour("en-IN", "TOUR_PARTS")));
  assert.ok(!steps[0].text.includes("Press Down"), "how-to-use comes at the end");
  // names only: each part says its own quick text
  for (const s of steps.slice(1, -1)) assert.equal(s.text, node(s.select).spoken_quick);
  assert.ok(steps[steps.length - 1].text.startsWith(EL.tour("en-IN", "TOUR_END")));
  assert.ok(steps[steps.length - 1].text.endsWith("Press question mark for all keys."));
  for (const s of steps) assert.equal(N.joined(s.segments), s.text);
});

test("from a part, the guided reading names that part and every later one", () => {
  const steps = N.buildTour(T, "en-IN", "n0.0.1", EL);
  assert.deepEqual(steps.map((s) => s.select), ["n0.0.1", "n0.0.1.0", "n0.0.1.0.0", "n0.0.1.0.1", "n0.1", "n0"]);
  assert.deepEqual(N.buildTour(T, "en-IN", "no-such-id", EL)[0].select, "n0");
});

test("a translated opening lights the parts of the whole equation too", () => {
  for (const lang of ["hi-IN", "kn-IN"]) {
    const t = tree("2(x+3)=12");
    // the stored trees are English: give the root a translated text with runs
    t.spoken_runs.detailed = [["पूरा समीकरण, ", []], ["2", ["n0.0", "n0.0.0"]], [" = ", ["op:n0"]], ["12", ["n0.1"]]];
    t.spoken_detailed = "पूरा समीकरण, 2 = 12";
    const targets = N.timeline(N.buildTour(t, lang, null, EL)[0].segments).map((r) => r.target);
    for (const id of ["n0.0.0", "op:n0", "n0.1"]) assert.ok(targets.includes(id), lang + " " + id);
  }
});

test("the guided reading is in the explorer language", () => {
  for (const lang of ["hi-IN", "kn-IN"]) {
    const steps = N.buildTour(T, lang, null, EL);
    assert.ok(steps[0].text.startsWith(EL.message(lang, "TOUR_HINT")), lang);
    assert.ok(steps[steps.length - 1].text.startsWith(EL.message(lang, "TOUR_END")), lang);
    assert.ok(steps[steps.length - 1].text.endsWith(EL.message(lang, "GUIDE")), lang);
  }
  for (const id of ["TOUR_HINT", "TOUR_PARTS", "TOUR_END", "TOUR_NEEDS_SPEECH"]) {
    assert.equal(EL.tour("xx-XX", id), EL.message("en-IN", id));
    assert.match(EL.message("hi-IN", id), /[ऀ-ॿ]/);
    assert.match(EL.message("kn-IN", id), /[ಀ-೿]/);
  }
});

// ---- the keyboard module ---------------------------------------------------

function speechView(extra) {
  const { doc, container } = makeDoc();
  const spoken = [];
  const options = Object.assign({
    document: doc, onExit() {}, schedule: (fn) => fn(), mode: "speech",
    speak: (text, about) => spoken.push([text, about]),
  }, extra || {});
  const view = EK.createView(container, tree("2(x+3)=12"), options);
  view.open();
  const press = (k) => container.dispatch("keydown", { key: k });
  return { view, spoken, press, doc, container };
}

test("speech says whose text it is, so the page can highlight along", () => {
  const { spoken, press } = speechView();
  spoken.length = 0;
  press("ArrowDown");
  press("i");
  press("c");
  press(" ");
  press("r");
  press("?");
  assert.deepEqual(spoken.map((s) => s[1]), [
    { nodeId: "n0.0", field: "quick" },
    { nodeId: "n0.0", field: "detailed" },
    { nodeId: "n0.0", field: "context" },
    { nodeId: "n0.0", field: "quick" },
    { nodeId: "n0", field: "detailed" },
    null, // a fixed message
  ]);
});

test("P plays the guided reading from the selected part in speech mode", () => {
  const tours = [];
  let cancels = 0;
  const { spoken, press } = speechView({ onTour: (id) => tours.push(id), cancelSpeech: () => cancels++ });
  spoken.length = 0;
  press("ArrowDown");
  const before = cancels;
  press("p");
  assert.deepEqual(tours, ["n0.0"]);
  assert.equal(spoken.length, 1, "P itself says nothing; the page speaks the reading");
  assert.ok(cancels > before, "anything still speaking stops first");
  // a held P does not restart it
  const { container } = speechView({ onTour: (id) => tours.push(id) });
  container.dispatch("keydown", { key: "p", repeat: true });
  assert.equal(tours.length, 1);
});

test("P without speech says the reading needs Read aloud", () => {
  const { doc, container } = makeDoc();
  const tours = [];
  const view = EK.createView(container, tree("2(x+3)=12"), {
    document: doc, onExit() {}, schedule: (fn) => fn(), onTour: (id) => tours.push(id),
  });
  view.open();
  container.dispatch("keydown", { key: "p" });
  assert.equal(view.liveRegion.textContent, EK.MESSAGES.TOUR_NEEDS_SPEECH);
  assert.deepEqual(tours, []);
});

test("select() moves the selection silently, only while focus is in the tree", () => {
  const { view, spoken, doc, container } = speechView();
  spoken.length = 0;
  assert.equal(view.select("n0.0.1"), true);
  assert.equal(view.controller.getFocusId(), "n0.0.1");
  assert.equal(doc.activeElement.getAttribute("data-node-id"), "n0.0.1");
  assert.equal(spoken.length, 0);
  container.dispatch("keydown", { key: "ArrowDown" }); // the student takes over from there
  assert.equal(view.controller.getFocusId(), "n0.0.1.0");
  assert.equal(view.select("nope"), false);
  doc.activeElement = null; // the student tabbed away
  assert.equal(view.select("n0.1"), false);
  assert.equal(view.controller.getFocusId(), "n0.0.1.0");
  view.destroy();
  assert.equal(view.select("n0"), false);
});
