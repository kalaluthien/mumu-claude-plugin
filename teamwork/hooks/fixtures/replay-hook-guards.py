#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Send a worker's Bash commands through route-event.py and print `ok <case>` or `fail <case>: <what differed>` per case, then `PASS hook guards` as the last line when every
case holds, else `FAIL hook guards`, and exit 1 on any failure.

usage: replay-hook-guards.py
- zsh-loop: a background wait loop written for zsh, run by a session whose shell is zsh, waits as written and runs to its end, and one run by a session whose
  shell is missing runs under bash
- orphan: a background wait loop, waiting on a file in a folder that is then removed or under a session process already gone, or by a relative path in a folder then removed, ends within seconds naming what is gone,
  leaving no child, while one whose session lives, or that has none, runs to its end with its own exit status, as does one whose folder is made again within two seconds or
  made only after it starts, or that waits for a folder to go; a plain background command and a foreground loop run as written, and a guard's denial of a background loop wins
- uv-free: a background wait loop the hook rewrote runs with no `uv` process beside it, so `uv cache clean` on its uv cache ends while the loop runs, and the loop runs to its end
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
             f"J={work}/j; cat $J/a", "rg -n x; pwd", "jq . a", "cd sub && ls"]
    writes = ["touch a", "echo x > a", "cat a >> b", "sed -i '' s/a/b/ c", "sed -n 'w b' a", "sed -n -i 1p a", "sed 1d a", "git commit -m x", "git diff --output=a", "git diff --outpu=a", "git grep -Ovi x", "git grep -nOvi x", "git log --ext-diff", "git -c alias.log='!touch a' log", "git",
              "git branch x", "rg --pre ./run x", "python3 a.py", "./cat a", "ls $(touch a)", "ls `touch a`", "cat <(touch a)", "for f in a; do cat $f; done", "PATH=/tmp; ls", "J=/tmp/x ls", "GIT_DIR=/tmp git log", "ls | xargs rm", "ls & rm a", "ls\nrm a", "tee a"]
    cases = [(f"cd {work} && {command}", denied, caller) for caller, few in (({"agent_id": "a1"}, reads), ({}, [])) for denied, commands in ((False, few), (True, writes if caller else reads)) for command in commands]
    return first(lambda entry: verdict(sandbox, *entry[:2], tree, mention="live checkout" if entry[1] else None, **entry[2]), cases)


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
    sent = {kind: [(entry.get("matcher"), "route-event.py" in entry["hooks"][0]["command"]) for entry in listed.get(kind, [])] for kind in ("UserPromptSubmit", "PostToolUse")}
    wrong += [f"hooks.json sends {sent}"] if sent != {"UserPromptSubmit": [(None, True)], "PostToolUse": [("Agent", True)]} else []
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


def background(sandbox, work, command, run_in_background=True):
    """The hook's answer to COMMAND as a Bash call, background unless RUN_IN_BACKGROUND is false."""
    event = {"hook_event_name": "PreToolUse", "cwd": str(work), "tool_input": {"command": command, "run_in_background": run_in_background, "description": "wait"}}
    return ask(sandbox, command, work, event)[0]


def rewritten(sandbox, work, command, run_in_background=True):
    """The command the hook has Bash run for COMMAND, the same when the hook leaves it be."""
    return (background(sandbox, work, command, run_in_background).get("updatedInput") or {}).get("command", command)


