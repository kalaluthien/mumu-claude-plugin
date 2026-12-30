"""The board: the tree of the commit `refs/teamwork-blackboard` names in the store of the current folder's repository, shared by every worktree. A task is a folder
`<scope>/<n>/` (`<n>/` at the root) holding `task.json`, `body.md` and `comments/<k>.json`, `<k>` in four digits, each a `model` record; a task's parts live in its body.
Each write is one commit, swapped in only while the ref still names the commit it read, else run again, so concurrent writers never lose a record,
and every write passes the gate `rules.write_refusals`, signed by the writing session's name. A record read here has `number`, `title`, `body`, `url`,
`scope`, `labels`, `state`, `parent`, `depends`, `createdAt`, `closedAt` and `comments`, each as `model.Comment.view` gives it."""
import dataclasses
import functools
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.parse

import agent
import compatibility
import forecast
import landing
import model
import policy
import rules
import session
import shell
import store

SKILL = pathlib.Path(__file__).resolve().parents[1] / "skills" / "kick-off"
GRAMMAR = SKILL / "references" / "task-grammar.md"
REF = model.REF
RECORD = "task.json"
FLOOR = "floor"  # the number a copied board's newest task had, so no new task reuses one
LINKS = ("again", "supersedes", "answers")


@functools.cache
def script_names():
    """The plugin's script names, which a text may not run after a `cd`."""
    return tuple(sorted({path.name for path in SKILL.parents[1].rglob("*.py") if re.fullmatch(r"[a-z]+-[a-z-]+\.py", path.name) and "fixtures" not in path.parts}))


def defects(kind, text, old=""):
    return model.defects(kind, text, old, script_names())


def body_sha(text):
    """The first 12 hex digits of TEXT's sha-256, CRLF read as LF, so an edit refuses a body made from one that changed since."""
    return hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()[:12]


# --- links: `git+file://<git common dir>/teamwork/store.git/refs/teamwork-blackboard/<scope>/<n>`, percent-encoded, then `#comment-<k>`


RECORD_URL = re.compile(rf"{re.escape(model.SCHEME)}://([!-~]*?)/{REF}/(?:[\w.%-]+/)*(\d+)#comment-(\d+)", re.A)


def missing_records(text):
    """Each record url in TEXT whose board, on this machine, holds no such record; a board that cannot be read, or is in another format, counts as holding it."""
    found, held = [], {}
    for named in RECORD_URL.finditer(text):
        folder = pathlib.Path(compatibility.repository(urllib.parse.unquote(named[1]))) / store.NAME / store.GIT
        if "\0" in str(folder):  # no path holds one
            continue
        if folder not in held:
            listed = store.git(folder, "ls-tree", "-r", "--name-only", REF, check=False)
            held[folder] = None if listed.returncode or not compatibility.newest(store.mark(folder, REF)) else set(re.findall(r"(\d+)/comments/0*(\d+)\.json$", listed.stdout.decode(errors="replace"), re.M))
        if held[folder] is not None and (named[2], named[3]) not in held[folder]:
            found.append(named[0])
    return found


class ForeignRef(ValueError):
    """Why a text names no task of this board, a clause following the text."""


def common():
    found = shell.common_folder()
    return str(found) if found else None


def url(scope, number, comment=None):
    path = "/".join(part for part in (f"{common()}/{store.NAME}/{store.GIT}", REF, scope, str(number)) if part)
    return f"{model.SCHEME}://{urllib.parse.quote(path)}" + (f"#comment-{comment}" if comment is not None else "")


def home_of(text):
    """The checkout whose board or changes, on this machine, the url TEXT names; None for a url of this repository or any other text."""
    here, found, _ = urllib.parse.unquote(urllib.parse.urlsplit(text).path).partition(f"/{store.CHANGES if f'/{store.CHANGES}/' in text else REF}/") if text.startswith(f"{model.SCHEME}://") and text.isprintable() else ("", "", "")
    folder = pathlib.Path(compatibility.repository(here))
    return str(folder.parent) if found and folder.name == ".git" and folder.is_dir() and str(folder) != common() else None


