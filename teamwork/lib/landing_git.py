"""Changes in local git: each is a record `<n>.json` in the main checkout's `.teamwork/changes`, the same for every worktree and never committed,
holding its title, body, branch and base, each judge verdict by the head it judged, and once merged the head it took. A merge squashes that head onto the base as one commit, and with an `origin`
pushes it there as a fast-forward of the base before it moves anything here, so a refused push leaves the change open and the base as it was.
A repository that tracks `.github/plan-release.py` also releases at the merge: the merge asks that script, taken from the merge commit, for the tags to
push, commits each file it writes into the folder it is handed, such as a version it sets, as part of the merge, and a refusal by it refuses the merge.
A repository that tracks `.github/check-merge.py` checks a merge onto a base that moved since the judged head: the merge runs that script, taken from the
merge commit, in a scratch worktree of it, and a failure refuses the merge, since two changes that each passed can break together with no text conflict."""
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile

import board_writers
import data_folder
import iso_time
import team_signal
import tool_call

RELEASE_HOOK = ".github/plan-release.py"
CHECK_HOOK = ".github/check-merge.py"
CHECK_SECONDS = 3600  # a repository's whole check, which the hook may run, takes far longer than a git call
# a task number holds at most 18 digits, since `int` refuses a very long one
CITES = re.compile(r"\((?:#|task )(\d{1,18})\)")
TASK_URL = re.compile(r"refs/teamwork-blackboard/(?:[^\s#);,]*/)?(\d{1,18})\b")


def git(*argv, cwd=None, stdin=None, errors=None):
    return tool_call.run(["git", *argv], cwd=cwd, input=stdin, capture_output=True, text=True, errors=errors)


# opens the last line of a merge's commit, `<change> <head squashed> <sha asked for>` after it, which tells a later merge that the change landed
MERGE_LINE = "Teamwork-Merge:"


def shown(*argv, cwd=None):
    """`git` for a command that moves a ref or a checkout, whose output is only shown: a hook of it writes any bytes, and failing to decode them would hide the move."""
    try:
        return git(*argv, cwd=cwd, errors="backslashreplace")
    except tool_call.NoAnswer as e:  # a hung one may have moved the ref already, so its caller reads what holds as after any failure
        return subprocess.CompletedProcess(argv, 124, "", str(e))


def folder():
    """The changes folder of the repository holding the current folder; None outside one."""
    return data_folder.folder("changes")


def read(path):
    """The change record at PATH; LookupError naming the file and why when it is no record, such as one edited by hand."""
    try:
        entry = json.loads(path.read_text())
        wrong = [name for name in ("title", "body", "headRefName", "base", "state", "updatedAt") if not isinstance(entry[name], str)]
        wrong += ["number"] if type(entry["number"]) is not int or str(entry["number"]) != path.stem else []
        wrong += [name for name in ("mergedAt", "mergeOid", "baseOid", "headRefOid") if not isinstance(entry.get(name), str | None)]
        wrong += [name for name in ("baseOid", "headRefOid") if entry.get("mergeOid") and not entry.get(name)]
        wrong += ["verdicts" for kept in entry.get("verdicts", []) if not (isinstance(kept["sha"], str) and isinstance(kept["verdict"], str)
                                                                          and isinstance(forked := kept.get("forks", []), list) and all(isinstance(fork, str) and re.fullmatch("[0-9a-f]+", fork) for fork in forked))]
    except Exception as e:  # whatever a hand-edited file raises, the cause to name is that file
        raise LookupError(f"cannot read {path}: {e!r}") from e
    # no output holds a lone surrogate and git takes no NUL in an argument, while a filed body may hold a NUL
    texts = {name: value for name in ("title", "body", "headRefName", "base", "state", "updatedAt", "mergedAt", "mergeOid", "baseOid", "headRefOid")
             if isinstance(value := entry.get(name), str)}
    wrong += [name for name, value in texts.items() if re.search("[\ud800-\udfff]", value)]
    wrong += [name for name in ("headRefName", "base", "mergeOid", "baseOid", "headRefOid") if "\0" in texts.get(name, "")]
    if wrong:
        raise LookupError(f"cannot read {path}: wrong {', '.join(wrong)}")
    return entry


def listed(directory):
    """The record files of the changes folder DIRECTORY, none before the first change; LookupError when it cannot be listed, which would read as no change."""
    try:
        return [directory / name for name in os.listdir(directory) if re.fullmatch(r"\d.*\.json", name)]
    except FileNotFoundError:
        return []
    except OSError as e:
        raise LookupError(f"cannot list {directory}: {e}") from e


