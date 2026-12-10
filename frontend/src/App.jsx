import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import TopBar from "./components/TopBar.jsx";
import KeyHelp from "./components/KeyHelp.jsx";
import CheckerView from "./views/CheckerView.jsx";
import ExplorerView from "./views/ExplorerView.jsx";
import { helpSpeech } from "./lib/keyHelp.js";
import { HELP_AUDIO } from "./lib/recordings.js";
import { startWelcome } from "./lib/welcome.js";
import { createRing } from "./lib/languageRing.js";
import { cancelSpeech, onNote, playRecordings, setRate, speak, writeLive } from "./lib/speech.js";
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
  const [helpOpen, setHelpOpen] = useState(false);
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

  // The recorded welcome, once per session, in the language and mode in use
  // when it actually plays (lib/welcome.js guards against repeats).
  const welcomeState = useRef(null);
  welcomeState.current = { lang: language.code, mode };
  useEffect(() => {
    startWelcome(() => ({ ...welcomeState.current, liveRegion: appLive.current }));
  }, []);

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

  // ? shows every key and plays the list's recording (no Sarvam call), or
  // hands the same text to the screen reader, in the page's language.
  // Pressing ? again starts it over; Escape stops it.
  const showHelp = useCallback(() => {
    setHelpOpen(true);
    const lang = language.code;
    if (mode !== "speech") {
      writeLive(appLive.current, helpSpeech(lang), lang);
      return;
    }
    const help = playRecordings([HELP_AUDIO[lang]]);
    help.started.then((ok) => {
      // Only if the browser refused the file (not if L, Escape … stopped it
      // first): read the same text with the usual voice instead.
      if (!ok && !help.cancelled()) speak(helpSpeech(lang), lang, "app");
    });
  }, [language, mode]);

  const closeHelp = useCallback(() => {
    setHelpOpen(false);
    cancelSpeech();
    setFocusRequest((n) => n + 1); // back to the open view's box
  }, []);

  // Q, E, L and ? work everywhere, inside text boxes too: equations only use
  // the letter x and never ?, so these keys are never part of what a student
  // types. Inside the explorer tree, ? is the tree's own key (it handles the
  // key first and marks it defaultPrevented), so the tree's list is read there.
  useEffect(() => {
    function onKey(event) {
      if (event.key === "Escape" && helpOpen) {
        setHelpOpen(false);
        // An Escape the explorer already used (leaving the tree) only closes
        // the list, so its "left the explorer" message is still spoken.
        if (!event.defaultPrevented) {
          event.preventDefault();
          cancelSpeech();
        }
        return;
      }
      if (event.defaultPrevented || event.repeat || event.isComposing) return;
      if (event.ctrlKey || event.metaKey || event.altKey) return;
      const k = typeof event.key === "string" ? event.key.toLowerCase() : "";
      if (TAB_KEYS[k]) {
        event.preventDefault();
        openTab(TAB_KEYS[k]);
      } else if (k === "l") {
        event.preventDefault();
        nextLanguage();
      } else if (k === "?") {
        event.preventDefault();
        showHelp();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [openTab, nextLanguage, showHelp, helpOpen]);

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
      {helpOpen ? <KeyHelp lang={language.code} onClose={closeHelp} /> : null}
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
