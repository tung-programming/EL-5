"""Conservative linguistic checks. Never decides whether an algebra step is correct."""
import json
import re
import unicodedata as ud
from collections import Counter
from pathlib import Path

import yaml

TERMS = yaml.safe_load(Path(__file__).with_name("terms.yaml").read_text(encoding="utf8"))
OPS = {"add": r"add\w*", "subtract": r"subtract\w*", "multiply": r"multipl\w*",
       "divide": r"divid\w*|division", "expand": r"expand\w*", "combine": r"combin\w*|collect\w*",
       "swap": r"swap\w*", "simplify": r"simplif\w*", "factor": r"factor\w*",
       "square": r"squar\w*", "reorder": r"reorder\w*"}
SIDES = {"left": r"left", "right": r"right (?:hand )?side|right-hand side|on the right",
         "both": r"both sides|two sides"}
CHECKS = ["number", "sign", "operation", "equation", "verdict", "negation", "domain",
          "side", "condition", "information"]
NA = "not_applicable"
NUM = r"\d+(?:\.\d+)?"
EXPR = r"[-+]?[\dx()]+(?:[*/^+-][\dx()]+)*"
EQUATION = rf"(?<![\dx]){EXPR}(?:!=|>=|<=|=|<|>){EXPR}"
WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()


def normalize(text):
    text = ud.normalize("NFC", text.casefold()).translate(str.maketrans("−–×÷", "--*/"))
    text = text.replace("≠", "!=").replace("≥", ">=").replace("≤", "<=").replace("²", "^2")
    return " ".join("".join(str(ud.decimal(c)) if c.isdecimal() else c for c in text).split())


def numerical(text, terms):
    # Quantifiers about the equation sides and indefinite articles are not operands.
    text = text.replace("the two sides", "both sides")
    text = text.replace("एक समीकरण", "समीकरण").replace("ಒಂದು ಸಮೀಕರಣ", "ಸಮೀಕರಣ")
    text = text.replace("एक ही", "समान").replace("ಎರಡೂ ಸಮೀಕರಣ", "2 ಸಮೀಕರಣ")
    text = text.replace("दोनों समीकरण", "2 समीकरण")
    text = re.sub("ಶೂನ್ಯ(?=ದಿಂದ|ವಾಗ|ವಲ್ಲ)", "0 ", text)
    text = re.sub(r"\bminus\b(?=\s*\d)", "-", text)
    words = {w: str(i) for numbers in (WORDS, terms["numbers"]) for i, w in enumerate(numbers)}
    words.update({"पांच": "5", "छः": "6", "ಸೊನ್ನೆ": "0", "जीरो": "0"})
    text = re.sub(r"(?<!\w)(" + "|".join(words) + r")(?![\w\u0900-\u0903\u093a-\u094f\u0cbe-\u0ccd])",
                  lambda m: words[m[1]], text)
    for term in ["negative", *terms["negative"]]:
        text = re.sub(r"(?<!\w)" + term + r"\s*(?=\d)", "-", text)
    return re.sub(r"-\s+(?=\d)", "-", text)


def compare(expected, actual, contradiction=False):
    if not expected:
        return NA
    if actual == expected:
        return "pass"
    return "fail" if actual and contradiction else "unknown"


def simple_instruction(src, target, lang, op):
    """Require complete source and target clause shapes, including argument roles."""
    if op not in ("add", "subtract", "multiply", "divide"):
        return False
    source = {"add": r"add -?\d+ to both sides", "subtract": r"subtract -?\d+ from both sides",
              "multiply": r"multiply both sides by -?\d+", "divide": r"divide both sides by -?\d+"}
    if not re.fullmatch(source[op] + r"(?: of the equation)?[.]?", src):
        return False
    if lang == "hindi":
        sides = r"(?:समीकरण के )?दोनों (?:पक्षों|ओर|तरफ|तरफ़)"
        action = {"add": r"(?:में |पर )?-?\d+ (?:जोड़ें|जोड़िए|जोड़ो)",
                  "subtract": r"से -?\d+ घटा(?:इए|एं|एँ|ओ)",
                  "multiply": r"(?:को )?-?\d+ से गुणा (?:करें|कीजिए|करो)",
                  "divide": r"(?:को )?-?\d+ से (?:भाग दें|भाग दीजिए|विभाजित करें)"}[op]
    else:
        sides = r"(?:ಸಮೀಕರಣದ )?ಎರಡೂ (?:ಬದಿ|ಕಡೆ)"
        action = {"add": r"(?:ಗಳಿಗೆ|ಗೂ) -?\d+ (?:ಅನ್ನು )?(?:ಸೇರಿಸಿ|ಕೂಡಿಸಿ)",
                  "subtract": r"ಗಳಿಂದ -?\d+ (?:ಅನ್ನು )?(?:ಕಳೆಯಿರಿ|ಕಡಿತಗೊಳಿಸಿ)",
                  "multiply": r"ಗಳನ್ನು -?\d+ (?:ರಿಂದ|ಇಂದ) ಗುಣಿಸಿ",
                  "divide": r"ಗಳನ್ನು -?\d+ (?:ರಿಂದ|ಇಂದ) ಭಾಗಿಸಿ"}[op]
    return bool(re.fullmatch(sides + (" " if lang == "hindi" else "") + action + r"[।.]?", target))


