#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check a built HTML page file, printing `follows`, or one `break <rule>: <detail>` line per break.

usage: check-page.py <page.html>

Rules: `data-block` (exactly one page-data block, JSON), `escape` (no raw `<` inside it) and `anchors` (each `data-id` 1 to 80
letters, digits or `_.:-`, used once). Exit 0 when it follows, 1 when it breaks."""
import html.parser
import json
import pathlib
import re
import sys

ANCHOR = re.compile(r"[\w.:-]{1,80}")
PARSED = ("handle_starttag", "handle_endtag", "handle_data")  # html.parser calls these by name


class Page(html.parser.HTMLParser):
    """Each `data-id` value as written, and the raw text of each page-data script."""

    def __init__(self):
        super().__init__()
        self.anchors, self.blocks, self.inside = [], [], None

    def handle_starttag(self, tag, attributes):
        fields = dict(attributes)
        if "data-id" in fields:
            self.anchors.append(fields["data-id"] or "")
        if tag == "script" and fields.get("id") == "page-data":
            self.inside = {"type": (fields.get("type") or "").lower(), "text": ""}
            self.blocks.append(self.inside)

    def handle_endtag(self, tag):
        if tag == "script":
            self.inside = None

    def handle_data(self, data):
        if self.inside is not None:
            self.inside["text"] += data


def refuse(word):
    """Refuse NaN and Infinity, which Python reads and a browser's JSON.parse does not."""
    raise ValueError(f"{word} is not JSON")


def parse(block, found):
    """Note why the page-data BLOCK cannot be read, when it cannot."""
    if block["type"] != "application/json":
        found.append(("data-block", '#page-data is not type="application/json", so the browser runs it as a script'))
        return
    if "<" in block["text"]:
        found.append(("escape", "a raw < in #page-data, where a </script> would end the block; write \\u003c"))
    try:
        json.loads(block["text"], parse_constant=refuse)
    except ValueError as error:
        found.append(("data-block", f"#page-data does not parse: {error}"))


def breaks(text):
    """[(rule, detail)] for each rule the page breaks."""
    found = []
    page = Page()
    page.feed(text)
    page.close()
    for mark in sorted(set(page.anchors)):
        if not ANCHOR.fullmatch(mark):
            found.append(("anchors", f'data-id "{mark}" is not 1 to 80 letters, digits or _.:-'))
        elif page.anchors.count(mark) > 1:
            found.append(("anchors", f'data-id "{mark}" marks {page.anchors.count(mark)} elements'))
    if len(page.blocks) != 1:
        found.append(("data-block", f"{len(page.blocks)} page-data blocks; a page holds exactly one"))
    if page.blocks:
        parse(page.blocks[0], found)
    return found


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) != 1 or args[0].startswith("-") or not pathlib.Path(args[0]).is_file():
        print(__doc__, file=sys.stderr)
        return 2
    found = breaks(pathlib.Path(args[0]).read_text())
    for rule, detail in found:
        print(f"break {rule}: {detail}")
    if not found:
        print("follows")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
