#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Build one standalone HTML page from a checked flow contract.

usage: make-page.py CONTRACT.json [PAGE.html]   check the contract, then write the page beside it as page.html, or at PAGE.html"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
from contract_parts import FLOW, TOP, join  # noqa: E402
from flow_order import before, critical, ranks  # noqa: E402
from page_build import build  # noqa: E402

MARKUP = """<main id="diagram"><div id="stage" class="stage"></div></main>"""


def ordered(contract):
    """Each plan level's place of each task and milestone on the time axis, and its critical path, by level id."""
    found = {}
    for level in contract["levels"]:
        if level["kind"] == "plan":
            first = before(contract, level)
            tasks = {task["id"] for task in contract.get("tasks", []) if task["level"] == level["id"]}
            found[level["id"]] = {"ranks": ranks(first), "critical": critical(first, tasks)}
    return found


def make(parts, name):
    alone = {TOP: {**parts[TOP], "levels": [parts[name]["id"]]}, name: parts[name]} if name != TOP else None
    return {"order": ordered(join(alone, FLOW)) if alone else {}}


def keep(parts, name, shown):
    held = shown.get("order") if isinstance(shown.get("order"), dict) else {}
    return {"order": {parts[name]["id"]: held[parts[name]["id"]]} if name != TOP and parts[name]["id"] in held else {}}


def main(args):
    return build(args, __doc__, pathlib.Path(__file__).resolve(), FLOW, MARKUP, make=make, keep=keep,
                 extra=lambda pieces: {"order": {level: entry for piece in pieces.values() for level, entry in piece["order"].items()}})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