def task_ref(text):
    """The `model.TaskRef` a `7`, `#7` or this board's link names; ForeignRef for any other text, naming the board a link belongs to."""
    if found := model.NUMBER.fullmatch(text):
        return model.TaskRef(None, int(found.group(1)), None)
    try:
        parts = urllib.parse.urlsplit(text)
    except ValueError:
        parts = None
    # urlsplit drops a tab, a line break and a leading space, so it would read a padded url as the bare one
    if not parts or not parts.scheme or text != text.strip() or not text.isprintable():
        raise ForeignRef("names no task; give its number or its url")
    here, found_ref, tail = urllib.parse.unquote(parts.path).partition(f"/{REF}/")
    mine = common()
    if change := re.fullmatch(rf".*/{store.CHANGES}/(\d+)(?:\.json)?", parts.path):
        raise ForeignRef(f"is a change, not a task: read it by `use-landing.py read {change[1]}" + (f" {shell.FLAG} {home}`" if (home := home_of(text)) else "`"))
    if parts.scheme != model.SCHEME or not found_ref:
        raise ForeignRef(f"belongs to {parts.netloc or parts.scheme}, not to this board, which is {mine}")
    if compatibility.repository(here) != mine:
        raise ForeignRef(f"belongs to the board of {here}, not to this board, which is {mine}" + (f"; name it by `{shell.FLAG} {home}`" if (home := home_of(text)) else ""))
    task, comment = model.TASK.fullmatch(tail), re.fullmatch(r"comment-(\d+)", parts.fragment) if parts.fragment else None
    if not task or parts.query or (parts.fragment and not comment):
        raise ForeignRef("is no task link of this board: it ends `<scope>/<n>` or `<scope>/<n>#comment-<k>`")
    return model.TaskRef(task.group(1) or "", int(task.group(2)), int(comment.group(1)) if comment else None)


def task_number(text):
    """The task number TEXT names, as `task_ref` reads it; the parser of every `<task>` argument."""
    return task_ref(text).number


# --- scope: a project's records live in the top-level folder named like it, else the repository root ('')


def top():
    found = shell.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if found.returncode or not found.stdout.strip():
        raise LookupError("a board scope needs a git repository: run this inside a project's checkout")
    return pathlib.Path(found.stdout.strip())


def script_text(path):
    """The text of the file PATH names inside this checkout, else None."""
    try:
        root = top().resolve()
    except LookupError:
        return None
    file = (root / path).resolve()
    return file.read_text(errors="replace") if file.is_relative_to(root) and file.is_file() else None  # a script elsewhere is not this repository's to read


def scoped(project):
    """The folder whose tasks are PROJECT's: its own top-level folder, else '' the repository root."""
    return project if project and "/" not in project and not project.startswith(".") and not project.isdigit() and (top() / project).is_dir() else ""


def check_scope(folder):
    clean = folder.strip("/")
    parts = clean.split("/") if clean else []
    if any(part in ("", ".", "..") or part.startswith(".") or part.isdigit() for part in parts) or (parts and not (top() / clean).is_dir()):
        raise LookupError(f"--scope {folder!r} names no folder of this repository: give a folder path from its root, or '' for the root")
    return clean


def default_scope():
    """A manager's own project folder, else the root."""
    name = session.own_name()
    return scoped(model.project(name)) if model.role_of(name) == model.Role.MANAGER else ""


def within(folder, scope):
    """Whether FOLDER belongs to SCOPE: the folder and below, but the root scope holds only the root's own records."""
    return folder == scope or (scope != "" and folder.startswith(scope + "/"))


# --- the store