def records(skip=False):
    """Every change record; None outside a repository. SKIP leaves out one that cannot be read, naming it on stderr, for a read a monitor polls, which an error would end."""
    directory = folder()
    if directory is None:
        return None
    found = []

    def left_out(e):
        if not skip:
            raise e
        print(f"landing: left out, {e}", file=sys.stderr)

    try:
        paths = listed(directory)
    except LookupError as e:
        left_out(e)
        paths = []
    for path in paths:
        try:
            found.append(read(path))
        except LookupError as e:
            left_out(e)
    return found


def record(number):
    directory = folder()
    found = {path.stem: path for path in listed(directory)} if directory else {}
    if str(number) not in found:
        raise LookupError(f"no change {number} in this repository")
    return read(found[str(number)])


def save(entry, new=False):
    """Writes ENTRY whole, then touches the signal file, which the task pane and the heartbeat wait on; NEW claims its number, raising FileExistsError
    when another session took it first."""
    path = folder() / f"{entry['number']}.json"
    # written aside, then put in place in one step, so a reader never meets half a record
    draft = path.with_name(f".{entry['number']}.{os.getpid()}.draft")
    draft.write_text(json.dumps({**entry, "updatedAt": iso_time.stamp()}))
    try:
        os.link(draft, path) if new else os.replace(draft, path)
    finally:
        draft.unlink(missing_ok=True)
    team_signal.touch()


def cited(entry):
    """The task numbers the change ENTRY cites: those of `(#<n>)` or `(task <n>)` in its title, else that of the first task url in its body."""
    return {int(number) for number in CITES.findall(entry["title"]) or TASK_URL.findall(entry["body"])[:1]}


def find(tasks):
    """The url of each open change citing one of TASKS, numbers, in the changes' order; LookupError outside a repository, where none would read as none open."""
    wanted, found = {int(number) for number in tasks}, records()
    if found is None:
        raise LookupError("run it inside the repository")
    return [f"file://{folder()}/{entry['number']}.json" for entry in sorted(found, key=lambda entry: entry["number"])
            if entry["state"] == "OPEN" and cited(entry) & wanted]


def starts():
    """{task number: the author time of the first commit of the merged change that cites it, the earliest when several do}; {} outside a repository.
    A change cites its task as `cited` reads it; a rebase keeps author times."""
    found = {}
    for entry in records(skip=True) or []:
        numbers = cited(entry)
        # a merge stamps the base and head it took with the merge commit, so a record with no merge commit is open or closed unmerged
        if not numbers or not entry.get("mergeOid"):
            continue
        commits = git("log", "--reverse", "--format=%at", f"{entry['baseOid']}..{entry['headRefOid']}").stdout.split()
        if not commits:
            continue
        first = iso_time.stamp(int(commits[0]))
        for number in numbers:
            found[number] = min(found.get(number, first), first)
    return found


def tip(ref):
    return git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}").stdout.strip() or None


