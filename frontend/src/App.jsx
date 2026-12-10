import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import TopBar from "./components/TopBar.jsx";
import CheckerView from "./views/CheckerView.jsx";
import ExplorerView from "./views/ExplorerView.jsx";
import { createRing } from "./lib/languageRing.js";
import { cancelSpeech, onNote, setRate, speak, writeLive } from "./lib/speech.js";
import { noteText } from "./lib/uiText.js";

const TAB_KEYS = { q: "checker", e: "explorer" };

function load(key, fallback) {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}

function save(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // private mode: the choice lasts for this visit only
  }
}

function tabFromHash() {
  return window.location.hash === "#explorer" ? "explorer" : "checker";
}

export default function App() {
  const [tab, setTab] = useState(tabFromHash);
  // Bumped on every Q or E, so the view puts the cursor back in its box even
  // when its tab was already open.
  const [focusRequest, setFocusRequest] = useState(0);

  // One shared language, walked by L along a singly circular linked list.
  const ring = useMemo(() => {
    const r = createRing();
    r.moveTo(load("app-language", "en-IN"));
    return r;
  }, []);
  const [language, setLanguage] = useState(() => ring.current);
  const upcoming = useMemo(() => ring.toArray().slice(1), [ring, language]);

  const [mode, setMode] = useState(() => (load("announcement-mode", "speech") === "screen-reader" ? "screen-reader" : "speech"));
  const [rate, setRateState] = useState(() => Number(load("speech-rate", "1")) || 1);
  const [notes, setNotes] = useState({});
  const appLive = useRef(null);

  useEffect(() => {
    onNote((n) => setNotes((all) => ({ ...all, [n.target]: n })));
  }, []);

  useEffect(() => {
    setRate(rate);
    save("speech-rate", String(rate));
  }, [rate]);

  useEffect(() => {
    document.documentElement.lang = language.code;
    save("app-language", language.code);
  }, [language]);

  const openTab = useCallback((id) => {
    setTab(id);
    setFocusRequest((n) => n + 1);
    if (window.location.hash !== "#" + id) window.history.replaceState(null, "", "#" + id);
  }, []);

  const nextLanguage = useCallback(() => {
    const next = ring.next();
    setLanguage(next);
    // Say the new language's name in its own voice, or hand it to the screen
    // reader with its lang so the reader switches voice too.
    if (mode === "speech") speak(next.name, next.code, "app");
    else writeLive(appLive.current, next.name, next.code);
  }, [ring, mode]);

  const toggleMode = useCallback(() => {
    setMode((m) => {
      const next = m === "speech" ? "screen-reader" : "speech";
      save("announcement-mode", next);
      return next;
    });
    cancelSpeech();
  }, []);

  // Q, E and L work everywhere, inside text boxes too: equations only use the
  // letter x, so these letters are never part of what a student types.
  useEffect(() => {
    function onKey(event) {
      if (event.defaultPrevented || event.repeat || event.isComposing) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const k = typeof event.key === "string" ? event.key.toLowerCase() : "";
      if (TAB_KEYS[k]) {
        event.preventDefault();
        openTab(TAB_KEYS[k]);
      } else if (k === "l") {
        event.preventDefault();
        nextLanguage();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [openTab, nextLanguage]);

  useEffect(() => {
    const onHash = () => setTab(tabFromHash());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  const shared = { lang: language.code, mode, focusRequest };

  return (
    <>
      <TopBar
        tab={tab}
        onTab={openTab}
        language={language}
        upcoming={upcoming}
        onNextLanguage={nextLanguage}
        mode={mode}
        onToggleMode={toggleMode}
      />
      <div ref={appLive} className="sr-only" aria-live={mode === "screen-reader" ? "assertive" : "off"} aria-atomic="true" />
      {notes.app?.error ? (
        <p className="app-note" role="status" lang={language.code}>
          {noteText(language.code, notes.app)}
        </p>
      ) : null}
      <CheckerView {...shared} active={tab === "checker"} note={notes.result} rate={rate} onRate={setRateState} />
      <ExplorerView {...shared} active={tab === "explorer"} note={notes.explorer} />
    </>
  );
}