class Board(store.Ref):
    """The board's ref, with the folder of each task and what each folder holds."""

    def loaded(self):
        self.folders, self.places = {}, {}
        for path in self.files:
            parts = path.split("/")
            for depth in range(len(parts)):
                self.folders.setdefault("/".join(parts[:depth]), set()).add(parts[depth])
            if parts[-1] == RECORD and len(parts) >= 2 and parts[-2].isdigit():
                self.places[int(parts[-2])] = "/".join(parts[:-2])

    def children(self, folder):
        staged = {path[len(folder) + 1:].split("/")[0] for path in self.pending or {} if path.startswith(folder + "/")}
        return sorted(set(self.folders.get(folder, ())) | staged)

    def staged(self):
        """{number: scope} of the tasks the running change has written so far."""
        return {int(parts[-2]): "/".join(parts[:-2]) for parts in (path.split("/") for path in self.pending or ())
                if len(parts) >= 2 and parts[-2].isdigit() and parts[-1] in (RECORD, "body.md")}

    def place(self, number):
        return self.staged().get(number, self.places.get(number))

    def url(self, path):
        scope, _, number = path.rpartition("/")
        return url(scope, int(number))


STORE = Board(REF)


def numbers():
    return sorted({*STORE.places, *STORE.staged()})


def home(number):
    folder = STORE.place(int(number))
    if folder is None:
        raise FileNotFoundError(f"no task #{number}")
    return f"{folder}/{int(number)}" if folder else str(int(number))


def next_number():
    try:
        floor = int(STORE.read(FLOOR))
    except (OSError, ValueError):
        floor = 0
    return max(max(numbers(), default=0), floor) + 1


def meta(number):
    return json.loads(STORE.read(f"{home(number)}/{RECORD}"))


def save(number, **change):
    old = meta(number) if change.get("createdAt") is None else {}
    STORE.stage(f"{home(number)}/{RECORD}", json.dumps(model.Task.load({**old, **change, "updatedAt": shell.stamp()}).dump()))


def comment_paths(number):
    folder = f"{home(number)}/comments"
    return [f"{folder}/{name}" for name in STORE.children(folder) if name.endswith(".json")]


def record(number, comments=True, owners=None):
    """NUMBER's record; OWNERS, the parents by part from `owners()`, spares a read of every body when many records are read."""
    task, folder = meta(number), home(number)
    address, text = STORE.url(folder), STORE.read(f"{folder}/body.md")
    notes = []
    for path in comment_paths(number) if comments else []:
        comment = model.Comment.load(json.loads(STORE.read(path)))
        notes.append(comment.view(f"{address}#comment-{model.stored(comment.ref)[1]}"))
    return {"number": number, "title": task["title"], "body": text, "url": address, "scope": STORE.place(number), "state": task["state"],
            "depends": model.depends(task), "createdAt": task["createdAt"], "closedAt": task["closedAt"], "labels": task["labels"],
            "parent": parent_of(number) if owners is None else owners.get(number), "comments": notes}


def tasks(state="open", project=None, comments=True, since=None):
    """The tasks newest first, STATE `open`, `closed` or `all`, in PROJECT's folder and below when given, updated since SINCE (an ISO time) when given."""
    STORE.view()
    scope = scoped(project) if project else None
    keep = lambda number: (state == "all" or (state == "open") == (meta(number)["state"] == "open")) and (scope is None or within(STORE.place(number), scope)) \
        and (not since or meta(number)["updatedAt"] >= since)
    parents = owners()
    return [record(number, comments, parents) for number in reversed(numbers()) if keep(number)]


def lone_choices(project=None):
    """The choices made alone on every task, closed ones too, or on those in PROJECT's folder and below, as `model.lone_choices` gives them."""
    STORE.view()

    def build():
        marks = tuple(f'\n "{key}": ' for key in ("undo", "supersedes", "looks_at"))  # as `write_comment` lays a record out, so no other record is parsed
        found = []
        for path, text in {**STORE.files, **(STORE.pending or {})}.items():
            if "/comments/" in path and any(mark in text for mark in marks):
                comment = model.Comment.load(json.loads(text))
                found.append(comment.view(f"{STORE.url(path.partition('/comments/')[0])}#comment-{model.stored(comment.ref)[1]}"))
        return model.lone_choices(found)
    scope = scoped(project) if project else None
    return [choice for choice in STORE.derived("lone choices", build) if scope is None or within(STORE.place(choice["task"]), scope)]


