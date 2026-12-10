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
- missing: a script of this plugin that does not exist is denied naming the plugin's script of that name wherever it stands as a word, in any command, `if`, `while`, `else`, `sh -c '...'`, `eval`, a substitution or
  a backtick included, by `${CLAUDE_PLUGIN_ROOT}`, `$CLAUDE_PLUGIN_ROOT` or `~/`, and any script of this plugin named by `CLAUDE_PLUGIN_ROOT`, which Bash leaves empty,
  is denied naming the path Bash would run and the script's own; the same path as the target of `mv`, `cp` or a redirect, an operand of `git` or `ls`, in a quoted message, a heredoc body
  or a comment, the code of `python3 -c`, behind another variable or a substitution, or as an existing script, passes; a relative path is read from the event's `cwd`, not the hook's folder
- rooted: the denial of a stale plain path says nothing of `CLAUDE_PLUGIN_ROOT`, one of a missing script by `${CLAUDE_PLUGIN_ROOT}` says the variable is
  empty and names no script, and a call by the variable after a command that exports it or sets it alone passes, while one after a prefix that sets it for
  another command's run alone, after one that exports or sets another variable or sets it empty, after an `unset` of it, after a command whose name only holds `export`, after `export` as another command's argument, or after another variable's value naming it is denied, while one after a command whose name only holds `unset` passes
- wrapped: a call by `CLAUDE_PLUGIN_ROOT` after an `unset` or empty export of it in any form, as by `builtin`, `command` with options, stacked runners or
  quoted `eval` text, after an export by `builtin`, or after an export of plain variables alone, is denied, while one after an export of a path after a variable,
  a substitution or a default, quoted or not, passes, as does one after a bare `builtin`, `command` or `eval` ; an empty quoted export, and any `unset` in the command, whatever it names, are denied
- github: each spelling of a `gh` issue write, with `gh` quoted, escaped or by its path, or a bundled `-fbody=x` or `-iXPOST`, is denied; reads, a quoted `gh` that is only an
  argument, an empty word, and a write to a pull request pass, with no error on stderr
- quotes: a call with no command, a null one or a command of 30000 quotes, and a command with an escaped quote inside quotes, or any of fifty generated from quotes, escapes, heredocs and joiners, ends 0 with nothing on stderr, never raises or hangs
- order: a session whose name ends in no role gets no answer and no `ps` run, by the hook or by `list-sessions.py --me`, while the worker's own run does call `ps`
- install: a SessionStart with no `herdr` on PATH gets a `systemMessage` naming where to install it, and none with herdr on PATH
- zsh-split: under `SHELL=/bin/zsh`, a call passing unquoted a variable it set to several words, alone, by `export` or `local`, or as a `for` name, as a command, an argument,
  part of one, an `env` assignment, across a line continuation, or in a substitution, a block, a subshell, an `if` or a loop, or set after any word that starts a command, by `typeset`, `declare` or `readonly`, with a tab, after a redirect, after a `#` inside a word, behind a modifier such as `${f:-x}`, by `select` or in a loop over a list holding such a word, or passed into an array, is denied naming `${=f}` and the variable
