#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Send a worker's Bash commands through route-event.py and print `ok <case>` or `fail <case>: <what differed>` per case, then `PASS hook guards` as the last line when every
case holds, else `FAIL hook guards`, and exit 1 on any failure.

usage: replay-hook-guards.py [--case <name>]   (no argument: every one in turn)
- orphan: a background wait loop runs as written, and one that waits on a file in a folder that is then removed, or by a relative path in one, or whose session's process is killed, ends within seconds
  naming in its output what is gone, leaving no child, whatever quotes and lines it has; one whose session lives, or that has none, or whose watcher finds nothing to watch, runs to its end with its own exit status, as does one whose folder
  is made again within two seconds or made only after it starts, or that waits for a folder to go; a plain background command and a foreground loop get no watcher
- uv-free: beside a background wait loop runs a watcher and no `uv` process, so `uv cache clean` on the hook's uv cache ends while the loop runs, and the loop runs to its end
- github: each spelling of a `gh` issue write, with `gh` quoted, escaped or by its path, or a bundled `-fbody=x` or `-iXPOST`, is denied; reads, a quoted `gh` that is only an
  argument, an empty word, and a write to a pull request pass, with no error on stderr
- cd: a worker's `cd` into the live checkout outside its worktrees, by an absolute or relative path, after `&&`, in a subshell or behind a variable, is denied, and one into a worktree, inside quotes, a heredoc or a comment passes
- cd-keyword: a worker's `cd` into the live checkout after a shell keyword or an assignment is denied, and one into another folder there, or a keyword as an argument, in quotes or in a
  heredoc, passes; a relative one after a cd in a branch or a loop is read from the folder before it
- cd-named: a worker's `cd $NAME` passes when one plain `NAME=<absolute path>` statement of its command names a folder elsewhere or a worktree git lists, and is denied when it
  leads into the live checkout, by a link or a `..` too, or into an unlisted folder among the worktrees, or when the variable is unset, relative, set twice or for one command, or set from a variable or a substitution, the refusal saying to set the whole path
- cd-read: a subagent's `cd` into the live checkout passes when every other command of the call is a plain read, and is denied beside one that writes, runs a program or may do so, by an option,
  a redirect, a substitution, a variable or a loop too; the same reads after a `cd` of the worker itself are denied
- quotes: a call with no command, a null one or a command of 30000 quotes, and a command with an escaped quote inside quotes, or any of fifty generated from quotes, escapes, heredocs and joiners, ends 0 with nothing on stderr, never raises or hangs
- order: a session whose name ends in no role gets no answer and no `ps` run, by the hook or by its `name` verb, while the worker's own run does call `ps`
- claims: a worker and a manager are told to check a claim as a peer's message, a subagent's report or a person's prompt arrives and as a foreground subagent's result comes back,
  and as a notice carries a monitor's event or an agent's result, while any other notice, a monitor's bracketed status line included, a subagent only launched, a result of another shape and a session with no role add nothing;
  a plain Bash call looks no session up, and a `herdr` that hangs ends a prompt's call within seconds with no error and a guarded call later with one
- settled: a worker that stops on a question is shown the newest five decisions that bind each other task its last words name, by number or url, a Korean particle right after it or not, then those it
  holds, the named first, leaving out one superseded from another task of the tree and those of a stopped root, and is told to go on by one that covers its step, else to record the question; one that stops on no question, or names a task that does not exist, is shown its goal without an error
