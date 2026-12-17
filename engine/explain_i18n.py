"""Hindi and Kannada text for the step checker (docs/language_audit.md §5, steps 2 and 4).

engine/explain.py decides what to say as catalog keys with values; this module
holds the Hindi ("hi-IN") and Kannada ("kn-IN") sentence for each key, the
words used for maths inside them, and the parser's error messages.

Rules for the tables below:
- Every sentence is whole. Sides and operations are in the key, never filled
  in, because both languages put the verb last and the postposition changes
  with the verb (से घटाया / में जोड़ा; ಎಡಭಾಗದಿಂದ ಕಳೆ / ಎಡಭಾಗಕ್ಕೆ ಕೂಡಿಸು).
- Placeholders are numbers and maths only, and each translation has exactly
  the placeholders of its English sentence (tests/test_explain_i18n.py).
- Kannada: no case ending glued to a digit or placeholder. Use "{n} ಎಂಬುದನ್ನು",
  "{n} ಎಂಬುದರಿಂದ", as the explorer does.
- Maths words are the explorer's (engine/explore_i18n.py, "read"): धन, घटा,
  गुणा, बटा, बराबर, ऋण; ಕೂಡಿಸು, ಕಳೆ, ಗುಣಿಸು, ಭಾಗಿಸು, ಸಮ, ಋಣ.

Status: DRAFT. No native speaker has reviewed these sentences yet
(docs/checker_i18n.md). The page shows a "draft translation" note.

Staleness: engine/explain_i18n_sources.json records, for each translated key,
a hash of the English sentence it was translated from. If the English changes,
the translation is treated as missing, so the whole explanation falls back to
English, and a test lists the stale keys. After updating a translation, record
its new source with:

    python scripts/explain_i18n_sources.py hi-IN KEY [KEY ...]
"""

from __future__ import annotations

import hashlib
import json
from functools import lru_cache
from pathlib import Path

from engine.parser import ERROR_TEMPLATES

LANGUAGES = ("hi-IN", "kn-IN")
SOURCES_PATH = Path(__file__).with_name("explain_i18n_sources.json")

# Words for powers inside maths values ({n} is the exponent). English is
# " squared", " cubed", " to the power of {n}" (engine/explain.py).
MATH = {
    "hi-IN": {"squared": " का वर्ग", "cubed": " का घन", "power": " की घात {n}"},
    "kn-IN": {"squared": " ವರ್ಗ", "cubed": " ಘನ", "power": " ಘಾತ {n}"},
}


# ---------------------------------------------------------------------------
# English sources of the error messages (the explanation English is
# engine.explain.ENGLISH). Parser wording stays in engine/parser.py.
# ---------------------------------------------------------------------------

_HINTS = {
    " Only the letter x can be used as the variable.": "parse.hint.letter",
    " Use round brackets ( and ).": "parse.hint.round",
    " Write decimals with a point, like 2.5.": "parse.hint.comma",
    " Write powers with ^, like x^-1.": "parse.hint.power",
}
# engine/parser.py _TOKEN_WORDS, for "I didn't expect the {symbol} ...".
_SYMBOLS = {
    "plus sign": "parse.symbol.plus", "minus sign": "parse.symbol.minus",
    "times sign": "parse.symbol.times", "division sign": "parse.symbol.division",
    "power sign": "parse.symbol.power", "equals sign": "parse.symbol.equals",
    "opening bracket": "parse.symbol.open", "closing bracket": "parse.symbol.close",
    "end": "parse.symbol.end", "number": "parse.symbol.number", "x": "parse.symbol.x",
}


def _errors_english() -> dict[str, str]:
    en = {f"parse.{kind}": text for kind, text in ERROR_TEMPLATES.items() if kind != "empty_side"}
    for side in ("left", "right"):
        en[f"parse.empty_side.{side}"] = ERROR_TEMPLATES["empty_side"].format(side=side)
    en.update({
        "parse.where.after": "after {snippet}",
        "parse.where.start": "at the start",
        "parse.upto.start": '"the start"',
        "api.invalid.previous": "The previous equation is not valid algebra: {message}",
        "api.invalid.current": "The current equation is not valid algebra: {message}",
        "api.blank.previous": "The previous equation cannot be blank.",
        "api.blank.current": "The current equation cannot be blank.",
    })
    en.update({key: hint for hint, key in _HINTS.items()})
    en.update({key: word for word, key in _SYMBOLS.items()})
    return en


ERRORS_ENGLISH = _errors_english()


# ---------------------------------------------------------------------------
# Hindi
# ---------------------------------------------------------------------------

