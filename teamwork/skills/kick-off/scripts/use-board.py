#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Do one board operation: read or write a task, print what is open, or read the board's past to recall earlier work or estimate a time.

usage: use-board.py read <task> [--as worker|judge] [--full] [--body | --since <k>]
usage: use-board.py comment <task>... (--blocked [<question>] | --reported [<line>]) [--text <file>] [--asks owner --option <answer>...] [--again <url>]
usage: use-board.py decide (<task>... | --every-root) --decision <sentence> [--text <file>] [--by owner --owner-said <file> [--typed-in <session>]] [--judge-note <file>] [--supersedes <url>] [--answers <url>] [--holders <names>] [--tier "<tier>: <reason>"] [--live-runs <n>] [--undo <way back> --wrong-if <sign>]
usage: use-board.py hold <task> --holders <names>
usage: use-board.py depend <task> --depends "<number> <number>"
usage: use-board.py file --title <title> --body <file> [--scope <folder> | --parent <task>] [--depends "<number> <number>"]
usage: use-board.py edit <task> --body <file> --reason <what changed> --base <body sha>
usage: use-board.py title <task> --title <title>
usage: use-board.py resolve <task> --summary <line> [--text <file>] [--not-planned]
usage: use-board.py reopen <task>
usage: use-board.py recall [<words>...] [--path <file>]...
usage: use-board.py additions <task>
usage: use-board.py status
usage: use-board.py scope [<manager-name>]
usage: use-board.py estimate [<task>...]

`--repository <folder>` on any verb names the checkout whose board it acts on, a relative file read from it. `<task>` is a number, `#n` or this board's url; `<names>` and `<numbers>` split by spaces, `""` for none.
A write prints its url; a refused one posts nothing, exits 2 and names the fix by references/task-grammar.md. The script writes each keyword line, so `--text` holds only what follows it.
`read --since <k>` prints only the records after `comment-<k>`, `<k>` a number or that record's url.
`comment --blocked` or `comment --reported` with no words takes its line from the first line of `--text`.
`comment` or `decide` on several tasks, or `decide --every-root` on the open roots of the manager's folder, posts on all or none. Each holder's heartbeat prints the record, a decision also to the holders of the parts below; a `tell <name>` line names a holder with no heartbeat, the only one to message.
`decide --tier` records the tier a worker of the task runs at, for `use-session.py start`, with the reason that answers the test of references/policy-manager.md; it goes up one tier at a time.
`decide --undo` with `--wrong-if` records a choice made alone in place of a question to the owner, by **Alone** of references/asking.md: one line on how to go back, one on what would show it wrong. The pane shows it, and the last judge of its goal looks back on it.
`decide --typed-in` names the session, by name or id, of the manager or worker where the owner typed or picked the words, when it is not this one; its transcript is held to the same test.
`resolve --not-planned` names each open task that waits on what it stopped, with the call that frees it.
`file` puts a task in `--scope`, in the parent's folder with `--parent`, else in the manager's project folder or the root; numbers are unique across the repository, and `read` opens a url without `teamwork/store.git/` too. It also names, on stderr, the open tasks already on a code file the new criteria cover, where a small ask goes by `decide`.
`status` prints the open tasks, in a manager's session its project's alone, as a tree, each under the last task it waits on; then the live workers. A clone, fetch or push leaves the board behind: `status` elsewhere needs `refs/teamwork-blackboard` of `<git common dir>/teamwork/store.git` pushed to a remote's `refs/boards/teamwork` and fetched back into a bare `store.git`.
`recall` prints the 10 earlier tasks most related to the words and to each path's history, best first, with their first records.
`additions` prints the owner's decisions no body edit folded in yet, and the body sha.
`scope` prints the folder a manager's roots are filed in, this session's with no name.
`estimate` prints, for the goal of each task or for every open one, when it likely ends, its share of the week and what holds it, from what like tasks of the last {DAYS} days took, then how often such ranges held.
`file`, `edit`, `title` and `decide` refuse a write that breaks a plain words cap: a `--title` holds at most {TITLE_CHARS} characters; a body's first paragraph, a `--decision` and a criterion name at most {SENTENCE_WORDS} words and {SENTENCE_BREAKS} `,`, `;` or `:`, a criterion name at least {SENTENCE_MIN_WORDS} words; none names a task by its `#n`."""
import collections
import difflib
import math
import os
import pathlib
import re
import shlex
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import agent  # noqa: E402
import board  # noqa: E402
import forecast  # noqa: E402
import landing  # noqa: E402
import model  # noqa: E402
import policy  # noqa: E402
import rules  # noqa: E402
import session  # noqa: E402
import shell  # noqa: E402

