"""The harness every fixture runner stands on: `Cases`, its `ok`/`fail` lines and verdict, and `Sandbox`, a scratch git repository cut off from this machine, with a fake herdr.
A call the fake herdr refuses fails the verdict. A runner that imports this waits for its place on the machine first."""
import atexit
import concurrent.futures
import contextlib
import fcntl
import functools
import json
import os
import pathlib
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid

import own_time

PLUGIN = pathlib.Path(__file__).resolve().parents[1]
FAKE_HERDR = PLUGIN / "skills" / "kick-off" / "fixtures" / "fake-herdr"
ROUTER = PLUGIN / "hooks" / "route-event.py"
MONITOR = PLUGIN / "monitors" / "print-team-gaps.py"
IDENTITY = {"GIT_AUTHOR_NAME": "probe", "GIT_AUTHOR_EMAIL": "probe@example.com",
            "GIT_COMMITTER_NAME": "probe", "GIT_COMMITTER_EMAIL": "probe@example.com"}
CHECK = "1. [check] **The probe prints PASS when it runs**: `basename PASS || echo FAIL` prints `PASS`; on base `FAIL`; covers: `probe.py`.\n"
BODY = f"A summary.\n\n## Goal\n\nDo it.\n\nPath: caller: the probe run; meets: the owner\n\n## Definition of done\n\n{CHECK}"
# maintenance in the foreground, since a detached one still writes in a repository a copy or a removal is reading
GIT_CONFIG = "[user]\n\tname = probe\n\temail = probe@example.com\n[init]\n\tdefaultBranch = main\n[maintenance]\n\tautoDetach = false\n[gc]\n\tautoDetach = false\n"
# a session's own variables, which would let a script under test reach the live herdr or hc, the session's transcript or another repository
SESSION_PREFIXES = ("HERDR_", "HC_", "CLAUDE", "TEAMWORK_", "GH_", "GIT_")
PLACE = "TEAMWORK_PLACE"  # as `turns` sets it, which a plugin copy with no policy file could not import
CASES = "CHECK_CASES"  # how many cases a runner may run at once, set by a repository's check for the runners, or the copies of one, that it starts together
KEPT = ("GIT_ALLOW_PROTOCOL", PLACE)  # set by a caller that bars the network, and by a run that holds a place for all it starts
DETAIL = 1500
_refusal_logs, _refused = [], []
# so a runner a `timeout` ends still ends what it started; set here, since only the main thread may and a runner opens folders in others
signal.signal(signal.SIGTERM, lambda number, _frame: sys.exit(128 + number))


def take_place():
    """Hold a place for this process until it ends, when it is a runner's own run and not a call that only prints."""
    program = pathlib.Path(sys.argv[0]).name
    if program.startswith("replay-") and PLACE not in os.environ and not {"-h", "--help"} & set(sys.argv[1:]):
        import turns  # here, since a script that is no runner imports this module too
        held = contextlib.ExitStack()
        os.environ.update(held.enter_context(turns.place(program)))
        atexit.register(held.close)


take_place()


class Cases:
    """A runner's cases; ONLY names those `wanted` runs, and `finish` fails each name `wanted` never met."""

    def __init__(self, words="", only=()):
        self.words, self.only, self.failed, self.met = words, only, [], set()

    def wanted(self, name):
        self.met.add(name)
        return not self.only or name in self.only

    def step(self, name, ok, detail=""):
        said = " ".join(str(detail).split())
        said = said if len(said) <= DETAIL else f"{said[:DETAIL // 2]} ... {said[-DETAIL // 2:]}"
        print(f"ok {name}" if ok else f"fail {name}: {said}", flush=True)
        if not ok:
            self.failed.append(name)
        return ok

    def finish(self):
        collect_refusals()
        for call in dict.fromkeys(_refused):
            self.step("herdr-calls", False, f"{call}: the fake herdr refused this call, which the plugin must not make")
        _refused.clear()
        for name in self.only:
            if name not in self.met:
                self.step(name, False, "no case of this name")
        print(("FAIL" if self.failed else "PASS") + (f" {self.words}" if self.words else ""), flush=True)
        return 1 if self.failed else 0


def fail(why):
    print(f"FAIL: {why}")
    return 1


def collect_refusals():
    """Keep the calls each sandbox's fake herdr refused, read once, since a scratch folder may go before the verdict."""
    for path in _refusal_logs:
        if path.exists():
            _refused.extend(path.read_text().splitlines())
            path.unlink()


