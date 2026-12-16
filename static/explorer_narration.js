/*
 * Expression explorer: what to light up while the voice speaks, and the
 * guided reading. Owner: Member 4.
 *
 * No DOM, no speech: pure functions, so they are tested in Node
 * (tests/js/explorer_narration.test.js). The page (ExplorerView.jsx) feeds the
 * voice's progress in and draws the highlight.
 *
 * Every node's spoken text comes with runs (engine/marks.py):
 *   node.spoken_runs = {quick, detailed, context}, each [[text, [target, ...]], ...]
 * where a target is a node id or "op:<id>" (only that node's operator symbol),
 * outermost first. Joining the texts gives the spoken string.
 *
 * Phrase-level rule (displayTarget): light the innermost part being spoken,
 * except that a group, fraction or power read as part of a bigger phrase lights
 * up as one block. Only when the student is on that group itself do its inner
 * parts light one by one.
 *
 * A "segment list" is [[text, target], ...] with one display target per piece
 * (null: nothing in particular). timeline() turns it into character ranges for
 * the voice's position.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.ExplorerNarration = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var BLOCK_TYPES = { Group: true, Div: true, Pow: true };
  var SIDES = { left_side: true, right_side: true };

  /** id -> node, for one tree. */
  function indexTree(tree) {
    var byId = new Map();
    var pending = tree ? [tree] : [];
    while (pending.length) {
      var node = pending.pop();
      byId.set(node.id, node);
      (node.children || []).forEach(function (child) { pending.push(child); });
    }
    return byId;
  }

  /** Node ids in reading (pre-order) order. */
  function readingOrder(tree) {
    var ids = [];
    (function walk(node) {
      ids.push(node.id);
      (node.children || []).forEach(walk);
    })(tree);
    return ids;
  }

  /** The one target to light for a run whose targets are `stack`, when the
   *  text belongs to node `owner`. Unmarked text is about the owner. */
  function displayTarget(stack, owner, index) {
    if (!stack || !stack.length) return owner || null;
    for (var i = 0; i < stack.length; i++) {
      var id = stack[i];
      if (id === owner || id.indexOf("op:") === 0) continue;
      var node = index.get(id);
      // a block inside a bigger phrase: light it whole. A whole side of the
      // equation is never one block: its parts still light in turn.
      if (node && BLOCK_TYPES[node.type] && !SIDES[node.role] && i < stack.length - 1) return id;
    }
    return stack[stack.length - 1];
  }

  /** Runs of a node's text (owner = that node) as segments. A node without
   *  runs (an older server) gives one segment about the node itself. */
  function segmentsOf(node, field, index) {
    var text = node["spoken_" + field] || "";
    var runs = node.spoken_runs && node.spoken_runs[field];
    if (!runs || runs.map(function (r) { return r[0]; }).join("") !== text) {
      return text ? [[text, node.id]] : [];
    }
    return runs.map(function (run) { return [run[0], displayTarget(run[1], node.id, index)]; });
  }

  /** Segments for pieces of explorer_language.js openingPieces(). */
  function segmentsOfPieces(pieces, index) {
    var out = [];
    pieces.forEach(function (piece) {
      var runs = piece.runs;
      if (runs && runs.map(function (r) { return r[0]; }).join("") === piece.text) {
        runs.forEach(function (run) { out.push([run[0], displayTarget(run[1], piece.owner, index)]); });
      } else {
        out.push([piece.text, piece.target || piece.owner || null]);
      }
    });
    return out;
  }

  // Spaces and punctuation alone never move the highlight.
  var FILLER = /^[\s.,;:!?।'"()-]*$/;

  /** [{start, end, target}] character ranges, neighbours with one target merged,
   *  in-between spaces and punctuation given to the part before them. */
  function timeline(segments) {
    var out = [];
    var at = 0;
    segments.forEach(function (seg) {
      var text = seg[0];
      var target = seg[1];
      if (!text) return;
      var last = out[out.length - 1];
      if (last && (last.target === target || FILLER.test(text))) {
        last.end = at + text.length;
      } else {
        out.push({ start: at, end: at + text.length, target: target });
      }
      at += text.length;
    });
    return out;
  }

  /** The target being spoken at character `i` (the last one once past the end). */
  function targetAt(line, i) {
    if (!line.length) return null;
    for (var k = 0; k < line.length; k++) {
      if (i < line[k].end) return line[k].target;
    }
    return line[line.length - 1].target;
  }

  function joined(segments) {
    return segments.map(function (s) { return s[0]; }).join("");
  }

  function messageSegments(text, target) {
    return text ? [[text, target || null]] : [];
  }

  /**
   * The guided reading as steps: [{select, owner, segments, text}]. Each step is
   * one thing to say with that part selected. `language` is the
   * ExplorerLanguage module (static/explorer_language.js).
   *
   * From the whole equation: a hint that any key stops it, the opening (the
   * whole equation explained, with highlights), then every part by name in
   * reading order, then back to the whole equation with how to explore.
   * From another part: that part and every later one by name, then the end.
   */
  function buildTour(tree, lang, fromId, language) {
    var index = indexTree(tree);
    var order = readingOrder(tree);
    var start = fromId && index.has(fromId) ? order.indexOf(fromId) : 0;
    var steps = [];
    var step = function (select, segments) {
      if (segments.length) steps.push({ select: select, segments: segments, text: joined(segments) });
    };
    if (start === 0) {
      var pieces = language.openingPieces(tree, lang).filter(function (p) { return !p.guide; });
      // pieces of a translated opening start without a space; the hint needs one
      var intro = messageSegments(language.tour(lang, "TOUR_HINT") + " ", null)
        .concat(segmentsOfPieces(pieces, index))
        .concat(messageSegments(" " + language.tour(lang, "TOUR_PARTS"), null));
      step(tree.id, intro);
      start = 1;
    }
    for (var i = start; i < order.length; i++) {
      step(order[i], segmentsOf(index.get(order[i]), "quick", index));
    }
    var guide = language.openingPieces(tree, lang).filter(function (p) { return p.guide; })
      .map(function (p) { return p.text.trim(); }).join(" ");
    step(tree.id, messageSegments(language.tour(lang, "TOUR_END") + (guide ? " " + guide : ""), null));
    return steps;
  }

  return {
    indexTree: indexTree,
    readingOrder: readingOrder,
    displayTarget: displayTarget,
    segmentsOf: segmentsOf,
    segmentsOfPieces: segmentsOfPieces,
    timeline: timeline,
    targetAt: targetAt,
    joined: joined,
    buildTour: buildTour,
  };
});
