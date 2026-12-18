import { useEffect, useLayoutEffect, useRef, useState } from "react";
import Icon from "../components/Icon.jsx";
import Feedback from "../components/Feedback.jsx";
import { explanationSet } from "../lib/feedback.js";
import { CheckerLanguage } from "../lib/legacy.js";
import { LANGUAGES } from "../lib/languageRing.js";
import { cancelSpeech, speak, speakResult, writeLive } from "../lib/speech.js";
import { noteText, ui } from "../lib/uiText.js";

// The JSON response is for developers: shown only with ?debug in the address.
const DEBUG = new URLSearchParams(window.location.search).has("debug");

// The verdict word on screen. English uses plain words; Hindi and Kannada use
// the checker's own catalog (static/checker_language.js).
const ENGLISH_WORDS = { valid: "Correct", invalid: "Not correct", unknown: "Can't tell", error: "Could not check" };
const ICONS = { valid: "correct", invalid: "wrong", unknown: "unknown", error: "error" };

const say = (lang, id, values) => CheckerLanguage().message(lang, id, values);

function statusWord(status, lang) {
  if (lang === "en-IN" || status === "error") return ENGLISH_WORDS[status];
  return say(lang, "STATUS_" + status) || ENGLISH_WORDS[status];
}

// The plate already shows the verdict word with its mark, so the sentence
// under it drops a leading "Correct." / "सही।" to avoid saying it twice.
// Speech keeps the whole sentence: it starts with the verdict on purpose.
function withoutVerdict(text, status, lang) {
  const words = [ENGLISH_WORDS[status], "Incorrect", lang !== "en-IN" ? say(lang, "STATUS_" + status) : null].filter(Boolean);
  for (const word of words) {
    const lead = new RegExp("^\\s*" + word.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "\\s*[.।]\\s*", "i");
    if (lead.test(text)) return text.replace(lead, "");
  }
  return text;
}

function sameEquation(a, b) {
  return a.replace(/\s+/g, "").toLowerCase() === b.replace(/\s+/g, "").toLowerCase();
}

// "x = 3", "x = -2.5", "x = 8/3" or the same with the sides swapped.
function isSolved(text) {
  const compact = text.replace(/\s+/g, "").toLowerCase();
  const value = "[+-]?\\d+(?:\\.\\d+)?(?:/\\d+)?";
  return new RegExp(`^x=${value}$`).test(compact) || new RegExp(`^${value}=x$`).test(compact);
}

// The explanation of a check, in the language the server answered in: what
// the result plate shows and what is spoken (maths in words), plus the
// detailed version for More detail. The follow-up ("Now type the next step",
// "Try this step again" …) depends on the verdict and on whether the step
// solved the equation.
function describe(data, currentText) {
  const textLang = data.explanation?.lang || "en-IN";
  const concise = data.explanation?.concise || `The step is ${data.status}.`;
  const spokenConcise = data.explanation?.spoken?.concise || concise;
  const spokenStep = data.explanation?.spoken?.equation || currentText;
  const follow =
    data.status === "valid"
      ? isSolved(currentText) ? "SOLVED" : "NOW_TYPE"
      : data.status === "invalid" ? "TRY_AGAIN" : "CHANGE_STEP";
  const detailed = data.explanation?.detailed || concise;
  return {
    textLang,
    concise,
    message: `${concise} ${say(textLang, follow, { eq: currentText })}`,
    spoken: `${spokenConcise} ${say(textLang, follow, { eq: spokenStep })}`,
    detail: { display: detailed, spoken: data.explanation?.spoken?.detailed || detailed, lang: textLang },
  };
}

async function postJson(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  let data;
  try {
    data = await response.json();
  } catch {
    throw new Error("The server returned an unreadable response.");
  }
  if (!response.ok) throw new Error(data.detail || "Request failed.");
  return data;
}