def choices_due(cited):
    """The choices made alone that the judge of a change citing the tasks CITED looks back on: none while a task of their root is open beside them and those above them; else each with no
    look yet in that root's tree, or under a root that closed with none in the same folder."""
    waiting = [choice for choice in lone_choices() if not choice["look"] and not choice["replaced"]]
    trees = [model.read_tree(number, fresh) for number in cited if exists(number)] if waiting else []
    above = {one for tree in trees for number in cited if number in tree for one in model.chain(number, tree)}
    closing = [tree for tree in trees if not any(task["state"] == "open" and number not in above for number, task in tree.items())]
    folders = {task["scope"] for tree in closing for task in tree.values() if task["parent"] is None}

    def due(choice):
        if any(choice["task"] in tree for tree in closing):
            return True
        tree = model.read_tree(choice["task"], fresh)
        root = tree[model.chain(choice["task"], tree)[-1]]
        return root["state"] != "open" and root["scope"] in folders
    return [choice for choice in waiting if closing and due(choice)]


def fresh(number, comments=True):
    STORE.view()
    return exists(number, comments)


def comments_since(since):
    STORE.view()
    parents = owners()
    # a comment saves its task's updatedAt, so a task not updated since holds no comment since
    return [(number, note) for number in numbers() if meta(number)["updatedAt"] >= since for note in record(number, owners=parents)["comments"] if note["created"] >= since]


def changed_since(stamp):
    STORE.view()
    return any(meta(number)["updatedAt"] >= stamp for number in numbers())


def owners():
    """{part: the task whose body names it}, in one pass over the bodies."""
    return STORE.derived("owners", lambda: {part: owner for owner in numbers() for part in model.parts(STORE.read(f"{home(owner)}/body.md"))})


def parent_of(number):
    STORE.view()
    return owners().get(int(number))


def exists(number, comments=False, owners=None):
    try:
        return record(int(number), comments, owners)
    except (OSError, ValueError, KeyError):
        return None


def blockers(number):
    """The tasks NUMBER depends on that are not closed as completed."""
    STORE.view()
    return [target for target in record(int(number), False, {})["depends"] if not ((found := exists(target)) and model.completed(found))]


def check_links(number, text, depends=None):
    """Raises LookupError naming why TEXT cannot be NUMBER's body (None before it is filed) beside DEPENDS, those it waits on now when None."""
    STORE.view()
    waits = depends if depends is not None else record(int(number), False, {})["depends"] if number else []
    if found := model.link_refusals(number and int(number), text, waits, exists, parent_of):
        raise LookupError(f"nothing written to #{number or 'a new task'}: " + "; ".join(found))


def tree(project, nodes=None):
    """The open tasks' nodes the task pane draws; with no PROJECT every folder's."""
    STORE.view()
    nodes = nodes if nodes is not None else [
        {**{key: task[key] for key in ("number", "title", "body", "depends")}, "comments": {"nodes": task["comments"]}} for task in reversed(tasks("open", project))]
    parents = owners()  # one view for every part read, since a view asks git for the ref's tip
    return model.derive_tree(nodes, lambda number: exists(number, owners=parents))


def body(number):
    STORE.view()
    return STORE.read(f"{home(number)}/body.md")


def past():
    """The completed tasks whose record keeps what they took, as `forecast` reads them."""
    STORE.view()
    return [forecast.Past(model.seconds(task["closedAt"]), kept["hours"], kept.get("dollars", {}), kept.get("percentDollars"))
            for number in numbers() if (task := meta(number))["state"] == "completed" and (kept := task.get("took"))]


