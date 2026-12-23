#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Try a real Claude Code session out behind a wall: it can write files only in a scratch folder of its own, which goes with all it started.

usage: try-session.py open [--plugin <folder>]... [--minutes <n>] [<claude argument>...]
usage: try-session.py run <scratch> <command>...
usage: try-session.py end <scratch>

`open` makes the folder, shows that a write outside it is refused, starts a herdr server of its own in it and in that one session, `try`, with a copy of each
`--plugin`, and prints the folder. HOME, the Claude configuration, plugin data and the git repository `repo` it starts in are all in the folder; its API key is a
dummy, so menus, hooks and monitors work and no model answers: a test that needs a model's answer has no walled
way yet, and meanwhile reads the owner's login in place, points its tools and every write at a copy, and saves no default. The wall keeps a test from accidents and is no jail for
hostile code: a port on this Mac stays in reach, and so does whatever a process outside does when asked. Claude arguments go after `--`, as does a command of `run` that holds options, each passed on as it is, though herdr takes no claude argument that holds a newline or a tab. `run` runs a
command behind the same wall, such as `run <scratch> -- herdr agent read try --source visible` or `run <scratch> herdr agent send-keys try enter`, from `repo`.
`end` ends every process behind the wall, a `run` still going and a detached one included, and removes the folder; it exits 1 naming each it could not end.
Which processes those are the kernel says by `sandbox_check`, a call Apple does not document: `open` tries it first, and starts nothing when a macOS update changed it.
The wall, the time limit and the environment are kept in `<scratch>.own`, out of the session's reach, which goes with the folder. `open`
leaves a watcher, this script's own verb `watch`, which does the same once the Claude session that called `open` is gone or `--minutes` (20) pass, and the next `open` clears what a
killed watcher left. Without a working `sandbox-exec` nothing starts, exit 1."""
import argparse
import ctypes
import json
import os
import pathlib
import platform
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[3] / "lib"))
import agent  # noqa: E402
import replay_probe  # noqa: E402
import shell  # noqa: E402

PLACE = pathlib.Path("/private/tmp")  # short, since a socket's path holds at most 103 bytes
PREFIX = "try-session-"
NAME = "try"
KEY = "sk-ant-api03-no-key-a-test-session-reaches-no-model"
WALL = "/usr/bin/sandbox-exec"
MINUTES = 20
PATH_FILTER = 1 | 0x40000000  # SANDBOX_FILTER_PATH and SANDBOX_CHECK_NO_REPORT of the system's sandbox library
OWN = ".own"
AFTER = "--"
BLIND = "this macOS no longer says which processes the wall holds, so nothing was started or ended"
# a terminal takes writes only from the wall that made it, since one to a pane of the owner's shows there; preferences and the clipboard are the owner's
# whatever HOME says; signals stay inside the wall and no socket outside the folder is reached but the name resolver's, so neither the live herdr nor a running session hears it;
# an app or job another process starts for it would run outside the wall: lsopen bars `open`, and any sandbox bars `launchctl submit`;
# ps is setuid, which a walled process may not run, and it writes nothing
PROFILE = """(version 1)
(allow default)
(deny file-write*)
(allow file-write* (subpath "{folder}") (literal "/dev/null") (literal "/dev/zero") (literal "/dev/ptmx") (literal "/dev/tty") (literal "/dev/dtracehelper") (regex #"^/dev/fd/"))
(allow file-write* (require-all (regex #"^/dev/ttys[0-9]+") (extension "com.apple.sandbox.pty")))
(deny file-write-unlink (literal "{folder}"))
(deny user-preference-write)
(deny mach-lookup (global-name "com.apple.pasteboard.1"))
(deny network-outbound (remote unix-socket))
(allow network-outbound (remote unix-socket (subpath "{folder}")) (literal "/private/var/run/mDNSResponder"))
(deny signal)
(allow signal (target same-sandbox))
(deny appleevent-send)
(deny lsopen)
(allow process-exec (with no-sandbox) (literal "/bin/ps"))
"""


def own(folder):
    """The folder beside FOLDER with what this script itself trusts, its wall, its record and its environment, since the session may rewrite whatever is in FOLDER."""
    return folder.with_name(folder.name + OWN)


def environment(folder):
    """What every process of the run gets, made once, before the session starts: none of the caller's session, and each place a tool writes by default inside FOLDER."""
    home = str(pathlib.Path.home())
    # a tool's own folder in the caller's home, such as CARGO_HOME, is one the wall refuses it
    kept = {key: value for key, value in replay_probe.isolated(folder).items()
            if not key.startswith(("ANTHROPIC_", "XDG_", "UV_")) and key != "SSH_AUTH_SOCK" and (key in ("PATH", "HOME") or not value.startswith(home))}
    return {**kept, "PATH": f"{folder / 'bin'}{os.pathsep}{kept['PATH']}", "SHELL": "/bin/bash", "TMPDIR": str(folder / "tmp"),
            "CLAUDE_CODE_TMPDIR": str(folder / "tmp"), "XDG_CONFIG_HOME": str(folder / "x"), "XDG_STATE_HOME": str(folder / "x"),
            "XDG_CACHE_HOME": str(folder / "x"), "XDG_DATA_HOME": str(folder / "x"), "UV_PYTHON_INSTALL_DIR": python_folder(),
            "ANTHROPIC_API_KEY": KEY, "DISABLE_AUTOUPDATER": "1"}


def python_folder():
    """Where uv keeps the Pythons it installed, read from there, since a scratch HOME would make it download them again."""
    return shell.run(["uv", "python", "dir"], capture_output=True, text=True).stdout.strip()


def walled(folder, argv):
    return [WALL, "-f", str(own(folder) / "wall.sb"), *map(str, argv)]


def call(folder, *argv, timeout=60):
    return subprocess.run(walled(folder, argv), env=kept(folder)["environment"], cwd=folder / "repo", stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=timeout)


def herdr(folder, *argv):
    done = call(folder, "herdr", *argv)
    if done.returncode:
        raise OSError(f"herdr {' '.join(argv[:2])}: {(done.stdout + done.stderr).strip()}")
    return done.stdout


def prove(folder):
    """Raises OSError unless the wall lets a write into FOLDER and refuses one beside it, and `behind` finds a process it holds."""
    inside, outside = folder / "tmp" / "inside", folder.with_name(folder.name + ".outside")
    touched = [call(folder, "/usr/bin/touch", path) for path in (inside, outside)]
    broken = outside.exists()
    outside.unlink(missing_ok=True)
    if broken or not inside.exists():
        raise OSError(f"the wall does not hold, so nothing was started: {touched[0].stderr.strip() or 'a write outside the folder went through'}")
    held = subprocess.Popen(walled(folder, ["/bin/sleep", "60"]))
    try:
        deadline = time.time() + 5
        while held.pid not in (found := behind(folder)) and time.time() < deadline:  # it is walled only once sandbox-exec has run
            time.sleep(0.1)
    finally:
        held.kill()
        held.wait()
    if held.pid not in found:
        raise OSError(BLIND)


def fill(folder, plugins):
    """The scratch home, configuration, repository and herdr command of FOLDER, and the copies of PLUGINS; the claude arguments that load them."""
    for name in ("bin", "tmp", "x", "repo", "plugins"):
        (folder / name).mkdir()
    (own(folder) / "wall.sb").write_text(PROFILE.format(folder=folder))
    made = environment(folder)
    record(folder, {**kept(folder), "environment": made})
    (folder / "config" / ".claude.json").write_text(json.dumps({
        "hasCompletedOnboarding": True, "theme": "dark", "customApiKeyResponses": {"approved": [KEY[-20:]], "rejected": []},
        "projects": {str(folder / "repo"): {"hasTrustDialogAccepted": True, "hasCompletedProjectOnboarding": True}}}))
    real = shutil.which("herdr")
    if real is None:
        raise OSError("herdr is not on PATH")
    shim = folder / "bin" / "herdr"
    shim.write_text(f"#!/bin/sh\nexec {shlex.quote(real)} --session {NAME} \"$@\"\n")
    shim.chmod(0o755)
    # a pane's login shell builds PATH anew
    (folder / "home" / ".bash_profile").write_text(f"export PATH={shlex.quote(made['PATH'])}\n")
    loaded = []
    for plugin in plugins:
        source = pathlib.Path(plugin).resolve()
        copy = folder / "plugins" / source.name
        shutil.copytree(source, copy, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        loaded += ["--plugin-dir", str(copy)]
    return loaded


def start(options):
    if not os.access(WALL, os.X_OK):
        raise OSError(f"{WALL} is missing, so nothing was started: a test session never runs without its wall")
    sweep()
    limit = options.minutes or MINUTES
    folder = pathlib.Path(tempfile.mkdtemp(prefix=PREFIX, dir=PLACE))
    own(folder).mkdir(0o700)
    record(folder, {"caller": agent.nearest()[0], "until": time.time() + 60 * limit})
    watcher = subprocess.Popen([sys.executable, str(HERE), "watch", str(folder)], start_new_session=True,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    record(folder, {**kept(folder), "watcher": watcher.pid})
    try:
        loaded = fill(folder, options.plugin)
        prove(folder)
        for argv in (["git", "init", "-q"], ["git", "commit", "-q", "--allow-empty", "-m", "start"]):
            call(folder, *argv).check_returncode()
        with open(folder / "herdr.log", "w") as log:
            subprocess.Popen(walled(folder, ["herdr", "server"]), env=kept(folder)["environment"], cwd=folder / "repo", stdin=subprocess.DEVNULL,
                             stdout=log, stderr=log, start_new_session=True)
        reach(folder)
        pane = json.loads(herdr(folder, "workspace", "create", "--cwd", folder / "repo", "--label", NAME, "--no-focus"))["result"]["root_pane"]["pane_id"]
        open_session(folder, pane, [*loaded, *options.argument, *options.words])
    except BaseException as e:
        if BLIND in str(e):  # raised before anything but the wall's own trial ran
            remove(folder)
            raise
        for line in end_run(folder):
            print(f"not ended: {line}", file=sys.stderr)
        raise
    print(f"{folder}\nThe session `{NAME}` runs behind its wall until `try-session.py end {folder}`, for {limit} minutes at most.")
    return 0


def reach(folder):
    """Waits for the server of FOLDER, and raises OSError when the herdr that answers keeps its socket elsewhere, as the live one does."""
    said = ""
    for _ in range(50):
        said = call(folder, "herdr", "status", "server").stdout
        if str(folder) in said and "not running" not in said:
            return
        time.sleep(0.2)
    raise OSError(f"no herdr of its own came up: {said.strip() or (folder / 'herdr.log').read_text().strip()}")


def open_session(folder, pane, arguments):
    said = ""
    for _ in range(30):
        done = call(folder, "herdr", "agent", "start", NAME, "--kind", agent.KIND, "--pane", pane, "--timeout", "60000", "--", *arguments, timeout=90)
        said = done.stdout + done.stderr
        if not done.returncode or '"agent_not_ready"' in said:  # not ready: a dialog holds it, which the caller may want to see
            return
        if '"agent_pane_busy"' not in said:
            break
        time.sleep(1)  # the pane's shell is still starting
    raise OSError(f"herdr agent start: {said.strip()}")


def run(options):
    folder = scratch(options.scratch)
    command = [*options.command, *([AFTER] if options.command and options.words else []), *options.words]  # a `--` behind the command is its own
    if not command:
        shell.refuse(__doc__, "try-session.py run: names no command")
    return subprocess.run(walled(folder, command), env=kept(folder)["environment"], cwd=folder / "repo").returncode


def end(options):
    left = end_run(scratch(options.scratch))
    for line in left:
        print(f"not ended: {line}", file=sys.stderr)
    return 1 if left else 0


def watch(options):
    folder = scratch(options.scratch)
    while own(folder).exists():
        now = kept(folder)
        caller = now.get("caller")
        if time.time() >= now.get("until", 0) or caller and not shell.alive(caller):
            end_run(folder)
            return 0
        time.sleep(1)
    return 0


def sweep():
    """Ends each run whose watcher is gone, naming what stays."""
    for beside in PLACE.glob(f"{PREFIX}*{OWN}"):
        folder = beside.with_name(beside.name.removesuffix(OWN))
        if beside.is_dir() and not beside.is_symlink() and beside.stat().st_uid == os.getuid() and (now := kept(folder)):
            if not (now.get("watcher") and shell.alive(now["watcher"])) and time.time() - (beside / "run.json").stat().st_mtime > 5:  # a newer one may still be starting its watcher
                for line in end_run(folder):
                    print(f"left by an earlier run in {folder}, not ended: {line}", file=sys.stderr)


def end_run(folder):
    """Ends every process behind the wall of FOLDER and then removes it; a line per process that stayed, with which the folder stays too."""
    left = {}
    for number in (signal.SIGTERM, signal.SIGKILL):
        deadline = time.time() + 5
        while (left := behind(folder)) and time.time() < deadline:
            for pid in left:
                shell.send(pid, number)
            time.sleep(0.2)
    if not left:
        remove(folder)
        if folder.exists():
            return [f"the folder {folder} could not be removed whole"]
    return [f"{pid} {command[:120]}" for pid, command in left.items()]


def remove(folder):
    # a test may leave read-only or locked items; behind the wall, so no link leads the change out
    for argv in (["/usr/bin/chflags", "-R", "nouchg", folder], ["/bin/chmod", "-R", "u+rwx", folder]):
        subprocess.run(walled(folder, argv), cwd=PLACE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.rmtree(folder, ignore_errors=True)
    if not folder.exists():  # its record last, by which the next `open` finds what is left
        shutil.rmtree(own(folder), ignore_errors=True)


def behind(folder):
    """{pid: command} of every process behind the wall of FOLDER, whoever its parent is: the kernel says of each whether it may write in FOLDER and not beside it,
    which holds for what the wall's processes start and for no other, while a system binary hides a mark in its environment."""
    listing = shell.run(["ps", "-U", str(os.getuid()), "-o", "pid=,command="], capture_output=True).stdout.decode(errors="replace")
    rows = [line.split(None, 1) for line in listing.split("\n")]  # not `splitlines`, since an argument may hold U+2028, and `ps` prints a newline in one as \012
    held = lambda pid: may_write(pid, folder) and not may_write(pid, PLACE)
    if held(os.getpid()):  # this process is outside, so the answer is worthless, and ending by it would end the owner's programs
        raise OSError(BLIND)
    return {int(row[0]): row[1] for row in rows if len(row) == 2 and held(int(row[0]))}


def may_write(pid, path):
    """Whether the sandbox of PID, if it has one, lets it write in the folder PATH, by the system's own `sandbox_check`."""
    check = ctypes.CDLL(None).sandbox_check
    padding = [ctypes.c_long(0)] * (5 if platform.machine() == "arm64" else 0)  # its path is a variadic argument, which arm64 macOS passes on the stack, after 8 registers
    return check(ctypes.c_int(pid), b"file-write-data", ctypes.c_int(PATH_FILTER), *padding, ctypes.c_char_p(str(path).encode())) == 0


def scratch(text):
    """The folder TEXT of a run; LookupError for any other, since `end` removes it whole."""
    folder = pathlib.Path(text).resolve()
    if folder.parent != PLACE or not folder.name.startswith(PREFIX) or not (own(folder) / "run.json").is_file():
        raise LookupError(f"{text}: no scratch folder that `try-session.py open` printed, or it has ended")
    return folder


def record(folder, values):
    part = own(folder) / "run.json.part"
    part.write_text(json.dumps(values))
    part.replace(own(folder) / "run.json")


def kept(folder):
    try:
        return json.loads((own(folder) / "run.json").read_text())
    except (OSError, ValueError):
        return {}


def minutes(text):
    if not (text.isascii() and text.isdigit() and 0 < int(text) <= 120):
        raise ValueError("wants a number from 1 to 120")
    return int(text)


if __name__ == "__main__":
    given = sys.argv[1:]
    cut = given.index(AFTER) if AFTER in given else len(given)  # the words after it belong to another program, `--help` included

    def handed(function):
        return lambda options: function(argparse.Namespace(**vars(options), words=given[cut + 1:]))
    shell.command(__doc__, {"open": (handed(start), "--plugin=* --minutes= <argument>..."), "run": (handed(run), "<scratch> <command>..."), "end": (end, "<scratch>"),
                            "watch": (watch, "<scratch>")}, given[:cut], types={"minutes": minutes})