shell.require_values()
__doc__ = __doc__.format(TITLE_CHARS=policy.TITLE_CHARS, SENTENCE_WORDS=policy.SENTENCE_WORDS, SENTENCE_BREAKS=policy.SENTENCE_BREAKS, SENTENCE_MIN_WORDS=policy.SENTENCE_MIN_WORDS, DAYS=policy.FORECAST["days"])  # the caps the write path refuses by
LINE_OPTIONS = {model.ASK: "--blocked", model.INFORM: "--reported", model.ANSWER: "--decision"}
STOP = set("a an and as at be by for from in into is it its no not of on or the to with".split())
# work continues what was filed just before it: a score grows up to 9x, halving per 5 tasks filed since; tuned on 30 past tasks against those each cites
RECENT_GAIN, RECENT_HALF_LIFE, PATH_WEIGHT, TOP = 8, 5, 3.0, 10


def refuse(verb, found):
    if found:
        raise model.Refused(f"nothing posted, the {verb} has defects:\n- " + "\n- ".join(found) + f"\nthe grammar is {board.GRAMMAR}")


def warn(found):
    if found:
        print("use-board: posted, with advice to weigh:\n- " + "\n- ".join(found), file=sys.stderr)


def composed(verb, keyword, line, option, path):
    """`KEYWORD: LINE`, then the text of PATH; a bare LINE is the text's first line, without KEYWORD. The line `run-criteria.py run` opens its table with, which carries the keyword, is
    said once with a LINE that opens the same, the longer one, and stays in the text without its keyword beside any other LINE."""
    rest = pathlib.Path(path).read_text() if path else ""
    if not (line or "").strip() and rest.strip() and model.keyword(rest.lstrip("\n")) in (None, keyword):
        first, _, rest = rest.lstrip("\n").partition("\n")
        line = first.split(":", 1)[1] if model.keyword(first) else first
    elif rest.lstrip("\n").startswith(f"{keyword}: {model.CRITERIA_REPORT}"):
        rest = rest.lstrip("\n").removeprefix(f"{keyword}: ")
        first, _, after = rest.partition("\n")
        if first.startswith(line.strip()) or line.strip().startswith(first):
            line, rest = max(line.strip(), first, key=len), after
    found = [] if (line or "").strip() and "\n" not in line.strip() else [f"`{option}` takes one line that is not empty, or bare with its line first in `--text <file>`"]
    if os.path.isabs(given := (line or "").strip()) and os.path.isfile(given):
        found.append(f"`{option}` takes the line itself, not a file's path; pass the line as `{option} '<line>'` and the file as `--text {shlex.quote(given)}`")
    if model.keyword(rest):
        found.append(f"{path} opens `{model.keyword(rest)}:`, a keyword line the script writes itself; pass its words as "
                     f"`{LINE_OPTIONS[model.keyword(rest)] if verb == 'comment' else option} '<line>'` and keep only what follows it in the file")
    refuse(verb, found)
    return f"{keyword}: {line.strip()}" + (f"\n\n{rest.lstrip(chr(10))}" if rest.strip() else "\n")


def numbers(words):
    return [board.task_number(word) for word in words.split()]


def task_of(number):
    if (found := board.fresh(number, comments=False)) is None:
        raise LookupError(f"no task #{number} on this board")
    return found


def url_of(number):
    return task_of(number)["url"]


