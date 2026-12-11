"""The board: the tree of the commit `refs/teamwork-blackboard` names in the current folder's repository, shared by every worktree. A task is a folder
`<scope>/<n>/` (`<n>/` at the root) holding `task.json`, `body.md` and `comments/<k>.json`, each a `model` record; a task's parts live in its body.
Each write is one commit, swapped in only while the ref still names the commit it read, else run again, so concurrent writers never lose a record,
and every write passes the gate `rules.write_refusals`, signed by the writing session's name. A record read here has `number`, `title`, `body`, `url`,
`scope`, `labels`, `state`, `parent`, `depends`, `createdAt`, `closedAt` and `comments`, each as `model.Comment.view` gives it."""
import functools
import hashlib
import json
import os
import pathlib
import random
import re
import threading
import urllib.parse

import agent
import landing
import model
import rules
import session
import shell

SKILL = pathlib.Path(__file__).resolve().parents[1] / "skills" / "kick-off"
GRAMMAR = SKILL / "references" / "task-grammar.md"
REF = model.REF
RECORD = "task.json"
FLOOR = "floor"  # the number a copied board's newest task had, so no new task reuses one
LINKS = ("again", "supersedes", "answers")
TRIES = 100  # 40 writers racing gc on one task needed at most 34 in the probes
WRITER = {"GIT_AUTHOR_EMAIL": "teamwork@localhost", "GIT_COMMITTER_NAME": "teamwork", "GIT_COMMITTER_EMAIL": "teamwork@localhost"}


@functools.cache
def script_names():
    """The plugin's script names, which a text may not run after a `cd`."""
    return tuple(sorted({path.name for path in SKILL.parents[1].rglob("*.py") if re.fullmatch(r"[a-z]+-[a-z-]+\.py", path.name) and "fixtures" not in path.parts}))


def defects(kind, text, old=""):
    return model.defects(kind, text, old, script_names())


def body_sha(text):
    """The first 12 hex digits of TEXT's sha-256, CRLF read as LF, so an edit refuses a body made from one that changed since."""
    return hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()[:12]


# --- links: `git+file://<git common dir>/refs/teamwork-blackboard/<scope>/<n>`, percent-encoded, then `#comment-<k>`


class ForeignRef(ValueError):
    """Why a text names no task of this board, a clause following the text."""


@functools.lru_cache  # by folder, since one process may act on several checkouts
def common_in(folder):
    found = shell.common_folder()
    return str(found) if found else None


def common():
    return common_in(os.getcwd())


def url(scope, number, comment=None):
    path = "/".join(part for part in (common(), REF, scope, str(number)) if part)
    return f"{model.SCHEME}://{urllib.parse.quote(path)}" + (f"#comment-{comment}" if comment is not None else "")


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
    if parts.scheme != model.SCHEME or not found_ref:
        raise ForeignRef(f"belongs to {parts.netloc or parts.scheme}, not to this board, which is {mine}")
    if here != mine:
        raise ForeignRef(f"belongs to the board of {here}, not to this board, which is {mine}")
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


class GitFailed(Exception):
    pass