_HI = {
    # verdicts and valid steps
    "valid.fallback": "सही। दोनों समीकरणों के वास्तविक हल एक ही हैं।",
    "valid.swap": "सही। आपने दोनों पक्षों की जगह आपस में बदल दी।",
    "valid.combined": "सही। आपने दोनों पक्षों पर एक ही चरण किए।",
    "valid.add": "सही। आपने दोनों पक्षों में {operand} जोड़ा।",
    "valid.subtract": "सही। आपने दोनों पक्षों से {operand} घटाया।",
    "valid.multiply": "सही। आपने दोनों पक्षों को {operand} से गुणा किया।",
    "valid.divide": "सही। आपने दोनों पक्षों को {operand} से भाग दिया।",
    "valid.rewrite.expand.left": "सही। आपने बाएँ पक्ष के कोष्ठक खोले।",
    "valid.rewrite.expand.right": "सही। आपने दाएँ पक्ष के कोष्ठक खोले।",
    "valid.rewrite.expand.both": "सही। आपने दोनों पक्षों के कोष्ठक खोले।",
    "valid.rewrite.factor.left": "सही। आपने बाएँ पक्ष के गुणनखंड किए।",
    "valid.rewrite.factor.right": "सही। आपने दाएँ पक्ष के गुणनखंड किए।",
    "valid.rewrite.factor.both": "सही। आपने दोनों पक्षों के गुणनखंड किए।",
    "valid.rewrite.collect_like_terms.left": "सही। आपने बाएँ पक्ष में समान पदों को इकट्ठा किया।",
    "valid.rewrite.collect_like_terms.right": "सही। आपने दाएँ पक्ष में समान पदों को इकट्ठा किया।",
    "valid.rewrite.collect_like_terms.both": "सही। आपने दोनों पक्षों में समान पदों को इकट्ठा किया।",
    "valid.rewrite.reorder.left": "सही। आपने बाएँ पक्ष के पदों का क्रम बदला।",
    "valid.rewrite.reorder.right": "सही। आपने दाएँ पक्ष के पदों का क्रम बदला।",
    "valid.rewrite.reorder.both": "सही। आपने दोनों पक्षों के पदों का क्रम बदला।",
    "valid.rewrite.simplify.left": "सही। आपने बायाँ पक्ष सरल किया।",
    "valid.rewrite.simplify.right": "सही। आपने दायाँ पक्ष सरल किया।",
    "valid.rewrite.simplify.both": "सही। आपने दोनों पक्ष सरल किए।",
    "tip.balanced": "दोनों पक्षों पर एक ही काम करने से समीकरण संतुलित रहता है, इसलिए हल नहीं बदलता।",
    "tip.swap": "समीकरण को किसी भी क्रम में लिखें, उसका अर्थ वही रहता है।",
    "tip.rewrite": "किसी पक्ष को अलग लेकिन बराबर रूप में लिखने से उसका मान नहीं बदलता।",
    "unknown": "मैं तय नहीं कर सकता कि यह चरण सही है या नहीं।",
    # wrong steps: the verdict, then the fix with the numbers
    "invalid.not": "गलत।",
    "invalid.different": "आपके समीकरण के हल पिछले समीकरण के हलों जैसे नहीं हैं।",
    "sol.compare": "{previous}, लेकिन {yours}।",
    "sol.previous.values": "पिछले समीकरण का हल {values} है",
    "sol.previous.none": "पिछले समीकरण का कोई हल नहीं है",
    "sol.previous.all": "पिछला समीकरण x के हर वास्तविक मान के लिए सही है",
    "sol.previous.different": "पिछले समीकरण के हल अलग हैं",
    "sol.yours.values": "आपके समीकरण का हल {values} है",
    "sol.yours.none": "आपके समीकरण का कोई हल नहीं है",
    "sol.yours.all": "आपका समीकरण x के हर वास्तविक मान के लिए सही है",
    "sol.yours.different": "आपके समीकरण के हल अलग हैं",
    "solution": "x = {value}",
    "join.or": " या ",
    "join.and": " और ",
    "calc.add": "{before} धन {operand}",
    "calc.subtract": "{before} घटा {operand}",
    "calc.multiply": "{before} गुणा {operand}",
    "calc.divide": "{before} बटा {operand}",
    "should.left": "बायाँ पक्ष {calc} होना चाहिए, यानी {expected}, {got} नहीं।",
    "should.right": "दायाँ पक्ष {calc} होना चाहिए, यानी {expected}, {got} नहीं।",
    "should_is.left": "बायाँ पक्ष {calc} होना चाहिए, यानी {expected}।",
    "should_is.right": "दायाँ पक्ष {calc} होना चाहिए, यानी {expected}।",
    "plain.left": "बायाँ पक्ष {expected} होना चाहिए, {got} नहीं।",
    "plain.right": "दायाँ पक्ष {expected} होना चाहिए, {got} नहीं।",
    "plain.none": "यह {expected} होना चाहिए, {got} नहीं।",
    # one side only ({side} in the key: the side that was missed)
    "one_side.add.left": "आपने दाएँ पक्ष में {operand} जोड़ा, लेकिन बाएँ पक्ष में नहीं।",
    "one_side.add.right": "आपने बाएँ पक्ष में {operand} जोड़ा, लेकिन दाएँ पक्ष में नहीं।",
    "one_side.subtract.left": "आपने दाएँ पक्ष से {operand} घटाया, लेकिन बाएँ पक्ष से नहीं।",
    "one_side.subtract.right": "आपने बाएँ पक्ष से {operand} घटाया, लेकिन दाएँ पक्ष से नहीं।",
    "one_side.multiply.left": "आपने दाएँ पक्ष को {operand} से गुणा किया, लेकिन बाएँ पक्ष को नहीं।",
    "one_side.multiply.right": "आपने बाएँ पक्ष को {operand} से गुणा किया, लेकिन दाएँ पक्ष को नहीं।",
    "one_side.divide.left": "आपने दाएँ पक्ष को {operand} से भाग दिया, लेकिन बाएँ पक्ष को नहीं।",
    "one_side.divide.right": "आपने बाएँ पक्ष को {operand} से भाग दिया, लेकिन दाएँ पक्ष को नहीं।",
    "tip.one_side": "समीकरण के एक पक्ष पर जो भी करें, वही दूसरे पक्ष पर भी करना होता है।",
    # sign error ({side}: the side with the wrong sign)
    "sign.check": "चिह्न जाँचें।",
    "sign.add.left": "आपने दाएँ पक्ष में {operand} जोड़ा, इसलिए बायाँ पक्ष {calc} है, यानी {expected}, {got} नहीं।",
    "sign.add.right": "आपने बाएँ पक्ष में {operand} जोड़ा, इसलिए दायाँ पक्ष {calc} है, यानी {expected}, {got} नहीं।",
    "sign.subtract.left": "आपने दाएँ पक्ष से {operand} घटाया, इसलिए बायाँ पक्ष {calc} है, यानी {expected}, {got} नहीं।",
    "sign.subtract.right": "आपने बाएँ पक्ष से {operand} घटाया, इसलिए दायाँ पक्ष {calc} है, यानी {expected}, {got} नहीं।",
    "sign.multiply.left": "आपने दाएँ पक्ष को {operand} से गुणा किया, इसलिए बायाँ पक्ष {calc} है, यानी {expected}, {got} नहीं।",
    "sign.multiply.right": "आपने बाएँ पक्ष को {operand} से गुणा किया, इसलिए दायाँ पक्ष {calc} है, यानी {expected}, {got} नहीं।",
    "sign.divide.left": "आपने दाएँ पक्ष को {operand} से भाग दिया, इसलिए बायाँ पक्ष {calc} है, यानी {expected}, {got} नहीं।",
    "sign.divide.right": "आपने बाएँ पक्ष को {operand} से भाग दिया, इसलिए दायाँ पक्ष {calc} है, यानी {expected}, {got} नहीं।",
    "sign.looks.add.left": "लगता है आपने इसके बजाय बाएँ पक्ष में {operand} जोड़ दिया।",
    "sign.looks.add.right": "लगता है आपने इसके बजाय दाएँ पक्ष में {operand} जोड़ दिया।",
    "sign.looks.subtract.left": "लगता है आपने इसके बजाय बाएँ पक्ष से {operand} घटा दिया।",
    "sign.looks.subtract.right": "लगता है आपने इसके बजाय दाएँ पक्ष से {operand} घटा दिया।",
    "tip.sign": "दोनों पक्षों पर एक ही क्रिया, एक ही चिह्न के साथ करें।",
    # wrong inverse operation ({side}: the side with the wrong operation)
    "inverse.add.left": "आपने दाएँ पक्ष में {operand} जोड़ा, लेकिन बाएँ पक्ष को {operand} से गुणा किया।",
    "inverse.add.right": "आपने बाएँ पक्ष में {operand} जोड़ा, लेकिन दाएँ पक्ष को {operand} से गुणा किया।",
    "inverse.subtract.left": "आपने दाएँ पक्ष से {operand} घटाया, लेकिन बाएँ पक्ष को {operand} से भाग दिया।",
    "inverse.subtract.right": "आपने बाएँ पक्ष से {operand} घटाया, लेकिन दाएँ पक्ष को {operand} से भाग दिया।",
    "inverse.multiply.left": "आपने दाएँ पक्ष को {operand} से गुणा किया, लेकिन बाएँ पक्ष में {operand} जोड़ा।",
    "inverse.multiply.right": "आपने बाएँ पक्ष को {operand} से गुणा किया, लेकिन दाएँ पक्ष में {operand} जोड़ा।",
    "inverse.divide.left": "आपने दाएँ पक्ष को {operand} से भाग दिया, लेकिन बाएँ पक्ष से {operand} घटाया।",
    "inverse.divide.right": "आपने बाएँ पक्ष को {operand} से भाग दिया, लेकिन दाएँ पक्ष से {operand} घटाया।",
    "tip.inverse.add": "जोड़ना और गुणा करना अलग-अलग क्रियाएँ हैं। दोनों पक्षों पर एक ही क्रिया करें।",
    "tip.inverse.subtract": "घटाना और भाग देना अलग-अलग क्रियाएँ हैं। दोनों पक्षों पर एक ही क्रिया करें।",
    "tip.inverse.multiply": "गुणा करना और जोड़ना अलग-अलग क्रियाएँ हैं। दोनों पक्षों पर एक ही क्रिया करें।",
    "tip.inverse.divide": "भाग देना और घटाना अलग-अलग क्रियाएँ हैं। दोनों पक्षों पर एक ही क्रिया करें।",
    "tip.same_operation": "समीकरण के दोनों पक्षों पर एक ही क्रिया करें।",
    # arithmetic
    "arith.add": "दोनों पक्षों में {operand} जोड़ना सही था, लेकिन {calc} का मान {expected} है, {got} नहीं।",
    "arith.subtract": "दोनों पक्षों से {operand} घटाना सही था, लेकिन {calc} का मान {expected} है, {got} नहीं।",
    "arith.multiply": "दोनों पक्षों को {operand} से गुणा करना सही था, लेकिन {calc} का मान {expected} है, {got} नहीं।",
    "arith.divide": "दोनों पक्षों को {operand} से भाग देना सही था, लेकिन {calc} का मान {expected} है, {got} नहीं।",
    "arith.check.left": "हिसाब जाँचें: बायाँ पक्ष {expected} होना चाहिए, {got} नहीं।",
    "arith.check.right": "हिसाब जाँचें: दायाँ पक्ष {expected} होना चाहिए, {got} नहीं।",
    "arith.check.none": "हिसाब जाँचें: यह {expected} होना चाहिए, {got} नहीं।",
    "tip.arith.left": "केवल बाएँ पक्ष का हिसाब ठीक करना है।",
    "tip.arith.right": "केवल दाएँ पक्ष का हिसाब ठीक करना है।",
    "tip.arith_numbers": "संख्याओं को फिर से ध्यान से हल करें।",
    # brackets, like terms and powers
    "partial.rule": "कोष्ठक के अंदर के हर पद को गुणा करें।",
    "tip.partial": "उदाहरण के लिए, 2(x + 3) का अर्थ है 2 गुणा x धन 2 गुणा 3, यानी 2x + 6।",
    "coef.rule": "x वाले पदों को मिलाने के लिए, x के आगे की संख्याओं को जोड़ें या घटाएँ।",
    "tip.coef": "उदाहरण के लिए, 2x + 3x का मान 5x है, क्योंकि 2 धन 3 का मान 5 है।",
    "exp.rule": "कोष्ठक की घात, उसके हर पद की अलग-अलग घात नहीं होती।",
    "tip.exp": "उदाहरण के लिए, (x + 1) का वर्ग मतलब (x + 1) गुणा (x + 1), यानी x का वर्ग + 2x + 1।",
    # solutions lost or gained
    "divvar.known.lost": "आपने {divisor} से भाग दिया, जो शून्य हो सकता है, इसलिए हल {lost} छूट गया।",
    "divvar.known.some": "आपने {divisor} से भाग दिया, जो शून्य हो सकता है, इसलिए एक हल छूट गया।",
    "divvar.unknown.lost": "आपने x वाले व्यंजक से भाग दिया, जो शून्य हो सकता है, इसलिए हल {lost} छूट गया।",
    "divvar.unknown.some": "आपने x वाले व्यंजक से भाग दिया, जो शून्य हो सकता है, इसलिए एक हल छूट गया।",
    "tip.divvar": "दोनों पक्षों को कभी ऐसी चीज़ से भाग न दें जो शून्य हो सकती है। इसके बजाय, सब कुछ एक पक्ष में ले जाएँ और गुणनखंड करें।",
    "lost.rule": "आपसे एक हल छूट गया।",
    "extra.rule": "आपके समीकरण में एक हल ज़्यादा आ गया।",
    "tip.lost": "ऐसा चरण ढूँढें जो कोई हल हटा देता है, जैसे वर्गमूल लेते समय केवल धनात्मक उत्तर रखना।",
    "tip.extra": "दोनों पक्षों का वर्ग करने से ऐसे हल आ सकते हैं जो मूल समीकरण में सही नहीं बैठते।",
    "note.zero": "ध्यान दें: यहाँ x का मान {values} नहीं हो सकता, क्योंकि समीकरण में {divisor} से भाग दिया गया है।",
    # parser and request errors
    "parse.empty": "बॉक्स खाली है। एक समीकरण लिखें, जैसे 3x + 5 = 14।",
    "parse.too_long": "समीकरण बहुत लंबा है। कृपया इसे {limit} अक्षरों से छोटा रखें।",
    "parse.too_deep": "{before} कोष्ठकों के अंदर बहुत ज़्यादा कोष्ठक हैं। कृपया समीकरण को सरल करें।",
    "parse.number_too_large": "संख्या {number} बहुत बड़ी है। कृपया {limit} तक की संख्याएँ लिखें।",
    "parse.unsupported_exponent": "मैं केवल -{limit} से {limit} तक की पूर्ण संख्या वाली घातें ले सकता हूँ, और {upto} इसमें नहीं आता।",
    "parse.variable_exponent": "x वाली घातें, जैसे {upto} में, अभी नहीं ली जा सकतीं।",
    "parse.power_too_large": "{upto} जाँचने के लिए बहुत बड़ा हो जाता है। कृपया छोटी संख्याएँ या घातें लिखें।",
    "parse.bad_symbol": 'मुझे {before} "{symbol}" समझ नहीं आया।{hint}',
    "parse.bad_number": "{before} दी गई संख्या ठीक से नहीं लिखी गई है। दशमलव ऐसे लिखें: 2.5।",
    "parse.no_equals": "बराबर का चिह्न नहीं है। समीकरण में ठीक एक बराबर का चिह्न होना चाहिए।",
    "parse.many_equals": "बराबर के चिह्न एक से ज़्यादा हैं। समीकरण में ठीक एक होना चाहिए।",
    "parse.empty_side.left": "बराबर के चिह्न का बायाँ पक्ष खाली है।",
    "parse.empty_side.right": "बराबर के चिह्न का दायाँ पक्ष खाली है।",
    "parse.missing_operand": "{upto} के बाद कुछ छूट गया है।",
    "parse.double_sign": "{upto} में दो चिह्न एक साथ हैं। दोहरे ऋण के लिए कोष्ठक लगाएँ, जैसे -(-3)।",
    "parse.adjacent": "{upto} में दो चीज़ें बिना किसी चिह्न के पास-पास हैं। अगर आप गुणा करना चाहते थे, तो उनके बीच * लगाएँ।",
    "parse.unclosed": "{before} खुला कोष्ठक कभी बंद नहीं हुआ।",
    "parse.extra_close": "{before} बंद होने वाले कोष्ठक का कोई खुलने वाला कोष्ठक नहीं है।",
    "parse.empty_brackets": "{before} कोष्ठक खाली हैं।",
    "parse.ambiguous_division": 'मुझे पक्का नहीं पता कि "{snippet}" का क्या अर्थ है। कृपया कोष्ठक लगाएँ: {option_a} या {option_b} लिखें।',
    "parse.ambiguous_exponent": 'मुझे पक्का नहीं पता कि "{snippet}" का क्या अर्थ है। कृपया कोष्ठक लगाएँ: {option_a} या {option_b} लिखें।',
    "parse.unexpected": "मुझे {before} {symbol} आने की उम्मीद नहीं थी।",
    "parse.where.after": "{snippet} के बाद",
    "parse.where.start": "शुरुआत में",
    "parse.upto.start": '"शुरुआत"',
    "parse.hint.letter": " चर के रूप में केवल अक्षर x का प्रयोग हो सकता है।",
    "parse.hint.round": " गोल कोष्ठक ( और ) का प्रयोग करें।",
    "parse.hint.comma": " दशमलव को बिंदु से लिखें, जैसे 2.5।",
    "parse.hint.power": " घात को ^ से लिखें, जैसे x^-1।",
    "parse.symbol.plus": "धन का चिह्न",
    "parse.symbol.minus": "घटा का चिह्न",
    "parse.symbol.times": "गुणा का चिह्न",
    "parse.symbol.division": "भाग का चिह्न",
    "parse.symbol.power": "घात का चिह्न",
    "parse.symbol.equals": "बराबर का चिह्न",
    "parse.symbol.open": "खुलने वाला कोष्ठक",
    "parse.symbol.close": "बंद होने वाला कोष्ठक",
    "parse.symbol.end": "अंत",
    "parse.symbol.number": "संख्या",
    "parse.symbol.x": "x",
    "api.invalid.previous": "पिछला समीकरण सही बीजगणित नहीं है: {message}",
    "api.invalid.current": "वर्तमान समीकरण सही बीजगणित नहीं है: {message}",
    "api.blank.previous": "पिछला समीकरण खाली नहीं हो सकता।",
    "api.blank.current": "वर्तमान समीकरण खाली नहीं हो सकता।",
}


