"""Hindi and Kannada text for the explorer tree.

Owner: Member 4
See docs/explorer_audit.md (C1, B1-B8).

`localize_tree(tree, lang)` takes the English ExplorerNode tree built by
engine/explore.py and returns a copy whose spoken_quick, spoken_detailed and
spoken_context are in Hindi ("hi-IN") or Kannada ("kn-IN"). The ids, types,
roles, values and shape of the tree are unchanged, so the page can swap
languages without moving the student's place.

The text is written from each node's ROLE, mirroring the English sentences in
explore.py: a coefficient is explained as a coefficient, a group multiplier as
multiplying every part inside the brackets, an exponent as repeated
multiplication. Whole expressions are read with spoken bracket boundaries, so
nesting can be followed by ear.

The wording is a first draft for review by a native speaker who knows the
students' textbooks (docs/i18n_review.md). Every sentence lives in the
`_TEXT` tables below, one per language: change wording there, not in the code.
"""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, InvalidOperation
from string import Formatter
from typing import Any, Optional

from engine.marks import mark as _m, op as _op, to_runs

__all__ = ["LANGUAGES", "localize_tree"]

LANGUAGES = ("hi-IN", "kn-IN")

# A base longer than this many words is called "the base" after it is first
# read, as explore.py does (LONG_BASE_WORDS).
LONG_BASE_WORDS = 6

# ---------------------------------------------------------------------------
# Wording tables
#
# Placeholders: {a} {b} first and second part, {o} the other part, {n} a number,
# {v} a variable, {p} a whole phrase, {g} a group, {e} an exponent,
# {num} {den} numerator and denominator, {parent} the enclosing expression.
# ---------------------------------------------------------------------------