class Store:
    """The files of the ref's commit, read whole once per commit, with the writes the running change staged, which its reads see first."""
    pending = None
    author = None

    def __init__(self):
        self.common, self.tip, self.files, self.folders, self.places, self.memo = None, None, {}, {}, {}, {}

    def derived(self, key, build):
        """BUILD's result, kept per KEY until the files change, but built anew inside a change, whose staged files it must see."""
        if self.pending is not None:
            return build()
        if key not in self.memo:
            self.memo[key] = build()
        return self.memo[key]

    def read(self, path):
        if self.pending is not None and path in self.pending:
            return self.pending[path]
        if path not in self.files:
            raise FileNotFoundError(f"{REF}:{path}")
        return self.files[path]

    def children(self, folder):
        staged = {path[len(folder) + 1:].split("/")[0] for path in self.pending or {} if path.startswith(folder + "/")}
        return sorted(set(self.folders.get(folder, ())) | staged)

    def stage(self, path, text):
        self.pending[path] = text

    def staged(self):
        """{number: scope} of the tasks the running change has written so far."""
        return {int(parts[-2]): "/".join(parts[:-2]) for parts in (path.split("/") for path in self.pending or ())
                if len(parts) >= 2 and parts[-2].isdigit() and parts[-1] in (RECORD, "body.md")}

    def place(self, number):
        return self.staged().get(number, self.places.get(number))

    def write(self, change):
        """CHANGE's result, its staged files kept as one commit; a change made inside another joins it."""
        if self.pending is not None:
            return change()
        result = self.keep(change)
        shell.touch()  # the task pane and the heartbeat wake on it
        return result

    def view(self):
        if self.pending is None:
            self.refresh()

    def git(self, *args, data=None, env=None, check=True):
        if self.common is None:
            if (found := shell.common_folder()) is None:
                raise LookupError("the git board needs a git repository: run this inside a project's checkout")
            self.common = str(found)
        run = shell.run(["git", f"--git-dir={self.common}", *args], capture_output=True, input=data, env={**os.environ, **(env or {})})
        if check and run.returncode:
            raise GitFailed(f"git {args[0]}: {run.stderr.decode(errors='replace').strip()}")
        return run

    def refresh(self):
        tip = self.git("rev-parse", "-q", "--verify", f"{REF}^{{commit}}", check=False).stdout.decode().strip()
        if tip == self.tip:
            return
        entries = [line.split("\t", 1) for line in self.git("ls-tree", "-r", "-z", tip).stdout.decode().split("\0") if line] if tip else []
        ids = [head.split()[2] for head, _ in entries]
        output = self.git("cat-file", "--batch", data="".join(f"{blob}\n" for blob in ids).encode()).stdout if ids else b""
        files, at = {}, 0
        for _, path in entries:
            end = output.index(b"\n", at)
            size = int(output[at:end].split()[2])
            files[path], at = output[end + 1:end + 1 + size].decode(), end + 2 + size
        self.folders, self.places = {}, {}
        for path in files:
            parts = path.split("/")
            for depth in range(len(parts)):
                self.folders.setdefault("/".join(parts[:depth]), set()).add(parts[depth])
            if parts[-1] == RECORD and len(parts) >= 2 and parts[-2].isdigit():
                self.places[int(parts[-2])] = "/".join(parts[:-2])
        self.tip, self.files, self.memo = tip, files, {}

    def url(self, path):
        scope, _, number = path.rpartition("/")
        return url(scope, int(number))

    def commit(self, staged):
        """A commit on the read tip with STAGED over its tree, built in an index of its own, since the checkout's index is the person's."""
        index = pathlib.Path(self.common) / f"teamwork-board-index-{os.getpid()}-{threading.get_ident()}"
        env = {"GIT_INDEX_FILE": str(index), **WRITER, "GIT_AUTHOR_NAME": self.author or "teamwork"}
        try:
            self.git("read-tree", *([self.tip] if self.tip else ["--empty"]), env=env)
            listing = "".join(f"100644 {self.git('hash-object', '-w', '--stdin', data=text.encode()).stdout.decode().strip()}\t{path}\n" for path, text in staged.items())
            self.git("update-index", "--index-info", data=listing.encode(), env=env)
            tree = self.git("write-tree", env=env).stdout.decode().strip()
            message = "write " + ", ".join(staged)
            return self.git("commit-tree", tree, *(["-p", self.tip] if self.tip else []), "-m", message, env=env).stdout.decode().strip(), message
        finally:
            index.unlink(missing_ok=True)

    def keep(self, change):
        """Runs CHANGE on the newest board and swaps its commit in, again from the newer board on any git failure, since a lost race and gc both surface as one."""
        failure = None
        for _ in range(TRIES):
            self.refresh()
            self.pending = {}
            try:
                result = change()
                staged = self.pending
            finally:
                self.pending = None
            if not staged:
                return result
            try:
                new, message = self.commit(staged)
                self.git("update-ref", "--create-reflog", "-m", message, REF, new, self.tip or "")
                return result
            except GitFailed as e:
                failure = e
            threading.Event().wait(random.uniform(0, 0.02))
        raise LookupError(f"the board write failed {TRIES} times; the last failure: {failure}")


STORE = Store()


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


def exists(number, comments=False):
    try:
        return record(int(number), comments)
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
    """The open tasks' nodes the task pane draws; with no PROJECT every folder's, each naming its folder."""
    STORE.view()
    nodes = nodes if nodes is not None else [
        {**{key: task[key] for key in ("number", "title", "url", "body", "depends")}, "labels": {"nodes": [{"name": name} for name in task["labels"]]},
         "comments": {"nodes": task["comments"]}, "scope": "" if project else task["scope"]} for task in reversed(tasks("open", project))]
    return model.derive_tree(nodes, exists)


