"""The teamwork domain as pure, immutable values, parsed once where text enters; nothing here reads a file, the clock or the environment.
It holds team names and roles, the links between tasks, the board's records as board-record-schema.json defines them, a task's one `Status`
(computed only by `status`, which the pane, the heartbeat and a board read share), the decisions binding a root's tree, and the form of the text a writer hands in."""
import dataclasses
import datetime
import enum
import re
import sys
import typing

if sys.version_info < (3, 14):  # here, since every script loads this module before any that an older Python cannot read
    sys.exit("run this script by its path, not by python3: it needs Python 3.14, which its first line gets by uv")

import policy  # noqa: E402

# the word a comment's text opens with: a question, a decision or an event, a report
ASK, ANSWER, INFORM = "BLOCKED", "DECIDED", "REPORTED"
# the line run-criteria.py opens its table with after `REPORTED: `, a step of the worker's own work the owner's lines leave out
CRITERIA_REPORT = "criteria at "
# the line a worker's look midway through its work opens with, then what it chose and why; `go on` is a step of its own work too
MIDWAY, GO_ON = "midway: ", "go on"
MIDWAY_LINE = re.compile(re.escape(MIDWAY) + rf"(?:{GO_ON}|pivot|split|stop); \S")
KEYWORDS = (ASK, ANSWER, INFORM)
KIND_KEYWORDS = {"question": ASK, "report": INFORM, "decision": ANSWER, "event": ANSWER}
KEYED = re.compile(r"(" + "|".join(KEYWORDS) + r"):( ?)([^\n]*)")
SECTIONS = {"Goal": "goal", "Definition of done": "done"}
ITEM = re.compile(r"^(?:\d+\.|[-*])\s+(.*)$", re.M)
# `[check] **<name>**: <details>`, after a task-list box when one marks it met
CRITERION = re.compile(r"^(?:\[([ xX])\]\s+)?(?:\[(\w+)\]\s+)?(?:\*\*(.+?)\*\*:?\s*)?(.*)$")
HEADING = re.compile(r"^## (.*)$")
LOOSE = re.compile(r"^(?:(?:\d+[.)]|[-*+])\s+)?(?:\[[ xX]\]\s+)?\[(?:check|score)\]\s")
INDENTED = re.compile(r"^\s+(?:\d+\.|[-*])\s+(?:\[[ xX]\]\s+)?\[\w+\]")
CODE_FENCE = re.compile(r"^\s*(`{3,}|~{3,})")
PART = re.compile(r"^\d+\.\s+\[task\]\s+#(\d+)\s+\S", re.M)
UNREAD_MARKER = re.compile(r"^\s*(?:\+|\d+\))\s+\S")
# a run of n backticks closes only on a run of exactly n
SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
EXACT_KEYWORD = re.compile(r"^\s*(" + "|".join(KEYWORDS) + r"):")
PARK_HOLDER = "owner"  # the holder that parks a task until the owner's word
DIFF = re.compile(r"^(`{3,})diff\n(.*?)^\1$", re.M | re.S)
FENCE = re.compile(r"^```(teamwork|decision)[ \t]*$", re.M)
FENCE_OPTIONS = {"teamwork": "`hold <task> --holders <names>`, `depend <task> --depends <numbers>`, `comment --asks owner` or `decide --live-runs <n>`",
                 "decision": "`decide --decision <sentence> [--by owner --owner-said <file>] [--judge-note <file>] [--supersedes <url>] [--answers <url>]`"}
VERB_KEYWORDS = {"comment": (ASK, INFORM), "decide": (ANSWER,), "resolve": (INFORM,)}
TASK_NUMBER = re.compile(r"#\d+\b")
BREAK = re.compile(r"[,;:](?=\s)")
# a note opened in a text: the words first in a line, after any markup, but for a sentence wrapped before them, or first in a sentence with a colon after them
JUDGE_WORDS = r"judge[\s_-]*notes?(?![^\W_])"
JUDGE_NOTE = re.compile(rf"^(?:(?<![\w,]\n)|(?=[^\w\n]|_|\d+[.)]|(?-i:J)))(?:[^\w\n]|_|\d+[.)])*{JUDGE_WORDS}"
                        rf"|(?:^|[.!?][\s*_]+)(?:[^\w\n]|_)*(?:(?:the|an?|this)\s+)?{JUDGE_WORDS}[\s*_`]*(?:\([^)\n]*\)[\s*_`]*)?[:：]", re.I | re.M)