def read(options):
    role = options.as_
    if options.body:
        if role or options.full or options.since is not None:
            raise model.Refused("`--body` prints the stored body alone; drop `--as`, `--full` and `--since`")
        sys.stdout.write(board.body(options.task))
        return 0
    hidden = role == "worker" or role is None and board.writer().role == "worker"  # a worker's judge runs in its session, so only `--as judge` shows the notes
    if options.since is not None:
        task = board.fresh(options.task)
        if task is None:
            raise LookupError(f"no task #{options.task} on this board")
        later = [comment for comment in task["comments"] if model.comment_number(comment["url"]) > options.since]
        print(f"#{task['number']} {task['title']}\nstate: {task['state']}\nrecords after comment-{options.since}: {len(later)}")
        return print_comments(later, role, hidden, options.full)
    tasks = model.read_tree(options.task, board.fresh)
    task = tasks[options.task]
    state = model.status(task, board.blockers(task["number"]), session.live_names(),
                         [bool(board.blockers(part)) for part in model.parts(task["body"]) if tasks.get(part, {}).get("state") == "open"])
    print(f"#{task['number']} {task['title']}\nstate: {task['state']}{', ' + state.waits if task['state'] == 'open' else ''}\n"
          f"holders: {' '.join(state.holders or [])}{' (was ' + ' '.join(state.was) + ')' if state.was else ''}\nscope: {task['scope'] or '(repository root)'}\n"
          f"labels: {', '.join(task['labels'])}\nparent: {task['parent']}\ndepends: {' '.join(f'#{number}' for number in task['depends'])}\n"
          f"body sha: {board.body_sha(task['body'])}\n\n{task['body']}\n")
    print("\n".join(model.binding_lines(task["number"], tasks, asked=role != "judge")))
    return print_comments(task["comments"], role, hidden, options.full)


def print_comments(comments, role, hidden, full):
    for comment in comments:
        if role == "judge" and comment["kind"] == "question":
            continue
        text, note = model.shown(comment), comment["fields"].get("judge_note")
        if note and not hidden:
            said = text.rstrip("\n")
            text = f"{said}\n\nJudge note: {note}{text[len(said):]}"
        if not full:
            text = model.DIFF.sub(lambda found: f"(a diff of {found.group(2).count(chr(10))} lines, which `read --full` prints)", text)
        said = "; ".join(key.replace("_", " ") + (f": {' '.join(value) if isinstance(value, list) else value}" if value is not True else "")
                         for key, value in comment["fields"].items() if key not in ("decision", "options", "judge_note"))
        offered = "".join(f"\n{place}. {option}" for place, option in enumerate(comment["fields"].get("options", []), 1))
        print(f"\n--- {comment['url']}{' (' + said + ')' if said else ''}\n{text}{offered}")
    return 0


def holders_of(numbers, below):
    """The holders of the open tasks NUMBERS, with BELOW of their open parts too."""
    holders, pending = set(), list(numbers)
    while pending:
        found = board.fresh(pending.pop())  # the first read of a call, before which the board holds no task
        if found and found["state"] == "open":
            holders |= set(model.status(found).holders or ())
            pending += model.parts(found["body"]) if below else []
    return holders


def tell_unheard(holders):
    """Names on stderr each live one of HOLDERS that no heartbeat wakes, since the record alone reaches every other."""
    try:
        listed, me = session.sessions()
    except RuntimeError:  # the record is posted, so a herdr that never answers must not make the write look failed
        return
    live = {one["name"]: (one.get("agent_session") or {}).get("value") for one in listed if one.get("name") in holders and one.get("name") != me.get("name")}
    deaf = set(agent.without_heartbeat(live.values())) if live else ()
    for name in sorted(name for name, session_id in live.items() if session_id in deaf):
        print(f"tell {name}: no heartbeat runs in its session, so it does not see this record; message it the url", file=sys.stderr)


def one_task(verb, options, *flags):
    """Refuses each of FLAGS given with several tasks, since it names a record or a holder of one."""
    refuse(verb, [f"`--{flag.replace('_', '-')}` fits one task, not several" for flag in flags if getattr(options, flag) is not None and len(options.task) > 1])


def comment(options):
    options.task = list(dict.fromkeys(options.task))
    one_task("comment", options, "again")
    asking = options.blocked is not None
    if asking == (options.reported is not None):
        raise model.Refused("give one of `--blocked '<question>'` or `--reported '<line>'`")
    text = composed("comment", *((model.ASK, options.blocked, "--blocked") if asking else (model.INFORM, options.reported, "--reported")), options.text)
    found = [] if asking or not (options.asks or options.option or options.again) else ["`--asks`, `--option` and `--again` go only on a question, `--blocked '<question>'`"]
    line = text.partition(": ")[2]  # as posted, since `--text` may carry it
    if not asking and line.startswith(model.MIDWAY.rstrip()) and not model.MIDWAY_LINE.match(line):
        found.append(f"a look midway opens `{model.MIDWAY}`, one of `{model.GO_ON}`, `pivot`, `split` or `stop`, then `; ` and why, so another session reads what you chose")
    if options.asks and len(options.option) < 2:
        found.append("a question to the owner offers two answers or more, each as `--option '<answer>'`, since the owner answers with a number")
    if options.again is not None:
        asked = {link for question in model.questions(model.read_tree(options.task[0], board.fresh)[options.task[0]]) for link in question["links"]}
        if model.stored(options.again) not in asked:
            found.append(f"`--again` names {options.again}, which is no question on #{options.task[0]}; give the url of the question this one repeats")
    refuse("comment", found + board.defects("comment", text))
    fields = {**({"asks": "owner"} if options.asks else {}), **({"options": options.option} if options.option else {}), **({"again": options.again} if options.again else {})}
    print("\n".join(board.atomic(lambda: [board.comment(number, text, fields) for number in options.task])))
    tell_unheard(holders_of(options.task, below=False))
    return 0


