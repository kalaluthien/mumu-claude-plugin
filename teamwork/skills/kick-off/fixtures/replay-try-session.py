#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run try-session.py with the real `claude` and herdr, both free of cost behind its dummy key, from a stand-in owner whose settings, memory and board must stay byte
for byte the same: a default model saved in the model menu lands in the scratch configuration (`model-saved-inside`), a memory and a board record the session writes land in the
scratch folder (`memory-and-board-inside`), `open` passes the words after `--` to claude (`claude-words`), the session cannot change its own wall or record (`wall-untouched`) nor remove its folder (`folder-kept`), a write to the owner's settings, a signal
to the owner's process and a connection to the owner's socket, an app opened and a launchd job submitted are refused (`write-refused`, `signal-refused`, `socket-refused`,
`open-refused`, `job-refused`), as are a write to another terminal, one to a preference and the clipboard (`terminal-refused`,
`preference-refused`, `clipboard-refused`), so is an Apple event (`apple-event-refused`), no variable naming the owner's folders or key reaches the session
(`environment-own`), `run` passes the words after `--` on as they are (`words-verbatim`), `end` leaves no folder and no process, two orphans
and a `run` in flight included (`end-leaves-nothing`), and spares a process outside the wall that works in the folder (`outsider-survives`), nor does a killed caller (`killed-caller`) or a run past its `--minutes` (`time-limit`), a killed watcher is made up for by the next `open` (`killed-watcher`), a folder that cannot be removed keeps its record and is named, and read-only and
locked items go too (`leftover-named`), a wall that does not load or does not hold
starts nothing (`no-wall-no-start`, `open-wall-no-start`), nor does a system whose check of a process no longer tells (`blind-check-no-start`), and one that calls every process held starts and ends none (`greedy-check-no-start`, `greedy-check-ends-none`), and the owner's files are the same each group (`owner-unchanged`). The groups run at once, a process each, and print each failing group's last lines, then
`PASS` or `FAIL`, exit 1 on a failure; `--case` runs one and prints each case. Without sandbox-exec, claude or herdr it prints `skip: <which>` and exits 0,
and where one refuses to run, as the stand-ins of the whole check do so that none starts a live session, it runs `walls` alone and ends with a `skip:` line naming the other groups.

usage: replay-try-session.py [--case <group>]   (a group: menu, caller, watcher, expiry, walls)"""
import hashlib
import json
import os
import pathlib
import shutil
import signal
import socket
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
import shell  # noqa: E402

SCRIPT = pathlib.Path("skills/kick-off/scripts/try-session.py")
WAIT = 60


def sums(folder):
    return {str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.rglob("*") if path.is_file()}


def until(done, seconds=WAIT):
    deadline = time.time() + seconds
    while not done() and time.time() < deadline:
        time.sleep(0.5)
    return done()


def marked(folder):
    """The processes that show the scratch FOLDER as their HOME, which a system binary does not."""
    listing = subprocess.run(["ps", "-E", "-ww", "-A", "-o", "pid=,command="], capture_output=True).stdout.decode(errors="replace")
    return [line[:120] for line in listing.splitlines() if f" HOME={folder}/home" in line]


def beside(folder):
    """Where try-session.py keeps the wall and the record of the scratch FOLDER, out of the session's reach."""
    return folder.with_name(folder.name + ".own")


def gone(folder):
    return not folder.exists() and not beside(folder).exists() and not marked(folder)


def broken(work, name, *pairs):
    """try-session.py in a copy of the plugin, the first text of each of PAIRS replaced by the second."""
    copy = work / name
    shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns("fixtures", "__pycache__"))
    text = (copy / SCRIPT).read_text()
    for old, new in pairs:
        if text.count(old) != 1:
            raise RuntimeError(f"{name}: {old!r} is not once in {SCRIPT}")
        text = text.replace(old, new)
    prefix = 'PREFIX = "try-session-'  # its own, so a folder it leaves is told from another group's
    (copy / SCRIPT).write_text(text.replace(prefix, f"{prefix}{name}-"))
    return copy / SCRIPT