CONTROL = re.compile(r"[\x00-\x1f\x7f]")  # what a terminal or a prompt reads as a command or a line break
STAMP = "%Y-%m-%dT%H:%M:%SZ"


class Refused(LookupError):
    """A record or write the rules refuse, so nothing was written."""


# --- names


class Role(enum.StrEnum):
    MANAGER, WORKER = "manager", "worker"


# `<project>-manager`, `<task>-worker`, each `-next` for a successor
NAME_FORM = re.compile(r"([a-z0-9]+(?:-[a-z0-9]+)*?)-(manager|worker)(-next)?")


def role_of(name):
    """The `Role` by the name's suffix; None for a session outside any team."""
    return next((role for role in Role if (name or "").endswith("-" + role)), None)


def strict_role(name):
    found = NAME_FORM.fullmatch(name or "")
    return Role(found.group(2)) if found else None


def same_name(one, other):
    """Whether ONE and OTHER name one session: a successor signs as it was started, `<name>-next`, and herdr lists it as `<name>` once it is renamed."""
    return (one or "").removesuffix("-next") == (other or "").removesuffix("-next")


def project(manager):
    return manager.removesuffix("-manager")


def owns(name, branch):
    last = branch.rsplit("/", 1)[-1]  # a repository may put a prefix such as `feature/` before the worker's name
    return last == name or last.startswith(name + "-")


def decider_role(decider):
    return "owner" if decider == "owner" else "manager" if decider == "manager" or role_of(decider.removesuffix("-next")) == Role.MANAGER else "worker"


@dataclasses.dataclass(frozen=True)
class Writer:
    """The session writing: its start name, its role by that name (None in no team), and the prompts a person typed into it."""
    name: typing.Optional[str]
    role: typing.Optional[Role]
    typed: tuple


class Verdict(enum.StrEnum):
    APPROVE, FIX = "approve", "fix"


class Sha(str):
    """A full commit sha, never a branch name, which would follow a move."""

    @classmethod
    def parse(cls, text):
        return cls(text) if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", text or "") else None


# --- text


def quote(text, cap=60):
    """TEXT without control characters, cut to CAP, in double quotes, so a title written by anyone reads as data in an instruction line."""
    cleaned = CONTROL.sub("", str(text or "")).replace('"', "'")
    return '"' + (cleaned[:cap] + "…" if len(cleaned) > cap else cleaned) + '"'


def line(instruction, **data):
    return " ".join([instruction, *(f"{name}: {quote(value)}" for name, value in data.items())])


def stamp(seconds):
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime(STAMP)


def seconds(stamped):
    return datetime.datetime.strptime(stamped, STAMP).replace(tzinfo=datetime.timezone.utc).timestamp()


# --- links

REF = "refs/teamwork-blackboard"
SCHEME = "git+file"
NUMBER = re.compile(r"#?(\d+)")
TASK = re.compile(r"(?:(.*)/)?(\d+)")
STORED = re.compile(r"(?:^|" + re.escape(REF) + r"/(?:.*/)?)(\d+)(?:#comment-(\d+))?$")


def stored(link):
    """(task number, comment index) a link or ref names, whichever checkout wrote it; (0, the text) for other text, so it matches only itself."""
    found = STORED.search(link or "")
    return (int(found.group(1)), int(found.group(2) or 0)) if found else (0, link or "")


def relative(link):
    """The ref `<n>#comment-<k>` a record keeps for a link; None for text naming no comment."""
    number, comment = stored(link)
    return f"{number}#comment-{comment}" if number and comment else None


def comment_number(link):
    return int(link.rsplit("-", 1)[-1])


@dataclasses.dataclass(frozen=True)
class TaskRef:
    scope: typing.Optional[str]
    number: int
    comment: typing.Optional[int]


def parts(body):
    return done_items(body)[1]


def depends(record):
    return list(dict.fromkeys(record.get("depends") or []))


