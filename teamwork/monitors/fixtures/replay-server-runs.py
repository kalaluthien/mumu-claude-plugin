#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the heartbeat `print-team-gaps.py` on a worker whose session runs, as real processes under a stand-in `claude`, idle servers (one started directly, one
through `sh -c`, one behind a wrapper without the session id, one carrying the CLAUDE_PID of a `claude` further up, one a longer pid of the same digits, one a longer variable name), one holding its `claude`'s CLAUDE_PID beside variables whose names only contain CLAUDE_CODE_EXECPATH, a hung hook, which gets the `claude`'s
CLAUDE_PID and no CLAUDE_CODE_EXECPATH, a server tree holding the two on different processes, a tool call's shell holding a hung
command, a hung command its tool call's shell `exec`ed, which waits on a `sleep` that `ps -E` shows no environment for and holds CLAUDE_PID last in its environment, a hung
command two system shells under its tool call's shell, a hung process named as the heartbeat, a tool call's shell holding a hung command that only mentions the heartbeat's file before a quote, a hung command detached from every `claude` and one under a detached process whose name only holds `claude`: with
TEAMWORK_STUCK_SECONDS low, `stuck` lines name the tool call's shell, the one mentioning the heartbeat, the `exec`ed command, the one under two shells and the two detached ones, and nothing else;
nor do they name any process of a tool call's pipeline whose one stage sleeps while the other spins, or of a tool call's shell that sleeps while a child it
started in a process group of its own spins (`stuck-pipeline-stage`). Prints `ok <case>` or
`fail <case>: <what it saw>` per case, then `PASS server runs` or `FAIL server runs`, or `PASS` or `FAIL` alone with `--only`; exit 1 on any failure.