@contextlib.contextmanager
def scratch(prefix="replay-"):
    folder = pathlib.Path(tempfile.mkdtemp(prefix=prefix)).resolve()
    try:
        yield folder
    finally:
        collect_refusals()
        for path, names, _ in os.walk(folder):  # a folder a case made read-only would stay, with all above it
            for inner in (pathlib.Path(path, name) for name in names):
                with contextlib.suppress(OSError):
                    inner.is_symlink() or inner.chmod(0o700)
        shutil.rmtree(folder, ignore_errors=True)


_templates = {}


def copy_template(key, folder, build):
    """FOLDER given a copy of what BUILD wrote, built once per process for KEY, since a copy costs less than the dozen git processes of a build; a path of the built folder inside a file, such as a remote, is made to name FOLDER."""
    if key not in _templates:
        built = pathlib.Path(tempfile.mkdtemp(prefix="template-"))
        atexit.register(shutil.rmtree, built, ignore_errors=True)
        build(built)
        _templates[key] = built
    built, folder = _templates[key], pathlib.Path(folder)
    shutil.copytree(built, folder, symlinks=True, dirs_exist_ok=True)
    old, new = str(built).encode(), str(folder).encode()
    for path in folder.rglob("*"):
        if path.is_file() and old in (data := path.read_bytes()):
            path.write_bytes(data.replace(old, new))
    return folder


def write_text(folder, name, text):
    path = pathlib.Path(folder) / name
    if path.is_symlink():  # a stand-in replaces a link to the real program, never writes through it
        path.unlink()
    path.write_text(text)
    return path


def isolated(work):
    """This process's environment without a session's variables, with HOME and the Claude config in WORK, the config outside HOME so a reader
that skips CLAUDE_CONFIG_DIR finds nothing, no system or global git config but an identity and `main` as the default branch, and no bytecode written."""
    work = pathlib.Path(work)
    (work / "home").mkdir(parents=True, exist_ok=True)
    (work / "config").mkdir(exist_ok=True)
    write_text(work, "gitconfig", GIT_CONFIG)
    kept = {key: value for key, value in os.environ.items() if not key.startswith(SESSION_PREFIXES) or key in KEPT}
    return {**kept, **IDENTITY, "HOME": str(work / "home"), "CLAUDE_CONFIG_DIR": str(work / "config"), "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": str(work / "gitconfig"), "PYTHONDONTWRITEBYTECODE": "1"}


def line_waits(environment, folder):
    """Whether a process of the ids it is given waits in a line for a turn or a place, as a run in FOLDER with ENVIRONMENT, None for this process's own, finds the lines."""
    environment = os.environ if environment is None else environment

    @functools.lru_cache
    def lines():
        common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=folder, env={**environment, "PATH": os.environ.get("PATH", "")},  # the run's own may hold no git
                                capture_output=True, text=True).stdout.strip()
        homes = [environment.get("CLAUDE_CONFIG_DIR") or pathlib.Path(environment.get("HOME") or pathlib.Path.home(), ".claude"), *([common] if common else [])]
        return [pathlib.Path(home, "teamwork", "turns") for home in homes], environment.get("TEAMWORK_PLACES") and pathlib.Path(environment["TEAMWORK_PLACES"])

    def waits(pids):
        import turns  # not above, since a plugin copy with no policy file could not import it
        return turns.waits(pids, *lines())
    return waits


def until(done, within=120, process=None):
    """What DONE last answered: once that is true, or once PROCESS, else this replay, with all it started had WITHIN seconds of its own time, so that what never comes fails a case instead of holding it."""
    clock = own_time.Clock(process or os.getpid())
    while not (found := done()) and clock.own < within:
        time.sleep(0.05)
        clock.look()
    return found


def ended(process, within=120):
    """The exit code of PROCESS once it ends; a `Spent` when it had WITHIN seconds of its own time and goes on."""
    own_time.finish(process, within)
    return process.returncode


