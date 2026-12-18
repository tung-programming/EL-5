import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { editable, submitFeedback } from "../lib/feedback.js";
import { cancelSpeech, speakFeedback } from "../lib/speech.js";
import { ui } from "../lib/uiText.js";
import Keycap from "./Keycap.jsx";

const rated = new WeakSet();

function plainKey(event) {
  return !event.defaultPrevented && !event.repeat && !event.isComposing &&
    !event.nativeEvent?.isComposing && !event.ctrlKey && !event.altKey && !event.metaKey &&
    !editable(event.target);
}

export default function Feedback({ context, lang, mode, shortcuts }) {
  const dialog = useRef(null);
  const title = useRef(null);
  const current = useRef(null);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState(null);
  const [fallback, setFallback] = useState("");
  const t = (key) => ui(lang, key);
  const instructions = t(shortcuts ? "feedbackInstructions" : "feedbackTab");
  const prompt = t("feedbackQuestion") + " " + instructions;
  const reading = mode === "speech";

  function announce(text) {
    setFallback("");
    if (reading) speakFeedback(text, lang, () => setFallback(text));
    else cancelSpeech();
  }

  function notify(key) {
    const text = t(key);
    setMessage((prior) => ({ text, id: (prior?.id || 0) + 1 }));
    announce(text);
  }

  function open() {
    if (current.current) return;
    if (!context) return notify("feedbackMissing");
    if (rated.has(context)) return notify("feedbackDuplicate");
    current.current = { context, snapshot: Object.freeze({ ...context }), origin: document.activeElement };
    setMessage(null);
    setSaving(false);
    dialog.current.showModal();
    title.current.focus();
    announce(prompt);
  }

  useEffect(() => {
    function onKey(event) {
      if (shortcuts && event.key?.toLowerCase() === "a" && plainKey(event)) {
        event.preventDefault();
        open();
      }
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [context, lang, mode, shortcuts]);

  useLayoutEffect(() => {
    if (current.current) return;
    setMessage(null);
    setFallback("");
  }, [context]);

  useLayoutEffect(() => () => {
    const active = current.current;
    current.current = null;
    active?.request?.abort();
    if (active) cancelSpeech();
  }, []);

  function close(key) {
    const active = current.current;
    if (!active) return;
    current.current = null;
    active.request?.abort();
    dialog.current.close();
    if (active.origin?.isConnected) active.origin.focus();
    setSaving(false);
    // A dispatched write may already have committed before an abort arrives.
    notify(key || (active.request ? "feedbackUnconfirmed" : "feedbackCancelled"));
  }

  async function submit(rating) {
    const active = current.current;
    if (!active || active.request) return;
    const request = new AbortController();
    active.request = request;
    const timeout = window.setTimeout(() => request.abort(), 10000);
    title.current.focus();
    setSaving(true);
    setMessage({ text: t("feedbackSaving"), id: 0 });
    setFallback("");
    cancelSpeech();
    try {
      const result = await submitFeedback(active.snapshot, rating, request.signal);
      rated.add(active.context);
      if (current.current === active) close(result);
    } catch {
      if (current.current !== active) return;
      active.request = null;
      setSaving(false);
      notify("feedbackFailed");
    } finally {
      window.clearTimeout(timeout);
    }
  }

  function dialogKey(event) {
    event.stopPropagation();
    const key = event.key.toLowerCase();
    if (!plainKey(event)) {
      if (key === "escape" || (event.repeat && ["enter", " "].includes(key))) event.preventDefault();
      return;
    }
    if (key === "tab") {
      const buttons = [...dialog.current.querySelectorAll("button:enabled")];
      const index = buttons.indexOf(event.target);
      event.preventDefault();
      const next = index < 0 ? (event.shiftKey ? buttons.length - 1 : 0) : index + (event.shiftKey ? -1 : 1);
      buttons[(next + buttons.length) % buttons.length].focus();
    } else if (key === "escape") {
      event.preventDefault();
      close();
    } else if (shortcuts && (key === "u" || key === "d")) {
      event.preventDefault();
      submit(key === "u" ? "good" : "bad");
    }
  }

  // A native modal makes the background inert, including its live regions.
  // Keep a status region on each side, with only one announcement channel.
  function status(inside) {
    const visible = Boolean(current.current) === inside;
    return (
      <>
        <p className="feedback-status" lang={lang} aria-live={reading ? "off" : "polite"} aria-atomic="true">
          {visible && message && <span key={message.id}>{message.text}</span>}
        </p>
        <p className="feedback-status" lang={lang} aria-live="polite" aria-atomic="true">
          {visible && fallback && <>{t("feedbackNoAudio")} <span className="sr-only">{fallback}</span></>}
        </p>
      </>
    );
  }

  return (
    <>
      {context && (
        <button type="button" className="button small" aria-haspopup="dialog" lang={lang}
          aria-keyshortcuts={shortcuts ? "A" : undefined} onClick={open}>
          {t("giveFeedback")} {shortcuts && <Keycap>A</Keycap>}
        </button>
      )}
      {status(false)}
      <dialog ref={dialog} className="feedback" lang={lang} aria-modal="true"
        aria-labelledby="feedback-title" aria-describedby="feedback-question feedback-instructions"
        onKeyDown={dialogKey} onCancel={(event) => { event.preventDefault(); close(); }}>
        <h2 id="feedback-title" ref={title} tabIndex={-1}>{t("feedbackTitle")}</h2>
        <p id="feedback-question">{t("feedbackQuestion")}</p>
        <p id="feedback-instructions" className="sr-only">{instructions}</p>
        {[["U", "good", "feedbackGood"], ["D", "bad", "feedbackBad"]].map(([key, rating, label]) => (
          <button type="button" className="button rating" key={key} disabled={saving}
            aria-keyshortcuts={shortcuts ? key : undefined} onClick={() => submit(rating)}>
            {shortcuts && <Keycap>{key}</Keycap>} <span>{t(label)}</span>
          </button>
        ))}
        <div className="feedback-footer">
          <p>{t("feedbackEscape")}</p>
          <button type="button" className="button small" aria-keyshortcuts="Escape" onClick={() => close()}>
            <Keycap>Esc</Keycap> {t("feedbackCancel")}
          </button>
        </div>
        {status(true)}
      </dialog>
    </>
  );
}
