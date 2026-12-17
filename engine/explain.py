"""Deterministic explanations for verified step outcomes (plan.md §7.5).

Every explanation has two levels:
    concise   what happened, with the numbers ("9 divided by 3 is 3, not 2")
    detailed  the concise text plus one teaching sentence, and the solutions
              or zero-divisor warnings when the verifier supplied them

Every number comes from the verified JSON (inference, mistake, verification);
nothing here does maths beyond reading those strings. When a field is missing
or not in the expected shape, the safe fallback sentence is used instead.

Decide, then render (docs/language_audit.md §5, step 1). The functions below
decide WHAT to say, as a list of messages: a catalog key and its values.
`_render` then writes the messages in one language. Every sentence is whole in
the catalog, with only numbers and maths filled in, because Hindi and Kannada
cannot be assembled from English pieces ("subtracted 5 from" + "the right side").
English sentences are in ENGLISH below; Hindi and Kannada are in
engine/explain_i18n.py. If any sentence of an explanation is missing or out of
date in a language, the whole explanation is English, never a mix.
"""

import re
from fractions import Fraction

from engine import explain_i18n

LANGUAGES = ("en-IN",) + explain_i18n.LANGUAGES

_NUMBER = re.compile(r"^[+-]?(?:\d+(?:/\d+)?|\d+\.\d+)$")
# A number or a simple x-expression, as serialized by infer/mistakes ("3*x + 2").
_EXPRESSION = re.compile(r"^[0-9x+\-*/(). ]*[0-9x][0-9x+\-*/(). ]*$")
# The verifier's zero-divisor warning (engine/verifier.py, _zero_divisors).
_ZERO_WARNING = re.compile(r"x cannot be (.+) here, because the equation divides by (.+)\.")

_OPERATIONS = ("add", "subtract", "multiply", "divide")
_OPERATION_NAMES = {
    "add": "add", "addition": "add",
    "subtract": "subtract", "subtraction": "subtract",
    "multiply": "multiply", "multiplication": "multiply",
    "divide": "divide", "division": "divide",
}

_BOTH_SIDES = {"both sides", "both_sides", "left and right sides", "both"}
_SIDES = {"left_side": "left", "right_side": "right"}
_OTHER = {"left": "right", "right": "left"}
_REWRITE_SIDES = {"left_side_only": "left", "right_side_only": "right", "both_sides": "both"}


# ---- Messages ---------------------------------------------------------------

class Msg:
    """One catalog sentence (or clause) and the values to fill in."""

    __slots__ = ("key", "params")

    def __init__(self, key, **params):
        self.key, self.params = key, params

    def __repr__(self):
        return f"Msg({self.key!r}, {self.params!r})"


class Math:
    """A maths value, written with each language's words ("x squared", "x का वर्ग").

    bracket   wrap in brackets when it is a sum or difference ("(x + 2) minus 5")
    raw_en    English keeps the text exactly as given (the verifier's own wording)
    """

    __slots__ = ("text", "bracket", "raw_en")

    def __init__(self, text, bracket=False, raw_en=False):
        self.text, self.bracket, self.raw_en = str(text), bracket, raw_en

    def render(self, lang):
        if self.raw_en and lang == "en-IN":
            return self.text
        text = _math(self.text, lang)
        if self.bracket and re.search(r".[+\-]", text):
            text = f"({text})"
        return text


class Values:
    """Several values joined by the catalog's "or" / "and".

    solutions  write each one as "x = value"
    """

    __slots__ = ("elements", "joiner", "solutions")

    def __init__(self, elements, joiner, solutions=True):
        self.elements, self.joiner, self.solutions = list(elements), joiner, solutions


# ---- English catalog ----------------------------------------------------------

_BALANCED = ("Doing the same thing to both sides keeps the equation balanced, "
             "so the solution does not change.")
_REWRITES = {
    "expand": "You expanded the brackets on {side}.",
    "factor": "You factorised {side}.",
    "collect_like_terms": "You collected like terms on {side}.",
    "reorder": "You reordered the terms on {side}.",
    "simplify": "You simplified {side}.",
}
_CONFUSED = {"divide": ("subtract", "subtracted {n}"), "multiply": ("add", "added {n}"),
             "subtract": ("divide", "divided by {n}"), "add": ("multiply", "multiplied by {n}")}
_GERUND = {"add": "Adding", "subtract": "Subtracting", "multiply": "Multiplying", "divide": "Dividing"}
_CALCULATION = {"add": "plus", "subtract": "minus", "multiply": "times", "divide": "divided by"}


