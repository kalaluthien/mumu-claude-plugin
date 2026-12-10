#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Do one board operation through the board port, so a session writes the same way on any board.

usage: use-board.py read <task> [--as worker|judge] [--full] [--body | --since <k>]
usage: use-board.py comment <task> (--blocked [<question>] | --reported [<line>]) [--text <file>] [--asks owner] [--option <answer>]... [--again <url>]
usage: use-board.py decide <task> --decision <sentence> [--text <file>] [--by owner --owner-said <file>] [--judge-note <file>] [--supersedes <url>] [--answers <url>] [--holders <names>] [--live-runs <n>]
usage: use-board.py hold <task> --holders <names>
usage: use-board.py depend <task> --depends <numbers>
usage: use-board.py file --title <title> --body <file> [--scope <folder>] [--depends <numbers>] [--parent <task>]
usage: use-board.py edit <task> --body <file> --reason <what changed> --base <body sha>
usage: use-board.py title <task> --title <title>
usage: use-board.py resolve <task> --summary <line> [--text <file>] [--not-planned]
usage: use-board.py reopen <task>

`<task>` is a number or url; `--repository <folder>` on any verb names the checkout whose board it acts on, and a relative file path is read from it. The script writes the keyword line, so `--text` holds what follows it; a bare `--blocked` or `--reported`
takes that line from the first line of `--text`. `<names>` and `<numbers>` split by spaces, `""` for none. A write prints its url; a refused one posts nothing, exits 2 and names the fix. Meanings:
references/task-grammar.md; `--scope`: references/adapters/board-git.md. `read --since <k>` prints only the records after the task's `comment-<k>`, `<k>` a number or that record's url,
as a heartbeat `changed` line names them.

Plain words caps, a call that breaks one refused and nothing posted: a `--title` holds at most {TITLE_CHARS} characters; a body's summary line (its first paragraph),
a `--decision` and a criterion name hold at most {SENTENCE_WORDS} words and {SENTENCE_BREAKS} `,`, `;` or `:`; none names a task by its `#n`."""
import argparse
import difflib
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import board  # noqa: E402
import board_refs  # noqa: E402
import change_wakes  # noqa: E402
import criteria_check  # noqa: E402
import data_folder  # noqa: E402
import decisions  # noqa: E402
import record_types  # noqa: E402
import task_links  # noqa: E402
import task_state  # noqa: E402
import related_work  # noqa: E402
import session  # noqa: E402
import usage_parser  # noqa: E402

# the caps the write path checks, so the usage states the numbers it refuses by
__doc__ = __doc__.format(TITLE_CHARS=task_state.TITLE_CHARS, SENTENCE_WORDS=task_state.SENTENCE_WORDS, SENTENCE_BREAKS=task_state.SENTENCE_BREAKS)

# the option that carries each keyword's line, so a text file that opens with a keyword is refused naming it
LINE_OPTIONS = {task_state.ASK: "--blocked", task_state.INFORM: "--reported", task_state.ANSWER: "--decision"}


def my_name():
    return session.own_name()


def read_text(path):
    return pathlib.Path(path).read_text()


def composed(verb, keyword, line, option, path, bare=False):
    """The comment `KEYWORD: LINE`, then the text of PATH when one is given; refused, naming the option, when LINE is not one line
    or the text opens with a keyword, since the script writes the keyword line and a text holds only what follows it. With BARE and an
    empty LINE, the text's first line is LINE, minus KEYWORD when it opens with it."""
    rest = read_text(path) if path else ""
    if bare and not line.strip() and rest.strip() and task_state.keyword(rest.lstrip("\n")) in (None, keyword):
        first, _, rest = rest.lstrip("\n").partition("\n")
        line = first.split(":", 1)[1] if task_state.keyword(first) else first
    found = [] if line.strip() and "\n" not in line.strip() else [f"`{option}` takes one line that is not empty, as `{option} '<one line>'`, or bare with its line first in `--text <file>`; put the rest in `--text <file>`"]
    if task_state.keyword(rest):
        found.append(f"{path} opens `{task_state.keyword(rest)}:`, a keyword line the script writes itself; pass that line's words as "
                     f"`{LINE_OPTIONS[task_state.keyword(rest)] if verb == 'comment' else option} '<line>'` and keep only what follows it in the file")
    refuse(verb, found)
    return f"{keyword}: {line.strip()}" + (f"\n\n{rest.lstrip(chr(10))}" if rest.strip() else "\n")