def tips(*refs, cwd=None):
    """{ref: the commit it names, or None}, of each of REFS, read in CWD by one git process, since a verdict reads four refs and each process costs more than
    its read; a ref holding a line feed, a carriage return or a NUL, which git refuses in a name and which would split the one input or, read as text, its answer, or cut it, names nothing."""
    found = {ref: None for ref in refs if re.search(r"[\r\n\x00]", ref)}
    asked = [ref for ref in dict.fromkeys(refs) if ref not in found]
    # one answer per input line, split on the line feed alone, since a name may hold any other break; a git that failed answers nothing, so its names read as naming nothing
    answers = (git("cat-file", "--batch-check=%(objectname)", stdin="".join(f"{ref}^{{commit}}\n" for ref in asked), cwd=cwd).stdout.split("\n") if asked else []) + [""] * len(asked)
    # git answers a name it cannot read with the name and a word, and a commit with its sha alone
    return found | {ref: answer if re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", answer) else None for ref, answer in zip(asked, answers)}


def pulls(state="open", limit=None, branch=None):
    """Changes as `number`, `headRefName`, `headRefOid`, `mergedAt`, newest update first; an open one's head is its branch tip now. None outside a repository."""
    found = records(skip=True)
    if found is None:
        return None
    keep = sorted((entry for entry in found if state in ("all", entry["state"].lower()) and branch in (None, entry["headRefName"])),
                  key=lambda entry: (entry["updatedAt"], entry["number"]), reverse=True)
    return [{"number": entry["number"], "headRefName": entry["headRefName"], "headRefOid": entry.get("headRefOid") or tip(f"refs/heads/{entry['headRefName']}"),
             "mergedAt": entry.get("mergedAt")} for entry in keep[:limit]]


def conflicts(number):
    """Whether the change cannot merge cleanly into its base now; None when its branch or base is gone."""
    entry = record(number)
    head, base = tip(f"refs/heads/{entry['headRefName']}"), tip(f"refs/heads/{entry['base']}")
    if not head or not base:
        return None
    return {0: False, 1: True}.get(git("merge-tree", "--write-tree", "--quiet", base, head).returncode)


def changed_since(stamp):
    """Whether any change was filed or merged since STAMP (an ISO time)."""
    return any(entry["updatedAt"] >= stamp for entry in records(skip=True) or [])


def worktree_of(branch):
    """The worktree that has BRANCH checked out, or None."""
    path = None
    for line in git("worktree", "list", "--porcelain").stdout.splitlines():
        if line.startswith("worktree "):
            path = line.split(" ", 1)[1]
        elif line == f"branch refs/heads/{branch}":
            return path
    return None


def bare_flagged():
    """Whether `core.bare` is true on a repository that has a main checkout (its common folder is a `.git`), where git then lists that checkout as bare."""
    common = data_folder.common_folder()
    return bool(common) and common.name == ".git" and git("config", "--bool", "core.bare").stdout.strip() == "true"


def change(branch, title, body, base):
    """Files BRANCH as a change into BASE; its url."""
    found = tips(*(f"refs/heads/{name}" for name in (branch, base)))
    for name in (branch, base):
        if not found[f"refs/heads/{name}"]:
            raise LookupError(f"no branch {name} in this repository")
    directory = folder()
    directory.mkdir(parents=True, exist_ok=True)
    number = max((entry["number"] for entry in records()), default=0) + 1
    while True:  # two workers filing at once take the next free number each, never one record
        try:
            save({"number": number, "title": title, "body": body, "headRefName": branch, "base": base, "state": "OPEN", "verdicts": [], "createdAt": iso_time.stamp()}, new=True)
            return f"file://{directory}/{number}.json"
        except FileExistsError:
            number += 1


def forks(base, head):
    """The commits where HEAD left the commit or ref BASE, which what a judge reads of HEAD starts from."""
    return git("merge-base", "--all", base, head).stdout.split()


def dropped(entry, commits):
    """The first of COMMITS the base of ENTRY does not hold; None for none."""
    return next((commit for commit in commits if git("merge-base", "--is-ancestor", commit, f"refs/heads/{entry['base']}").returncode), None)


def moved_back(entry, sha):
    """A commit the newest verdict ENTRY keeps at SHA read the head from and the base no longer holds; None for none. A base moved back leaves what it dropped
    inside the head, which that judge never read as part of the change."""
    kept = [one for one in entry.get("verdicts", []) if one["sha"] == sha][-1:]
    return dropped(entry, [fork for one in kept for fork in one.get("forks", [])])


def check_held(number, entry, sha):
    """LookupError when the base of ENTRY no longer holds what the verdict kept at SHA read it from."""
    if lost := moved_back(entry, sha):
        raise LookupError(f"change {number}: {entry['base']} was moved back or rewritten since the verdict at {sha[:9]}, no longer holding {lost[:9]}, so what lies below the head may be unjudged; judge the tip")


def verdict(number, said, read, base=None, since=None):
    """Keeps SAID, `approve` or `fix`, on the change NUMBER at READ, the head whose files were read, which must be its branch tip, against BASE, the sha its base
    was at when a judge read them, or with SINCE, a head a judge approved, the approval carried to the tip by a fix no judge needs to read; the tip's sha.
    LookupError, nothing kept, naming why not."""
    entry = record(number)
    if entry["state"] != "OPEN":
        raise LookupError(f"change {number} is closed, so no verdict on it counts")
    branch, base_branch = f"refs/heads/{entry['headRefName']}", f"refs/heads/{entry['base']}"
    noted = base if since is None and re.fullmatch(r"[0-9a-f]{7,40}", base) else None
    found = tips(branch, read, base_branch, *[ref for ref in (noted, since) if ref])
    if not (head := found[branch]):
        raise LookupError(f"change {number}: no branch {entry['headRefName']} in this repository")
    if found[read] != head:
        raise LookupError(f"change {number}: the files were read at {read}, not at the tip of {entry['headRefName']} ({head}); judge the tip")
    # with no base there is nothing to record the head left, which would leave a later move back unseen
    if not (base_tip := found[base_branch]):
        raise LookupError(f"change {number}: no branch {entry['base']} in this repository")
    left = None
    if since is None:
        # what the judge read starts where the head left the base it noted, which the base may have dropped during the judging
        if not (noted and (read_at := found[noted])):
            raise LookupError(f"change {number}: name the sha {entry['base']} was at when the head was read, since a branch name would follow a move")
        if not (read_from := forks(read_at, head)):
            raise LookupError(f"change {number}: the head and {base} share no commit, so it is not the base the head was read against")
        # a base still at the noted sha holds every fork of it, and the head left it there
        if read_at == base_tip:
            left = read_from
        elif lost := dropped(entry, read_from):
            raise LookupError(f"change {number}: {entry['base']} was moved back or rewritten while the head was judged, no longer holding {lost[:9]}, "
                              f"where the head left {base}; judge the tip against {entry['base']} as it is")
    else:
        if not approved(entry, found[since]):
            raise LookupError(f"change {number}: no judge approved {since}, so no approval carries to the tip")
        # a carry replaces the newest verdict at the head, so it must not lift what that one records
        for kept in (found[since], head):
            check_held(number, entry, kept)
        if rejected := sent_back_after(entry, found[since]):
            raise LookupError(f"change {number}: a judge returned fix at {rejected} after approving {since}, and the newest verdict holds; judge the tip")
    # recorded against the base as it is, since a head rebased during the judging leaves it later than the base the judge noted
    save({**entry, "verdicts": [*entry.get("verdicts", []), {"sha": head, "verdict": said, "at": iso_time.stamp(), "forks": left or forks(base_branch, head)}]})
    return head


def sent_back(number):
    """{task: how many heads of the changes citing it keep a `fix` verdict, a head kept twice counted once}, of each task the change NUMBER cites;
    LookupError naming a record it cannot read."""
    found = {task: set() for task in cited(record(number))}
    for path in listed(folder()):
        entry = read(path)
        numbers, heads = cited(entry), {kept["sha"] for kept in entry.get("verdicts", []) if kept["verdict"] == "fix"}
        for task in numbers & set(found):
            found[task] |= heads
    return {task: len(heads) for task, heads in found.items()}


def approved(entry, sha):
    """Whether the newest verdict ENTRY keeps at SHA is `approve`."""
    said = [kept["verdict"] for kept in entry.get("verdicts", []) if kept["sha"] == sha]
    return said[-1:] == ["approve"]


def sent_back_after(entry, sha):
    """The head of a `fix` ENTRY keeps after its newest verdict at SHA, an approved head; None for none."""
    word = [one for one in entry["verdicts"] if one["sha"] == sha or one["verdict"] == "fix"][-1]
    return word["sha"] if word["verdict"] == "fix" else None


def landed_head(number, entry, base, sha, head):
    """The commit a merge of SHA, a full sha, squashes: HEAD, the tip, when it is SHA rebased, else SHA, an approved head the tip's later commits left for their own task.
    LookupError naming the rule when no judge approved SHA."""
    if not approved(entry, sha):
        raise LookupError(f"change {number}: no judge approved {sha}, and a worker merges only a head a judge approved;"
                          " the judge keeps its verdict by `pick-verdict.py --gaps <class>... --change <n> <head> <base>`")
    check_held(number, entry, sha)
    if same_diff(base, sha, head):
        # a rebase of a rejected tip keeps its diff, so a `fix` at any head since the approval holds it back, but never the approved commit itself
        if head != sha and (rejected := sent_back_after(entry, sha)):
            raise LookupError(f"change {number}: a judge returned fix at {rejected} after approving {sha}, and the newest verdict holds; judge the tip")
        return head
    if git("merge-base", "--is-ancestor", sha, head).returncode == 0:
        return sha
    raise LookupError(f"change {number}: {sha} is not the tip of {entry['headRefName']} ({head}), and the tip is not it rebased; judge the tip again")


def abandon(number, reason, writer):
    """Closes the open change NUMBER unmerged, its REASON kept, when `board_writers` lets WRITER close it; its url. LookupError, nothing changed, naming why not."""
    entry = record(number)
    if entry["state"] != "OPEN":
        raise LookupError(f"change {number} is closed")
    refusals = board_writers.check("abandon", number, entry, writer) + ([] if reason.strip() else ["an abandon names its reason"])
    if refusals:
        raise LookupError(f"change {number} stays open: " + "; ".join(refusals))
    save({**entry, "state": "CLOSED", "headRefOid": tip(f"refs/heads/{entry['headRefName']}"), "reason": reason.strip(), "closedAt": iso_time.stamp()})
    return f"file://{folder()}/{entry['number']}.json"


def fields_listed(holder, listing, *argv):
    """The NUL-separated fields `git ARGV` lists in HOLDER, read byte for byte, since a path holds any byte and a text read turns a carriage return into a newline;
    LookupError naming the LISTING when git does not make it, since a list cut short would read as nothing to lose."""
    done = tool_call.run(["git", *argv], cwd=holder, capture_output=True)
    if done.returncode:
        raise LookupError(f"no list of {listing}: {os.fsdecode(done.stderr).strip()}")
    return os.fsdecode(done.stdout).split("\0")


def clobbered(holder, base, commit):
    """The paths of HOLDER's worktree that the move from BASE to COMMIT would write over or remove and that git cannot give back: a file with uncommitted changes,
    or whatever sits untracked or ignored where the move adds a path; so the move can be refused before anything is pushed. Raises LookupError when git does not
    list the worktree's changes or the move."""
    # NUL-separated, since a path with a space is quoted by the line form and split by whitespace; a renamed file lists its new path, then its old one
    fields = iter(fields_listed(holder, f"what {holder} holds uncommitted", "status", "--porcelain", "-z", "--untracked-files=no"))
    dirty = set()
    for field in fields:
        if field:
            dirty.add(field[3:])
            if {"R", "C"} & set(field[:2]):  # the index's column or the worktree's, as for a file renamed and added with `git add -N`
                dirty.add(next(fields, ""))
    # plumbing, told to list every submodule, since it leaves out one marked `ignore = all`; each path follows its `:<old mode> <new mode> <old oid> <new oid> <status>` field
    fields = fields_listed(holder, f"what the move from {base} to {commit} changes", "diff-tree", "-r", "--no-renames", "--ignore-submodules=none", "-z", base, commit)
    moves = [(field.split(), path) for field, path in zip(fields[::2], fields[1::2])]

    # the filesystem, not a name, says what is one file: it may ignore case or the Unicode form, and git lists no file of a repository nested in the worktree
    def identity(path):
        try:
            found = os.lstat(path)
        except (FileNotFoundError, NotADirectoryError):
            return None
        return found.st_dev, found.st_ino

    removed = {identity(os.path.join(holder, path)) for field, path in moves if field[4] == "D"}

    def kept(path):
        """Whether PATH is there and the move removes no tracked file that it is."""
        return os.path.lexists(path) and identity(path) not in removed

    def holds(folder):
        # a folder that cannot be listed counts as holding something
        unlisted = []
        return any(kept(os.path.join(parent, name)) for parent, folders, files in os.walk(folder, onerror=unlisted.append)
                   for name in files + [name for name in folders if os.path.islink(os.path.join(parent, name))]) or bool(unlisted)

    lost = {path for field, path in moves if path in dirty}
    # an index holds no file and folder of one name, so a path the move adds drops every entry above or beneath it, such as a file staged and no longer on disk
    added = {pathlib.PurePosixPath(path) for field, path in moves if field[4] == "A"}
    above = {parent for path in added for parent in path.parents}
    lost |= {path for path in dirty if (place := pathlib.PurePosixPath(path)) in above or added.intersection(place.parents)}
    for field, path in moves:
        for place in [*reversed(pathlib.PurePosixPath(path).parents[:-1]), path]:
            there = os.path.join(holder, place)
            if os.path.isdir(there) and not os.path.islink(there):
                # a submodule entry, added or dropped (new mode 000000), leaves what its folder holds; a file in that place does not
                if str(place) == path and field[1] not in ("160000", "000000") and holds(there):
                    lost.add(path)
                continue
            # only an added path can find a stranger's file in its way: any other is tracked, so only its uncommitted changes can be lost
            if field[4] == "A" and kept(there):
                lost.add(str(place))
            # what lies past a link or a file, or past nothing, is no part of this path
            break
    return sorted(lost)


def checked(number, base, judged, commit):
    """Nothing when JUDGED, the head a judge approved, holds BASE, since the merged tree is then the judged one, or when COMMIT tracks no CHECK_HOOK; a tip
    rebased onto BASE since holds it, yet its tree is one no judge read, so the test is of JUDGED. Else runs that hook as
    `check-merge.py <base sha> <merge sha>` in a scratch worktree of COMMIT and raises LookupError with its last lines when it fails."""
    if not git("merge-base", "--is-ancestor", base, judged).returncode or git("cat-file", "-e", f"{commit}:{CHECK_HOOK}").returncode:
        return
    with tempfile.TemporaryDirectory() as scratch:
        tree = pathlib.Path(scratch, "merged")
        added = git("worktree", "add", "-q", "--detach", str(tree), commit)
        if added.returncode:
            raise LookupError(f"change {number}: no worktree of the merged tree for {CHECK_HOOK}, so nothing was merged: {added.stderr.strip()}")
        try:
            done = tool_call.run([sys.executable, CHECK_HOOK, base, commit], CHECK_SECONDS, cwd=tree, capture_output=True, text=True, errors="replace")
        except tool_call.NoAnswer as e:
            raise LookupError(f"change {number}: {CHECK_HOOK} on the merged tree gave no answer, so nothing was merged: {e}") from e
        finally:
            git("worktree", "remove", "--force", str(tree))
    if done.returncode:
        said = "\n".join((done.stdout + done.stderr).strip().splitlines()[-10:])
        raise LookupError(f"change {number}: the base moved since the judged head, and the merged tree fails {CHECK_HOOK} (exit {done.returncode}), so nothing was merged; "
                          f"rebase onto the base, fix what broke and judge the tip again:\n{said}")


def release(number, base, commit):
    """COMMIT with the files the repository's release hook writes when COMMIT lands on BASE folded into its tree, and the tags the hook asks for; COMMIT and
    no tags when the repository tracks no hook. Raises LookupError with the hook's reason when it refuses."""
    source = git("show", f"{commit}:{RELEASE_HOOK}")
    if source.returncode:
        return commit, []
    with tempfile.TemporaryDirectory() as scratch:
        script, written = pathlib.Path(scratch, "plan-release.py"), pathlib.Path(scratch, "written")
        script.write_text(source.stdout)
        written.mkdir()
        planned = tool_call.run([sys.executable, str(script), base, commit, str(written)], 280, capture_output=True, text=True)  # the script runs git itself
        if planned.returncode:
            raise LookupError(f"change {number}: the release hook refused, so nothing was merged: {planned.stderr.strip()}")
        return with_files(number, commit, written), planned.stdout.split()


def with_files(number, commit, written):
    """A commit like COMMIT, same parent and message, whose tree also holds each file under WRITTEN at its path there; LookupError when git refuses one."""
    with tempfile.TemporaryDirectory() as scratch:
        index = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(scratch, "index"))}

        def indexed(*argv, stdin=None):
            done = tool_call.run(["git", *argv], env=index, input=stdin, capture_output=True, text=True)
            if done.returncode:
                raise LookupError(f"change {number}: the release hook's files were not committed, so nothing was merged: {done.stderr.strip()}")
            return done.stdout.strip()

        indexed("read-tree", commit)
        for path in written.rglob("*"):
            if path.is_file():
                indexed("update-index", "--add", "--cacheinfo", f"100644,{indexed('hash-object', '-w', '--', str(path))},{path.relative_to(written).as_posix()}")
        return indexed("commit-tree", indexed("write-tree"), "-p", f"{commit}^", "-F", "-", stdin=git("cat-file", "commit", commit).stdout.split("\n\n", 1)[1])


