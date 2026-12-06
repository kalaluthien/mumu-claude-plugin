"""A task's latest state, composed from its body and the kinds and fields of its comments, which board-record-schema.json names."""
import difflib
import functools
import json
import pathlib
import re

import board_refs
import team_names


SKILL = pathlib.Path(__file__).resolve().parents[1] / "skills" / "kick-off"
GRAMMAR = SKILL / "references" / "task-grammar.md"
SCHEMA = json.loads((SKILL / "assets" / "board-record-schema.json").read_text())
# the word a comment's text opens with as its writer says it: a question, a decision or an event, a report
ASK, ANSWER, INFORM = "BLOCKED", "DECIDED", "REPORTED"
# the line run-criteria.py opens its table with after `REPORTED: `, which the owner's gap lines leave out as a step of the worker's own work
CRITERIA_REPORT = "criteria at "
KEYWORDS = (ASK, ANSWER, INFORM)
SECTIONS = {"Goal": "goal", "Definition of done": "done"}
ITEM = re.compile(r"^(?:\d+\.|[-*])\s+(.*)$", re.M)
# a criterion `[check] **<name>**: <details>`, after a task-list box when one marks it met; one filed before names were asked for is its own name
CRITERION = re.compile(r"^(?:\[([ xX])\]\s+)?(?:\[(\w+)\]\s+)?(?:\*\*(.+?)\*\*:?\s*)?(.*)$")
HEADING = re.compile(r"^## (.*)$")
# a criterion ITEM cannot read, since it starts past the line's start
INDENTED = re.compile(r"^\s+(?:\d+\.|[-*])\s+(?:\[[ xX]\]\s+)?\[\w+\]")
CODE_FENCE = re.compile(r"^\s*(?:```|~~~)")
# a part, as the grammar writes it: `N. [task] #n <title>` at the line's start
PART = re.compile(r"^\d+\.\s+\[task\]\s+#(\d+)\s+\S", re.M)
# in Definition of done, a list marker ITEM does not read, so its line would be dropped unread
UNREAD_MARKER = re.compile(r"^\s*(?:\+|\d+\))\s+\S")
# a run of n backticks closes only on a run of exactly n, so a ``…`` span may hold single backticks
SPAN = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)")
EXACT_KEYWORD = re.compile(r"^\s*(" + "|".join(KEYWORDS) + r"):")
# the one wait the pane highlights, since only the owner's answer is the owner's to give
OWNER_WAIT = "waits on the owner"
PARK_HOLDER = "owner"  # the holder that parks a task: kept, and not to be started before the owner's word
PARKED_WAIT = "held by the owner, waits on their word"
DIFF = re.compile(r"^(`{3,})diff\n(.*?)^\1$", re.M | re.S)
# a data fence at a line's start, which a text may not hold, since every datum is an option
FENCE = re.compile(r"^```(teamwork|decision)[ \t]*$", re.M)
FENCE_OPTIONS = {"teamwork": "`hold <task> --holders <names>`, `depend <task> --depends <numbers>`, `comment --asks owner` or `decide --live-runs <n>`",
                 "decision": "`decide --decision <sentence> [--by owner --owner-said <file>] [--judge-note <file>] [--supersedes <url>] [--answers <url>]`"}
# the keyword each posting verb opens its text with; a comment asks or informs
VERB_KEYWORDS = {"comment": (ASK, INFORM), "decide": (ANSWER,), "resolve": (INFORM,)}
# the Plain words caps on a title, a summary line and a decision: the live board's plain summary lines and decisions ran to 20 words, its dense
# ones from 23, and a second `,` `;` or `:` joined a further idea in every dense line a fresh reader marked
TITLE_CHARS = 40
SENTENCE_WORDS = 20
SENTENCE_MIN_WORDS = 5  # a subject, a verb and what it acts on, with an article or a modifier
SENTENCE_BREAKS = 1
TASK_NUMBER = re.compile(r"#\d+\b")
BREAK = re.compile(r"[,;:](?=\s)")
TYPES = {"object": dict, "array": list, "string": str, "integer": int}
# a judge note in a decision's text, in any spelling, where a worker would read it; the note goes in its own field
JUDGE_NOTE = re.compile(r"judge[\s_-]*notes?\b", re.I)


