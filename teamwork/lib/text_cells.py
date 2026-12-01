"""Terminal text by display cells: a text's width, a greedy word wrap, and a marked note cut to a number of lines."""
import re
import unicodedata


def cells(text):
    return sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in text)


def wrap(text, width, first=None):
    """Greedy word wrap by display cells, the first line FIRST cells wide when given, every other WIDTH; a word wider than a whole
    line breaks after its last hyphen that fits, else is cut."""
    if width is None:
        return [text.replace(" ", " ")]
    lines, line = [], ""

    def room():
        return width if first is None or lines else first

    for word in [word for word in re.split(r"[ \t\n]+", text) if word]:  # a no-break space glues the words it joins
        if line and cells(line) + 1 + cells(word) > room():
            lines.append(line)
            line = ""
        # a room too narrow for one character still takes one per line, so every wrap ends
        while len(word) > 1 and cells(word) > room():
            cut = len(word)
            while cut > 1 and cells(word[:cut]) > room():
                cut -= 1
            hyphen = word[:cut].rfind("-")
            if hyphen > 0:
                cut = hyphen + 1
            lines.append(word[:cut])
            word = word[cut:]
        line = f"{line} {word}" if line else word
    return [line.replace(" ", " ") for line in lines + [line]]


def note(mark, text, room, limit=None):
    """A note's lines: MARK and its text, later lines indented past the mark, at most LIMIT when one is given, the last ending `…` when cut."""
    indent = cells(mark) + 1
    inner = None if room is None else room - indent
    lines = wrap(text, inner)
    if limit and len(lines) > limit:
        last = lines[limit - 1]
        while last and cells(last) + 1 > inner:
            last = last[:-1].rstrip()
        lines = lines[:limit - 1] + [last + "…"]
    return [f"{mark} {lines[0]}"] + [f"{' ' * indent}{line}" for line in lines[1:]]