# ---------------------------------------------------------------------------
# Kannada
# ---------------------------------------------------------------------------

_KN = {
    # verdicts and valid steps
    "valid.fallback": "ಸರಿ. ಎರಡೂ ಸಮೀಕರಣಗಳ ವಾಸ್ತವ ಪರಿಹಾರಗಳು ಒಂದೇ ಆಗಿವೆ.",
    "valid.swap": "ಸರಿ. ನೀವು ಎರಡು ಭಾಗಗಳನ್ನು ಅದಲುಬದಲು ಮಾಡಿದ್ದೀರಿ.",
    "valid.combined": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳಿಗೆ ಒಂದೇ ಹಂತಗಳನ್ನು ಮಾಡಿದ್ದೀರಿ.",
    "valid.add": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳಿಗೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ.",
    "valid.subtract": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ.",
    "valid.multiply": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ.",
    "valid.divide": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.expand.left": "ಸರಿ. ನೀವು ಎಡಭಾಗದ ಆವರಣಗಳನ್ನು ಬಿಡಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.expand.right": "ಸರಿ. ನೀವು ಬಲಭಾಗದ ಆವರಣಗಳನ್ನು ಬಿಡಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.expand.both": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳ ಆವರಣಗಳನ್ನು ಬಿಡಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.factor.left": "ಸರಿ. ನೀವು ಎಡಭಾಗವನ್ನು ಅಪವರ್ತಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.factor.right": "ಸರಿ. ನೀವು ಬಲಭಾಗವನ್ನು ಅಪವರ್ತಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.factor.both": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳನ್ನು ಅಪವರ್ತಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.collect_like_terms.left": "ಸರಿ. ನೀವು ಎಡಭಾಗದಲ್ಲಿ ಸಜಾತೀಯ ಪದಗಳನ್ನು ಒಟ್ಟುಗೂಡಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.collect_like_terms.right": "ಸರಿ. ನೀವು ಬಲಭಾಗದಲ್ಲಿ ಸಜಾತೀಯ ಪದಗಳನ್ನು ಒಟ್ಟುಗೂಡಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.collect_like_terms.both": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳಲ್ಲಿ ಸಜಾತೀಯ ಪದಗಳನ್ನು ಒಟ್ಟುಗೂಡಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.reorder.left": "ಸರಿ. ನೀವು ಎಡಭಾಗದ ಪದಗಳ ಕ್ರಮವನ್ನು ಬದಲಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.reorder.right": "ಸರಿ. ನೀವು ಬಲಭಾಗದ ಪದಗಳ ಕ್ರಮವನ್ನು ಬದಲಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.reorder.both": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳ ಪದಗಳ ಕ್ರಮವನ್ನು ಬದಲಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.simplify.left": "ಸರಿ. ನೀವು ಎಡಭಾಗವನ್ನು ಸರಳಗೊಳಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.simplify.right": "ಸರಿ. ನೀವು ಬಲಭಾಗವನ್ನು ಸರಳಗೊಳಿಸಿದ್ದೀರಿ.",
    "valid.rewrite.simplify.both": "ಸರಿ. ನೀವು ಎರಡೂ ಭಾಗಗಳನ್ನು ಸರಳಗೊಳಿಸಿದ್ದೀರಿ.",
    "tip.balanced": "ಎರಡೂ ಭಾಗಗಳಿಗೆ ಒಂದೇ ಕ್ರಿಯೆ ಮಾಡಿದರೆ ಸಮೀಕರಣ ಸಮತೋಲನದಲ್ಲಿರುತ್ತದೆ, ಆದ್ದರಿಂದ ಪರಿಹಾರ ಬದಲಾಗುವುದಿಲ್ಲ.",
    "tip.swap": "ಸಮೀಕರಣವನ್ನು ಯಾವ ಕಡೆಯಿಂದ ಬರೆದರೂ ಅದರ ಅರ್ಥ ಒಂದೇ.",
    "tip.rewrite": "ಒಂದು ಭಾಗವನ್ನು ಬೇರೆ ಆದರೆ ಸಮಾನ ರೂಪದಲ್ಲಿ ಬರೆದರೆ ಅದರ ಮೌಲ್ಯ ಬದಲಾಗುವುದಿಲ್ಲ.",
    "unknown": "ಈ ಹಂತ ಸರಿಯೇ ಎಂದು ನನಗೆ ನಿರ್ಧರಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ.",
    # wrong steps: the verdict, then the fix with the numbers
    "invalid.not": "ತಪ್ಪು.",
    "invalid.different": "ನಿಮ್ಮ ಸಮೀಕರಣದ ಪರಿಹಾರಗಳು ಹಿಂದಿನ ಸಮೀಕರಣದ ಪರಿಹಾರಗಳಂತೆ ಇಲ್ಲ.",
    "sol.compare": "{previous}, ಆದರೆ {yours}.",
    "sol.previous.values": "ಹಿಂದಿನ ಸಮೀಕರಣದ ಪರಿಹಾರ {values}",
    "sol.previous.none": "ಹಿಂದಿನ ಸಮೀಕರಣಕ್ಕೆ ಪರಿಹಾರವಿಲ್ಲ",
    "sol.previous.all": "ಹಿಂದಿನ ಸಮೀಕರಣವು x ನ ಎಲ್ಲಾ ವಾಸ್ತವ ಬೆಲೆಗಳಿಗೂ ಸರಿ",
    "sol.previous.different": "ಹಿಂದಿನ ಸಮೀಕರಣದ ಪರಿಹಾರಗಳು ಬೇರೆ",
    "sol.yours.values": "ನಿಮ್ಮ ಸಮೀಕರಣದ ಪರಿಹಾರ {values}",
    "sol.yours.none": "ನಿಮ್ಮ ಸಮೀಕರಣಕ್ಕೆ ಪರಿಹಾರವಿಲ್ಲ",
    "sol.yours.all": "ನಿಮ್ಮ ಸಮೀಕರಣವು x ನ ಎಲ್ಲಾ ವಾಸ್ತವ ಬೆಲೆಗಳಿಗೂ ಸರಿ",
    "sol.yours.different": "ನಿಮ್ಮ ಸಮೀಕರಣದ ಪರಿಹಾರಗಳು ಬೇರೆ",
    "solution": "x = {value}",
    "join.or": " ಅಥವಾ ",
    "join.and": " ಮತ್ತು ",
    "calc.add": "{before} ಕೂಡಿಸು {operand}",
    "calc.subtract": "{before} ಕಳೆ {operand}",
    "calc.multiply": "{before} ಗುಣಿಸು {operand}",
    "calc.divide": "{before} ಭಾಗಿಸು {operand}",
    "should.left": "ಎಡಭಾಗ {calc} ಆಗಿರಬೇಕು, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "should.right": "ಬಲಭಾಗ {calc} ಆಗಿರಬೇಕು, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "should_is.left": "ಎಡಭಾಗ {calc} ಆಗಿರಬೇಕು, ಅಂದರೆ {expected}.",
    "should_is.right": "ಬಲಭಾಗ {calc} ಆಗಿರಬೇಕು, ಅಂದರೆ {expected}.",
    "plain.left": "ಎಡಭಾಗ {expected} ಆಗಿರಬೇಕು, {got} ಅಲ್ಲ.",
    "plain.right": "ಬಲಭಾಗ {expected} ಆಗಿರಬೇಕು, {got} ಅಲ್ಲ.",
    "plain.none": "ಇದು {expected} ಆಗಿರಬೇಕು, {got} ಅಲ್ಲ.",
    # one side only ({side} in the key: the side that was missed)
    "one_side.add.left": "ನೀವು ಬಲಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ, ಆದರೆ ಎಡಭಾಗಕ್ಕೆ ಕೂಡಿಸಿಲ್ಲ.",
    "one_side.add.right": "ನೀವು ಎಡಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ, ಆದರೆ ಬಲಭಾಗಕ್ಕೆ ಕೂಡಿಸಿಲ್ಲ.",
    "one_side.subtract.left": "ನೀವು ಬಲಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ, ಆದರೆ ಎಡಭಾಗದಿಂದ ಕಳೆದಿಲ್ಲ.",
    "one_side.subtract.right": "ನೀವು ಎಡಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ, ಆದರೆ ಬಲಭಾಗದಿಂದ ಕಳೆದಿಲ್ಲ.",
    "one_side.multiply.left": "ನೀವು ಬಲಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ, ಆದರೆ ಎಡಭಾಗವನ್ನು ಗುಣಿಸಿಲ್ಲ.",
    "one_side.multiply.right": "ನೀವು ಎಡಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ, ಆದರೆ ಬಲಭಾಗವನ್ನು ಗುಣಿಸಿಲ್ಲ.",
    "one_side.divide.left": "ನೀವು ಬಲಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ, ಆದರೆ ಎಡಭಾಗವನ್ನು ಭಾಗಿಸಿಲ್ಲ.",
    "one_side.divide.right": "ನೀವು ಎಡಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ, ಆದರೆ ಬಲಭಾಗವನ್ನು ಭಾಗಿಸಿಲ್ಲ.",
    "tip.one_side": "ಸಮೀಕರಣದ ಒಂದು ಭಾಗಕ್ಕೆ ಏನು ಮಾಡುತ್ತೀರೋ, ಅದನ್ನೇ ಇನ್ನೊಂದು ಭಾಗಕ್ಕೂ ಮಾಡಬೇಕು.",
    # sign error ({side}: the side with the wrong sign)
    "sign.check": "ಚಿಹ್ನೆಯನ್ನು ಪರಿಶೀಲಿಸಿ.",
    "sign.add.left": "ನೀವು ಬಲಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ, ಆದ್ದರಿಂದ ಎಡಭಾಗ {calc}, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "sign.add.right": "ನೀವು ಎಡಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ, ಆದ್ದರಿಂದ ಬಲಭಾಗ {calc}, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "sign.subtract.left": "ನೀವು ಬಲಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ, ಆದ್ದರಿಂದ ಎಡಭಾಗ {calc}, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "sign.subtract.right": "ನೀವು ಎಡಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ, ಆದ್ದರಿಂದ ಬಲಭಾಗ {calc}, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "sign.multiply.left": "ನೀವು ಬಲಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ, ಆದ್ದರಿಂದ ಎಡಭಾಗ {calc}, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "sign.multiply.right": "ನೀವು ಎಡಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ, ಆದ್ದರಿಂದ ಬಲಭಾಗ {calc}, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "sign.divide.left": "ನೀವು ಬಲಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ, ಆದ್ದರಿಂದ ಎಡಭಾಗ {calc}, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "sign.divide.right": "ನೀವು ಎಡಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ, ಆದ್ದರಿಂದ ಬಲಭಾಗ {calc}, ಅಂದರೆ {expected}, {got} ಅಲ್ಲ.",
    "sign.looks.add.left": "ಬದಲಾಗಿ ನೀವು ಎಡಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದಂತೆ ಕಾಣುತ್ತದೆ.",
    "sign.looks.add.right": "ಬದಲಾಗಿ ನೀವು ಬಲಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದಂತೆ ಕಾಣುತ್ತದೆ.",
    "sign.looks.subtract.left": "ಬದಲಾಗಿ ನೀವು ಎಡಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಂತೆ ಕಾಣುತ್ತದೆ.",
    "sign.looks.subtract.right": "ಬದಲಾಗಿ ನೀವು ಬಲಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಂತೆ ಕಾಣುತ್ತದೆ.",
    "tip.sign": "ಎರಡೂ ಭಾಗಗಳಿಗೆ ಒಂದೇ ಕ್ರಿಯೆಯನ್ನು ಒಂದೇ ಚಿಹ್ನೆಯೊಂದಿಗೆ ಮಾಡಿ.",
    # wrong inverse operation ({side}: the side with the wrong operation)
    "inverse.add.left": "ನೀವು ಬಲಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ, ಆದರೆ ಎಡಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ.",
    "inverse.add.right": "ನೀವು ಎಡಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ, ಆದರೆ ಬಲಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ.",
    "inverse.subtract.left": "ನೀವು ಬಲಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ, ಆದರೆ ಎಡಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ.",
    "inverse.subtract.right": "ನೀವು ಎಡಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ, ಆದರೆ ಬಲಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ.",
    "inverse.multiply.left": "ನೀವು ಬಲಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ, ಆದರೆ ಎಡಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ.",
    "inverse.multiply.right": "ನೀವು ಎಡಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದೀರಿ, ಆದರೆ ಬಲಭಾಗಕ್ಕೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದೀರಿ.",
    "inverse.divide.left": "ನೀವು ಬಲಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ, ಆದರೆ ಎಡಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ.",
    "inverse.divide.right": "ನೀವು ಎಡಭಾಗವನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ, ಆದರೆ ಬಲಭಾಗದಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದಿದ್ದೀರಿ.",
    "tip.inverse.add": "ಕೂಡಿಸುವುದು ಮತ್ತು ಗುಣಿಸುವುದು ಬೇರೆ ಬೇರೆ ಕ್ರಿಯೆಗಳು. ಎರಡೂ ಭಾಗಗಳಿಗೆ ಒಂದೇ ಕ್ರಿಯೆಯನ್ನು ಮಾಡಿ.",
    "tip.inverse.subtract": "ಕಳೆಯುವುದು ಮತ್ತು ಭಾಗಿಸುವುದು ಬೇರೆ ಬೇರೆ ಕ್ರಿಯೆಗಳು. ಎರಡೂ ಭಾಗಗಳಿಗೆ ಒಂದೇ ಕ್ರಿಯೆಯನ್ನು ಮಾಡಿ.",
    "tip.inverse.multiply": "ಗುಣಿಸುವುದು ಮತ್ತು ಕೂಡಿಸುವುದು ಬೇರೆ ಬೇರೆ ಕ್ರಿಯೆಗಳು. ಎರಡೂ ಭಾಗಗಳಿಗೆ ಒಂದೇ ಕ್ರಿಯೆಯನ್ನು ಮಾಡಿ.",
    "tip.inverse.divide": "ಭಾಗಿಸುವುದು ಮತ್ತು ಕಳೆಯುವುದು ಬೇರೆ ಬೇರೆ ಕ್ರಿಯೆಗಳು. ಎರಡೂ ಭಾಗಗಳಿಗೆ ಒಂದೇ ಕ್ರಿಯೆಯನ್ನು ಮಾಡಿ.",
    "tip.same_operation": "ಸಮೀಕರಣದ ಎರಡೂ ಭಾಗಗಳಿಗೆ ಒಂದೇ ಕ್ರಿಯೆಯನ್ನು ಮಾಡಿ.",
    # arithmetic
    "arith.add": "ಎರಡೂ ಭಾಗಗಳಿಗೆ {operand} ಎಂಬುದನ್ನು ಕೂಡಿಸಿದ್ದು ಸರಿ, ಆದರೆ {calc} ಎಂಬುದರ ಉತ್ತರ {expected}, {got} ಅಲ್ಲ.",
    "arith.subtract": "ಎರಡೂ ಭಾಗಗಳಿಂದ {operand} ಎಂಬುದನ್ನು ಕಳೆದದ್ದು ಸರಿ, ಆದರೆ {calc} ಎಂಬುದರ ಉತ್ತರ {expected}, {got} ಅಲ್ಲ.",
    "arith.multiply": "ಎರಡೂ ಭಾಗಗಳನ್ನು {operand} ಎಂಬುದರಿಂದ ಗುಣಿಸಿದ್ದು ಸರಿ, ಆದರೆ {calc} ಎಂಬುದರ ಉತ್ತರ {expected}, {got} ಅಲ್ಲ.",
    "arith.divide": "ಎರಡೂ ಭಾಗಗಳನ್ನು {operand} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದು ಸರಿ, ಆದರೆ {calc} ಎಂಬುದರ ಉತ್ತರ {expected}, {got} ಅಲ್ಲ.",
    "arith.check.left": "ಲೆಕ್ಕವನ್ನು ಪರಿಶೀಲಿಸಿ: ಎಡಭಾಗ {expected} ಆಗಿರಬೇಕು, {got} ಅಲ್ಲ.",
    "arith.check.right": "ಲೆಕ್ಕವನ್ನು ಪರಿಶೀಲಿಸಿ: ಬಲಭಾಗ {expected} ಆಗಿರಬೇಕು, {got} ಅಲ್ಲ.",
    "arith.check.none": "ಲೆಕ್ಕವನ್ನು ಪರಿಶೀಲಿಸಿ: ಇದು {expected} ಆಗಿರಬೇಕು, {got} ಅಲ್ಲ.",
    "tip.arith.left": "ಎಡಭಾಗದ ಲೆಕ್ಕವನ್ನು ಮಾತ್ರ ಸರಿಪಡಿಸಬೇಕು.",
    "tip.arith.right": "ಬಲಭಾಗದ ಲೆಕ್ಕವನ್ನು ಮಾತ್ರ ಸರಿಪಡಿಸಬೇಕು.",
    "tip.arith_numbers": "ಸಂಖ್ಯೆಗಳನ್ನು ಮತ್ತೊಮ್ಮೆ ಎಚ್ಚರಿಕೆಯಿಂದ ಲೆಕ್ಕಹಾಕಿ.",
    # brackets, like terms and powers
    "partial.rule": "ಆವರಣದ ಒಳಗಿನ ಪ್ರತಿಯೊಂದು ಪದವನ್ನೂ ಗುಣಿಸಿ.",
    "tip.partial": "ಉದಾಹರಣೆಗೆ, 2(x + 3) ಎಂದರೆ 2 ಗುಣಿಸು x ಕೂಡಿಸು 2 ಗುಣಿಸು 3, ಅಂದರೆ 2x + 6.",
    "coef.rule": "x ಇರುವ ಪದಗಳನ್ನು ಸೇರಿಸಲು, x ಮುಂದಿನ ಸಂಖ್ಯೆಗಳನ್ನು ಕೂಡಿಸಿ ಅಥವಾ ಕಳೆಯಿರಿ.",
    "tip.coef": "ಉದಾಹರಣೆಗೆ, 2x + 3x ಎಂಬುದು 5x, ಏಕೆಂದರೆ 2 ಕೂಡಿಸು 3 ಎಂಬುದು 5.",
    "exp.rule": "ಆವರಣದ ಘಾತ ಎಂದರೆ ಅದರ ಪ್ರತಿಯೊಂದು ಪದದ ಘಾತವಲ್ಲ.",
    "tip.exp": "ಉದಾಹರಣೆಗೆ, (x + 1) ವರ್ಗ ಎಂದರೆ (x + 1) ಗುಣಿಸು (x + 1), ಅಂದರೆ x ವರ್ಗ + 2x + 1.",
    # solutions lost or gained
    "divvar.known.lost": "ನೀವು {divisor} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ; ಅದು ಸೊನ್ನೆ ಆಗಿರಬಹುದು, ಆದ್ದರಿಂದ {lost} ಎಂಬ ಪರಿಹಾರ ಕಳೆದುಹೋಯಿತು.",
    "divvar.known.some": "ನೀವು {divisor} ಎಂಬುದರಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ; ಅದು ಸೊನ್ನೆ ಆಗಿರಬಹುದು, ಆದ್ದರಿಂದ ಒಂದು ಪರಿಹಾರ ಕಳೆದುಹೋಯಿತು.",
    "divvar.unknown.lost": "ನೀವು x ಇರುವ ವ್ಯಂಜಕದಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ; ಅದು ಸೊನ್ನೆ ಆಗಿರಬಹುದು, ಆದ್ದರಿಂದ {lost} ಎಂಬ ಪರಿಹಾರ ಕಳೆದುಹೋಯಿತು.",
    "divvar.unknown.some": "ನೀವು x ಇರುವ ವ್ಯಂಜಕದಿಂದ ಭಾಗಿಸಿದ್ದೀರಿ; ಅದು ಸೊನ್ನೆ ಆಗಿರಬಹುದು, ಆದ್ದರಿಂದ ಒಂದು ಪರಿಹಾರ ಕಳೆದುಹೋಯಿತು.",
    "tip.divvar": "ಸೊನ್ನೆ ಆಗಬಹುದಾದ ಯಾವುದರಿಂದಲೂ ಎರಡೂ ಭಾಗಗಳನ್ನು ಭಾಗಿಸಬೇಡಿ. ಬದಲಾಗಿ, ಎಲ್ಲವನ್ನೂ ಒಂದು ಭಾಗಕ್ಕೆ ತಂದು ಅಪವರ್ತಿಸಿ.",
    "lost.rule": "ನೀವು ಒಂದು ಪರಿಹಾರವನ್ನು ಕಳೆದುಕೊಂಡಿದ್ದೀರಿ.",
    "extra.rule": "ನಿಮ್ಮ ಸಮೀಕರಣದಲ್ಲಿ ಒಂದು ಹೆಚ್ಚುವರಿ ಪರಿಹಾರ ಬಂದಿದೆ.",
    "tip.lost": "ಪರಿಹಾರವನ್ನು ತೆಗೆದುಹಾಕುವ ಹಂತವನ್ನು ಹುಡುಕಿ, ಉದಾಹರಣೆಗೆ ವರ್ಗಮೂಲ ತೆಗೆದುಕೊಳ್ಳುವಾಗ ಧನಾತ್ಮಕ ಉತ್ತರವನ್ನು ಮಾತ್ರ ಇಟ್ಟುಕೊಳ್ಳುವುದು.",
    "tip.extra": "ಎರಡೂ ಭಾಗಗಳನ್ನು ವರ್ಗ ಮಾಡಿದರೆ ಮೂಲ ಸಮೀಕರಣಕ್ಕೆ ಹೊಂದದ ಪರಿಹಾರಗಳು ಬರಬಹುದು.",
    "note.zero": "ಗಮನಿಸಿ: ಇಲ್ಲಿ x ಎಂಬುದು {values} ಆಗಿರಲು ಸಾಧ್ಯವಿಲ್ಲ, ಏಕೆಂದರೆ ಸಮೀಕರಣದಲ್ಲಿ {divisor} ಎಂಬುದರಿಂದ ಭಾಗಿಸಲಾಗಿದೆ.",
    # parser and request errors
    "parse.empty": "ಪೆಟ್ಟಿಗೆ ಖಾಲಿಯಾಗಿದೆ. ಒಂದು ಸಮೀಕರಣವನ್ನು ಟೈಪ್ ಮಾಡಿ, ಉದಾಹರಣೆಗೆ 3x + 5 = 14.",
    "parse.too_long": "ಸಮೀಕರಣ ತುಂಬಾ ಉದ್ದವಾಗಿದೆ. ದಯವಿಟ್ಟು ಅದನ್ನು {limit} ಅಕ್ಷರಗಳಿಗಿಂತ ಕಡಿಮೆ ಇಡಿ.",
    "parse.too_deep": "{before} ಆವರಣಗಳ ಒಳಗೆ ತುಂಬಾ ಆವರಣಗಳಿವೆ. ದಯವಿಟ್ಟು ಸಮೀಕರಣವನ್ನು ಸರಳಗೊಳಿಸಿ.",
    "parse.number_too_large": "{number} ಎಂಬ ಸಂಖ್ಯೆ ತುಂಬಾ ದೊಡ್ಡದು. ದಯವಿಟ್ಟು ಗರಿಷ್ಠ {limit} ಇರುವ ಸಂಖ್ಯೆಗಳನ್ನು ಬಳಸಿ.",
    "parse.unsupported_exponent": "ಘಾತಗಳು -{limit} ಮತ್ತು {limit} ನಡುವಿನ ಪೂರ್ಣಸಂಖ್ಯೆಗಳಾಗಿರಬೇಕು; {upto} ಇದಕ್ಕೆ ಹೊಂದುವುದಿಲ್ಲ.",
    "parse.variable_exponent": "{upto} ಎಂಬುದರಲ್ಲಿರುವಂತೆ x ಇರುವ ಘಾತಗಳನ್ನು ಇನ್ನೂ ಬಳಸಲು ಆಗುವುದಿಲ್ಲ.",
    "parse.power_too_large": "{upto} ಎಂಬುದು ಪರಿಶೀಲಿಸಲು ತುಂಬಾ ದೊಡ್ಡದಾಗುತ್ತದೆ. ದಯವಿಟ್ಟು ಚಿಕ್ಕ ಸಂಖ್ಯೆಗಳು ಅಥವಾ ಘಾತಗಳನ್ನು ಬಳಸಿ.",
    "parse.bad_symbol": '{before} ಇರುವ "{symbol}" ನನಗೆ ಅರ್ಥವಾಗಲಿಲ್ಲ.{hint}',
    "parse.bad_number": "{before} ಇರುವ ಸಂಖ್ಯೆಯನ್ನು ಸರಿಯಾಗಿ ಬರೆದಿಲ್ಲ. ದಶಮಾಂಶಗಳನ್ನು 2.5 ಎಂಬಂತೆ ಬರೆಯಿರಿ.",
    "parse.no_equals": "ಸಮ ಚಿಹ್ನೆ ಇಲ್ಲ. ಸಮೀಕರಣಕ್ಕೆ ನಿಖರವಾಗಿ ಒಂದು ಸಮ ಚಿಹ್ನೆ ಬೇಕು.",
    "parse.many_equals": "ಒಂದಕ್ಕಿಂತ ಹೆಚ್ಚು ಸಮ ಚಿಹ್ನೆಗಳಿವೆ. ಸಮೀಕರಣಕ್ಕೆ ನಿಖರವಾಗಿ ಒಂದು ಬೇಕು.",
    "parse.empty_side.left": "ಸಮ ಚಿಹ್ನೆಯ ಎಡಭಾಗ ಖಾಲಿಯಾಗಿದೆ.",
    "parse.empty_side.right": "ಸಮ ಚಿಹ್ನೆಯ ಬಲಭಾಗ ಖಾಲಿಯಾಗಿದೆ.",
    "parse.missing_operand": "{upto} ನಂತರ ಏನೋ ಬಿಟ್ಟುಹೋಗಿದೆ.",
    "parse.double_sign": "{upto} ಎಂಬುದರಲ್ಲಿ ಎರಡು ಚಿಹ್ನೆಗಳು ಒಂದರ ನಂತರ ಒಂದು ಇವೆ. ಎರಡು ಋಣ ಚಿಹ್ನೆಗಳಿಗೆ ಆವರಣ ಬಳಸಿ, ಉದಾಹರಣೆಗೆ -(-3).",
    "parse.adjacent": "{upto} ಎಂಬುದರಲ್ಲಿ ಎರಡು ಅಂಶಗಳು ನಡುವೆ ಏನೂ ಇಲ್ಲದೆ ಪಕ್ಕಪಕ್ಕದಲ್ಲಿವೆ. ಗುಣಿಸಬೇಕೆಂದಿದ್ದರೆ, ಅವುಗಳ ನಡುವೆ * ಹಾಕಿ.",
    "parse.unclosed": "{before} ತೆರೆದ ಆವರಣವನ್ನು ಮುಚ್ಚಿಲ್ಲ.",
    "parse.extra_close": "{before} ಇರುವ ಮುಚ್ಚುವ ಆವರಣಕ್ಕೆ ತೆರೆಯುವ ಆವರಣವಿಲ್ಲ.",
    "parse.empty_brackets": "{before} ಇರುವ ಆವರಣಗಳು ಖಾಲಿಯಾಗಿವೆ.",
    "parse.ambiguous_division": '"{snippet}" ಎಂದರೆ ಏನು ಎಂದು ನನಗೆ ಖಚಿತವಿಲ್ಲ. ದಯವಿಟ್ಟು ಆವರಣ ಹಾಕಿ: {option_a} ಅಥವಾ {option_b} ಎಂದು ಟೈಪ್ ಮಾಡಿ.',
    "parse.ambiguous_exponent": '"{snippet}" ಎಂದರೆ ಏನು ಎಂದು ನನಗೆ ಖಚಿತವಿಲ್ಲ. ದಯವಿಟ್ಟು ಆವರಣ ಹಾಕಿ: {option_a} ಅಥವಾ {option_b} ಎಂದು ಟೈಪ್ ಮಾಡಿ.',
    "parse.unexpected": "{before} {symbol} ಬರುತ್ತದೆ ಎಂದು ನಾನು ನಿರೀಕ್ಷಿಸಿರಲಿಲ್ಲ.",
    "parse.where.after": "{snippet} ನಂತರ",
    "parse.where.start": "ಆರಂಭದಲ್ಲಿ",
    "parse.upto.start": '"ಆರಂಭ"',
    "parse.hint.letter": " ಚರಾಕ್ಷರವಾಗಿ x ಅಕ್ಷರವನ್ನು ಮಾತ್ರ ಬಳಸಬಹುದು.",
    "parse.hint.round": " ದುಂಡು ಆವರಣಗಳನ್ನು ( ಮತ್ತು ) ಬಳಸಿ.",
    "parse.hint.comma": " ದಶಮಾಂಶಗಳನ್ನು ಬಿಂದುವಿನೊಂದಿಗೆ ಬರೆಯಿರಿ, ಉದಾಹರಣೆಗೆ 2.5.",
    "parse.hint.power": " ಘಾತಗಳನ್ನು ^ ಬಳಸಿ ಬರೆಯಿರಿ, ಉದಾಹರಣೆಗೆ x^-1.",
    "parse.symbol.plus": "ಕೂಡಿಸುವ ಚಿಹ್ನೆ",
    "parse.symbol.minus": "ಕಳೆಯುವ ಚಿಹ್ನೆ",
    "parse.symbol.times": "ಗುಣಿಸುವ ಚಿಹ್ನೆ",
    "parse.symbol.division": "ಭಾಗಿಸುವ ಚಿಹ್ನೆ",
    "parse.symbol.power": "ಘಾತ ಚಿಹ್ನೆ",
    "parse.symbol.equals": "ಸಮ ಚಿಹ್ನೆ",
    "parse.symbol.open": "ತೆರೆಯುವ ಆವರಣ",
    "parse.symbol.close": "ಮುಚ್ಚುವ ಆವರಣ",
    "parse.symbol.end": "ಅಂತ್ಯ",
    "parse.symbol.number": "ಸಂಖ್ಯೆ",
    "parse.symbol.x": "x",
    "api.invalid.previous": "ಹಿಂದಿನ ಸಮೀಕರಣ ಸರಿಯಾದ ಬೀಜಗಣಿತವಲ್ಲ: {message}",
    "api.invalid.current": "ಪ್ರಸ್ತುತ ಸಮೀಕರಣ ಸರಿಯಾದ ಬೀಜಗಣಿತವಲ್ಲ: {message}",
    "api.blank.previous": "ಹಿಂದಿನ ಸಮೀಕರಣ ಖಾಲಿ ಇರಬಾರದು.",
    "api.blank.current": "ಪ್ರಸ್ತುತ ಸಮೀಕರಣ ಖಾಲಿ ಇರಬಾರದು.",
}