def refuse(verb, found):
    if found:
        print(f"use-board: nothing posted, the {verb} has defects:\n- " + "\n- ".join(found) + f"\nthe grammar is {task_state.GRAMMAR}", file=sys.stderr)
        sys.exit(2)


def warn(found):
    if found:
        print("use-board: posted, with advice to weigh:\n- " + "\n- ".join(found), file=sys.stderr)


def numbers(words, option="--depends"):
    """The task numbers WORDS names, `12` or `#12`, split by spaces."""
    found = []
    for word in words.split():
        try:
            found.append(board_refs.TaskRef.parse(word).number)
        except board_refs.Refused as e:
            refuse("write", [f"`{option}` takes task numbers split by spaces, as `{option} '12 #13'`; {word!r} {e}"])
    return found


def summary(fields):
    """A stored comment's fields on one line, for a reader of its text."""
    return "; ".join(key.replace("_", " ") + (f": {' '.join(value) if isinstance(value, list) else value}" if value is not True else "")
                     for key, value in fields.items() if key not in ("decision", "options", "judge_note"))


def cursor(since):
    """The record number `--since` names, as `<k>` or a url ending `#comment-<k>`; refused naming the forms otherwise."""
    found = re.fullmatch(r"(?:.*#comment-)?(\d+)", since.strip())
    if not found:
        print(f"use-board: `--since` takes a record's number, as `--since 4`, or its url ending `#comment-4`, not {since!r}", file=sys.stderr)
        usage_parser.refuse(__doc__)
    return int(found.group(1))


def read_task(options):
    role = options.as_role
    if options.body:
        if role or options.full or options.since is not None:
            print("use-board: `--body` prints the stored body alone; drop `--as`, `--full` and `--since`", file=sys.stderr)
            usage_parser.refuse(__doc__)
        # the stored body and nothing else, so a file of it is what `edit` compares the new body with
        sys.stdout.write(board.body(options.task))
        return 0
    # a worker's judge runs in the worker's session, so only `--as judge` shows that session the judge notes
    hidden = role == "worker" or role is None and board.writer().role == "worker"
    if options.since is not None:
        after = cursor(options.since)
        task = board.fresh(options.task)
        if task is None:
            raise LookupError(f"no task #{options.task} on this board")
        later = [comment for comment in task["comments"] if change_wakes.number(comment["url"]) > after]
        print(f"#{task['number']} {task['title']}\nstate: {task['state']}\nrecords after comment-{after}: {len(later)}")
        print_comments(later, role, hidden, options.full)
        return 0
    tasks = decisions.read(options.task, board.fresh)
    task = tasks[options.task]
    state = task_state.compose(task, board.blockers(task["number"]), session.live_names())
    print(f"#{task['number']} {task['title']}\nstate: {task['state']}{', ' + state['waits'] if task['state'] == 'open' else ''}\nholders: {' '.join(state['holders'] or [])}{' (was ' + ' '.join(state['was']) + ')' if state['was'] else ''}\n"
          f"{'scope: ' + (task['scope'] or '(repository root)') + chr(10) if 'scope' in task else ''}labels: {', '.join(task['labels'])}\nparent: {task['parent']}\n"
          f"depends: {' '.join(f'#{number}' for number in task['depends'])}\nbody sha: {board.body_sha(task['body'])}\n\n{task['body']}\n")
    print("\n".join(decisions.lines(task["number"], tasks, questions=role != "judge")))
    print_comments(task["comments"], role, hidden, options.full)
    if role == "worker":
        print("\n".join(related_work.lines(task, {record["number"]: record for record in board.tasks("all")})))
    return 0