def criteria(body):
    return done_items(body)[0]


def completed(task):
    return task.get("state") == "completed"


def link_refusals(number, body, waits, read, parent_of):
    """Why NUMBER (None before it is filed) cannot have BODY and wait on WAITS: a missing task, a second parent or a cycle over depends and parts together."""
    named = parts(body)
    records = {n: read(n) for n in dict.fromkeys(waits + named) if n != number}
    found = [f"#{n} does not exist" for n, record in records.items() if record is None]
    found += [f"#{part} is already a part of #{owner}, and a task has one parent" for part in named
              if part != number and (owner := parent_of(part)) is not None and owner != number]
    if number is not None and (loop := cycle(number, waits + named, read)):
        found.append("a cycle " + " → ".join(f"#{n}" for n in loop) + ": drop one of its links")
    return found


def cycle(number, targets, read):
    paths, seen = [[number, target] for target in targets], set()
    while paths:
        path = paths.pop()
        if path[-1] == number:
            return path
        if path[-1] not in seen:
            seen.add(path[-1])
            if record := read(path[-1]):
                paths += [path + [n] for n in depends(record) + parts(record["body"])]
    return None


def derive_tree(nodes, read):
    """The open NODES in the shape the task pane draws, with `parent`, `parts` and `blockedBy` from their bodies, and `done`, how many completed parts stand below it
    with no open task between, so that a tree's sum counts each once; READ(n) gives a task the nodes lack."""
    by_number = {node["number"]: node for node in nodes}
    lookup = lambda n: by_number.get(n) or read(n)
    owner = {part: node["number"] for node in nodes for part in parts(node["body"])}
    state = lambda record: record.get("state", "open")

    def done(record, seen):
        found = [part for number in parts(record["body"]) if number not in seen and (part := lookup(number)) and completed(part)]
        seen |= {part["number"] for part in found}
        return len(found) + sum(done(part, seen) for part in found)
    for node in nodes:
        node["done"] = done(node, set())
        node["parent"] = {"number": owner[node["number"]]} if node["number"] in owner else None
        node["blockedBy"] = {"nodes": [{"number": record["number"], "state": state(record)} for record in map(lookup, depends(node)) if record]}
        found = [record for record in map(lookup, parts(node["body"])) if record]
        node["parts"] = {"nodes": [{"number": record["number"], "state": state(record),
                                    "blockedBy": {"nodes": [{"number": n, "state": state(wait)} for n in depends(record) if (wait := lookup(n))]}} for record in found]}
    return [node for node in nodes if state(node) == "open"]


# --- records


TASK_KEYS = {"created": "createdAt", "updated": "updatedAt", "closed": "closedAt"}


@dataclasses.dataclass(frozen=True)
class Task:
    """A `task.json`; `state` is `open`, `completed` or `stopped`, `fields` what a newer version wrote and this one does not know."""
    title: str
    labels: typing.List[str]
    state: str
    depends: typing.List[int]
    created: str
    updated: str
    closed: typing.Optional[str]
    fields: dict

    @classmethod
    def load(cls, stored):
        own = {key: TASK_KEYS.get(key, key) for key in cls.__dataclass_fields__ if key != "fields"}
        return cls(**{key: stored[name] for key, name in own.items()}, fields={name: value for name, value in stored.items() if name not in own.values()})

    def dump(self):
        return {**{TASK_KEYS.get(key, key): value for key, value in dataclasses.asdict(self).items() if key != "fields"}, **self.fields}


@dataclasses.dataclass(frozen=True)
class Comment:
    """A `comments/<k>.json`: `kind` (question, report, decision, event or note), `line` the words of its keyword line, `text` what follows it, `fields` its data."""
    kind: str
    line: str
    text: str
    fields: dict
    author: str
    created: str
    ref: str

    @classmethod
    def load(cls, stored):
        own = {key: stored[key] for key in ("kind", "line", "text", "author", "created", "ref")}
        return cls(**own, fields={key: value for key, value in stored.items() if key not in own})

    @classmethod
    def parse(cls, said, fields, author, created, ref):
        """The comment SAID makes, by the keyword its first line opens with; `shown` gives SAID back unchanged."""
        found = KEYED.match(said)
        if found and (found.group(2) or not found.group(3)):
            word = found.group(1)
            kind = {ASK: "question", INFORM: "report"}.get(word) or ("decision" if "decision" in fields else "event")
            line, text = (found.group(3), said[found.end():]) if found.group(3).strip() else ("", said[len(word) + 1:])
        else:
            kind, line = "note", said.split("\n", 1)[0]
            text = said[len(line):]
        return cls(kind, line, text, dict(fields), author, created, ref)

    def dump(self):
        return {**{key: value for key, value in dataclasses.asdict(self).items() if key != "fields"}, **self.fields}

    def view(self, link):
        return {**dataclasses.asdict(self), "url": link}