def open_roots():
    """The open roots of a manager's own folder, or of every folder for a manager that has none; a parked one too, since a part below it may still be held."""
    name = (session.own_name() or "").removesuffix("-next")
    if model.role_of(name) != model.Role.MANAGER:
        raise model.Refused("`--every-root` is a manager's: name the tasks")
    return [task["number"] for task in board.tasks("open", model.project(name) if board.scoped(model.project(name)) else None) if task["parent"] is None]


def named(holders):
    """The names in the option HOLDERS; `none` is no worker's name, and stored as one it shows the task as held."""
    if "none" in holders.split():
        raise model.Refused("`none` names no worker: `--holders \"\"` takes every holder off")
    return holders.split()


def decide(options):
    if options.every_root == bool(options.task):
        raise model.Refused("name the tasks the decision binds, or give `--every-root` and none")
    options.task = list(dict.fromkeys(options.task or open_roots()))
    if not options.task:
        raise model.Refused("no root is open, so nothing was posted")
    one_task("decide", options, "supersedes", "answers", "holders", "live_runs", "tier", "undo")
    said = composed("decide", model.ANSWER, options.decision, "--decision", options.text)
    if options.owner_said:  # the owner's words as `>` lines after the keyword line
        head, _, rest = said.partition("\n")
        said = f"{head}\n\n" + rules.quoted(pathlib.Path(options.owner_said).read_text()) + (rest if rest.strip() else "")
    typed_in = None
    if options.typed_in:
        called = agent.sessions_called(options.typed_in)
        typed_in = next((each for each in called if rules.all_typed(rules.quotes(said), agent.typed_elsewhere(each))), called[0])
        said = said.rstrip("\n") + f"\n\nTyped in the session {typed_in}{f' ({options.typed_in})' if typed_in != options.typed_in else ''}.\n"
    by = options.by or board.writer().name
    found = board.defects("decide", said) + ([] if not options.owner_said or options.by else ["`--owner-said` quotes the owner, so it goes only with `--by owner`"])
    found += ["`--typed-in` names where the owner typed what `--owner-said` quotes, so it goes only with that"] if options.typed_in and not options.owner_said else []
    found += [] if by else ["no session name tells who decides: decide from a team session, started or renamed as its name"]
    if options.undo is not None or options.wrong_if is not None:
        found += [f"`{flag}` takes one line that is not empty, beside the other of `--undo` and `--wrong-if`" for flag, value in (("--undo", options.undo), ("--wrong-if", options.wrong_if))
                  if not (value or "").strip() or "\n" in value.strip()]
        found += ["`--undo` and `--wrong-if` mark a choice the team made alone, never the owner's own"] if options.by == "owner" else []
    if options.tier:
        if (task := board.fresh(options.task[0])) is None:
            raise LookupError(f"no task #{options.task[0]} on this board")
        found += rules.tier_refusals(options.tier, model.tier(task), agent.tier_test())
    refuse("decide", found)
    fields = {"decision": options.decision.strip(), "by": by, **({"typed_in": typed_in} if typed_in else {}), **({"supersedes": options.supersedes} if options.supersedes else {}), **({"answers": [options.answers]} if options.answers else {}),
              **({"judge_note": pathlib.Path(options.judge_note).read_text().strip()} if options.judge_note else {}),
              **({"holders": named(options.holders)} if options.holders is not None else {}), **({"live_runs": options.live_runs} if options.live_runs is not None else {}),
              **({"tier": options.tier.strip()} if options.tier else {}), **({"undo": options.undo.strip(), "wrong_if": options.wrong_if.strip()} if options.undo else {})}
    before = holders_of(options.task, below=True)  # one this decision takes the task from hears of it too
    # inside the board's swap, so a write raced past them is checked again on the board it lands on
    print("\n".join(board.atomic(lambda: [board.comment(number, said, fields, lambda: refuse("decide", ([] if options.holders is None else board.park_refusals(number, options.holders.split(), by))
                                                                                                 + model.decision_refusals(number, fields, model.read_tree(number, board.fresh))))
                                           for number in options.task])))
    tell_unheard(before | holders_of(options.task, below=True))
    if options.answers:
        task, live = board.fresh(options.task[0]), session.live_names()
        asker = next(question["ask"]["author"] for question in model.questions(task) if model.stored(options.answers) in question["links"])
        if live is not None and not any(model.same_name(asker, name) for name in live) and not model.status(task).parked:  # a worker closed for a long wait, so its manager starts a fresh one
            print(f"start #{options.task[0]}: its asker {asker} is closed, so `start` a fresh worker named {asker} on {task['url']}, whose first read shows this answer and its last report")
    return 0


