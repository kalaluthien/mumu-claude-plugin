#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay the shell both skills' page runners share, `lib/run-steps.cjs`, against a stand-in browser, and find each call answered.

usage: replay-step-runs.py

A copy of `run-steps.cjs` runs beside a stand-in `launch-browser.cjs`, whose browser only notes that it closed, so no Chromium starts:
asked: `steps` alone lists the steps and exits 0, `steps` with another word and an unknown word print the usage and exit 2, no word
gives every step and a known word gives that step alone;
watch: a page keeps each console error and page error as a fault, a console line of another kind as none, and each request outside
its own file as asked;
run: a passing and a failing step print `PASS <step>` and `FAIL <step>: <first line>`, then `FAIL in`, and give 1; passing steps alone
end in `PASS in` and give 0; a missing browser prints `FAIL setup: <why>` and launches none; a prepare that throws prints `FAIL setup:
<first line>`; each run that launched closes its browser, and each drops its scratch folder.
It prints `PASS <call>` or `FAIL <call>: <reason>` per call, then PASS or FAIL, and exits 0 or 1."""

import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

LIB = pathlib.Path(__file__).resolve().parents[1]

# The stand-in browser: missing() reads PAPERWORK_STEPS_MISSING, and the browser launch() gives notes each launch and close in the file
# PAPERWORK_STEPS_NOTES names, so a case reads whether a run launched and closed it.
BROWSER = r"""
const fs = require("fs");
const note = (word) => fs.appendFileSync(process.env.PAPERWORK_STEPS_NOTES, word + "\n");
module.exports = {
  missing: () => process.env.PAPERWORK_STEPS_MISSING || "",
  launch: async () => { note("launch"); return { close: async () => note("close") }; },
};
"""

# One call of the shell, named by PAPERWORK_STEPS_CALL; it prints one JSON line of what the call gave.
DRIVER = r"""
const fs = require("fs");
const shell = require("./run-steps.cjs");
const call = process.env.PAPERWORK_STEPS_CALL, scratch = process.env.PAPERWORK_STEPS_SCRATCH;
const steps = {
  good: async () => {},
  bad: async () => { throw new Error("broke here\nand more"); },
};
(async () => {
  if (call === "asked") {
    console.log(JSON.stringify({ asked: shell.asked(["good", "bad"]) }));
  } else if (call === "watch") {
    const handlers = {}, page = { on: (event, handler) => { handlers[event] = handler; } };
    shell.watch(page, "/pages/page.html");
    handlers.console({ type: () => "error", text: () => "console broke" });
    handlers.console({ type: () => "log", text: () => "a note" });
    handlers.pageerror(new Error("page broke"));
    handlers.request({ url: () => "file:///pages/page.html#top" });
    handlers.request({ url: () => "https://example.com/font.woff" });
    console.log(JSON.stringify({ faults: page.faults, asked: page.asked }));
  } else {
    const names = JSON.parse(process.env.PAPERWORK_STEPS_NAMES);
    const prepare = call === "prepare" ? () => { throw new Error("no contract\nat all"); } : undefined;
    const code = await shell.run(names, steps, scratch, prepare);
    console.log(JSON.stringify({ code }));
  }
})();
"""


def call(folder, name, words=(), names=(), missing=""):
    """What one call of the shell in FOLDER gave: its exit status, its output lines, the last line read as JSON or None, the browser's
    notes, and whether its scratch folder is left."""
    scratch = folder / "scratch"
    scratch.mkdir(exist_ok=True)
    notes = folder / "notes"
    notes.write_text("")
    environment = {**os.environ, "PAPERWORK_STEPS_CALL": name, "PAPERWORK_STEPS_SCRATCH": str(scratch),
                   "PAPERWORK_STEPS_NOTES": str(notes), "PAPERWORK_STEPS_NAMES": json.dumps(list(names)), "PAPERWORK_STEPS_MISSING": missing}
    done = subprocess.run(["node", str(folder / "drive.cjs"), *words], capture_output=True, text=True, env=environment, cwd=folder)
    out = done.stdout.splitlines()
    try:
        given = json.loads(out[-1]) if out else None
    except ValueError:
        given = None
    return done.returncode, out, done.stderr, given, notes.read_text().split(), scratch.exists()


def cases(folder):
    """Each call's name and its failure, or None when it was answered as the docstring says."""
    found = {}
    code, out, err, given, _, _ = call(folder, "asked", ["steps"])
    found["asked steps"] = None if code == 0 and out == ["good", "bad"] else f"exit {code}, printed {out}"
    for words in (["steps", "good"], ["nope"]):
        code, out, err, _, _, _ = call(folder, "asked", words)
        found[f"asked {' '.join(words)}"] = None if code == 2 and not out and err.startswith("usage: run-page.cjs [good] [bad]") else f"exit {code}, printed {out}, {err.strip()!r}"
    for words, steps in (([], ["good", "bad"]), (["bad"], ["bad"])):
        code, out, _, given, _, _ = call(folder, "asked", words)
        found[f"asked {' '.join(words) or 'nothing'}"] = None if code == 0 and given == {"asked": steps} else f"exit {code}, printed {out}"
    code, out, _, given, _, _ = call(folder, "watch")
    kept = {"faults": ["console broke", "Error: page broke"], "asked": ["https://example.com/font.woff"]}
    found["watch"] = None if given == kept else f"kept {given}, not {kept}"
    runs = {
        "run a failing step": ({"names": ["good", "bad"]}, 1, [r"PASS good \(", r"FAIL bad: broke here \(", "FAIL in "], ["launch", "close"]),
        "run passing steps": ({"names": ["good"]}, 0, [r"PASS good \(", "PASS in "], ["launch", "close"]),
        "run with no browser": ({"names": ["good"], "missing": "no Chromium here"}, 1, ["FAIL setup: no Chromium here$"], []),
        "run a failing prepare": ({"names": ["good"], "name": "prepare"}, 1, ["FAIL setup: no contract$", "FAIL in "], []),
    }
    for case, (given_call, status, patterns, launched) in runs.items():
        code, out, err, given, notes, left = call(folder, given_call.get("name", "run"), names=given_call["names"], missing=given_call.get("missing", ""))
        printed = out[:-1]
        missed = [why for why, wrong in (
            (f"gave {given}, not code {status}", given != {"code": status}),
            (f"printed {printed}, not lines matching {patterns}", len(printed) != len(patterns) or not all(re.match(pattern, line) for pattern, line in zip(patterns, printed))),
            (f"the browser noted {notes}, not {launched}", notes != launched),
            ("left its scratch folder", left),
            (f"ended {err.strip()!r}", code != 0),
        ) if wrong]
        found[case] = "; ".join(missed) or None
    return found


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="step-runs-") as folder:
        folder = pathlib.Path(folder)
        shutil.copy(LIB / "run-steps.cjs", folder / "run-steps.cjs")
        (folder / "launch-browser.cjs").write_text(BROWSER)
        (folder / "drive.cjs").write_text(DRIVER)
        found = cases(folder)
    lines = [f"FAIL {case}: {why}" if why else f"PASS {case}" for case, why in found.items()]
    print("\n".join(lines))
    passed = all(line.startswith("PASS") for line in lines)
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