def shown(comment):
    """A comment's text as its writer said it."""
    word = KIND_KEYWORDS.get(comment["kind"])
    return ("" if word is None else f"{word}: " if comment["line"] else f"{word}:") + comment["line"] + comment["text"]


def keyword(text):
    found = EXACT_KEYWORD.match(text or "")
    return found and found.group(1)


def turned(line):
    """Whether a report's LINE records a look that chose to leave the way the work was on."""
    return line.startswith(MIDWAY) and not line.startswith(MIDWAY + GO_ON)


def first_line(comment):
    return next((line.strip() for line in (comment["line"] + comment["text"]).splitlines() if line.strip()), "")


def as_task(node):
    """NODE with its comments as a list, whether a list or a pane node's {nodes}."""
    comments = node.get("comments") or []
    return {**node, "comments": comments["nodes"] if isinstance(comments, dict) else comments}


def records(task):
    return [(comment["kind"], comment.get("fields") or {}, comment) for comment in as_task(task).get("comments", [])]


# --- a task's state


def questions(task):
    """Its questions, oldest first, each {ask, fields, answer (None while open), links}: a question with `again` joins the one it repeats; a decision
    with `answers` settles each it names, the owner's any, anyone else's one not asked of the owner; no other record answers."""
    found = []
    for kind, held, comment in records(task):
        if kind == "question":
            joined = next((question for question in found if stored(held.get("again", "")) in question["links"]), None)
            if joined:
                joined["links"].add(stored(comment["ref"]))
            else:
                found.append({"ask": comment, "fields": held, "answer": None, "links": {stored(comment["ref"])}})
        elif kind == "decision" and "answers" in held:
            named, owner = {stored(ref) for ref in held["answers"]}, decider_role(held.get("by", "")) == "owner"
            for question in found:
                if question["answer"] is None and (owner or question["fields"].get("asks") != "owner") and question["links"] & named:
                    question["answer"] = comment
    return found


def open_questions(task):
    return [question for question in questions(task) if question["answer"] is None]


def holder_values(task):
    return [held["holders"] for _, held, _ in records(task) if "holders" in held]


PAUSED = "Pause this until the task it waits on lands"  # the decision that puts a task down until then


def paused(task):
    """Whether TASK was put down by a pause, the owner's or one until another task, and no holder named since; a holder that closed or let go paused nothing."""
    for _, held, _ in reversed(records(task)):
        if held.get("holders"):
            return held["holders"] == [PARK_HOLDER]
        if "holders" in held and held.get("decision") == PAUSED:
            return True
    return False


def live_runs(task):
    return next((held["live_runs"] for _, held, _ in reversed(records(task)) if "live_runs" in held), None)


def tier(task):
    """`<tier>: <reason>` as TASK's newest record that sets one says it, None for none."""
    return next((held["tier"] for _, held, _ in reversed(records(task)) if "tier" in held), None)


class Wait(enum.Enum):
    """What an open task waits on, first match in this order; each value is the state the pane marks it by."""
    OWNER = "owner"  # an open question to the owner
    PARKED = "parked"  # the owner holds it
    BLOCKED = "blocked"  # a task it depends on is not completed, or each of its open parts waits so
    HELD = "held"  # a live session holds it
    READY = "ready"  # no one holds it


OWNER_WAIT = "waits on the owner"
PARKED_WAIT = "held by the owner, waits on their word"