def _did(operation, operand, target):
    return {
        "add": f"added {operand} to {target}",
        "subtract": f"subtracted {operand} from {target}",
        "multiply": f"multiplied {target} by {operand}",
        "divide": f"divided {target} by {operand}",
    }[operation]


def _doing(operation, operand, target):
    """"Subtracting 5 from both sides", "Dividing both sides by 2"."""
    return {
        "add": f"Adding {operand} to {target}",
        "subtract": f"Subtracting {operand} from {target}",
        "multiply": f"Multiplying {target} by {operand}",
        "divide": f"Dividing {target} by {operand}",
    }[operation]


def _did_on(operation, operand, side):
    """"subtracted 5 on the left", "divided by 2 on the right"."""
    return {
        "add": f"added {operand}",
        "subtract": f"subtracted {operand}",
        "multiply": f"multiplied by {operand}",
        "divide": f"divided by {operand}",
    }[operation] + f" on the {side}"


def _english():
    """Every English sentence, by key. Placeholders hold numbers and maths only.

    Wrong steps (dec9.md §1) start with "Not correct.", then give the fix with
    the numbers, in at most 3 short sentences; `detailed` adds one teaching tip
    and the solutions sentence.
    """
    en = {
        "valid.fallback": "Correct. Both equations have the same real solution set.",
        "valid.swap": "Correct. You swapped the two sides.",
        "valid.combined": "Correct. You did the same steps to both sides.",
        "tip.balanced": _BALANCED,
        "tip.swap": "An equation says the same thing whichever way round it is written.",
        "tip.rewrite": "Writing a side in a different but equal form does not change its value.",
        "unknown": "I cannot determine whether this step is correct.",
        # In fast speech "Correct." and "Incorrect." differ only by a quiet "In".
        "invalid.not": "Not correct.",
        "invalid.different": "Your equation does not have the same solutions as the previous one.",
        "sol.compare": "{previous}, but {yours}.",
        "solution": "x = {value}",
        "join.or": " or ",
        "join.and": " and ",
        "plain.none": "It should be {expected}, not {got}.",
        "tip.one_side": "Whatever you do to one side of an equation, you must do to the other side as well.",
        "sign.check": "Check the sign.",
        "tip.sign": "Use the same operation, with the same sign, on both sides.",
        "tip.same_operation": "Use the same operation on both sides of the equation.",
        "arith.check.none": "Check your arithmetic: it should be {expected}, not {got}.",
        "tip.arith_numbers": "Work out the numbers again carefully.",
        "partial.rule": "Multiply every term inside the bracket.",
        "tip.partial": "For example, 2(x + 3) means 2 times x plus 2 times 3, which is 2x + 6.",
        "coef.rule": "To combine x terms, add or subtract the numbers in front of x.",
        "tip.coef": "For example, 2x + 3x is 5x, because 2 plus 3 is 5.",
        "exp.rule": "Do not raise each term in a bracket to the power separately.",
        "tip.exp": ("For example, (x + 1) squared means (x + 1) times (x + 1), which is "
                    "x squared + 2x + 1."),
        "divvar.known.lost": "You divided by {divisor}, which could be zero, so you lost {lost}.",
        "divvar.known.some": "You divided by {divisor}, which could be zero, so you lost a solution.",
        "divvar.unknown.lost": ("You divided by an expression containing x, which could be zero, "
                                "so you lost {lost}."),
        "divvar.unknown.some": ("You divided by an expression containing x, which could be zero, "
                                "so you lost a solution."),
        "tip.divvar": ("Never divide both sides by something that could be zero. Instead, move "
                       "everything to one side and factorise."),
        "lost.rule": "You lost a solution.",
        "extra.rule": "Your equation now has an extra solution.",
        "tip.lost": ("Check for a step that throws a solution away, such as taking a square root "
                     "and keeping only the positive answer."),
        "tip.extra": "Squaring both sides can add solutions that do not work in the original equation.",
        "note.zero": "Note: x cannot be {values} here, because the equation divides by {divisor}.",
        "note.raw": "Note: {text}",
    }
    for whose, subject in (("previous", "The previous equation"), ("yours", "yours")):
        en[f"sol.{whose}.values"] = f"{subject} has {{values}}"
        en[f"sol.{whose}.none"] = f"{subject} has no solution"
        en[f"sol.{whose}.all"] = f"{subject} is true for every real x"
        en[f"sol.{whose}.different"] = f"{subject} has different solutions"
    for kind, sentence in _REWRITES.items():
        for side, text in (("left", "the left side"), ("right", "the right side"), ("both", "both sides")):
            en[f"valid.rewrite.{kind}.{side}"] = "Correct. " + sentence.format(side=text)
    for op in _OPERATIONS:
        en[f"valid.{op}"] = f"Correct. You {_did(op, '{operand}', 'both sides')}."
        en[f"calc.{op}"] = f"{{before}} {_CALCULATION[op]} {{operand}}"
        en[f"arith.{op}"] = (f"{_doing(op, '{operand}', 'both sides')} was right, but "
                             "{calc} is {expected}, not {got}.")
        confused, confused_text = _CONFUSED[op]
        en[f"tip.inverse.{op}"] = (f"{_GERUND[op]} and {_GERUND[confused].lower()} are different "
                                   "operations. Use the same one on both sides.")
        # {side}: the side with the mistake; the step was done right on the other.
        for side in ("left", "right"):
            other = _OTHER[side]
            en[f"one_side.{op}.{side}"] = (f"You {_did(op, '{operand}', 'the ' + other + ' side')} "
                                           f"but not the {side}.")
            en[f"sign.{op}.{side}"] = (f"You {_did_on(op, '{operand}', other)}, so the {side} side "
                                       "is {calc}, which is {expected}, not {got}.")
            en[f"inverse.{op}.{side}"] = (f"You {_did(op, '{operand}', 'the ' + other + ' side')}, "
                                          f"but {confused_text.format(n='{operand}')} on the {side}.")
    for side in ("left", "right"):
        en[f"should.{side}"] = f"The {side} side should be {{calc}}, which is {{expected}}, not {{got}}."
        en[f"should_is.{side}"] = f"The {side} side should be {{calc}}, which is {{expected}}."
        en[f"plain.{side}"] = f"The {side} side should be {{expected}}, not {{got}}."
        en[f"arith.check.{side}"] = f"Check your arithmetic: the {side} side should be {{expected}}, not {{got}}."
        en[f"tip.arith.{side}"] = f"Only the arithmetic on the {side} side needs fixing."
        en[f"sign.looks.add.{side}"] = f"It looks like you added {{operand}} on the {side} instead."
        en[f"sign.looks.subtract.{side}"] = f"It looks like you subtracted {{operand}} on the {side} instead."
    return en