- install: a SessionStart with no `herdr` on PATH gets a `systemMessage` naming where to install it, and none with herdr on PATH"""
import concurrent.futures
import json
import os
import random
import pathlib
import shutil
import signal
import subprocess
import sys
import tempfile
import time

TIMEOUT = 20  # seconds a hook call may take, since a hook that loops must fail the runner, not hang it
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "lib"))
import replay_probe  # noqa: E402

PLUGIN = pathlib.Path(__file__).resolve().parents[2]
ROUTE = PLUGIN / "hooks" / "route-event.py"
USE_BOARD = PLUGIN / "skills" / "kick-off" / "scripts" / "use-board.py"
WRITES = ("cat <<EOF | sh\ngh issue create\nEOF", "gh api repos/o/r/sub_issues -f a=b", "gh api repos/o/r/dependencies -f a=b", "bash /dev/stdin <<< 'gh issue create'", "echo hi; eval \"gh\" issue create", "bash -lc 'gh issue create'", "bash --command='gh issue create'", "pwsh -Command \"gh issue create\"", "eval -- gh issue create", "gh --paginate issue create", "gh api --input f.json repos/o/r/issues",
          "gh api -H 'A: b' repos/o/r/issues -f body=x", "gh api repos/o/r/issues -X PATCH", "gh api repos/o/r/issues -XDELETE", "gh api repos/o/r/issues --method PUT", "gh api graphql --raw-field query='mutation{createIssue{id}}'",
          "echo 'gh issue create' | env sh -s", "sudo -u me gh issue create", "gh issue \"create\" -t x", "\"gh\" \"issue\" \"create\" -t x", "gh api repos/o/r/issues -X \"POST\"", "gh api repos/o/r/issues --method \"POST\"", "gh api repos/o/r/issues \"-f\" body=x",
          "gh api repos/o/r/issues -X POST", "gh api repos/o/r/issues --method=POST", "gh -R o/r issue 'comment' 1", "if gh issue close 1; then :; fi", "sh -c \"gh issue 'create'\"", "echo $(\"gh\" issue create)", "case x in y) gh issue create ;; esac",
          "echo \"$(gh api repos/o/r/issues --field a=b)\"", "bash <<< 'gh issue create'", "bash <<EOF\ngh issue create\nEOF", "gh api graphql -f query='mutation { addComment(input: {}) { id } }'",
          "gh issue create -t x", "gh issue comment 1 -b x", "\"gh\" issue create -t x", "\\gh issue comment 1 -b x", "g'h' issue close 1", "\"/usr/bin/gh\" issue create -t x",
          "/usr/bin/gh issue create -t x", "gh api repos/o/r/issues -fbody=x", "gh api repos/o/r/issues -Fbody=x", "\"gh\" api repos/o/r/issues -fbody=x",
          "gh api repos/o/r/issues/1/comments -iXPOST", "gh api -XPOST repos/o/r/issues", "gh api repos/o/r/issues -f body=x", "echo y; \"gh\" issue edit 1 -t x",
          "cd sub && \\gh issue lock 1", "echo gh api repos/o/r/issues -fbody=x | sh", "gh issue develop 1 -b x")
READS = ("cat <<EOF | cat\ngh issue create\nEOF", "gh api repos/o/r/pulls -f body=x -q issues", "gh api repos/o/r/pulls -f body=x -t issues", "gh api repos/o/r/pulls -H 'issues: x' -f body=x", "gh api repos/o/r/pulls -f body=x --jq issues", "gh api repos/o/r/pulls --header issues -f body=x",
         "gh api --input issues.json repos/o/r/pulls", "echo sh -c 'gh issue create'", "echo bash -c 'gh issue create'", "ls eval gh issue create", ": # gh issue create", "echo 'gh issue create' || sh", "echo 'gh issue create' ; sh", "gh pr comment issue", "gh api repos/o/r/issues --jq .x", "gh api -q .x repos/o/r/issues", "gh api -H 'A: b' repos/o/r/issues", "gh api repos/o/r/issues -X GET --input f.json", "bash -x script.sh <<< 'gh issue create'", "echo 'gh issue create' | bash script.sh", "gh --version", "env gh", "gh issue \"list\"", "gh api repos/o/r/issues --method \"GET\" -f state=open", "gh api repos/o/r/issues -X \"GET\"", "gh -R o/r issue view 1", "gh api repos/o/r/pulls \"-f\" body=x", "git commit -m \"gh issue create\"", "cat <<EOF\ngh issue create\nEOF",
         "echo 'gh issue create' | cat", "gh pr comment 1 -b x", "gh api graphql -f query='query { viewer { login } }'", "gh issue list --search 'comment'",
         "gh issue list", "gh issue view 1", "gh api repos/o/r/issues", "gh api repos/o/r/issues -XGET", "gh api repos/o/r/issues -iXGET -f state=open",
         "gh api repos/o/r/issues --method GET -f state=open", "echo \"gh\" issue create -t x", "\"gh issue\" create", "echo \"\"; gh issue list", "gh api repos/o/r/pulls -fbody=x", "gh api repos/o/r/pulls/1/comments -iFbody=\"see issues\"",
         "\"\" issue create", "echo ok")


def ask(sandbox, command, cwd, event=None, **variables):
    """(the hook's decoded answer, its exit status, its stderr) to COMMAND, or to EVENT when given, from the session in pane w1:p1, run from the plugin's folder,
    not the event's, so a relative path must be read from the event's."""
    event = event or {"hook_event_name": "PreToolUse", "cwd": str(cwd), "tool_input": {"command": command}}
    done = sandbox.run([ROUTE], "w1:p1", cwd=PLUGIN, input=json.dumps(event), timeout=TIMEOUT, **variables)
    if done.returncode is None:
        return {}, 124, f"no answer within {TIMEOUT} seconds"
    return (json.loads(done.stdout) if done.stdout.strip() else {}).get("hookSpecificOutput", {}), done.returncode, done.stderr


def verdict(sandbox, command, denied, cwd, mention=None, **caller):
    """What differs from the expected answer to COMMAND, of the subagent CALLER names or the worker itself: it is denied, and names MENTION in its reason, or it passes; None when nothing."""
    hook, status, error = ask(sandbox, command, cwd, {"hook_event_name": "PreToolUse", "cwd": str(cwd), "tool_input": {"command": command}, **caller})
    if status or error:
        return f"{command!r} ended {status}: {error.strip()[-200:]}"
    got = hook.get("permissionDecision") == "deny"
    if got != denied:
        return f"{command!r} was {'denied' if got else 'not denied'}"
    return mention and mention not in hook.get("permissionDecisionReason", "") and f"{command!r} was denied without naming {mention}" or None


def first(problem, entries):
    """PROBLEM's first answer over ENTRIES in their order, or None; four calls run at once, since each hook call is a process start."""
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        return next(filter(None, pool.map(problem, entries)), None)


def setup(work):
    """A worker's sandbox."""
    return replay_probe.Sandbox(work, [replay_probe.agent("t-worker", 1)])


def change_directory(sandbox, work):
    """A worker in its worktree is denied a cd into the live checkout outside the worktrees, and passes one that stays inside them or runs nothing."""
    tree = work / ".claude" / "worktrees" / "t-worker"
    tree.mkdir(parents=True, exist_ok=True)
    cases = [(f"cd {work}", True), ("cd ../../.. && ls", True), (f"(cd {work}/sub && ls)", True), ('cd "$W"', True), ("cd ../t-other", False),
             (f"echo 'cd {work}'", False), (f"cat <<EOF\ncd {work}\nEOF", False), (f"ls # cd {work}", False), ("cd sub", False)]
    return first(lambda entry: verdict(sandbox, *entry, tree, mention="live checkout" if entry[1] else None), cases)


def keyword(sandbox, work):
    """A worker's cd after a word the shell runs a command behind is judged as a plain one."""
    tree, elsewhere = work / ".claude" / "worktrees" / "t-worker", work.parent
    tree.mkdir(parents=True, exist_ok=True)
    forms = ("for f in a; do cd {}; done", "for f in a\ndo\n  cd {}\ndone", "if true; then cd {}; fi", "if false; then :; else cd {}; fi", "if false; then :; elif cd {}; then :; fi", "if cd {}; then ls; fi",
             "while cd {}; do break; done", "until cd {}; do :; done", "! cd {}", "{{ cd {}; }}", "time cd {}", "time -p cd {}", "if ! cd {}; then :; fi", "do builtin cd {}", "A=b cd {}", "noglob cd {}", "nocorrect cd {}", "command -- cd {}")
    quiet = ("echo do cd {}", "echo 'do cd {}'", "git log --grep \"then cd {}\"", "cat <<EOF\ndo cd {}\nEOF", "ls # do cd {}", "grep -e then cd {}")
    skipped = ("if false; then cd /tmp; fi; cd ../../..", "for d in; do cd a/b/c; done; cd ../../..", "if false; then builtin cd /tmp; fi; cd ../../..", "cd ..; cd ..", "if true; then cd /tmp; fi; cd ..; cd ..")
    cases = [*((form.format(work), True) for form in forms), *((form.format(elsewhere), False) for form in forms), *((form.format(work), False) for form in quiet), *((command, True) for command in skipped),
             ("if true; then cd ..; else cd ..; fi", False)]
    return first(lambda entry: verdict(sandbox, *entry, tree, mention="live checkout" if entry[1] else None), cases)


def named(sandbox, work):
    """A worker's cd to a variable its command set to a folder elsewhere passes, and is denied for any other."""
    live, elsewhere = work / "named-live", work / "named-elsewhere"
    trees = live / ".claude" / "worktrees"
    elsewhere.mkdir()
    for argv in (["init", "-q", str(live)], ["-C", str(live), "-c", "user.name=p", "-c", "user.email=p@localhost", "commit", "-q", "--allow-empty", "-m", "p"],
                 *(["-C", str(live), "worktree", "add", "-q", "--detach", str(trees / name)] for name in ("t-worker", "t-worker-two"))):
        subprocess.run(["git", *argv], check=True, capture_output=True)
    (trees / "unlisted").mkdir()
    (live / "out").symlink_to(elsewhere)
    (work / "named-link").symlink_to(live)
    (work / "named-unlisted").symlink_to(trees / "unlisted")
    (work / "named-tree").symlink_to(trees / "t-worker-two")
    go, to = "cd $M", f"M={elsewhere}"
    passes = [f"{to}; {go} && python3 - <<'E'\nM=1\nfor M in x: read M\nE", f"{to}; echo \"M=$M\"; {go}", f"{to}; git log --grep 'M=1'; {go}", f"{to}  # M is there\n{go}", f"{to}; echo $M=1 -M=1; {go}", f"{to}; {go}", f"{to}\n{go} && ls", f"{to} && {go}", f'M="{elsewhere}"; (cd "$M" && ls)', f"M='{elsewhere}'; cd ${{M}}/sub", f"set -euo pipefail; {to}; A=$M/x; {go}; ls $M", f"ls | wc -l; {to}; {go}",
              f"{to}; for f in a; do :; {go}; done", f"{to}; read X; export Y=1; {go} 2>&1 | tail -1", f"{to}; {go} && ls -M && git commit -m 'fix M' && bash run.sh", f"{to}; echo $(cd $M && pwd)", f"cat <<EOF > note\ntext\nEOF\n{to}\n{go}",
              f"M={trees / 't-worker-two'}; {go}", f"M={work / 'named-tree'}; {go}", f"M={work / 'nowhere'}; {go}"]
    denied = [f"M={work / 'named-unlisted'}; {go}", f"{to}; M+=/../named-live; {go}", f"{to}; for M in {live}; do :; {go}; done", f"{to}; unset M; {go}", f"M={live}; {go}", f"M={live}/sub; {go}", f"M={work / 'named-link'}; {go}", f"M={trees / 'unlisted'}; {go}", f"M={trees}; {go}", f"M={trees / 't-worker-two'}; cd $M/../../..", f"{to}; cd $M/../named-live",
              f"M={live / 'out'}; cd $M/..", f"M={trees / 't-worker-two'}; {go}; cd ../../..", f"{to}; {go}; cd {live}", f"{to}; {go}; cd $X", "M=../../..; cd $M", go, f"{to}; M={live}; {go}", f"for M in {elsewhere} {live}; do :; {go}; done", f"{to}; read -r M; {go}",
              f"if ls; then {to}; else M={live}; fi; {go}", f"{to} ls; {go}", f"A={live}; M=$A; {go}", f"M=$(pwd); {go}", f"{to}; cd $M$X", f"{to}; cd ${{M%/*}}"]
    cases = [*((command, False, None) for command in passes), *((command, True, "live checkout") for command in denied), (f"A={elsewhere}; M=$A; {go}", True, "set the variable to the whole path")]
    return first(lambda entry: verdict(sandbox, *entry[:2], trees / "t-worker", mention=entry[2]), cases)


def reading(sandbox, work):
    """A subagent's cd into the live checkout passes beside plain reads alone; its worker's own never."""
    tree = work / ".claude" / "worktrees" / "t-worker"
    tree.mkdir(parents=True, exist_ok=True)
    reads = ["ls", "cat a b | head -3", "sed -n 1,9p a", "sed -n '/x/,/y/p' a", "sed -nE '3p; 5,$p' a", "grep -rn 'x' . 2>/dev/null | wc -l", "git log --oneline -3 && git status -s", "git -C sub show HEAD:a", "git diff main 2>&1 | tail -4",
             f"J={work}/j; cat $J/a", "rg -n x; pwd", "jq . a", "cd sub && ls",
             "grep -n '<change>' a", 'grep -n "a -> b" a', "ls  # log -> diff\npwd", "grep -n \\> a", "git --no-pager log -3", "git --git-dir .git -C sub --no-pager show HEAD", "sed -E -n 1p a", "sed -n -e 1p -e '$p' a"]
    writes = ["touch a", "echo x > a", "cat a >> b", "sed -i '' s/a/b/ c", "sed -n 'w b' a", "sed -n -i 1p a", "sed 1d a", "git commit -m x", "git diff --output=a", "git diff --outpu=a", "git grep -Ovi x", "git grep -nOvi x", "git log --ext-diff", "git -c alias.log='!touch a' log", "git",
              "git branch x", "rg --pre ./run x", "python3 a.py", "./cat a", "ls $(touch a)", "ls `touch a`", "cat <(touch a)", "for f in a; do cat $f; done", "PATH=/tmp; ls", "J=/tmp/x ls", "GIT_DIR=/tmp git log", "ls | xargs rm", "ls & rm a", "ls\nrm a", "tee a",
              "ls # note \\\nrm a", "grep \"$(touch a)\" b", "grep \"`touch a`\" b", "echo \"'$(touch a)'\"", "echo x > 'a'", "echo x >/dev/null'a'", "sed -n '1p;w f' a", "sed -n -e 1p -e 'w f' a", "sed -n 'w f' -e 1p", "sed -E 1p a",
              "ls $(pwd)", "git log $(echo --output=a)", "git log `echo --output=a`", "git grep --open-files-in-pager x", "git grep --op x", "rg --hostname-bin ./run x", "git --no-pager commit -m x", "git --exec-path=/tmp log"]
    cases = [(f"cd {work} && {command}", denied, caller) for caller, few in (({"agent_id": "a1"}, reads), ({}, [])) for denied, commands in ((False, few), (True, writes if caller else reads)) for command in commands]
    told = [(f"cd {work} && rm a", True, "a plain read", {"agent_id": "a1"}), (f"cd {work} && ls", True, "is read by its path", {})]
    return first(lambda entry: verdict(sandbox, *entry[:2], tree, mention="live checkout" if entry[1] else None, **entry[2]), cases) or \
        first(lambda entry: verdict(sandbox, *entry[:2], tree, mention=entry[2], **entry[3]), told)


def github(sandbox, work):
    return first(lambda entry: verdict(sandbox, *entry, work), [(command, True) for command in WRITES] + [(command, False) for command in READS])


PIECES = ("git commit -m ", "echo ", "gh issue list ", "python3 ", "\"", "'", "\\\"", "\\", "say \\\"hi\\\" there", "a\\\"b", "<<EOF\n", "\nEOF\n", "<<'X'\n", "\nX", "&&", ";", "|", "||", "&", "$(", ")", "`", "(", "{", "}", "!", " ", "\n", "#", ">", "2>&1", "<",
          "then ", "do ", "env ", "timeout 5 ", "gh ", "\\gh ", "g'h' ", "-fbody=x ", "api ", "-m ", "-c ", "-X dev ", "cd ", "~/x.py ", "$HOME ", "${", "$", "=")


def quotes(sandbox, work):
    """Every command of escaped quotes and of PIECES put together at random ends 0 with nothing on stderr."""
    commands = ['git commit -m "say \\"hi\\" there"', 'echo "a\\"b"', "echo 'a\\'b'", 'gh issue list --jq "\\"x\\""', 'python3 -c "print(\\"hi\\")"', 'echo "a\\"', "echo \"\\\"\""]
    chance = random.Random(1491)
    commands += ["".join(chance.choice(PIECES) for _ in range(chance.randint(1, 12))) for _ in range(50)]
    commands += ["\"" * 30000, "'" * 30001, "$(" * 3000, "\"$(a)" * 3000, "eval " * 3000, "`" * 30000, "\\" * 30001 + "\"", "(" * 30000]
    def ended(command):
        hook, status, error = ask(sandbox, command, work)
        return (status or error) and f"{command!r} ended {status}: {error.strip()[-200:]}" or None
    answer = first(ended, commands)
    if answer:
        return answer
    for tool_input in ({"command": None}, {}, None):
        done = sandbox.run([ROUTE], "w1:p1", cwd=PLUGIN, input=json.dumps({"hook_event_name": "PreToolUse", "cwd": str(work), "tool_input": tool_input}), timeout=TIMEOUT)
        if done.returncode or done.stderr or done.stdout.strip():
            return f"a Bash call with tool_input {tool_input!r} ended {done.returncode}: {done.stderr.strip()[-200:]}{done.stdout.strip()[-200:]}"
    return None


def order(sandbox, work):
    """The `ps` a session's name check runs, logged by a stand-in first on `PATH`."""
    log = work / "ps.log"
    replay_probe.write_text(sandbox.bin, "ps", f'#!/bin/sh\necho "$@" >> {log}\nexec {shutil.which("ps")} "$@"\n').chmod(0o755)
    outcomes = []
    for name in ("t-worker", "t-probe"):
        sandbox.herdr([replay_probe.agent(name, 1)])
        log.write_text("")
        hook, status, error = ask(sandbox, "gh issue create -t x", work)
        asked = bool(log.read_text().strip())
        log.write_text("")
        listed = sandbox.python(ROUTE, "name", pane="w1:p1", timeout=TIMEOUT)
        outcomes.append((name, hook.get("permissionDecision"), asked, listed.stdout.strip(), bool(log.read_text().strip()), status or error))
    sandbox.herdr([replay_probe.agent("t-worker", 1)])
    (sandbox.bin / "ps").unlink()
    expected = [("t-worker", "deny", True, "t-worker", True, 0), ("t-probe", None, False, "", False, 0)]
    return None if [(*one[:5], one[5] or 0) for one in outcomes] == expected else f"each of the worker and the unroled session gave {outcomes}, not {expected}"


def claims(sandbox, work):
    """Each event answered with the cue or with nothing, by the session's name."""
    def cued(name, kind, **event):
        sandbox.herdr([replay_probe.agent(name, 1)])
        hook, status, error = ask(sandbox, "", work, {"hook_event_name": kind, "cwd": str(work), **event})
        return status or error or (hook.get("hookEventName") == kind and "unchecked" in hook.get("additionalContext", ""))
    peer = 'Another Claude session sent a message:\n<cross-session-message from-name="a-worker">\n#1: done\n</cross-session-message>'
    notice = lambda said: f"<task-notification>\n<task-id>b1</task-id>\n{said}\n</task-notification>"
    cases = [("t-worker", "UserPromptSubmit", {"prompt": peer}, True), ("t-manager", "UserPromptSubmit", {"prompt": peer.replace("cross-session", "agent")}, True),
             ("t-worker", "UserPromptSubmit", {"prompt": "which menu shows it?"}, True), ("t-probe", "UserPromptSubmit", {"prompt": peer}, False),
             ("t-worker", "UserPromptSubmit", {"prompt": "<b>which menu</b> replaced <task-notification>?"}, True), ("t-worker", "UserPromptSubmit", {"prompt": None}, True),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<status>completed</status>")}, False), ("t-worker", "UserPromptSubmit", {"prompt": " \n" + notice("")}, False),
             ("t-manager", "UserPromptSubmit", {"prompt": notice("<event>feed #1 has a report: REPORTED: landed</event>")}, True),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<result>All 212 tests pass.</result>")}, True),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<result>This agent's report was delivered to you as a message</result>")}, False),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<result>This agent has not reported yet: it is waiting</result>")}, False),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<result>This fix is done.</result>")}, True),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<summary>a job that prints <event>x</event></summary>")}, False),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<event>[exited with code 0]</event>")}, False),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<event>[killed]</event>")}, False),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<event>[Monitor expired after 30m with no events delivered. Start it again.]</event>")}, False),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<event>[#1] landed</event>")}, True),
             ("t-worker", "UserPromptSubmit", {"prompt": notice("<event>[a]\n#1 landed [b]</event>")}, True),
             ("t-worker", "PostToolUse", {"tool_name": "Agent", "tool_response": {"status": "failed"}}, False),
             ("t-worker", "PostToolUse", {"tool_name": "Agent", "tool_response": {"status": "completed"}}, True),
             ("t-worker", "PostToolUse", {"tool_name": "Agent", "tool_response": {"status": "async_launched"}}, False),
             ("t-worker", "PostToolUse", {"tool_name": "Agent", "tool_response": "refused"}, False)]
    wrong = [f"{name} at {kind} {event} gave {got!r}" for name, kind, event, want in cases if (got := cued(name, kind, **event)) is not want]
    asked = len(sandbox.herdr_calls())
    ask(sandbox, "ls", work)
    wrong += ["a plain Bash call looked its session up"] if len(sandbox.herdr_calls()) != asked else []
    replay_probe.write_text(sandbox.bin, "herdr", "#!/bin/sh\nexec sleep 15\n").chmod(0o755)
    began = time.monotonic()
    slow = ask(sandbox, "", work, {"hook_event_name": "UserPromptSubmit", "cwd": str(work), "prompt": "hi"})
    wrong += [f"with a herdr that hangs a prompt got {slow} after {time.monotonic() - began:.0f} s"] if slow != ({}, 0, "") or time.monotonic() - began > 8 else []
    began = time.monotonic()
    denied = ask(sandbox, "gh issue create", work)
    wrong += [f"with a herdr that hangs a guarded call got {denied} after {time.monotonic() - began:.0f} s"] if not denied[1] or time.monotonic() - began < 9 else []
    (sandbox.bin / "herdr").unlink()
    # the router answers only the events Claude Code is told to send it
    listed = json.loads((PLUGIN / "hooks" / "hooks.json").read_text())["hooks"]
    sent = {kind: [(entry.get("matcher"), entry["hooks"][0].get("if"), "route-event.py" in entry["hooks"][0]["command"]) for entry in listed.get(kind, [])] for kind in ("UserPromptSubmit", "PostToolUse")}
    wrong += [f"hooks.json sends {sent}"] if sent != {"UserPromptSubmit": [(None, None, True)], "PostToolUse": [("Agent", None, True), ("Bash", "Bash(*sleep*)", True)]} else []
    sandbox.herdr([replay_probe.agent("t-worker", 1)])
    return "; ".join(wrong) or None