- zsh-kept: under zsh, a quoted variable, also inside a substitution within double quotes, `${=f}`, an array, a one-word or substitution value, a prefix assignment, `[[ ]]` with `&&`, `||` or a group inside, `case`, a quoted substitution value, an array of quoted words, a variable set again to one word by `export` or a loop, a value `shlex` cannot read, a variable `unset` before, a subscript `${f[1]}`, an assignment value, a redirect target,
  `bash -c` code, a heredoc, a comment, an unclosed quote or a variable never set passes, as does every zsh-split call under `SHELL=/bin/bash`, each with nothing on stderr"""
import concurrent.futures
import json
import os
import random
import pathlib
import shutil
import signal
import subprocess
import sys
import time

TIMEOUT = 20  # seconds a hook call may take, since a hook that loops must fail the runner, not hang it
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

PLUGIN = pathlib.Path(__file__).resolve().parents[2]
ROUTE = PLUGIN / "hooks" / "route-event.py"
LIST_SESSIONS = PLUGIN / "skills" / "kick-off" / "scripts" / "list-sessions.py"
GONE = f"{PLUGIN}/skills/kick-off/scripts/gone-script.py"
STALE = f"{PLUGIN}/scripts/use-board.py"
# a command and whether it is denied
MISSING = (
    (f"python3 {GONE}", True), (f"python3 -u {GONE} --x", True), (f"/usr/bin/python3.12 {GONE}", True), (f"bash {GONE}", True), (f"sh {GONE}", True), (GONE, True),
    (f"cd sub && python3 {GONE}", True), (f"python3 2>/dev/null {GONE}", True), (f"python3 {GONE} > run.log 2>&1", True), (f"ls; (python3 {GONE})", True), (f"A=1 python3 {GONE}", True), (f"python3 {GONE} | cat", True), (f"echo hi\npython3 {GONE}", True),
    (f"python3 -X dev {GONE}", True), (f"python3 -W ignore {GONE}", True), (f"if true; then python3 {GONE}; fi", True), (f"for i in 1; do python3 {GONE}; done", True), (f"{{ python3 {GONE}; }}", True), (f"! python3 {GONE}", True),
    (f"env python3 {GONE}", True), (f"env A=1 -u B python3 {GONE}", True), (f"time python3 {GONE}", True), (f"nohup python3 {GONE} &", True), (f"timeout 5 python3 {GONE}", True), (f"timeout -s KILL 5s bash {GONE}", True),
    (f"xargs -I {{}} python3 {GONE}", True), (f"exec python3 {GONE}", True), (f"command python3 {GONE}", True), (f"sudo -u me sh {GONE}", True), (f"uv run python3 {GONE}", True), (f"uv run --with x {GONE}", True), (f"nohup env time {GONE}", True),
    (f"if true; then echo y; elif python3 {GONE}; then :; fi", True), (f"if python3 {GONE}; then :; fi", True), (f"if ! python3 {GONE}; then :; fi", True), (f"while python3 {GONE}; do :; done", True),
    (f"until python3 {GONE}; do :; done", True), (f"if false; then :; else python3 {GONE}; fi", True), (f"sh -c 'python3 {GONE}'", True), (f"bash -c \"cd sub && python3 {GONE}\"", True),
    (f"eval 'python3 {GONE}'", True), (f"eval python3 {GONE}", True), (f"echo $(python3 {GONE})", True), (f"echo `python3 {GONE}`", True), (f"echo \"$(python3 {GONE})\"", True),
    (f"python3 \"{GONE}\"", True), (f"python3 '{GONE}'", True), (f"\"python3\" \"{GONE}\"", True), (f"python3 \"${{CLAUDE_PLUGIN_ROOT}}/skills/kick-off/scripts/gone-script.py\"", True),
    (f"case x in y) python3 {GONE} ;; esac", True), (f"python3 a.py\npython3 {GONE}", True), (f"ls x.py\n{GONE}", True), ("python3 $HOME/teamwork/gone-script.py", True), ("python3 ${HOME}/teamwork/gone-script.py", True),
    (f"echo \"$(python3 '{GONE}')\"", True), (f"bash -c \"python3 '{GONE}'\"", True), (f"python3 a.py {GONE}", False), (f"echo \"\" {GONE}", False), (f"echo sh -c 'python3 {GONE}'", False), (f": # python3 {GONE}", False), (f"ls x; true # it's python3 {GONE}", False), (f"python3 \"x {GONE}\"", False), (f"echo \"{GONE}\"", False), (f"echo '$(python3 {GONE})'", False),
    ("python3 ~/teamwork/present-script.py", False), ("python3 $HOME/teamwork/present-script.py", False), ("python3 ${CLAUDE_PLUGIN_ROOT}/skills/kick-off/scripts/use-board.py read 1", True),
    ("python3 $CLAUDE_PLUGIN_ROOT/skills/kick-off/scripts/use-board.py read 1", True), ('"${CLAUDE_PLUGIN_ROOT}"/skills/kick-off/scripts/use-board.py read 1', True),
    ("git log -- ${CLAUDE_PLUGIN_ROOT}/skills/kick-off/scripts/use-board.py", False), ("echo '${CLAUDE_PLUGIN_ROOT}/skills/kick-off/scripts/use-board.py'", False), ("$(pwd)/teamwork/gone-script.py", False),
    (f"env FOO=1", False), (f"timeout 5", False), (f"then", False),
    ("python3 ${CLAUDE_PLUGIN_ROOT}/skills/kick-off/scripts/gone-script.py", True), ("python3 $CLAUDE_PLUGIN_ROOT/skills/kick-off/scripts/gone-script.py", True),
    ("python3 ~/teamwork/gone-script.py", True), (f"python3 {STALE}", True),
    (f"mv old.py {GONE}", False), (f"mv old.py \\\n {GONE}", False), (f"cp {GONE} copy.py", False), (f"echo x > {GONE}", False), (f"> {GONE}", False), (f">{GONE} echo hi", False), (f"echo x 2>&1 >{GONE}", False), (f"cat < {GONE}", False), (f"git log -- {GONE}", False),
    (f"git add {GONE}", False), (f"ls {GONE}", False), (f"echo \"python3 {GONE}\"", False), (f"git commit -m 'ran python3 {GONE}'", False),
    (f"cat <<'EOF'\npython3 {GONE}\nEOF", False), (f"cat > notes.md <<'EOF'\n{GONE}\nEOF", False), (f"echo ok # python3 {GONE}", False), (f"python3 -c {GONE}", False),
    (f"python3 -m {GONE}", False), (f"python3 -X dev -c {GONE}", False), (f"time echo {GONE}", False), (f"env A=1 ls {GONE}", False), (f"sudo cat {GONE}", False), (f"timeout 5 mv x {GONE}", False), (f"python3 other.py {GONE}", False), (f"python3 $OTHER/teamwork/gone-script.py", False), ("python3 `pwd`/teamwork/gone-script.py", False),
    (f"python3 {PLUGIN}/skills/kick-off/scripts/use-board.py read 1", False), (f"echo \"unclosed {GONE}", False),
    ("python3 sub/teamwork/present-script.py", False), ("python3 sub/teamwork/gone-script.py", True))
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


def verdict(sandbox, command, denied, cwd, mention=None):
    """What differs from the expected answer to COMMAND: it is denied, and names MENTION in its reason, or it passes; None when nothing."""
    hook, status, error = ask(sandbox, command, cwd)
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
    """A worker's sandbox, its home holding `teamwork/present-script.py`, so `~/teamwork/gone-script.py` names a folder there, and `sub/teamwork/present-script.py` in its folder."""
    sandbox = replay_probe.Sandbox(work, [replay_probe.agent("t-worker", 1)])
    for folder in (sandbox.home / "teamwork", work / "sub" / "teamwork"):
        folder.mkdir(parents=True)
        replay_probe.write_text(folder, "present-script.py", "print('here')\n")
    return sandbox