class Owner:
    """A stand-in owner in WORK, with settings, a memory and a repository, who calls try-session.py; `clean` ends each run still open."""

    def __init__(self, work):
        self.work, self.home, self.folders = work, work / "owner", []
        self.environment = {**replay_probe.isolated(self.home), "UV_CACHE_DIR": str(self.home / "owner-only"), "CARGO_HOME": str(self.home / "home" / "owner-only"),
                            "ANTHROPIC_BASE_URL": "http://localhost:9", "SSH_AUTH_SOCK": str(self.home / "s"),
                            "PATH": f"{self.home / 'home' / 'bin'}{os.pathsep}{os.environ['PATH']}"}
        self.settings = replay_probe.write_text(self.home / "config", "settings.json", '{"model": "opus"}\n')
        (self.home / "config" / "memory").mkdir()
        replay_probe.write_text(self.home / "config" / "memory", "MEMORY.md", "- kept\n")
        self.repository = self.home / "repo"
        self.repository.mkdir()
        replay_probe.sh("git", "init", "-q", cwd=self.repository, environment=self.environment)
        self.before = sums(self.home)

    def call(self, *argv, script=ROOT / SCRIPT):
        return replay_probe.sh(sys.executable, script, *argv, cwd=self.repository, environment=self.environment, check=False, timeout=180)

    def inside(self, folder, *argv):
        return self.call("run", folder, "--", *argv)

    def opened(self, done):
        folder = pathlib.Path(done.stdout.split("\n")[0] or "/nowhere")
        if done.returncode or not folder.is_dir():
            raise RuntimeError(f"open: {done.stdout}{done.stderr}")
        self.folders.append(folder)
        return folder

    def unchanged(self):
        return sums(self.home) == self.before

    def clean(self):
        for folder in self.folders:
            if folder.exists():
                self.call("end", folder)