def settled(sandbox, work):
    """What a worker's stop says after each last message, on a board where another task holds the answer."""
    team = [replay_probe.agent("t-worker", 1), replay_probe.agent("t-manager", 2)]
    sandbox.herdr(team)

    def use(*argv, pane="w1:p2"):
        done = sandbox.python(USE_BOARD, *argv, pane=pane)
        if done.returncode:
            raise RuntimeError(f"use-board.py {argv}: {done.stderr.strip()}")
        return done.stdout.strip().splitlines()[-1]

    def stop(said, **more):
        event = {"hook_event_name": "Stop", "stop_hook_active": False, "transcript_path": "", "cwd": str(work), **({} if said is None else {"last_assistant_message": said}), **more}
        done = sandbox.run([ROUTE], "w1:p1", input=json.dumps(event), timeout=TIMEOUT)
        return done.stderr.strip() or (json.loads(done.stdout)["reason"] if done.stdout.strip() else "")

    body = replay_probe.write_text(work, "body.md", "Probe the team.\n")
    filed = lambda title, *more: use("file", "--title", title, "--body", body, *more).rsplit("/", 1)
    (_, held), (board, other), (_, quiet) = map(filed, ("Lay out the cards", "Show the overlay", "Say nothing here"))
    part = filed("Load the overlay library", "--parent", other)[1]
    use("hold", held, "--holders", "t-worker")
    old = use("decide", other, "--decision", "Never restart the screen app")
    use("decide", other, "--decision", "Restart the screen app once")
    use("decide", part, "--decision", "Load the library by name", "--supersedes", old)
    for count in range(1, 6):
        use("decide", held, "--decision", f"Keep card rule {count}")
    use("decide", quiet, "--decision", "Leave the quiet task alone")
    use("decide", other, "--decision", "Try the overlay by hand")
    question = "\n\nMay I restart the screen app now? You unlock it after."
    asks = f"#{held}: #{other} waits, and #{other} is not mine.{question}"
    shown = lambda text: [line.split('"')[1] for line in text.splitlines() if line.startswith("- #")]
    wrong, named = [], stop(asks)
    # the answer on the task it does not hold is older than its own five, yet comes first, since the question names that task
    first = ["Try the overlay by hand", "Restart the screen app once", *(f"Keep card rule {count}" for count in range(5, 2, -1))]
    if shown(named) != first or f'- #{other} t-manager: "Restart the screen app once" ({board}/{other}#comment-' not in named or any(said not in named for said in (
            "earlier answer covers this very step, go on and say which", "--blocked`, once, and do the work", "a step a rule keeps for the owner still waits")):
        wrong.append(f"a question naming #{other} got {named!r}")
    for said in (f"See {board}/{other}#comment-1.{question}", f"See {board.replace('/teamwork/store.git/', '/')}/{other}.{question}",  # the url of an older record too
                 f"#{other} waits.{question.replace('?', '？')}",
                 f"#{other}의 다음 단계를 진행해도 될까요?", f"**{board}/{other}**를 진행할까요?", f"({board}/{other}#comment-1)의 답대로 할까요?",
                 f"과제#{other}: which one?\n\n1. Restart it now\n2. Wait\n\n- or none", f"Of #{other}:\n\n- shall I restart it?",
                 f"#{other}: which one?\n\n1. `git push`\n2. `git pull`", " ".join(f"#{90000 + count}" for count in range(9)) + f" #{other}?",
                 " ".join(f"{board}/1#comment-{count}" for count in range(1, 11)) + f" #{other}?", f"Ran a`b.\n\n#{other}: which one?\n\n1. `x`"):
        if shown(got := stop(said)) != first:
            wrong.append(f"the last words {said!r} got {got!r}")
    use("hold", part, "--holders", "t-worker")
    # a held task the question names comes before a newer one on the task it holds beside it
    if shown(got := stop(f"May #{part} go on?"))[:2] != ["Load the library by name", "Try the overlay by hand"]:
        wrong.append(f"a question naming the held #{part} got {got!r}")
    use("hold", part, "--holders", "")
    # a part's own decision comes before a newer one on its parent
    if shown(got := stop(f"#{part}?"))[:3] != ["Load the library by name", "Try the overlay by hand", "Restart the screen app once"]:
        wrong.append(f"a question naming the part #{part} got {got!r}")
    if any(text in named for text in ("Never restart", "quiet task")) or f"#{held} is open" not in named:
        wrong.append(f"a superseded or an unnamed task's decision, or no goal, in {named!r}")
    if shown(alone := stop("May I go on?")) != [f"Keep card rule {count}" for count in range(5, 0, -1)]:
        wrong.append(f"a question naming no task got {alone!r}")
    for said in (f"#{other}: may it restart? I went on.\n\nThe cards are laid out.", f"Fixed #{other}. See https://x.y/z?tab=1", f"Made it `a?b` for #{other}.", "", None):
        if shown(got := stop(said)) or "stopped on a question" in got or f"#{held} is open" not in got:
            wrong.append(f"the last words {said!r} got {got!r}")
    for said in (f"Is #99999 or #{other}1234567 done, or http://x.y/#{other}, or git+file:///x/.git/refs/teamwork-blackboard/{other}?",
                 " ".join(f"#{90000 + count}" for count in range(10)) + f" #{other}?", f"Is #{quiet} next?"):
        use("resolve", quiet, "--summary", "Not wanted", "--not-planned") if f"#{quiet}" in said else None
        if shown(got := stop(said)) != [f"Keep card rule {count}" for count in range(5, 0, -1)]:
            wrong.append(f"no task here, or a stopped one, in {said!r} got {got!r}")
    if got := stop(asks, stop_hook_active=True):
        wrong.append(f"a second stop got {got!r}")
    sandbox.herdr([replay_probe.agent("t-worker", 1)])
    return "; ".join(wrong) or None


