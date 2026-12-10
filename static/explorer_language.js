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

  // The page's own keys, appended to the visible key list of the explorer.
  // They work everywhere in the app, including inside the tree.
  var EXTRA_HELP = [
    ["L", "change the language and hear its name"],
    ["Q", "go to the step checker"],
    ["E", "go to the explorer"],
  ];

  var packs = {
    "en-IN": {
      NAME: "English",
      LANGUAGE_KEYS: "L: change the language. Q: go to the step checker. E: go to the explorer.",
    },
    "hi-IN": {
      NAME: "हिन्दी",
      OPEN: "समीकरण अन्वेषक।",
      GUIDE: "हर भाग बारी-बारी से सुनने के लिए नीचे का तीर दबाएँ, और पीछे जाने के लिए ऊपर का तीर। चुने हुए भाग की व्याख्या के लिए I दबाएँ, और सभी कुंजियों के लिए प्रश्नचिह्न।",
      HELP: "समीकरण अन्वेषक की कुंजियाँ। ऊपर का तीर: पढ़ने के क्रम में पिछला भाग। नीचे का तीर: पढ़ने के क्रम में अगला भाग। स्पेस: यह भाग सुनें। I: विस्तृत व्याख्या। C: यह भाग बाकी समीकरण से कैसे जुड़ा है। R: पूरा समीकरण फिर से। Home: पूरे समीकरण पर लौटें। प्रश्नचिह्न: ये कुंजियाँ फिर से। Escape: अन्वेषक से बाहर। L: भाषा बदलें। Q: चरण जाँचक। E: अन्वेषक।",
      NO_PARENT: "यह पूरा समीकरण है। इससे बड़ा कोई भाग नहीं है।",
      AT_ROOT: "आप पहले से पूरे समीकरण पर हैं।",
      START: "यह पूरा समीकरण है, पहला भाग।",
      END: "यह समीकरण का अंतिम भाग है।",
      LEFT: "अन्वेषक बंद हुआ।",
      LEAF: "{name} के अंदर कोई और भाग नहीं है।",
      MISSING_DETAILED: "{name} की कोई विस्तृत व्याख्या नहीं है।",
      MISSING_CONTEXT: "{name} का कोई संदर्भ नहीं है।",
    },
    "kn-IN": {
      NAME: "ಕನ್ನಡ",
      OPEN: "ಸಮೀಕರಣ ಅನ್ವೇಷಕ.",
      GUIDE: "ಪ್ರತಿ ಭಾಗವನ್ನು ಕ್ರಮವಾಗಿ ಕೇಳಲು ಕೆಳಗಿನ ಬಾಣ ಒತ್ತಿ, ಹಿಂದೆ ಹೋಗಲು ಮೇಲಿನ ಬಾಣ ಒತ್ತಿ. ಆಯ್ದ ಭಾಗದ ವಿವರಣೆಗೆ I ಒತ್ತಿ; ಎಲ್ಲಾ ಕೀಲಿಗಳಿಗೆ ಪ್ರಶ್ನಾರ್ಥಕ ಚಿಹ್ನೆ ಒತ್ತಿ.",
      HELP: "ಸಮೀಕರಣ ಅನ್ವೇಷಕದ ಕೀಲಿಗಳು. ಮೇಲಿನ ಬಾಣ: ಓದುವ ಕ್ರಮದಲ್ಲಿ ಹಿಂದಿನ ಭಾಗ. ಕೆಳಗಿನ ಬಾಣ: ಓದುವ ಕ್ರಮದಲ್ಲಿ ಮುಂದಿನ ಭಾಗ. ಸ್ಪೇಸ್: ಈ ಭಾಗವನ್ನು ಕೇಳಿ. I: ವಿವರವಾದ ವಿವರಣೆ. C: ಈ ಭಾಗ ಉಳಿದ ಸಮೀಕರಣದೊಂದಿಗೆ ಹೇಗೆ ಸೇರಿದೆ. R: ಸಂಪೂರ್ಣ ಸಮೀಕರಣ ಮತ್ತೆ. Home: ಸಂಪೂರ್ಣ ಸಮೀಕರಣಕ್ಕೆ ಹಿಂತಿರುಗಿ. ಪ್ರಶ್ನಾರ್ಥಕ ಚಿಹ್ನೆ: ಈ ಕೀಲಿಗಳು ಮತ್ತೆ. Escape: ಅನ್ವೇಷಕದಿಂದ ಹೊರಗೆ. L: ಭಾಷೆ ಬದಲಿಸಿ. Q: ಹಂತ ಪರೀಕ್ಷಕ. E: ಅನ್ವೇಷಕ.",
      NO_PARENT: "ಇದು ಸಂಪೂರ್ಣ ಸಮೀಕರಣ. ಇದಕ್ಕಿಂತ ದೊಡ್ಡ ಭಾಗ ಇಲ್ಲ.",
      AT_ROOT: "ನೀವು ಈಗಾಗಲೇ ಸಂಪೂರ್ಣ ಸಮೀಕರಣದಲ್ಲಿದ್ದೀರಿ.",
      START: "ಇದು ಸಂಪೂರ್ಣ ಸಮೀಕರಣ, ಮೊದಲ ಭಾಗ.",
      END: "ಇದು ಸಮೀಕರಣದ ಕೊನೆಯ ಭಾಗ.",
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
      " Press Down to hear each part in turn, and Up to go back." +
      " Press I to hear what the selected part does. Press question mark for all keys.";
  }

  var api = {
    LANGUAGES: LANGUAGES,
    EXTRA_HELP: EXTRA_HELP,
    packs: packs,
    message: message,
    announce: announce,
    name: name,
    opening: opening,
  };
  root.ExplorerLanguage = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