def hold(options):
    names = named(options.holders)
    print(board.comment(options.task, f"{model.ANSWER}: {' and '.join(names)} hold{'s' * (len(names) == 1)} this." if names else f"{model.ANSWER}: no one holds this.", {"holders": names},
                        lambda: refuse("hold", board.park_refusals(options.task, options.holders.split(), None))))
    return 0


def hold_new_parts(task, parts):
    """A part nobody holds yet is held by the session that named it when that session holds TASK, so the heartbeat never calls it unrouted."""
    me = session.own_name()
    if me and me in (model.status(board.fresh(task)).holders or []):
        for part in parts:
            if (record := board.fresh(part)) and record["state"] == "open" and not model.holder_values(record):
                board.comment(part, f"{model.ANSWER}: {me} holds this.", {"holders": [me]})


def body_diff(line, old, new):
    """LINE, then the unified diff from OLD to NEW in a fence, split at newlines alone, which str.splitlines is not."""
    old_lines, new_lines = (re.findall(r"[^\n]*\n|[^\n]+", text) for text in (old, new))
    diff = "".join(piece if piece.endswith("\n") else piece + "\n\\ No newline at end of file\n" for piece in difflib.unified_diff(old_lines, new_lines, "body", "body"))
    fence = "`" * max([3] + [len(run) + 1 for run in re.findall(r"`+", diff)])
    return f"{line}\n\n{fence}diff\n{diff}{fence}\n"


def file(options):
    text = pathlib.Path(options.body).read_text()
    refuse("file", board.defects("file", text) + board.defects("title", options.title) + rules.body_refusals(text)
           + (["`--parent` files in the parent's folder, so `--scope` goes"] if options.parent is not None and options.scope is not None else []))
    depends = options.depends or []
    if options.parent is None:
        number = board.file(options.title, text, scope=options.scope, depends=depends)
    else:
        def land():  # the part and its `[task]` line in the parent's body, one commit
            found = board.fresh(options.parent, comments=False)
            if found is None:
                raise LookupError(f"`--parent` names #{options.parent}, which the board does not hold")
            number = board.file(options.title, text, scope=found["scope"], depends=depends)
            blanked = re.sub(r"^(`{3,}|~{3,}).*?^\1", lambda block: re.sub(r"[^\n]", " ", block.group(0)), found["body"], flags=re.M | re.S)  # a fenced line is no item
            section = re.search(r"^## Definition of done\n(.*?)(?=^## |\Z)", blanked, re.M | re.S)
            line = f"{len(model.ITEM.findall(section.group())) + 1 if section else 1}. [task] #{number} {options.title}"
            if section:
                kept = found["body"][section.start(1):section.end()]
                new = found["body"][:section.start(1)] + kept.rstrip("\n") + "\n" + line + (kept[len(kept.rstrip("\n")):] or "\n") + found["body"][section.end():]
            else:
                new = found["body"].rstrip("\n") + f"\n\n## Definition of done\n{line}\n"
            board.comment(options.parent, body_diff(f"{model.ANSWER}: files #{number} as a part", found["body"], new))
            board.edit(options.parent, new)
            return number
        number = board.atomic(land)
        hold_new_parts(options.parent, [number])
    print(url_of(number))
    if options.parent is not None and model.parts(above := board.fresh(options.parent, comments=False)["body"]) == [number] and not model.criteria(above):
        print(f"#{options.parent} closes by itself with its last part, and this is its only one: file every other part its words ask for before this one closes", file=sys.stderr)
    files = rules.task_files({"body": text})
    others = {task["number"]: task for task in (board.open_tasks() or [] if files else []) if task["number"] not in (number, options.parent)}
    warn(rules.body_refusals(text, warned=True, scripts=board.script_text) + rules.file_owners(files, others, landing.unlanded() if files else []))
    return 0