def keyword(text):
    """The keyword a text a writer hands in opens with, or None when its first line opens with none."""
    found = EXACT_KEYWORD.match(text or "")
    return found and found.group(1)


def first_line(comment):
    """A comment's first line of words after its keyword, the line after a keyword line that holds none."""
    return next((line.strip() for line in (comment["line"] + comment["text"]).splitlines() if line.strip()), "")


class Refused(LookupError):
    """A record the schema refuses, so nothing was written."""


def invalid(value, schema, name="the record"):
    """Why VALUE breaks SCHEMA, read for its type, enum, pattern, minimum, items, properties, required and additionalProperties; None when it keeps it."""
    if "anyOf" in schema:
        refusals = [invalid(value, {"description": schema.get("description"), **choice}, name) for choice in schema["anyOf"]]
        return refusals[0] if all(refusals) else None
    kind = schema.get("type")
    wrong = "enum" in schema and value not in schema["enum"] or kind and (not isinstance(value, TYPES[kind]) or isinstance(value, bool)) \
        or "pattern" in schema and not re.search(schema["pattern"], value) or "minimum" in schema and value < schema["minimum"]
    if wrong:
        return f"{name} is {value!r}, which does not fit: {schema.get('description') or schema.get('title')}"
    if kind == "array":
        return next(filter(None, (invalid(item, {"description": schema.get("description"), **schema["items"]}, name) for item in value)), None)
    if kind == "object":
        known = schema["properties"]
        if stray := [key for key in value if key not in known] if schema.get("additionalProperties") is False else []:
            return f"{name} holds `{stray[0]}`, which is none of: {' '.join(known)}"
        if missing := [key for key in schema.get("required", ()) if key not in value]:
            return f"{name} lacks `{missing[0]}`"
        return next(filter(None, (invalid(value[key], known[key], f"`{key}`") for key in value)), None)
    return None


@functools.lru_cache(maxsize=None)
def script_after_cd():
    """The pattern of a teamwork script run after a `cd` in one command line, which a plugin script reaches by `--repository` instead, but for a `cd ~`; built from the plugin's script names."""
    names = sorted({path.name for path in SKILL.parents[1].rglob("*.py") if re.fullmatch(r"[a-z]+-[a-z-]+\.py", path.name) and "fixtures" not in path.parts})
    return re.compile(r"(?:^|[^\w-])(?:cd|pushd)[ \t]+(?!~[ \t;&|])[^;&|\n]+?[ \t]*(?:&&|;)[^\n]*?(?:" + "|".join(map(re.escape, names)) + ")")


def defects(kind, text, old=""):
    """The defects of TEXT written by KIND (title, comment, decide, resolve, file, edit-body, reason), each a plain sentence ending in its fix; none
    when it reads as meant. A defect OLD already held does not count, so an edit that fixes a body is never blocked."""
    found = _defects(kind, text or "")
    held = [signature for signature, _ in _defects(kind, old)] if old else []
    return [sentence for signature, sentence in found if signature not in held]


