#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Route each hook event to its role's timing-bound steps, and serve the task pane's reads and the background wait wrapper.

usage: route-event.py
usage: route-event.py watch <command>
usage: route-event.py rows (<project> | --nodes <file>) [--json [--pane]] [--width <n>] [--repository <folder>]
usage: route-event.py task <number> [--nodes <file>] [--repository <folder>]
usage: route-event.py wait

With no verb it answers one hook event read as JSON on stdin. `watch` runs a background wait loop and ends its process group once its session's process,
or a folder it runs in or names, is gone for GRACE seconds. `rows` prints the open tasks as text, or with `--json` the pane's rows, `--pane` adding the shape
and summary; `task` prints one task as Markdown; `--nodes` reads nodes from a file. `wait` prints `changed` at start and once per burst of board writes."""
# kept watch as a seam: the hook itself wraps a background wait loop in this verb
# kept --nodes as a seam: a replay feeds the pane's reads from a file of task nodes
import json
import os
import pathlib
import re
import shlex
import signal
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
import agent  # noqa: E402
import board  # noqa: E402
import model  # noqa: E402
import rules  # noqa: E402
import session  # noqa: E402
import shell  # noqa: E402

PLAYBOOKS = ROOT / "skills" / "kick-off" / "references"
WORKTREES = "/.claude/worktrees/"
SHAPE = 2  # the pane's row shape; raise it with the pane's SHAPE when a field it reads changes, since a session keeps its pane module until /reload-plugins
# said as a report arrives, since the same rule kept in memory is not recalled while the reply is written
CLAIMS = ("Before you pass on what a report, message or document says (a state, version, cause, fix, or where to find or how to do something), open the thing it is about "
          "(the file, log, commit, device or live system), unless you read it since it last changed. State what you read there plainly, with no caveat. "
          "Call what you could not open unchecked, in a few words that name whose claim it is.")
SHOWN = 5  # decisions shown to a worker that stops on a question, the newest first
# a task as a reply names it, `#7` or a board's url, ended by its number, since a Korean particle, a mark or a period may follow at once
NAMED = re.compile(r"git\+file://[!-~]*?/teamwork-blackboard/(?:[\w.%-]+/)*\d+(?:#comment-\d+)?(?!\d)|(?<![\w/&])#\d{1,6}(?!\d)", re.A)
LOOKED_UP = 10  # names looked up, since each reads its task's whole tree and ten took 5 s of the hook's 30
LISTED = re.compile(r"\s*(?:[-*|>]|\d+[.)])\s|\s*$")
QUOTED = re.compile(r"`[^`\n]*`|\b[\w+]{1,20}://[!-~]*[\w/]", re.A)  # where a `?` asks nothing, but for one that ends a url
# what a notice passes on: a monitor's event, such as the heartbeat's report line, but for Claude Code's own bracketed status line, such as `[exited with code 0]`,
# or an agent's result, unless that result only points at its message
CARRIED = re.compile(r"^<(?:event>(?!\[[^\n]*\]</event>)|result>(?!This agent(?:'s report was delivered| has not reported yet)))", re.M)
GRACE = 5  # seconds a root folder may be gone, as a scratch folder made again is
# a command that only names files or text, so the words after it run nothing
NEVER_RUNS = frozenset("in echo printf grep egrep fgrep rg git cat tee ls head tail wc man which type test tr cut sort uniq jq nl diff less".split())
SHELLS = re.compile(r"(?:r?ba|da|z|k|mk|pdk|tc|c|y|o|a)?sh(?:-?[\d.]+)?|fish|nu|rc|pwsh")
ISSUE_VERBS = ("create", "new", "comment", "edit", "close", "reopen", "delete", "transfer", "pin", "unpin", "lock", "unlock", "develop")
API_VALUED = ("--method", "--field", "--raw-field", "--input", "--jq", "--header")
SUBSTITUTION = re.compile(r"(?<!\\)\$\(((?:[^()]|\([^()]*\))*)\)|(?<!\\)`((?:\\.|[^`\\])*)`")
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)\\?(\w+)\1[^\n]*\n(.*?)\n[ \t]*\2[ \t]*(?=\n|$)", re.S)
SUBSTITUTED = r"(?:\$\((?:[^()]|\([^()]*\))*\)|`(?:\\.|[^`\\])*`)"
# what the shell reads as one word or as nothing: an escape, a single-quoted string, a double-quoted string with its substitutions, a bare substitution, a comment
SPANS = re.compile(rf"\\.|'[^']*'|\"(?:\\.|{SUBSTITUTED}|\$(?!\()|[^\"\\$`])*\"|{SUBSTITUTED}|(?<![^\s;&|(])#[^\n]*")
PUNCTUATION = set(";&|()<>\n")
WAIT_LOOP = re.compile(r"\b(?:until|while)\b.*\bsleep\b", re.S)
# the interpreter uv ran this hook on, outside uv's cache, since a `uv run` beside the loop holds the cache lock
BARE_PYTHON = getattr(sys, "_base_executable", None) or sys.executable


def commands(text, depth=0):
    """The simple commands of TEXT as word lists, read as the shell reads them, a redirect's target left out, with the commands it runs by other means added:
    a substitution, a shell's `-c` code, `eval`'s words, and the heredoc, here-string or pipe a shell reads; nothing for a text that does not parse."""
    if depth > 5:
        return []
    inner, bodies = [], []
    text = HEREDOC.sub(lambda found: bodies.append(found[3]) or found[0].partition("\n")[0], text.replace("\\\n", " "))

    def span(found):
        return found[0] if found[0][0] in "\\'" else "" if found[0][0] == "#" else \
            SUBSTITUTION.sub(lambda part: inner.append(part[1] if part[1] is not None else part[2]) or "$S", found[0])
    lexer = shlex.shlex(SPANS.sub(span, text), posix=True, punctuation_chars="".join(PUNCTUATION))
    lexer.whitespace_split, lexer.whitespace, lexer.commenters = True, " \t\r", ""
    try:
        tokens = list(lexer)
    except ValueError:
        return []
    rows, row, fed, hold, piped = [], [], [], "", False
    for token in [*tokens, "\n"]:
        if not token or not set(token) <= PUNCTUATION:
            if hold == "<<<":
                fed.append(token)
            elif hold.startswith("<<") and bodies:
                fed.append(bodies.pop(0))
            elif not hold:
                row.append(token)
            hold = ""
        elif "<" in token or ">" in token:
            hold = token
        else:
            rows.append((row, fed, piped))
            row, fed, hold, piped = [], [], "", token == "|"
    for at, (words, fed, piped) in enumerate(rows):
        for place, word in enumerate(words):
            name = os.path.basename(word)
            if name in NEVER_RUNS:
                break
            if name == "eval" or SHELLS.fullmatch(name):
                code = shell_code(name, words[place + 1:])
                before, earlier = rows[at - 1][:2] if piped and at else ([], [])
                fed += [" ".join(next((before[k + 1:] for k, word in enumerate(before) if os.path.basename(word) in NEVER_RUNS), before))] * bool(before) + earlier
                inner += fed if code is None else code
                break
    return [words for words, _, _ in rows if words] + [words for text in inner for words in commands(text, depth + 1)]


def shell_code(name, args):
    """The code a shell or `eval` called NAME runs from ARGS: `-c` code or `eval`'s words; None when it reads its input, [] when it reads a script file."""
    if name == "eval":
        return [" ".join(args)]
    args = [part for word in args for part in (word.split("=", 1) if word.startswith("--command=") else [word])]
    for at, option in enumerate(args):
        if option in ("--command", "-Command") or re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", option):
            return [next((word for word in args[at + 1:] if not word.startswith("-")), "")]
    return None if all(word.startswith("-") or word in ("/dev/stdin", "/dev/fd/0") for word in args) else []


