import { useEffect, useLayoutEffect, useRef, useState } from "react";
import Icon from "../components/Icon.jsx";
import { ExplorerKeys, ExplorerLanguage } from "../lib/legacy.js";
import { cancelSpeech, speak, writeLive } from "../lib/speech.js";
import { noteText, ui } from "../lib/uiText.js";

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
    texts.set(id, { spoken_quick: node.spoken_quick, spoken_detailed: node.spoken_detailed, spoken_context: node.spoken_context });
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

export default function ExplorerView({ active, focusRequest, lang, mode, note, onStarted }) {
  const inputRef = useRef(null);
  const treeRef = useRef(null);
  const liveRef = useRef(null);
  const helpRef = useRef(null);
  const statusRef = useRef(null);

  const [expression, setExpression] = useState("2(x + 3) = 12");
  // {kind, key, values}: rendered in the current language, so it follows L.
  const [status, setStatus] = useState({ kind: "idle", key: null });
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState(false);

  // Live state the keyboard module reads from; refs, not React state, because
  // the module owns the tree's DOM.
  const s = useRef({ view: null, tree: null, nodes: new Map(), lang, expression: "", texts: new Map(), request: 0, switchRequest: 0 });

  useLayoutEffect(() => {
    if (active) inputRef.current?.focus();
  }, [active, focusRequest]);

  function announce(text, textLang) {
    if (!text) return;
    if (mode === "speech") speak(text, textLang || s.current.lang, "explorer");
    else writeLive(liveRef.current, text, textLang || s.current.lang);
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
    s.current.lang = treeLang;
    treeRef.current.lang = liveRef.current.lang = treeLang;
    s.current.nodes = indexNodes(tree);
    treeRef.current.hidden = false;
    setOpen(true);
    s.current.view = ExplorerKeys().createView(treeRef.current, tree, {
      onExit: () => {
        treeRef.current.hidden = true;
        setOpen(false);
        inputRef.current?.focus();
      },
      document: window.document,
      liveRegion: liveRef.current,
      helpPanel: helpRef.current,
      mode: mode === "speech" ? "speech" : "screen-reader",
      speak: (text) => speak(text, s.current.lang, "explorer"),
      localizeAnnouncement: (text, key) => ExplorerLanguage().announce(s.current.lang, text, key),
      openingText: () => ExplorerLanguage().opening(tree, treeLang),
      extraHelpItems: ExplorerLanguage().EXTRA_HELP,
      cancelSpeech,
      schedule: (fn) => window.setTimeout(fn, 25),
    });
    decorate();
    const opened = s.current.view.open();
    if (!opened.focused) throw new Error("The browser could not move focus into the explorer.");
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
    if (!st.view || !st.tree || lang === st.lang) return;
    const request = ++st.switchRequest;
    (async () => {
      let texts = st.texts.get(lang);
      try {
        if (!texts) {
          texts = textsOf(await fetchTree(st.expression, lang));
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
      announce(ExplorerLanguage().name(lang) + ". " + (current?.spoken_quick || ""), lang);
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

  const t = (key) => ui(lang, key);
  const keys = [
    ["Down", "keyDown"],
    ["Up", "keyUp"],
    ["Space", "keySpace"],
    ["I", "keyI"],
    ["C", "keyC"],
    ["R", "keyR"],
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
      <div ref={treeRef} className="explorer-tree notranslate" translate="no" aria-label={t("parts")} hidden />
      <div ref={helpRef} className="explorer-keys" hidden />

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