def _defects(kind, text):
    """[(signature, sentence)] of TEXT, the signature free of the line number so an edit that moves a line keeps it."""
    if kind == "title":
        return plain("title", text) if text.strip() else [("empty", "the title is empty; write what the task does in a few words")]
    if kind == "reason":
        # the script writes the keyword itself, so a reason that opens with one is the old keyword line handed in its place
        one = re.fullmatch(r"[^\n]*\S[^\n]*", text.strip("\n")) and not EXACT_KEYWORD.match(text)
        return [] if one else [("reason", f"`--reason` is not one line that says what changed, with no keyword, which the script puts first as `{ANSWER}:`; "
                                          "write `--reason '<what changed and why>'`")]
    found = [(f"fence {name}", f"a line opens a `{name}` fence, and a text carries no data; drop the fence and pass its values as options: {FENCE_OPTIONS[name]}")
             for name in dict.fromkeys(FENCE.findall(text))]
    if kind in VERB_KEYWORDS:
        first, own = EXACT_KEYWORD.match(text), VERB_KEYWORDS[kind]
        # `decide` and `resolve` put their keyword first themselves, so only a text that opens with another verb's is refused
        if first.group(1) not in own if first else kind == "comment":
            found.append(("keyword", f"the first line does not open with {' or '.join(f'`{word}:`' for word in own)}; a comment opens `{ASK}:` to ask a question "
                          f"with its options or `{INFORM}:` to say anything else, and `decide` posts a `{ANSWER}:`"))
    found += [(f"cd {line.strip()}", f"a line runs a teamwork script after a `cd`, which a hook may deny and a worktree's shell never needs: drop the `cd` and pass `--repository <folder>`, or `git -C <folder>`: {line.strip()[:80]}")
              for line in text.split("\n") if script_after_cd().search(line)]
    if kind in ("file", "edit-body"):
        found += heading_defects(text) + body_defects(text)
    if kind in (*VERB_KEYWORDS, "file", "edit-body") and not re.sub(r"\A(\s*[A-Z]+:)*", "", text).strip():
        # a shell write that failed leaves an empty file, which would post as a bare keyword
        found.append(("empty", "the text is empty or holds its keyword alone; write what it asks, decides or reports, and check the file was written"))
    elif kind == "decide":
        found += plain("decision", next((line.strip() for line in re.sub(r"^\s*[A-Z]+:", "", text.strip()).splitlines() if line.strip()), ""))
        if JUDGE_NOTE.search(text):
            found.append(("judge note", "the text names a judge note, which a worker would read there; pass the note by `--judge-note <file>`, which a worker's read leaves out"))
    return found


def heading_defects(text):
    """[(signature, sentence)] of a body's section headings: one misspelt, or one that appears twice."""
    found, headings, names = [], {}, {name.lower(): name for name in SECTIONS}
    for number, line in enumerate(text.split("\n"), 1):
        heading = re.match(r"^#{1,6}\s*([A-Za-z].*?)\s*$", line)
        close = heading and difflib.get_close_matches(re.sub(r"\s*(\(.*\)|:)$", "", heading.group(1)).lower(), list(names), 1, 0.85)
        if close:
            section = names[close[0]]
            headings[section] = headings.get(section, 0) + (line == f"## {section}")
            if line != f"## {section}":
                found.append((f"heading {line}", f"line {number}, `{line}`, misspells a section heading; write exactly `## {section}`"))
    return found + [(f"repeated {section}", f"`## {section}` appears {count} times; keep one and merge the rest into it") for section, count in headings.items() if count > 1]


def body_defects(text):
    """[(signature, sentence)] of a body's summary line and the names of its criteria."""
    found = plain("summary line", summary_line(text))
    for item in ITEM.findall(sections(text).get("done", "")):
        name = CRITERION.match(item).group(3)
        found += plain("criterion name", name) + sentence("criterion name", name) if name else []
    return found


def summary_line(body):
    """A body's summary line, its first paragraph's lines joined; none when the body opens with a heading."""
    first = (body or "").replace("\r\n", "\n").strip().split("\n\n")[0]
    return "" if first.startswith("#") else " ".join(first.split())