def print_comments(comments, role, hidden, full):
    for comment in comments:
        if role == "judge" and comment["kind"] == "question":
            continue
        note = comment["fields"].get("judge_note")
        text = record_types.shown(comment)
        if note and not hidden:
            said = text.rstrip("\n")
            text = f"{said}\n\nJudge note: {note}{text[len(said):]}"
        if not full:
            text = task_state.DIFF.sub(lambda found: f"(a diff of {found.group(2).count(chr(10))} lines, which `read --full` prints)", text)
        said = summary(comment["fields"])
        offered = "".join(f"\n{place}. {option}" for place, option in enumerate(comment["fields"].get("options", []), 1))
        print(f"\n--- {comment['url']}{' (' + said + ')' if said else ''}\n{text}{offered}")


def post_comment(options):
    keyword, line, option = (task_state.ASK, options.blocked, "--blocked") if options.blocked is not None else (task_state.INFORM, options.reported, "--reported")
    text = composed("comment", keyword, line, option, options.text, bare=True)
    offered = options.option
    if options.asks not in (None, "owner"):
        refuse("comment", ["write `--asks owner` or drop `--asks`, since a question without it goes to the manager"])
    if (options.asks or offered) and keyword != task_state.ASK:
        refuse("comment", ["`--asks owner` and `--option` go only on a question, `--blocked '<question>'`"])
    if options.again is not None and keyword != task_state.ASK:
        refuse("comment", ["`--again` goes only on a question, `--blocked '<question>' --again <url>`"])
    if options.again is not None:
        refuse("comment", board_link("--again", options.again))
        tasks = decisions.read(options.task, board.fresh)
        asked = {link for question in task_state.questions(decisions.as_task(tasks[options.task])) for link in question["links"]}
        if board_refs.stored(options.again) not in asked:
            refuse("comment", [f"`--again` names {options.again}, which is no question on #{options.task}; give the url of the question this one repeats"])
    if options.asks and len(offered) < 2:
        refuse("comment", ["a question to the owner offers two answers or more, each as `--option '<answer>'`, since the owner answers with a number"])
    refuse("comment", task_state.defects("comment", text))
    print(board.comment(options.task, text, {**({"asks": "owner"} if options.asks else {}), **({"options": offered} if offered else {}),
                                             **({"again": options.again} if options.again is not None else {})}))
    return 0


def board_link(option, value):
    """Why VALUE, given to OPTION, is no link of this board; empty when it is one."""
    try:
        board_refs.TaskRef.parse(value)
    except board_refs.Refused as e:
        return [f"`{option}` takes a comment's url; {value!r} {e}"]
    return []


def quote(said, path):
    """SAID with the text of PATH as `>` lines after its keyword line, the words the owner typed."""
    lines = read_text(path).strip().splitlines()
    head, _, rest = said.partition("\n")
    return f"{head}\n\n" + "".join(f"> {line}".rstrip() + "\n" for line in lines) + (rest if rest.strip() else "")  # `composed` opens REST with its blank line


def park_refusals(number, holders, by):
    """Why the names HOLDERS may not be set on task NUMBER by BY: the holder that parks stands alone, and only the owner's word takes it away."""
    names = holders.split()
    if task_state.PARK_HOLDER in names:
        return [] if names == [task_state.PARK_HOLDER] else [f"`{task_state.PARK_HOLDER}` parks a task, so it holds it alone: `--holders {task_state.PARK_HOLDER}`"]
    if by != "owner" and task_state.parked(decisions.read(number, board.fresh)[number]):
        return [f"#{number} is parked, and only the owner's word unparks it: `decide` their words with `--by owner --owner-said <file> --holders <names>`"]
    return []