def edit(options):
    """Posts `DECIDED: <reason>` with the diff from the stored body, then stores the new one, both or neither."""
    task, new = options.task, pathlib.Path(options.body).read_text()
    refuse("edit", board.defects("reason", options.reason))
    if re.match(r"--- .*\n\+\+\+ .*\n@@ ", new):
        raise LookupError(f"{options.body} is a diff, so nothing was posted or changed: hand the whole new body, which `read {task} --body` prints to start from")
    added, before = [], []

    def land():  # read again on each try, so --base holds against a write that won the race
        old = board.body(task).replace("\r\n", "\n")  # the web editor saves CRLF
        if board.body_sha(old) != options.base:
            raise model.Refused(f"#{task}'s body changed since you read it (its body sha is {board.body_sha(old)}, not `--base {options.base}`), so nothing was posted or "
                                "changed: read it again and make the new body from that one")
        if new.strip() == old.strip():
            raise LookupError(f"{options.body} is #{task}'s body as it stands, so nothing was posted or changed")
        refuse("edit", board.defects("edit-body", new, old) + rules.body_refusals(new, old))  # a defect the old body held does not block its fix
        url = board.comment(task, body_diff(f"{model.ANSWER}: {options.reason.strip()}", old, new))
        board.edit(task, new, join=True)  # which checks the links, once a new part waits on this task no more; a refusal there drops the comment too
        added[:], before[:] = [part for part in model.parts(new) if part not in model.parts(old)], [old]
        return url

    url = board.atomic(land)
    warn(rules.body_refusals(new, before[0], warned=True, scripts=board.script_text))
    hold_new_parts(task, added)
    print(f"{url}\nuse-board: #{task}'s body is the new one, and its new comment holds the diff")
    return 0


def depend(options):
    print(board.depend(options.task, options.depends))
    return 0


def resolve(options):
    text = composed("resolve", model.INFORM, options.summary, "--summary", options.text)
    refuse("resolve", board.defects("resolve", text))
    before = {task["number"] for task in board.tasks("open")} if options.not_planned else set()
    board.resolve(options.task, text, not options.not_planned)
    print(url_of(options.task))
    stopped = before - {task["number"] for task in board.tasks("open")} if options.not_planned else set()
    for task in board.waiters(stopped):  # a stopped task is never completed, so what waits on it would wait for good
        print(f"#{task['number']} {task['title']} waits on what this stopped, for good: free it by `{board.freeing(task, stopped)}`, or stop it")
    return 0


def title(options):
    refuse("title", board.defects("title", options.title))
    board.retitle(options.task, options.title)
    print(url_of(options.task))
    return 0


def reopen(options):
    board.reopen(options.task)
    print(url_of(options.task))
    return 0


def words(text):
    return [re.sub(r"(ing|ed|es|s)$", "", word) if len(word) > 4 else word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOP and len(word) > 1]


def recall(options):
    """BM25 of the words over each task's title (thrice), body and comments, plus each path's commits citing a task, weighted most at both ends of its history."""
    items = {task["number"]: task for task in board.tasks("all")}
    docs = {number: collections.Counter(words(" ".join([task["title"]] * 3 + [task["body"], *map(model.shown, task["comments"])]))) for number, task in items.items()}
    size = {number: sum(counts.values()) for number, counts in docs.items()}
    mean, frequency = sum(size.values()) / max(len(docs), 1), collections.Counter(word for counts in docs.values() for word in counts)
    scores = collections.Counter()
    for number, counts in docs.items():
        for word in set(words(" ".join(options.words))):
            if counts[word]:
                scores[number] += math.log(1 + (len(docs) - frequency[word] + .5) / (frequency[word] + .5)) * counts[word] * 2.2 / (counts[word] + 1.2 * (.25 + .75 * size[number] / mean))
    for path in options.path:
        subjects = shell.run(["git", "log", "--follow", "--format=%s", "--", path], capture_output=True, text=True, check=True).stdout.splitlines()
        for rank, subject in enumerate(subjects):
            for number in map(int, re.findall(r"\((?:#|task )(\d+)\)", subject)):
                scores[number] += PATH_WEIGHT / (1 + min(rank, len(subjects) - 1 - rank))
    newest = max(items, default=1)
    ranked = sorted((number for number in scores if number in items), key=lambda number: -scores[number] * (1 + RECENT_GAIN * .5 ** ((newest - number) / RECENT_HALF_LIFE)))[:TOP]
    for number in ranked:
        task = items[number]
        print(f"#{number} {'parent' if model.parts(task['body']) else 'task'} {task['state']}: {task['title']}")
        print("".join([f"  {model.shown(comment).strip().splitlines()[0][:160]}\n" for comment in task["comments"] if comment["kind"] != "note"][:3]), end="")
    if not ranked:
        print("No earlier task matches; widen the words or name a path.")
    return 0