export default function CheckerView({ active, focusRequest, lang, mode, note, rate, onRate, onStarted, apiRef, shortcuts }) {
  const previousRef = useRef(null);
  const currentRef = useRef(null);
  const newProblemRef = useRef(null);
  const liveRef = useRef(null);
  const resultRef = useRef(null);
  const stepBoardRef = useRef(null);

  const [previous, setPrevious] = useState("");
  const [current, setCurrent] = useState("");
  const [locked, setLocked] = useState(false);
  const [checking, setChecking] = useState(false);
  const [history, setHistory] = useState([]); // correct steps, oldest first: {equation, note}
  const [result, setResult] = useState(null); // {status, word, text, lang, proof}
  const [json, setJson] = useState("");
  // What Repeat and More detail say: screen text, its maths-in-words version, and its language.
  const latest = useRef(null);
  const detail = useRef(null);
  const [canRepeat, setCanRepeat] = useState(false);
  const [canDetail, setCanDetail] = useState(false);
  // The last pair the server checked, so L can re-read its explanation in
  // the new language: { previous, current }.
  const lastCheck = useRef(null);
  const relocalizeRequest = useRef(0);
  const shownLang = useRef(lang);
  const [context, setContext] = useState(null);

  function describeCheck(data, text) {
    const told = describe(data, text);
    const metadata = {
      verification_verdict: data.status,
      operation_type: data.inference?.operation,
      mistake_category: data.mistake?.label,
    };
    if (told.textLang !== lang) metadata.translation_source = "english_fallback";
    const instance = lastCheck.current.instance;
    if (data.explanation?.concise) told.context = instance(lang, "quick", metadata, mode);
    if (data.explanation?.detailed) told.detail.context = instance(lang, "detailed", metadata, mode);
    setContext(told.context);
    return told;
  }

  if (apiRef) apiRef.current = { hasExplanation: () => Boolean(lastCheck.current) };

  // Typing a starting equation means the student has begun: from then on, L
  // no longer plays the welcome (App.jsx).
  useEffect(() => {
    if (previous.trim()) onStarted?.();
  }, [previous]); // eslint-disable-line react-hooks/exhaustive-deps

  // L changed the language after a check: check the same pair again in the
  // new language (the verdict cannot change) and read the explanation, after
  // the language's name, as one announcement. History, boxes and focus stay.
  useEffect(() => {
    if (lang === shownLang.current) return;
    shownLang.current = lang;
    setContext(null);
    const pair = lastCheck.current;
    if (!pair) return;
    const request = ++relocalizeRequest.current;
    const name = LANGUAGES.find((l) => l.code === lang)?.name || lang;
    (async () => {
      try {
        const data = await postJson("/api/check-step", {
          previous_equation: pair.previous,
          current_equation: pair.current,
          lang,
        });
        if (request !== relocalizeRequest.current || lastCheck.current !== pair) return;
        const told = describeCheck(data, pair.current);
        show(data.status, told.message, told.textLang);
        setJson(JSON.stringify(data, null, 2));
        detail.current = told.detail;
        setCanDetail(Boolean(told.detail.display));
        // On the Explorer tab the result changes language quietly: Repeat
        // reads it there later, and the Explorer does the talking now.
        if (active) announce(`${name}. ${told.message}`, `${name}. ${told.spoken}`, told.textLang, told.context);
        else latest.current = { display: told.message, spoken: told.spoken, lang: told.textLang, context: told.context };
      } catch {
        if (request !== relocalizeRequest.current || !active) return;
        if (mode === "speech") speak(name, lang, "result");
        else writeLive(liveRef.current, name, lang);
      }
    })();
  }, [lang]); // eslint-disable-line react-hooks/exhaustive-deps

  // The cursor is in the first box from the start, and again on every Q:
  // the previous equation, or the step box once the problem is under way.
  useLayoutEffect(() => {
    if (!active) return;
    const target = locked ? currentRef.current : previousRef.current;
    target?.focus();
  }, [active, focusRequest]); // eslint-disable-line react-hooks/exhaustive-deps

  // Bring a new verdict on screen without moving the cursor out of its box:
  // the step board goes to the top, with the buttons and the verdict below it.
  useEffect(() => {
    if (result && active) stepBoardRef.current?.scrollIntoView({ block: "start" });
  }, [result]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (liveRef.current) liveRef.current.setAttribute("aria-live", mode === "screen-reader" ? "polite" : "off");
  }, [mode]);

  function announce(display, spoken = display, textLang = "en-IN", instance = null) {
    if (!display) return;
    latest.current = { display, spoken: spoken || display, lang: textLang, context: instance };
    setCanRepeat(true);
    if (instance) {
      setContext(instance);
      instance.speech_provider = mode === "screen-reader" ? "screen_reader" : null;
    }
    if (mode === "speech") speakResult(spoken || display, textLang, (provider) => {
      if (instance) instance.speech_provider = provider;
    });
    else writeLive(liveRef.current, display, textLang);
  }

  function show(status, text, textLang, proof = "") {
    setResult({ status, word: statusWord(status, textLang), text: withoutVerdict(text, status, textLang), lang: textLang, proof });
  }

  function focusAndSelect(input) {
    input?.focus();
    input?.select();
  }

  function showResult(data, previousText, currentText) {
    // The whole announcement is in the explanation's language: English when
    // the server had no complete translation.
    const told = describeCheck(data, currentText);

    // Move focus before announcing: focusing an input cancels page speech.
    if (data.status === "valid") {
      setHistory((steps) => {
        const last = steps[steps.length - 1];
        const base = !last || !sameEquation(last.equation, previousText) ? [{ equation: previousText, note: "" }] : steps;
        return [...base, { equation: currentText, note: told.concise }];
      });
      setPrevious(currentText);
      setCurrent("");
      if (isSolved(currentText)) newProblemRef.current?.focus();
      else currentRef.current?.focus();
    } else {
      focusAndSelect(currentRef.current);
    }
    show(data.status, told.message, told.textLang);
    setJson(JSON.stringify(data, null, 2));
    detail.current = told.detail;
    setCanDetail(Boolean(told.detail.display));
    announce(told.message, told.spoken, told.textLang, told.context);
  }

  async function onSubmit(event) {
    event.preventDefault();
    // Only a successful check sets this again: a blank box or a failed check
    // shows its own message, which L must not swap for an older explanation.
    lastCheck.current = null;
    setContext(null);
    detail.current = null;
    setCanDetail(false);
    const previousText = previous.trim();
    const currentText = current.trim();
    if (!previousText || !currentText) {
      const message = say(lang, previousText ? "TYPE_NEXT" : "TYPE_PREVIOUS");
      show("error", message, lang);
      (previousText ? currentRef : previousRef).current?.focus();
      announce(message, message, lang);
      return;
    }
    setChecking(true);
    cancelSpeech();
    show("checking", say(lang, "CHECKING"), lang);
    setJson("");
    try {
      const data = await postJson("/api/check-step", {
        previous_equation: previousText,
        current_equation: currentText,
        lang,
      });
      setLocked(true);
      lastCheck.current = { previous: previousText, current: currentText, instance: explanationSet("step_checker") };
      showResult(data, previousText, currentText);
    } catch (error) {
      // Parse errors come back in the chosen language; a network error or an
      // old server answers in English, and then the whole message is English.
      const errorLang = CheckerLanguage().languageOf(error.message, lang);
      show("error", say(errorLang, "CHECK_FAILED_STATUS", { error: error.message }), errorLang);
      setJson(JSON.stringify({ error: error.message }, null, 2));
      detail.current = null;
      setCanDetail(false);
      focusAndSelect(/previous|पिछला|ಹಿಂದಿನ/i.test(error.message) ? previousRef.current : currentRef.current);
      const message = say(errorLang, "CHECK_FAILED", { error: error.message });
      announce(message, message, errorLang);
    } finally {
      setChecking(false);
    }
  }

  function startNewProblem() {
    cancelSpeech();
    setContext(null);
    lastCheck.current = null;
    setHistory([]);
    setLocked(false);
    setPrevious("");
    setCurrent("");
    setJson("");
    detail.current = null;
    setCanDetail(false);
    const message = say(lang, "NEW_PROBLEM");
    show("idle", message, lang);
    previousRef.current?.focus();
    announce(message, message, lang);
  }

  // Enter in the previous equation moves on to the step box while it is empty.
  function onPreviousKey(event) {
    if (event.key === "Enter" && !current.trim()) {
      event.preventDefault();
      currentRef.current?.focus();
    }
  }

  function repeat() {
    const l = latest.current;
    if (l) announce(l.display, l.spoken, l.lang, l.context);
  }

  function moreDetail() {
    const d = detail.current;
    if (d) announce(d.display, d.spoken, d.lang, d.context);
  }

  const draft = say(lang, "DRAFT");
  const t = (key) => ui(lang, key);
  const verdict = result && ["valid", "invalid", "unknown", "error"].includes(result.status);

  return (
    <main className="view" hidden={!active} aria-labelledby="checker-title">
      <h1 id="checker-title" lang={lang}>
        {t("checkTitle")}
      </h1>
      <p id="checker-help" className="lede" lang={lang}>
        {t("checkLede")}
      </p>
      {draft ? (
        <p className="draft" lang={lang}>
          {draft}
        </p>
      ) : null}

      <form className="check-form" onSubmit={onSubmit} noValidate>
        <div className="board">
          <label htmlFor="previous-equation" lang={lang}>
            {t("previous")}
          </label>
          <input
            ref={previousRef}
            id="previous-equation"
            className="maths-field"
            type="text"
            autoComplete="off"
            spellCheck="false"
            value={previous}
            readOnly={locked}
            onChange={(e) => setPrevious(e.target.value)}
            onKeyDown={onPreviousKey}
            onFocus={cancelSpeech}
            aria-describedby={locked ? "previous-locked" : "checker-help"}
          />
          {locked ? (
            <p id="previous-locked" className="board-note" lang={lang}>
              {t("locked")}
            </p>
          ) : null}
        </div>

        <div className="board" ref={stepBoardRef}>
          <label htmlFor="current-equation" lang={lang}>
            {t("next")}
          </label>
          <input
            ref={currentRef}
            id="current-equation"
            className="maths-field"
            type="text"
            autoComplete="off"
            spellCheck="false"
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            onFocus={cancelSpeech}
          />
        </div>

        <div className="actions">
          <button type="submit" className="button primary" disabled={checking} lang={lang}>
            {checking ? t("checking") : t("check")}
            <Icon name="enter" className="icon button-icon" />
          </button>
          <button ref={newProblemRef} type="button" className="button secondary" onClick={startNewProblem} lang={lang}>
            {t("newProblem")}
          </button>
        </div>
      </form>

      <div ref={liveRef} className="sr-only" aria-live="off" aria-atomic="true" />

      {result ? (
        <section ref={resultRef} className="result" data-status={result.status} aria-label={t("resultLabel")}>
          {verdict ? (
            <p className="result-word" lang={result.lang}>
              <Icon name={ICONS[result.status]} className="icon result-icon" />
              {result.word}
            </p>
          ) : null}
          <p className="result-text" lang={result.lang}>
            {result.text}
          </p>
        </section>
      ) : (
        <p className="result result-idle" lang={lang}>
          {t("idle")}
        </p>
      )}

      <div className="speech-controls" role="group" aria-label={t("hearAgain")} lang={lang}>
        {canRepeat ? (
          <button type="button" className="button small" onClick={repeat}>
            {t("repeat")}
          </button>
        ) : null}
        {canDetail ? (
          <button type="button" className="button small" onClick={moreDetail}>
            {t("detail")}
          </button>
        ) : null}
        {active && <Feedback key={lang} context={context?.language === lang ? context : null}
          lang={lang} mode={mode} shortcuts={shortcuts} />}
        {mode === "speech" ? (
          <>
            <button type="button" className="button small" onClick={cancelSpeech}>
              {t("stop")}
            </button>
            <label className="rate">
              {t("speed")}
              <select value={rate} onChange={(e) => onRate(Number(e.target.value))}>
                <option value="0.75">{t("slow")}</option>
                <option value="1">{t("normal")}</option>
                <option value="1.25">{t("fast")}</option>
                <option value="1.5">{t("fastest")}</option>
              </select>
            </label>
          </>
        ) : null}
      </div>
      {note && mode === "speech" ? (
        <p className={note.error ? "voice-note error" : "voice-note"} lang={lang}>
          {noteText(lang, note)}
        </p>
      ) : null}

      <section className="history" aria-labelledby="history-title">
        <h2 id="history-title" lang={lang}>
          {t("history")}
        </h2>
        {history.length ? (
          <ol>
            {history.map((step, i) => (
              <li key={i}>
                <span className="history-eq">{step.equation}</span>
                <span className="history-note">{i === 0 ? t("starting") : step.note}</span>
              </li>
            ))}
          </ol>
        ) : (
          <p className="empty" lang={lang}>
            {t("historyEmpty")}
          </p>
        )}
      </section>

      {DEBUG ? (
        <details className="technical">
          <summary>Technical details</summary>
          <pre tabIndex={0} aria-label="Full step response details">
            {json || "Nothing checked yet."}
          </pre>
        </details>
      ) : null}
    </main>
  );
}