_HI = {
    "variables": {"x": "एक्स", "y": "वाई", "z": "ज़ेड", "a": "ए", "b": "बी", "n": "एन"},
    # reading an expression aloud
    "read": {
        "Add": "{a} धन {b}",
        "Sub": "{a} घटा {b}",
        "Mul": "{a} गुणा {b}",
        "Div": "{a} बटा {b}",
        "Pow": "{a} की घात {b}",
        "Equation": "{a} बराबर {b}",
        "neg": "ऋण {a}",
        "group": "कोष्ठक शुरू {a} कोष्ठक समाप्त",
        "fraction": "अंश {num} और हर {den} वाली भिन्न",
    },
    # names of parts, used in quick text and as nouns inside sentences
    "name": {
        "equation": "समीकरण",
        "left_side": "बायाँ पक्ष",
        "right_side": "दायाँ पक्ष",
        "coefficient": "गुणांक",
        "variable": "चर",
        "constant": "अचर पद",
        "group_multiplier": "गुणक",
        "base": "आधार",
        "exponent": "घातांक",
        "numerator": "अंश",
        "denominator": "हर",
        "number": "संख्या",
        "group": "कोष्ठक",
        "power": "घात",
        "fraction": "भिन्न",
        "Add": "जोड़",
        "Sub": "घटाव",
        "Mul": "गुणा",
        "Neg": "ऋण चिह्न",
        "term": "पद",
        "noun_Add": "योग",
        "noun_Sub": "अंतर",
        "noun_Mul": "गुणनफल",
        "noun_Pow": "व्यंजक",
        "base_ref": "आधार",
    },
    "group_quick": "कोष्ठक, जिसके अंदर {p} है",
    # detailed text (I)
    "equation": "पूरा समीकरण। यह बताता है कि बायाँ पक्ष, {a}, और दायाँ पक्ष, {b}, दोनों का मान बराबर है।",
    "side_left": "समीकरण का बायाँ पक्ष, यानी बराबर के चिह्न से पहले का सब कुछ।",
    "side_right": "समीकरण का दायाँ पक्ष, यानी बराबर के चिह्न के बाद का सब कुछ।",
    "side_reads": "इसे ऐसे पढ़ते हैं: {p}।",
    "side_just": "यह केवल {p} है।",
    "op_Add": "जोड़। यह {a} और {b} को जोड़ता है।",
    "op_Sub": "घटाव। यह {a} में से {b} घटाता है।",
    "op_Mul": "गुणा। यह {a} और {b} को आपस में गुणा करता है।",
    "op_Neg": "ऋण चिह्न। यह {a} का चिह्न बदल देता है।",
    "mul_term": "इसलिए {p} का अर्थ है {n} गुणा {v}।",
    "mul_power": "पहले घात निकाली जाती है, फिर उसे {n} से गुणा किया जाता है।",
    "mul_group": "इसलिए {n} पूरे कोष्ठक को गुणा करता है: {g}।",
    "op_group": "कोष्ठक। इसके अंदर {p} है, जिसे एक ही राशि माना जाता है। कोष्ठक के बाहर की क्रिया इस पूरी राशि पर होती है।",
    "op_power": "घात। आधार {a} है और घातांक {e} है।",
    "pow_2": "यानी {a} का वर्ग: {a} गुणा {a}।",
    "pow_3": "यानी {a} का घन: {a} गुणा {a} गुणा {a}।",
    "pow_n": "इसका अर्थ है कि {a} को {n} बार गुणनखंड के रूप में लिया जाता है।",
    "pow_other": "इसका अर्थ है {a} की घात {e}।",
    "op_fraction": "भिन्न। इसका अंश {num} है और हर {den} है। अंश ऊपर का भाग है और हर नीचे का भाग, इसलिए इस भिन्न का अर्थ है {num} को {den} से भाग देना।",
    "coefficient": "{n}, {v} का गुणांक है। यह बताता है कि {v} को {n} से गुणा किया गया है, इसलिए इस पद का अर्थ है {n} गुणा {v}।",
    "coefficient_power": "{n}, {p} का गुणांक है। यह बताता है कि {p} को {n} से गुणा किया गया है। घात केवल {v} पर लगती है, {n} पर नहीं।",
    "variable": "{v} चर है। यह एक अज्ञात संख्या है, जिसका मान हमें खोजना है।",
    "variable_coef": "यहाँ इसे {o} से गुणा किया गया है।",
    "constant": "{n} एक अचर पद है: एक साधारण संख्या, जो चर को गुणा नहीं करती।",
    "constant_neg": "ऋण चिह्न इसका चिह्न बदल देता है।",
    "multiplier": "{n}, {g} का गुणक है। यह पूरे कोष्ठक को गुणा करता है, इसलिए कोष्ठक के अंदर के हर भाग को {n} से गुणा किया जाता है। यह गुणांक नहीं है, क्योंकि यह चर को नहीं, पूरे कोष्ठक को गुणा करता है।",
    "base": "{n} घात का आधार है। यही संख्या खुद से गुणा होती है, और घातांक {e} बताता है कि कितनी बार।",
    "exponent_2": "{n} घातांक है। यह बताता है कि {a} को खुद से गुणा किया जाता है।",
    "exponent_n": "{n} घातांक है। यह बताता है कि {a} को {n} बार गुणनखंड के रूप में लिया जाता है।",
    "exponent_other": "{n} घातांक है। यह वह घात है जिस पर {a} को उठाया जाता है।",
    "exponent_note": "यह अचर पद या गुणांक नहीं है: यह किसी में जोड़ा नहीं जाता और किसी को गुणा नहीं करता। यह सिर्फ़ बताता है कि आधार कितनी बार गुणा होता है।",
    "numerator": "{n} भिन्न का अंश है: ऊपर का भाग, जिसे हर {den} से भाग दिया जाता है।",
    "denominator": "{n} भिन्न का हर है: नीचे का भाग, जिससे अंश {num} को भाग दिया जाता है। हर शून्य नहीं हो सकता।",
    "negated_part": "{n}, {o} ऋण {n} का संख्या वाला भाग है। ऋण चिह्न इसे इसका चिह्न देता है।",
    "plain_number": "{n} यहाँ एक साधारण संख्या है। यह गुणांक नहीं है, क्योंकि यह चर को गुणा नहीं करती, और अचर पद भी नहीं है, क्योंकि इसे जोड़ा या घटाया नहीं जाता।",
    # where a part sits in its parent ("it ...")
    "in_left": "यह समीकरण का बायाँ पक्ष है।",
    "in_right": "यह समीकरण का दायाँ पक्ष है।",
    "in_Neg": "ऋण चिह्न इसका चिह्न बदल देता है।",
    "in_Group": "यह कोष्ठक के अंदर की राशि है।",
    "in_Add_0": "इसमें {o} जोड़ा जाता है।",
    "in_Add_1": "इसे {o} में जोड़ा जाता है।",
    "in_Sub_0": "इसमें से {o} घटाया जाता है।",
    "in_Sub_1": "इसे {o} में से घटाया जाता है।",
    "in_Mul": "इसे {o} से गुणा किया जाता है।",
    "in_Mul_group": "इसे पूरे कोष्ठक से गुणा किया जाता है: {o}।",
    "in_Div_0": "यह भिन्न का अंश है, जिसका हर {o} है।",
    "in_Div_1": "यह भिन्न का हर है, जिसका अंश {o} है।",
    "in_Pow_0": "यह आधार है, और इसकी घात {o} है।",
    "in_Pow_1": "यह घातांक है, और इसका आधार {o} है।",
    # context text (C)
    "ctx_equation": "यह पूरा समीकरण है। बराबर का चिह्न इसे दो पक्षों में बाँटता है, और दोनों पक्षों का मान बराबर होना चाहिए।",
    "ctx_left": "{p}, समीकरण का बायाँ पक्ष है। दायाँ पक्ष {o} है।",
    "ctx_right": "{p}, समीकरण का दायाँ पक्ष है। बायाँ पक्ष {o} है।",
    "ctx_side_expression": "व्यंजक {p}",
    "region_left": "यह समीकरण के बाएँ पक्ष का हिस्सा है।",
    "region_right": "यह समीकरण के दाएँ पक्ष का हिस्सा है।",
    "ctx_multiplier": "गुणक {n} पूरे कोष्ठक को गुणा करता है: {g}। दोनों मिलकर गुणनफल {parent} बनाते हैं।",
    "ctx_base": "आधार {n} की घात {e} है। दोनों मिलकर {parent} बनाते हैं।",
    "ctx_exponent": "घातांक {n} आधार {a} पर लगता है। दोनों मिलकर {parent} बनाते हैं।",
    "ctx_numerator": "अंश {n} को हर {o} से भाग दिया जाता है। दोनों मिलकर {parent} बनाते हैं।",
    "ctx_denominator": "हर {n} से अंश {o} को भाग दिया जाता है। दोनों मिलकर {parent} बनाते हैं।",
    "ctx_group_one": "इसे एक ही राशि माना जाता है।",
    "ctx_coefficient": "गुणांक {n}, चर {v} का है: {v} को {n} से गुणा किया जाता है। दोनों मिलकर पद {parent} बनाते हैं।",
    "ctx_coefficient_power": "गुणांक {n}, {p} का है: {p} को {n} से गुणा किया जाता है। दोनों मिलकर पद {parent} बनाते हैं।",
    "ctx_variable_coef": "चर {v} को {o} से गुणा किया जाता है।",
    "sentence_end": "।",
}