def push(number, base_name, commit, tags=()):
    """Pushes COMMIT to `origin` as the new tip of BASE_NAME, a fast-forward only, and each of TAGS with it in one atomic push; whether it pushed, since a
    repository with no `origin` pushes nothing. Raises LookupError with the remote's reason when it refuses."""
    if git("remote", "get-url", "origin").returncode:
        return False
    result = shown("push", "--atomic", "--porcelain", "origin", f"{commit}:refs/heads/{base_name}", *(f"refs/tags/{tag}" for tag in tags))
    if not result.returncode:
        return True
    if shown("ls-remote", "origin", f"refs/heads/{base_name}").stdout.split()[:1] == [commit]:
        return True
    if result.returncode == 124:
        raise LookupError(f"change {number}: {result.stderr}")
    reason = result.stderr.strip().splitlines()
    raise LookupError(f"change {number}: origin refused the push of {base_name}, so nothing was merged: {' | '.join(reason[-4:])}")


def replay(base, judged, head, cwd=None):
    """JUDGED's change since it left BASE replayed onto where HEAD left BASE: the `git merge-tree` run, which prints the tree and then each file in conflict, each
    ending in a NUL, and the commit replayed onto. None when either left BASE from more than one commit, since a replay from one of them hides what the other holds."""
    bases = [git("merge-base", "--all", base, ref, cwd=cwd).stdout.split() for ref in (judged, head)]
    if any(len(found) > 1 for found in bases):
        return None
    old, new = ("".join(found) for found in bases)
    return git("merge-tree", "--write-tree", "--no-messages", "--name-only", "-z", f"--merge-base={old}", new, judged, cwd=cwd, errors="surrogateescape"), new