def additions(options):
    tasks = model.read_tree(options.task, board.fresh)
    task = tasks[options.task]
    edits = [model.shown(comment).lstrip().split("\n", 1)[0] for comment in task["comments"] if "```diff" in comment["text"]]
    folded = {model.stored(found) for line in edits for found in re.findall(r"git\+file://.*?#comment-\d+(?!\d)", line)}
    added = [one for one in model.binding(options.task, tasks) if one["task"] == options.task and one["role"] == "owner" and model.stored(one["url"]) not in folded]
    sha = board.body_sha(task["body"])
    print(f"#{options.task} body sha: {sha}\nowner additions not in the body: {len(added)}")
    print("".join(f"- {one['decision']} ({one['url']})\n" for one in added), end="")
    if added:
        print(f'fold them in one edit: use-board.py edit {options.task} --body <file> --reason "folds {" ".join(one["url"] for one in added)}" --base {sha}')
    return 0


def status(_options):
    name = session.own_name() or ""
    project = model.project(name) if model.role_of(name) == model.Role.MANAGER else ""
    listed = board.tasks("open", project if board.scoped(project) else None)  # a project with no folder, the root's, reads every folder
    found, live, under = {task["number"]: task for task in listed}, session.live_names(), collections.defaultdict(list)
    for number, task in sorted(found.items()):
        waits = [on for on in task["depends"] if on in found]
        under[waits[-1] if waits else None].append(number)

    def show(number, parent, indent):
        task = found[number]
        state = model.status(task, live=live)
        holders = [held for held in state.holders or () if held != model.PARK_HOLDER]
        gone = [held for held in state.was if held != model.PARK_HOLDER]
        notes = (["parked"] if state.parked else []) + (["asks the owner"] if state.wait == model.Wait.OWNER else [])
        other = [f"#{on}" for on in task["depends"] if on in found and on != parent]
        # a dependency outside the tree still blocks unless it was completed
        outside = [f"#{on}" for on in task["depends"] if on not in found and board.meta(on)["state"] != "completed"]  # `meta` reads no ref again
        notes += ([f"also after {' '.join(other)}"] if other else []) + ([f"blocked by unlisted {' '.join(outside)}"] if outside else [])
        print(f"{'  ' * indent}- #{number} {task['title']} (holder: {' '.join(holders) or 'none'}{', was ' + ' '.join(gone) if gone else ''})"
              + "".join(f" [{note}]" for note in notes))
        for child in under[number]:
            show(child, number, indent + 1)

    print(f"Open tasks: {len(found)}. A task sits under the last task it waits on, so a top line waits on no listed task.")
    for number in under[None]:
        show(number, None, 0)
    print(f"Live workers on this machine: {'unknown, herdr gave no list' if live is None else ' '.join(sorted(name for name in live if model.role_of(name) == model.Role.WORKER)) or 'none'}")
    return 0


def scope(options):
    name = session.own_name() or "" if options.manager_name is None else options.manager_name
    if model.role_of(name) != model.Role.MANAGER or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", model.project(name)) or len(model.project(name)) > 22:
        raise model.Refused(f"{name!r} is no `<project>-manager` name" + (", so this session has no manager name" if options.manager_name is None else ""))
    print(board.scoped(model.project(name)))
    return 0


