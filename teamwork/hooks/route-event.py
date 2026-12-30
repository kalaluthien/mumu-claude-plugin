#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Route each hook event to its role's timing-bound steps, and serve the task pane's reads and the watcher of a background wait loop.

usage: route-event.py
usage: route-event.py watch <output> <owner> <folder>...
usage: route-event.py rows (<project> | --nodes <file>) [--json [--pane] [--width <n>]] [--repository <folder>]
usage: route-event.py wait
usage: route-event.py name

With no verb it answers one hook event read as JSON on stdin. `watch` ends the background wait loop that writes to `<output>` once its session's
process `<owner>`, or a `<folder>`, is gone for GRACE seconds. `rows` prints the open tasks as text, or with `--json` what the pane draws; `--pane` and `--width`, which a
session's older pane module still passes, change nothing; `--nodes` reads nodes from a file. `wait` prints `changed` at start and once per burst of board writes. `name` prints this session's
name, or nothing for one without."""
# kept watch as a seam: the hook itself starts this verb beside a background wait loop
# kept --pane as a seam: a pane module loaded before shape 4 passes it, and must read the new shape to ask for a reload
# kept --width as a seam: the same
# kept --nodes as a seam: a replay feeds the pane's reads from a file of task nodes
import contextlib
import json
import os
import pathlib
import re
import shlex
import signal
import subprocess
import sys
import time
import types

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lib"))
try:
    import policy
except Exception as e:  # a policy file swapped wrongly must stop no denial and no block
    print(f"route-event.py: lib/policy.py: {type(e).__name__}: {e}", file=sys.stderr)
    sys.modules["policy"] = policy = types.ModuleType("policy")
for name, unsaid in (("CLAIMS", ""), ("GO_ON", ""), ("EARLIER_DECISIONS", 0)):  # a cue the file lacks goes unsaid, and the answer that would hold it still comes
    vars(policy).setdefault(name, unsaid)
import agent  # noqa: E402
import board  # noqa: E402
import forecast  # noqa: E402
import model  # noqa: E402
import rules  # noqa: E402
import seats  # noqa: E402
import session  # noqa: E402
import shell  # noqa: E402

PLAYBOOKS = ROOT / "skills" / "kick-off" / "references"
WORKTREES = "/.claude/worktrees/"
SHAPE = 6  # the pane's row shape; raise it with the pane's SHAPE when a field it reads changes, since a session keeps its pane module until /reload-plugins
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
RUNS_NEXT = frozenset("if then else elif while until do ! { time noglob nocorrect".split())  # the words after one are a command of this shell
FOLDER_NAMED = re.compile(r"\$(?:(\w+)|\{(\w+)\})((?:/[\w.@%+,-]+)*/?)", re.A)  # a cd's target that is one variable and at most a plain path after it
# the commands a subagent may run after a cd into the live checkout, each only reading whatever its words, but for those `only_reads` bars
READS = frozenset("cd pwd uptime echo cat head tail grep egrep fgrep rg ls wc cut nl jq sed git".split())
GIT_READS = frozenset("log show diff status blame grep ls-files ls-tree rev-parse rev-list cat-file merge-base".split())
PRINTED = re.compile(r"(?:(?:\d+|\$|/[^/]*/)(?:,(?:\d+|\$|/[^/]*/))?p[; ]*)+")  # a `sed -n` script that only prints lines
PATH_NAMED = re.compile(r"[A-Z]{1,2}=/[\w./@%+,-]*", re.A)  # a short name no program reads from its environment
UNHEARD = re.compile(r"(?:[12&]?>>?\s*/dev/null|2>&1)(?=[\s;&|)]|$)")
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


def named_folder(target, text):
    """The absolute path the cd TARGET of the command TEXT holds: a variable TEXT sets once, by a plain `NAME=<path>` statement; None for any other."""
    found = FOLDER_NAMED.fullmatch(target)
    name = found and (found[1] or found[2])
    # a heredoc's body and a quoted word set nothing, but for the quoted value of an assignment
    text = re.sub(r"=?(?:'[^']*'|\"[^\"]*\")", lambda word: word[0] if word[0][0] == "=" else "_", HEREDOC.sub(lambda body: body[0].partition("\n")[0], text))
    if not name or len(re.findall(rf"(?<![\w$-]){name}\+?=|\bfor\s+{name}\s+in\b|\b(?:read|unset)\b[^;&|\n]*\s{name}(?!\w)", text, re.A)) != 1:
        return None
    set_to = re.search(rf"(?:^|[\s;&(]){name}=(['\"]?)(/[\w./@%+,-]*)\1(?:[ \t]*(?:[;\n]|&&)|[ \t]+#)", text, re.A)
    return set_to and set_to[2] + found[3]


def outside(path, root):
    """Whether PATH lies outside the live checkout ROOT, or in a worktree git lists under its worktrees folder, links resolved."""
    real, home = os.path.realpath(path) + "/", os.path.realpath(root)
    if not real.startswith(home + "/"):
        return True
    try:
        listed = shell.run(["git", "-C", root, "worktree", "list", "--porcelain"], capture_output=True, text=True).stdout
    except shell.NoAnswer:  # an error would let the call through
        return False
    return any(real.startswith(tree + "/") for tree in re.findall(r"^worktree (.+)$", listed, re.M) if tree.startswith(home + WORKTREES))


def live_change_directory(rows, cwd, text):
    """The live checkout's folder a `cd` or `pushd` of ROWS, the simple commands of TEXT, enters from the worktree CWD, else None; a variable or substitution may be
    it, so it counts, but for a variable `named_folder` reads as a folder elsewhere. It stops a mistake, not a command written to get past it."""
    root, inside, _ = (cwd or "").partition(WORKTREES)
    here = cwd
    for words in rows if inside else ():
        plain = True
        while words and (words[0] in RUNS_NEXT or re.fullmatch(r"builtin|command|-p+|--|\w+=.*", words[0], re.S)):
            plain = plain and words[0] not in RUNS_NEXT
            words = words[1:]
        target = next((word for word in words[1:] if not word.startswith("-")), None) if words[:1] in (["cd"], ["pushd"]) else None
        if target is None:
            continue
        if "$" in target or "`" in target:
            folder = named_folder(target, text)
            if not folder or not outside(folder, root):
                return target
            target = folder
        entered = os.path.normpath(os.path.join(here, os.path.expanduser(target)))
        here = entered if plain else here  # the shell may skip a cd in a branch or a loop
        for found in (entered, os.path.realpath(entered)):  # a `..` reads differently before and after a symlink resolves
            if (found + "/").startswith(root + "/") and not (found + "/").startswith(root + WORKTREES):
                return found
    return None


def only_reads(rows, text):
    """Whether each command of ROWS, the simple commands of TEXT, is one of READS with no option that writes a file or runs a program. What it cannot tell, such as a redirect, a
    substitution or a loop, counts as a write."""
    def plain(found):  # what the shell reads as text goes; a comment it would join to the next line, one `commands` would hide, stays a doubt
        span = found[0]
        return "`" if span[0] in "\"$`" and re.search(r"`|\$\(", span) or span[0] == "#" and span.endswith("\\") else "_"
    if re.search(r"[<>`'\"]|\$\(", UNHEARD.sub("", SPANS.sub(plain, text))):
        return False
    for name, *args in rows:
        if PATH_NAMED.fullmatch(name) and not args:
            continue
        if name == "git":
            while args[:1] and args[0] in ("-C", "--git-dir", "--no-pager"):
                args = args[1 + (args[0] != "--no-pager"):]
            if not args or args[0] not in GIT_READS or any(re.match(r"--(?:ou|op|ext)|-\w*O", word, re.A) for word in args):
                return False
        elif name == "sed":
            options, rest = {word for word in args if word.startswith("-")}, [word for word in args if not word.startswith("-")]
            scripts = [script for option, script in zip(args, args[1:]) if option == "-e"] or rest[:1]
            if not {"-n", "-nE"} & options or options - {"-n", "-E", "-nE", "-e"} or scripts[:1] != rest[:1] or not scripts or not all(PRINTED.fullmatch(script) for script in scripts):
                return False
        elif name not in READS or name == "rg" and any(word.startswith(("--pre", "--hostname-bin")) for word in args):
            return False
    return bool(rows)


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
    found = rules.newest_decisions([others, named_own, rest], policy.EARLIER_DECISIONS)
    return ["You stopped on a question. The newest decisions on the tasks it names and you hold:" if found else "You stopped on a question.", *found,
            "When one of them, a rule or an earlier answer covers this very step, go on and say which. When none does, record the question by `use-board.py comment <task> --blocked`, "
            "once, and do the work its answer does not touch. A like answer to another step, or silence, settles nothing, so a step a rule keeps for the owner still waits."]


def route(kind, event, role, me, listed, rows):
    if kind == "SessionStart":
        try:
            if role == "manager":
                data = board.heartbeat_read(me, True)
                live = data and {**session.team_live(me, listed, data["scoped"], data["feed"]), "lost": seats.lost(data["everything"], listed, shell.main_checkout())}
                gaps = data and rules.manager_gaps(me, listed, data, live, time.monotonic(), time.time(), shell.limits())
            else:
                gaps = [rules.goal_line(*held) for held in rules.goals(*board.goal_read(me))]
            if week := forecast.full():  # the heartbeat said so once, before a compaction may have dropped it
                gaps = forecast.bounded(gaps or [], role == "manager", week, time.time(), forecast.Told())
        except Exception as e:  # the role line comes whatever the gap read does
            gaps = [f"error gaps: {type(e).__name__}: {e}; the heartbeat reads them again"]
        step = ("run the teamwork:kick-off skill with the arguments of your kick-off prompt, and act on no heartbeat line before that prompt arrives"
                if role == "worker" and event.get("source") == "startup" else f"follow {PLAYBOOKS / (role + '.md')} and the files its first paragraph names")
        return {"hookSpecificOutput": {"hookEventName": kind, "additionalContext": "\n".join([f"You are {me['name']}, a teamwork {role}: {step}.", *(gaps or [])])}}
    # once, so a real wait still stops; never while background work it waits on still runs
    if kind == "Stop" and role == "worker" and not event.get("stop_hook_active") and not forecast.full() and not agent.running_work(event.get("transcript_path") or ""):  # relies on claude: `stop_hook_active`, `transcript_path`
        held, open_ones, blockers = board.goal_read(me)
        goal = [rules.goal_line(task, state) for task, state in rules.goals(held, open_ones, blockers) if state == "open"]
        return goal and {"decision": "block", "reason": "\n".join(["Your goal still waits on you:", *goal, *earlier_decisions(event.get("last_assistant_message"), held),  # relies on claude: `last_assistant_message`
                                                                  policy.GO_ON])}
    if kind in ("UserPromptSubmit", "PostToolUse"):
        return {"hookSpecificOutput": {"hookEventName": kind, "additionalContext": policy.CLAIMS}}
    # it only denies, so every other call keeps the person's prompt and the classifier
    text = (event.get("tool_input") or {}).get("command") or ""
    entered = role == "worker" and live_change_directory(rows, event.get("cwd"), text)
    if entered and event.get("agent_id") and only_reads(rows, text):  # a subagent's cd ends with its call, where the worker's own stays for the next one
        entered = None
    reason = (f"This cd enters {entered}, which is or may be in the live checkout every session loads, so an edit there lands outside your worktree; nothing in this command ran; "
              "run it again without that cd: a plugin script takes `--repository <folder>` to act on another checkout, git takes `git -C <folder>`, and a file is read by its path."
              + (" For a folder elsewhere, set the variable to the whole path, or write the path itself." if "$" in entered else "")
              + (" A subagent's call passes when each of its other commands is a plain read, such as `cat`, `sed -n 1,9p`, `grep`, `ls` or `git log`, with no redirect, substitution or loop." if event.get("agent_id") else "") if entered else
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
    if kind == "PostToolUse" and event.get("tool_name") == "Bash":  # any session, since an orphan wait outlives whoever started it
        keep_watch(event)
        return 0
    claim = brings_claim(kind, event)
    shell.ceiling = 3 if claim else 10  # hooks.json gives this hook 30 s, so a hung call must end well inside it, and sooner where a person waits on their prompt
    if kind == "PreToolUse" and event.get("tool_name") == "SendMessage":
        if missing := board.missing_records(tool_input.get("message") or ""):
            reason = (f"The message was not sent: its board holds no {' and no '.join(missing)}. Write the record first, read the url the write prints, and send that url in a later call, "
                      "since a call sent beside the write may name a record the board refused.")
            print(json.dumps({"hookSpecificOutput": {"hookEventName": kind, "permissionDecision": "deny", "permissionDecisionReason": reason}}))
        return 0
    rows = commands(tool_input.get("command") or "") if kind == "PreToolUse" else []
    if kind == "SessionStart":  # a host that restores the session resumes it without `--name`
        agent.keep_started(event.get("session_id"), event.get("source"))
    if kind == "SessionStart" and (missing := next(filter(None, map(shell.missing, session.NEEDS)), None)):
        print(json.dumps({"systemMessage": missing}))
    elif kind in ("SessionStart", "Stop") or claim or writes_github_issue(rows) or live_change_directory(rows, event.get("cwd"), (event.get("tool_input") or {}).get("command") or ""):  # other Bash calls pass fast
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
    return 0


def keep_watch(event):
    """Start `watch` beside the background wait loop that EVENT says has started, apart from this hook, which ends at once. The call itself runs as written: one a hook rewrites costs
    the other calls of its response the verdict auto mode had on them."""
    command, output, owner = event["tool_input"].get("command") or "", (event.get("tool_response") or {}).get("backgroundOutputPath"), os.environ.get("CLAUDE_PID", "")  # relies on claude: `tool_response`, `backgroundOutputPath`
    if output and owner.isdigit() and WAIT_LOOP.search(command):
        # its roots: the folder it runs in and the folder holding each absolute path it names, as they are now; a named path may come or go, so it is no root
        roots = {event["cwd"]} | {str(path.parent) for path in map(pathlib.Path, re.findall(r"(?<![\w.$}-])/[^\s'\"`;|&<>(){}$*?]+", command)) if path.parent.is_dir()}
        subprocess.Popen([BARE_PYTHON, str(pathlib.Path(__file__).resolve()), "watch", output, owner, *sorted(roots)], start_new_session=True,
                         cwd="/", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def alive(send, number):
    """Whether the process, or with `os.killpg` the group, NUMBER still runs."""
    try:
        send(number, 0)
    except OSError as e:  # a process of another user still lives
        return isinstance(e, PermissionError)
    return True


def watch(options):
    # Claude Code runs a background call as a process group of its own that writes to its output file; whoever only reads that file, as the session or a `tail -f` may, is no part of the loop
    groups, group = set(), None
    for line in shell.run(["lsof", "-Fgfa", options.output], capture_output=True, text=True).stdout.splitlines():
        group = int(line[1:]) if line[0] == "g" else group
        groups |= {group} if line in ("aw", "au") else set()
    with contextlib.suppress(OSError):
        groups.discard(os.getpgid(options.owner))
    missing = {}
    while groups := {group for group in groups if alive(os.killpg, group)}:
        time.sleep(1)
        now = time.monotonic()
        missing = {root: None if os.path.exists(root) else missing.get(root) or now for root in options.folder}
        gone = [root for root, since in missing.items() if since is not None and now - since >= GRACE]
        why = f"its session's process {options.owner} is gone" if not alive(os.kill, options.owner) else f"{gone[0]} is gone" if gone else None
        if why:
            try:
                with open(options.output, "a") as told:  # what the session reads when it hears of the end
                    told.write(f"route-event watch: ended this wait loop, since {why}, so nothing can still want what it waits for\n")
            except OSError:  # its folder went too, and with it whoever would read it
                pass
            for group in groups:
                if alive(os.killpg, group):
                    os.killpg(group, signal.SIGTERM)
            return


def forecast_rows(shown):
    """The pane's line for the week and, by goal of the nodes SHOWN, the end of its summary line, read from the whole board, since a goal may wait on another folder's; a forecast that fails says so in the first and never costs the board."""
    now, week = time.time(), forecast.kept_week()
    try:
        found, past = board.forecasts(board.tree(None), now, shown)
        percent, share = forecast.week_share(found, past, week, now)
        return {"week": forecast.week_words(week, now, share), "likely": {goal: said for goal, one in found.items() if goal and (said := forecast.goal_words(one, percent, now))}}
    except Exception as e:
        return {"week": f"No forecast is shown: {e!r}", "likely": {}}


def rows(options):
    nodes = json.loads(pathlib.Path(options.nodes).read_text()) if options.nodes else None
    if nodes is None and options.project is None:
        shell.refuse(__doc__, "route-event.py: rows: missing <project> or --nodes <file>")
    read = board.tree(None, nodes) if nodes is not None else board.tree(options.project if board.scoped(options.project) else None)
    if read is None:
        sys.exit("route-event.py: the git board read failed, so no board is shown")
    live = session.live_names()
    if options.json:
        choices = board.lone_choices(options.project if board.scoped(options.project) else None) if nodes is None else \
            model.lone_choices([comment for node in nodes for comment in node["comments"]["nodes"]])
        print(json.dumps({"shape": SHAPE, "read": time.strftime("%H:%M"), "listed": live is not None, "tasks": rules.grouped(read, live),
                          "choices": rules.choice_rows(choices, time.time()), **(forecast_rows(read) if nodes is None else {"week": "", "likely": {}})}))
    else:
        print("\n".join(rules.layout(rules.tree(read, live))))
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


def name(_options):
    if found := session.own()[1].get("name"):
        print(found)


def number(text):
    if not text.isdigit():
        raise ValueError("is no number")
    return int(text)


if __name__ == "__main__":
    if not sys.argv[1:]:
        sys.exit(hook())
    shell.command(__doc__, {"watch": (watch, "<output> <owner> <folder>+"), "rows": (rows, "<project>? --nodes= --json --pane --width="), "wait": (wait, ""), "name": (name, "")},
                  types={"width": number, "owner": number})  # with no `require_values`, since a session's wait loop and its pane go on past a broken policy file