@dataclasses.dataclass(frozen=True)
class Status:
    """`recorded` the names the latest holders record set (None when none did), `holders` those still live, `was` those gone, `wait`, `blockers`, `asking` any open question,
    `owner_since` when the oldest open question to the owner was asked."""
    recorded: typing.Optional[tuple]
    holders: typing.Optional[tuple]
    was: tuple
    wait: Wait
    blockers: tuple
    asking: bool
    owner_since: typing.Optional[str]

    @property
    def parked(self):
        return PARK_HOLDER in (self.recorded or ())

    @property
    def waits(self):
        return {Wait.OWNER: OWNER_WAIT, Wait.PARKED: PARKED_WAIT, Wait.HELD: "held", Wait.READY: "no holder"}.get(self.wait) \
            or " ".join(f"blocked by #{number}" for number in self.blockers) or "each open part blocked"


def waiting(blockers, parts=()):
    """Whether an open task waits on a task: BLOCKERS, the tasks it depends on not completed, or each of its open PARTS, each whether it is blocked."""
    return bool(blockers) or bool(parts) and all(parts)


def status(task, blockers=(), live=None, parts=()):
    """TASK's `Status`: its holders among LIVE, the live sessions' names (every recorded one when None), its wait by `waiting(BLOCKERS, PARTS)`."""
    values = holder_values(task)
    recorded = tuple(values[-1]) if values else None
    holders = None if recorded is None else recorded if live is None else tuple(name for name in recorded if name in live or name == PARK_HOLDER)
    asked = open_questions(task)
    owner = [question["ask"]["created"] for question in asked if question["fields"].get("asks") == "owner"]
    wait = Wait.OWNER if owner else Wait.PARKED if PARK_HOLDER in (recorded or ()) else Wait.BLOCKED if waiting(blockers, parts) else Wait.HELD if holders else Wait.READY
    return Status(recorded, holders, tuple(name for name in recorded or () if name not in (holders or ())), wait, tuple(blockers),
                  bool(asked), min(owner) if owner else None)


# --- decisions across a root's tree; TASKS is {number: task}, each with `body`, `state`, `parent` (a number, a {number} node or None) and `comments`


def parent_number(task):
    parent = task.get("parent")
    return parent.get("number") if isinstance(parent, dict) else parent


def decisions_of(number, task):
    return [{"task": number, "index": index, "url": comment["url"], "ref": comment["ref"], "created": comment["created"], "decision": fields["decision"],
             "decider": fields.get("by", ""), "role": decider_role(fields.get("by", "")), "supersedes": fields.get("supersedes", ""), "answers": fields.get("answers", [])}
            for index, (kind, fields, comment) in enumerate(records(task)) if kind == "decision"]


def chain(number, tasks):
    """NUMBER, then its ancestors TASKS holds, nearest first."""
    found = [number]
    while (parent := parent_number(tasks[found[-1]])) in tasks and parent not in found:
        found.append(parent)
    return found


def tree_of(root, tasks):
    return [number for number in tasks if chain(number, tasks)[-1] == root]


def replaced(every):
    return {stored(decision["supersedes"]) for decision in every if decision["supersedes"]}


def binding(number, tasks):
    """The decisions on NUMBER and its ancestors that none in the root's tree supersedes, oldest first; none once the root was stopped."""
    lineage = chain(number, tasks)
    if tasks[lineage[-1]].get("state") == "stopped":
        return []
    every = [decision for task in tree_of(lineage[-1], tasks) for decision in decisions_of(task, tasks[task])]
    superseded = replaced(every)
    return sorted((decision for decision in every if decision["task"] in lineage and stored(decision["ref"]) not in superseded),
                  key=lambda decision: (decision["created"], decision["task"], decision["index"]))


def read_tree(number, fresh):
    """{number: task} of NUMBER's root's tree, read by FRESH up each parent, then down each body's parts."""
    tasks, number, root = {}, int(number), None
    while number is not None and number not in tasks:
        if (found := fresh(number)) is None:
            raise LookupError(f"cannot read #{number}")
        tasks[number], root, number = found, number, parent_number(found)
    pending, seen = [root], {root}
    while pending:
        for part in parts(tasks[pending.pop()]["body"]):
            if part not in tasks and (found := fresh(part)) is not None:
                tasks[part] = found
            if part in tasks and part not in seen:
                seen.add(part)
                pending.append(part)
    return tasks


