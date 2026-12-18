import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import TopBar from "./components/TopBar.jsx";
import KeyHelp from "./components/KeyHelp.jsx";
import CheckerView from "./views/CheckerView.jsx";
import ExplorerView from "./views/ExplorerView.jsx";
import { feedbackHelp, helpSpeech } from "./lib/keyHelp.js";
import { HELP_AUDIO, WELCOME_AUDIO } from "./lib/recordings.js";
import { startWelcome } from "./lib/welcome.js";
import { createRing } from "./lib/languageRing.js";
import { cancelSpeech, onNote, playRecordings, setRate, speak, speakFeedback, writeLive } from "./lib/speech.js";
import { noteText, ui } from "./lib/uiText.js";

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
  // Every new tab starts at English, the head of the ring.
  const ring = useMemo(() => createRing(), []);
  const [language, setLanguage] = useState(() => ring.current);
  const upcoming = useMemo(() => ring.toArray().slice(1), [ring, language]);

  const [mode, setMode] = useState(() => (load("announcement-mode", "speech") === "screen-reader" ? "screen-reader" : "speech"));
  const [rate, setRateState] = useState(() => Number(load("speech-rate", "1")) || 1);
  const [notes, setNotes] = useState({});
  const [helpOpen, setHelpOpen] = useState(false);
  const [shortcuts, setShortcuts] = useState(() => load("feedback-shortcuts", "on") !== "off");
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
  }, [language]);

  // "Started": the student has typed a starting equation or opened a tree in
  // this tab. Until then, L plays the new language's welcome; after it, L
  // says the language's name (and the Step Checker re-reads its last
  // explanation in the new language). It never resets within the tab.
  const started = useRef(false);
  const markStarted = useCallback(() => {
    started.current = true;
  }, []);
  // Filled by CheckerView: { hasExplanation() }.
  const checker = useRef(null);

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
    if (!started.current) {
      // Nothing typed yet: the new language's recorded welcome (a local MP3),
      // or its text for the screen reader.
      if (mode !== "speech") {
        writeLive(appLive.current, ui(next.code, "welcome"), next.code);
        return;
      }
      const welcome = playRecordings([WELCOME_AUDIO[next.code]]);
      welcome.started.then((ok) => {
        // Only if the browser refused the file, not if another key stopped it.
        if (!ok && !welcome.cancelled()) speak(next.name, next.code, "app");
      });
      return;
    }
    // The Step Checker says the name together with its last explanation in
    // the new language (its own language effect), so nothing is said here.
    if (tab === "checker" && checker.current?.hasExplanation()) return;
    // Say the new language's name in its own voice, or hand it to the screen
    // reader with its lang so the reader switches voice too.
    if (mode === "speech") speak(next.name, next.code, "app");
    else writeLive(appLive.current, next.name, next.code);
  }, [ring, mode, tab]);

  const toggleMode = useCallback(() => {
    setMode((m) => {
      const next = m === "speech" ? "screen-reader" : "speech";
      save("announcement-mode", next);
      return next;
    });
    cancelSpeech();
  }, []);

  // ? plays the original recording followed by the new feedback shortcuts, or
  // hands the same text to the screen reader, in the page's language.
  // Pressing ? again starts it over; Escape stops it.
  const showHelp = useCallback(() => {
    setHelpOpen(true);
    const lang = language.code;
    if (mode !== "speech") {
      writeLive(appLive.current, helpSpeech(lang, shortcuts), lang);
      return;
    }
    const help = playRecordings([HELP_AUDIO[lang]], () => speakFeedback(feedbackHelp(lang, shortcuts), lang));
    help.started.then((ok) => {
      // Only if the browser refused the file (not if L, Escape … stopped it
      // first): read the same text with the usual voice instead.
      if (!ok && !help.cancelled()) speakFeedback(helpSpeech(lang, shortcuts), lang);
    });
  }, [language, mode, shortcuts]);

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

  const shared = { lang: language.code, mode, focusRequest, shortcuts };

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
      {helpOpen ? (
        <KeyHelp lang={language.code} onClose={closeHelp} shortcuts={shortcuts}
          onShortcuts={(enabled) => {
            setShortcuts(enabled);
            save("feedback-shortcuts", enabled ? "on" : "off");
          }} />
      ) : null}
      {notes.app?.error ? (
        <p className="app-note" role="status" lang={language.code}>
          {noteText(language.code, notes.app)}
        </p>
      ) : null}
      <CheckerView
        {...shared}
        active={tab === "checker"}
        note={notes.result}
        rate={rate}
        onRate={setRateState}
        onStarted={markStarted}
        apiRef={checker}
      />
      <ExplorerView {...shared} active={tab === "explorer"} note={notes.explorer} onStarted={markStarted} />
    </>
  );
}