def after_options(args, names):
    """The place of the first of NAMES in ARGS that only options and their values come before, else None."""
    return next((at for at, word in enumerate(args) if word in names and all(earlier[:1] == "-" or index and args[index - 1][:1] == "-" for index, earlier in enumerate(args[:at]))), None)


def api_writes(args):
    """Whether the words after `gh api` write to an issue or its comment: a field, an input or a writing method with no GET on an issue endpoint, or a GraphQL mutation of one."""
    method, fields, endpoints, at = "", [], [], 0
    while at < len(args):
        word, at = args[at], at + 1
        if word.startswith("--"):
            name, equals, value = word.partition("=")
            if name in API_VALUED and not equals:
                value, at = args[at] if at < len(args) else "", at + 1
            method = value.upper() if name == "--method" else method
            fields += [value] * (name in ("--field", "--raw-field", "--input"))
        elif word.startswith("-") and len(word) > 1:  # a bundle of short flags (`-fbody=x`, `-iXPOST`) ends at the first that takes a value
            place = next((place for place, letter in enumerate(word) if letter in "XfFHqt"), None)
            if place:
                value, at = (word[place + 1:], at) if word[place + 1:] else (args[at] if at < len(args) else "", at + 1)
                method = value.upper() if word[place] == "X" else method
                fields += [value] * (word[place] in "fF")
        else:
            endpoints.append(word)
    if "graphql" in endpoints:
        return any(re.search(r"\bmutation\b.*(?:[Ii]ssue|[Cc]omment)", field, re.S) for field in fields)
    return bool(fields or method in ("POST", "PATCH", "PUT", "DELETE")) and method != "GET" and any(re.search(r"\b(?:issues|sub_issues|dependencies)\b", word) for word in endpoints)


