import { useEffect, useLayoutEffect, useRef, useState } from "react";
import EquationBoard from "../components/EquationBoard.jsx";
import Icon from "../components/Icon.jsx";
import Feedback from "../components/Feedback.jsx";
import { explanationSet } from "../lib/feedback.js";
import { feedbackHelp } from "../lib/keyHelp.js";
import { createHighlighter } from "../lib/highlight.js";
import { ExplorerKeys, ExplorerLanguage, ExplorerNarration } from "../lib/legacy.js";
import { cancelSpeech, prefetchSpeech, speak, speakTracked, speechTurn, writeLive } from "../lib/speech.js";
import { noteText, ui } from "../lib/uiText.js";

// Pause between the steps of the guided reading.
const TOUR_GAP = 300; // ms

// A server started before Hindi and Kannada were added ignores "lang" and
// answers in English: say so instead of reading English with a Hindi voice.
const SCRIPTS = { "hi-IN": /[ऀ-ॿ]/, "kn-IN": /[ಀ-೿]/ };

async function fetchTree(expression, lang) {
  const response = await fetch("/api/parse-expression", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expression, lang }),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an unreadable response.");
  }
  if (!response.ok) throw new Error(data.detail || "Request failed.");
  if (SCRIPTS[lang] && !SCRIPTS[lang].test(data.spoken_quick || "")) {
    throw new Error(
      "The server answered in English, so it is running old code. Restart it with: uvicorn app:app --reload, then refresh this page.",
    );
  }
  return data;
}

function indexNodes(root) {
  const nodes = new Map();
  const pending = root ? [root] : [];
  while (pending.length) {
    const node = pending.pop();
    nodes.set(node.id, node);
    (node.children || []).forEach((child) => pending.push(child));
  }
  return nodes;
}

function textsOf(tree) {
  const texts = new Map();
  indexNodes(tree).forEach((node, id) => {
    texts.set(id, {
      spoken_quick: node.spoken_quick,
      spoken_detailed: node.spoken_detailed,
      spoken_context: node.spoken_context,
      spoken_runs: node.spoken_runs,
    });
  });
  return texts;
}

// The part's name on screen. A leaf's name ends with its value ("Constant
// term 3"); the maths column already shows that value, so the visible name
// drops it. The spoken name (aria-label, speech) keeps it.
function visibleName(node, symbols) {
  const name = node.spoken_quick || "";
  if ((node.children || []).length || !symbols) return name;
  const words = name.split(/\s+/);
  const kept = words.filter((w) => w !== symbols);
  return kept.length && kept.length < words.length ? kept.join(" ") : name;
}

// Visual-only maths beside each part's name. Screen readers use the item's
// aria-label, so this is aria-hidden.
function mathText(node) {
  if (!node) return "";
  const [a, b] = node.children || [];
  switch (node.type) {
    case "Number":
      return String(node.value ?? "");
    case "Variable":
      return String(node.value || "x");
    case "Group":
      return `(${mathText(a)})`;
    case "Neg":
      return `−${mathText(a)}`;
    case "Equation":
      return `${mathText(a)} = ${mathText(b)}`;
    case "Add":
      return `${mathText(a)} + ${mathText(b)}`;
    case "Sub":
      return `${mathText(a)} − ${mathText(b)}`;
    case "Div":
      return `${mathText(a)} / ${mathText(b)}`;
    case "Pow":
      return `${mathText(a)}^${mathText(b)}`;
    case "Mul": {
      const numberLike = a && (a.type === "Number" || (a.type === "Neg" && a.children?.[0]?.type === "Number"));
      const joins = b && ["Variable", "Group", "Pow"].includes(b.type);
      return numberLike && joins ? `${mathText(a)}${mathText(b)}` : `${mathText(a)} × ${mathText(b)}`;
    }
    default:
      return node.value != null ? String(node.value) : "";
  }
}

