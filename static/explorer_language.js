/* Explorer messages in English, Hindi and Kannada.
 *
 * The equation text (spoken_quick / spoken_detailed / spoken_context) comes from
 * the server in the chosen language: POST /api/parse-expression with "lang"
 * (engine/explore_i18n.py). This file holds only the fixed messages the keyboard
 * module announces (help, boundaries, exit, missing text) and the opening
 * announcement. Messages are looked up by the id the keyboard module attaches to
 * them (result.announceKey), never by matching English wording.
 * See docs/explorer_audit.md (B9, C1, C3).
 */
(function (root) {
  "use strict";

  var LANGUAGES = ["en-IN", "hi-IN", "kn-IN"];
  var KEYS = { e: "en-IN", h: "hi-IN", k: "kn-IN" };

  // The page's own keys, appended to the visible key list of the explorer.
  var EXTRA_HELP = [
    ["E", "switch the explorer to English"],
    ["H", "switch the explorer to Hindi"],
    ["K", "switch the explorer to Kannada"],
  ];

  var packs = {
    "en-IN": {
      NAME: "English",
      LANGUAGE_KEYS: "E: English. H: Hindi. K: Kannada.",
    },
    "hi-IN": {
      NAME: "हिन्दी",
      OPEN: "समीकरण अन्वेषक।",
      GUIDE: "बायाँ पक्ष सुनने के लिए नीचे का तीर दबाएँ, फिर दायाँ पक्ष सुनने के लिए दायाँ तीर। चुने हुए भाग की व्याख्या के लिए I दबाएँ, और सभी कुंजियों के लिए प्रश्नचिह्न।",
      HELP: "समीकरण अन्वेषक की कुंजियाँ। ऊपर का तीर: बड़ा भाग। नीचे का तीर: अंदर का पहला भाग। बायाँ और दायाँ तीर: पिछला और अगला भाग। स्पेस: यह भाग सुनें। I: विस्तृत व्याख्या। C: यह भाग बाकी समीकरण से कैसे जुड़ा है। R: पूरा समीकरण फिर से। Home: पूरे समीकरण पर लौटें। प्रश्नचिह्न: ये कुंजियाँ फिर से। Escape: अन्वेषक से बाहर। E अंग्रेज़ी, H हिन्दी, K कन्नड़।",
      NO_PARENT: "यह पूरा समीकरण है। इससे बड़ा कोई भाग नहीं है।",
      FIRST: "यह इस स्तर का पहला भाग है।",
      LAST: "यह इस स्तर का अंतिम भाग है।",
      ONLY: "यह इस स्तर का एकमात्र भाग है।",
      AT_ROOT: "आप पहले से पूरे समीकरण पर हैं।",
      LEFT: "अन्वेषक बंद हुआ।",
      LEAF: "{name} के अंदर कोई और भाग नहीं है।",
      MISSING_DETAILED: "{name} की कोई विस्तृत व्याख्या नहीं है।",
      MISSING_CONTEXT: "{name} का कोई संदर्भ नहीं है।",
    },
    "kn-IN": {
      NAME: "ಕನ್ನಡ",
      OPEN: "ಸಮೀಕರಣ ಅನ್ವೇಷಕ.",
      GUIDE: "ಎಡಭಾಗ ಕೇಳಲು ಕೆಳಗಿನ ಬಾಣ ಒತ್ತಿ, ನಂತರ ಬಲಭಾಗಕ್ಕೆ ಬಲ ಬಾಣ ಒತ್ತಿ. ಆಯ್ದ ಭಾಗದ ವಿವರಣೆಗೆ I ಒತ್ತಿ; ಎಲ್ಲಾ ಕೀಲಿಗಳಿಗೆ ಪ್ರಶ್ನಾರ್ಥಕ ಚಿಹ್ನೆ ಒತ್ತಿ.",
      HELP: "ಸಮೀಕರಣ ಅನ್ವೇಷಕದ ಕೀಲಿಗಳು. ಮೇಲಿನ ಬಾಣ: ದೊಡ್ಡ ಭಾಗ. ಕೆಳಗಿನ ಬಾಣ: ಒಳಗಿನ ಮೊದಲ ಭಾಗ. ಎಡ ಮತ್ತು ಬಲ ಬಾಣ: ಹಿಂದಿನ ಮತ್ತು ಮುಂದಿನ ಭಾಗ. ಸ್ಪೇಸ್: ಈ ಭಾಗವನ್ನು ಕೇಳಿ. I: ವಿವರವಾದ ವಿವರಣೆ. C: ಈ ಭಾಗ ಉಳಿದ ಸಮೀಕರಣದೊಂದಿಗೆ ಹೇಗೆ ಸೇರಿದೆ. R: ಸಂಪೂರ್ಣ ಸಮೀಕರಣ ಮತ್ತೆ. Home: ಸಂಪೂರ್ಣ ಸಮೀಕರಣಕ್ಕೆ ಹಿಂತಿರುಗಿ. ಪ್ರಶ್ನಾರ್ಥಕ ಚಿಹ್ನೆ: ಈ ಕೀಲಿಗಳು ಮತ್ತೆ. Escape: ಅನ್ವೇಷಕದಿಂದ ಹೊರಗೆ. E ಇಂಗ್ಲಿಷ್, H ಹಿಂದಿ, K ಕನ್ನಡ.",
      NO_PARENT: "ಇದು ಸಂಪೂರ್ಣ ಸಮೀಕರಣ. ಇದಕ್ಕಿಂತ ದೊಡ್ಡ ಭಾಗ ಇಲ್ಲ.",
      FIRST: "ಇದು ಈ ಹಂತದ ಮೊದಲ ಭಾಗ.",
      LAST: "ಇದು ಈ ಹಂತದ ಕೊನೆಯ ಭಾಗ.",
      ONLY: "ಈ ಹಂತದಲ್ಲಿ ಇದೊಂದೇ ಭಾಗ.",
      AT_ROOT: "ನೀವು ಈಗಾಗಲೇ ಸಂಪೂರ್ಣ ಸಮೀಕರಣದಲ್ಲಿದ್ದೀರಿ.",
      LEFT: "ಅನ್ವೇಷಕ ಮುಚ್ಚಿದೆ.",
      LEAF: "{name} ಒಳಗೆ ಬೇರೆ ಯಾವುದೇ ಭಾಗ ಇಲ್ಲ.",
      MISSING_DETAILED: "{name} ಎಂಬುದಕ್ಕೆ ವಿವರವಾದ ವಿವರಣೆ ಇಲ್ಲ.",
      MISSING_CONTEXT: "{name} ಎಂಬುದಕ್ಕೆ ಸಂದರ್ಭ ಇಲ್ಲ.",
    },
  };

  function fill(pattern, values) {
    return pattern.replace(/\{(\w+)\}/g, function (_, key) {
      return values && values[key] != null ? String(values[key]) : "";
    });
  }

  /** The translated message `id` in `lang`, or null when there is none. */
  function message(lang, id, values) {
    var pack = packs[lang];
    return pack && typeof pack[id] === "string" ? fill(pack[id], values) : null;
  }

  /** The text to announce for a keyboard-module message in `lang`. `key` is the
   *  result's announceKey ({id, name}) or null for the node's own text. */
  function announce(lang, text, key) {
    if (!key) return text;
    if (lang === "en-IN" || !packs[lang]) {
      return key.id === "HELP" ? text + " " + packs["en-IN"].LANGUAGE_KEYS : text;
    }
    return message(lang, key.id, key) || text;
  }

  function name(lang) {
    return (packs[lang] || packs["en-IN"]).NAME;
  }

  function languageForKey(key) {
    return typeof key === "string" && key.length === 1 ? KEYS[key.toLowerCase()] || null : null;
  }

  /** Opening announcement. Hindi and Kannada: the whole equation (the root's
   *  detailed text, already in that language) and how to start. */
  function opening(tree, lang) {
    if (lang !== "en-IN" && packs[lang]) {
      var p = packs[lang];
      return [p.OPEN, tree.spoken_detailed, p.GUIDE].filter(Boolean).join(" ");
    }
    var left = tree.children[0];
    var right = tree.children[1];
    var group = left.type === "Mul" ? left.children.findIndex(function (n) { return n.type === "Group"; }) : -1;
    var explanation = left.spoken_detailed;
    if (group >= 0 && left.children[1 - group].value != null) {
      var inner = left.children[group].children[0];
      var factor = left.children[1 - group];
      explanation = "Start inside the brackets. " + inner.spoken_detailed +
        " The whole bracketed value is multiplied by " + (factor.value || factor.spoken_quick) + ".";
    }
    return "You are at the whole equation. " + explanation +
      " The equals sign tells us both sides have the same value. " +
      (right.value != null ? "Here the right side is " + right.value + "." : right.spoken_detailed) +
      " Press Down to explore the left side, then Right for the other side." +
      " Press I to hear what the selected part does. Press question mark for all keys.";
  }

  var api = {
    LANGUAGES: LANGUAGES,
    EXTRA_HELP: EXTRA_HELP,
    packs: packs,
    message: message,
    announce: announce,
    name: name,
    languageForKey: languageForKey,
    opening: opening,
  };
  root.ExplorerLanguage = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