def decide_task(options):
    said = composed("decide", task_state.ANSWER, options.decision, "--decision", options.text)
    said = quote(said, options.owner_said) if options.owner_said else said
    found = task_state.defects("decide", said)
    me = board.writer()
    if options.owner_said and options.by != "owner":
        found.append("`--owner-said` quotes the owner, so it goes only with `--by owner`")
    by = options.by or me.name
    if not by:
        found.append("no session name tells who decides: decide from a team session, started or renamed as its name")
    if not (options.live_runs or "0").isdigit():
        found.append("`--live-runs` takes one count, as `--live-runs 12`")
    found += [why for key in ("supersedes", "answers") if getattr(options, key) is not None for why in board_link(f"--{key}", getattr(options, key))]
    found += [] if options.holders is None else park_refusals(options.task, options.holders, by)
    refuse("decide", found)
    fields = {"decision": options.decision.strip(), "by": by, **({"supersedes": options.supersedes} if options.supersedes is not None else {})}
    fields.update({"answers": [options.answers]} if options.answers is not None else {})
    fields.update({"judge_note": read_text(options.judge_note).strip()} if options.judge_note else {})
    fields.update({"holders": options.holders.split()} if options.holders is not None else {})
    fields.update({"live_runs": int(options.live_runs)} if options.live_runs is not None else {})
    refuse("decide", decisions.refusals(options.task, fields, decisions.read(options.task, board.fresh)))
    print(board.comment(options.task, said, fields))
    if options.answers is not None:
        print_restart(options.task, options.answers)
    return 0


def print_restart(number, answered):
    """A `start` line when the question ANSWERED was asked by a session no longer live, such as a worker closed for a long wait, so its manager starts a fresh one, unless the task stays parked."""
    task = board.fresh(number)
    live = session.live_names()
    # `decide` refuses an `--answers` naming no question of the task, so one question holds the link
    asked = next(question["ask"] for question in task_state.questions(task) if board_refs.stored(answered) in question["links"])
    if live is not None and asked["author"] not in live and not task_state.parked(task):
        print(f"start #{number}: its asker {asked['author']} is closed, so `start` a fresh worker named {asked['author']} on {task['url']}, "
              "whose first read shows this answer and its last report")


def hold_task(options):
    refuse("hold", park_refusals(options.task, options.holders, None))
    names = options.holders.split()
    print(board.comment(options.task, f"{task_state.ANSWER}: {' and '.join(names)} hold{'s' * (len(names) == 1)} this." if names else f"{task_state.ANSWER}: no one holds this.",
                        {"holders": names}))
    return 0


def depend_task(options):
    print(board.depend(options.task, numbers(options.depends)))
    return 0


def file_task(options):
    title, body = options.title, read_text(options.body)
    # a Goal that names no flow of its changed part would sit on the board until a lint found it, so it is refused before it is filed
    refuse("file", task_state.defects("file", body) + task_state.defects("title", title) + criteria_check.body_refusals(body))
    if options.parent is not None:
        done = file_part(options, title, body)
    else:
        scope = {"scope": options.scope} if options.scope is not None else {}
        print(board.fresh(board.file(title, body, depends=numbers(options.depends or ""), **scope), comments=False)["url"])
        done = 0
    warn(criteria_check.body_refusals(body, warned=True))
    return done


def file_part(options, title, body):
    """Files the task in its parent's folder, and adds its `[task]` line to the parent's Definition of done, in one board commit; prints the new task's url."""
    try:
        parent = board_refs.TaskRef.parse(options.parent).number
    except board_refs.Refused as e:
        refuse("file", [f"`--parent` takes a task's number or url; {options.parent!r} {e}"])
    refuse("file", ["`--parent` files in the parent's folder, so `--scope` goes"] if options.scope is not None else [])
    depends = numbers(options.depends or "")

    def land():
        found = board.fresh(parent, comments=False)
        if found is None:
            raise LookupError(f"`--parent` names #{parent}, which the board does not hold")
        number = board.file(title, body, scope=found["scope"], depends=depends)
        # a fenced block's lines are blanked, so a `## ` or numbered line inside one neither ends the section nor counts as an item
        unfenced = re.sub(r"^(`{3,}|~{3,}).*?^\1", lambda block: re.sub(r"[^\n]", " ", block.group(0)), found["body"], flags=re.M | re.S)
        section = re.search(r"^## Definition of done\n(.*?)(?=^## |\Z)", unfenced, re.M | re.S)
        line = f"{len(task_state.ITEM.findall(section.group())) + 1 if section else 1}. [task] #{number} {title}"
        if section:
            text = found["body"][section.start(1):section.end()]
            new = (found["body"][:section.start(1)] + text.rstrip("\n") + "\n" + line + (text[len(text.rstrip("\n")):] or "\n") + found["body"][section.end():])
        else:
            new = found["body"].rstrip("\n") + f"\n\n## Definition of done\n{line}\n"
        board.comment(parent, body_diff(f"{task_state.ANSWER}: files #{number} as a part", found["body"], new))
        board.edit(parent, new)
        return number
    number = board.atomic(land)
    hold_new_parts(parent, [number])
    print(board.fresh(number, comments=False)["url"])
    return 0