def writes_github_issue(rows):
    """Whether a command of ROWS is `gh issue` with a writing verb, or a `gh api` write to an issue."""
    for words in rows:
        for place, word in enumerate(words):
            if os.path.basename(word) in NEVER_RUNS:
                break
            args = words[place + 1:]
            at = after_options(args, ("issue", "api")) if os.path.basename(word) == "gh" else None
            if at is not None and (api_writes(args[at + 1:]) if args[at] == "api" else after_options(args[at + 1:], ISSUE_VERBS) is not None):
                return True
    return False


def live_change_directory(rows, cwd):
    """The live checkout's folder a `cd` or `pushd` of ROWS enters from the worktree CWD, else None; a variable or substitution may be it, so it counts."""
    root, inside, _ = (cwd or "").partition(WORKTREES)
    here = cwd
    for words in rows if inside else ():
        while words[:1] in (["builtin"], ["command"]) or words[:1] and re.fullmatch(r"-p+|--", words[0]):
            words = words[1:]
        target = next((word for word in words[1:] if not word.startswith("-")), None) if words[:1] in (["cd"], ["pushd"]) else None
        if target is None:
            continue
        if "$" in target or "`" in target:
            return target
        here = os.path.normpath(os.path.join(here, os.path.expanduser(target)))
        for found in (here, os.path.realpath(here)):  # a `..` reads differently before and after a symlink resolves
            if (found + "/").startswith(root + "/") and not (found + "/").startswith(root + WORKTREES):
                return found
    return None


def earlier_decisions(said, held):
    """When SAID, a worker's last words, ends on a question, the newest decisions on the tasks it names and on those HELD, with what to do about them."""
    lines = QUOTED.sub("_", said or "").strip().splitlines()
    # its last line, or the one before the choices it lists
    if not re.search("[?？]", " ".join([*lines[-1:], *[line for line in lines if not LISTED.match(line)][-1:]])):
        return []
    own, others, named_own, rest = {task["number"] for task in held}, {}, {}, {}
    for ref in [*list(dict.fromkeys(re.sub("#comment.*", "", name) for name in NAMED.findall(said)))[:LOOKED_UP], *map(str, own)]:
        try:
            number = board.task_number(ref)
            tree = model.read_tree(number, board.fresh)
        except LookupError, ValueError:  # another repository's task, or none
            continue
        if number not in named_own:
            (others if number not in own else rest if ref == str(number) else named_own)[number] = tree
    found = rules.newest_decisions([others, named_own, rest], SHOWN)
    return ["You stopped on a question. The newest decisions on the tasks it names and you hold:" if found else "You stopped on a question.", *found,
            "When one of them, a rule or an earlier answer covers this very step, go on and say which. When none does, record the question by `use-board.py comment <task> --blocked`, "
            "once, and do the work its answer does not touch. A like answer to another step, or silence, settles nothing, so a step a rule keeps for the owner still waits."]