def decision_refusals(number, fields, tasks):
    """Why a decision of FIELDS cannot be posted on NUMBER, given its root's tree TASKS."""
    found, owner = [], decider_role(fields["by"]) == "owner"
    waiting = "; ".join(f"{question['ask']['url']}: {first_line(question['ask'])!r}" for question in open_questions(tasks[int(number)]))
    asked = {link: question["fields"].get("asks") for question in questions(tasks[int(number)]) for link in question["links"]}
    for answered in fields.get("answers", []):
        if asked.get(stored(answered)) == "owner" and not owner:
            found.append(f"{answered} asks the owner, so only a decision `--by owner`, quoting the owner's words by `--owner-said`, answers it")
        if stored(answered) not in asked:
            place = next((home for home, task in tasks.items() for comment in as_task(task)["comments"] if stored(comment["ref"]) == stored(answered)), None)
            found.append(f"`--answers` names {answered}, which is no question on #{number}" + (
                f"; post the decision on #{place}, the question's own task" if place and place != int(number) else f"; open there: {waiting}" if waiting else "; it has no open question"))
    if target := fields.get("supersedes"):
        root = chain(int(number), tasks)[-1]
        every = {stored(decision["ref"]): decision for task in tree_of(root, tasks) for decision in decisions_of(task, tasks[task])}
        if stored(target) not in every:
            found.append(f"`--supersedes` names {target}, which is no decision in #{root}'s tree")
        elif every[stored(target)]["role"] == "owner" and not owner:
            found.append(f"{target} was decided by the owner, so only a decision `--by owner`, quoting the owner's words by `--owner-said`, supersedes it")
        if later := [decision["url"] for decision in every.values() if decision["supersedes"] and stored(decision["supersedes"]) == stored(target)]:
            found.append(f"{target} is superseded already by {later[0]}; supersede that decision instead")
    return found


def decision_gaps(found):
    """The heartbeat's decision lines for the open tasks FOUND: open questions to the owner, oldest first, and a decision two later ones supersede."""
    tasks = {task["number"]: as_task(task) for task in found}
    asked = sorted(((question["ask"]["created"], number, question["ask"]) for number, task in tasks.items()
                    for question in open_questions(task) if question["fields"].get("asks") == "owner"), key=lambda item: item[0])
    lines = [line(f"question #{number} ({ask['url']}) waits on the owner: ask the owner, then record the answer by `decide` "
                  "with `--by owner --owner-said <file>` and `--answers` its url;", question=first_line(ask)) for _, number, ask in asked]
    every = [decision for number, task in tasks.items() for decision in decisions_of(number, task)]
    urls = {stored(decision["ref"]): decision["url"] for decision in every}
    for target in sorted(replaced(every)):
        later = [decision for decision in every if decision["supersedes"] and stored(decision["supersedes"]) == target]
        if len(later) > 1:
            lines.append(f"superseded twice #{later[0]['task']}: {urls.get(target, later[0]['supersedes'])} is superseded by {' and '.join(decision['url'] for decision in later)}; "
                         "keep one by a decision that supersedes the other")
    return lines


# what a judge finds as it looks back on a choice made alone
LOOKS = ("keep", "correct", "report", "early")


def lone_choices(comments):
    """The choices the team made alone among COMMENTS, the newest first: each decision with an `undo`, with `look`, the newest record of what a judge found, and `replaced`, the later
    decision that superseded it, each None for none."""
    replaced = {stored(comment["fields"]["supersedes"]): comment for comment in comments if comment["kind"] == "decision" and comment["fields"].get("supersedes")}
    looks = {stored(comment["fields"]["looks_at"]): comment for comment in sorted(comments, key=lambda comment: comment["created"]) if "looks_at" in comment["fields"]}
    found = [{"task": stored(comment["ref"])[0], "ref": comment["ref"], "url": comment["url"], "created": comment["created"], **{key: comment["fields"][key] for key in ("decision", "undo", "wrong_if")},
              "look": looks.get(stored(comment["ref"])), "replaced": replaced.get(stored(comment["ref"]))}
             for comment in comments if comment["kind"] == "decision" and "undo" in comment["fields"]]
    return sorted(found, key=lambda choice: (choice["created"], stored(choice["ref"])), reverse=True)