_KN = {
    "variables": {"x": "ಎಕ್ಸ್", "y": "ವೈ", "z": "ಝಡ್", "a": "ಎ", "b": "ಬಿ", "n": "ಎನ್"},
    "read": {
        "Add": "{a} ಕೂಡಿಸು {b}",
        "Sub": "{a} ಕಳೆ {b}",
        "Mul": "{a} ಗುಣಿಸು {b}",
        "Div": "{a} ಭಾಗಿಸು {b}",
        "Pow": "{a} ಘಾತ {b}",
        "Equation": "{a} ಸಮ {b}",
        "neg": "ಋಣ {a}",
        "group": "ಆವರಣ ಪ್ರಾರಂಭ {a} ಆವರಣ ಅಂತ್ಯ",
        "fraction": "ಅಂಶ {num}, ಛೇದ {den} ಇರುವ ಭಿನ್ನರಾಶಿ",
    },
    "name": {
        "equation": "ಸಮೀಕರಣ",
        "left_side": "ಎಡಭಾಗ",
        "right_side": "ಬಲಭಾಗ",
        "coefficient": "ಸಹಗುಣಕ",
        "variable": "ಚರಾಕ್ಷರ",
        "constant": "ಸ್ಥಿರ ಪದ",
        "group_multiplier": "ಗುಣಕ",
        "base": "ಆಧಾರ",
        "exponent": "ಘಾತಾಂಕ",
        "numerator": "ಅಂಶ",
        "denominator": "ಛೇದ",
        "number": "ಸಂಖ್ಯೆ",
        "group": "ಆವರಣ",
        "power": "ಘಾತ",
        "fraction": "ಭಿನ್ನರಾಶಿ",
        "Add": "ಸಂಕಲನ",
        "Sub": "ವ್ಯವಕಲನ",
        "Mul": "ಗುಣಾಕಾರ",
        "Neg": "ಋಣ ಚಿಹ್ನೆ",
        "term": "ಪದ",
        "noun_Add": "ಮೊತ್ತ",
        "noun_Sub": "ವ್ಯತ್ಯಾಸ",
        "noun_Mul": "ಗುಣಲಬ್ಧ",
        "noun_Pow": "ವ್ಯಂಜಕ",
        "base_ref": "ಆಧಾರ",
    },
    "group_quick": "ಆವರಣ, ಒಳಗೆ {p}",
    "equation": "ಸಂಪೂರ್ಣ ಸಮೀಕರಣ. ಎಡಭಾಗ, {a}, ಮತ್ತು ಬಲಭಾಗ, {b}, ಇವೆರಡರ ಮೌಲ್ಯ ಸಮ ಎಂದು ಇದು ಹೇಳುತ್ತದೆ.",
    "side_left": "ಸಮೀಕರಣದ ಎಡಭಾಗ, ಅಂದರೆ ಸಮ ಚಿಹ್ನೆಯ ಮೊದಲು ಇರುವುದೆಲ್ಲ.",
    "side_right": "ಸಮೀಕರಣದ ಬಲಭಾಗ, ಅಂದರೆ ಸಮ ಚಿಹ್ನೆಯ ನಂತರ ಇರುವುದೆಲ್ಲ.",
    "side_reads": "ಇದನ್ನು ಹೀಗೆ ಓದುತ್ತಾರೆ: {p}.",
    "side_just": "ಇದು ಕೇವಲ {p}.",
    "op_Add": "ಸಂಕಲನ. ಇದು {a} ಮತ್ತು {b} ಅನ್ನು ಕೂಡಿಸುತ್ತದೆ.",
    "op_Sub": "ವ್ಯವಕಲನ. ಇದು {a} ಎಂಬುದರಿಂದ {b} ಅನ್ನು ಕಳೆಯುತ್ತದೆ.",
    "op_Mul": "ಗುಣಾಕಾರ. ಇದು {a} ಮತ್ತು {b} ಅನ್ನು ಪರಸ್ಪರ ಗುಣಿಸುತ್ತದೆ.",
    "op_Neg": "ಋಣ ಚಿಹ್ನೆ. ಇದು {a} ಎಂಬುದರ ಚಿಹ್ನೆಯನ್ನು ಬದಲಿಸುತ್ತದೆ.",
    "mul_term": "ಆದ್ದರಿಂದ {p} ಎಂದರೆ {n} ಗುಣಿಸು {v}.",
    "mul_power": "ಮೊದಲು ಘಾತವನ್ನು ಲೆಕ್ಕಹಾಕಿ, ನಂತರ ಅದನ್ನು {n} ಎಂಬ ಸಂಖ್ಯೆಯಿಂದ ಗುಣಿಸಲಾಗುತ್ತದೆ.",
    "mul_group": "ಆದ್ದರಿಂದ {n} ಇಡೀ ಆವರಣವನ್ನು ಗುಣಿಸುತ್ತದೆ: {g}.",
    "op_group": "ಆವರಣ. ಇದರ ಒಳಗೆ {p} ಇದೆ; ಅದನ್ನು ಒಂದೇ ಮೌಲ್ಯವಾಗಿ ಪರಿಗಣಿಸಲಾಗುತ್ತದೆ. ಆವರಣದ ಹೊರಗಿನ ಕ್ರಿಯೆ ಈ ಇಡೀ ಮೌಲ್ಯಕ್ಕೆ ಅನ್ವಯಿಸುತ್ತದೆ.",
    "op_power": "ಘಾತ. ಆಧಾರ {a}, ಘಾತಾಂಕ {e}.",
    "pow_2": "ಅಂದರೆ {a} ಎಂಬುದರ ವರ್ಗ: {a} ಗುಣಿಸು {a}.",
    "pow_3": "ಅಂದರೆ {a} ಎಂಬುದರ ಘನ: {a} ಗುಣಿಸು {a} ಗುಣಿಸು {a}.",
    "pow_n": "ಅಂದರೆ {a} ಎಂಬುದನ್ನು {n} ಬಾರಿ ಅಪವರ್ತನವಾಗಿ ಬಳಸಲಾಗುತ್ತದೆ.",
    "pow_other": "ಅಂದರೆ {a} ಎಂಬುದನ್ನು {e} ಘಾತಕ್ಕೆ ಏರಿಸಲಾಗುತ್ತದೆ.",
    "op_fraction": "ಭಿನ್ನರಾಶಿ. ಇದರ ಅಂಶ {num}, ಛೇದ {den}. ಅಂಶ ಮೇಲಿನ ಭಾಗ, ಛೇದ ಕೆಳಗಿನ ಭಾಗ. ಆದ್ದರಿಂದ ಈ ಭಿನ್ನರಾಶಿ ಎಂದರೆ {num} ಅನ್ನು {den} ಎಂಬುದರಿಂದ ಭಾಗಿಸುವುದು.",
    "coefficient": "{n} ಎಂಬುದು {v} ಎಂಬ ಚರಾಕ್ಷರದ ಸಹಗುಣಕ. ಅಂದರೆ {v} ಅನ್ನು {n} ಎಂಬ ಸಂಖ್ಯೆಯಿಂದ ಗುಣಿಸಲಾಗಿದೆ, ಆದ್ದರಿಂದ ಈ ಪದದ ಅರ್ಥ {n} ಗುಣಿಸು {v}.",
    "coefficient_power": "{n} ಎಂಬುದು {p} ಎಂಬುದರ ಸಹಗುಣಕ. ಅಂದರೆ {p} ಅನ್ನು {n} ಎಂಬ ಸಂಖ್ಯೆಯಿಂದ ಗುಣಿಸಲಾಗಿದೆ. ಘಾತವು ಕೇವಲ {v} ಎಂಬುದಕ್ಕೆ ಅನ್ವಯಿಸುತ್ತದೆ, {n} ಎಂಬ ಸಂಖ್ಯೆಗೆ ಅಲ್ಲ.",
    "variable": "{v} ಎಂಬುದು ಚರಾಕ್ಷರ. ಇದು ನಾವು ಕಂಡುಹಿಡಿಯಬೇಕಾದ ಅಜ್ಞಾತ ಸಂಖ್ಯೆ.",
    "variable_coef": "ಇಲ್ಲಿ ಇದನ್ನು {o} ಎಂಬುದರಿಂದ ಗುಣಿಸಲಾಗಿದೆ.",
    "constant": "{n} ಒಂದು ಸ್ಥಿರ ಪದ: ಚರಾಕ್ಷರವನ್ನು ಗುಣಿಸದ ಸಾಮಾನ್ಯ ಸಂಖ್ಯೆ.",
    "constant_neg": "ಋಣ ಚಿಹ್ನೆ ಇದರ ಚಿಹ್ನೆಯನ್ನು ಬದಲಿಸುತ್ತದೆ.",
    "multiplier": "{n} ಎಂಬುದು {g} ಎಂಬ ಆವರಣದ ಗುಣಕ. ಇದು ಇಡೀ ಆವರಣವನ್ನು ಗುಣಿಸುತ್ತದೆ, ಆದ್ದರಿಂದ ಆವರಣದ ಒಳಗಿನ ಪ್ರತಿಯೊಂದು ಭಾಗವನ್ನು {n} ಎಂಬ ಸಂಖ್ಯೆಯಿಂದ ಗುಣಿಸಲಾಗುತ್ತದೆ. ಇದು ಸಹಗುಣಕವಲ್ಲ, ಏಕೆಂದರೆ ಇದು ಚರಾಕ್ಷರವನ್ನಲ್ಲ, ಇಡೀ ಆವರಣವನ್ನು ಗುಣಿಸುತ್ತದೆ.",
    "base": "{n} ಎಂಬುದು ಘಾತದ ಆಧಾರ. ಇದೇ ಸಂಖ್ಯೆಯನ್ನು ಅದರಿಂದಲೇ ಗುಣಿಸಲಾಗುತ್ತದೆ; ಎಷ್ಟು ಬಾರಿ ಎಂಬುದನ್ನು ಘಾತಾಂಕ {e} ಹೇಳುತ್ತದೆ.",
    "exponent_2": "{n} ಎಂಬುದು ಘಾತಾಂಕ. {a} ಎಂಬುದನ್ನು ಅದರಿಂದಲೇ ಗುಣಿಸಲಾಗುತ್ತದೆ ಎಂದು ಇದು ಸೂಚಿಸುತ್ತದೆ.",
    "exponent_n": "{n} ಎಂಬುದು ಘಾತಾಂಕ. {a} ಎಂಬುದನ್ನು {n} ಬಾರಿ ಅಪವರ್ತನವಾಗಿ ಬಳಸಲಾಗುತ್ತದೆ ಎಂದು ಇದು ಸೂಚಿಸುತ್ತದೆ.",
    "exponent_other": "{n} ಎಂಬುದು ಘಾತಾಂಕ. ಇದು {a} ಎಂಬುದನ್ನು ಏರಿಸುವ ಘಾತ.",
    "exponent_note": "ಇದು ಸ್ಥಿರ ಪದ ಅಥವಾ ಸಹಗುಣಕವಲ್ಲ: ಇದನ್ನು ಯಾವುದಕ್ಕೂ ಕೂಡಿಸುವುದಿಲ್ಲ, ಇದು ಯಾವುದನ್ನೂ ಗುಣಿಸುವುದಿಲ್ಲ. ಆಧಾರವನ್ನು ಎಷ್ಟು ಬಾರಿ ಗುಣಿಸಬೇಕು ಎಂಬುದನ್ನು ಮಾತ್ರ ಇದು ಹೇಳುತ್ತದೆ.",
    "numerator": "{n} ಎಂಬುದು ಭಿನ್ನರಾಶಿಯ ಅಂಶ: ಮೇಲಿನ ಭಾಗ. ಇದನ್ನು ಛೇದ {den} ಎಂಬುದರಿಂದ ಭಾಗಿಸಲಾಗುತ್ತದೆ.",
    "denominator": "{n} ಎಂಬುದು ಭಿನ್ನರಾಶಿಯ ಛೇದ: ಕೆಳಗಿನ ಭಾಗ. ಅಂಶ {num} ಅನ್ನು ಇದರಿಂದ ಭಾಗಿಸಲಾಗುತ್ತದೆ. ಛೇದ ಸೊನ್ನೆ ಆಗಿರಬಾರದು.",
    "negated_part": "{n} ಎಂಬುದು ಋಣ {n} ಎಂಬ {o}ದ ಸಂಖ್ಯಾ ಭಾಗ. ಋಣ ಚಿಹ್ನೆ ಇದಕ್ಕೆ ಚಿಹ್ನೆಯನ್ನು ನೀಡುತ್ತದೆ.",
    "plain_number": "{n} ಇಲ್ಲಿ ಒಂದು ಸಾಮಾನ್ಯ ಸಂಖ್ಯೆ. ಇದು ಸಹಗುಣಕವಲ್ಲ, ಏಕೆಂದರೆ ಇದು ಚರಾಕ್ಷರವನ್ನು ಗುಣಿಸುವುದಿಲ್ಲ; ಸ್ಥಿರ ಪದವೂ ಅಲ್ಲ, ಏಕೆಂದರೆ ಇದನ್ನು ಕೂಡಿಸುವುದಿಲ್ಲ ಅಥವಾ ಕಳೆಯುವುದಿಲ್ಲ.",
    "in_left": "ಇದು ಸಮೀಕರಣದ ಎಡಭಾಗ.",
    "in_right": "ಇದು ಸಮೀಕರಣದ ಬಲಭಾಗ.",
    "in_Neg": "ಋಣ ಚಿಹ್ನೆ ಇದರ ಚಿಹ್ನೆಯನ್ನು ಬದಲಿಸುತ್ತದೆ.",
    "in_Group": "ಇದು ಆವರಣದ ಒಳಗಿನ ಮೌಲ್ಯ.",
    "in_Add_0": "ಇದಕ್ಕೆ {o} ಅನ್ನು ಕೂಡಿಸಲಾಗುತ್ತದೆ.",
    "in_Add_1": "ಇದನ್ನು {o} ಎಂಬುದಕ್ಕೆ ಕೂಡಿಸಲಾಗುತ್ತದೆ.",
    "in_Sub_0": "ಇದರಿಂದ {o} ಅನ್ನು ಕಳೆಯಲಾಗುತ್ತದೆ.",
    "in_Sub_1": "ಇದನ್ನು {o} ಎಂಬುದರಿಂದ ಕಳೆಯಲಾಗುತ್ತದೆ.",
    "in_Mul": "ಇದನ್ನು {o} ಎಂಬುದರಿಂದ ಗುಣಿಸಲಾಗುತ್ತದೆ.",
    "in_Mul_group": "ಇದನ್ನು ಇಡೀ ಆವರಣದಿಂದ ಗುಣಿಸಲಾಗುತ್ತದೆ: {o}.",
    "in_Div_0": "ಇದು ಭಿನ್ನರಾಶಿಯ ಅಂಶ; ಅದರ ಛೇದ {o}.",
    "in_Div_1": "ಇದು ಭಿನ್ನರಾಶಿಯ ಛೇದ; ಅದರ ಅಂಶ {o}.",
    "in_Pow_0": "ಇದು ಆಧಾರ; ಇದರ ಘಾತಾಂಕ {o}.",
    "in_Pow_1": "ಇದು ಘಾತಾಂಕ; ಇದರ ಆಧಾರ {o}.",
    "ctx_equation": "ಇದು ಸಂಪೂರ್ಣ ಸಮೀಕರಣ. ಸಮ ಚಿಹ್ನೆಯು ಇದನ್ನು ಎರಡು ಭಾಗಗಳಾಗಿ ವಿಂಗಡಿಸುತ್ತದೆ; ಎರಡೂ ಭಾಗಗಳ ಮೌಲ್ಯ ಸಮವಾಗಿರಬೇಕು.",
    "ctx_left": "{p}, ಸಮೀಕರಣದ ಎಡಭಾಗ. ಬಲಭಾಗ {o}.",
    "ctx_right": "{p}, ಸಮೀಕರಣದ ಬಲಭಾಗ. ಎಡಭಾಗ {o}.",
    "ctx_side_expression": "{p} ಎಂಬ ವ್ಯಂಜಕ",
    "region_left": "ಇದು ಸಮೀಕರಣದ ಎಡಭಾಗದಲ್ಲಿದೆ.",
    "region_right": "ಇದು ಸಮೀಕರಣದ ಬಲಭಾಗದಲ್ಲಿದೆ.",
    "ctx_multiplier": "ಗುಣಕ {n} ಇಡೀ ಆವರಣವನ್ನು ಗುಣಿಸುತ್ತದೆ: {g}. ಇವೆರಡೂ ಸೇರಿ {parent} ಎಂಬ ಗುಣಲಬ್ಧವಾಗುತ್ತದೆ.",
    "ctx_base": "ಆಧಾರ {n}, ಇದರ ಘಾತಾಂಕ {e}. ಇವೆರಡೂ ಸೇರಿ {parent} ಆಗುತ್ತದೆ.",
    "ctx_exponent": "ಘಾತಾಂಕ {n}, ಇದರ ಆಧಾರ {a}. ಇವೆರಡೂ ಸೇರಿ {parent} ಆಗುತ್ತದೆ.",
    "ctx_numerator": "ಅಂಶ {n} ಅನ್ನು ಛೇದ {o} ಎಂಬುದರಿಂದ ಭಾಗಿಸಲಾಗುತ್ತದೆ. ಇವೆರಡೂ ಸೇರಿ {parent} ಆಗುತ್ತದೆ.",
    "ctx_denominator": "ಛೇದ {n} ಎಂಬುದರಿಂದ ಅಂಶ {o} ಅನ್ನು ಭಾಗಿಸಲಾಗುತ್ತದೆ. ಇವೆರಡೂ ಸೇರಿ {parent} ಆಗುತ್ತದೆ.",
    "ctx_group_one": "ಇದನ್ನು ಒಂದೇ ಮೌಲ್ಯವಾಗಿ ಪರಿಗಣಿಸಲಾಗುತ್ತದೆ.",
    "ctx_coefficient": "ಸಹಗುಣಕ {n}, {v} ಎಂಬ ಚರಾಕ್ಷರಕ್ಕೆ ಸೇರಿದೆ: {v} ಅನ್ನು {n} ಎಂಬ ಸಂಖ್ಯೆಯಿಂದ ಗುಣಿಸಲಾಗುತ್ತದೆ. ಇವೆರಡೂ ಸೇರಿ {parent} ಎಂಬ ಪದವಾಗುತ್ತದೆ.",
    "ctx_coefficient_power": "ಸಹಗುಣಕ {n}, {p} ಎಂಬುದಕ್ಕೆ ಸೇರಿದೆ: {p} ಅನ್ನು {n} ಎಂಬ ಸಂಖ್ಯೆಯಿಂದ ಗುಣಿಸಲಾಗುತ್ತದೆ. ಇವೆರಡೂ ಸೇರಿ {parent} ಎಂಬ ಪದವಾಗುತ್ತದೆ.",
    "ctx_variable_coef": "{v} ಎಂಬ ಚರಾಕ್ಷರವನ್ನು {o} ಎಂಬುದರಿಂದ ಗುಣಿಸಲಾಗುತ್ತದೆ.",
    "sentence_end": ".",
}