def route(kind, event, role, me, listed, rows):
    if kind == "SessionStart":
        try:
            if role == "manager":
                data = board.heartbeat_read(me, True)
                gaps = data and rules.manager_gaps(me, listed, data, session.team_live(me, listed, data["scoped"], data["feed"]), time.monotonic(), shell.limits())
            else:
                gaps = [rules.goal_line(*held) for held in rules.goals(*board.goal_read(me))]
        except Exception as e:  # the role line comes whatever the gap read does
            gaps = [f"error gaps: {type(e).__name__}: {e}; the heartbeat reads them again"]
        step = ("run the teamwork:kick-off skill with the arguments of your kick-off prompt, and act on no heartbeat line before that prompt arrives"
                if role == "worker" and event.get("source") == "startup" else f"follow {PLAYBOOKS / (role + '.md')}")
        return {"hookSpecificOutput": {"hookEventName": kind, "additionalContext": "\n".join([f"You are {me['name']}, a teamwork {role}: {step}.", *(gaps or [])])}}
    # once, so a real wait still stops; never while background work it waits on still runs
    if kind == "Stop" and role == "worker" and not event.get("stop_hook_active") and not agent.running_work(event.get("transcript_path") or ""):
        held, open_ones, blockers = board.goal_read(me)
        goal = [rules.goal_line(task, state) for task, state in rules.goals(held, open_ones, blockers) if state == "open"]
        return goal and {"decision": "block", "reason": "\n".join(["Your goal still waits on you:", *goal, *earlier_decisions(event.get("last_assistant_message"), held),
                                                                  "Take its next step; stop again only while a subagent, a check or your manager has it."])}
    if kind in ("UserPromptSubmit", "PostToolUse"):
        return {"hookSpecificOutput": {"hookEventName": kind, "additionalContext": CLAIMS}}
    # it only denies, so every other call keeps the person's prompt and the classifier
    entered = role == "worker" and live_change_directory(rows, event.get("cwd"))
    reason = (f"This cd enters {entered}, which is or may be in the live checkout every session loads, so an edit there lands outside your worktree; nothing in this command ran; "
              "run it again without that cd: a plugin script takes `--repository <folder>` to act on another checkout, git takes `git -C <folder>`, and a file is read by its path." if entered else
              f"Team work (a task, finding, hand-over, question or answer) lives on the git-refs board, never in a GitHub issue; nothing in this command ran. Write it with "
              f"`{PLAYBOOKS.parent / 'scripts' / 'use-board.py'}`, as {PLAYBOOKS / 'adapters' / 'board-git.md'} says. When the owner asked for a GitHub issue, "
              "ask them to run the command themselves by typing `! <command>`." if kind == "PreToolUse" and writes_github_issue(rows) else None)
    return reason and {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": reason}}


def brings_claim(kind, event):
    """Whether EVENT brings in a claim to pass on: a prompt, but for a background job's notice that carries none, or a subagent's report as its call's result."""
    if kind == "PostToolUse":
        done = event.get("tool_response")
        return isinstance(done, dict) and done.get("status") == "completed"
    prompt = (event.get("prompt") or "").lstrip()
    return kind == "UserPromptSubmit" and (not prompt.startswith("<task-notification>") or bool(CARRIED.search(prompt)))


def hook():
    event = json.load(sys.stdin)
    kind, tool_input = event.get("hook_event_name"), event.get("tool_input") or {}
    claim = brings_claim(kind, event)
    shell.ceiling = 3 if claim else 10  # hooks.json gives this hook 30 s, so a hung call must end well inside it, and sooner where a person waits on their prompt
    rows = commands(tool_input.get("command") or "") if kind == "PreToolUse" else []
    if kind == "SessionStart":  # a host that restores the session resumes it without `--name`
        agent.keep_started(event.get("session_id"), event.get("source"))
    if kind == "SessionStart" and (missing := next(filter(None, map(shell.missing, session.NEEDS)), None)):
        print(json.dumps({"systemMessage": missing}))
    elif kind in ("SessionStart", "Stop") or claim or writes_github_issue(rows) or live_change_directory(rows, event.get("cwd")):  # other Bash calls pass fast
        try:
            listed, me = session.sessions(event.get("session_id"))
        except shell.NoAnswer:
            if claim:  # a missed cue costs less than an error on the prompt
                return 0
            raise
        role = model.role_of(me.get("name"))  # first, since a name with no role ends the lookup before `agent.named` walks `ps`
        if role and agent.named(me.get("name"), event.get("transcript_path")) and (out := route(kind, event, role, me, listed, rows)):
            print(json.dumps(out))
            return 0
    # last, so a guard's denial wins; any session, since an orphan wait outlives whoever started it
    if kind == "PreToolUse" and tool_input.get("run_in_background") and WAIT_LOOP.search(tool_input.get("command") or ""):
        command = f"{shlex.quote(BARE_PYTHON)} {shlex.quote(str(pathlib.Path(__file__).resolve()))} watch {shlex.quote(tool_input['command'])}"
        print(json.dumps({"hookSpecificOutput": {"hookEventName": kind, "updatedInput": {**tool_input, "command": command}}}))
    return 0


def watch(options):
    # its roots: the folder it runs in and the folder holding each absolute path it names, as they are now; a named path may come or go, so it is no root
    roots = {pathlib.Path.cwd()} | {path.parent for path in map(pathlib.Path, re.findall(r"(?<![\w.$}-])/[^\s'\"`;|&<>(){}$*?]+", options.command)) if path.parent.is_dir()}
    owner = int(os.environ["CLAUDE_PID"]) if os.environ.get("CLAUDE_PID", "").isdigit() else None
    job = subprocess.Popen([caller if os.path.isfile(caller := os.environ.get("SHELL") or "") else "bash", "-c", options.command])  # a loop written for zsh fails under bash
    missing = {}
    while job.poll() is None:
        time.sleep(1)
        now = time.monotonic()
        missing = {root: None if root.exists() else missing.get(root) or now for root in roots}
        gone = [root for root, since in missing.items() if since is not None and now - since >= GRACE]
        try:
            alive = owner is None or os.kill(owner, 0) is None
        except OSError as e:  # a process of another user still lives
            alive = isinstance(e, PermissionError)
        why = f"its session's process {owner} is gone" if not alive else f"{gone[0]} is gone" if gone else None
        if why and job.poll() is None:
            print(f"route-event watch: ended this wait loop, since {why}, so nothing can still want what it waits for", file=sys.stderr, flush=True)
            signal.signal(signal.SIGTERM, signal.SIG_IGN)  # the watcher outlives its own signal, so it exits as its group did
            os.killpg(os.getpgid(0), signal.SIGTERM)
            job.wait()
            return 128 + signal.SIGTERM
    return job.returncode


def rows(options):
    nodes = json.loads(pathlib.Path(options.nodes).read_text()) if options.nodes else None
    if nodes is None and options.project is None:
        shell.refuse(__doc__, "route-event.py: rows: missing <project> or --nodes <file>")
    read = board.tree(None, nodes) if nodes is not None else board.tree(options.project if board.scoped(options.project) else None)
    if read is None:
        sys.exit("route-event.py: the git board read failed, so no board is shown")
    tree = rules.tree(read, None if nodes is not None else session.live_names())
    if options.json:
        laid = options.width or rules.PANE_WIDTH
        rows = [{**row, "lines": rules.heading(row, laid)} for row in rules.layout(tree, laid)]
        print(json.dumps({"shape": SHAPE, "summary": rules.summary(tree, laid), "rows": rows} if options.pane else rows))
    else:
        print("\n".join(rules.board_text(tree, options.width)))
    return 0


def task(options):
    nodes = json.loads(pathlib.Path(options.nodes).read_text()) if options.nodes else None
    found = board.fresh(options.number) if nodes is None else next(({**node, "state": node.get("state", "open"), "comments": node["comments"]["nodes"]}
                                                                    for node in nodes if node["number"] == options.number), None)
    if not found:
        sys.exit(f"route-event.py: cannot read #{options.number}")
    print(f"# #{found['number']} {found['title']}\n\n{found['state']}\n\n{found['body'].strip()}")
    for note in found["comments"]:
        print(f"\n---\n\n{model.shown(note).strip()}" + (f"\n\nJudge note: {judge}" if (judge := note["fields"].get("judge_note")) else ""))
    return 0


def wait(_options):
    if shell.common_folder() is None:
        sys.exit("route-event.py: wait: run it inside a git repository")
    seen = shell.signal_stamp()
    print("changed", flush=True)
    while True:
        time.sleep(1)
        if shell.signal_stamp() != seen:
            while shell.signal_stamp() != seen:  # one `changed` per burst, since a session often writes several times in a row
                seen = shell.signal_stamp()
                time.sleep(2)
            print("changed", flush=True)


def number(text):
    if not text.isdigit():
        raise ValueError("is no number")
    return int(text)


if __name__ == "__main__":
    if not sys.argv[1:]:
        sys.exit(hook())
    shell.command(__doc__, {"watch": (watch, "<command>"), "rows": (rows, "<project>? --nodes= --json --pane --width="), "task": (task, "<number> --nodes="), "wait": (wait, "")},
                  types={"width": number, "number": number})