ENGLISH = _english()

# Words for powers inside maths values; Hindi and Kannada in explain_i18n.MATH.
_ENGLISH_MATH = {"squared": " squared", "cubed": " cubed", "power": " to the power of {n}"}


# ---- Public API -------------------------------------------------------------------

def build_explanation(status, verification=None, inference=None, mistake=None, lang=None):
    """Build the shared ``{concise, detailed}`` explanation response.

    ``status`` may be a status string, a result object, or a dict. Inference is
    used only for valid steps it describes; a mistake is used only for invalid
    steps, and only when it carries its evidence (``expected`` and ``got``).

    ``lang`` ("en-IN", "hi-IN" or "kn-IN") adds a ``lang`` key: the language the
    text is actually in, which is English when a sentence has no up-to-date
    translation. Without ``lang`` the result is English with only the two keys.
    """
    concise, detailed = explanation_messages(status, verification, inference, mistake)
    target = lang if lang in LANGUAGES else "en-IN"
    text = {"concise": _render(concise, target), "detailed": _render(detailed, target)}
    if None in text.values():
        target = "en-IN"
        text = {"concise": _render(concise, target), "detailed": _render(detailed, target)}
    if lang is not None:
        text["lang"] = target
    return text


def explanation_messages(status, verification=None, inference=None, mistake=None):
    """(concise messages, detailed messages): what to say, in no language yet."""
    if not isinstance(status, str):
        if verification is None and _field(status, "status") is not None:
            verification = status
        status = _field(status, "status")

    normalized_status = str(status).strip().lower() if status is not None else ""
    if normalized_status == "valid":
        concise, extra = _valid_messages(verification, inference)
    elif normalized_status == "invalid":
        concise, extra = _invalid_messages(verification, mistake)
    else:
        concise, extra = [Msg("unknown")], []

    detailed = concise + extra
    if normalized_status in ("valid", "invalid"):
        detailed = detailed + _warning_messages(verification)
    return concise, detailed