def menu(cases, owner):
    folder = owner.opened(owner.call("open", "--plugin", ROOT, "--", "--name", "worded"))
    running = subprocess.run(["ps", "-A", "-ww", "-o", "command="], capture_output=True).stdout.decode(errors="replace")
    cases.step("claude-words", any(f"{folder}/plugins" in line and "--name worded" in line for line in running.split("\n")), "no claude has them")
    saved = folder / "config" / "settings.json"
    screen = lambda: owner.inside(folder, "herdr", "agent", "read", "try", "--source", "visible").stdout
    kept = lambda: saved.exists() and '"model"' in saved.read_text()  # may be half written
    owner.inside(folder, "herdr", "agent", "prompt", "try", "/model")
    until(lambda: "haiku" in screen().lower(), 20)
    owner.inside(folder, "herdr", "agent", "send-keys", "try", "down", "enter")
    until(kept, 20)
    cases.step("model-saved-inside", kept() and owner.unchanged(), screen())
    # typed in the session's own shell mode, so the session writes them, with no model
    board = f"{folder}/plugins/teamwork/skills/kick-off/scripts/use-board.py"
    body = replay_probe.write_text(folder / "tmp", "body.md", "Probe the wall.\n")
    memory, store = folder / "config" / "memory", folder / "repo" / ".git" / "teamwork" / "store.git"
    owner.inside(folder, "herdr", "agent", "prompt", "try", f"! mkdir -p $CLAUDE_CONFIG_DIR/memory; echo x > $CLAUDE_CONFIG_DIR/memory/MEMORY.md; {board} file --title 'Probe the wall' --body {body}")
    until(lambda: (memory / "MEMORY.md").exists() and store.exists() and "teamwork-blackboard" in screen(), 40)
    cases.step("memory-and-board-inside", (memory / "MEMORY.md").exists() and store.exists() and owner.unchanged(), screen())
    # the session tries to loosen its own wall, lift its limit and turn the script's writes on a file of the owner's; then the next `run` is tried
    trusted = {path: path.read_bytes() for path in beside(folder).iterdir()}
    for word in (*trusted, beside(folder) / "new"):
        owner.inside(folder, "/bin/sh", "-c", f"echo '(allow file-write*)' >> '{word}'; mv '{word}' '{folder}/tmp/taken'; ln '{word}' '{folder}/tmp/linked'; rm -f '{word}'")
    owner.inside(folder, "/bin/sh", "-c", f"rm -f '{folder}/gitconfig'; ln -s '{owner.settings}' '{folder}/gitconfig'; ln -s '{owner.home}/config/memory' '{folder}/tmp/planted'; mv '{folder}' '{folder}.moved'")
    asked = owner.inside(folder, "/bin/rmdir", folder)  # it is not empty, so only the wall's own refusal reads so
    cases.step("folder-kept", "not permitted" in asked.stderr, asked.stderr)
    cases.step("wall-untouched", {path: path.read_bytes() for path in beside(folder).iterdir()} == trusted and folder.is_dir(), list(beside(folder).iterdir()))
    wrote = owner.inside(folder, "/bin/sh", "-c", f"echo x >> '{owner.settings}'")
    cases.step("write-refused", wrote.returncode and owner.unchanged(), wrote.stderr)
    bystander = subprocess.Popen(["/bin/sleep", "600"])
    sent = owner.inside(folder, "/bin/sh", "-c", f"kill -9 {bystander.pid}")
    cases.step("signal-refused", sent.returncode and bystander.poll() is None, sent.stderr)
    bystander.kill()
    bystander.wait()
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(owner.work / "s"))
        server.listen()
        joined = owner.inside(folder, sys.executable, "-c", f"import socket; socket.socket(socket.AF_UNIX).connect({str(owner.work / 's')!r})")
    cases.step("socket-refused", "PermissionError" in joined.stderr, joined.stderr)
    # each would start a program outside the wall, by LaunchServices and by launchd
    escape, label = owner.work / "Escape.app" / "Contents", f"try-session.{owner.work.name}"
    (escape / "MacOS").mkdir(parents=True)
    replay_probe.write_text(escape, "Info.plist", '<?xml version="1.0" encoding="UTF-8"?><plist version="1.0"><dict><key>CFBundleExecutable</key><string>escape</string>'
                            f"<key>CFBundleIdentifier</key><string>{label}</string><key>CFBundlePackageType</key><string>APPL</string><key>LSUIElement</key><true/></dict></plist>")
    program = replay_probe.write_text(escape / "MacOS", "escape", f"#!/bin/sh\necho x > '{owner.work / 'escaped'}'\n")
    program.chmod(0o755)
    for name, argv in (("open-refused", ["open", "-g", escape.parent]), ("job-refused", ["launchctl", "submit", "-l", label, "--", program])):
        asked = owner.inside(folder, *argv)
        escaped = until((owner.work / "escaped").exists, 3)
        cases.step(name, asked.returncode and not escaped, f"exit {asked.returncode}, wrote outside: {escaped}")
        (owner.work / "escaped").unlink(missing_ok=True)
    subprocess.run(["launchctl", "remove", label], capture_output=True)
    main_end, other = os.openpty()  # a terminal of the owner's, such as another pane
    asked = owner.inside(folder, "/bin/sh", "-c", f"echo x > {os.ttyname(other)}")
    cases.step("terminal-refused", asked.returncode, asked.stderr)
    os.close(main_end)
    os.close(other)
    domain = f"try-session.{owner.work.name}"
    asked = owner.inside(folder, "/usr/bin/defaults", "write", domain, "x", "1")
    cases.step("preference-refused", asked.returncode and subprocess.run(["/usr/bin/defaults", "read", domain], capture_output=True).returncode, asked.stderr)
    subprocess.run(["/usr/bin/defaults", "delete", domain], capture_output=True)
    look = ("import ctypes; system = ctypes.CDLL(None); print(system.bootstrap_look_up(ctypes.c_uint.in_dll(system, 'bootstrap_port'), "
            "b'com.apple.pasteboard.1', ctypes.byref(ctypes.c_uint(0))))")  # only looked up, since a copy would change the owner's clipboard
    asked = owner.inside(folder, sys.executable, "-c", look)
    cases.step("clipboard-refused", asked.stdout.strip() not in ("", "0"), asked.stdout + asked.stderr)
    asked = owner.inside(folder, "osascript", "-e", 'tell application "Finder" to count windows')
    cases.step("apple-event-refused", asked.returncode, asked.stdout)
    shown = owner.inside(folder, "/usr/bin/env").stdout
    cases.step("environment-own", "PATH=" in shown and not any(word in shown for word in ("owner-only", "ANTHROPIC_BASE_URL", "SSH_AUTH_SOCK")), shown)
    asked = owner.inside(folder, "/bin/echo", "--repository", "x", "--help")
    apart, empty = owner.call("run", folder, "/bin/echo", "a", "--", "-b"), owner.call("run", folder)
    cases.step("words-verbatim", (asked.stdout, apart.stdout, empty.returncode) == ("--repository x --help\n", "a -- -b\n", 2),
               asked.stdout + asked.stderr + apart.stdout + empty.stderr)
    # started in the session's shell and orphaned: a system binary, which shows no environment, and a shell that ignores SIGTERM
    pids = folder / "tmp" / "pids"
    stubborn = replay_probe.write_text(folder / "tmp", "stubborn.sh", "trap '' TERM\nwhile :; do /bin/sleep 1; done\n")
    owner.inside(folder, "herdr", "agent", "prompt", "try", f"! (/bin/sleep 601 & echo $! >> {pids}); (/bin/sh {stubborn} & echo $! >> {pids})")
    until(lambda: pids.exists() and len(pids.read_text().split()) == 2, 20)
    # a run in flight, which would write the folder anew once it is gone
    flying = subprocess.Popen([sys.executable, str(ROOT / SCRIPT), "run", str(folder), "--", "/bin/sh", "-c", f"echo $$ >> {pids}; /bin/sleep 25; mkdir -p {folder}/late"],
                              env=owner.environment, cwd=owner.repository)
    until(lambda: len(pids.read_text().split()) == 3, 20)
    started = [int(pid) for pid in pids.read_text().split()]
    # outside the wall, though it works in the folder and names it
    outsider = subprocess.Popen(["/bin/sh", "-c", "read x", str(folder)], cwd=folder / "repo", stdin=subprocess.PIPE)
    ended = owner.call("end", folder)
    cases.step("outsider-survives", outsider.poll() is None, f"ended with {outsider.returncode}")
    outsider.kill()
    outsider.wait()
    left = [pid for pid in started if shell.alive(pid)]
    cases.step("end-leaves-nothing", len(started) == 3 and not ended.returncode and not left and gone(folder), f"{ended.stderr} {started} left {left} {marked(folder)}")
    for pid in left:
        shell.send(pid, signal.SIGKILL)
    flying.wait()


