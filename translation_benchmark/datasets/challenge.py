"""Paired synthetic stimuli. Neither the intended edits nor drafts are human labels."""
import random

# English, intended edit type, Kannada control/edit, Hindi control/edit.
PAIRS = [
    ("Add {n} to both sides.", "Incorrect operation",
     "ಎರಡೂ ಬದಿಗಳಿಗೆ {n} ಸೇರಿಸಿ.", "ಎರಡೂ ಬದಿಗಳಿಂದ {n} ಕಳೆಯಿರಿ.",
     "दोनों तरफ {n} जोड़िए।", "दोनों तरफ से {n} घटाइए।"),
    ("Multiply both sides by {n}.", "Incorrect operation",
     "ಎರಡೂ ಬದಿಗಳನ್ನು {n} ರಿಂದ ಗುಣಿಸಿ.", "ಎರಡೂ ಬದಿಗಳನ್ನು {n} ರಿಂದ ಭಾಗಿಸಿ.",
     "दोनों पक्षों को {n} से गुणा करें।", "दोनों पक्षों को {n} से भाग दें।"),
    ("The coefficient of x is positive {n}.", "Incorrect numerical sign",
     "x ನ ಗುಣಾಂಕ ಧನಾತ್ಮಕ {n}.", "x ನ ಗುಣಾಂಕ ಋಣಾತ್ಮಕ {n}.",
     "x का गुणांक धनात्मक {n} है।", "x का गुणांक ऋणात्मक {n} है।"),
    ("Subtract {n} from both sides.", "Incorrect number",
     "ಎರಡೂ ಬದಿಗಳಿಂದ {n} ಕಳೆಯಿರಿ.", "ಎರಡೂ ಬದಿಗಳಿಂದ {m} ಕಳೆಯಿರಿ.",
     "दोनों ओर से {n} घटाइए।", "दोनों ओर से {m} घटाइए।"),
    ("Step {n} is valid.", "Incorrect validity verdict",
     "{n}ನೇ ಹಂತ ಸರಿಯಾಗಿದೆ.", "{n}ನೇ ಹಂತ ತಪ್ಪಾಗಿದೆ.",
     "चरण {n} सही है।", "चरण {n} गलत है।"),
    ("Do not divide {n} by zero.", "Incorrect domain restriction",
     "{n} ಅನ್ನು ಶೂನ್ಯದಿಂದ ಭಾಗಿಸಬೇಡಿ.", "{n} ಅನ್ನು ಶೂನ್ಯದಿಂದ ಭಾಗಿಸಿ.",
     "{n} को शून्य से मत बाँटिए।", "{n} को शून्य से बाँटिए।"),
    ("If x is positive, add {n} to x.", "Missing mathematical condition",
     "x ಧನಾತ್ಮಕವಾಗಿದ್ದರೆ x ಗೆ {n} ಸೇರಿಸಿ.", "x ಗೆ {n} ಸೇರಿಸಿ.",
     "यदि x धनात्मक है तो x में {n} जोड़ें।", "x में {n} जोड़ें।"),
    ("Read the equation x + {n} = {m}.", "Incorrect equation",
     "x + {n} = {m} ಸಮೀಕರಣವನ್ನು ಓದಿ.", "x - {n} = {m} ಸಮೀಕರಣವನ್ನು ಓದಿ.",
     "समीकरण x + {n} = {m} पढ़ें।", "समीकरण x - {n} = {m} पढ़ें।"),
    ("Divide both sides by {n}.", "Added information",
     "ಎರಡೂ ಬದಿಗಳನ್ನು {n} ರಿಂದ ಭಾಗಿಸಿ.", "ಎರಡೂ ಬದಿಗಳನ್ನು {n} ರಿಂದ ಭಾಗಿಸಿ ಮತ್ತು 2 ಸೇರಿಸಿ.",
     "दोनों ओर {n} से भाग दीजिए।", "दोनों ओर {n} से भाग दीजिए और 2 जोड़िए।"),
    ("The left side is {n}.", "Incorrect side of equation",
     "ಎಡಭಾಗದ ಮೌಲ್ಯ {n}.", "ಬಲಭಾಗದ ಮೌಲ್ಯ {n}.",
     "बाएँ पक्ष का मान {n} है।", "दाएँ पक्ष का मान {n} है।"),
    ("The answer is not {n}.", "Missing negation",
     "ಉತ್ತರ {n} ಅಲ್ಲ.", "ಉತ್ತರ {n} ಆಗಿದೆ.",
     "उत्तर {n} नहीं है।", "उत्तर {n} है।"),
    ("The variable is not equal to {n}.", "Missing negation",
     "ವೇರಿಯಬಲ್ {n} ಗೆ ಸಮಾನವಲ್ಲ.", "ವೇರಿಯಬಲ್ {n} ಗೆ ಸಮಾನವಾಗಿದೆ.",
     "वेरिएबल {n} के बराबर नहीं है।", "वेरिएबल {n} के बराबर है।"),
]


def challenge(seed):
    rows = []
    for lang, first in [("kannada", 2), ("hindi", 4)]:
        items = []
        for i, pair in enumerate(PAIRS):
            for j in range(5 if i < 2 else 4):
                n = 13 + i * 5 + j
                for edit in [0, 1]:
                    items.append(dict(language=lang, english_text=pair[0].format(n=n, m=n+1),
                                      translated_text=pair[first+edit].format(n=n, m=n+1),
                                      ground_truth_validity="", error_category=pair[1] if edit else "",
                                      review_status="unverified", reviewer_id="", reviewer_notes="",
                                      split="development" if i in (0, 1) else "held_out"))
        random.Random(seed).shuffle(items)
        rows.extend(dict(sample_id=f"C{lang[0].upper()}{i:03}", **r) for i, r in enumerate(items, 1))
    return rows