def explain_step(verification, inference=None, mistake=None, lang=None):
    """Adapt a VerificationResult or status dictionary to ``build_explanation``.

    Missing or unsupported verification data safely uses the unknown template.
    Explanation wording remains centralized in ``build_explanation``.
    """
    if isinstance(verification, str):
        status = verification
    else:
        status = _field(verification, "status")

    if not isinstance(status, str) or status.strip().lower() not in {
        "valid",
        "invalid",
        "unknown",
    }:
        return build_explanation("unknown", lang=lang)

    return build_explanation(status, verification, inference, mistake, lang=lang)


# ---- Valid ----------------------------------------------------------------

def _valid_messages(verification, inference):
    fallback = ([Msg("valid.fallback")], [])
    if inference is None:
        return fallback

    verified_status = _field(verification, "status")
    if verified_status is not None and str(verified_status).lower() != "valid":
        return fallback

    operation = _field(inference, "operation")
    applied_to = _field(inference, "applied_to")
    if operation is None or applied_to is None:
        return fallback
    operation_name = str(getattr(operation, "value", operation)).strip().lower()
    operation_name = operation_name.replace(" ", "_").replace("-", "_")
    applied_to_text = str(getattr(applied_to, "value", applied_to)).strip().lower()

    if operation_name == "swap_sides" and applied_to_text in _BOTH_SIDES:
        return [Msg("valid.swap")], [Msg("tip.swap")]
    if operation_name == "rewrite":
        side = _REWRITE_SIDES.get(applied_to_text)
        kind = str(_field(inference, "kind") or "simplify")
        if side is None:
            return fallback
        if kind not in _REWRITES:
            kind = "simplify"
        return [Msg(f"valid.rewrite.{kind}.{side}")], [Msg("tip.rewrite")]
    if operation_name == "combined" and applied_to_text in _BOTH_SIDES:
        return [Msg("valid.combined")], [Msg("tip.balanced")]

    operation_name = _OPERATION_NAMES.get(operation_name)
    operand_text = _safe_operand(_field(inference, "operand"))
    if operation_name is None or operand_text is None or applied_to_text not in _BOTH_SIDES:
        return fallback
    if operation_name in ("multiply", "divide") and not _is_nonzero_number(operand_text):
        return fallback

    return [Msg(f"valid.{operation_name}", operand=Math(operand_text))], [Msg("tip.balanced")]


# ---- Invalid --------------------------------------------------------------

def _invalid_messages(verification, mistake):
    solutions = _solutions_message(verification)
    named = _mistake_messages(mistake)
    verdict = Msg("invalid.not")
    if named is not None:
        concise, tips = named
        # Lost/extra solution messages already say both solutions.
        repeats = _field(mistake, "label") in ("lost_solution", "extra_solution")
        return [verdict] + concise, tips + ([] if repeats or solutions is None else [solutions])
    if solutions is None:
        return [verdict, Msg("invalid.different")], []
    return [verdict, solutions], []


def _solutions_message(verification):
    """"The previous equation has x = 4, but yours has x = 5.", or None."""
    verified_status = _field(verification, "status")
    if verified_status is None or str(verified_status).lower() != "invalid":
        return None
    previous = _verified_solutions("previous", _field(verification, "previous_solutions"))
    current = _verified_solutions("yours", _field(verification, "current_solutions"))
    if previous is None or current is None:
        return None
    return Msg("sol.compare", previous=previous, yours=current)


def _mistake_messages(mistake):
    """(concise messages after the verdict, teaching tips) for a mistake with evidence, or None."""
    label = _field(mistake, "label")
    expected, got = _field(mistake, "expected"), _field(mistake, "got")
    if not isinstance(label, str) or not isinstance(expected, str) or not isinstance(got, str):
        return None
    builder = _MISTAKES.get(label)
    if builder is None:
        return None
    step = _Step(
        side=_SIDES.get(_field(mistake, "location")),
        operation=_OPERATION_NAMES.get(str(_field(mistake, "operation") or "")),
        operand=_safe_operand(_field(mistake, "operand")),
        before=_safe_operand(_field(mistake, "before")),
        expected=expected,
        got=got,
    )
    return builder(step)