def forecasts(nodes, now, shown=None):
    """({goal: its `forecast.Range`} of the roots among SHOWN, some of NODES, else among all, the open tasks as `tree` gives them, and of None, all of them together, the past they are read from)."""
    known = {node["number"]: node for node in map(model.as_task, nodes)}
    changes, leaves = landing.by_task(), {}

    def below(number):
        """The open tasks with no open part at or under NUMBER."""
        if number not in leaves:
            leaves[number] = []
            parts = [part for part in model.parts(known[number]["body"]) if part in known]
            leaves[number] = [leaf for part in parts for leaf in below(part)] or [number]
        return leaves[number]

    def above(number):
        """The open task NUMBER and each open one above it, whose waits hold it too."""
        parent = model.parent_number(known[number])
        return [number, *(above(parent) if parent in known else [])]
    tasks = {}
    for number in {leaf for number in known for leaf in below(number)}:
        workers = tuple(name for name in model.status(known[number]).recorded or () if name != model.PARK_HOLDER)
        at = forecast.reached(known[number], changes.get(number, []), meta(number).get("reopenedAt"))
        stage = list(at)[-1] if at else "held"
        waits = dict.fromkeys(leaf for one in above(number) for wait in known[one]["depends"] if wait in known for leaf in below(wait))
        held = [one for one in above(number) if model.status(known[one]).wait in (model.Wait.OWNER, model.Wait.PARKED)]
        held += [wait["number"] for one in above(number) for wait in known[one]["blockedBy"]["nodes"] if wait["state"] == "stopped"]
        tasks[number] = forecast.Task(number, workers, stage, at.get(stage, now) if workers and not waits else now, tuple(waits), tuple(held))
    closed, goals = past(), known if shown is None else {node["number"]: known[node["number"]] for node in shown if node["number"] in known}
    return forecast.ranges(closed, tasks, {number: below(number) for number, node in goals.items() if model.parent_number(node) not in goals} | {None: list(tasks)}, now), closed


# --- writes, each through the gate, every write of one call one commit


def atomic(change):
    return STORE.write(change)


@functools.cache
def writer():
    return agent.writer()


def gate(verb, number, fields=None):
    """Raises model.Refused naming each rule VERB on NUMBER breaks, else signs the board's commits with the writer's name."""
    me = writer()
    if "typed_in" in (fields or {}):  # another session's words pass by its transcript, read here, never by what the caller says of it
        me = dataclasses.replace(me, typed=agent.typed_elsewhere(fields["typed_in"]))
    if refusals := rules.write_refusals(verb, number, fields or {}, me):
        raise model.Refused("nothing posted: " + "; ".join(refusals))
    STORE.author = me.name or None


def write_comment(number, text, fields=None, check=None):
    """Adds TEXT with FIELDS as NUMBER's next comment, its links kept as refs, once CHECK, run inside the swap on the board written onto, raised nothing; its url.
    A closed task takes no holders."""
    held = {key: ([model.relative(link) or link for link in value] if isinstance(value, list) else model.relative(value) or value) if key in LINKS else value
            for key, value in (fields or {}).items()}

    def change():
        if meta(number)["state"] != "open" and "holders" in held:  # `meta` raises when NUMBER does not exist
            raise model.Refused(f"nothing posted: #{number} is closed, so no one holds it; reopen it first")
        check and check()
        position = len(comment_paths(number)) + 1
        made = model.Comment.parse(text, held, STORE.author or "unknown", shell.stamp(), f"{number}#comment-{position}")
        STORE.stage(f"{home(number)}/comments/{position:04d}.json", json.dumps(made.dump(), ensure_ascii=False, indent=1))
        save(number)
        return f"{STORE.url(home(number))}#comment-{position}"
    return STORE.write(change)


def write_resolve(number, summary, completed=True):
    write_comment(number, summary)
    save(number, state="completed" if completed else "stopped", closedAt=shell.stamp())


