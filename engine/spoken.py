"""Maths in words for checker results that are read aloud (dec9.md §2).

``speakable`` takes a finished sentence from ``engine/explain.py`` (or a typed
equation) and changes only its maths, so a voice does not read ``10/3`` as a
date or ``-4`` as "dash 4":

    x = 10/3   -> x equals 10 over 3      ("over", as engine/speak.py says it)
    -4         -> negative 4
    2x - 8     -> 2x minus 8
    2x + 6     -> 2x plus 6
    3 × x      -> 3 times x
    √5, 2√2    -> square root of 5, 2 times the square root of 2
    x^2        -> x squared

Hindi and Kannada use the explorer's maths words (engine/explore_i18n.py,
"read") and spell x out, so the student hears the same word in both parts:
``x = 10/3`` -> "एक्स बराबर 10 बटा 3", "ಎಕ್ಸ್ ಸಮ 10 ಭಾಗಿಸು 3".

Digits stay as digits: Bulbul reads them well. The screen keeps the symbols;
only the spoken copy (``explanation.spoken``) goes through here.
"""

from __future__ import annotations

import re

WORDS = {
    "en-IN": {
        "equals": "equals", "over": "over", "plus": "plus", "minus": "minus",
        "times": "times", "negative": "negative",
        "root": "square root of {a}", "coefficient_root": "{c} times the square root of {a}",
        "squared": " squared", "cubed": " cubed", "power": " to the power of {n}",
        "x": None,
    },
    "hi-IN": {
        "equals": "बराबर", "over": "बटा", "plus": "धन", "minus": "घटा",
        "times": "गुणा", "negative": "ऋण",
        "root": "{a} का वर्गमूल", "coefficient_root": "{c} गुणा {a} का वर्गमूल",
        "squared": " का वर्ग", "cubed": " का घन", "power": " की घात {n}",
        "x": "एक्स",
    },
    "kn-IN": {
        "equals": "ಸಮ", "over": "ಭಾಗಿಸು", "plus": "ಕೂಡಿಸು", "minus": "ಕಳೆ",
        "times": "ಗುಣಿಸು", "negative": "ಋಣ",
        "root": "{a} ವರ್ಗಮೂಲ", "coefficient_root": "{c} ಗುಣಿಸು {a} ವರ್ಗಮೂಲ",
        "squared": " ವರ್ಗ", "cubed": " ಘನ", "power": " ಘಾತ {n}",
        "x": "ಎಕ್ಸ್",
    },
}

# Something a minus sign can act on: a digit, x (not the start of a word), a
# bracket or a root.
_OPERAND = r"(?=\d|x(?![a-z])|\(|√)"
# What a root applies to: a bracket or a number/letter run.
_ROOT_OF = r"√\s*(\([^()]*\)|[\w.]+)"


def speakable(text: str, lang: str = "en-IN") -> str:
    """The same sentence with its maths symbols said in words, in `lang`."""
    w = WORDS.get(lang, WORDS["en-IN"])
    s = str(text)
    s = re.sub(r"\bsqrt\s*", "√", s)
    s = re.sub(r"\^\s*2(?!\d)", w["squared"], s)
    s = re.sub(r"\^\s*3(?!\d)", w["cubed"], s)
    s = re.sub(r"\^\s*\(?(-?\d+)\)?", lambda m: w["power"].format(n=m.group(1)), s)
    s = re.sub(r"(\d)\s*" + _ROOT_OF, lambda m: w["coefficient_root"].format(c=m.group(1), a=m.group(2)), s)
    s = re.sub(_ROOT_OF, lambda m: w["root"].format(a=m.group(1)), s)
    s = re.sub(r"\s*[×*]\s*", f" {w['times']} ", s)
    s = re.sub(r"\s*=\s*", f" {w['equals']} ", s)
    s = re.sub(r"\s*/\s*", f" {w['over']} ", s)
    s = re.sub(r"\s*\+\s*", f" {w['plus']} ", s)
    # Subtraction. SymPy and explain.py write it with spaces ("2x - 8"); a
    # negative sign sits on its number ("-4"). Unspaced "2x-8" is also subtraction.
    s = re.sub(r"\s+[-−]\s+" + _OPERAND, f" {w['minus']} ", s)
    s = re.sub(r"(?<=[\d)x])[-−]" + _OPERAND, f" {w['minus']} ", s)
    # Everything else in front of an operand is a negative sign.
    s = re.sub(r"[-−]\s*" + _OPERAND, f"{w['negative']} ", s)
    if w["x"]:
        s = re.sub(r"(?<![A-Za-z])x(?![A-Za-z])", f" {w['x']} ", s)
        s = re.sub(r"\(\s+", "(", s)
        s = re.sub(r"\s+([)।.,;:?!])", r"\1", s)
    return re.sub(r" {2,}", " ", s).strip()


def spoken_explanation(explanation: dict, lang: str = "en-IN") -> dict:
    """``{concise, detailed}`` in words, for ``explanation["spoken"]``."""
    return {key: speakable(explanation.get(key) or "", lang) for key in ("concise", "detailed")}