def same_diff(base, judged, head):
    """Whether HEAD's tree is JUDGED's change replayed onto where HEAD left BASE, so a rebase that moved only the base keeps the judge's verdict,
    while a change that only matches its context, at other lines, does not."""
    found = replay(base, judged, head)
    # a conflict such as a file the base deleted leaves a tree that may equal the head, whose resolution no judge read
    return found is not None and (made := found[0]).returncode == 0 and made.stdout.split("\0")[0] == git("rev-parse", f"{head}^{{tree}}").stdout.strip()


def conflict_markers(base, head):
    """The `<file>:<line>` of each line HEAD adds since it left BASE that is a leftover merge conflict marker, as `git diff --check` finds them, but not a bare `=======`, which a Markdown heading underline also is
    and which a real conflict never holds without its `<<<<<<<` or `>>>>>>>` line."""
    fork = git("merge-base", base, head).stdout.strip()

    def lines(*argv):  # bytes, since a diff or a file holds any, split at LF alone, as git numbers lines
        return tool_call.run(["git", *argv], capture_output=True).stdout.split(b"\n")

    found = lines("diff", "--check", "--no-color", "--no-ext-diff", fork, head) if fork else []
    places = [os.fsdecode(line.rsplit(b":", 1)[0]) for line in found if line.endswith(b": leftover conflict marker")]
    return [place for place in places if lines("show", f"{head}:{place.rsplit(':', 1)[0]}")[int(place.rsplit(":", 1)[1]) - 1].rstrip() != b"======="]