def missing(sandbox, work):
    answer = first(lambda entry: verdict(sandbox, entry[0], entry[1], work, mention="gone-script.py" if entry[1] and "gone" in entry[0] else None), MISSING)
    if answer:
        return answer
    hook = ask(sandbox, f"python3 {STALE}", work)[0]
    named = f"{PLUGIN}/skills/kick-off/scripts/use-board.py"
    only = ask(sandbox, f"python3 {GONE}", work)[0]
    rooted = ask(sandbox, '"${CLAUDE_PLUGIN_ROOT}"/skills/kick-off/scripts/use-board.py read 1', work)[0].get("permissionDecisionReason", "")
    return None if named in hook.get("permissionDecisionReason", "") and "nothing; find it" in only.get("permissionDecisionReason", "") \
        and f"`{named}`" in rooted and "is empty in Bash, so this command runs /skills/kick-off/scripts/use-board.py," in rooted \
        else f"the denial named {hook.get('permissionDecisionReason')!r}, {only.get('permissionDecisionReason')!r} and {rooted!r}"


ROOTED = "python3 ${CLAUDE_PLUGIN_ROOT}/skills/kick-off/scripts/use-board.py read 1"


def rooted(sandbox, work):
    stale = ask(sandbox, f"python3 {GONE}", work)[0].get("permissionDecisionReason", "")
    gone = ask(sandbox, "python3 ${CLAUDE_PLUGIN_ROOT}/skills/kick-off/scripts/gone-script.py", work)[0].get("permissionDecisionReason", "")
    if "CLAUDE_PLUGIN_ROOT" in stale or "is empty in Bash" not in gone or "nothing; find it" not in gone:
        return f"the stale path's denial said {stale!r} and the missing rooted script's {gone!r}"
    return first(lambda entry: verdict(sandbox, *entry, work), [(f"export CLAUDE_PLUGIN_ROOT={PLUGIN}; {ROOTED}", False), (f"CLAUDE_PLUGIN_ROOT={PLUGIN}\n{ROOTED}", False),
                                                                 (f"CLAUDE_PLUGIN_ROOT={PLUGIN} echo hi; {ROOTED}", True), (f"CLAUDE_PLUGIN_ROOT={PLUGIN} {ROOTED}", True),
                                                                 (f"export OTHER=1; {ROOTED}", True), (f"OTHER=1\n{ROOTED}", True), (f"reexport CLAUDE_PLUGIN_ROOT={PLUGIN}; {ROOTED}", True),
                                                                 (f"export CLAUDE_PLUGIN_DATA={PLUGIN}; {ROOTED}", True), (f"export X=${{CLAUDE_PLUGIN_ROOT}}; {ROOTED}", True),
                                                                 (f"export CLAUDE_PLUGIN_ROOT=; {ROOTED}", True), (f"export CLAUDE_PLUGIN_ROOT={PLUGIN}; unset CLAUDE_PLUGIN_ROOT; {ROOTED}", True),
                                                                 (f"export CLAUDE_PLUGIN_ROOT={PLUGIN}; myunset CLAUDE_PLUGIN_ROOT; {ROOTED}", False),
                                                                 (f"echo export CLAUDE_PLUGIN_ROOT={PLUGIN}; {ROOTED}", True), (f"X=CLAUDE_PLUGIN_ROOT=a\n{ROOTED}", True)])


