#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay a change to each control both skills' pages share, and find it drawn or acted on in both.

usage: replay-shared-controls.py

In a copy of the plugin, each shared control takes one planted change in its one lib file: the level button's icon, the hover's rest
delay and its dimming, the card's place, the level move's timing, the key that lets a kept record go, and the tint of a kept record.
After each plant, the system example self and the flow example name-lookup are built by each skill's `make-page.py`, then read in a
headless Chromium through `lib/launch-browser.cjs`, beside the pages a copy with no plant builds; the change must show in both pages.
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

# Each control: its lib file, the text the plant replaces and what it puts there, the reading that finds it, and whether a planted
# page's reading shows it, given the page's reading with no plant.
CONTROLS = {
    "level button": ("level-button.js", '"M15 3h6v6"', '"M15 3h6v9"', "icon", lambda planted, base: "h6v9" in (planted or "")),
    "hover delay": ("record-pointer.js", "REST = 140", "REST = 700", "delay", lambda planted, base: planted is not None and base is not None and planted - base > 400),
    "hover dimming": ("record-pointer.js", 'toggle("dim",', 'toggle("dim-planted",', "dimmed", lambda planted, base: base and not planted),
    "card placement": ("card-place.js", "    return best;\n", "    return { ...best, left: 3, top: 3 };\n", "card", lambda planted, base: planted == [3, 3] and base != [3, 3]),
    "level move": ("level-move.js", "arrive: 680", "arrive: 1234", "move", lambda planted, base: 1234 in (planted or []) and 1234 not in (base or [])),
    "keys": ("view-keys.js", 'event.key === "Escape"', 'event.key === "x"', "key", lambda planted, base: planted is False and base is True),
    "selection tint": ("record-states.css", "background-color: color-mix(in oklab, var(--mark) 14%, var(--fill))", "background-color: color-mix(in oklab, var(--mark) 61%, var(--fill))",
                       "tint", lambda planted, base: planted is not None and base is not None and planted != base),
}

# Reads each page the way a reader meets it: the record holding the first level button is hovered, kept by a click, let go by the key
# `x`, and its button clicked; it prints one JSON object of readings per page.
PROBE = r"""
const { launch } = require(process.argv[2]);
const pages = JSON.parse(process.argv[3]);
(async () => {
  const browser = await launch(), out = {};
  for (const [name, file] of Object.entries(pages)) {
    const tab = await browser.newPage({ viewport: { width: 1200, height: 800 }, colorScheme: "light" });
    const fresh = async () => { await tab.goto("about:blank"); await tab.goto(`file://${file}`); await tab.waitForTimeout(600); await tab.mouse.move(2, 798); };
    const owner = () => tab.evaluate(() => { const button = document.querySelector("#stage button.open, #stage .opens-mark"); const one = button && button.closest("[data-id]"); return one ? one.dataset.id : null; });
    const read = {};
    await fresh();
    const id = await owner();
    read.icon = await tab.evaluate(() => { const svg = document.querySelector("#stage button.open svg"); return svg ? svg.outerHTML : null; });
    if (id) {
      const record = await tab.$(`#stage [data-id="${id}"]`), box = await record.boundingBox();
      await tab.evaluate(() => { window.raisedAt = null; const card = document.getElementById("card"); new MutationObserver(() => { if (card.classList.contains("show") && window.raisedAt === null) window.raisedAt = performance.now(); }).observe(card, { attributes: true }); window.startAt = performance.now(); });
      await tab.mouse.move(box.x + 4, box.y + box.height / 2);
      await tab.waitForTimeout(1500);
      read.delay = await tab.evaluate(() => window.raisedAt === null ? null : Math.round(window.raisedAt - window.startAt));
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
    await tab.close();
  }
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


def readings(plugin, probe):
    """The readings of both example pages the copy at PLUGIN builds, by skill."""
    done = subprocess.run(["node", str(probe), str(plugin / "lib" / "launch-browser.cjs"), json.dumps(build(plugin))], capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"the browser probe exited {done.returncode}: {done.stderr.strip()}")
    return json.loads(done.stdout)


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
        try:
            base = readings(base_plugin, probe)
        except RuntimeError as e:
            print(f"FAIL base: {e}\nFAIL")
            return 1
        for control, (file, old, new, reading, shown) in CONTROLS.items():
            plugin = scratch / control.replace(" ", "-")
            shutil.copytree(base_plugin, plugin)
            target = plugin / "lib" / file
            text = target.read_text() if target.exists() else ""
            if text.count(old) != 1:
                lines.append(f"FAIL {control}: lib/{file} " + ("does not exist" if not target.exists() else f"holds {old!r} {text.count(old)} times, not once"))
                continue
            target.write_text(text.replace(old, new))
            try:
                planted = readings(plugin, probe)
            except RuntimeError as e:
                lines.append(f"FAIL {control}: {e}")
                continue
            missed = [f"{skill} ({base[skill].get(reading)!r} unplanted, {planted[skill].get(reading)!r} planted)" for skill in PAGES if not shown(planted[skill].get(reading), base[skill].get(reading))]
            lines.append(f"FAIL {control}: a change to lib/{file} does not show in " + ", ".join(missed) if missed else f"PASS {control}")
            shutil.rmtree(plugin)
    print("\n".join(lines))
    passed = all(line.startswith("PASS") for line in lines)
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