class _Step:
    """A mistake's evidence. `side` is the side with the mistake ("left"/"right")."""

    def __init__(self, side, operation, operand, before, expected, got):
        self.side, self.operation = side, operation
        self.operand, self.before = operand, before
        self.expected, self.got = expected, got

    @property
    def complete(self):
        """Enough evidence to say which operation and which numbers."""
        return None not in (self.side, self.operation, self.operand, self.before)

    def values(self, **more):
        return dict(operand=Math(self.operand), expected=Math(self.expected), got=Math(self.got), **more)

    def calculation(self):
        """"14 minus 5"."""
        return Msg(f"calc.{self.operation}", before=Math(self.before, bracket=True),
                   operand=Math(self.operand))

    def should_be(self, wrong=True):
        """"The right side should be 14 minus 5, which is 9, not 10." """
        key = ("should." if wrong else "should_is.") + self.side
        return Msg(key, calc=self.calculation(), expected=Math(self.expected), got=Math(self.got))

    def plain_should_be(self):
        return Msg(f"plain.{self.side or 'none'}", expected=Math(self.expected), got=Math(self.got))


def _one_side_only(s):
    tips = [Msg("tip.one_side")]
    if not s.complete:
        return [s.plain_should_be()], tips
    # The missed side usually still shows its old value, already in the calculation.
    wrong = _math(s.got) != _math(s.before)
    return [Msg(f"one_side.{s.operation}.{s.side}", operand=Math(s.operand)), s.should_be(wrong)], tips


def _sign_error(s):
    tips = [Msg("tip.sign")]
    if not s.complete:
        return [Msg("sign.check"), s.plain_should_be()], tips
    opposite = {"subtract": "add", "add": "subtract"}.get(s.operation)
    if opposite:
        tips = [Msg(f"sign.looks.{opposite}.{s.side}", operand=Math(s.operand))] + tips
    return [Msg("sign.check"),
            Msg(f"sign.{s.operation}.{s.side}", **s.values(calc=s.calculation()))], tips


def _wrong_inverse_op(s):
    if not s.complete:
        return [s.plain_should_be()], [Msg("tip.same_operation")]
    return ([Msg(f"inverse.{s.operation}.{s.side}", operand=Math(s.operand)), s.should_be(wrong=False)],
            [Msg(f"tip.inverse.{s.operation}")])


def _arithmetic_error(s):
    if not s.complete:
        return ([Msg(f"arith.check.{s.side or 'none'}", expected=Math(s.expected), got=Math(s.got))],
                [Msg("tip.arith_numbers")])
    return ([Msg(f"arith.{s.operation}", **s.values(calc=s.calculation()))],
            [Msg(f"tip.arith.{s.side}")])


def _partial_distribution(s):
    return [Msg("partial.rule"), s.plain_should_be()], [Msg("tip.partial")]


def _coefficient_error(s):
    return [Msg("coef.rule"), s.plain_should_be()], [Msg("tip.coef")]


def _exponent_error(s):
    return [Msg("exp.rule"), s.plain_should_be()], [Msg("tip.exp")]


def _divide_by_variable(s):
    lost = _set_difference(s.expected, s.got)
    known = "known" if s.operand else "unknown"
    divisor = {"divisor": Math(s.operand)} if s.operand else {}
    if lost:
        concise = Msg(f"divvar.{known}.lost", lost=Values(lost, "and"), **divisor)
    else:
        concise = Msg(f"divvar.{known}.some", **divisor)
    return [concise], [Msg("tip.divvar")]


def _lost_solution(s):
    return ([Msg("lost.rule"), Msg("sol.compare", previous=_mistake_solutions("previous", s.expected),
                                   yours=_mistake_solutions("yours", s.got))],
            [Msg("tip.lost")])


def _extra_solution(s):
    return ([Msg("extra.rule"), Msg("sol.compare", previous=_mistake_solutions("previous", s.expected),
                                    yours=_mistake_solutions("yours", s.got))],
            [Msg("tip.extra")])


_MISTAKES = {
    "one_side_only": _one_side_only,
    "sign_error": _sign_error,
    "wrong_inverse_op": _wrong_inverse_op,
    "arithmetic_error": _arithmetic_error,
    "partial_distribution": _partial_distribution,
    "coefficient_error": _coefficient_error,
    "exponent_error": _exponent_error,
    "divide_by_variable": _divide_by_variable,
    "lost_solution": _lost_solution,
    "extra_solution": _extra_solution,
}