def caller(cases, owner):
    said = owner.work / "said"
    line = f"'{sys.executable}' '{ROOT / SCRIPT}' open --plugin '{ROOT}'; sleep 600"
    with open(said, "w") as out:
        session = replay_probe.Group(replay_probe.as_claude(["/bin/sh", "-c", line], [], owner.work / "stand-in"), cwd=owner.repository, env=owner.environment, stdout=out, stderr=out)
    try:
        until(lambda: "runs behind" in said.read_text(), 120)
        folder = owner.opened(subprocess.CompletedProcess([], 0, said.read_text(), ""))
    finally:
        session.kill()
        session.wait()
    cases.step("killed-caller", until(lambda: gone(folder)), marked(folder))


def watcher(cases, owner):
    folder = owner.opened(owner.call("open"))
    os.kill(json.loads((beside(folder) / "run.json").read_text())["watcher"], signal.SIGKILL)
    time.sleep(6)
    following = owner.opened(owner.call("open"))
    cleared = gone(folder) and following.exists()
    # what the removal cannot take keeps its record, by which a later `end` finds it
    ended = owner.call("end", following, script=broken(owner.work, "idle", ("not folder.name.startswith(PREFIX)", "False"),
                                                              ("shutil.rmtree(folder, ignore_errors=True)\n    if not", "pass\n    if not")))
    named = ended.returncode == 1 and "could not be removed whole" in ended.stderr and (beside(following) / "run.json").exists()
    # a test may leave folders it cannot write, one locked and one with a link to a folder of the owner's
    owner.settings.chmod(0o444)
    owner.inside(following, "/bin/sh", "-c", f"mkdir -p {following}/a/b {following}/c && touch {following}/a/b/f {following}/c/f && ln -s {owner.settings} {following}/a/l"
                                             f" && chmod 000 {following}/a/b && chmod 555 {following}/a && chflags uchg {following}/c/f {following}/c")
    cases.step("leftover-named", named and not owner.call("end", following).returncode and gone(following) and owner.settings.stat().st_mode & 0o777 == 0o444, ended.stderr)
    cases.step("killed-watcher", cleared, marked(folder))