def body_diff(line, old, new):
    """The comment text LINE, then the unified diff from the body OLD to NEW in a fence."""
    # split at the newline alone: str.splitlines also splits at a form feed or U+2028, which a diff reads as part of a line
    old_lines, new_lines = (re.findall(r"[^\n]*\n|[^\n]+", text) for text in (old, new))
    diff = "".join(piece if piece.endswith("\n") else piece + "\n\\ No newline at end of file\n" for piece in difflib.unified_diff(old_lines, new_lines, "body", "body"))
    fence = "`" * max([3] + [len(run) + 1 for run in re.findall(r"`+", diff)])
    return f"{line}\n\n{fence}diff\n{diff}{fence}\n"


def hold_new_parts(task, parts):
    """A part PARTS names that nobody holds yet is held by the session that named it, when that session holds TASK, so the heartbeat never calls a part its holder files unrouted."""
    me = my_name()
    if not me or me not in (task_state.compose(decisions.read(task, board.fresh)[task])["holders"] or []):
        return
    for part in parts:
        record = board.fresh(part)
        if record and record.get("state") == "open" and not task_state.holder_values(record):
            hold_task(argparse.Namespace(task=part, holders=me))


def edit_body(options):
    """Posts the keyword line `DECIDED: <reason>` with the diff from the stored body to the new one, then stores the new body, both or neither."""
    task, body_file, base = options.task, options.body, options.base
    refuse("edit", task_state.defects("reason", options.reason))
    line = f"{task_state.ANSWER}: {options.reason.strip()}"
    new = read_text(body_file)
    if re.match(r"--- .*\n\+\+\+ .*\n@@ ", new):
        sys.exit(f"use-board: {body_file} is a diff, so nothing was posted or changed: hand the whole new body, which `read {task} --body` prints to start from")
    refusal, added = [], []

    def land():
        # read again on each try: a board that lost a write race runs this again from the newer body, so --base holds against that write too
        refusal.clear()
        # the web editor saves CRLF, which a body written from the shown text never holds
        old = board.body(task).replace("\r\n", "\n")
        if board.body_sha(old) != base:
            refusal.append((2, f"#{task}'s body changed since you read it (its body sha is {board.body_sha(old)}, not `--base {base}`), so nothing was posted or changed: "
                               "read it again and make the new body from that one"))
            return None
        if new.strip() == old.strip():
            refusal.append((1, f"{body_file} is #{task}'s body as it stands, so nothing was posted or changed"))
            return None
        # a defect the body already held does not block the edit that may fix it
        found = task_state.defects("edit-body", new, old) + criteria_check.body_refusals(new, task, old)
        if found:
            refusal.append((2, "nothing posted or changed, the edit has defects:\n- " + "\n- ".join(found) + f"\nthe grammar is {task_state.GRAMMAR}"))
            return None
        try:
            board.check_links(task, new)
        except LookupError as e:
            refusal.append((1, str(e)))
            return None
        url = board.comment(task, body_diff(line, old, new))
        board.edit(task, new)
        warn(criteria_check.body_refusals(new, task, warned=True))
        added[:] = [part for part in task_links.parts(new) if part not in task_links.parts(old)]
        return url

    url = board.atomic(land)
    if refusal:
        code, message = refusal[0]
        print(f"use-board: {message}", file=sys.stderr)
        return code
    hold_new_parts(task, added)
    print(f"{url}\nuse-board: #{task}'s body is the new one, and its new comment holds the diff")
    return 0