def install(sandbox, work):
    """A SessionStart with no herdr on PATH tells the person to install it; with herdr on PATH it does not. The router runs by this python, since a folder
    dropped from PATH for holding a herdr may hold python3 too."""
    bare = os.pathsep.join(folder for folder in sandbox.environment["PATH"].split(os.pathsep) if not os.access(os.path.join(folder, "herdr"), os.X_OK))
    start = {"hook_event_name": "SessionStart", "cwd": str(work), "source": "startup"}
    said = [json.loads(sandbox.run([sys.executable, ROUTE], "w1:p1", cwd=work, input=json.dumps(start), timeout=TIMEOUT, **path).stdout or "{}").get("systemMessage", "")
            for path in ({"PATH": bare}, {})]
    return None if "`herdr` is not installed" in said[0] and not said[1] else f"with no herdr and with herdr on PATH the SessionStart said {said}"


# a session's process, which also holds its loop's output open to write: it runs its background loop as Claude Code does, a process group of its own whose output is a file, prints that group and exits as the loop did
SESSION = """import subprocess, sys
job = subprocess.Popen(["/bin/zsh", "-c", sys.argv[2]], stdin=subprocess.DEVNULL, stdout=open(sys.argv[1], "w"), stderr=subprocess.STDOUT, start_new_session=True)
held = open(sys.argv[1], "r+")
print(job.pid, flush=True)
code = job.wait()
sys.exit(code if code >= 0 else 128 - code)"""