def body(number):
    STORE.view()
    return STORE.read(f"{home(number)}/body.md")


def history():
    """The closed tasks as `rules.durations` reads them, each with `changeStart`, the first commit of the merged change citing it, when one does."""
    starts = landing.starts()
    return [{**{key: task[key] for key in ("number", "labels", "body", "createdAt", "closedAt")}, **({"changeStart": starts[task["number"]]} if task["number"] in starts else {})}
            for task in tasks("closed", comments=False)]


# --- writes, each through the gate, every write of one call one commit


def atomic(change):
    return STORE.write(change)


@functools.cache
def writer():
    return agent.writer()


def gate(verb, number, fields=None):
    """Raises model.Refused naming each rule VERB on NUMBER breaks, else signs the board's commits with the writer's name."""
    me = writer()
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
            save(number, state="open", closedAt=None)
        number = parent_of(number)


def parts_completed(text):
    return all((found := fresh(part, comments=False)) and model.completed(found) for part in model.parts(text))


def comment(number, text, fields=None, check=None):
    gate("comment", number, {"text": text, **(fields or {})})
    return write_comment(number, text, fields, check)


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


def edit(number, text):
    """Writes TEXT as NUMBER's body and moves the tree as task-grammar.md's States says: a closed task gaining a part opens, and an open parent
    whose edit dropped all but completed parts completes."""
    gate("edit", number)

    def change():
        old = fresh(number, comments=False)
        if old is None:
            raise LookupError(f"no task #{number}")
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
    return atomic(lambda: resolve_whole(number, summary, completed))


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
    """Each of the open tasks NUMBERS and their open parts, mapped to the tasks it depends on that are not closed as completed; None when a read failed."""
    found = {number: blockers(number) for task in numbers for number in [task, *model.parts(open_ones[task]["body"])] if number in open_ones}
    return None if None in found.values() else found


def feed_read(scope, since):
    """The reports posted since SINCE on SCOPE's open roots and parents, and on its tasks closed now, the last only, as (task, comment); None when a read failed."""
    touched, posted = tasks("all", scope, comments=False, since=since), comments_since(since)
    if touched is None or posted is None:
        return None
    by = {task["number"]: task for task in touched if task["state"] != "open" or task["parent"] is None or model.parts(task["body"])}
    # `since` matches an edit too, so an old comment is left out by its creation time; a worker's own step reports are no news
    found = [(by[number], comment) for number, comment in posted if number in by and comment["created"] >= since and comment["kind"] == "report"
             and not model.first_line(comment).startswith((model.CRITERIA_REPORT, "task filed"))]
    last = {task["number"]: comment["url"] for task, comment in found}
    return [(task, comment) for task, comment in found if task["state"] == "open" or last[task["number"]] == comment["url"]]


def heartbeat_read(me, manager, since=None):
    """What a manager's or worker's gaps need from the board, read once and kept until something changed; None when a read failed. SINCE adds a manager's feed."""
    try:  # a manager at the repository root reads every folder's tasks
        scope = model.project(me["name"]) if manager and scoped(model.project(me["name"])) else None
    except LookupError:
        return None
    found = open_tasks(scope)
    everything = open_tasks() if scope else found  # a worker may hold a task outside the project's folder
    pulls = landing.pulls("closed", limit=50) if manager else landing.pulls("open")
    feed = feed_read(scope, since) if manager and since else []
    if found is None or everything is None or pulls is None or feed is None:
        return None
    every = {task["number"]: task for task in [*everything, *found]}
    waits = wait_blockers(every if manager else [task["number"] for task in found if rules.holds(task, me["name"])], every)
    for pull in [] if manager else (pull for pull in pulls if model.owns(me["name"], pull["headRefName"])):
        pull["conflicts"] = landing.conflicts(pull["number"])  # the list read lacks mergeability
    return None if waits is None else {"found": found, "everything": everything, "prs": [pull for pull in pulls if not manager or pull["mergedAt"]],
                                       "feed": feed, "blockers": waits, "scoped": scope is not None}


def goal_read(me):
    """(the tasks ME holds, each read fresh, since a list read can lag a comment just posted, the open tasks by number, their blockers), as `rules.goals` takes them."""
    open_ones = {task["number"]: task for task in open_tasks() or []}
    held = [fresh(number) or task for number, task in open_ones.items() if rules.holds(task, me["name"])]
    open_ones.update((task["number"], task) for task in held)
    return held, open_ones, wait_blockers([task["number"] for task in held], open_ones) or {}