export default function ExplorerView({ active, focusRequest, lang, mode, note, onStarted, shortcuts }) {
  const inputRef = useRef(null);
  const treeRef = useRef(null);
  const liveRef = useRef(null);
  const helpRef = useRef(null);
  const statusRef = useRef(null);
  const boardRef = useRef(null);
  // What the voice is talking about, lit on the equation board and the part rows.
  const highlight = useRef(null);
  if (!highlight.current) highlight.current = createHighlighter(() => boardRef.current, () => treeRef.current);

  const [expression, setExpression] = useState("2(x + 3) = 12");
  // {kind, key, values}: rendered in the current language, so it follows L.
  const [status, setStatus] = useState({ kind: "idle", key: null });
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);
  const [boardTree, setBoardTree] = useState(null);
  const [context, setContext] = useState(null);
  const shortcutsRef = useRef(shortcuts);
  shortcutsRef.current = shortcuts;

  // Live state the keyboard module reads from; refs, not React state, because
  // the module owns the tree's DOM.
  const s = useRef({ view: null, tree: null, nodes: new Map(), lang, expression: "", texts: new Map(), request: 0, switchRequest: 0, tour: 0 });

  useLayoutEffect(() => {
    if (active) inputRef.current?.focus();
  }, [active, focusRequest]);

  function presented(nodeId, field) {
    const st = s.current;
    const node = st.nodes.get(nodeId);
    if (!node || !st.instance) return null;
    st.presented = st.instance(st.lang, field, {
      explorer_node_id: node.id, explorer_node_role: node.role,
    }, mode);
    setContext(st.presented);
    return st.presented;
  }

  function announce(text, textLang, instance) {
    if (!text) return;
    if (instance && mode === "speech") {
      speakTracked(text, textLang, { onProvider: (provider) => { instance.speech_provider = provider; } });
      return;
    }
    if (mode === "speech") speak(text, textLang || s.current.lang, "explorer");
    else writeLive(liveRef.current, text, textLang || s.current.lang);
  }

  // Say `text` and light each part as the voice reaches it. `segments` is
  // [[text, target], ...] (static/explorer_narration.js), or null for a
  // message about nothing in particular. onDone(completed) once it ends.
  function narrate(text, segments, onDone, instance) {
    const N = ExplorerNarration();
    const line = segments && N.joined(segments) === text ? N.timeline(segments) : null;
    highlight.current.speaking(null);
    speakTracked(text, s.current.lang, {
      onProvider: (provider) => {
        if (instance) instance.speech_provider = provider;
      },
      onProgress: (i) => {
        if (line) highlight.current.speaking(N.targetAt(line, i));
      },
      onDone: (completed) => {
        highlight.current.speaking(null);
        if (onDone) onDone(completed);
      },
    });
  }

  // What the keyboard module says in Read aloud mode. `about` ({nodeId,
  // field}) says whose text it is, so its parts light up as they are read.
  function speakAbout(text, about) {
    const node = about && s.current.nodes.get(about.nodeId);
    const segments = node && node["spoken_" + about.field] === text
      ? ExplorerNarration().segmentsOf(node, about.field, s.current.nodes)
      : null;
    narrate(text, segments, null, about && s.current.presented);
  }

  // The guided reading: the whole equation, then every part by name, moving
  // the selection along. Any key the explorer handles speaks, which cancels
  // the current step, and the reading stops there: the student carries on
  // from the part it was naming.
  function playTour(fromId) {
    const st = s.current;
    if (!st.view || !st.tree) return;
    const steps = ExplorerNarration().buildTour(st.tree, st.lang, fromId, ExplorerLanguage());
    const run = ++st.tour;
    const step = (i) => {
      if (run !== st.tour || !st.view || i >= steps.length) return;
      if (!st.view.select(steps[i].select)) return; // the student has left the tree
      const id = steps[i].select;
      const instance = i === steps.length - 1 ? null : presented(id, id === st.tree.id ? "opening" : "quick");
      narrate(steps[i].text, steps[i].segments, (completed) => {
        if (!completed) return;
        const turn = speechTurn();
        // nothing else may have been said in the pause
        window.setTimeout(() => {
          if (turn === speechTurn()) step(i + 1);
        }, TOUR_GAP);
      }, instance);
      // the Sarvam voice for the next step is fetched while this one plays
      if (steps[i + 1]) prefetchSpeech(steps[i + 1].text, st.lang);
    };
    step(0);
  }

  function onTreeFocus(event) {
    const id = event.target?.getAttribute?.("data-node-id");
    // Returning from a modal to the same item must keep I, C or R's description.
    if (id && id !== s.current.focused) {
      s.current.focused = id;
      presented(id, "quick");
    }
    if (id) highlight.current.selected(id);
  }

  function decorate() {
    treeRef.current.querySelectorAll('[role="treeitem"][data-node-id]').forEach((item) => {
      const node = s.current.nodes.get(item.getAttribute("data-node-id"));
      const label = item.firstElementChild;
      if (!node || !label || label.tagName !== "SPAN") return;
      const row = document.createElement("span");
      row.className = "node-row";
      item.insertBefore(row, label);
      label.className = "node-name";
      row.appendChild(label);
      const symbols = mathText(node);
      label.textContent = visibleName(node, symbols);
      if (symbols) {
        const maths = document.createElement("span");
        maths.className = "node-maths";
        maths.setAttribute("aria-hidden", "true");
        maths.textContent = symbols;
        row.appendChild(maths);
      }
    });
  }

  function destroy() {
    cancelSpeech();
    setContext(null);
    s.current.switchRequest++;
    s.current.instance = null;
    s.current.focused = null;
    s.current.tour++;
    highlight.current.clear();
    setBoardTree(null);
    s.current.view?.destroy();
    s.current.view = null;
    s.current.tree = null;
    s.current.nodes = new Map();
    treeRef.current?.replaceChildren();
    if (helpRef.current) helpRef.current.hidden = true;
    setOpen(false);
  }

  function render(tree, treeLang) {
    s.current.view?.destroy();
    s.current.tour++;
    s.current.lang = treeLang;
    treeRef.current.lang = liveRef.current.lang = treeLang;
    s.current.nodes = indexNodes(tree);
    treeRef.current.hidden = false;
    setOpen(true);
    setBoardTree(tree);
    const reading = mode === "speech";
    s.current.view = ExplorerKeys().createView(treeRef.current, tree, {
      onExit: () => {
        treeRef.current.hidden = true;
        setContext(null);
        setOpen(false);
        inputRef.current?.focus();
      },
      document: window.document,
      liveRegion: liveRef.current,
      helpPanel: helpRef.current,
      mode: mode === "speech" ? "speech" : "screen-reader",
      speak: speakAbout,
      onDescription: ({ nodeId, field }) => presented(nodeId, field),
      onTour: playTour,
      localizeAnnouncement: (text, key) => {
        const code = s.current.lang;
        const line = ExplorerLanguage().announce(code, text, key);
        return key?.id === "HELP" ? line + " " + feedbackHelp(code, shortcutsRef.current) : line;
      },
      // Read aloud opens with the guided reading instead (playTour below).
      openingText: () => (reading ? "" : ExplorerLanguage().opening(tree, treeLang)),
      extraHelpItems: ExplorerLanguage().EXTRA_HELP,
      cancelSpeech,
      schedule: (fn) => window.setTimeout(fn, 25),
    });
    decorate();
    const opened = s.current.view.open();
    if (!opened.focused) throw new Error("The browser could not move focus into the explorer.");
    highlight.current.selected(tree.id);
    if (reading) playTour(null);
    else presented(tree.id, "opening");
  }

  async function onSubmit(event) {
    event.preventDefault();
    const request = ++s.current.request;
    destroy();
    setStatus({ kind: "loading", key: "loading" });
    setBusy(true);
    try {
      const tree = await fetchTree(expression, lang);
      if (request !== s.current.request) return;
      s.current.tree = tree;
      s.current.instance = explanationSet("expression_explorer");
      s.current.expression = expression;
      s.current.texts = new Map([[lang, textsOf(tree)]]);
      setStatus({ kind: "ready", key: "explorerReady" });
      onStarted?.(); // a tree is open: L no longer plays the welcome
      render(tree, lang);
      // The one instruction the student needs sits above the tree: show it
      // and the tree together, clear of the top bar. Focus is already inside.
      window.setTimeout(() => {
        const status = statusRef.current;
        if (!status) return;
        const bar = document.querySelector(".topbar");
        const covered = bar && getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0;
        window.scrollTo({ top: status.getBoundingClientRect().top + window.scrollY - covered - 24 });
      }, 60);
    } catch (error) {
      if (request !== s.current.request) return;
      setStatus({ kind: "error", key: "exploreFailed", values: { error: error.message } });
      announce(ui(lang, "exploreFailed", { error: error.message }), lang);
      inputRef.current?.focus();
    } finally {
      if (request === s.current.request) setBusy(false);
    }
  }

  // The shared language changed (L): swap every part's text in place. The
  // keyboard module reads the same node objects, so focus does not move.
  useEffect(() => {
    const st = s.current;
    const request = ++st.switchRequest;
    if (!st.view || !st.tree || lang === st.lang) return;
    st.tour++;
    (async () => {
      let texts = st.texts.get(lang);
      try {
        if (!texts) {
          texts = textsOf(await fetchTree(st.expression, lang));
          if (request !== st.switchRequest) return;
          st.texts.set(lang, texts);
        }
      } catch (error) {
        if (request !== st.switchRequest) return;
        setStatus({ kind: "error", key: "switchFailed", values: { error: error.message } });
        return;
      }
      if (request !== st.switchRequest || !st.view) return;
      texts.forEach((text, id) => {
        const node = st.nodes.get(id);
        if (!node) return;
        Object.assign(node, text);
        const item = treeRef.current.querySelector(`[data-node-id="${CSS.escape(id)}"]`);
        if (!item) return;
        item.setAttribute("aria-label", node.spoken_quick);
        const label = item.querySelector(".node-name");
        if (label) label.textContent = visibleName(node, mathText(node));
      });
      st.lang = lang;
      treeRef.current.lang = liveRef.current.lang = lang;
      const current = st.nodes.get(st.view.controller.getFocusId());
      if (!treeRef.current.hidden && current) {
        const instance = presented(current.id, "quick");
        if (active) announce(ExplorerLanguage().name(lang) + ". " + current.spoken_quick, lang, instance);
      }
    })();
  }, [lang]); // eslint-disable-line react-hooks/exhaustive-deps

  // Switching between Read aloud and screen reader rebuilds the tree in the
  // new mode, keeping its language.
  useEffect(() => {
    if (liveRef.current) liveRef.current.setAttribute("aria-live", mode === "screen-reader" ? "polite" : "off");
    const st = s.current;
    if (st.view && st.tree && treeRef.current && !treeRef.current.hidden) render(st.tree, st.lang);
  }, [mode]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => () => s.current.view?.destroy(), []);

  // The board stays in view below the sticky top bar while the student moves
  // through a long list of parts. The board is drawn after render(), so the
  // selected part is lit again once it exists.
  useLayoutEffect(() => {
    const board = boardRef.current;
    if (!board || !boardTree) return undefined;
    const place = () => {
      const bar = document.querySelector(".topbar");
      const covered = bar && getComputedStyle(bar).position === "sticky" ? bar.offsetHeight : 0;
      board.style.setProperty("--board-top", covered + "px");
    };
    place();
    const id = s.current.view?.controller.getFocusId();
    if (id) highlight.current.selected(id);
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  }, [boardTree]);

  const t = (key) => ui(lang, key);
  const keys = [
    ["Down", "keyDown"],
    ["Up", "keyUp"],
    ["Space", "keySpace"],
    ["I", "keyI"],
    ["C", "keyC"],
    ["R", "keyR"],
    ["P", "keyP"],
    ["Home", "keyHome"],
    ["?", "keyHelp"],
    ["Escape", "keyEscape"],
  ];

  return (
    <main className="view" hidden={!active} aria-labelledby="explorer-title">
      <h1 id="explorer-title" lang={lang}>
        {t("exploreTitle")}
      </h1>
      <p id="explorer-help-text" className="lede" lang={lang}>
        {t("exploreLede")}
      </p>

      <form className="explore-form" onSubmit={onSubmit} noValidate>
        <div className="board">
          <label htmlFor="expression-input" lang={lang}>
            {t("exploreField")}
          </label>
          <input
            ref={inputRef}
            id="expression-input"
            className="maths-field"
            type="text"
            autoComplete="off"
            spellCheck="false"
            value={expression}
            onChange={(e) => setExpression(e.target.value)}
            onFocus={cancelSpeech}
            aria-describedby="explorer-help-text"
          />
        </div>
        <div className="actions">
          <button type="submit" className="button primary" disabled={busy} lang={lang}>
            {busy ? t("reading") : t("explore")}
            <Icon name="enter" className="icon button-icon" />
          </button>
        </div>
      </form>

      {status.key ? (
        <p ref={statusRef} className="explorer-status" data-status={status.kind} lang={lang}>
          {status.kind === "error" ? <Icon name="error" className="icon status-icon" /> : null}
          {ui(lang, status.key, status.values)}
        </p>
      ) : null}
      {note && mode === "speech" ? (
        <p className={note.error ? "voice-note error" : "voice-note"} lang={lang}>
          {noteText(lang, note)}
        </p>
      ) : null}

      <div ref={liveRef} className="sr-only notranslate" translate="no" aria-live="off" aria-atomic="true" />
      <EquationBoard ref={boardRef} tree={boardTree} hidden={!open} />
      <div
        ref={treeRef}
        className="explorer-tree notranslate"
        translate="no"
        aria-label={t("parts")}
        onFocus={onTreeFocus}
        hidden
      />
      <div ref={helpRef} className="explorer-keys" hidden>
        {shortcuts && <p lang={lang}>A — {t("keyA")}</p>}
      </div>
      {active && <Feedback key={lang} context={open && context?.language === lang ? context : null}
        lang={lang} mode={mode} shortcuts={shortcuts} />}

      {open ? null : (
        <section className="key-guide" aria-labelledby="key-guide-title">
          <h2 id="key-guide-title" lang={lang}>
            {t("keysTitle")}
          </h2>
          <dl>
            {keys.map(([key, id]) => (
              <div key={key}>
                <dt>{key}</dt>
                <dd lang={lang}>{t(id)}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
    </main>
  );
}