def started(sandbox, command, cwd, output, owner, run_in_background=True, **variables):
    """The hook's (answer, exit status, stderr) to a Bash call of COMMAND that Claude Code has started in the background under the session process OWNER, with its output in OUTPUT."""
    event = {"hook_event_name": "PostToolUse", "tool_name": "Bash", "cwd": str(cwd), "tool_input": {"command": command, "run_in_background": run_in_background},
             "tool_response": {"backgroundTaskId": "b1", "backgroundOutputPath": str(output)} if output else {"stdout": ""}}
    return ask(sandbox, command, cwd, event, CLAUDE_PID=str(owner or ""), **variables)


def watchers(output):
    return subprocess.run(["pgrep", "-f", f"route-event.py watch {output} "], capture_output=True, text=True).stdout.split()


def ended(sandbox, command, seconds, change=None, cwd=None, named=True, **variables):
    """(exit status, None when still running after SECONDS and -9 when its session was killed, output) of COMMAND as a session's background loop in CWD that the hook hears of,
    of no session when not NAMED, the hook run with VARIABLES, with CHANGE called with the session's process after a second."""
    cwd = cwd or sandbox.work
    handle, output = tempfile.mkstemp(dir=sandbox.work)
    os.close(handle)
    session = subprocess.Popen([sys.executable, "-c", SESSION, output, command], cwd=cwd, stdout=subprocess.PIPE, text=True, start_new_session=True)
    group = int(session.stdout.readline())
    follower = subprocess.Popen(["tail", "-f", output], stdout=subprocess.DEVNULL, start_new_session=True)  # another's reader of that output, which no end of the loop may reach
    try:
        told = started(sandbox, command, cwd, output, session.pid if named else None, **variables)
        if told != ({}, 0, ""):
            return told[1], f"the hook said {told}"
        if change:
            time.sleep(1)
            change(session)
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            code = session.poll()
            try:
                os.killpg(group, 0)
            except OSError:
                if code is not None:
                    return code if follower.poll() is None else "a reader of the output was ended too", pathlib.Path(output).read_text()
            time.sleep(0.2)
        os.killpg(group, signal.SIGKILL)
        session.kill()
        return None, pathlib.Path(output).read_text()
    finally:
        follower.kill()
        follower.wait()