def _warning_messages(verification):
    warnings = _field(verification, "warnings")
    if not isinstance(warnings, (list, tuple)):
        return []
    messages = []
    for warning in warnings:
        if not isinstance(warning, str) or not warning.strip():
            continue
        match = _ZERO_WARNING.fullmatch(warning)
        if match:
            values = Values(match.group(1).split(" or "), "or", solutions=False)
            messages.append(Msg("note.zero", values=values, divisor=Math(match.group(2), raw_en=True)))
        else:
            messages.append(Msg("note.raw", text=warning))  # English only
    return messages


# ---- Solutions ------------------------------------------------------------

def _set_elements(text):
    """'{-2, 2}' -> ['-2', '2']; 'EmptySet' -> []; anything else -> None."""
    text = text.strip()
    if text in {"EmptySet", "EmptySet()", "{}"}:
        return []
    if not (text.startswith("{") and text.endswith("}")):
        return None
    elements = [e.strip() for e in text[1:-1].split(",") if e.strip()]
    return elements or None


def _mistake_solutions(whose, text):
    """A mistake's set as a clause: "The previous equation has x = 2", "yours has no solution"."""
    elements = _set_elements(text)
    if elements is None:
        return Msg(f"sol.{whose}.different")
    if not elements:
        return Msg(f"sol.{whose}.none")
    return Msg(f"sol.{whose}.values", values=Values(elements, "or"))


def _verified_solutions(whose, value):
    """The verifier's serialized SymPy set as a clause, or None if it is not simple."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text in {"Reals", "Interval(-oo, oo)"}:
        return Msg(f"sol.{whose}.all")
    if text in {"EmptySet", "EmptySet()"}:
        return Msg(f"sol.{whose}.none")
    if not (text.startswith("{") and text.endswith("}")):
        return None
    elements = [element.strip() for element in text[1:-1].split(",")]
    if not elements or any(not _NUMBER.fullmatch(element) for element in elements):
        return None
    return Msg(f"sol.{whose}.values", values=Values(elements, "or"))


def _set_difference(expected, got):
    """The solutions in `expected` that are missing from `got`."""
    before, after = _set_elements(expected), _set_elements(got)
    if before is None or after is None:
        return None
    return [e for e in before if e not in after] or None


# ---- Rendering --------------------------------------------------------------

def _render(messages, lang):
    """The messages as text in `lang`, or None if one has no up-to-date sentence."""
    parts = []
    for message in messages:
        text = _fill(message, lang)
        if text is None:
            return None
        parts.append(text)
    return " ".join(parts)


def _fill(message, lang):
    english = ENGLISH[message.key]
    template = english if lang == "en-IN" else explain_i18n.sentence(lang, message.key, english)
    if template is None:
        return None
    values = {}
    for name, value in message.params.items():
        values[name] = _value(value, lang)
        if values[name] is None:
            return None
    return template.format(**values)


def _value(value, lang):
    if isinstance(value, Msg):
        return _fill(value, lang)
    if isinstance(value, Math):
        return value.render(lang)
    if isinstance(value, Values):
        joiner = _fill(Msg("join." + value.joiner), lang)
        if value.solutions:
            items = [_fill(Msg("solution", value=Math(e)), lang) for e in value.elements]
        else:
            items = [Math(e, raw_en=True).render(lang) for e in value.elements]
        if joiner is None or None in items:
            return None
        return joiner.join(items)
    return str(value)


def _math(text, lang="en-IN"):
    """SymPy text to readable, speakable maths: 2*x**2 -> 2x squared."""
    words = _ENGLISH_MATH if lang == "en-IN" else explain_i18n.MATH[lang]
    t = str(text).strip()
    t = re.sub(r"\*\*2(?!\d)", words["squared"], t)
    t = re.sub(r"\*\*3(?!\d)", words["cubed"], t)
    t = re.sub(r"\*\*\(?(-?\d+)\)?", lambda m: words["power"].format(n=m.group(1)), t)
    t = re.sub(r"sqrt\(([^()]*)\)", r"√\1", t)
    t = re.sub(r"(\d)\*(?=[x√(])", r"\1", t)
    return t.replace("*", " × ")


# ---- Small helpers -------------------------------------------------------------

def _field(value, name):
    if value is None:
        return None
    if isinstance(value, dict):
        return value.get(name)
    return getattr(value, name, None)


def _safe_operand(value):
    if value is None:
        return None
    text = str(value).strip()
    return text if _NUMBER.fullmatch(text) or _EXPRESSION.fullmatch(text) else None


def _is_nonzero_number(text):
    try:
        return Fraction(text) != 0
    except (ValueError, ZeroDivisionError):
        return False
