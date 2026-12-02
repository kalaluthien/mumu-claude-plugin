#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run `.github/check-repository.py` on a throwaway git root whose fixture runners say what they find around them, and print `ok <case>` or
`FAIL <case>: <detail>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-runner-offline.py

Runners: `probe` writes what it finds and exits 0, `needy` runs `gh` and exits as it does, and a skill script lists one step, `look`, which
writes the home it finds. The check runs with a home that holds a file, a Claude config and an XDG config named, and no proxy set. Cases:
- `home`: `probe` finds a home that is an empty folder and not the caller's;
- `config`: `probe` finds neither `CLAUDE_CONFIG_DIR` nor `XDG_CONFIG_HOME`;
- `outside`: a request `probe` sends to an outside address by `http` and by `https` is refused inside 5 s, and each of the six proxy variables
  names one loopback port;
- `loopback`: a request `probe` sends to a server it started on the loopback address is answered;
- `git`: `git ls-remote` of an `https` url fails for `probe` saying the transport is not allowed, and one of a `file` url is answered;
- `refusing`: `curl`, `wget`, `gh`, `claude` and `herdr` each exit non-zero for `probe` saying a fixture runner may not;
- `needy`: the check fails, naming `needy` with its exit status;
- `step`: the step finds the caller's home.
Exits 0 on `PASS`, 1 on `FAIL`, 2 with this text for any argument. Standard library only, Python 3.14."""

import json
import os
import pathlib
import subprocess
import sys
import tempfile

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
PROXIES = ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy")
REFUSING = ("curl", "wget", "gh", "claude", "herdr")
PROBE = """import http.server, json, os, subprocess, sys, threading, time, urllib.request

found = {"home": os.environ.get("HOME"), "listed": sorted(os.listdir(os.environ["HOME"])), "config": [key for key in ("CLAUDE_CONFIG_DIR", "XDG_CONFIG_HOME") if key in os.environ],
         "proxies": [os.environ.get(key) for key in %r], "outside": {}, "refusing": {}}
for url in ("http://192.0.2.1/", "https://192.0.2.1/"):
    began = time.time()
    try:
        urllib.request.urlopen(url, timeout=20)
        found["outside"][url] = "answered"
    except OSError as error:
        found["outside"][url] = [time.time() - began, str(error)]
server = http.server.HTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
threading.Thread(target=server.serve_forever, daemon=True).start()
try:
    found["loopback"] = urllib.request.urlopen("http://127.0.0.1:%%d/" %% server.server_port, timeout=20).status
except OSError as error:
    found["loopback"] = str(error)
done = subprocess.run(["git", "ls-remote", "https://192.0.2.1/x.git"], capture_output=True, text=True)
found["git"] = [done.returncode, done.stderr]
found["git-file"] = subprocess.run(["git", "ls-remote", "file://" + os.getcwd()], capture_output=True, text=True).returncode
for name in %r:
    done = subprocess.run([name, "--version"], capture_output=True, text=True)
    found["refusing"][name] = [done.returncode, done.stderr]
open(os.environ["RUNNERS_LOG"], "w").write(json.dumps(found))
""" % (PROXIES, REFUSING)
NEEDY = "import subprocess, sys\nsys.exit(subprocess.run(['gh', '--version']).returncode)\n"
STEPPED = '''"""Write the home this step finds.

usage: look.py steps | look
"""
import os, sys
if sys.argv[1:] == ["steps"]:
    print("look")
elif sys.argv[1:] == ["look"]:
    open(os.environ["STEP_LOG"], "w").write(os.environ.get("HOME", ""))
elif {"-h", "--help"} & set(sys.argv[1:]):
    print(__doc__)
else:
    print(__doc__, file=sys.stderr)
    sys.exit(2)
'''


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    passed = True

    def step(name, held, detail):
        nonlocal passed
        print(f"ok {name}" if held else f"FAIL {name}: {' '.join(str(detail).split())[:900]}")
        passed = passed and held

    with tempfile.TemporaryDirectory() as scratch:
        work, log, step_log, home = pathlib.Path(scratch, "root"), pathlib.Path(scratch, "probe.json"), pathlib.Path(scratch, "step.txt"), pathlib.Path(scratch, "home")
        for name, body in (("alpha/fixtures/replay-probe.py", PROBE), ("alpha/fixtures/replay-needy.py", NEEDY), ("alpha/skills/beta/scripts/look.py", STEPPED)):
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            (work / name).write_text(body)
        home.mkdir()
        (home / "kept.txt").write_text("one\n")
        subprocess.run(["git", "init", "-q", work], check=True)
        subprocess.run(["git", "-C", work, "add", "-A"], check=True)
        environment = {key: value for key, value in os.environ.items() if key not in PROXIES and key != "PYTHONPATH"}
        environment.update(RUNNERS_LOG=str(log), STEP_LOG=str(step_log), HOME=str(home), CLAUDE_CONFIG_DIR=str(home / "claude"), XDG_CONFIG_HOME=str(home / "config"))
        done = subprocess.run([sys.executable, str(CHECK), str(work)], capture_output=True, text=True, env=environment)
        try:
            found = json.loads(log.read_text())
        except (OSError, ValueError) as error:
            found = {}
            step("probe", False, f"{error}; {done.stdout[-600:]}")
        step("home", found.get("home") not in (None, str(home)) and found.get("listed") == [], (found.get("home"), found.get("listed")))
        step("config", found.get("config") == [], found.get("config"))
        proxies, outside = found.get("proxies") or [None], found.get("outside") or {}
        step("outside", len(outside) == 2 and all(isinstance(seen, list) and seen[0] < 5 for seen in outside.values())
             and len(set(proxies)) == 1 and str(proxies[0]).startswith("http://127.0.0.1:"), (outside, proxies))
        step("loopback", found.get("loopback") == 200, found.get("loopback"))
        git = found.get("git") or [0, ""]
        step("git", git[0] != 0 and "not allowed" in git[1] and found.get("git-file") == 0, (git, found.get("git-file")))
        refusing = found.get("refusing") or {}
        step("refusing", sorted(refusing) == sorted(REFUSING) and all(code != 0 and "a fixture runner may not" in said for code, said in refusing.values()), refusing)
        lines = done.stdout.splitlines()
        step("needy", done.returncode == 1 and [line for line in lines if line.startswith("fixture ")] == ["fixture alpha/fixtures/replay-needy.py: exit 1, a fixture runner may not reach the network"] and "1 failures" in lines[-1], lines[-3:])
        step("step", step_log.exists() and step_log.read_text() == str(home), step_log.read_text() if step_log.exists() else "no step ran")
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