def orphan(sandbox, work):
    judge, fresh, later, leaving, here = (work / name for name in ("judge", "fresh", "later", "leaving", "here"))
    for folder in (judge, fresh, leaving, here):
        folder.mkdir()
    # a pause no other process sleeps, not even another run of this case, so a child the ended loop left is found by it
    pause = f"1.{os.getpid()}"
    loop = f"until grep -q '^real' {judge}/sweep.log 2>/dev/null; do sleep {pause}; done"

    def remade(_):
        shutil.rmtree(fresh)
        # as long as a `git worktree add` takes to make it again
        time.sleep(2)
        fresh.mkdir()
        (fresh / "done").touch()

    def made_later(_):
        # past the grace a folder missing from the start would get
        time.sleep(6)
        later.mkdir()
        time.sleep(1)
        (later / "x").touch()

    beat = "n=0; while [ $n -lt 3 ]; do n=$((n+1)); sleep 1; done; echo beat; exit 3"
    silent = work / "silent"
    silent.mkdir()
    replay_probe.write_text(silent, "lsof", "#!/bin/sh\nexit 1\n").chmod(0o755)
    # (command, seconds, change, exit status, words its output holds), None for still running
    runs = {"gone folder": (loop, 60, lambda _: shutil.rmtree(judge), 128 + signal.SIGTERM, f"{judge} is gone"),
            "gone session": (f"while true; do sleep 1; done; echo {work}", 60, lambda session: session.kill(), -signal.SIGKILL, "is gone"),
            "made again": (f"until test -e {fresh}/done; do sleep 1; done", 60, remade, 0, ""),
            "made later": (f"until test -e {later}/x; do sleep 1; done", 60, made_later, 0, ""),
            "awaited going": (f"while [ -d {leaving} ]; do sleep 1; done; sleep 6; echo reached", 60, lambda _: shutil.rmtree(leaving), 0, "reached"),
            "gone folder it runs in": ("until test -e done; do sleep 1; done", 60, lambda _: shutil.rmtree(here), 128 + signal.SIGTERM, "is gone", here),
            "quotes and lines": (f"until test -e \"it's {judge}x\"\ndo sleep 1\ndone", 60, lambda session: session.kill(), -signal.SIGKILL, "is gone"),
            "no watcher": (beat, 60, None, 3, "beat", None, True, {"PATH": f"{silent}{os.pathsep}{sandbox.environment['PATH']}"}),
            "live owner": (beat, 60, None, 3, "beat"),
            "no session": (beat, 60, None, 3, "beat", None, False)}
    # side by side, since each waits seconds on its own folder
    with concurrent.futures.ThreadPoolExecutor(len(runs)) as pool:
        got = dict(zip(runs, pool.map(lambda run: ended(sandbox, *run[:3], *run[5:7], **dict(*run[7:])), runs.values())))
    wrong = [f"{name}: {got[name][0]}, {got[name][1].strip()[-160:]!r}" for name, run in runs.items() if got[name][0] != run[3] or run[4] not in got[name][1]]
    stray = subprocess.run(["pgrep", "-fx", f"sleep {pause}"], capture_output=True, text=True).stdout.split()
    wrong += [f"the ended loop left its child {stray}"] if stray else []
    # a call no watcher belongs to, and one that has none left once its loop ended
    note = work / "quiet"
    note.touch()
    for name, command, output, more in (("a plain command", "sleep 1", note, {}), ("a foreground loop", loop, None, {"run_in_background": False})):
        if (told := started(sandbox, command, work, output, os.getpid(), **more)) != ({}, 0, "") or watchers(output or ""):
            wrong.append(f"{name} got {told} and the watchers {watchers(output or '')}")
    before = ask(sandbox, loop, work, {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(work), "tool_input": {"command": loop, "run_in_background": True}})
    wrong += [f"before a background loop starts the hook said {before}"] if before != ({}, 0, "") else []
    return "; ".join(wrong) or None


