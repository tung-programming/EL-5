// getRandomValues also works when the class server uses plain HTTP on a LAN.
function randomId() {
  const bytes = crypto.getRandomValues(new Uint8Array(16));
  bytes[6] = (bytes[6] & 15) | 64;
  bytes[8] = (bytes[8] & 63) | 128;
  return Array.from(bytes, (byte, i) =>
    ([4, 6, 8, 10].includes(i) ? "-" : "") + byte.toString(16).padStart(2, "0")
  ).join("");
}

const session = randomId();

// One collection per check or parsed tree. Revisiting a description reuses
// its ID, even after a language round trip. Never send text or operands.
export function explanationSet(feature) {
  const instances = new Map();
  return (language, type, metadata, mode) => {
    const key = [language, metadata.explorer_node_id, type].join("|");
    if (!instances.has(key)) {
      instances.set(key, {
        explanation_id: randomId(),
        feedback_id: randomId(),
        anonymous_session_id: session,
        feature, language, explanation_type: type,
        translation_source: language === "en-IN" ? "original" : "catalogue",
        ...metadata,
      });
    }
    const context = instances.get(key);
    context.speech_provider = mode === "screen-reader" ? "screen_reader" : null;
    return context;
  };
}

export function editable(target) {
  return target?.isContentEditable || target?.closest?.(
    'input, textarea, select, [role="textbox"], [role="searchbox"], [role="combobox"], [role="spinbutton"]'
  );
}

export async function submitFeedback(context, rating, signal) {
  const response = await fetch("/api/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...context, rating }),
    signal,
  });
  if (!response.ok) throw new Error("Feedback unavailable");
  const result = await response.json();
  if (result.duplicate === true) return "feedbackDuplicate";
  if (result.success !== true) throw new Error("Feedback unconfirmed");
  return "feedbackSaved";
}
