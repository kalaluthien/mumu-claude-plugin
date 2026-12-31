#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that `stuck` lines name each hung command of a worker's session, and no idle server, hook, pipeline stage or shell whose child is busy.

usage: replay-server-runs.py [--only <case>,...]

Prints `ok` or `fail` per case, then `PASS` or `FAIL`.
- hung-commands-named: each hung command under a tool call's shell, or left running by one, gets a `stuck` line
- servers-unnamed: no server and no hook does
- nothing-else-named: nor does anything else
- stuck-pipeline-stage: nor a stage or shell whose pipeline or child is busy
- reused-pid-unnamed: nor a new process under the pid and CPU reading of one that ended, seen gone between them or not, until it is hung for the limit itself
- deep-tree-named: beside a chain of 2,000 processes, each the parent of the next, the chain and a hung command each get a `stuck` line"""
import os
import pathlib
import re
import shlex
import shutil
import signal
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "lib"))
import replay_probe  # noqa: E402
import shell  # noqa: E402

CALL = "CLAUDE_CODE_EXECPATH=x CLAUDE_PID"
# in a process group of its own, as Claude Code starts each tool call's shell, so a busy process of one keeps no other from stuck
OWN_GROUP = shlex.join([sys.executable, "-c", "import os, sys; os.setpgid(0, 0); os.execv(sys.argv[1], sys.argv[1:])"])
POLLS = 2000
USE_BOARD = ROOT / "skills" / "kick-off" / "scripts" / "use-board.py"


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    parser = shell.parser(__doc__)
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
        starter = replay_probe.write_text(work, "starter.py", "import subprocess, sys\nsubprocess.run([sys.executable, sys.argv[1]])\n")
        splitter = replay_probe.write_text(work, "splitter.py", "import os, subprocess, sys\n"
                                           f"subprocess.run([sys.executable, {str(idle)!r}], env=os.environ | {{'CLAUDE_PID': '1', 'CLAUDE_CODE_EXECPATH': 'x'}})\n")
        pids, relayed, inner, spun = work / "pids", work / "relayed", work / "inner", work / "spun"  # `inner`: the inner shell's pid, the root, since the outer one shows no session
        wrapper = replay_probe.write_text(work, "wrapper.py", "import os, subprocess, sys\n"
                                          f"server = subprocess.Popen([sys.executable, {str(idle)!r}], env=os.environ | {{'CLAUDE_CODE_SESSION_ID': {session_id!r}}})\n"
                                          f"open({str(relayed)!r}, 'w').write(f'{{server.pid}}\\n')\nserver.wait()\n")
        # a subshell shows no environment, so each stage is a run of its own whose parent shell holds no session
        spin = f"({python}; true) | ({shlex.join([sys.executable, '-c', 'while 1: pass'])}; true)"
        started = {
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
            # by reference, since the id spelled in the stand-in's own command line would read as its environment
            "execed": f"env -i CLAUDE_CODE_SESSION_ID=$CLAUDE_CODE_SESSION_ID {CALL}=$$ {shlex.join([sys.executable, str(waiting)])}",
            "deep": f"{CALL}=$$ /bin/zsh -c {shlex.quote('/bin/bash -c ' + shlex.quote(f'echo $$ > {inner}; {python}; true') + '; true')}",
            "mention": f"{CALL}=$$ /bin/zsh -c {shlex.quote(python + '; : ' + chr(39) + str(beat) + chr(39))}",
            "beat": f"{CALL}=$$ {shlex.join([sys.executable, str(beat)])}",
            "monitor": f"{CALL}=$$ /bin/zsh -c {shlex.quote(shlex.quote(sys.executable) + f' {chr(34)}{work}{chr(34)}/monitors/print-team-gaps.py; true')}",  # as Claude Code starts one
            "beside": f"{CALL}=$$ /bin/zsh -c {shlex.quote(shlex.join([sys.executable, str(beat)]) + f' & {python}; true')}",  # work beside a heartbeat is work
            "starter": f"{CALL}=$$ {shlex.join([sys.executable, str(starter), str(beat)])}",  # so is a program that starts one
            "pipe": f"{CALL}=$$ {OWN_GROUP} /bin/zsh -c {shlex.quote('sh -c ' + shlex.quote(spin) + '; true')}",
            "spawner": f"{CALL}=$$ {OWN_GROUP} /bin/zsh -c {shlex.quote(OWN_GROUP + ' ' + shlex.join([sys.executable, '-c', 'while 1: pass']) + f' & echo $! > {spun}; {python}; true')}",
        }
        script = "".join(f"{command} & echo {name} $! >> {pids}; " for name, command in started.items()) + "wait"
        stand_in = work / "claude"
        stand_in.symlink_to("/bin/sh")
        session = replay_probe.Group([str(stand_in), "-c", script], env={**sandbox.environment, "CLAUDE_CODE_SESSION_ID": session_id})
        left = replay_probe.sh("/bin/sh", "-c", f"{OWN_GROUP} {python} >/dev/null 2>&1 & echo $!", cwd=work, environment={**sandbox.environment, "CLAUDE_CODE_SESSION_ID": session_id})
        detached = left.stdout.strip()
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
                hung = {pid[name] for name in ("called", "mention", "beside", "starter", "execed", "inner", "detached", "helped")}
                named = live.until(lambda: hung <= set(re.findall(r"stuck r-worker: pid (\d+) ", live.text())))
                live.polls(3)
                text = live.text()
                listing = replay_probe.sh("ps", "-A", "-o", "pid=,ppid=", cwd=work, environment=sandbox.environment).stdout.split()
                parents = dict(zip(listing[::2], listing[1::2]))
                pipeline = {pid["pipe"], pid["spawner"]}
                for _ in range(4):
                    pipeline |= {child for child, parent in parents.items() if parent in pipeline}
        finally:
            session.kill()
            session.wait()
            for name, own in (dict(line.split() for line in pids.read_text().splitlines()) if pids.exists() else {}).items():
                if name in ("pipe", "spawner"):  # the session's kill leaves these groups running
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
    if cases.wanted("reused-pid-unnamed"):
        with replay_probe.scratch("reused-pid-") as work:
            cases.step("reused-pid-unnamed", *reused_pid(work))
    if cases.wanted("deep-tree-named"):
        with replay_probe.scratch("deep-tree-") as work:
            cases.step("deep-tree-named", *deep_tree(work))
    return cases.finish()


def with_rows(work, session_id):
    """(a sandbox whose `ps` adds the rows of a file, that file), its worker's session being SESSION_ID, since no script can choose a pid."""
    row = work / "row"
    sandbox = replay_probe.Sandbox(work, [replay_probe.agent("x-manager", 1, "working"), replay_probe.agent("r-worker", 2, "working", agent_session={"value": session_id})])
    replay_probe.write_text(sandbox.bin, "ps", f"#!/bin/sh\n{shutil.which('ps')} \"$@\" || exit\ncase \"$*\" in *etime=*) cat '{row}' 2>/dev/null;; esac\ntrue\n").chmod(0o755)
    return sandbox, row