def plain(what, text):
    """[(signature, sentence)] of the Plain words caps TEXT, a title, summary line or decision, breaks; the signature holds the text, so
    an edit that leaves an older line as it was is never blocked by it."""
    raw = text or ""
    text, found = " ".join(raw.split()), []
    named = TASK_NUMBER.findall(text)
    if named:
        found.append(f"the {what} names {' '.join(named)}; say what that task is in words and put its number in the body")
    # a title is stored as written, so its cap counts every character written
    if what == "title" and len(raw) > TITLE_CHARS:
        found.append(f"the title has {len(raw)} characters; cut it to {TITLE_CHARS}")
    if what != "title" and len(text.split()) > SENTENCE_WORDS:
        found.append(f"the {what} has {len(text.split())} words; cut it to {SENTENCE_WORDS} words with one idea, and move the detail to the body")
    if what != "title" and len(BREAK.findall(text)) > SENTENCE_BREAKS:
        found.append(f"the {what} joins ideas by {len(BREAK.findall(text))} of `,` `;` `:`; keep one idea, with at most {SENTENCE_BREAKS}")
    return [(f"plain {what} {text}", f"{sentence}, as Plain words says") for sentence in found]


def sentence(what, text):
    """[(signature, sentence)] when TEXT is too short to be a complete sentence, which holds a subject, a verb and what it acts on; the signature holds the text, as in plain."""
    words = len(text.split())
    if words >= SENTENCE_MIN_WORDS:
        return []
    return [(f"sentence {what} {text}", f"the {what} `{text}` has {words} word{'' if words == 1 else 's'}, a label and no complete sentence; write what holds, with a subject, a verb and what it acts on, in at least {SENTENCE_MIN_WORDS} words, as Complete sentence says")]


def unfenced(text):
    """TEXT with each line of a code fence, its fence lines too, left blank, so an example a fence shows is never read as a heading, an item or a `Path:` line."""
    lines, fenced = [], False
    for line in (text or "").split("\n"):
        fence = bool(CODE_FENCE.match(line))
        lines.append("" if fenced or fence else line)
        fenced ^= fence
    return "\n".join(lines)


def sections(text):
    """{role: text} of the sections it carries, by the heading the grammar names, read outside fences."""
    found = re.findall(r"^## ([^\n]+)\n(.*?)(?=^## |\Z)", unfenced(text), re.M | re.S)
    return {SECTIONS[heading.strip()]: body for heading, body in found if heading.strip() in SECTIONS}


def form_defects(text):
    """[(line number, line, defect)] of each line of TEXT that sections and ITEM would skip or misread: a `## ` heading the grammar does not name,
    whose section is dropped, and in Definition of done a criterion indented, which ITEM never reads, a list item under a marker ITEM does not read, another indented line, which no criterion holds since each is read from its own line, and a
    `[task]` item not written `N. [task] #n <title>`, which no reader counts as a part; and a fence never closed, which hides every line after it."""
    found, section, fenced, opened = [], None, False, None
    for number, line in enumerate(text.splitlines(), 1):
        if CODE_FENCE.match(line):
            fenced, opened = not fenced, (number, line)
        elif fenced:
            continue  # sections reads outside fences, so a fence's example is no structure
        elif heading := HEADING.match(line):
            section = SECTIONS.get(heading[1].strip())
            if section is None:
                found.append((number, line, "unknown heading"))
        elif section == "done" and INDENTED.match(line):
            found.append((number, line, "indented criterion"))
        elif section == "done" and UNREAD_MARKER.match(line):
            found.append((number, line, "unread list item"))
        elif section == "done" and re.match(r"\s+\S", line):
            found.append((number, line, "continuation line"))
        elif section == "done" and (item := ITEM.match(line)) and CRITERION.match(item[1]).group(2) == "task" and not PART.match(line):
            found.append((number, line, "malformed part"))
    # a fence never closed hides every line after it, a criterion among them, so nothing tells an example from a swallowed criterion
    return found + ([(*opened, "unclosed fence")] if fenced else [])


def done_items(text):
    """(criteria, parts) of TEXT's Definition of done, read once: each criterion's CRITERION groups, a `[task]` item never among them, and the numbers of
    its parts, each once."""
    done = sections(text).get("done", "")
    criteria = [CRITERION.match(item).groups() for item in ITEM.findall(done)]
    return [groups for groups in criteria if groups[1] != "task"], list(dict.fromkeys(int(n) for n in PART.findall(done)))


