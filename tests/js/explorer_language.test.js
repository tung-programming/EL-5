require("../../static/explorer_language.js");
const test = require("node:test");
const assert = require("node:assert/strict");
const trees = require("./explorer_trees.json");
const {createController} = require("../../static/explorer_keys.js");

for (const [equation, source] of Object.entries(trees)) {
  test("Language switches retain focus and English wording for " + equation, () => {
    const tree = structuredClone(source);
    const controller = createController(tree);
    const id = controller.handleKey({key:"ArrowDown"}).focusId;
    for (const [lang, script] of [["hi-IN", /[\u0900-\u097f]/], ["kn-IN", /[\u0c80-\u0cff]/]]) {
      ExplorerLanguage.localize(tree, lang);
      for (const key of [" ", "i", "c", "r"]) {
        const response = controller.handleKey({key});
        assert.equal(response.focusId, id);
        assert.match(response.announce, script);
        assert.doesNotMatch(response.announce, /undefined|\{[ab]\}/);
      }
    }
    ExplorerLanguage.localize(tree, "en-IN");
    assert.deepEqual(tree, source);
  });
}

test("Grouped multiplication explains the whole sum and how to reach each side", () => {
  const tree = structuredClone(trees["2(x+3)=12"]);
  tree.children[0].children[0].value = "4";
  tree.children[1].value = "36";
  for (const [lang, whole, direction] of [
    ["hi-IN", "पूरे मान", "नीचे"],
    ["kn-IN", "ಇಡೀ ಮೌಲ್ಯ", "ಕೆಳ"]
  ]) {
    ExplorerLanguage.localize(tree, lang);
    const speech = ExplorerLanguage.opening(tree, lang);
    for (const expected of [whole, direction, "4", "3", "36"]) assert.ok(speech.includes(expected));
    const factor = tree.children[0].children[0];
    assert.match(factor.spoken_context, /3/);
    assert.ok(tree.children[0].children[1].spoken_detailed.includes("3"));
  }
});