def reopen_up(number):
    """Opens NUMBER and each closed task above it."""
    while number:
        if meta(number)["state"] != "open":
            save(number, state="open", closedAt=None, reopenedAt=shell.stamp())
        number = parent_of(number)


def parts_completed(text):
    return all((found := fresh(part, comments=False)) and model.completed(found) for part in model.parts(text))


def comment(number, text, fields=None, check=None):
    gate("comment", number, {"text": text, **(fields or {})})
    return write_comment(number, text, fields, check)


def look(found):
    """Keeps on the task of each choice made alone what a judge found of it, FOUND {its ref: (result, what it saw)}, in one commit."""
    def change():
        for ref, (result, saw) in found.items():
            comment(model.stored(ref)[0], f"{model.INFORM}: a judge looked back on a choice made alone: {result}, {saw}", {"looks_at": ref, "result": result, "found": saw})
    return atomic(change)


def file(title, text, scope=None, depends=()):
    """Opens a task in SCOPE (the caller's own project folder when None); its number."""
    gate("file", None)
    folder = default_scope() if scope is None else check_scope(scope)

    def change():
        check_links(None, text, list(depends))
        number = next_number()
        STORE.stage(f"{folder}/{number}/body.md" if folder else f"{number}/body.md", text)  # before task.json, so a reader listing the task finds its body
        save(number, title=title, labels=[], state="open", createdAt=shell.stamp(), closedAt=None, depends=list(depends))
        return number
    return STORE.write(change)


def depend(number, targets):
    """Makes NUMBER wait on TARGETS, replacing those it waited on, said in a comment; its url."""
    gate("depend", number)

    def change():
        check_links(number, body(number), list(targets))
        save(number, depends=list(targets))
        return write_comment(number, f"{model.ANSWER}: waits on {' '.join(f'#{target}' for target in targets)}." if targets else f"{model.ANSWER}: waits on no task.")
    return STORE.write(change)


def retitle(number, title):
    gate("title", number)
    STORE.write(lambda: save(number, title=title))


def edit(number, text, join=False):
    """Writes TEXT as NUMBER's body and moves the tree as task-grammar.md's States says: a closed task gaining a part opens, and an open parent
    whose edit dropped all but completed parts completes. With JOIN a new part that waited on NUMBER waits on it no more, where a cycle is refused else."""
    gate("edit", number)

    def change():
        old = fresh(number, comments=False)
        if old is None:
            raise LookupError(f"no task #{number}")
        for part in set(model.parts(text)) - set(model.parts(old["body"])) if join else ():
            if (found := exists(part)) and int(number) in found["depends"]:  # a part waits on its parent no more, since the parent waits on it now
                save(part, depends=[target for target in found["depends"] if target != int(number)])
                write_comment(part, f"{model.ANSWER}: a part of #{number} now, so it waits on it no more.")
        check_links(number, text)
        STORE.stage(f"{home(number)}/body.md", text)
        save(number)
        if old["state"] != "open" and set(model.parts(text)) - set(model.parts(old["body"])):
            reopen_up(number)
        dropped = set(model.parts(old["body"])) - set(model.parts(text)) or set(model.criteria(old["body"])) - set(model.criteria(text))
        if dropped and old["state"] == "open" and model.parts(text) and not model.criteria(text) and parts_completed(text):
            resolve_whole(number, "REPORTED: every part left closed as completed, once the edit dropped the rest.")
    return atomic(change)


def resolve(number, summary, completed=True):
    gate("resolve", number)
    atomic(lambda: resolve_whole(number, summary, completed))
    try:
        keep_took()
    except Exception as e:  # the task is closed already, and the next close keeps what this one left out
        print(f"board: what #{number} took is not kept yet: {e!r}", file=sys.stderr)


