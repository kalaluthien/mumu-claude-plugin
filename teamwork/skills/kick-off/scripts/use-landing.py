#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Do one landing operation: a worker's worktree, a change filed in local git and its judge's verdict, its merge, and the check playbook it follows.

usage: use-landing.py add <name> <base> [<branch>]
usage: use-landing.py remove <name>...
usage: use-landing.py restore [<held>]
usage: use-landing.py change <branch> <title> <body-file> [<base>]
usage: use-landing.py read <change>
usage: use-landing.py verdict [<class>...] [--change <n> --head <sha> --base <sha> [--text <k>]]
usage: use-landing.py verdict --since <sha> [--change <n>]
usage: use-landing.py merge <change> <sha>
usage: use-landing.py check
usage: use-landing.py queue
usage: use-landing.py mend <change> <runner>...
usage: use-landing.py turn <resource> [--alone | --light] -- <command>...
usage: use-landing.py abandon <change> <reason>
usage: use-landing.py accept <change> --owner-said <file>
usage: use-landing.py find <task>...
usage: use-landing.py overlaps [--ref <base>] [<file>...]
usage: use-landing.py strategy [--ref <base>] [--refactor] [<file>...]

`--repository <folder>` names the checkout to act on. `add` prints the path of `.claude/worktrees/<name>` on BRANCH (default NAME) from BASE, refusing a
branch with commits no merged change holds or one NAME does not own (`<name>` or `<name>-<word>`). `remove` puts away each worktree, in any folder,
and every landed branch its name owns, here and on `origin`, abandoning an open change on it: git lists them no more, and `restore <held>`, which it prints, brings
them back whole for {HELD_DAYS} days, until a later `remove` deletes what nobody changed, with it, as `git worktree remove` does at once, ignored files,
edits `skip-worktree` or `assume-unchanged` hides, and commits only a worktree's own log or refs name; `restore` alone prints what is held and the room it takes. Landed is a commit the default branch or a merged change's head holds, so a squash
by hand no change records does not count. It leaves in place and names what is not landed, and a worktree plain `git worktree remove` refuses, as one that is unclean, locked or has a submodule, one whose unfinished merge or rebase
holds a commit no branch has, one on another disk, another worker's, any of a repository whose refs git keeps as `reftable`, or stood in by a live session; with no list from herdr, from inside one, or while its session lives, one that runs though herdr lists it nowhere too, unless Claude Code has kept no record of it yet, it removes nothing, exit 2.
`change` files a branch, or gives the open change on it a new title and body: its number, earlier text and verdicts stay, no earlier approval
lands it, and a `verdict` on it names the text `read` numbers by `--text <k>`. `change` runs, as `merge` does, only from a worker owning the branch or a session in no team, never a
manager, though a worker holding a task the change cites merges it too, as on a handoff. `merge` takes a sha whose newest kept verdict is `approve`,
and refuses while a task the change cites has an open question to the owner or is paused, with no holder named since; where the merge commit tracks them it runs `.github/check-merge.py
<base sha> <merge sha>` when the base moved since the judge's first read, also when the head took that move in, and `.github/plan-release.py <base sha> <merge sha> <folder>`, whose files it commits and whose
printed tags it pushes, a non-zero exit of either refusing it; a plugin's `version` both sides moved is settled there when nothing else conflicts and the change alters more of that plugin; merges started
together land one after another, and `queue` prints them in the order they land, then each turn at a resource.
Whether a merge onto a base that moved needs the repository's check first is the repository's to say: `.github/check-merge.py --when <base the first judge read>
<base> <merge>` prints `behind` where it may land at once, and any other answer has it checked first. After such a landing `merge` names `check`, for its worker to start in the background: it
runs one check on the base for all that landed since the last, gives way to a merge that waits for its own, and exits 1 on a fault, which `queue` then shows with the changes it may come from.
A merge that waits while one ahead is checked lands before it when the file answers `behind` for it over each merge ahead as well. The one checked is then made anew on the
base: at `behind` for what landed meanwhile it lands on the check it had, else it is checked again, and after two such rounds none passes it.
A merge that needs the whole check takes in those waiting behind it that merge cleanly. Each lands as a commit of its own, and the one check runs on the last,
whose tree the base then has: a commit between, with its tag, is not checked by itself, and of two changes to one plugin the earlier version is released and
replaced in the same push. When that check fails or stalls, or the base refuses
them, each is checked alone, so a stall costs its time limit twice.
A refusal names each failed runner and whether the base fails it too, in the cases it names. `queue` shows a fault of the base until a whole check passes without it or its mend lands. `mend` names the open change that mends such runners, also one that passed since, or one that failed only in another change, as under load, when it edits that runner itself: it lands before the merges that wait, which hold until it
lands or is abandoned, at most the `MEND_SECONDS` of `use-session.py policy` and while the session that named it lives.
`turn` runs COMMAND once every session that asked before for RESOURCE ended its turn, and exits as COMMAND does; run it in the background, whose
end wakes you. `take-turn <resource> -- <command>` is the same by the name another repository's instructions write, and `take-turn` alone prints the queue;
a direct call knows its caller's VIRTUAL_ENV only where that leads the PATH. A plain name is a thing of the whole machine, shared by every repository; `repo:<name>` is this repository's.
`{WHOLE_MACHINE}` is the one that whole checks and release builds of every repository share, and a merge takes it by itself for its check, so start no merge inside a turn.
With `--alone` it waits for every turn under way on the machine, and none starts beside it. COMMAND runs at nice {TURN_NICE} and is stopped, exit 124, past {TURN_HOURS:g} hours.
`--light` is for a COMMAND that keeps at most about two cores busy and is no timing; it takes one of the {RUNNER_PLACES} places fixture runners share instead of the turn at `{WHOLE_MACHINE}`: it runs beside
a whole check at nice {RUNNER_NICE}, waits only for a place or a turn with `--alone`, and shows in no line of the queue; what it starts counts as inside a turn at `{WHOLE_MACHINE}`; while a turn at `{WHOLE_MACHINE}` runs, a session holds one place.
A stop of `turn` ends COMMAND and all below it, but for a signal the caller ignores, as under `nohup`. However `turn` itself ends, the next in line waits until
COMMAND has ended too, or its limit is past, with every child that kept the file handles it was given; one that closed them, as those of a Python script are, or that a finished
COMMAND left behind, holds no turn, so end it yourself. At COMMAND's end a line of `<Claude config>/teamwork/turns/.log.jsonl` keeps the resource, the repository, the command's name alone, the seconds it
waited, ran and used of the CPU, the machine's load as it began, whether the limit stopped it, `light` for one with `--light`, and the `changes` a landing check was for.
`merge` refuses a change that holds a head another change, open or landed, was filed or judged at, until its own commits are rebased onto the base alone or that one was abandoned, and `change` and
`verdict` say so ahead.
`read` prints a change's record: its branch, base, verdicts and body, then each earlier text. `<change>` is a number or the url `change` printed.
`accept` keeps the owner's words that a merge with no `approve` verdict stands, so the heartbeat stops naming it; only a manager runs it, with words the owner typed
or picked in its session.
`verdict` prints `fix` for a gap of class `code-fault`, `failed-scenario` or `not-run`, else `approve` (`fixture-gap`, `document`, `form`, `scope`, `release`,
`other`); `--change <n>` names a change record here or a GitHub pull request, whose base each form reads; on a record it keeps the verdict at the judged tip read against the base's sha, and prints `BLOCKED due: ...` once a task's changes
keep `fix` at {FIX_VERDICTS} heads. `verdict --since <sha>` prints `merge` when a fix since the approved sha changed only documents, fixtures and a `version`,
carrying the approval to a record's tip, else `judge again`. `strategy` prints the playbook of references/check.md's first row that fits the changed and
named files, its `Strategy:` line and the judge's tier, read from the playbook's line
``- **Judge tier**: `<tier>`, `<effort>`; under <n> changed lines, `<tier>`, `<effort>`.``, whose part from `; under` is optional, then what `overlaps` finds. `overlaps` prints a line per other open branch that changes a file this
branch changes, committed or not, or FILE, or whose commits conflict with this branch's, naming the files, and a line for BASE, `main` by default, when this
branch conflicts with it."""
import contextlib
import fnmatch
import math
import pathlib
import re
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
CALLER = pathlib.Path.cwd()  # read before `--repository` moves this process: the caller's shell stands here
sys.path.insert(0, str(HERE.parents[2] / "lib"))
import agent  # noqa: E402
import board  # noqa: E402
import closing  # noqa: E402
import landing  # noqa: E402
import model  # noqa: E402
import policy  # noqa: E402
import rules  # noqa: E402
import seats  # noqa: E402
import session  # noqa: E402
import shell  # noqa: E402
import turns  # noqa: E402

shell.require_values()
__doc__ = __doc__.format(FIX_VERDICTS=policy.FIX_VERDICTS, HELD_DAYS=policy.HELD_DAYS, WHOLE_MACHINE=policy.WHOLE_MACHINE, TURN_NICE=policy.TURN_NICE, RUNNER_NICE=policy.RUNNER_NICE, RUNNER_PLACES=policy.RUNNER_PLACES, TURN_HOURS=policy.TURN_SECONDS / 3600)
BLOCKING = ("code-fault", "failed-scenario", "not-run")
ENDING = 15  # seconds a closed session's process may outlive its row in herdr
LISTED = ("fixture-gap", "document", "form", "scope", "release", "other")
ROW = re.compile(r"^\| [^|]+ \| (?P<patterns>[^|]+) \| \[[^]]+\]\((?P<playbook>[^)]+)\) \|$")
TIER = re.compile(r"\*\*Judge tier\*\*: (?P<tier>[^;\n]+?)(?:; under (?P<lines>\d+) changed lines, (?P<small>[^\n]+?))?\.?$", re.M)


def add(options):
    print(landing.add(options.name, options.base, options.branch or options.name))


def remove(options):
    trees = [pathlib.Path(path) for name in options.name for path in (shell.worktree(name), *(tree["worktree"] for tree in closing.trees_of(name)))]
    if inside := [tree for tree in trees if tree in (CALLER, *CALLER.parents)]:
        root, script = shell.main_checkout(), HERE / "use-landing.py"
        script = root / script.relative_to(inside[0]) if inside[0] in script.parents else script
        print(f"use-landing.py: the folder you stand in is inside the worktree {inside[0]}, so removing it would take the folder from under your shell; "
              f"nothing removed. Run: cd ~ && {script} --repository {root} remove {' '.join(options.name)}", file=sys.stderr)
        return 2
    deadline = time.time() + ENDING
    while running := [(name, each.pid) for name in options.name if name not in (session.live_names() or ()) for each in seats.Team(shell.main_checkout(), []).runs(name)]:
        if time.time() > deadline:
            print(f"use-landing.py: {', '.join(f'{name} still runs as pid {pid}' for name, pid in running)}, so nothing removed; once it ended, run `use-landing.py remove {' '.join(options.name)}`", file=sys.stderr)
            return 2
        time.sleep(1)
    if (used := session.folders()) is None:
        print("use-landing.py: herdr gives no list of the live sessions, so whether one stands in a worktree is unknown; nothing removed. Run it again once `herdr agent list` answers.", file=sys.stderr)
        return 2
    if live := [name for name in options.name if name in (session.live_names() or ())]:  # its session would fail every later call
        print(f"use-landing.py: {', '.join(live)} still live, so nothing removed; close it first, as `use-session.py close <name> --remove-worktree` does", file=sys.stderr)
        return 2
    print("\n".join(closing.remove(options.name, used)))


def restore(options):
    print("\n".join(closing.restore(options.held)) if options.held else closing.held_now())


def change(options):
    print(landing.change(options.branch, options.title, pathlib.Path(options.body_file).read_text(), agent.writer(), options.base))


def read(options):
    entry = landing.record(options.change)
    old = entry.get("texts", [])
    said = [f"{kept['verdict']} at {kept['sha']} ({kept['at']}{', on text ' + str(kept.get('text', 1)) if old else ''})" for kept in entry["verdicts"]]
    print("\n".join([f"change {entry['number']}: {entry['title']}", f"state: {entry['state']}" + (f", merged as {entry['mergeOid']}" if entry.get("mergeOid") else ""),
                     f"branch: {entry['headRefName']}, tip {landing.tip('refs/heads/' + entry['headRefName']) or 'gone'}", f"base: {entry['base']}",
                     f"verdicts: {'; '.join(said) or 'none'}",
                     *([f"text: {len(old) + 1}, changed at {old[-1]['until']} by {old[-1]['by'] or 'a session in no team'}; a judge who read it adds `--text {len(old) + 1}` to `verdict`"] if old else []),
                     "", entry["body"].rstrip(),
                     *(f"\n--- earlier text {k}, until {one['until']}: {one['title']}\n\n{one['body'].rstrip()}" for k, one in enumerate(old, 1))]))


def kept(change, said, head, base=None, since=None, text=1):
    """The line saying SAID was kept on CHANGE, with each `BLOCKED due` line a `fix` brings; empty with no change, or for a pull request, which GitHub keeps."""
    if not change or landing.base_of(change) and not landing.is_record(change):
        return ""
    line = f"\nKept on change {change} at {landing.verdict(change, said, head, base, since, text)}."
    due = landing.sent_back(change) if said == "fix" else {}
    return line + "".join(f"\nBLOCKED due: a judge returned fix {count} times on #{task}; name what removes their cause; ask your manager by BLOCKED:" for task, count in due.items() if count >= policy.FIX_VERDICTS)


def verdict(options):
    sha, number, gaps = options.since, options.change, vars(options)["class"]
    if sha is None and number is not None and (options.head is None or options.base is None) or sha is not None and (gaps or options.head or options.base or options.text):
        shell.refuse(__doc__, "use-landing.py: verdict: `--change` with classes takes `--head <sha> --base <sha>`, and `--since` takes no class, `--head`, `--base` or `--text`")
    if sha is None:
        blocking = sorted({name for name in gaps if name in BLOCKING})
        line = kept(number, "fix" if blocking else "approve", options.head, options.base, text=options.text or 1)
        print(f"fix\nA gap of class {', '.join(blocking)} sends the change back.{line}" if blocking else
              f"approve\nList the {len(gaps)} gaps under `Fix before merging:`; the worker fixes them and runs `use-landing.py verdict --since <this head>{f' --change {number}' if number else ''}` before it merges.{line}"
              if gaps else f"approve{line}")
        return 0
    if number and landing.is_record(number):
        landing.check_approved(number, sha)
    files = landing.fix_files(sha, landing.base_of(number) if number else "main")
    if files:
        print(f"judge again\nThe fix changes what no judge read: {', '.join(files)}. Brief the judge with `Last judged: {sha}`;"
              f" or, for a gap the approval listed, merge {sha} as approved, each such fix going as policy-worker.md's Filing bar says.")
    else:
        print(f"merge\nThe fix changes only documents, fixtures and the version, so the approval holds.{kept(number, 'approve', 'HEAD', since=sha)}")
    return 0


def held_by(writer):
    return [task["number"] for task in board.tasks("open") or [] if rules.holds(task, writer.name)]


def merge(options):
    def holds_now(entry, writer):
        """The open tasks WRITER holds; LookupError while a task the change ENTRY cites waits on the owner or is paused."""
        if waits := [question["ask"]["url"] for number in sorted(rules.cited(entry)) if (task := board.fresh(number))
                     for question in model.open_questions(task) if question["fields"].get("asks") == "owner"]:
            raise LookupError(f"change {entry['number']} stays open: its task asks the owner at {', '.join(waits)}; merge once `decide --by owner --answers <that url>` records the answer")
        for number in sorted(rules.cited(entry)):
            task = board.fresh(number)
            if task and task["state"] == "open" and model.paused(task):  # after the wait of a pause ended too
                raise LookupError(f"change {entry['number']} stays open: its task #{number} is paused; merge once `decide` names its holder again")
        return held_by(writer)
    commit = landing.merge(options.change, options.sha, agent.writer(), holds_now)
    if left := landing.unchecked():
        print(f"no whole check covers change {', '.join(change for *_, changes in left for change in changes)} yet: run `use-landing.py check` in the background now, and act on what it ends with", file=sys.stderr, flush=True)
    print(commit)


def check(_options):
    print(landing.check_behind(agent.writer()))


def queue(_options):
    try:
        found, kept = landing.tickets(), landing.faults()
    except LookupError:  # outside a repository, where the machine's turns alone are to read
        found, kept = [], {"runners": {}, "mend": None, "of": []}
    over = kept["mend"] and landing.hold_over(kept)
    for runner, seen in kept["runners"].items():
        if seen.get("passed") and runner not in kept["of"]:
            continue  # it may have been a fault that shows only at times, so a mend can still name it
        found_by = f"the merge of change {seen['change']} found at {seen['at']}" if "change" in seen else f"the check behind change {', '.join(seen['landed'])} found at {seen['at']}, one of which broke it"
        print(f"the base {'may fail' if 'times' in seen else 'fails'} {runner}, as {found_by}: "
              + (f"change {kept['mend']} mends it and lands before the merges not begun, which " + (f"no longer hold for it: {over}" if over else "hold until it lands or is abandoned") if runner in kept["of"] else "no change is named its mend"))
    if not found:
        print("no merge is under way")
    clashing = {}
    with contextlib.suppress(Exception):  # the list matters more than its forecast
        clashing = {ticket["path"]: clash for ticket, clash in landing.forecast()}
    for ticket in found:
        state = "past its limit, so the next one passes it" if landing.passed(ticket) else f"landing since {shell.stamp(ticket['turn'])}" if ticket["turn"] and not ticket.get("queued") else "waiting"
        state += f", one check shared with change {', '.join(map(str, ticket['with']))}" if ticket.get("with") else ""
        print(f"change {ticket['change']}{' by ' + ticket['by'] if ticket['by'] else ''}: {state}, asked {ticket['at']}")
        if not ticket["turn"] and (clash := clashing.get(ticket["path"])) is not None:
            print(f"  conflicts with {landing.told_clash(clash) if clash else 'the base'}")
    for ticket in turns.under_way():
        print(f"turn at {turns.name_of(ticket)}: {f'running since {shell.stamp(ticket['turn'])}' if ticket['turn'] else 'waiting'}{', alone' if ticket['alone'] else ''}, "
              f"asked {ticket['at']}: {ticket['command']}")


def turn(options):
    return turns.run(options.resource, options.command, options.alone, options.light)


def mend(options):
    writer = agent.writer()
    landing.mend(options.change, options.runner, writer, held_by(writer))
    print(f"change {options.change} lands before every merge that waits; they hold until it lands or is abandoned, at most {landing.mend_seconds() / 60:g} minutes and while this session lives")


def abandon(options):
    print(landing.abandon(options.change, options.reason, agent.writer()))


def accept(options):
    print(landing.accept(options.change, pathlib.Path(options.owner_said).read_text(), agent.writer()))


def find(options):
    for url in landing.find(options.task):
        print(url)


def overlaps(options):
    print("\n".join(landing.overlaps(options.ref or "main", options.file)) or "no other open branch changes these files")


def models(tier):
    """TIER, a playbook's judge tier and effort, with the tier's model beside it."""
    return re.sub(r"`(\w+)`", lambda word: f"{word[0]} (`{policy.TIERS[word[1]]}`)" if word[1] in policy.TIERS else word[0], tier)


def strategy(options):
    base = landing.git("merge-base", options.ref or "main", "HEAD").stdout.strip()
    if not base:
        raise LookupError(f"git found no merge base of {options.ref or 'main'} and the head")
    files, lines = [], 0
    for added, removed, file in (line.split("\t", 2) for line in landing.git("-c", "core.quotepath=false", "diff", "--numstat", "--no-renames", base).stdout.splitlines()):
        files.append(file)
        lines += math.inf if added == "-" else int(added) + int(removed)
    for file in landing.git("-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard").stdout.splitlines():
        files.append(file)
        try:  # a nested repository or a broken link holds no line, an unreadable file too many
            lines += len(pathlib.Path(file).read_bytes().splitlines()) if pathlib.Path(file).is_file() else 0
        except OSError:
            lines = math.inf
    files += options.file

    def script(file):  # a file with no suffix is a script by its `#!` or its executable bit
        path = pathlib.Path(file)
        try:
            return not path.suffix and path.is_file() and (path.stat().st_mode & 0o111 != 0 or path.open("rb").read(2) == b"#!")
        except OSError:
            return False
    references = HERE.parent / "references"
    for row in filter(None, map(ROW.match, (references / "check.md").read_text().splitlines())):
        patterns = re.findall(r"`([^`]+)`", row["patterns"])
        if (options.refactor if patterns == ["--refactor"] else not files if row["patterns"].strip() == "none"
                else any(script(file) if pattern == "#!" else fnmatch.fnmatch(file, pattern) for file in files for pattern in patterns)):
            tier = TIER.search((references / row["playbook"]).read_text())
            small = tier["small"] and not options.file and lines < int(tier["lines"])
            print(f"playbook: {references / row['playbook']}\nStrategy: {row['playbook']}.\nOpen only this playbook; put the `Strategy:` line in the change's body"
                  f" and in the `judge` brief, and start the judge at {models(tier['small'] if small else tier['tier'])}.")
            print("".join(f"overlap: {line}\n" for line in landing.overlaps(options.ref or "main", options.file)), end="")
            return 0
    raise LookupError("no row of references/check.md fits this change, so the table lacks a case")


def number(text):
    if not re.fullmatch(r"\d{1,18}", text):
        raise ValueError("is no number")
    return int(text)


def gap(text):
    if text not in BLOCKING + LISTED:
        raise ValueError(f"no gap class; one of {', '.join(BLOCKING + LISTED)}")
    return text


shell.command(__doc__, {"add": (add, "<name> <base> <branch>?"), "remove": (remove, "<name>+"), "restore": (restore, "<held>?"), "change": (change, "<branch> <title> <body-file> <base>?"),
                        "read": (read, "<change>"), "verdict": (verdict, "<class>... --change= --head= --base= --since= --text="), "merge": (merge, "<change> <sha>"), "check": (check, ""), "queue": (queue, ""), "mend": (mend, "<change> <runner>+"), "turn": (turn, "<resource> --alone --light <command>+"), "abandon": (abandon, "<change> <reason>"), "accept": (accept, "<change> --owner-said=!"), "find": (find, "<task>+"),
                        "overlaps": (overlaps, "--ref= <file>..."), "strategy": (strategy, "--ref= --refactor <file>...")},
              types={"change": landing.number_of, "task": number, "text": number, "class": gap})
