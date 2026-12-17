"""Reproduce a fixed English corpus without calling the app or a translation service."""
import re
from collections import Counter

from ..common import DATA, LANGUAGES, ROOT, arguments, digest, dump, load, read, save
from ..datasets.challenge import challenge

COUNTS = dict(basic=30, transformations=30, valid_steps=25, invalid_steps=30,
              fractions=20, powers=20, terminology=15, explorer=20, domain=10)
REF_FIELDS = "sample_id english_text reference_translation alternative_reference reviewer_id review_status review_notes".split()


def validate(rows):
    if len({" ".join(r["english_text"].casefold().split()) for r in rows}) != len(rows):
        raise ValueError("Duplicate English sentence")
    if len({r["sample_id"] for r in rows}) != len(rows) or Counter(r["category"] for r in rows) != COUNTS:
        raise ValueError("Unexpected IDs or distribution")


def make_dataset():
    rows = []

    def add(category, text, op="", operand="", equation="", verdict="", domain="", source="synthetic"):
        match = re.search(r"\b(add|subtract|multipl|divid|expand|simplif|factoris|collect|combin|swap|reorder)\w*", text.lower())
        if category == "explorer":
            op = next((name for phrase, name in [("Multiplication.", "multiply"), ("Addition.", "add"),
                      ("Power.", "power"), ("Fraction.", "divide")] if phrase in text), "")
        elif match and not op:
            op = {"multipl": "multiply", "divid": "divide", "simplif": "simplify",
                  "factoris": "factor", "collect": "combine", "combin": "combine"}.get(match[1], match[1])
        if not operand and op in ("add", "subtract", "divide", "multiply"):
            number = re.search(r"(?:by |added |subtracted |subtracting |adding )(-?\d+(?:/\d+)?|x(?: \+ 1)?)\b", text.lower())
            if number:
                operand = number[1]
        neg = bool(re.search(r"\b(not|cannot|never|no|without|nonzero|unless)\b|!=", text.lower()))
        rows.append(dict(sample_id=f"E{len(rows)+1:03}", category=category, english_text=text,
                         source_equation=equation, expected_operation=op, expected_operand=operand,
                         expected_verdict=verdict, expected_negation="yes" if neg else "",
                         expected_domain_constraint=domain, source_provenance=source))

    for op, pattern, numbers in [
        ("add", "Add {} to both sides of the equation.", [2, 7, 9, 12, 15, 25, -4, -1]),
        ("subtract", "Subtract {} from both sides of the equation.", [5, 1, 8, 10, 14, 21, -3, -6]),
        ("multiply", "Multiply both sides by {}.", [2, 3, 5, 11, -2, -5, "negative 7"]),
        ("divide", "Divide both sides by {}.", [2, 4, 6, 10, -1, -8, "negative 3"]),
    ]:
        for number in numbers:
            add("basic", pattern.format(number), op, str(number).replace("negative ", "-"))

    for op, pattern, numbers in [
        ("subtract", "In 2x + {0} = {1}, subtract {0} to get 2x = 10.", [5, 2, 8, 9, 12]),
        ("add", "In x - {0} = 10, add {0} to obtain x = {1}.", [1, 3, 6, 7, 11]),
        ("combine", "Combine {0}x and 10x to get {1}x.", [2, 4, 6, 9, 12]),
        ("factor", "Factor x out of {0}x + 10x to obtain x({0} + 10).", [3, 5, 7, 8, 11]),
        ("swap", "Swap the sides of {1} = x + {0} to write x + {0} = {1}.", [2, 3, 4, 7, 9]),
        ("expand", "Expand {0}(x + 10) to get {0}x + {2}.", [2, 4, 5, 7, 9]),
    ]:
        for n in numbers:
            text = pattern.format(n, n + 10, 10 * n)
            eq = text[3:].split(",")[0] if text.startswith("In ") else ""
            add("transformations", text, op, str(n) if op in ("add", "subtract", "expand") else "", eq)

    tests = ROOT.parent / "tests"
    cases = {r["case_id"]: r for r in read(tests / "cases.csv")}
    golden = load(tests / "golden/explanations_en.json")
    for status in ("valid", "invalid", "unknown"):
        category = "domain" if status == "unknown" else status + "_steps"
        target = 1 if status == "unknown" else COUNTS[category]
        used = set()
        for detail in ("concise", "detailed"):
            for key, item in golden["cases"].items():
                text = item[detail]
                if cases[key]["expected_status"] != status or text in used or len(used) >= target:
                    continue
                used.add(text)
                add(category, text, equation=cases[key]["previous_step"], verdict=status,
                    source=f"tests/golden/explanations_en.json#{key}/{detail}")
        if len(used) != target:
            raise ValueError(f"Insufficient {status} fixtures")

    for n in (2, 3, 4, 5, 7):
        add("fractions", f"Multiply both sides of x/{n} = 6 by {n}.", "multiply", str(n), f"x/{n} = 6")
        add("fractions", f"The denominator of 1/{n} is {n}.")
        add("fractions", f"The numerator of {n}/8 is {n}.")
        add("fractions", f"Divide the numerator and denominator of {2*n}/16 by 2.", "divide", "2")
        add("powers", f"The exponent in x^{n} is {n}.")
        add("powers", f"The square of negative {n} is {n*n}.", "square", f"-{n}")
        add("powers", f"Do not drop the middle term when expanding (x + {n})^2.")
        add("powers", f"Multiply each term inside the brackets by {n}.", "multiply", str(n))

    for text in [
        "The coefficient of x is negative 3.", "A variable can stand for an unknown number.",
        "The constant term in x + 7 is 7.", "The two equations have the same solution set.",
        "The equals sign means both sides have the same value.", "A number greater than zero is positive.",
        "A number less than zero is negative.", "The values 3 and 4 are not equal.",
        "Read x > 5 as x is greater than 5.", "Read x < 2 as x is less than 2.",
        "A solution makes the equation true.", "The base of x^3 is x.",
        "Like terms have the same variables raised to the same powers.",
        "The product of two negative numbers is positive.", "Zero is neither positive nor negative.",
    ]:
        add("terminology", text)

    for equation, tree in load(tests / "js/explorer_trees.json").items():
        nodes = [tree, *tree["children"], tree["children"][0]["children"][0]]
        for node in nodes:
            text = node["spoken_detailed"]
            if any(r["english_text"] == text for r in rows):
                text = node["spoken_context"]
            add("explorer", text, equation=equation,
                source=f"tests/js/explorer_trees.json#{equation}/{node['id']}")

    for text, rule in [
        ("The denominator cannot be zero.", "denominator != 0"),
        ("Dividing both sides by x may remove a valid solution.", "x != 0"),
        ("If x is not zero, divide both sides by x.", "x != 0"),
        ("Do not divide by zero.", "divisor != 0"),
        ("For 1/(x - 2), exclude x = 2.", "x != 2"),
        ("If x is negative, multiplying an inequality by x reverses the inequality.", "x < 0"),
        ("The square root of a negative number is not real.", "radicand >= 0"),
        ("Cancel x only if x is nonzero.", "x != 0"),
        ("Check for extra solutions after squaring both sides.", "verify original equation"),
    ]:
        add("domain", text, domain=rule)
    validate(rows)
    return rows


def prepare(seed):
    rows = make_dataset()
    path = DATA / "english_explanations.csv"
    save(path, rows)
    challenge_path = DATA / "validity_challenge.csv"
    save(challenge_path, challenge(seed))
    for lang in LANGUAGES:
        refs = [dict(sample_id=r["sample_id"], english_text=r["english_text"], review_status="pending")
                for r in rows]
        save(DATA / f"reference_{lang}.csv", refs, REF_FIELDS)
    dump(DATA / "dataset_manifest.json", dict(version="1.0", seed=seed, sha256=digest(path),
         challenge_sha256=digest(challenge_path), categories=COUNTS,
         authentic=sum(r["source_provenance"] != "synthetic" for r in rows)))
    print(len(rows), "unique samples", digest(path))


if __name__ == "__main__":
    prepare(arguments().seed)