def keep_took():
    """Keeps what it took in the record of each task completed lately that has none: the one just closed, and one an older teamwork closed. What a first close kept stays after a reopen, since the time
    the task then stood closed is no work and its transcripts may be gone."""
    now, week = time.time(), forecast.kept_week()
    since = now - 2 * policy.FORECAST["days"] * 86400  # a past range is tried on those that closed in the days before it
    changes, found = landing.by_task(), {}
    for task in tasks("closed", since=shell.stamp(since)):
        if task["state"] == "completed" and not model.parts(task["body"]) and "took" not in meta(task["number"]):
            if at := forecast.reached(task, changes.get(task["number"], []), meta(task["number"]).get("reopenedAt")):
                found[task["number"]] = task, at
    if not found:
        return
    first = min(at["held"] for _, at in found.values())
    read = functools.cache(lambda name: agent.replies(agent.transcripts(shell.worktree(name), first), first))
    rate = forecast.percent_dollars(week, now)
    kept = {}
    for number, (task, at) in found.items():
        names = {name for comment in task["comments"] for name in comment["fields"].get("holders") or () if name != model.PARK_HOLDER}
        replies = {key: reply for name in names for key, reply in read(name).items()}
        kept[number] = forecast.took(at, model.seconds(task["closedAt"]), replies, rate)

    def change():
        for number, took in kept.items():  # `updatedAt` stays, since nothing a reader follows changed
            STORE.stage(f"{home(number)}/{RECORD}", json.dumps({**meta(number), "took": took}))
    STORE.write(change)


def resolve_whole(number, summary, completed=True):
    """Closes NUMBER, its open parts stopped with it named in one `DECIDED:`; a parent with no criterion completes with its last part."""
    found = fresh(number, comments=False)
    if found is None:
        raise LookupError(f"no task #{number}")
    if found["state"] != "open":
        raise LookupError(f"#{number} is closed; reopen it first")
    if completed and not parts_completed(found["body"]):
        raise LookupError(f"#{number} has a part not closed as completed; resolve each open part first, `edit` a stopped part out of #{number}'s body, or `resolve` #{number} --not-planned")
    stopping = [] if completed else [part for part in model.parts(found["body"]) if (part_found := fresh(part, comments=False)) and part_found["state"] == "open"]
    if stopping:
        write_comment(number, f"{model.ANSWER}: stopping #{number} stops its open parts {' '.join(f'#{part}' for part in stopping)}.")
    write_resolve(number, summary, completed)
    for part in stopping:
        resolve_whole(part, f"REPORTED: stopped with its parent #{number}.", False)
    parent = completed and parent_of(number)
    above = parent and fresh(parent, comments=False)
    if above and above["state"] == "open" and int(number) in model.parts(above["body"]) and not model.criteria(above["body"]) and parts_completed(above["body"]):
        resolve_whole(parent, f"REPORTED: every part closed as completed, the last #{number}.")


def park_refusals(number, holders, by):
    """Why HOLDERS cannot be set on NUMBER by BY: the holder that parks stands alone, and only the owner's word takes it away."""
    if model.PARK_HOLDER in holders:
        return [] if list(holders) == [model.PARK_HOLDER] else [f"`{model.PARK_HOLDER}` parks a task, so it holds it alone: `--holders {model.PARK_HOLDER}`"]
    if by != "owner" and model.status(fresh(number)).parked:
        return [f"#{number} is parked, and only the owner's word unparks it: `decide` their words with `--by owner --owner-said <file> --holders <names>`"]
    return []


def waiters(numbers):
    """The open tasks outside NUMBERS that depend on one of them."""
    return [task for task in tasks("open") if task["number"] not in numbers and set(task["depends"]) & numbers]


def freeing(task, numbers):
    """The call that lets TASK wait on none of NUMBERS, keeping what else it waits on."""
    return f"use-board.py depend {task['number']} --depends \"{' '.join(str(one) for one in task['depends'] if one not in numbers)}\""


def reopen(number):
    gate("reopen", number)
    return atomic(lambda: reopen_up(number))


# --- the heartbeat's reads, which `rules.manager_gaps`, `rules.worker_gaps` and `rules.goals` take