_TEXT = {"hi-IN": _HI, "kn-IN": _KN}

_OPERATOR_TYPES = {"Add", "Sub", "Mul", "Neg"}
_SIDE_WORDS = ("left", "right")


# ---------------------------------------------------------------------------
# Small predicates on ExplorerNode dicts
# ---------------------------------------------------------------------------


def _kids(d: dict) -> list:
    return d.get("children") or []


def _is_leaf(d: dict) -> bool:
    return d["type"] in ("Number", "Variable")


def _is_negated_number(d: dict) -> bool:
    kids = _kids(d)
    return d["type"] == "Neg" and len(kids) == 1 and kids[0]["type"] == "Number"


def _is_numeric_factor(d: dict) -> bool:
    return d["type"] == "Number" or _is_negated_number(d)


def _is_powered_variable(d: dict) -> bool:
    kids = _kids(d)
    return d["type"] == "Pow" and bool(kids) and kids[0]["type"] == "Variable"


def _whole_number(value: Any) -> Optional[Decimal]:
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return d if d == d.to_integral_value() else None


def _other(parent: dict, index: int) -> Optional[dict]:
    kids = _kids(parent)
    return kids[1 - index] if len(kids) == 2 else None


# ---------------------------------------------------------------------------
# The localizer for one language
# ---------------------------------------------------------------------------