def fields(comment):
    """A comment's fields, as board-record-schema.json names them and `use-board.py` stored them."""
    return comment.get("fields") or {}


def records(task):
    """Each comment as (kind, fields, comment), oldest first."""
    return [(comment["kind"], fields(comment), comment) for comment in task.get("comments", [])]


def role(decider):
    """`owner`; `manager` for a session named `<project>-manager`, or `<project>-manager-next`, the name Succession gives; else `worker`."""
    return "owner" if decider == "owner" else "manager" if decider == "manager" or team_names.role(decider.removesuffix("-next")) == "manager" else "worker"


def questions(task):
    """Its questions, oldest first, each {'ask': the question comment that opened it, 'fields': its fields, 'answer': the comment that settles it or None,
    'links': the refs of every ask it holds, as `board_refs.stored` reads them}. A question with `again` joins the question that ref names, so one question
    holds each ask posted for it. A decision or event with `answers` settles each question its refs name, when its decider may answer it: the owner any,
    anyone else any not asked of the owner; an old event answers any. One with no `answers` settles none."""
    found = []
    for kind, held, comment in records(task):
        if kind == "question":
            again = board_refs.stored(held.get("again", ""))
            joined = next((question for question in found if again in question["links"]), None)
            if joined:
                joined["links"].add(board_refs.stored(comment["ref"]))
            else:
                found.append({"ask": comment, "fields": held, "answer": None, "links": {board_refs.stored(comment["ref"])}})
        elif kind in ("decision", "event") and "answers" in held:
            named, decider = {board_refs.stored(ref) for ref in held["answers"]}, role(held.get("by", ""))
            for question in found:
                allowed = kind == "event" or decider == "owner" or question["fields"].get("asks") != "owner"
                if question["answer"] is None and allowed and question["links"] & named:
                    question["answer"] = comment
    return found


def open_questions(task):
    return [question for question in questions(task) if question["answer"] is None]


def holder_values(task):
    """Each holders value set, oldest first, as a list of names."""
    return [held["holders"] for _, held, _ in records(task) if "holders" in held]


def parked(task):
    """Whether the latest holders parks TASK, a raw board record."""
    return PARK_HOLDER in ((holder_values(task) or [[]])[-1])


def live_runs(task):
    """The latest `live_runs` count a record set, or None when none did."""
    return next((held["live_runs"] for _, held, _ in reversed(records(task)) if "live_runs" in held), None)


def compose(task, blockers=(), live=None):
    """{'holders': the latest names among LIVE, the live sessions' names, every recorded one when LIVE is None, as when the host gives no list, or None when no record ever set them;
    'was': the recorded names no longer live; 'waits': its wait line, in the grammar's order;
    'parked': whether the owner holds it back with no question to them open, which would need their answer first;
    'done': the body's criteria, each {'met': True, False or None when it has no box, 'kind', 'name', 'detail'}}."""
    recorded = (holder_values(task) or [None])[-1]
    holders = recorded if recorded is None or live is None else [name for name in recorded if name in live or name == PARK_HOLDER]
    was = [name for name in recorded or [] if name not in holders]
    if any(question["fields"].get("asks") == "owner" for question in open_questions(task)):
        waits = OWNER_WAIT
    elif parked(task):
        waits = PARKED_WAIT
    elif blockers:
        waits = " ".join(f"blocked by #{number}" for number in blockers)
    else:
        waits = "held" if holders else "no holder"
    # the body alone, since a section is edited there with its diff posted as a comment
    current = sections(task.get("body"))
    done = [dict(zip(("box", "kind", "name", "detail"), CRITERION.match(item).groups())) for item in ITEM.findall(current.get("done", ""))]
    done = [{"met": criterion["box"] and criterion["box"] != " ", "kind": criterion["kind"] or "", "name": criterion["name"] or criterion["detail"], "detail": criterion["detail"] if criterion["name"] else ""}
            for criterion in done]
    return {"holders": holders, "was": was, "waits": waits, "parked": waits == PARKED_WAIT, "done": done}