def open_tasks(scope=None):
    try:
        return tasks("open", scope)
    except LookupError:  # a folder outside a repository has no board to read
        return None


def wait_blockers(numbers, open_ones):
    """Each of the open tasks NUMBERS and every open part below them, mapped to the tasks it depends on that are not closed as completed; None when a read failed."""
    left, found = [number for number in numbers if number in open_ones], {}
    while left:
        if (number := left.pop()) not in found:
            found[number] = blockers(number)
            left += [part for part in model.parts(open_ones[number]["body"]) if part in open_ones]
    return None if None in found.values() else found


def feed_read(scope, since):
    """The reports posted since SINCE on SCOPE's open roots and parents, and on its tasks closed now, the last only, and each change of course midway on any, as (task, comment); None when a read failed."""
    touched, posted = tasks("all", scope, comments=False, since=since), comments_since(since)
    if touched is None or posted is None:
        return None
    every = {task["number"]: task for task in touched}
    by = {number: task for number, task in every.items() if task["state"] != "open" or task["parent"] is None or model.parts(task["body"])}
    # `since` matches an edit too, so an old comment is left out by its creation time; a worker's own step reports are no news
    found = [(every[number], comment) for number, comment in posted if (number in by or number in every and model.turned(comment["line"])) and comment["created"] >= since
             and comment["kind"] == "report" and not model.first_line(comment).startswith((model.CRITERIA_REPORT, "task filed", model.MIDWAY + model.GO_ON))]
    last = {task["number"]: comment["url"] for task, comment in found}
    return [(task, comment) for task, comment in found if task["state"] == "open" or last[task["number"]] == comment["url"] or model.turned(comment["line"])]


def scope_of(manager):
    """The project whose folder's tasks MANAGER reads; None for one at the repository root, which reads every folder's."""
    return project if scoped(project := model.project(manager["name"])) else None


def heartbeat_read(me, manager, since=None):
    """What a manager's or worker's gaps need from the board, read once and kept until something changed; None when a read failed. SINCE adds a manager's feed, and to a worker's the comments on
    every task since then, closed ones too, as `posted`."""
    try:
        scope = scope_of(me) if manager else None
    except LookupError:
        return None
    found = open_tasks(scope)
    everything = open_tasks() if scope else found  # a worker may hold a task outside the project's folder
    pulls = landing.pulls("closed", limit=50) if manager else landing.pulls("open")
    feed = feed_read(scope, since) if manager and since else []
    posted = comments_since(since) if since and not manager else []
    if found is None or everything is None or pulls is None or feed is None:
        return None
    every = {task["number"]: task for task in [*everything, *found]}
    waits = wait_blockers(every if manager else [task["number"] for task in found if rules.holds(task, me["name"])], every)
    for pull in [] if manager else (pull for pull in pulls if model.owns(me["name"], pull["headRefName"])):
        pull["conflicts"] = landing.conflicts(pull["number"])  # the list read lacks mergeability
    unfiled = [] if manager else landing.unfiled_conflicts(lambda branch: model.owns(me["name"], branch))
    return None if waits is None else {"found": found, "unfiled": unfiled, "everything": everything, "prs": [pull for pull in pulls if not manager or pull["mergedAt"]],
                                       "feed": feed, "posted": [comment for _, comment in posted], "blockers": waits, "scoped": scope is not None,
                                       "changed": {number for entry in landing.records(skip=True) or [] for number in rules.cited(entry)} if manager else set(),
                                       "unlanded": landing.unlanded() if manager else []}


def goal_read(me):
    """(the tasks ME holds, each read fresh, since a list read can lag a comment just posted, the open tasks by number, their blockers), as `rules.goals` takes them."""
    open_ones = {task["number"]: task for task in open_tasks() or []}
    held = [fresh(number) or task for number, task in open_ones.items() if rules.holds(task, me["name"])]
    open_ones.update((task["number"], task) for task in held)
    return held, open_ones, wait_blockers([task["number"] for task in held], open_ones) or {}