def landing(number, entry):
    """The commit on the base of ENTRY whose last line, as `merge` writes it, says it squashed a head of the change NUMBER for a sha ENTRY keeps a verdict at, and
    that head; None for none."""
    judged = {kept["sha"].encode() for kept in entry.get("verdicts", [])}
    # bytes, since another commit's message holds any
    found = tool_call.run(["git", "log", "-z", "--format=%H%n%B", f"--grep={MERGE_LINE} {number} ", f"refs/heads/{entry['base']}"], capture_output=True)
    if found.returncode:
        raise LookupError(f"change {number}: {entry['base']} was not searched for an earlier merge of it: {os.fsdecode(found.stderr).strip()}")
    for one in filter(None, found.stdout.split(b"\0")):
        lines = one.strip().split(b"\n")
        words = lines[-1].split()
        if words[:2] == [MERGE_LINE.encode(), str(number).encode()] and len(words) == 4 and words[3] in judged:
            return lines[0].decode(), words[2].decode()


def record_landed(number, entry, commit, head):
    """Closes the change ENTRY as merged by COMMIT, which its base already holds, at HEAD, the head COMMIT squashed; the LookupError that says so."""
    held = f"change {number}: {entry['base']} already holds it as {commit[:9]}, so nothing was merged"
    tags = git("tag", "--points-at", commit).stdout.split()
    try:
        save({**entry, "state": "CLOSED", "headRefOid": head, "baseOid": tip(f"{commit}^"), "mergeOid": commit, "tags": tags, "mergedAt": iso_time.stamp()})
    except OSError as e:
        return LookupError(f"{held}; do not merge it again: {e}")
    return LookupError(f"{held}; the change is now closed as merged at {head[:9]}, with the tags here on that commit: {', '.join(tags) or 'none'}")


