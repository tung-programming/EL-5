// Draws the explorer's two highlights on the equation board
// (components/EquationBoard.jsx) and on the part rows of the tree:
//   "speaking": what the voice is talking about right now. Moves with the
//               voice (static/explorer_narration.js says which part).
//   "selected": the part the student is on. Shown on the board so the board
//               always says where you are; the tree row has its own style.
// A target is a node id or "op:<id>" (only that node's symbol, such as "=").
// A symbol the board does not show (the implicit times of 2(x + 3)) lights its
// whole node instead. The DOM is touched only when a target changes.

function escape(id) {
  return window.CSS && CSS.escape ? CSS.escape(id) : String(id).replace(/["\\]/g, "\\$&");
}

function boardElement(board, target) {
  if (!board || !target) return null;
  if (target.startsWith("op:")) {
    const id = target.slice(3);
    return board.querySelector(`[data-op="${escape(id)}"]`) || board.querySelector(`[data-node="${escape(id)}"]`);
  }
  return board.querySelector(`[data-node="${escape(target)}"]`);
}

function treeRow(tree, target) {
  if (!tree || !target) return null;
  const id = target.startsWith("op:") ? target.slice(3) : target;
  const item = tree.querySelector(`[data-node-id="${escape(id)}"]`);
  return item ? item.querySelector(":scope > .node-row") : null;
}

/** highlighter.speaking(target | null), highlighter.selected(target | null),
 *  highlighter.clear(). `getBoard()` and `getTree()` return the elements. */
export function createHighlighter(getBoard, getTree) {
  const state = {
    speaking: { target: null, els: [] },
    selected: { target: null, els: [] },
  };

  function set(kind, target) {
    const slot = state[kind];
    target = target || null;
    // same target, still drawn: nothing to do (an empty list means the board
    // was not there yet, so look again)
    if (slot.target === target && (!target || (slot.els.length && slot.els.every((el) => el.isConnected)))) return;
    slot.els.forEach((el) => el.removeAttribute(`data-${kind}`));
    slot.target = target || null;
    slot.els = [boardElement(getBoard(), slot.target), kind === "speaking" ? treeRow(getTree(), slot.target) : null]
      .filter(Boolean);
    slot.els.forEach((el) => el.setAttribute(`data-${kind}`, "true"));
  }

  return {
    speaking: (target) => set("speaking", target),
    selected: (target) => set("selected", target),
    clear() {
      set("speaking", null);
      set("selected", null);
    },
  };
}