def binding_lines(number, tasks, asked=True):
    """What binds NUMBER now: the decisions on it and its ancestors, then, when ASKED, their open questions."""
    bound = binding(number, tasks)
    found = [f"binding decisions: {len(bound)}"]
    for decision in bound:
        links = "".join(f"; {key} {' '.join(decision[key]) if isinstance(decision[key], list) else decision[key]}" for key in ("supersedes", "answers") if decision[key])
        found.append(f"- #{decision['task']} {decision['decider']}: {decision['decision']} ({decision['url']}){links}")
    if asked:
        open_ones = [(task, question) for task in chain(number, tasks) for question in open_questions(tasks[task])]
        found.append(f"open questions: {len(open_ones)}")
        found += [f"- #{task} to the {question['fields'].get('asks') or 'manager'}: {first_line(question['ask'])} ({question['ask']['url']})" for task, question in open_ones]
    return found


# --- the text a writer hands in


def defects(kind, text, old="", scripts=()):
    """The defects of TEXT written by KIND (title, comment, decide, resolve, file, edit-body, reason), each a sentence ending in its fix; one OLD
    already held does not count, so an edit that fixes a body is never blocked. SCRIPTS are the plugin's scripts, which no line may run after a `cd`."""
    after_cd = re.compile(r"(?:^|[^\w-])(?:cd|pushd)[ \t]+(?!~[ \t;&|])[^;&|\n]+?[ \t]*(?:&&|;)[^\n]*?(?:" + "|".join(map(re.escape, scripts)) + ")") if scripts else None
    held = {signature for signature, _ in _defects(kind, old, after_cd)} if old else set()
    return [sentence for signature, sentence in _defects(kind, text or "", after_cd) if signature not in held]


def _defects(kind, text, after_cd):
    """[(signature, sentence)] of TEXT, the signature free of the line number so an edit that moves a line keeps it."""
    if kind == "title":
        return plain("title", text) if text.strip() else [("empty", "the title is empty; write what the task does in a few words")]
    if kind == "reason":
        one = re.fullmatch(r"[^\n]*\S[^\n]*", text.strip("\n")) and not EXACT_KEYWORD.match(text)
        return [] if one else [("reason", f"`--reason` takes one line saying what changed, with no keyword, which the script writes as `{ANSWER}:`")]
    found = [(f"fence {name}", f"a line opens a `{name}` fence, and a text carries no data; pass its values as options: {FENCE_OPTIONS[name]}")
             for name in dict.fromkeys(FENCE.findall(text))]
    if kind in VERB_KEYWORDS:
        first, own = EXACT_KEYWORD.match(text), VERB_KEYWORDS[kind]
        if first.group(1) not in own if first else kind == "comment":
            found.append(("keyword", f"the first line does not open with {' or '.join(f'`{word}:`' for word in own)}"))
    found += [(f"cd {line.strip()}", f"a line runs a teamwork script after a `cd`; pass `--repository <folder>` instead: {line.strip()[:80]}")
              for line in text.split("\n") if after_cd and after_cd.search(line)]
    if kind in ("file", "edit-body"):
        found += plain("summary line", summary_line(text))
        for item in ITEM.findall(sections(text).get("done", "")):
            name = CRITERION.match(item).group(3)
            words = len(name.split()) if name else policy.SENTENCE_MIN_WORDS
            found += (plain("criterion name", name) if name else []) + ([] if words >= policy.SENTENCE_MIN_WORDS else [
                (f"sentence {name}", f"the criterion name `{name}` has {words} words; write a sentence of at least {policy.SENTENCE_MIN_WORDS} words, as Plain words says")])
    if kind in (*VERB_KEYWORDS, "file", "edit-body") and not re.sub(r"\A(\s*[A-Z]+:)*", "", text).strip():
        found.append(("empty", "the text is empty or holds its keyword alone; write what it says, and check the file was written"))
    elif kind == "decide":
        found += plain("decision", next((line.strip() for line in re.sub(r"^\s*[A-Z]+:", "", text.strip()).splitlines() if line.strip()), ""))
        if JUDGE_NOTE.search(text):
            found.append(("judge note", "the text opens a judge note, which a worker would read; pass the note by `--judge-note <file>`; only these words first in a line, or first in a sentence "
                                        "with a colon after them, are refused, so a sentence may mention a judge note further on"))
    return found