def estimate(options):
    now, week = time.time(), forecast.kept_week()
    nodes = {node["number"]: node for node in board.tree(None)}
    found, past = board.forecasts(nodes.values(), now)
    goals = dict.fromkeys(goal_of(nodes, task_of(number)["number"]) for number in options.task) or [goal for goal in found if goal]
    percent, share = forecast.week_share(found, past, week, now)
    print(forecast.week_words(week, now, share))
    for goal in goals:
        one = found[goal]
        said = [f"{one.hours[0]:.1f} to {one.hours[1]:.1f} hours from now, {forecast.finish_words(one.hours, now)}" if one.hours else "no end told"]
        said += [f"{forecast.share_words(one.dollars, percent)} of the week" if percent else "its share of the week is unknown"] if one.dollars else ["no cost told"]
        print(f"#{goal} {nodes[goal]['title']}: {'; '.join(said)}; {held_by(nodes, one)}")
    for stage, waited in forecast.STAGES.items():
        held, tried = forecast.held_rate(past, stage)
        print(f"from its {waited} on: {held} of {tried} past ranges held the true hours" if tried else f"from its {waited} on: too few past tasks to tell")
    print("An estimate from past tasks, never a promise. A task no worker holds counts from now, or once what it waits on ends, so its wait for a worker is left out. A share counts the workers' own sessions, not managers, other projects or work of several tasks at once, so it can be too low or counted twice.")
    return 0


def goal_of(nodes, number):
    """The open root above the open task NUMBER."""
    if number not in nodes:
        raise LookupError(f"#{number} is closed, so nothing of it is left to estimate")
    while (above := model.parent_number(nodes[number])) in nodes:
        number = above
    return number


def held_by(nodes, one):
    """What the end of a goal waits on, by its `forecast.Range` ONE."""
    if one.last is None:
        named = lambda numbers: " ".join(f"#{number}" for number in numbers)
        asked, stopped = [number for number in one.parked if number in nodes], [number for number in one.parked if number not in nodes]
        return " and ".join(["held by the owner's word on " + named(asked)] * bool(asked) + ["held by the wait on the stopped " + named(stopped)] * bool(stopped)) or "too little past tells its end"
    task = one.last
    waits = f", which waits on {' '.join(f'#{number}' for number in task.waits)}" if task.waits else f" by {', '.join(task.workers) or 'no worker yet'}"
    return f"held by the {forecast.STAGES[task.stage]} of #{task.number}{waits}"


def cursor(text):
    found = re.fullmatch(r"(?:.*#comment-)?(\d+)", text.strip())
    if not found:
        raise ValueError("takes a record's number, as `4`, or its url ending `#comment-4`")
    return int(found.group(1))


def count(text):
    if not text.isdigit():
        raise ValueError("wants a count, as `12`")
    return int(text)


def at_home(args):
    """ARGS, with the repository named by `--repository` when they `read` a task by its url in another repository; a write there names the flag itself."""
    if args[:1] != ["read"] or any(word.partition("=")[0] == shell.FLAG for word in args):
        return args
    homes = [home for word in args[1:] if f"/{board.REF}/" in word and (home := board.home_of(word))]
    return [*args, shell.FLAG, homes[0]] if homes else args


def link(text):
    board.task_ref(text)  # a link of this board, else ForeignRef names whose
    return text



TASK = "<task> "
TEXT = " --text="
VERBS = {"read": (read, TASK + "--as=worker|judge --full --body --since="),
         "comment": (comment, "<task>+ --blocked=? --reported=? --asks=owner --option=* --again=" + TEXT),
         "decide": (decide, "<task>... --every-root --decision=! --by= --owner-said= --typed-in= --judge-note= --supersedes= --answers= --holders= --tier= --live-runs= --undo= --wrong-if=" + TEXT),
         "hold": (hold, TASK + "--holders=!"),
         "depend": (depend, TASK + "--depends=!"),
         "file": (file, "--title=! --body=! --scope= --parent= --depends="),
         "edit": (edit, TASK + "--body=! --reason=! --base=!"),
         "title": (title, TASK + "--title=!"),
         "resolve": (resolve, TASK + "--summary=! --not-planned" + TEXT),
         "reopen": (reopen, TASK),
         "recall": (recall, "<words>... --path=*"),
         "additions": (additions, TASK),
         "status": (status, ""),
         "scope": (scope, "<manager-name>?"),
         "estimate": (estimate, "<task>...")}

if __name__ == "__main__":
    shell.command(__doc__, VERBS, at_home(sys.argv[1:]), types={"task": board.task_number, "parent": board.task_number, "since": cursor, "live_runs": count, "again": link, "supersedes": link,
                                         "answers": link, "depends": numbers})