class _Localizer:
    def __init__(self, lang: str):
        self.t = _TEXT[lang]

    # -- words -------------------------------------------------------------

    def fmt(self, key: str, **values: str) -> str:
        return self.t[key].format(**values)

    def name(self, key: str) -> str:
        return self.t["name"][key]

    def var(self, d: dict) -> str:
        value = str(d.get("value") or "x")
        return _m(d.get("id"), self.t["variables"].get(value.lower(), value))

    def number(self, d: dict) -> str:
        """A number, or a negated number read as "minus n" (B4)."""
        if _is_negated_number(d):
            return _m(d.get("id"), _fill_op(self.t["read"]["neg"], d.get("id"), a=_kids(d)[0]["value"]))
        return _m(d.get("id"), str(d["value"]))

    # -- reading a whole expression aloud (B5: brackets are spoken) ---------

    def read(self, d: dict) -> str:
        """The expression read aloud, tagged with the node's id; the words of
        an operator template ("धन" in "{a} धन {b}") with its operator."""
        return _m(d.get("id"), self._read(d))

    def _read(self, d: dict) -> str:
        t, kids, r, i = d["type"], _kids(d), self.t["read"], d.get("id")
        if t == "Number":
            return str(d["value"])
        if t == "Variable":
            return self.var(d)
        if t == "Neg":
            return _fill_op(r["neg"], i, a=self.read(kids[0]))
        if t == "Group":
            return r["group"].format(a=self.read(kids[0]))
        a, b = kids
        if t == "Div":
            simple = all(_is_leaf(k) or _is_negated_number(k) for k in kids)
            if simple:
                return _fill_op(r["Div"], i, a=self.read(a), b=self.read(b))
            return r["fraction"].format(num=self.read(a), den=self.read(b))
        if t == "Mul" and _is_numeric_factor(a) and b["type"] == "Variable":
            return f"{self.read(a)} {self.read(b)}"  # 3x -> "3 एक्स"
        return _fill_op(r[t], i, a=self.read(a), b=self.read(b))

    def base_ref(self, text: str) -> str:
        return self.name("base_ref") if len(text.split()) > LONG_BASE_WORDS else text

    # -- naming a part by its role (B1) -------------------------------------

    def label(self, d: dict) -> str:
        return _m(d.get("id"), self._label(d))

    def _label(self, d: dict) -> str:
        t, role = d["type"], d.get("role")
        if t == "Number":
            word = role if role in (
                "coefficient", "constant", "group_multiplier", "base", "exponent",
                "numerator", "denominator",
            ) else "number"
            return f"{self.name(word)} {d['value']}"
        if t == "Variable":
            return f"{self.name('variable')} {self.var(d)}"
        if t == "Neg" and role in ("coefficient", "group_multiplier"):
            return f"{self.name(role)} {self.number(d)}"
        if t in ("Neg", "Group", "Div"):
            return self.read(d)
        if t == "Mul" and self._is_term(d):
            return f"{self.name('term')} {self.read(d)}"
        return f"{self.name('noun_' + t)} {self.read(d)}"

    @staticmethod
    def _is_term(d: dict) -> bool:
        kids = _kids(d)
        if len(kids) != 2:
            return False
        for n, other in ((0, 1), (1, 0)):
            if _is_numeric_factor(kids[n]) and (
                kids[other]["type"] == "Variable" or _is_powered_variable(kids[other])
            ):
                return True
        return False

    # -- quick text (Space, and what an arrow move announces) ---------------

    def quick(self, d: dict) -> str:
        t, role = d["type"], d.get("role")
        if role == "equation":
            return self.name("equation")
        if role in ("left_side", "right_side"):
            # A side that is a single number or variable says what it is (B3).
            if _is_leaf(d):
                return f"{self.name(role)} {self.var(d) if t == 'Variable' else d['value']}"
            if _is_negated_number(d):
                return f"{self.name(role)} {self.number(d)}"
            return self.name(role)
        if role == "variable":
            return f"{self.name('variable')} {self.var(d)}"
        if role == "group":
            return self.fmt("group_quick", p=self.read(_kids(d)[0]))
        if role in ("power", "fraction"):
            return self.name(role)
        if role == "operator":
            if _is_negated_number(d):
                return self.number(d)  # "ऋण 2"
            return self.name(t)
        # numbers (and negated numbers) in a role: always with their value (B3)
        word = role if role in self.t["name"] else "number"
        return f"{self.name(word)} {self.number(d)}"

    # -- where a part sits in its parent ------------------------------------

    def placement(self, d: dict, parent: dict, index: int) -> str:
        pt = parent["type"]
        if pt == "Equation":
            return self.fmt("in_" + _SIDE_WORDS[index])
        if pt in ("Neg", "Group"):
            return self.fmt("in_" + pt)
        other = _other(parent, index)
        if pt in ("Add", "Sub"):
            return self.fmt(f"in_{pt}_{index}", o=self.label(other))
        if pt == "Mul":
            # "whole" only when the other factor really is a bracket (B2)
            if other["type"] == "Group":
                return self.fmt("in_Mul_group", o=self.read(other))
            return self.fmt("in_Mul", o=self.label(other))
        return self.fmt(f"in_{pt}_{index}", o=self.read(other))  # Div, Pow

    def where_it_sits(self, d: dict, parent: Optional[dict], index: int) -> str:
        if parent is None or parent["type"] == "Equation":
            return ""
        if parent["type"] in ("Pow", "Div", "Group") or d["type"] == "Group":
            return self.placement(d, parent, index)
        return ""

    # -- detailed text (I) --------------------------------------------------

    def operation(self, d: dict) -> str:
        t, kids = d["type"], _kids(d)
        if t == "Group":
            return self.fmt("op_group", p=self.read(kids[0]))
        if t == "Div":
            return self.fmt("op_fraction", num=self.read(kids[0]), den=self.read(kids[1]))
        if t == "Pow":
            return self.power(d)
        if t == "Neg":
            return self.fmt("op_Neg", a=self.label(kids[0]))
        a, b = kids
        text = self.fmt("op_" + t, a=self.label(a), b=self.label(b))
        if t != "Mul":
            return text
        if _is_numeric_factor(a) and b["type"] == "Variable":
            return f"{text} {self.fmt('mul_term', p=self.read(d), n=self.number(a), v=self.var(b))}"
        for num, powered in ((0, 1), (1, 0)):
            if _is_numeric_factor(kids[num]) and _is_powered_variable(kids[powered]):
                return f"{text} {self.fmt('mul_power', n=self.number(kids[num]))}"
        for g, other in ((1, 0), (0, 1)):
            if kids[g]["type"] == "Group" and _is_numeric_factor(kids[other]):
                return f"{text} {self.fmt('mul_group', n=self.number(kids[other]), g=self.read(kids[g]))}"
        return text

    def power(self, d: dict) -> str:
        base, exp = _kids(d)
        b, e = self.read(base), self.read(exp)
        head = self.fmt("op_power", a=b, e=e)
        b = self.base_ref(b)
        n = _whole_number(exp["value"]) if exp["type"] == "Number" else None
        if n == 2:
            return f"{head} {self.fmt('pow_2', a=b)}"
        if n == 3:
            return f"{head} {self.fmt('pow_3', a=b)}"
        if n is not None and n > 3:
            return f"{head} {self.fmt('pow_n', a=b, n=exp['value'])}"
        return f"{head} {self.fmt('pow_other', a=b, e=e)}"

    def detailed(self, d: dict, parent: Optional[dict], index: int) -> str:
        role, t = d.get("role"), d["type"]
        kids = _kids(d)
        if role == "equation":
            return self.fmt("equation", a=self.read(kids[0]), b=self.read(kids[1]))
        if role in ("left_side", "right_side"):
            base = self.fmt("side_" + _SIDE_WORDS[index])
            if t in _OPERATOR_TYPES or t in ("Group", "Div", "Pow"):
                return _join(base, self.fmt("side_reads", p=self.read(d)), self.operation(d))
            return _join(base, self.fmt("side_just", p=self.label(d)))
        if role in ("operator", "power", "group", "fraction"):
            return _join(self.operation(d), self.where_it_sits(d, parent, index))

        sibling = _other(parent, index) if parent is not None else None
        pkids = _kids(parent) if parent is not None else []
        n = self.number(d) if t in ("Number", "Neg") else ""
        if role == "group_multiplier":
            group = next(k for k in pkids if k["type"] == "Group")
            return self.fmt("multiplier", n=n, g=self.read(group))
        if role == "base":
            return self.fmt("base", n=n, e=self.read(pkids[1]))
        if role == "exponent":
            b = self.base_ref(self.read(pkids[0]))
            whole = _whole_number(d["value"])
            if whole == 2:
                meaning = self.fmt("exponent_2", n=n, a=b)
            elif whole is not None and whole > 2:
                meaning = self.fmt("exponent_n", n=n, a=b)
            else:
                meaning = self.fmt("exponent_other", n=n, a=b)
            return _join(meaning, self.fmt("exponent_note"))
        if role == "numerator":
            return self.fmt("numerator", n=n, den=self.read(pkids[1]))
        if role == "denominator":
            return self.fmt("denominator", n=n, num=self.read(pkids[0]))
        if role == "coefficient" and sibling is not None and sibling["type"] == "Pow":
            return self.fmt(
                "coefficient_power", n=n, p=self.read(sibling), v=self.read(_kids(sibling)[0])
            )
        if role == "coefficient":
            v = self.var(sibling) if sibling is not None else self.var({"value": "x"})
            return self.fmt("coefficient", n=n, v=v)
        if role == "variable":
            text = self.fmt("variable", v=self.var(d))
            if sibling is not None and sibling.get("role") == "coefficient":
                text = _join(text, self.fmt("variable_coef", o=self.label(sibling)))
            return _join(text, self.where_it_sits(d, parent, index))
        if role == "constant":
            text = self.fmt("constant", n=n)
            if parent is not None and parent["type"] == "Neg":
                return _join(text, self.fmt("constant_neg"))
            if parent is not None:
                return _join(text, self.placement(d, parent, index))
            return text
        if parent is not None and _is_negated_number(parent) and parent.get("role") in (
            "coefficient", "group_multiplier",
        ):
            return self.fmt("negated_part", n=n, o=self.name(parent["role"]))
        return self.fmt("plain_number", n=n)

    # -- context text (C) ---------------------------------------------------

    def context(self, d: dict, index: int, trail: list) -> str:
        role, t = d.get("role"), d["type"]
        if role == "equation":
            return self.fmt("ctx_equation")
        parent = trail[-1][0]
        if parent["type"] == "Equation":
            other = self.read(_kids(parent)[1 - index])
            if t in _OPERATOR_TYPES and not _is_negated_number(d):
                subject = self.fmt("ctx_side_expression", p=self.read(d))
            else:
                subject = self.label(d)
            return self.fmt("ctx_" + _SIDE_WORDS[index], p=subject, o=other)

        side = _SIDE_WORDS[trail[1][1]]
        region = "" if parent["type"] in ("Group", "Pow", "Div") else self.fmt("region_" + side)
        sibling = _other(parent, index)
        n = self.number(d) if t in ("Number", "Neg") else ""

        if role == "group_multiplier":
            return _join(
                self.fmt("ctx_multiplier", n=n, g=self.read(sibling), parent=self.read(parent)),
                region,
            )
        if role == "base":
            return _join(
                self.fmt("ctx_base", n=n, e=self.read(sibling), parent=self.read(parent)), region
            )
        if role == "exponent":
            return _join(
                self.fmt("ctx_exponent", n=n, a=self.read(sibling), parent=self.read(parent)),
                region,
            )
        if role in ("numerator", "denominator"):
            return _join(
                self.fmt("ctx_" + role, n=n, o=self.read(sibling), parent=self.read(parent)),
                region,
            )
        if role == "group":
            return _join(
                self.label(d) + self.t["sentence_end"],
                self.placement(d, parent, index),
                self.fmt("ctx_group_one"),
                region,
            )
        if role == "coefficient" and sibling is not None and sibling["type"] == "Pow":
            return self.fmt(
                "ctx_coefficient_power", n=n, p=self.read(sibling), parent=self.read(parent)
            )
        if role == "coefficient":
            return self.fmt(
                "ctx_coefficient", n=n, v=self.var(sibling), parent=self.read(parent)
            )
        if role == "variable" and sibling is not None and sibling.get("role") == "coefficient":
            return _join(
                self.fmt("ctx_variable_coef", v=self.var(d), o=self.label(sibling)), region
            )
        return _join(
            self.label(d) + self.t["sentence_end"], self.placement(d, parent, index), region
        )

    # -- whole tree ---------------------------------------------------------

    def annotate(self, d: dict, index: int, trail: list) -> None:
        parent = trail[-1][0] if trail else None
        quick = self.quick(d)
        detailed = self.detailed(d, parent, index)
        context = self.context(d, index, trail)
        for i, child in enumerate(_kids(d)):
            self.annotate(child, i, trail + [(d, index)])
        # Plain text plus the runs the page highlights by (engine/marks.py).
        runs = {}
        for field, text in (("quick", quick), ("detailed", detailed), ("context", context)):
            d["spoken_" + field], runs[field] = to_runs(text)
        d["spoken_runs"] = runs


def _fill_op(template: str, node_id: Optional[str], **values: str) -> str:
    """`template.format(**values)` with the template's own words (the operator,
    "धन" in "{a} धन {b}") tagged as the operator of `node_id`. Surrounding
    spaces stay outside the mark."""
    out = []
    for literal, field, spec, conversion in Formatter().parse(template):
        core = literal.strip()
        if core:
            start = literal.index(core)
            literal = literal[:start] + _op(node_id, core) + literal[start + len(core):]
        out.append(literal)
        if field is not None:
            out.append(format(values[field], spec or ""))
    return "".join(out)


def _join(*parts: str) -> str:
    return " ".join(p.strip() for p in parts if p and p.strip())


def localize_tree(tree: dict, lang: str) -> dict:
    """Return a copy of an English ExplorerNode tree with its spoken text in
    `lang` ("hi-IN" or "kn-IN"). Raises ValueError for any other language."""
    if lang not in _TEXT:
        raise ValueError(f"Unsupported explorer language {lang!r}; use one of {', '.join(LANGUAGES)}")
    out = deepcopy(tree)
    _Localizer(lang).annotate(out, 0, [])
    return out