def summary_line(body):
    """A body's first paragraph on one line; none when the body opens with a heading."""
    first = (body or "").replace("\r\n", "\n").strip().split("\n\n")[0]
    return "" if first.startswith("#") else " ".join(first.split())


def plain(what, text):
    """[(signature, sentence)] of the Plain words caps TEXT breaks; the signature holds the text, so an older line left as it was never blocks an edit."""
    raw, text = text or "", " ".join((text or "").split())
    found = [f"the {what} names {' '.join(TASK_NUMBER.findall(text))}; name that task in words"] if TASK_NUMBER.search(text) else []
    if what == "title" and len(raw) > policy.TITLE_CHARS:
        found.append(f"the title has {len(raw)} characters; cut it to {policy.TITLE_CHARS}")
    if what != "title" and len(text.split()) > policy.SENTENCE_WORDS:
        found.append(f"the {what} has {len(text.split())} words; cut it to {policy.SENTENCE_WORDS} and move the detail to the body")
    if what != "title" and len(BREAK.findall(text)) > policy.SENTENCE_BREAKS:
        label = re.match(r"\w+:", text)
        found.append(f"the {what} joins ideas by {len(BREAK.findall(text))} of `,` `;` `:`; keep at most {policy.SENTENCE_BREAKS}{f' and drop the opening label `{label[0]}`' if label else ''}")
    return [(f"plain {what} {text}", f"{sentence}, as Plain words says") for sentence in found]


def fence_after(line, fence):
    """The marker of the code fence open after LINE, given FENCE, the one open before it or None: only a marker of the same character and at least its length closes one,
    so an example that shows a fence stays an example."""
    found = CODE_FENCE.match(line)
    if not found or fence and not found[1].startswith(fence):
        return fence
    return None if fence else found[1]


def sections(text):
    """{role: text} of the sections the grammar names, read outside code fences, so a fenced example is no heading, item or `Path:` line."""
    lines, fence = [], None
    for line in (text or "").split("\n"):
        before, fence = fence, fence_after(line, fence)
        lines.append("" if before or fence else line)
    found = re.findall(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", "\n".join(lines), re.M | re.S)
    return {SECTIONS[heading.strip()]: body for heading, body in found if heading.strip() in SECTIONS}


def form_defects(text):
    """[(line number, line, defect)] of each line `sections` and ITEM would skip or misread: an unknown `## ` heading, a criterion outside Definition of done, and in it an
    indented criterion, an item under a marker ITEM does not read, a continuation line or a malformed part; and a fence never closed."""
    found, section, fence, opened = [], None, None, None
    for number, line in enumerate(text.splitlines(), 1):
        before, fence = fence, fence_after(line, fence)
        if before or fence:
            opened = opened if before else (number, line)
        elif heading := HEADING.match(line):
            section = SECTIONS.get(heading[1].strip())
            found += [(number, line, "unknown heading")] if section is None else []
        elif section == "done":
            item = ITEM.match(line)
            defect = ("indented criterion" if INDENTED.match(line) else "unread list item" if UNREAD_MARKER.match(line) else "continuation line" if re.match(r"\s+\S", line)
                      else "malformed part" if item and CRITERION.match(item[1]).group(2) == "task" and not PART.match(line) else None)
            found += [(number, line, defect)] if defect else []
        elif LOOSE.match(line):
            found.append((number, line, "loose criterion"))
    return found + ([(*opened, "unclosed fence")] if fence else [])


def done_items(text):
    """(criteria, parts) of TEXT's Definition of done: each criterion's CRITERION groups, never a `[task]` item, and its parts' numbers, each once."""
    done = sections(text).get("done", "")
    found = [CRITERION.match(item).groups() for item in ITEM.findall(done)]
    return [groups for groups in found if groups[1] != "task"], list(dict.fromkeys(int(n) for n in PART.findall(done)))