TEXT = {"hi-IN": _HI, "kn-IN": _KN}


# ---------------------------------------------------------------------------
# Lookup
# ---------------------------------------------------------------------------

def source_hash(english: str) -> str:
    """Short hash of the English sentence a translation was made from."""
    return hashlib.sha1(english.encode("utf-8")).hexdigest()[:10]


@lru_cache(maxsize=1)
def sources() -> dict:
    """{lang: {key: hash of the English it was translated from}}."""
    try:
        return json.loads(SOURCES_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def english_catalog() -> dict[str, str]:
    """Every English sentence a translation can be made from, by key."""
    from engine.explain import ENGLISH  # explain imports this module

    return {**ENGLISH, **ERRORS_ENGLISH}


def sentence(lang: str, key: str, english: str | None) -> str | None:
    """The `lang` sentence for `key`, or None if it is missing or out of date."""
    text = TEXT.get(lang, {}).get(key)
    if text is None or english is None:
        return None
    if sources().get(lang, {}).get(key) != source_hash(english):
        return None
    return text


def stale(lang: str) -> list[str]:
    """Translated keys whose English has changed since they were translated."""
    english = english_catalog()
    return sorted(key for key in TEXT[lang]
                  if key in english and sentence(lang, key, english[key]) is None)


def text(lang: str, key: str) -> str | None:
    """A catalog sentence in `lang` ("en-IN" included), or None."""
    english = english_catalog().get(key)
    return english if lang == "en-IN" else sentence(lang, key, english)


# ---------------------------------------------------------------------------
# Errors from the parser and the request
# ---------------------------------------------------------------------------

def parse_error_message(error, lang: str) -> str | None:
    """A ParseError's message in `lang`, or None if it cannot be written whole.

    Built from the error's kind, details and raw snippets, never by
    translating the English message.
    """
    snippets = getattr(error, "snippets", None)
    if lang == "en-IN":
        return getattr(error, "message", None)
    if not isinstance(snippets, dict):
        return None
    details = dict(getattr(error, "details", None) or {})
    key = f"parse.{error.kind}"
    if error.kind == "empty_side":
        key += f".{details.pop('side', '')}"
    template = text(lang, key)

    fields = dict(details)
    if snippets.get("before"):
        after = text(lang, "parse.where.after")
        fields["before"] = after.format(snippet=snippets["before"]) if after else None
    else:
        fields["before"] = text(lang, "parse.where.start")
    fields["upto"] = snippets.get("upto") or text(lang, "parse.upto.start")
    if "hint" in details:
        hint = details["hint"]
        fields["hint"] = text(lang, _HINTS[hint]) if hint in _HINTS else ("" if not hint else None)
    if error.kind == "unexpected":
        word = details.get("symbol")
        fields["symbol"] = text(lang, _SYMBOLS[word]) if word in _SYMBOLS else f'"{word}"'

    if template is None or any(value is None for value in fields.values()):
        return None
    try:
        return template.format(**fields)
    except (KeyError, IndexError, ValueError):
        return None


def invalid_equation(error, label: str, lang: str) -> str | None:
    """"The previous equation is not valid algebra: ..." in `lang`, or None."""
    wrapper = text(lang, f"api.invalid.{label}")
    message = parse_error_message(error, lang)
    if wrapper is None or message is None:
        return None
    return wrapper.format(message=message)


def blank_equation(label: str, lang: str) -> str | None:
    return text(lang, f"api.blank.{label}")