def wrapped(sandbox, work):
    return first(lambda entry: verdict(sandbox, *entry, work),
                 [*((f"export CLAUDE_PLUGIN_ROOT={PLUGIN}; {runner} CLAUDE_PLUGIN_ROOT; {ROOTED}", True)
                    for runner in ("builtin unset", "command unset", "eval unset", "command -p unset", "command -- unset", "builtin builtin unset", "command builtin unset")),
                  *((f"export CLAUDE_PLUGIN_ROOT={PLUGIN}; eval {quote}{text}{quote}; {ROOTED}", True) for quote in "'\"" for text in ("unset CLAUDE_PLUGIN_ROOT", "export CLAUDE_PLUGIN_ROOT=")),
                  (f"builtin export CLAUDE_PLUGIN_ROOT={PLUGIN}; {ROOTED}", True), (f"export CLAUDE_PLUGIN_ROOT=$UNKNOWN; {ROOTED}", True),
                  (f"export CLAUDE_PLUGIN_ROOT=${{UNKNOWN}}; {ROOTED}", True), (f"export CLAUDE_PLUGIN_ROOT=$HOME/x; {ROOTED}", False),
                  (f"export CLAUDE_PLUGIN_ROOT=$(echo {PLUGIN}); {ROOTED}", False), (f"export CLAUDE_PLUGIN_ROOT=`echo {PLUGIN}`; {ROOTED}", False),
                  (f"export CLAUDE_PLUGIN_ROOT=${{X:-{PLUGIN}}}; {ROOTED}", False), (f"export CLAUDE_PLUGIN_ROOT=$(pwd); {ROOTED}", False),
                  (f"export CLAUDE_PLUGIN_ROOT={PLUGIN}; builtin; command; eval; {ROOTED}", False),
                  *((f"export CLAUDE_PLUGIN_ROOT={quote}{PLUGIN}{quote}; {ROOTED}", False) for quote in "'\""),
                  (f"CLAUDE_PLUGIN_ROOT=\"{PLUGIN}\"\n{ROOTED}", False), (f"export CLAUDE_PLUGIN_ROOT=\"$(echo {PLUGIN})\"; {ROOTED}", False),
                  (f"unset OLD; export CLAUDE_PLUGIN_ROOT={PLUGIN}; {ROOTED}", True), (f"command -v unset; export CLAUDE_PLUGIN_ROOT={PLUGIN}; {ROOTED}", True),
                  *((f"export CLAUDE_PLUGIN_ROOT={quote}{quote}; {ROOTED}", True) for quote in "'\""),
                  *((f"export CLAUDE_PLUGIN_ROOT={PLUGIN}; unset A {middle} CLAUDE_PLUGIN_ROOT; {ROOTED}", True)
                    for middle in ('"B;C"', "'B|C'", "$(echo B | cat)", "`echo B;`", "\\\n", "';'", "'|'", "\\;", "'&&'", "'('", "'>'")),
                  *((f"export CLAUDE_PLUGIN_ROOT={PLUGIN}; unset {name}; {ROOTED}", True) for name in ("$X", "$(echo CLAUDE_PLUGIN_ROOT)"))])


