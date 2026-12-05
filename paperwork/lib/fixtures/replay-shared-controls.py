#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay a change to each control both skills' pages share, and find it drawn or acted on in both.

usage: replay-shared-controls.py

In a copy of the plugin, each shared control takes one planted change in its one lib file: the level button's icon, the hover's rest
delay and its dimming, the card's place, the level move's timing, the key that lets a kept record go, and the tint of a kept record.
Each planted copy builds the system example self and the flow example name-lookup by each skill's `make-page.py`, and one headless
Chromium, started through `lib/launch-browser.cjs`, reads every copy's pages at once beside the pages a copy with no plant builds; the
change must show in both pages.
It prints `PASS <control>` or `FAIL <control>: <reason>` per control, then PASS or FAIL, and exits 0 or 1."""

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

LIB = pathlib.Path(__file__).resolve().parents[1]
PLUGIN = LIB.parent
PAGES = {"system": "self", "flow": "name-lookup"}
PAGES_AT_ONCE = 4

# Each control: its lib file, the text the plant replaces and what it puts there, the reading that finds it, and whether a planted
# page's reading shows it, given the page's reading with no plant.
CONTROLS = {
    "level button": ("level-button.js", '"M15 3h6v6"', '"M15 3h6v9"', "icon", lambda planted, base: "h6v9" in (planted or "")),
    "hover delay": ("record-pointer.js", "REST = 140", "REST = 2000", "delay", lambda planted, base: planted is not None and base is not None and planted - base > 1000),
    "hover dimming": ("record-pointer.js", 'toggle("dim",', 'toggle("dim-planted",', "dimmed", lambda planted, base: base and not planted),
    "card placement": ("card-place.js", "    return best;\n", "    return { ...best, left: 3, top: 3 };\n", "card", lambda planted, base: planted == [3, 3] and base != [3, 3]),
    "level move": ("level-move.js", "arrive: 680", "arrive: 1234", "move", lambda planted, base: 1234 in (planted or []) and 1234 not in (base or [])),
    "keys": ("view-keys.js", 'event.key === "Escape"', 'event.key === "x"', "key", lambda planted, base: planted is False and base is True),
    "selection tint": ("record-states.css", "background-color: color-mix(in oklab, var(--mark) 14%, var(--fill))", "background-color: color-mix(in oklab, var(--mark) 61%, var(--fill))",
                       "tint", lambda planted, base: planted is not None and base is not None and planted != base),
}

# Reads each page the way a reader meets it: the record holding the first level button is hovered, kept by a click, let go by the key
# `x`, and its button clicked; it prints one JSON object of readings per page, or `{"error": <message>}` for a page it could not read.
# The pages are read PAGES_AT_ONCE at a time, each in its own tab, since nearly all of a reading is waiting, and more at once slow a loaded
# machine's hover timer past the margin a reading allows; the hover's delay counts from the page's first pointer event, and the planted
# delay stands 1000 ms clear of the margin, since a timer in a busy browser, or the move's trip from node to the page, runs late by up to a second under load.
PROBE = r"""
const { launch } = require(process.argv[2]);
const pages = JSON.parse(process.argv[3]), waiting = Object.entries(pages);
(async () => {
  const browser = await launch(), out = {};
  const read = async ([name, file]) => {
    const tab = await browser.newPage({ viewport: { width: 1200, height: 800 }, colorScheme: "light" });
    try {
    const fresh = async () => { await tab.goto("about:blank"); await tab.goto(`file://${file}`); await tab.waitForTimeout(600); await tab.mouse.move(2, 798); };
    const owner = () => tab.evaluate(() => { const button = document.querySelector("#stage button.open, #stage .opens-mark"); const one = button && button.closest("[data-id]"); return one ? one.dataset.id : null; });
    const read = {};
    await fresh();
    const id = await owner();
    read.icon = await tab.evaluate(() => { const svg = document.querySelector("#stage button.open svg"); return svg ? svg.outerHTML : null; });
    if (id) {
      const record = await tab.$(`#stage [data-id="${id}"]`), box = await record.boundingBox();
      await tab.evaluate(() => { window.raisedAt = null; const card = document.getElementById("card"); new MutationObserver(() => { if (card.classList.contains("show") && window.raisedAt === null) window.raisedAt = performance.now(); }).observe(card, { attributes: true }); window.startAt = null; document.addEventListener("pointerover", () => { if (window.startAt === null) window.startAt = performance.now(); }, true); });
      await tab.mouse.move(box.x + 4, box.y + box.height / 2);
      await tab.waitForTimeout(3000);
      read.delay = await tab.evaluate(() => window.raisedAt === null || window.startAt === null ? null : Math.round(window.raisedAt - window.startAt));
      read.dimmed = await tab.evaluate(() => document.querySelectorAll("#stage .dim").length);
      read.card = await tab.evaluate(() => { const card = document.getElementById("card"); if (!card.classList.contains("show")) return null; const rect = card.getBoundingClientRect(); return [Math.round(rect.left), Math.round(rect.top)]; });
      await fresh();
      await tab.mouse.click(box.x + 4, box.y + box.height / 2);
      await tab.mouse.move(2, 798);
      await tab.waitForTimeout(600);
      read.tint = await tab.evaluate((id) => { const one = document.querySelector(`#stage [data-id="${id}"].pinned`); return one ? getComputedStyle(one).backgroundColor : null; }, id);
      await tab.keyboard.press("x");
      await tab.waitForTimeout(600);
      read.key = await tab.evaluate(() => /(^#|&)at=/.test(location.hash));
      await fresh();
      await tab.click("#stage button.open, #stage .opens-mark");
      read.move = await tab.evaluate(() => document.getAnimations().map((one) => one.effect.getTiming().duration));
    }
    out[name] = read;
    } catch (e) {
      out[name] = { error: e.message };
    }
    await tab.close();
  };
  await Promise.all(Array.from({ length: Number(process.argv[4]) }, async () => { while (waiting.length) await read(waiting.shift()); }));
  await browser.close();
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e.message); process.exit(1); });
"""


def build(plugin):
    """Each skill's example page built by the copy at PLUGIN, by skill; a build that fails raises with its output."""
    pages = {}
    for skill, example in PAGES.items():
        folder = plugin / "skills" / skill / "examples" / example
        done = subprocess.run([sys.executable, str(plugin / "skills" / skill / "scripts" / "make-page.py"), str(folder / "contract.json"), str(folder / "page.html")],
                              capture_output=True, text=True)
        if done.returncode:
            raise RuntimeError(f"{skill} make-page.py exited {done.returncode}: {(done.stdout + done.stderr).strip()}")
        pages[skill] = str(folder / "page.html")
    return pages


def readings(launcher, probe, built):
    """The readings of the pages BUILT names, by copy and skill, as `build` gives them by copy, read in one browser that LAUNCHER starts;
    a page the probe could not read reads `{"error": <message>}`, and a probe that fails raises."""
    pages = {f"{copy}/{skill}": file for copy, by_skill in built.items() for skill, file in by_skill.items()}
    done = subprocess.run(["node", str(probe), str(launcher), json.dumps(pages), str(PAGES_AT_ONCE)], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"the browser probe exited {done.returncode}: {done.stderr.strip()}")
    read = json.loads(done.stdout)
    return {copy: {skill: read[f"{copy}/{skill}"] for skill in by_skill} for copy, by_skill in built.items()}


def unread(pages):
    """The first page error among PAGES, by skill, as `readings` gives them for one copy; None when every page was read."""
    return next((f"the browser probe failed on {skill}: {page['error']}" for skill, page in pages.items() if "error" in page), None)


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    lines = []
    with tempfile.TemporaryDirectory(prefix="shared-controls-") as scratch:
        scratch = pathlib.Path(scratch)
        probe = scratch / "read-controls.cjs"
        probe.write_text(PROBE)
        base_plugin = scratch / "base"
        shutil.copytree(PLUGIN, base_plugin, ignore=shutil.ignore_patterns("__pycache__", ".paperwork"))
        # each control's line: its failure found before the browser runs, else None while its pages wait to be read
        found, built = {}, {}
        for copy, plant in [("base", None), *CONTROLS.items()]:
            plugin = base_plugin
            if plant:
                file, old, new = plant[:3]
                plugin = scratch / copy.replace(" ", "-")
                shutil.copytree(base_plugin, plugin)
                target = plugin / "lib" / file
                text = target.read_text() if target.exists() else ""
                if text.count(old) != 1:
                    found[copy] = f"FAIL {copy}: lib/{file} " + ("does not exist" if not target.exists() else f"holds {old!r} {text.count(old)} times, not once")
                    continue
                target.write_text(text.replace(old, new))
            try:
                built[copy] = build(plugin)
            except RuntimeError as e:
                found[copy] = f"FAIL {copy}: {e}"
        try:
            read = readings(base_plugin / "lib" / "launch-browser.cjs", probe, built) if "base" in built else {}
        except RuntimeError as e:
            print(f"FAIL base: {e}\nFAIL")
            return 1
        failed = found.get("base") or unread(read["base"])
        if failed:
            print(f"FAIL base: {failed.removeprefix('FAIL base: ')}\nFAIL")
            return 1
        base = read["base"]
        for control, (file, old, new, reading, shown) in CONTROLS.items():
            if control in found or unread(read[control]):
                lines.append(found.get(control) or f"FAIL {control}: {unread(read[control])}")
                continue
            planted = read[control]
            missed = [f"{skill} ({base[skill].get(reading)!r} unplanted, {planted[skill].get(reading)!r} planted)" for skill in PAGES if not shown(planted[skill].get(reading), base[skill].get(reading))]
            lines.append(f"FAIL {control}: a change to lib/{file} does not show in " + ", ".join(missed) if missed else f"PASS {control}")
    print("\n".join(lines))
    passed = all(line.startswith("PASS") for line in lines)
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