def ended(command, owner, seconds, change=None, cwd=None, shell="/bin/zsh"):
    """(exit status or None when still running after SECONDS, output and stderr) of COMMAND run under the session process OWNER, none when OWNER is None,
    and SHELL, zsh by default as Claude Code's background shell on macOS, with CHANGE called once the watcher has begun its loop, for a COMMAND the hook rewrote."""
    environment = {name: value for name, value in os.environ.items() if name != "CLAUDE_PID"} | {"SHELL": shell} | ({"CLAUDE_PID": str(owner)} if owner else {})
    with tempfile.TemporaryDirectory() as told:
        begun = pathlib.Path(told, "begun")
        if change:  # the watcher notes which folders stand and only then starts SHELL, however long a loaded machine takes to get there
            environment["SHELL"] = str(pathlib.Path(told, "shell"))
            replay_probe.write_text(pathlib.Path(told), "shell", f'#!/bin/sh\n: > "{begun}"\nexec {shell} "$@"\n').chmod(0o755)
        job = subprocess.Popen(["bash", "-c", command], cwd=cwd, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
        if change:
            end = time.monotonic() + TIMEOUT
            while not begun.exists() and job.poll() is None and time.monotonic() < end:
                time.sleep(0.05)
            time.sleep(1)  # so the watcher has looked once before
            change()
        try:
            return job.wait(seconds), job.stdout.read()
        except subprocess.TimeoutExpired:
            os.killpg(job.pid, signal.SIGKILL)
            return None, job.communicate()[0]


def orphan(sandbox, work):
    judge, fresh, later, leaving, here = (work / name for name in ("judge", "fresh", "later", "leaving", "here"))
    for folder in (judge, fresh, leaving, here):
        folder.mkdir()
    # a pause no other process sleeps, not even another run of this case, so a child the ended loop left is found by it
    pause = f"1.{os.getpid()}"
    loop = f"until grep -q '^real' {judge}/sweep.log 2>/dev/null; do sleep {pause}; done"
    left = subprocess.Popen(["true"])
    left.wait()

    def remade():
        shutil.rmtree(fresh)
        # as long as a `git worktree add` takes to make it again
        time.sleep(2)
        fresh.mkdir()
        (fresh / "done").touch()

    def made_later():
        # past the grace a folder missing from the start would get
        time.sleep(6)
        later.mkdir()
        time.sleep(1)
        (later / "x").touch()

    beat = "n=0; while [ $n -lt 3 ]; do n=$((n+1)); sleep 1; done; echo beat; exit 3"
    # (command, session process, seconds, change, exit status, words its output holds), None for still running
    runs = {"gone folder": (rewritten(sandbox, work, loop), os.getpid(), 12, lambda: shutil.rmtree(judge), 128 + signal.SIGTERM, f"{judge} is gone"),
            "gone session": (rewritten(sandbox, work, f"while true; do sleep 1; done; echo {work}"), left.pid, 6, None, 128 + signal.SIGTERM, "is gone"),
            "made again": (rewritten(sandbox, work, f"until test -e {fresh}/done; do sleep 1; done"), os.getpid(), 12, remade, 0, ""),
            "made later": (rewritten(sandbox, work, f"until test -e {later}/x; do sleep 1; done"), os.getpid(), 14, made_later, 0, ""),
            "awaited going": (rewritten(sandbox, work, f"while [ -d {leaving} ]; do sleep 1; done; sleep 6; echo reached"), os.getpid(), 14, lambda: shutil.rmtree(leaving), 0, "reached"),
            "gone folder it runs in": (rewritten(sandbox, work, "until test -e done; do sleep 1; done"), os.getpid(), 12, lambda: shutil.rmtree(here), 128 + signal.SIGTERM, "is gone", here),
            "live owner": (rewritten(sandbox, work, beat), os.getpid(), 12, None, 3, "beat"),
            "no session": (rewritten(sandbox, work, beat), None, 12, None, 3, "beat")}
    # side by side, since each waits seconds on its own folder
    with concurrent.futures.ThreadPoolExecutor(len(runs)) as pool:
        got = dict(zip(runs, pool.map(lambda run: ended(*run[:4], cwd=run[6] if len(run) > 6 else None), runs.values())))
    wrong = [f"{name}: {got[name][0]}, {got[name][1].strip()[-160:]!r}" for name, run in runs.items() if got[name][0] != run[4] or run[5] not in got[name][1]]
    stray = subprocess.run(["pgrep", "-fx", f"sleep {pause}"], capture_output=True, text=True).stdout.split()
    wrong += [f"the ended loop left its child {stray}"] if stray else []
    kept = {"plain": (rewritten(sandbox, work, "sleep 1"), "sleep 1"), "foreground": (rewritten(sandbox, work, loop, run_in_background=False), loop)}
    wrong += [f"{name} was rewritten to {got!r}" for name, (got, want) in kept.items() if got != want]
    guarded = background(sandbox, work, f"{loop}; gh issue create --title t")
    wrong += [f"a background wait loop that writes an issue got {guarded}"] if guarded.get("permissionDecision") != "deny" else []
    return "; ".join(wrong) or None


def uv_free(sandbox, work):
    cache, stop = work / "uv-cache", work / "uv-free-stop"
    hooked = rewritten(sandbox, work, f"until test -e {stop}; do sleep 1; done; echo stopped")
    environment = {**sandbox.environment, "UV_CACHE_DIR": str(cache), "SHELL": "/bin/bash"}
    job = subprocess.Popen(["bash", "-c", hooked], cwd=work, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        time.sleep(2)  # as long as a `uv run` takes to take the cache's lock
        try:
            cleaned = subprocess.run(["uv", "cache", "clean"], env=environment, capture_output=True, text=True, timeout=15).returncode
        except subprocess.TimeoutExpired:
            cleaned = "still waiting on the cache lock after 15 s"
        stop.touch()
        out = job.communicate(timeout=30)[0]
    finally:
        if job.poll() is None:
            os.killpg(job.pid, signal.SIGKILL)
    return None if cleaned == 0 and "stopped" in out else f"`uv cache clean` beside {hooked!r}: {cleaned}; the loop printed {out.strip()[-200:]!r}"


def zsh_loop(sandbox, work):
    note = work / "zsh" / "note"
    note.parent.mkdir()
    status, out = ended(rewritten(sandbox, work, f"until [[ -n ${{(f)\"$(cat {note} 2>/dev/null)\"}} ]]; do sleep 1; done; echo zsh"), os.getpid(), 12,
                        lambda: (time.sleep(1), note.write_text("x\n")))
    if status != 0 or "zsh" not in out:
        return f"the zsh loop ended {status}: {out.strip()[-200:]!r}"
    # a shell that is gone, as after an uninstall, falls back to bash rather than failing the loop
    status, out = ended(rewritten(sandbox, work, f"until [ -n \"$BASH_VERSION\" ]; do sleep 1; done; echo bash"), os.getpid(), 12, shell=str(work / "no-shell"))
    return None if status == 0 and "bash" in out else f"the loop under a missing shell ended {status}: {out.strip()[-200:]!r}"


def main(args):
    if args:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    cases = replay_probe.Cases("hook guards")
    with replay_probe.scratch("hook-guards-") as work:
        sandbox = setup(work)
        for name, case in (("cd", change_directory), ("cd-named", named), ("cd-read", reading), ("cd-keyword", keyword), ("github", github), ("quotes", quotes), ("order", order), ("claims", claims), ("settled", settled), ("install", install), ("orphan", orphan), ("uv-free", uv_free), ("zsh-loop", zsh_loop)):
            problem = case(sandbox, work)
            cases.step(name, not problem, problem)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