def sh(*argv, cwd, environment, check=True, timeout=120, input=None):
    """The finished command ARGV; a nonzero exit raises RuntimeError with its output unless CHECK is false."""
    argv = [str(word) for word in argv]
    with subprocess.Popen(argv, cwd=cwd, env=environment, stdin=subprocess.PIPE if input else None, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        try:
            out, err = own_time.finish(process, timeout, input, line_waits(environment, cwd))
        except BaseException:
            process.kill()
            raise
    done = subprocess.CompletedProcess(argv, process.returncode, out, err)
    if check and done.returncode:
        raise RuntimeError(f"{' '.join(map(str, argv))}: {done.stdout}{done.stderr}")
    return done


def agent(name, pane, status="idle", workspace="w1", **more):
    """A herdr agent NAME in pane `<WORKSPACE>:p<PANE>` of its own tab, a Claude session unless its name ends in `codex`."""
    return {"name": name, "pane_id": f"{workspace}:p{pane}", "tab_id": f"{workspace}:t{pane}", "workspace_id": workspace, "terminal_id": f"term-{name}",
            "agent": "codex" if name.endswith("codex") else "claude", "agent_status": status, "interactive_ready": True, **more}


def as_claude(argv, options, folder):
    """ARGV run under a stand-in `claude` in FOLDER whose command line holds OPTIONS, since a script takes its session's name from the nearest `claude` above it."""
    stand_in = pathlib.Path(folder) / "claude"
    stand_in.parent.mkdir(parents=True, exist_ok=True)
    try:
        stand_in.symlink_to("/bin/sh")
    except FileExistsError:  # another thread of the same runner made it first
        pass
    return [str(stand_in), "-c", f': {shlex.join(map(str, options))} ; "$@"', "claude", *map(str, argv)]


class Group(subprocess.Popen):
    """A process in a session of its own, whose `kill` ends all it started, since the stand-in `claude` that wraps a script would otherwise leave it running."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, start_new_session=True, **kwargs)

    def kill(self):
        try:
            os.killpg(self.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):  # macOS answers an exited group not yet reaped with the second
            pass


@functools.lru_cache(maxsize=None)
def real_uv():
    """The path of the real `uv`, which `uv` itself names through `UV` when run, since a shim of `uv` on the PATH has a path of its own; None when that is no file."""
    environment = {name: value for name, value in os.environ.items() if name != "UV"}
    found = subprocess.run(["uv", "run", "--no-project", "sh", "-c", 'printf %s "$UV"'], capture_output=True, text=True, env=environment, check=False).stdout
    return found if os.path.isfile(found) else None


CALM = {"load": [1, 1, 1], "cores": 10, "system": None, "pressure": 1, "free": 80, "swap": None, "disk": [150, 460], "battery": None, "processes": [900, 2666], "busy": 1, "users": [], "teams": {}}


class Sandbox:
    """A scratch git repository `repository` on `main` in the folder WORK, and the `environment` its scripts run in, with `fake-herdr/herdr` serving the AGENTS `herdr` sets."""

    def __init__(self, work, agents=(), commit=True):
        self.work = pathlib.Path(work)
        self.bin, self.state, self.calls = self.work / "bin", self.work / "herdr.json", self.work / "herdr.log"
        self.refused = self.work / "herdr-refused.log"
        self.bin.mkdir(parents=True, exist_ok=True)
        _refusal_logs.append(self.refused)
        # Only the real `uv` goes ahead of the caller's PATH, as a link in `bin`: a shim of `uv` may reset the Ctrl-C a turn test relies on, and its folder holds other tools the stand-ins must shadow.
        if real_uv() and not (self.bin / "uv").exists():
            (self.bin / "uv").symlink_to(real_uv())
        self.environment = {**isolated(self.work), "PATH": f"{self.bin}{os.pathsep}{FAKE_HERDR}{os.pathsep}{os.environ['PATH']}",
                            "TEAMWORK_FAKE_HERDR_STATE": str(self.state), "TEAMWORK_FAKE_HERDR_LOG": str(self.calls),
                            "TEAMWORK_FAKE_HERDR_REFUSED": str(self.refused)}
        self.home, self.config = pathlib.Path(self.environment["HOME"]), pathlib.Path(self.environment["CLAUDE_CONFIG_DIR"])
        self.environment["TEAMWORK_FAKE_HERDR_CONFIG"] = str(self.config)
        self.herdr(agents)
        self.gh()
        self.repository = self.init(self.work / "repo", commit)
        self.reading(CALM)

    def reading(self, one):
        """Has each heartbeat take ONE for the machine, and measure no folder of it, for as long as a case runs, so the load of the real one adds no line."""
        (folder := self.config / "teamwork" / "turns").mkdir(parents=True, exist_ok=True)
        (folder / "new").write_text(json.dumps({**one, "at": time.time() + 86400}) + "\n")
        (folder / "new").replace(folder / ".readings.jsonl")
        (folder / ".sizes.json").write_text(json.dumps({"at": time.time() + 86400, "folders": []}))

    def init(self, folder, commit=True):
        return copy_template(commit, folder, lambda built: self.build(built, commit))

    def build(self, folder, commit):
        pathlib.Path(folder).mkdir(parents=True, exist_ok=True)
        self.git("init", "-q", "-b", "main", cwd=folder)
        if commit:
            self.git("commit", "-q", "--allow-empty", "-m", "start", cwd=folder)
        return pathlib.Path(folder)

    def worktree(self, name="seat"):
        tree = self.repository / ".claude" / "worktrees" / name
        if not tree.exists():
            self.git("worktree", "add", "-q", "--detach", str(tree))
        return tree

    def git(self, *argv, cwd=None):
        return sh("git", *argv, cwd=cwd or self.repository, environment=self.environment).stdout

    def store(self, *argv, check=True):
        """What `git ARGV` printed on the store teamwork keeps in the repository's git folder; empty when it failed and CHECK is false."""
        done = sh("git", f"--git-dir={self.repository / '.git' / 'teamwork' / 'store.git'}", *argv, cwd=self.repository, environment=self.environment, check=check)
        return "" if done.returncode else done.stdout

    def change(self, number):
        text = self.store("show", f"refs/teamwork-changes:{number}.json", check=False)
        return json.loads(text) if text else None

    def put_change(self, number, entry):
        """ENTRY written as change NUMBER's record, as no command would write it."""
        self.evaluate("import sys, store; changes = store.Ref(store.CHANGES); changes.write(lambda: changes.stage(sys.argv[1] + '.json', sys.argv[2])); print('null')",
                      number, json.dumps(entry))

    def herdr(self, agents, n=20):
        """The fake herdr's state set to AGENTS, each with a tab labelled by its name; new panes are numbered after N."""
        agents = list(agents)
        tabs = [{"tab_id": listed["tab_id"], "workspace_id": listed["workspace_id"], "label": listed.get("name") or ""} for listed in agents]
        with open(self.state.with_suffix(".lock"), "w") as lock:  # the one each call of the fake holds
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.state.write_text(json.dumps({"n": n, "agents": agents, "tabs": tabs}))
        return agents

    def herdr_state(self):
        return json.loads(self.state.read_text())

    def herdr_calls(self):
        return [json.loads(line) for line in self.calls.read_text().splitlines()] if self.calls.exists() else []

    def gh(self, pulls=None):
        """A `gh` that logs each call to `gh.log` and answers `gh pr list` with PULLS when given, refusing every other call."""
        answer = f"if [ \"$1 $2\" = 'pr list' ]; then cat '{write_text(self.work, 'gh-pulls.json', json.dumps(pulls))}'; exit 0; fi\n" if pulls is not None else ""
        write_text(self.bin, "gh", f"#!/bin/sh\necho \"$@\" >> '{self.work / 'gh.log'}'\n{answer}exit 1\n").chmod(0o755)

    def gh_calls(self):
        log = self.work / "gh.log"
        return log.read_text().splitlines() if log.exists() else []

    def clock(self, when):
        """Commits stamped at WHEN, an ISO time such as `2026-01-05T09:00:00Z`, or at the real time again when WHEN is None."""
        for key in ("GIT_AUTHOR_DATE", "GIT_COMMITTER_DATE"):
            self.environment.pop(key, None) if when is None else self.environment.update({key: when})

    def name_of(self, pane):
        return next((listed.get("name") for listed in self.herdr_state()["agents"] if listed.get("pane_id") == pane), None)

    def command(self, argv, pane=None, claude=None):
        """ARGV as a session runs it: under a stand-in `claude` with the options CLAUDE, else as the name the fake herdr lists for PANE, else nameless, so the session running the replay lends it no name."""
        options = claude if claude is not None else (["--name", self.name_of(pane)] if pane and self.name_of(pane) else [])
        return as_claude(argv, options, self.work / "stand-in")

    def session(self, name, *typed):
        """The `run` options of a session started as NAME, whose transcript holds each row of TYPED: a prompt a person typed, or a (kind, text) pair of that `origin.kind`, such as `peer`; each call writes it anew."""
        session_id = str(uuid.uuid5(uuid.NAMESPACE_URL, name))
        transcript = self.config / "projects" / "sandbox" / f"{session_id}.jsonl"
        transcript.parent.mkdir(parents=True, exist_ok=True)
        rows = [row if isinstance(row, tuple) else ("human", row) for row in typed]
        transcript.write_text("".join(json.dumps({"type": "user", "origin": {"kind": kind}, "message": {"role": "user", "content": text}}, separators=(",", ":")) + "\n"
                                      for kind, text in rows))
        return {"claude": ["--name", name], "CLAUDE_CODE_SESSION_ID": session_id}

    def decider(self, by, said="", manager="probe-manager"):
        """(the `run` options, the `decide` arguments) of a decision by BY: a session started as BY, or for `owner` the session MANAGER, in which the owner typed SAID."""
        if by != "owner":
            return {"claude": ["--name", by]}, []
        return self.session(manager, said), ["--by", "owner", "--owner-said", write_text(self.work, "owner-said.txt", said + "\n")]

    def run(self, argv, pane=None, claude=None, cwd=None, input=None, timeout=120, **variables):
        """ARGV finished as `command` runs it; a run that had TIMEOUT seconds of its own time is ended with all it started, has returncode None and says its time at the end of its stderr. `had` keeps the own time of the last."""
        environment = {**self.environment, **({"HERDR_PANE_ID": pane} if pane else {}), **{key: str(value) for key, value in variables.items()}}
        argv = self.command(argv, pane, claude)
        process = Group(argv, cwd=cwd or self.repository, env=environment, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.had = 0.0
        try:
            out, err = own_time.finish(process, timeout, input, line_waits(environment, cwd or self.repository), lambda clock: setattr(self, "had", clock.own))
            return subprocess.CompletedProcess(argv, process.returncode, out, err)
        except own_time.Spent as e:
            process.kill()
            out, err = process.communicate()
            return subprocess.CompletedProcess(argv, None, out, f"{err}ended past {timeout:g} s: {e.clock.told()}\n")

    def python(self, script, *argv, **options):
        return self.run([sys.executable, script, *argv], **options)

    def board(self, *argv, **options):
        """What use-board.py ARGV printed; a RuntimeError when it refused."""
        done = self.python(PLUGIN / "skills" / "kick-off" / "scripts" / "use-board.py", *argv, **options)
        if done.returncode:
            raise RuntimeError(f"use-board.py {argv[0]}: {done.stdout}{done.stderr}")
        return done.stdout.strip()

    def task(self, title, *options, holders=None, body=BODY, **who):
        """The number of a new task with `file`'s OPTIONS, which HOLDERS hold, written by the session WHO names as `run` takes it."""
        number = self.board("file", "--title", title, "--body", write_text(self.work, "task.md", body), *options, **who).splitlines()[0].rsplit("/", 1)[-1]
        if holders:
            self.board("hold", number, "--holders", holders, **who)
        return number

    def route_task(self, tier, title="Probe a routed task"):
        """The number of a new task whose record gives TIER, so a worker may start on it."""
        manager = {"claude": ["--name", "probe-manager"]}
        self.board("decide", number := self.task(title, **manager), "--decision", "a worker takes this", "--tier", f"{tier}: probe.py and its check are named here", **manager)
        return number

    def evaluate(self, code, *argv, cwd=None):
        """The JSON value the last line of CODE prints, run with the plugin's lib importable and ARGV as its arguments."""
        done = self.run([sys.executable, "-c", code, *argv], cwd=cwd, PYTHONPATH=PLUGIN / "lib")
        if done.returncode is None:
            raise RuntimeError(f"{code}: no end within the run's limit")
        if done.returncode:
            raise RuntimeError(f"{code}: {done.stderr.strip()}")
        return json.loads(done.stdout.splitlines()[-1])

    def monitor(self, pane, polls, log, script=MONITOR, **variables):
        """print-team-gaps.py, or a copy of it at SCRIPT, started as PANE's for POLLS polls a tenth of a second apart, its output in the file LOG."""
        return Monitor(self, [sys.executable, script, "--polls", polls], pane, log, variables)

    def route(self, event, pane="w1:p1", claude=None, cwd=None, **variables):
        """route-event.py's decoded answer to the hook EVENT, from the session in PANE; {} when it printed nothing."""
        out = self.run([ROUTER], pane, claude, cwd=cwd or event.get("cwd"), input=json.dumps(event), timeout=60, **variables).stdout
        return json.loads(out) if out.strip() else {}

    def start(self, argv, log, pane=None, claude=None, cwd=None, **variables):
        """ARGV started as `command` runs it, a `Group` writing its output to the file LOG, for a script that runs until killed."""
        environment = {**self.environment, **({"HERDR_PANE_ID": pane} if pane else {}), **{key: str(value) for key, value in variables.items()}}
        return Group(self.command(argv, pane, claude), cwd=cwd or self.repository, env=environment, stdout=open(log, "w"), stderr=subprocess.STDOUT)


def keep_session(sandbox, name, session_id, folder, said="go on", *replies):
    """The session SESSION_ID of FOLDER as Claude Code and teamwork leave it on disk under NAME: told SAID, then answering at each (model, effort) of REPLIES; its transcript."""
    rows = [{"type": "user", "cwd": str(folder), "message": {"role": "user", "content": said}}, *({"type": "assistant", "effort": effort, "message": {"model": model, "content": []}} for model, effort in replies)]
    for place, file, records in (("teamwork/session-names", f"{session_id}.json", [{"name": name}]), (f"projects/{name}", f"{session_id}.jsonl", rows)):
        (sandbox.config / place).mkdir(parents=True, exist_ok=True)
        path = write_text(sandbox.config / place, file, "".join(json.dumps(record) + "\n" for record in records))
    return path


def kick_off(name, manager, task):
    return f"Run the teamwork:kick-off skill with these arguments: worker {name} manager {manager} git+file:///x/{task}"


class ClaudeProcess:
    """A process in SANDBOX that reads as `claude` with WORDS, which Claude Code's own record names as the session SESSION_ID; ended on exit, or with this process, and never by a time, since a case may take minutes on a loaded machine."""

    def __init__(self, sandbox, session_id, *words, folder=None):
        self.process = subprocess.Popen(["bash", "-c", 'exec -a claude /bin/sh -c "read held; :" sh "$@"', "bash", *words], stdin=subprocess.PIPE, start_new_session=True)
        (records := sandbox.config / "sessions").mkdir(parents=True, exist_ok=True)
        write_text(records, f"{self.process.pid}.json", json.dumps({"pid": self.process.pid, "cwd": str(folder or sandbox.repository), **({"sessionId": session_id} if session_id else {})}))

    def __enter__(self):
        while self.process.poll() is None and not subprocess.run(["ps", "-o", "command=", "-p", str(self.process.pid)], capture_output=True, text=True).stdout.startswith("claude "):
            time.sleep(0.05)  # until the shell's exec
        return self

    def __exit__(self, *_):
        if self.process.poll() is None:
            os.killpg(self.process.pid, 15)
            self.process.wait()


class Monitor:
    """A print-team-gaps.py run, counted by the `herdr agent list` calls of its own log, since each poll opens with one."""

    def __init__(self, sandbox, argv, pane, log, variables):
        self.log, self.calls = log, log.with_name(log.name + ".herdr")
        self.process = sandbox.start(argv, log, pane=pane,
                                     **{"TEAMWORK_MONITOR_POLL": "0.1", **variables, "TEAMWORK_FAKE_HERDR_LOG": self.calls})

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.process.kill()
        self.process.wait()

    def text(self):
        return self.log.read_text()

    def lists(self):
        return self.calls.read_text().count('["agent", "list"]') if self.calls.exists() else 0

    def until(self, done, within=120):
        """Whether DONE came true before the monitor ended or had WITHIN seconds of its own time, so a line that never comes fails a case instead of holding it."""
        until(lambda: done() or self.process.poll() is not None, within, self.process.pid)
        return done()

    def polls(self, count):
        """Whether a manager's monitor went through COUNT whole polls after now; its poll lists the sessions once, and once more before a line."""
        began = self.lists()
        return self.until(lambda: self.lists() >= began + 2 * count + 2)

    def end(self, timeout=60):
        """The monitor's exit code once it ends, None when it has TIMEOUT seconds of its own time and goes on."""
        try:
            return ended(self.process, timeout)
        except own_time.Spent:
            return None


def run_every(script, flag, names):
    """Run SCRIPT once per name of NAMES as `SCRIPT FLAG <name>`, all at once, since the longest case alone then sets the wall time, or as many as CASES says; print each failing run's last lines and `FAIL <name>`,
    then the verdict; 0 when all pass, else 1. A SCRIPT that such a run started ends here, since it would start itself without end."""
    names, own = list(names), str(pathlib.Path(script).resolve())
    above, _, case = os.environ.get("TEAMWORK_CASE", "").partition("\n")
    if above == own:
        sys.exit(f"{own}: it was started for `{case}` alone, yet asks for its cases again, so it lost its arguments, as by a change of `sys.argv`")
    failed = []
    for name, done in zip(names, concurrent.futures.ThreadPoolExecutor(int(os.environ.get(CASES) or max(len(names), 1))).map(
            lambda name: subprocess.run([sys.executable, str(script), flag, name], capture_output=True, text=True, env={**os.environ, "TEAMWORK_CASE": f"{own}\n{flag} {name}"}), names)):
        if done.returncode:
            failed.append(name)
            said = (done.stdout + done.stderr).strip().splitlines()[-20:]
            if said and not any(line.startswith("fail ") for line in said):
                said.append(f"fail {name}: {said[-1]}")  # a crash, whose traceback the repository's check drops
            print("\n".join(said + [f"FAIL {name}"]))
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


def no_words(doc):
    """Ends a runner called with any word, since it takes none."""
    if {"-h", "--help"} & set(sys.argv[1:]):
        sys.exit(print(doc))
    if sys.argv[1:]:
        refuse_call(doc, misfit(sys.argv[1:]))


def one_case(doc, names):
    """The name after `--case`; with no word every one of NAMES, and with several `--case <name>` each of those, runs by `run_every`, whose verdict ends this process."""
    args = sys.argv[1:]
    if not args:
        sys.exit(run_every(sys.argv[0], "--case", names))
    if args[2:] and not len(args) % 2 and set(args[::2]) == {"--case"} and set(args[1::2]) <= set(names):
        sys.exit(run_every(sys.argv[0], "--case", dict.fromkeys(args[1::2])))
    if args[0] != "--case":
        no_words(doc)
    if len(args) < 2 or args[1] not in names:
        refuse_call(doc, "--case: wants a name of " + ", ".join(names))
    if args[2:]:
        refuse_call(doc, misfit(args[2:]))
    return args[1]


def run_case(doc, table, prefix, build, words=""):
    """The exit code of the case of TABLE this call names, given what BUILD makes of a scratch folder and the `Cases`; what BUILD made is ended by its `end`, if it has one."""
    name, cases = one_case(doc, table), Cases(words)
    with scratch(prefix) as work:
        try:
            made = build(work)
            try:
                table[name](made, cases)
            finally:
                getattr(made, "end", lambda: None)()
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            cases.step(name, False, str(e)[-400:])
    return cases.finish()


def run_together(doc, table, prefix, build, words):
    """`run_case` for cases that share this process, a few at once: each takes what BUILD makes of a folder named after it, and returns (passed, what it saw)."""
    chosen, cases = [one_case(doc, table)] if sys.argv[1:] else list(table), Cases(words)
    with scratch(prefix) as work:
        def run(name):
            try:
                return table[name](build(work / name))
            except Exception as e:  # one case that cannot be set up leaves the others to run
                return False, repr(e)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for name, (passed, saw) in zip(chosen, pool.map(run, chosen)):
                cases.step(name, passed, saw)
    return cases.finish()


def refuse_call(doc, reason):
    """`refuse` for a call a script reads itself, REASON naming the wrong argument."""
    usage = re.search(r"^usage:.*?(?=\n\s*\n|\Z)", doc, re.S | re.M)
    unknown = re.search(r"unknown option (\S+)$", reason)
    if unknown and unknown[1] in re.findall(r"--[a-z][\w-]*", usage[0]):  # a flag the usage names is never unknown
        reason = f"{reason[:unknown.start()]}{unknown[1]}: out of place, given twice or without its value"
    print(f"{pathlib.Path(sys.argv[0]).name}: {reason}\n{doc}", file=sys.stderr)
    sys.exit(2)


def misfit(words, *names, known=()):
    """Why WORDS, refused where one word for each of NAMES fits beside the flags KNOWN, do not: their first other flag, else the first of NAMES with no word, else the first word past them."""
    option = next((word for word in words if word.startswith("-") and word not in known), None)
    if option is not None:
        return f"unknown option {option}"
    if len(words) < len(names):
        return f"missing <{names[len(words)]}>"
    return f"unexpected argument {words[len(names)]}"
