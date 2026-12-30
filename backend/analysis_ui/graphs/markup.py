"""Rich text in titles and axis labels: ``^{…}`` superscript, ``_{…}``
subscript (the syntax of figure text, see ``elements.py``) and ``*italic*``
for species and gene names.

A string is parsed into *runs* ``(text, script, italic)`` with ``script``
0 (normal), 1 (superscript) or -1 (subscript). Every engine renders the same
runs: :func:`mathtext` for matplotlib, :func:`html` for Plotly; the ggplot2
engine receives them in ``options["_rich"]`` and builds a plotmath expression.

An asterisk only starts italics when it cannot be read as anything else, so
significance keys (``*P<0.05, **P<0.01``), alleles (``HLA-A*02:01``) and
products (``5 * 3``) stay as typed.
"""
from __future__ import annotations

import html as _html
import re

_SCRIPT = re.compile(r"([\^_])\{([^{}]*)\}")
_HOLE = "\x00"                                        # a ^{…} / _{…} group while looking for italics
# *word*: the opening star follows no letter, digit or star and is followed by the start of a word; the closing
# star follows the end of a word and is not followed by a letter, digit or star
_ITALIC = re.compile(r"(?<![\w*\\])\*(?=[\w(\x00])([^*\n]*?(?<=[\w).+\-'’\x00]))\*(?![\w*])")

Run = tuple[str, int, bool]


def parse(text: str) -> list[Run]:
    """``text`` -> runs ``(text, script, italic)``; empty groups are dropped."""
    text = str(text or "").replace(_HOLE, "")
    scripts: list[tuple[str, int]] = []

    def hole(m):
        scripts.append((m.group(2), 1 if m.group(1) == "^" else -1))
        return _HOLE
    masked = _SCRIPT.sub(hole, text)
    spans: list[tuple[str, bool]] = []
    pos = 0
    for m in _ITALIC.finditer(masked):
        spans.append((masked[pos:m.start()], False))
        spans.append((m.group(1), True))
        pos = m.end()
    spans.append((masked[pos:], False))
    out: list[Run] = []
    k = 0
    for span, italic in spans:
        for i, part in enumerate(span.split(_HOLE)):
            if i:
                inner, script = scripts[k]
                k += 1
                if inner:
                    out.append((inner, script, italic))
            if part:
                out.append((part, 0, italic))
    return out


def has_markup(text) -> bool:
    text = str(text or "")
    if "*" not in text and "{" not in text:
        return False
    runs = parse(text)
    return "".join(r[0] for r in runs) != text or any(r[1] or r[2] for r in runs)


def plain(text) -> str:
    """The text without its markup."""
    return "".join(r[0] for r in parse(text)) if has_markup(text) else str(text or "")


def join(runs: list[Run]) -> str:
    """Runs -> markup string (the inverse of :func:`parse`)."""
    out, italic = [], False
    for t, script, it in runs:
        if it != italic:
            out.append("*")
            italic = it
        out.append(f"^{{{t}}}" if script > 0 else f"_{{{t}}}" if script < 0 else t)
    if italic:
        out.append("*")
    return "".join(out)


# ------------------------------------------------------------- matplotlib
_OUTSIDE = "$\\^_~"                                   # characters mathtext cannot hold: written outside math mode
_ESCAPE = {"%": r"\%", "#": r"\#", "&": r"\&", "{": r"\{", "}": r"\}", " ": r"\ "}


def _math(text: str, script: int, italic: bool, bold: bool) -> str:
    font = "mathbfit" if italic and bold else "mathit" if italic else "mathbf" if bold else "mathrm"
    body = "".join(_ESCAPE.get(c, c) for c in text)
    body = "\\" + font + "{" + body + "}"
    if script:
        return "$" + ("^" if script > 0 else "_") + "{" + body + "}$"
    return "$" + body + "$"


def mathtext(text: str, bold: bool = False) -> str:
    """Markup -> a matplotlib string (plain text with ``$…$`` islands). Text
    without markup is returned unchanged."""
    if not has_markup(text):
        return str(text or "")
    out = []
    for t, script, italic in parse(text):
        if not script and not italic:
            out.append(t.replace("$", r"\$"))
            continue
        # math mode turns hyphens into minus signs and spaces out punctuation and relations: wanted in ^{-1},
        # not in an italic name, so there those characters are written outside it
        outside = _OUTSIDE + ("" if script else "-.,;:<>=+\n")
        for piece in re.split("([" + re.escape(outside) + "])", t):
            if not piece:
                continue
            if len(piece) == 1 and piece in outside:
                out.append(r"\$" if piece == "$" else piece)
            else:
                out.append(_math(piece, script, italic, bold))
    return "".join(out)


# ------------------------------------------------------------------ plotly
def html(text) -> str:
    """Markup -> Plotly pseudo-HTML (escaped; newlines become ``<br>``)."""
    def esc(s):
        return _html.escape(str(s), quote=False).replace("\n", "<br>")
    if not has_markup(text):
        return esc(text if text is not None else "")
    out = []
    for t, script, italic in parse(text):
        s = esc(t)
        if script:
            s = f"<sup>{s}</sup>" if script > 0 else f"<sub>{s}</sub>"
        if italic:
            s = f"<i>{s}</i>"
        out.append(s)
    return "".join(out)


# -------------------------------------------------------------------- wrap
def wrap(text: str, too_wide) -> list[str]:
    """Greedy word wrap of marked-up text: returns the lines as markup strings.
    ``too_wide(line)`` says whether a (markup) line needs breaking. A break
    never cuts a ``^{…}`` / ``_{…}`` group; italics continue on the next line."""
    lines: list[str] = []
    paragraphs: list[list[Run]] = [[]]
    for t, script, italic in parse(text):
        for i, part in enumerate(t.split("\n")):
            if i:
                paragraphs.append([])
            if part:
                paragraphs[-1].append((part, script, italic))
    for runs in paragraphs:
        words: list[list[Run]] = [[]]
        spaces: list[bool] = []                       # italic state of the space before each later word
        for t, script, italic in runs:
            parts = [t] if script else t.split(" ")
            for i, part in enumerate(parts):
                if i:
                    words.append([])
                    spaces.append(italic)
                if part:
                    words[-1].append((part, script, italic))
        line: list[Run] = list(words[0])
        for word, italic in zip(words[1:], spaces):
            trial = line + [(" ", 0, italic)] + word
            if line and too_wide(join(trial)):
                lines.append(join(line))
                line = list(word)
            else:
                line = trial
        lines.append(join(line))
    return lines
