"""Tag spoken phrases with the explorer node they talk about.

Owner: Member 4
See docs/explorer_contract.md ("spoken_runs") and plan: dynamic highlighting.

The explorer's sentences are built from the tree (engine/explore.py,
engine/explore_i18n.py), so the code that writes "the group x plus 3" knows it
is reading node n0.0.1. It wraps that phrase with `mark("n0.0.1", ...)`; the
page uses the marks to light up exactly that part of the equation while the
phrase is being spoken.

A mark is a pair of private-use characters around the text, with the target in
between:  U+E000 target U+E001 text U+E002.  Marks nest. A target is a node id
("n0.0.1") or "op:<id>", meaning only that node's operator symbol (the "=" of
the equation, the "+" of a sum).

`to_runs` turns a marked string into the plain string (exactly what the text
would have been without marks) and a list of runs:

    [[text, [target, ...]], ...]   targets outermost first; [] = no mark

Joining the run texts gives the plain string. Runs carry no character offsets,
so UTF-16 (the browser) and code points (Python) never disagree.
"""

from __future__ import annotations

from typing import Optional

__all__ = ["OPEN", "SEP", "CLOSE", "mark", "op", "to_runs", "plain", "cap", "first_word", "drop_prefix"]

OPEN, SEP, CLOSE = "", "", ""
_MARKERS = (OPEN, SEP, CLOSE)


def mark(target: Optional[str], text: str) -> str:
    """`text` tagged as talking about `target`. Empty text or no target: unchanged."""
    if not target or not text:
        return text
    return f"{OPEN}{target}{SEP}{text}{CLOSE}"


def op(node_id: Optional[str], text: str) -> str:
    """`text` tagged as talking about the operator symbol of `node_id`."""
    return mark(f"op:{node_id}" if node_id else None, text)


def to_runs(marked: str) -> tuple[str, list]:
    """(plain text, runs). Raises ValueError on unbalanced marks."""
    runs: list = []
    stack: list = []
    buf: list = []
    out: list = []

    def flush() -> None:
        if not buf:
            return
        text = "".join(buf)
        buf.clear()
        out.append(text)
        if runs and runs[-1][1] == stack:
            runs[-1][0] += text
        else:
            runs.append([text, list(stack)])

    i, n = 0, len(marked)
    while i < n:
        ch = marked[i]
        if ch == OPEN:
            end = marked.find(SEP, i + 1)
            if end < 0:
                raise ValueError("unterminated mark")
            flush()
            target = marked[i + 1:end]
            # the same target twice in a row adds nothing ("the group" inside a
            # label that is also the group)
            stack.append(target if not stack or stack[-1] != target else None)
            i = end + 1
            continue
        if ch == CLOSE:
            if not stack:
                raise ValueError("unbalanced mark")
            flush()
            stack.pop()
            i += 1
            continue
        if ch == SEP:
            raise ValueError("stray mark separator")
        buf.append(ch)
        i += 1
    if stack:
        raise ValueError("unclosed mark")
    flush()
    # duplicates were pushed as None placeholders so CLOSE pops stay balanced
    for run in runs:
        run[1] = [t for t in run[1] if t is not None]
    merged: list = []
    for text, targets in runs:
        if merged and merged[-1][1] == targets:
            merged[-1][0] += text
        else:
            merged.append([text, targets])
    return "".join(out), merged


def plain(marked: str) -> str:
    """The text without any marks."""
    if not any(m in marked for m in _MARKERS):
        return marked
    return to_runs(marked)[0]


def _first_visible(text: str) -> int:
    """Index of the first character that is spoken (not part of a mark), or -1."""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == OPEN:
            i = text.index(SEP, i) + 1
        elif ch == CLOSE:
            i += 1
        else:
            return i
    return -1


def cap(text: str) -> str:
    """Upper-case the first spoken character."""
    i = _first_visible(text)
    if i < 0:
        return text
    return text[:i] + text[i].upper() + text[i + 1:]


def first_word(text: str) -> str:
    """The first spoken word, without marks."""
    return plain(text).split(" ", 1)[0]


def drop_prefix(text: str, prefix: str) -> str:
    """Remove `prefix` from the start of the spoken text, keeping every mark.
    The text must start with it."""
    if not plain(text).startswith(prefix):
        raise ValueError(f"text does not start with {prefix!r}")
    out, i, left = [], 0, len(prefix)
    while left and i < len(text):
        ch = text[i]
        if ch == OPEN:
            j = text.index(SEP, i) + 1
            out.append(text[i:j])
            i = j
        elif ch == CLOSE:
            out.append(ch)
            i += 1
        else:
            i += 1
            left -= 1
    return "".join(out) + text[i:]