def resolve_task(options):
    text = composed("resolve", task_state.INFORM, options.summary, "--summary", options.text)
    refuse("resolve", task_state.defects("resolve", text))
    board.resolve(options.task, text, not options.not_planned)
    print(board.fresh(options.task, comments=False)["url"])  # a write prints its url, so a caller never runs it again to learn it landed
    return 0


def retitle_task(options):
    refuse("title", task_state.defects("title", options.title))
    board.retitle(options.task, options.title)
    print(board.fresh(options.task, comments=False)["url"])
    return 0


def reopen_task(options):
    board.reopen(options.task)
    print(board.fresh(options.task, comments=False)["url"])
    return 0


TEXT = ("--text", {"metavar": "FILE"})
# verb -> (what it does, whether it names a task by place, its options as (flag, argparse keywords)); a flag with no keywords takes one value
VERBS = {"read": (read_task, True, [("--as", {"dest": "as_role", "choices": ("worker", "judge")}), ("--full", {"action": "store_true"}), ("--body", {"action": "store_true"}), ("--since", {})]),
         "comment": (post_comment, True, [("--blocked", {"group": "line", "nargs": "?", "const": ""}), ("--reported", {"group": "line", "nargs": "?", "const": ""}), TEXT, ("--asks", {}), ("--option", {"action": "append", "default": []}), ("--again", {})]),
         "decide": (decide_task, True, [("--decision", {"required": True}), TEXT, ("--by", {}), ("--owner-said", {}), ("--judge-note", {}), ("--supersedes", {}),
                                        ("--answers", {}), ("--holders", {}), ("--live-runs", {})]),
         "hold": (hold_task, True, [("--holders", {"required": True})]),
         "depend": (depend_task, True, [("--depends", {"required": True})]),
         "file": (file_task, False, [("--title", {"required": True}), ("--body", {"required": True}), ("--scope", {}),
                                     ("--depends", {}), ("--parent", {})]),
         "edit": (edit_body, True, [("--body", {"required": True}), ("--reason", {"required": True}), ("--base", {"required": True})]),
         "title": (retitle_task, True, [("--title", {"required": True})]),
         "resolve": (resolve_task, True, [("--summary", {"required": True}), TEXT, ("--not-planned", {"action": "store_true"})]),
         "reopen": (reopen_task, True, [])}


def parser():
    """The parser of every verb, each refusing a call it cannot read by naming what argparse found wrong, then the usage."""
    def refused(message):
        print(f"use-board: {message}", file=sys.stderr)
        usage_parser.refuse(__doc__)
    made = usage_parser.parser(__doc__, prog="use-board.py", allow_abbrev=False)
    made.error = refused
    verbs = made.add_subparsers(dest="verb", required=True)
    for verb, (run, by_place, flags) in VERBS.items():
        each = verbs.add_parser(verb, add_help=False, allow_abbrev=False)
        each.error = refused
        each.set_defaults(run=run)
        if by_place:
            each.add_argument("task")
        groups = {}
        for flag, keywords in flags:
            keywords = dict(keywords)
            group = keywords.pop("group", None)
            if group and group not in groups:
                groups[group] = each.add_mutually_exclusive_group(required=True)
            (groups[group] if group else each).add_argument(flag, **keywords)
    return made


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    options = parser().parse_args(data_folder.enter(args, __doc__))
    try:
        if getattr(options, "task", None) is not None:
            # a caller holds a task as its number or as the url a write printed, so either names it
            try:
                options.task = board_refs.TaskRef.parse(options.task).number
            except board_refs.Refused as e:
                print(f"use-board: {options.task!r} {e}", file=sys.stderr)
                usage_parser.refuse(__doc__)
        return options.run(options)
    except task_state.Refused as e:
        print(f"use-board: {e}", file=sys.stderr)
        return 2
    except (OSError, LookupError, subprocess.CalledProcessError) as e:
        sys.exit(f"use-board: {e}")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