def uv_free(sandbox, work):
    cache, stop, output = work / "uv-cache", work / "uv-free-stop", work / "uv-free-output"
    command = f"until test -e {stop}; do sleep 1; done; echo stopped"
    session = subprocess.Popen([sys.executable, "-c", SESSION, str(output), command], cwd=work, stdout=subprocess.PIPE, text=True)
    group = int(session.stdout.readline())
    environment = {**sandbox.environment, "UV_CACHE_DIR": str(cache)}
    try:
        told = started(sandbox, command, work, output, session.pid, UV_CACHE_DIR=str(cache))
        time.sleep(2)  # as long as a `uv run` takes to take the cache's lock
        beside = watchers(output)
        try:
            cleaned = subprocess.run(["uv", "cache", "clean"], env=environment, capture_output=True, text=True, timeout=15).returncode
        except subprocess.TimeoutExpired:
            cleaned = "still waiting on the cache lock after 15 s"
        stop.touch()
        session.wait(30)
    finally:
        if session.poll() is None:
            os.killpg(group, signal.SIGKILL)
    return None if cleaned == 0 and beside and "stopped" in output.read_text() else f"`uv cache clean` beside the watcher {beside}: {cleaned}; the hook said {told}; the loop printed {output.read_text()[-200:]!r}"


CASES = {"cd": change_directory, "cd-named": named, "cd-read": reading, "cd-keyword": keyword, "github": github, "quotes": quotes, "order": order, "claims": claims, "settled": settled, "install": install, "orphan": orphan, "uv-free": uv_free}


def main():
    names = [replay_probe.one_case(__doc__, CASES)] if sys.argv[1:] else CASES
    cases = replay_probe.Cases("hook guards")
    with replay_probe.scratch("hook-guards-") as work:
        sandbox = setup(work)
        for name in names:
            problem = CASES[name](sandbox, work)
            cases.step(name, not problem, problem)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main())