def take_back(holder, base, commit, read):
    """Takes the files of COMMIT back out of HOLDER's worktree after the base's move from BASE failed, only when READ, what the base was then read at, is BASE;
    what the failure adds unless the worktree then holds nothing of them."""
    warning = f"; {holder} may still hold the merge's files, so do not commit them"
    if read != base:
        return warning
    # git writes the checkout before it moves the ref; the two-tree read takes back only what holds the merge's own content and refuses over anything else,
    # a file merely touched included until the index is refreshed
    shown("update-index", "-q", "--refresh", cwd=holder)
    undone = shown("read-tree", "-m", "-u", commit, base, cwd=holder)
    # its success says nothing of a file the failed checkout wrote and left out of the index, so the worktree is read
    try:
        left = clobbered(holder, base, commit)
    except (LookupError, RuntimeError) as e:
        return f"{warning}: {e}"
    return f"{warning}: {', '.join(left[:5])} {undone.stderr.strip()}".rstrip() if left else ""


def merge(number, sha):
    """Squashes the change's head onto its base as one commit, only when a judge approved SHA: the branch tip, or the tip when SHA's diff a rebase left the same,
    or SHA itself when later commits of the branch follow it, once the repository's merge check passes on a base that moved; commits the files and tags it as the repository's release hook asks, pushes both to
    `origin` when there is one, and fast-forwards the worktree that has the base checked out, which refuses rather than overwrites; the new commit's sha.
    The change is merged once `origin` holds the commit, or with no `origin` once the base moved; a failure before `origin` took it or the base's move
    leaves no tag behind, and a failed move keeps its tags and takes its files back out of that worktree. A change whose commit the base already holds is
    not merged again but recorded as merged, by a LookupError that says so."""
    entry = record(number)
    if entry["state"] != "OPEN":
        raise LookupError(f"change {number} is closed")
    branch, base_branch = f"refs/heads/{entry['headRefName']}", f"refs/heads/{entry['base']}"
    hexadecimal = re.fullmatch(r"[0-9a-f]{7,40}", sha)
    found = tips(branch, base_branch, *[sha] * bool(hexadecimal))
    if not (head := found[branch]):
        raise LookupError(f"change {number}: no branch {entry['headRefName']} in this repository")
    base = found[base_branch]
    # only a sha names what the judge approved; a branch name would follow the tip wherever it moved
    if not hexadecimal or not (named := found[sha]):
        raise LookupError(f"change {number}: {sha} is not the tip of {entry['headRefName']} ({head}), and the tip is not it rebased; judge the tip again")
    if not base:
        raise LookupError(f"change {number}: no branch {entry['base']} in this repository")
    if earlier := landing(number, entry):
        raise record_landed(number, entry, *earlier)
    head = landed_head(number, entry, base, named, head)
    if markers := conflict_markers(base, head):
        raise LookupError(f"change {number} adds a leftover merge conflict marker at {', '.join(markers[:5])}; resolve it and judge the tip again")
    # git then lists the main checkout as bare, so no worktree holds the base and a ref move would leave its files behind
    if bare_flagged():
        raise LookupError(f"change {number}: core.bare is true, so the checkout of {entry['base']} would stay behind the merge; run `git config core.bare false`")
    tree = git("merge-tree", "--write-tree", base, head)
    if tree.returncode:
        raise LookupError(f"change {number} conflicts with {entry['base']}; rebase it")
    made = git("commit-tree", tree.stdout.split()[0], "-p", base, "-F", "-", stdin=f"{entry['title']} (change {number})\n\n{entry['body'].rstrip()}\n\n{MERGE_LINE} {number} {head} {named}\n")
    if made.returncode:
        raise LookupError(f"change {number}: no commit made: {made.stderr.strip()}")
    checked(number, base, named, made.stdout.strip())
    commit, tags = release(number, base, made.stdout.strip())
    holder = worktree_of(entry["base"])
    if holder and (files := clobbered(holder, base, commit)):
        raise LookupError(f"change {number}: {holder} holds uncommitted or ignored files, {', '.join(files[:5])}, which the merge would overwrite; move your own edits aside, and commit none of what a failed merge left there")
    closed = {**entry, "state": "CLOSED", "headRefOid": head, "baseOid": base, "mergeOid": commit, "tags": tags, "mergedAt": iso_time.stamp()}
    try:
        for tag in tags:
            result = shown("tag", tag, commit)
            if result.returncode:
                claim = "" if result.returncode == 124 else f"tag {tag} was not made, so nothing was merged: "
                raise LookupError(f"change {number}: {claim}{result.stderr.strip()}")
        pushed = push(number, entry["base"], commit, tags)
    except (LookupError, RuntimeError):
        for tag in tags:  # only this merge names COMMIT, so a tag on it is its own, even one a hung call made
            if tip(f"refs/tags/{tag}") == commit:
                shown("tag", "-d", tag)
        raise
    # the worktree that has the base checked out moves with it, so its files never fall behind the branch
    # an autostash would put the person's changes back without what they had staged
    result = shown("merge", "--ff-only", "--no-autostash", "--quiet", commit, cwd=holder) if holder else shown("update-ref", f"refs/heads/{entry['base']}", commit, base)
    # a hook may hang after the base moved; `shown`, since a hung read must not end a merge that landed unrecorded
    read = shown("rev-parse", "--verify", "--quiet", f"refs/heads/{entry['base']}").stdout.strip()
    if read == commit:
        result.returncode = 0
    unsaved = ""
    if pushed or not result.returncode:
        try:
            save(closed)
        except OSError as e:
            unsaved = str(e)
    if result.returncode:  # what the base holds is not claimed, and the tags stay, since it may name COMMIT
        stranded = take_back(holder, base, commit, read) if holder else ""
        raise LookupError(f"change {number}: {result.stderr.strip()}; read {entry['base']} before you retry" + stranded + (f"; {unsaved}" if unsaved else ""))
    if unsaved:  # the base has moved, so the failure names the move
        raise LookupError(f"change {number}: merged as {commit[:9]}{' on origin' if pushed else ''}, so do not merge it again: {unsaved}")
    return commit