def validate(sample, translation, language):
    terms = TERMS[language]
    source, target = map(normalize, [sample["english_text"], translation])
    a, b = [numerical(t, terms) for t in (source, target)]
    script = bool(re.search("[ಀ-೿]" if language == "kannada" else "[ऀ-ॿ]", target))

    def has(key):
        return any(normalize(word) in target for word in terms.get(key, [])) or bool(
            re.search(r"\b(?:" + OPS.get(key, key) + r")\b", target))

    checks, evidence = {}, {"target_script": script}
    numbers = [Counter(re.findall(NUM, s)) for s in (a, b)]
    evidence["numbers"] = numbers
    checks["number"] = compare(*numbers, contradiction=bool(numbers[1] - numbers[0] and
                              numbers[0] - numbers[1] and len(re.findall(NUM, a)) == len(re.findall(NUM, b))
                              and (re.search(NUM, source) or re.match(r"add|subtract|multiply|divide", source))))
    signs = [Counter(re.findall(r"(?<![\dx)])-(" + NUM + ")", s)) for s in (a, b)]
    evidence["negative"] = signs
    checks["sign"] = NA
    if numbers[0] and (signs[0] or signs[1] or re.search(r"\bpositive\b", source)):
        checks["sign"] = ("pass" if signs[0] == signs[1] else "fail") if numbers[0] == numbers[1] else "unknown"

    op = sample.get("expected_operation") or next((k for k, v in OPS.items()
                                                   if re.search(r"\b(?:" + v + r")\b", source)), "")
    found = {k for k in OPS if has(k)}
    if op == "combine" and "add" in found:
        found.add("combine")
    opposite = dict(add="subtract", subtract="add", divide="multiply", multiply="divide")
    evidence["operation"] = [op, sorted(found)]
    checks["operation"] = (NA if not op else "pass" if op in found else
                           "fail" if opposite.get(op) in found and not re.search(r"\bor\b", source)
                           else "unknown")
    equations = [re.findall(EQUATION, re.sub(r"\s*([+*/^=<>!-])\s*", r"\1", s)) for s in (a, b)]
    evidence["equations"] = equations
    checks["equation"] = compare(*equations, contradiction=len(equations[0]) == len(equations[1]))

    verdict = sample.get("expected_verdict") or (
        "unknown" if re.search("determine whether|uncertain", source) else
        "invalid" if re.search(r"\binvalid\b|not (?:correct|valid)|\bincorrect\b", source) else
        "valid" if re.search(r"step is (?:valid|correct)|^correct\b", source) else "")
    translated = next((k for k in ("unknown", "invalid", "valid") if has(k)), "")
    if re.search("मान्य नहीं|वैध नहीं|not valid|not correct", target):
        translated = "invalid"
    evidence["verdict"] = [verdict, translated]
    direct = bool(re.match(r"^(?:ಸರಿ|ಸರಿ ಅಲ್ಲ|ಸರಿ ಇಲ್ಲ|ಸರಿಯಲ್ಲ|सही|गलत|सही नहीं)[.।,]", target))
    checks["verdict"] = compare(verdict, translated, verdict != "unknown" and translated != "unknown"
                                and (direct or len(re.findall(r"[.।]", source)) <= 1))
    neg = bool(re.search(r"\b(not|cannot|never|no|without|nonzero|unless)\b|!=", source))
    condition = bool(re.search(r"\b(if|when|unless|provided)\b", source))
    domain = bool(sample.get("expected_domain_constraint") or
                  re.search(r"denominator cannot|divide by (?:zero|0)|not zero|nonzero", source))
    negative = has("negation") or "!=" in target or translated in ("invalid", "unknown") and bool(verdict)
    affirmative = bool(re.search(r"हो सकता|हो सकती|है[।.]?$|ಆಗಬಹುದು|ಆಗಿದೆ|ಭಾಗಿಸಿ|भाग दें", target))
    explicit = bool(re.search(r"answer is not|not equal to", source)) and numbers[0] == numbers[1]
    checks["negation"] = NA if not neg else "pass" if negative else "fail" if (
        affirmative and ((domain and not condition and "0" in b) or explicit)) else "unknown"
    checks["domain"] = NA
    if domain:
        checks["domain"] = "unknown"
        subject = (has("denominator") if "denominator" in source else "divide" in found)
        if subject and "0" in a and "0" in b and neg and ("x" not in source or "x" in target):
            checks["domain"] = checks["negation"] if not condition or has("condition") else "unknown"
    checks["condition"] = compare(condition, has("condition"))
    sides = {k for k, v in SIDES.items() if re.search(r"\b(?:" + v + r")\b", source)}
    actual = {k for k in SIDES if has(k)}
    evidence["side"] = [sorted(sides), sorted(actual)]
    checks["side"] = compare(sides, actual, len(sides) == len(actual) == 1)
    extra = (found & set(opposite)) - {op}
    simple = simple_instruction(a, b, language, op)
    added = bool(extra and op in found and re.fullmatch(r"(add|subtract|multiply|divide) [^.]+\.", source)
                 and "both" in sides and re.search("और|फिर|ಮತ್ತು|ನಂತರ| and ", target))
    unbalanced = ("(" in source and source.count("(") == source.count(")") and
                  target.count("(") != target.count(")"))
    repetition = bool(re.search(r"(\S{2,})\s+(?:\1\s+){4,}", target))
    checks["information"] = "fail" if added or unbalanced else "pass" if simple else "unknown"
    evidence.update(unbalanced_brackets=unbalanced, repeated_phrase=repetition)
    evidence["extra_instruction"] = added
    if not script:
        checks = {k: "unknown" if v != NA else NA for k, v in checks.items()}
    failed = [k for k, v in checks.items() if v == "fail"]
    result = "invalid" if failed else "valid" if simple and "unknown" not in checks.values() else "unknown"
    reason = ", ".join(failed) if failed else "" if result == "valid" else (
        "Insufficient clause evidence" if script else "Target script absent")
    return dict(sample_id=sample["sample_id"], language=language, predicted_validity=result,
                **{f"{k}_preservation": v for k, v in checks.items()}, failure_reason=reason,
                validation_evidence=json.dumps(evidence, ensure_ascii=False))