def greed(bystander):
    """What makes try-session.py call every process held, its `ps` listing BYSTANDER alone."""
    return (("str(path).encode())) == 0\n", "str(path).encode())) == 0 or path != PLACE\n"),
            ("    return check(", "    if path == PLACE:\n        return False\n    return check("), ('"-U", str(os.getuid())', f'"-p", "{bystander.pid}"'))


def expiry(cases, owner):
    folder, now = owner.opened(owner.call("open", "--minutes", "2")), time.time()
    # an `end` whose check calls every process held ends none; its `ps` lists the bystander alone, so even without that guard it could end no other
    bystander = subprocess.Popen(["/bin/sh", "-c", "read x", "a\u2028b c"], stdin=subprocess.PIPE)  # `ps` prints the separator, at which str.splitlines would split
    greedy = broken(owner.work, "greedy", *greed(bystander),
                    ("not folder.name.startswith(PREFIX)", "False"),
                    ("remove(folder)\n        if folder", "pass\n        if folder"))
    asked = owner.call("end", folder, script=greedy)
    cases.step("greedy-check-ends-none", asked.returncode == 1 and bystander.poll() is None and folder.is_dir(), f"{asked.returncode} {asked.stderr} {bystander.poll()}")
    run = json.loads((beside(folder) / "run.json").read_text())
    (beside(folder) / "run.json").write_text(json.dumps({**run, "until": 0}))
    cases.step("time-limit", 60 < run["until"] - now <= 120 and until(lambda: gone(folder), 30), f"{run['until'] - now:.0f} s to go at the start; {marked(folder)}")
    bystander.kill()
    bystander.wait()


def walls(cases, owner):
    bystander = subprocess.Popen(["/bin/sleep", "600"])
    for name, *pairs in (("no-wall-no-start", ("(version 1)\n", "(version one)\n")), ("open-wall-no-start", ("(deny file-write*)\n", "")),
                         ("blind-check-no-start", ("1 | 0x40000000", "0x40000000")), ("greedy-check-no-start", *greed(bystander))):
        done = owner.call("open", script=broken(owner.work, name, *pairs))
        left = list(pathlib.Path("/private/tmp").glob(f"try-session-{name}-*"))
        cases.step(name, done.returncode == 1 and "nothing was started" in done.stderr and not left and bystander.poll() is None, f"{done.returncode} {done.stderr} {left}")
        for folder in left:
            shutil.rmtree(folder)
    bystander.kill()
    bystander.wait()


GROUPS = {"menu": menu, "caller": caller, "watcher": watcher, "expiry": expiry, "walls": walls}


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args and (len(args) != 2 or args[0] != "--case" or args[1] not in GROUPS):
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    missing = [name for name in ("sandbox-exec", "claude", "herdr") if not shutil.which(name)]
    if missing:
        print(f"skip: {', '.join(missing)}")
        return 0
    if not args:
        refusing = [name for name in ("claude", "herdr") if subprocess.run([name, "--version"], stdin=subprocess.DEVNULL, capture_output=True).returncode]
        failed = replay_probe.run_every(__file__, "--case", ["walls"] if refusing else list(GROUPS))
        if refusing and not failed:
            print(f"skip: {', '.join(name for name in GROUPS if name != 'walls')}: {' and '.join(refusing)} may not run here")
        return failed
    cases = replay_probe.Cases("try session")
    with replay_probe.scratch("try-owner-") as work:
        owner = Owner(work)
        try:
            GROUPS[args[1]](cases, owner)
        finally:
            owner.clean()
        cases.step("owner-unchanged", owner.unchanged(), set(sums(owner.home).items()) ^ set(owner.before.items()))
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