usage: replay-server-runs.py [--only <case>,...]"""
import os
import pathlib
import re
import shlex
import signal
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

CALL = "CLAUDE_CODE_EXECPATH=x CLAUDE_PID"  # what Claude Code sets for a tool call, before the pid's `=`
# runs the command after it in a process group of its own, as Claude Code starts each tool call's shell, so a busy process of one keeps no other from stuck
OWN_GROUP = shlex.join([sys.executable, "-c", "import os, sys; os.setpgid(0, 0); os.execv(sys.argv[1], sys.argv[1:])"])
POLLS = 600  # far more than the cases take, so the monitor still polls when they end
USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    parser = usage_parser.parser(__doc__)
    parser.add_argument("--only", default="")
    only = [name for name in parser.parse_args(args).only.split(",") if name]
    cases = replay_probe.Cases("" if only else "server runs", only=only)
    with replay_probe.scratch("server-runs-") as work:
        session_id = "server-runs-" + work.name
        agents = [replay_probe.agent("x-manager", 1, "working"), replay_probe.agent("r-worker", 2, "working", agent_session={"value": session_id})]
        sandbox = replay_probe.Sandbox(work, agents)
        sandbox.environment.pop("CLAUDE_CODE_EXECPATH", None)  # a run inside a tool call would hand it to every stand-in
        idle = replay_probe.write_text(work, "idle.py", "import time\ntime.sleep(600)\n")
        python = shlex.join([sys.executable, str(idle)])
        (work / "monitors").mkdir()
        beat = replay_probe.write_text(work / "monitors", "print-team-gaps.py", idle.read_text())
        waiting = replay_probe.write_text(work, "waiting.py", "import subprocess\nsubprocess.run(['/bin/sleep', '600'])\n")
        splitter = replay_probe.write_text(work, "splitter.py", "import os, subprocess, sys\n"
                                           f"subprocess.run([sys.executable, {str(idle)!r}], env=os.environ | {{'CLAUDE_PID': '1', 'CLAUDE_CODE_EXECPATH': 'x'}})\n")
        pids, relayed, inner, spun = work / "pids", work / "relayed", work / "inner", work / "spun"  # `inner`: the inner shell's pid, the root, since the outer one shows no session
        wrapper = replay_probe.write_text(work, "wrapper.py", "import os, subprocess, sys\n"
                                          f"server = subprocess.Popen([sys.executable, {str(idle)!r}], env=os.environ | {{'CLAUDE_CODE_SESSION_ID': {session_id!r}}})\n"
                                          f"open({str(relayed)!r}, 'w').write(f'{{server.pid}}\\n')\nserver.wait()\n")
        # each stage in a subshell of its own, which shows no environment, so each is a run of its own whose parent shell holds no session
        spin = f"({python}; true) | ({shlex.join([sys.executable, '-c', 'while 1: pass'])}; true)"
        started = {  # by name, what the stand-in `claude` starts; Claude Code sets CLAUDE_PID, its own pid, for a tool call alone
            "direct": python,
            "wrapped": f"sh -c {shlex.quote(python + '; true')}",
            "nested": f"{CALL}=1 {python}",
            "longer": f"{CALL}=$$\"0\" {python}",
            "prefixed": f"CLAUDE_CODE_EXECPATH=x OUTER_CLAUDE_PID=$$ {python}",
            "hook": f"CLAUDE_PID=$$ {python}",
            "renamed": f"OUTER_CLAUDE_CODE_EXECPATH=x CLAUDE_CODE_EXECPATH_OLD=x CLAUDE_PID=$$ {python}",
            "split": f"CLAUDE_PID=$$ {shlex.join([sys.executable, str(splitter)])}",
            "wrapper": f"env -u CLAUDE_CODE_SESSION_ID {shlex.join([sys.executable, str(wrapper)])}",
            "called": f"{CALL}=$$ /bin/zsh -c {shlex.quote(python + '; true')}",
            # the id by reference, since the id spelled in the stand-in's own command line would read as its environment
            "execed": f"env -i CLAUDE_CODE_SESSION_ID=$CLAUDE_CODE_SESSION_ID {CALL}=$$ {shlex.join([sys.executable, str(waiting)])}",
            "deep": f"{CALL}=$$ /bin/zsh -c {shlex.quote('/bin/bash -c ' + shlex.quote(f'echo $$ > {inner}; {python}; true') + '; true')}",
            "mention": f"{CALL}=$$ /bin/zsh -c {shlex.quote(python + '; : ' + chr(39) + str(beat) + chr(39))}",
            "beat": f"{CALL}=$$ {shlex.join([sys.executable, str(beat)])}",
            # a pipeline whose sleeping stage idles while its group spins, as a shell stage beside a busy check run does
            "pipe": f"{CALL}=$$ {OWN_GROUP} /bin/zsh -c {shlex.quote('sh -c ' + shlex.quote(spin) + '; true')}",
            # a shell that idles while a child in a group of its own spins, which only the shell's tree, not its group, shows busy
            "spawner": f"{CALL}=$$ {OWN_GROUP} /bin/zsh -c {shlex.quote(OWN_GROUP + ' ' + shlex.join([sys.executable, '-c', 'while 1: pass']) + f' & echo $! > {spun}; {python}; true')}",
        }
        script = "".join(f"{command} & echo {name} $! >> {pids}; " for name, command in started.items()) + "wait"
        stand_in = work / "claude"
        stand_in.symlink_to("/bin/sh")
        session = replay_probe.Group([str(stand_in), "-c", script], env={**sandbox.environment, "CLAUDE_CODE_SESSION_ID": session_id})
        # a command a shell left running as it ended, so no `claude` stands above it
        left = replay_probe.sh("/bin/sh", "-c", f"{OWN_GROUP} {python} >/dev/null 2>&1 & echo $!", cwd=work, environment={**sandbox.environment, "CLAUDE_CODE_SESSION_ID": session_id})
        detached = left.stdout.strip()
        # the same under a shell whose name only holds `claude`, which is no `claude`
        helper, helped = work / "claude-helper", work / "helped"
        helper.symlink_to("/bin/sh")
        inside = shlex.quote(f"{python} & echo $! > {helped}; wait")
        kept = replay_probe.sh("/bin/sh", "-c", f"{OWN_GROUP} {shlex.quote(str(helper))} -c {inside} >/dev/null 2>&1 & echo $!", cwd=work,
                               environment={**sandbox.environment, "CLAUDE_CODE_SESSION_ID": session_id})
        try:
            while not (pids.exists() and len(pids.read_text().splitlines()) == len(started) and all(path.exists() and path.read_text().endswith("\n") for path in (relayed, inner, helped, spun))):
                time.sleep(0.05)
            pid = dict(line.split() for line in pids.read_text().splitlines()) | {"relayed": relayed.read_text().strip(), "inner": inner.read_text().strip(), "detached": detached, "helped": helped.read_text().strip()}
            with sandbox.monitor("w1:p1", POLLS, work / "heartbeat.log", TEAMWORK_STUCK_SECONDS="2") as live:
                hung = {pid[name] for name in ("called", "mention", "execed", "inner", "detached", "helped")}
                named = live.until(lambda: hung <= set(re.findall(r"stuck r-worker: pid (\d+) ", live.text())))
                live.polls(3)
                text = live.text()
                listing = replay_probe.sh("ps", "-A", "-o", "pid=,ppid=", cwd=work, environment=sandbox.environment).stdout.split()
                parents = dict(zip(listing[::2], listing[1::2]))
                pipeline = {pid["pipe"], pid["spawner"]}
                for _ in range(4):  # the shells and the stages under them
                    pipeline |= {child for child, parent in parents.items() if parent in pipeline}
        finally:
            session.kill()
            session.wait()
            for name, own in (dict(line.split() for line in pids.read_text().splitlines()) if pids.exists() else {}).items():
                if name in ("pipe", "spawner"):  # each in a group of its own, which the session's kill leaves running
                    os.killpg(int(own), signal.SIGKILL)
            if spun.exists() and spun.read_text().strip():
                os.kill(int(spun.read_text()), signal.SIGKILL)
            for left_over in (detached, kept.stdout.strip(), helped.read_text().strip()):
                os.kill(int(left_over), signal.SIGKILL)
        found = set(re.findall(r"stuck r-worker: pid (\d+) ", text))
        seen = f"started {pid} lines {text}"
        servers = {pid[name] for name in ("direct", "wrapped", "nested", "longer", "prefixed", "hook", "renamed", "split", "wrapper", "relayed")}
        for name, ok in (("hung-commands-named", named), ("servers-unnamed", not found & servers), ("nothing-else-named", found == hung),
                         ("stuck-pipeline-stage", not found & pipeline)):
            if cases.wanted(name):
                cases.step(name, ok, seen)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