def github(sandbox, work):
    return first(lambda entry: verdict(sandbox, *entry, work), [(command, True) for command in WRITES] + [(command, False) for command in READS])


PIECES = ("git commit -m ", "echo ", "gh issue list ", "python3 ", "\"", "'", "\\\"", "\\", "say \\\"hi\\\" there", "a\\\"b", "<<EOF\n", "\nEOF\n", "<<'X'\n", "\nX", "&&", ";", "|", "||", "&", "$(", ")", "`", "(", "{", "}", "!", " ", "\n", "#", ">", "2>&1", "<",
          "then ", "do ", "env ", "timeout 5 ", "gh ", "\\gh ", "g'h' ", "-fbody=x ", "api ", "-m ", "-c ", "-X dev ", f"{GONE} ", "~/x.py ", "$HOME ", "${", "$", "=")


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
        listed = sandbox.python(LIST_SESSIONS, "--me", pane="w1:p1", timeout=TIMEOUT)
        outcomes.append((name, hook.get("permissionDecision"), asked, listed.stdout.strip(), bool(log.read_text().strip()), status or error))
    sandbox.herdr([replay_probe.agent("t-worker", 1)])
    (sandbox.bin / "ps").unlink()
    expected = [("t-worker", "deny", True, "t-worker", True, 0), ("t-probe", None, False, "", False, 0)]
    return None if [(*one[:5], one[5] or 0) for one in outcomes] == expected else f"each of the worker and the unroled session gave {outcomes}, not {expected}"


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
    and SHELL, zsh by default as Claude Code's background shell on macOS, with CHANGE called after a second."""
    environment = {name: value for name, value in os.environ.items() if name != "CLAUDE_PID"} | {"SHELL": shell} | ({"CLAUDE_PID": str(owner)} if owner else {})
    job = subprocess.Popen(["bash", "-c", command], cwd=cwd, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    if change:
        time.sleep(1)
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


SPLIT = ('f="a b"; cmd $f', 'M="python3 x.py"; $M --x', 'for s in "cargo fmt --check" "x y"; do mise exec -- $s; done', 'export f="a b"; ls x$f',
         'f="a b"\necho $(ls ${f})', 'f="a b" && echo "$(ls $f)"', "f='a b'; { cmd $f; }", 'f=a\\ b; cmd $f', 'local f="a b"; cmd $f', 'f="a b"; for x in $f; do :; done',
         'f="a b"; (cmd $f)', 'f="a b"; if true; then cmd $f; fi', 'f="a b"; echo `ls $f`',
         'f="a b"; echo "`ls $f`"', 'f="a b"; env g=$f cmd', 'if true; then f="a b"; fi; cmd $f',
         'f="a b"; cmd \\\n $f', 'for i in 1; do f="a b $i"; cmd $f; done', 'if false; then :; else f="a b"; fi; cmd $f', 'if false; then :; elif f="a b"; then cmd $f; fi',
         'if f="a b"; then cmd $f; fi', 'while f="a b"; do cmd $f; break; done', 'until f="a b"; do cmd $f; done', '{ f="a b"; }; cmd $f', '! f="a b"; cmd $f', 'time f="a b"; cmd $f',
         'typeset f="a b"; cmd $f', 'declare f="a b"; cmd $f', 'readonly f="a b"; cmd $f',
         'f="a\tb"; cmd $f', 'f="a b"; a=($f)', 'for x in "a b" c; do cmd $x; done', 'select s in "a b"; do $s; done',
         'f="a b"; echo > out; cmd $f', 'f="a b"; cmd 2>&1; cmd $f', 'f="a b"; echo a#$f', 'f="a b"; cmd x\\\n$f', 'f="a b"; ls ${f:-x}', 'f="a b"; ls ${f%b}')
KEPT = ('f="a b"; cmd "$f"', 'f="a b"; cmd ${=f}', 'a=(x y); cmd "${a[@]}"', 'f=(a b); cmd $f', 'f=x; cmd $f', 'f=$(ls -l); cmd $f', 'f="a b" cmd $f', 'f="a b"; [[ $f == x ]]',
        'f="a b"; g=$f', 'bash -c \'f="a b"; ls $f\'', 'f="a b"; cat <<EOF\n$f\nEOF', 'f="a b"; true # cmd $f', 'cmd $f', 'f="a b"; f=x; cmd $f', 'f="a b"; echo > $f',
        'f="a b"; case $f in x) :;; esac', 'f="a b"; echo \'$f\'', 'f="a b"; echo "unclosed $f', 'f="a b"; echo ${#f}', 'S=$(git rev-parse HEAD); git show $S',
        'for x in a b; do cmd $x; done', 'f="a b"; export g=$f', 'f="a b"; [[ x]] == $f ]]',
        'f="a b"; echo "$(ls "$f")"', 'f="a b"; echo "`ls \\"$f\\"`"', 'f="a b"; echo "`ls "$f"`"', 'f="a b"; echo "x $(echo "$f" | tr a b) y"', 'f="a b"; "$(printf %s "$f" | wc -c)"',
        'f="a b"; [[ -n $f && $f != x ]] && cmd "$f"', 'f="a b"; [[ $f == x || ( $f < y ) ]]', 'f="$(ls -l)"; cmd $f', 'a=("x y" z); cmd $a', 'export f="a b"; export f=x; cmd $f',
        'f="a b"; for f in x; do :; done; cmd $f', 'f="a b" cmd; cmd2 $f', 'f=${$()"}\\}; cmd $f', 'f="a b"; unset f; ls $f', 'f="a b"; ls ${f[1]}')


def split_answer(sandbox, work, command, shell, denied):
    """What differs from the expected answer to COMMAND in a session whose shell is SHELL: denied naming `${=` and the variable, or passed; None when nothing."""
    hook, status, error = ask(sandbox, command, work, SHELL=shell)
    if status or error:
        return f"{command!r} under {shell} ended {status}: {error.strip()[-200:]}"
    reason = hook.get("permissionDecisionReason", "")
    if (hook.get("permissionDecision") == "deny") != denied:
        return f"{command!r} under {shell} was {'not ' * denied}denied{': ' + reason[:120] if reason else ''}"
    return denied and not ("${=" in reason and "zsh" in reason) and f"{command!r} was denied without naming ${{=...}}: {reason[:160]}" or None


def zsh_split(sandbox, work):
    return first(lambda command: split_answer(sandbox, work, command, "/bin/zsh", True), SPLIT)


def zsh_kept(sandbox, work):
    return first(lambda entry: split_answer(sandbox, work, *entry, False), [(command, "/bin/zsh") for command in KEPT] + [(command, "/bin/bash") for command in SPLIT])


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
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    cases = replay_probe.Cases("hook guards")
    with replay_probe.scratch("hook-guards-") as work:
        sandbox = setup(work)
        for name, case in (("missing", missing), ("rooted", rooted), ("github", github), ("quotes", quotes), ("order", order), ("install", install), ("orphan", orphan), ("uv-free", uv_free), ("wrapped", wrapped), ("zsh-loop", zsh_loop), ("zsh-split", zsh_split), ("zsh-kept", zsh_kept)):
            problem = case(sandbox, work)
            cases.step(name, not problem, problem)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