def deep_tree(work):
    """(whether the first process of a chain and a command beside it were both named, what was seen)."""
    sandbox, row = with_rows(work, "deep-tree")
    first, beside = 9000001, 9999999
    rows = [(first + at, first + at - 1 if at else 1, "chain.py") for at in range(2000)] + [(beside, 1, "hung.py")]
    row.write_text("".join(f"{pid} {parent} {pid} 10:00 0:00.10 python3 {script} CLAUDE_CODE_SESSION_ID=deep-tree\n" for pid, parent, script in rows))
    with sandbox.monitor("w1:p1", POLLS, work / "heartbeat.log", TEAMWORK_STUCK_SECONDS="2") as live:
        named = live.until(lambda: all(f"stuck r-worker: pid {pid} (`python3 {script}`)" in live.text() for pid, script in ((first, "chain.py"), (beside, "hung.py"))), within=60)
        return named, live.text()


def reused_pid(work):
    """(whether no young process was named under a pid whose hung process ended, and one was once it hung itself, what was seen)."""
    sandbox, row = with_rows(work, "reused-pid")
    pid = 9999999

    def runs(script, age):
        replay_probe.write_text(work, "next", f"{pid} 1 {pid} {age} 0:00.10 python3 {script} CLAUDE_CODE_SESSION_ID=reused-pid\n").rename(row)

    with sandbox.monitor("w1:p1", POLLS, work / "heartbeat.log", TEAMWORK_STUCK_SECONDS="2") as live:
        named = lambda script: f"stuck r-worker: pid {pid} (`python3 {script}`)" in live.text()
        runs("ended.py", "10:00")
        first = live.until(lambda: named("ended.py"))
        runs("taken.py", "00:00")  # between two polls
        live.polls(3)
        row.unlink()
        live.polls(2)
        runs("freed.py", "00:00")  # after a poll that saw the pid free
        live.polls(3)
        early = named("taken.py") or named("freed.py")
        runs("freed.py", "10:00")
        hung = live.until(lambda: named("freed.py"))
        return first and not early and hung, f"the ended one named {first}, a young one {early}, a hung one {hung}: {live.text()}"


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
