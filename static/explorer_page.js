/* Page helpers for the explorer: choosing a speech voice and deciding when the
 * X key opens the explorer. Pure functions, so they can be tested without a
 * browser (tests/js/explorer_page.test.js).
 * See docs/explorer_audit.md (A1, A2, A3, A4, A6, D1).
 */
(function (root) {
  "use strict";

  function normaliseLang(lang) {
    return String(lang || "").replace(/_/g, "-").toLowerCase();
  }

  /**
   * The best browser voice for `lang`, or null. An exact match (hi-IN) beats a
   * match on the language alone (hi), and a voice on this computer beats a
   * network voice: network voices such as "Google हिन्दी" can stop part-way
   * through long text.
   */
  function pickVoice(voices, lang) {
    var want = normaliseLang(lang);
    var primary = want.split("-")[0];
    var best = null;
    var bestRank = Infinity;
    Array.prototype.forEach.call(voices || [], function (voice) {
      var have = normaliseLang(voice && voice.lang);
      var rank;
      if (have === want) rank = 0;
      else if (have.split("-")[0] === primary && primary) rank = 2;
      else return;
      if (voice.localService === false) rank += 1;
      if (rank < bestRank) {
        best = voice;
        bestRank = rank;
      }
    });
    return best;
  }

  /**
   * Resolve with the browser's voices. Chrome returns an empty list until it
   * fires "voiceschanged", which can come a moment after the page loads (A1).
   * Resolves after `timeoutMs` at the latest, with whatever is there by then.
   */
  function waitForVoices(synth, timeoutMs) {
    if (!synth || typeof synth.getVoices !== "function") return Promise.resolve([]);
    var now = synth.getVoices() || [];
    if (now.length) return Promise.resolve(now);
    return new Promise(function (resolve) {
      var done = false;
      var timer = null;
      function finish() {
        if (done) return;
        done = true;
        clearTimeout(timer);
        if (typeof synth.removeEventListener === "function") {
          synth.removeEventListener("voiceschanged", finish);
        }
        resolve(synth.getVoices() || []);
      }
      timer = setTimeout(finish, timeoutMs == null ? 1500 : timeoutMs);
      if (typeof synth.addEventListener === "function") {
        synth.addEventListener("voiceschanged", finish);
      }
    });
  }

  /**
   * Should this keydown open the explorer? options:
   *   enabled   the student has not turned the shortcut off (WCAG 2.1.4)
   *   explorer  the explorer's tree container: X inside it is ignored, so it
   *             never throws away the student's place (A4)
   *   allow     elements where X still works although they take keys, such as
   *             the explorer language menu (A3)
   */
  function isExploreShortcut(event, options) {
    options = options || {};
    if (!options.enabled || !event) return false;
    if (event.defaultPrevented || event.repeat || event.isComposing) return false;
    if (event.ctrlKey || event.altKey || event.metaKey) return false;
    if (typeof event.key !== "string" || event.key.toLowerCase() !== "x") return false;
    var target = event.target;
    if (!target) return true;
    var explorer = options.explorer;
    if (explorer && typeof explorer.contains === "function" && explorer.contains(target)) return false;
    if ((options.allow || []).indexOf(target) >= 0) return true;
    if (target.isContentEditable) return false;
    if (typeof target.closest === "function" &&
        target.closest("input, textarea, select, [role=textbox], [contenteditable]")) {
      return false;
    }
    return true;
  }

  var SCRIPT_LANGUAGES = [
    [/[\u0900-\u097f]/, "hi-IN"], // Devanagari
    [/[\u0c80-\u0cff]/, "kn-IN"], // Kannada
  ];

  /**
   * The language to speak `text` in. Text written in Hindi or Kannada script is
   * spoken in that language whatever `lang` says: an English voice skips the
   * script and reads only the digits and punctuation ("comma 2 3 comma I").
   */
  function speechLanguage(text, lang) {
    var wanted = lang || "en-IN";
    for (var i = 0; i < SCRIPT_LANGUAGES.length; i++) {
      var script = SCRIPT_LANGUAGES[i][0];
      var scriptLang = SCRIPT_LANGUAGES[i][1];
      if (script.test(String(text || ""))) {
        return normaliseLang(wanted) === normaliseLang(scriptLang) ? wanted : scriptLang;
      }
    }
    return wanted;
  }

  var api = {
    speechLanguage: speechLanguage,
    pickVoice: pickVoice,
    waitForVoices: waitForVoices,
    isExploreShortcut: isExploreShortcut,
  };
  root.ExplorerPage = api;
  if (typeof module === "object" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : this);
