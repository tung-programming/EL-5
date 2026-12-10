/* Step-checker page messages in English, Hindi and Kannada.
 *
 * The explanation itself comes from the server in the chosen language
 * (POST /api/check-step with "lang", engine/explain_i18n.py); its
 * explanation.lang says which language it is actually in. This file holds only
 * the page's own sentences around it ("Try this step again", status words...).
 * A result is announced wholly in explanation.lang, so these messages follow
 * it: never a Hindi explanation with an English sentence after it.
 *
 * Hindi and Kannada are DRAFTS, not yet reviewed by a native speaker
 * (docs/checker_i18n.md). The page shows the DRAFT note while they are used.
 * Visible labels and buttons stay English for now (docs/language_audit.md, L3).
 */
(function (root) {
  "use strict";

  var LANGUAGES = ["en-IN", "hi-IN", "kn-IN"];
  var SCRIPT = { "hi-IN": /[ऀ-ॿ]/, "kn-IN": /[ಀ-೿]/ };

  var packs = {
    "en-IN": {
      NAME: "English",
      STATUS_valid: "VALID",
      STATUS_invalid: "INVALID",
      STATUS_unknown: "UNKNOWN",
      NOW_TYPE: "Now type the step after {eq}.",
      SOLVED: "You solved it: {eq}. Select Start a new problem to try another one.",
      TRY_AGAIN: "Try this step again.",
      CHANGE_STEP: "You can change the step and check it again.",
      NEW_PROBLEM: "New problem. Type the starting equation, then your first step.",
      TYPE_NEXT: "Type your next step first.",
      TYPE_PREVIOUS: "Type the previous equation first.",
      CHECKING: "Checking the step…",
      CHECK_FAILED_STATUS: "Could not check the step: {error}",
      CHECK_FAILED: "Could not check the step. {error}",
      DRAFT: "",
    },
    "hi-IN": {
      NAME: "हिन्दी",
      STATUS_valid: "सही",
      STATUS_invalid: "गलत",
      STATUS_unknown: "अनिश्चित",
      NOW_TYPE: "अब {eq} के बाद का चरण लिखें।",
      SOLVED: "आपने इसे हल कर लिया: {eq}। दूसरा सवाल करने के लिए नया सवाल शुरू करने वाला बटन चुनें।",
      TRY_AGAIN: "यह चरण फिर से कोशिश करें।",
      CHANGE_STEP: "आप चरण बदलकर फिर से जाँच सकते हैं।",
      NEW_PROBLEM: "नया सवाल। पहला समीकरण लिखें, फिर अपना पहला चरण।",
      TYPE_NEXT: "पहले अपना अगला चरण लिखें।",
      TYPE_PREVIOUS: "पहले पिछला समीकरण लिखें।",
      CHECKING: "चरण जाँचा जा रहा है…",
      CHECK_FAILED_STATUS: "चरण जाँचा नहीं जा सका: {error}",
      CHECK_FAILED: "चरण जाँचा नहीं जा सका। {error}",
      DRAFT: "हिन्दी अनुवाद अभी मसौदा है; किसी हिन्दी भाषी समीक्षक ने इसकी जाँच नहीं की है।",
    },
    "kn-IN": {
      NAME: "ಕನ್ನಡ",
      STATUS_valid: "ಸರಿ",
      STATUS_invalid: "ತಪ್ಪು",
      STATUS_unknown: "ಅನಿಶ್ಚಿತ",
      NOW_TYPE: "ಈಗ {eq} ನಂತರದ ಹಂತವನ್ನು ಟೈಪ್ ಮಾಡಿ.",
      SOLVED: "ನೀವು ಇದನ್ನು ಬಿಡಿಸಿದ್ದೀರಿ: {eq}. ಇನ್ನೊಂದು ಲೆಕ್ಕಕ್ಕಾಗಿ ಹೊಸ ಲೆಕ್ಕ ಪ್ರಾರಂಭಿಸುವ ಬಟನ್ ಆಯ್ಕೆಮಾಡಿ.",
      TRY_AGAIN: "ಈ ಹಂತವನ್ನು ಮತ್ತೊಮ್ಮೆ ಪ್ರಯತ್ನಿಸಿ.",
      CHANGE_STEP: "ನೀವು ಹಂತವನ್ನು ಬದಲಿಸಿ ಮತ್ತೆ ಪರಿಶೀಲಿಸಬಹುದು.",
      NEW_PROBLEM: "ಹೊಸ ಲೆಕ್ಕ. ಮೊದಲ ಸಮೀಕರಣವನ್ನು, ನಂತರ ನಿಮ್ಮ ಮೊದಲ ಹಂತವನ್ನು ಟೈಪ್ ಮಾಡಿ.",
      TYPE_NEXT: "ಮೊದಲು ನಿಮ್ಮ ಮುಂದಿನ ಹಂತವನ್ನು ಟೈಪ್ ಮಾಡಿ.",
      TYPE_PREVIOUS: "ಮೊದಲು ಹಿಂದಿನ ಸಮೀಕರಣವನ್ನು ಟೈಪ್ ಮಾಡಿ.",
      CHECKING: "ಹಂತವನ್ನು ಪರಿಶೀಲಿಸಲಾಗುತ್ತಿದೆ…",
      CHECK_FAILED_STATUS: "ಹಂತವನ್ನು ಪರಿಶೀಲಿಸಲು ಆಗಲಿಲ್ಲ: {error}",
      CHECK_FAILED: "ಹಂತವನ್ನು ಪರಿಶೀಲಿಸಲು ಆಗಲಿಲ್ಲ. {error}",
      DRAFT: "ಕನ್ನಡ ಅನುವಾದ ಇನ್ನೂ ಕರಡು; ಕನ್ನಡ ಭಾಷಿಕ ಪರಿಶೀಲಕರು ಇದನ್ನು ಇನ್ನೂ ಪರಿಶೀಲಿಸಿಲ್ಲ.",
    },
  };

  function supported(lang) {
    return LANGUAGES.indexOf(lang) >= 0 ? lang : "en-IN";
  }

  // A page message in `lang`, with {name} values filled in. A missing message
  // is English, so the caller should announce it with lang "en-IN".
  function message(lang, id, values) {
    var pack = packs[supported(lang)];
    var text = pack[id] != null ? pack[id] : packs["en-IN"][id];
    if (text == null) return "";
    return text.replace(/\{(\w+)\}/g, function (whole, name) {
      return values && values[name] != null ? String(values[name]) : whole;
    });
  }

  // The language a server message is in: `wanted` when it is written in that
  // language's script, else English (a network error, an old server).
  function languageOf(text, wanted) {
    var lang = supported(wanted);
    if (lang === "en-IN") return lang;
    return SCRIPT[lang].test(String(text || "")) ? lang : "en-IN";
  }

  function name(lang) {
    return packs[supported(lang)].NAME;
  }

  var api = {
    LANGUAGES: LANGUAGES,
    packs: packs,
    message: message,
    languageOf: languageOf,
    name: name,
  };
  root.CheckerLanguage = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
