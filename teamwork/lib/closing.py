"""Puts a closed worker's landed work away and brings it back. A close moves each worktree, with the entry git keeps of it, into `closed/<id>/` of teamwork's one
folder and links every object file of the project into `objects.git` there, so git's own cleaning leaves what they hold; `restore` moves all of it back. A close
takes only what a plain `git worktree remove` would delete at once, so what goes HELD_DAYS later, by the next close, unless it changed, is nothing git would have kept.
A file written there between the move and the end of the close counts as put away.
A linked file is the project's own, so nothing may write in `objects.git`: only `rev-list` runs there, never a `gc`, repack or fetch."""
import calendar
import contextlib
import errno
import json
import os
import pathlib
import re
import shlex
import shutil
import stat
import time

import compatibility
import landing
import model
import policy
import shell
import store
from landing import git

RECORD, OBJECTS = "record.json", "objects.git"
GONE = ".gone"  # ends the name of a folder whose deletion began
STAMP = "%Y%m%d-%H%M%S"
NAME = re.compile(r"\b(?:[0-9a-f]{64}|[0-9a-f]{40})\b")
SHORT = re.compile(r"\b[0-9a-f]{4,64}\b")  # a `sequencer/todo` names its commits so
UNFINISHED = re.compile(r"(?:MERGE|CHERRY_PICK|REVERT|REBASE)_HEAD|MERGE_AUTOSTASH|(?:rebase-merge|rebase-apply|sequencer|refs/rewritten)/.+")


# --- what a close takes


def trees_of(name):
    """The worktrees a close of NAME takes: `.claude/worktrees/NAME` and any other, in whatever folder, that stands on a branch NAME owns; never the main checkout."""
    place = shell.worktree(name).resolve()
    return [tree for tree in landing.listed()[1:] if pathlib.Path(tree["worktree"]).resolve() == place or model.owns(name, tree.get("branch", "").removeprefix("refs/heads/"))]


def default_ref(name, root):
    """The ref a landed branch of NAME sits in: `origin`'s default branch, or with no `origin` the branch of the main checkout ROOT; None when that one is
    NAME's own, or `origin` names no default, so only a merged change counts."""
    if remote := git("symbolic-ref", "--quiet", "refs/remotes/origin/HEAD", cwd=root).stdout.strip():
        return remote
    if not git("remote", "get-url", "origin", cwd=root).returncode:
        return None
    here = git("symbolic-ref", "--quiet", "HEAD", cwd=root).stdout.strip()
    return here if here and not model.owns(name, here.removeprefix("refs/heads/")) else None


def reason_to_stay(tree, name, used, is_landed):
    """Why the worktree TREE stays in place at a close of NAME, in words: another's, in use by the folders USED, locked, or open work; None when it may go."""
    path = pathlib.Path(tree["worktree"])
    if model.role_of(path.name) and path.name != name:
        return f"it is the worktree of {path.name}"
    if any(path.resolve() in (folder, *folder.parents) for folder in used):
        return "a live session stands in it"
    if "locked" in tree:
        return "it is locked" + (f", {tree['locked']}" if tree["locked"] else "") + ("" if path.is_dir() else ", and its folder is missing")
    if inner := [other["worktree"] for other in landing.listed() if path.resolve() in pathlib.Path(other["worktree"]).resolve().parents]:
        return f"it holds the worktree {inner[0]}"
    if not is_landed(tree["HEAD"]):
        return f"unmerged commits at {tree['HEAD'][:9]}"
    if (form := git("rev-parse", "--show-ref-format", cwd=shell.main_checkout()).stdout.strip()) not in ("files", "--show-ref-format"):  # `unfinished_alone` reads files; a git that knows files alone echoes the flag
        return f"git keeps this repository's refs as {form or 'no form it names'}, where a commit only an unfinished merge or rebase holds goes unseen"
    if lone := unfinished_alone(entry_of(path), is_landed):
        return f"its unfinished merge or rebase holds {lone[:9]}, which nothing landed and no branch has"
    if not path.is_dir():
        if not path.parent.is_dir():
            return "its folder is missing with the one above it, as of a drive not plugged in"
        if (modules := entry_of(path) / "modules").is_dir() and any(modules.iterdir()):
            return f"its folder is missing and git keeps a submodule's repository for it in {modules}"
        if way := held_before(path):
            return f"its folder is missing, and {way}"
        staged = git(f"--git-dir={entry_of(path)}", "diff-index", "--cached", "--quiet", "HEAD", "--").returncode
        return "its folder is missing and it holds staged changes" if staged else None
    if disk(path) != disk(shell.common_folder()):  # only a rename moves it with no moment at which a part is in neither place
        return f"it lies on another disk than the repository; `git worktree remove {shlex.quote(str(path))}` removes it"
    if refused := git_refusal(path):
        return f"git would not remove it, {refused}"
    status = git("status", "--porcelain", "--ignore-submodules=none", "-z", "--no-renames", "--untracked-files=normal", cwd=path, errors="backslashreplace")
    if status.returncode:
        return f"its state cannot be read, {status.stderr.strip()}"
    files = [line[3:] for line in status.stdout.split("\0") if line]
    return f"it holds uncommitted or untracked files, {', '.join(files[:5])}" + (f" and {len(files) - 5} more" if files[5:] else "") if files else None


def git_refusal(path):
    """Git's own reason against removing the worktree at PATH, whatever its files, as for a submodule in it; None when it has none. Asked by a move into a place under a file,
    which git refuses for those reasons first and which the system refuses always, so nothing moves."""
    asked = shell.run(["git", "worktree", "move", str(path), str(shell.common_folder() / "HEAD" / "none")], cwd=shell.main_checkout(), capture_output=True, text=True,
                      errors="backslashreplace", env={**os.environ, "LC_ALL": "C"})
    return None if "fatal: failed to move" in asked.stderr else asked.stderr.strip() or "it gave no reason"


def unfinished_alone(entry, is_landed):
    """A commit that an unfinished merge, pick or rebase in git's ENTRY of a worktree names and neither a landed change nor a branch has; None without one."""
    rebased = not any((entry / part).is_dir() for part in ("rebase-merge", "rebase-apply")) and (entry / "HEAD").read_text().startswith("ref: ")  # an older git leaves REBASE_HEAD behind a finished rebase; `--quit` leaves HEAD detached
    return next((one for one in unfinished_commits(entry, "REBASE_HEAD" if rebased else None) if not is_landed(one) and not git("for-each-ref", "--count=1", "--contains", one, "refs/heads").stdout), None)


def unfinished_commits(entry, overlooked=None):
    files = [one for one in entry.rglob("*") if one.is_file() and UNFINISHED.fullmatch(str(one.relative_to(entry))) and one.name != overlooked]
    words = sorted({word for one in files for word in SHORT.findall(one.read_text(errors="replace"))})
    asked = git("cat-file", "--batch-check", stdin="".join(f"{word}\n" for word in words)).stdout.split("\n")
    return sorted({line.split()[0] for line in asked if " commit " in line})


def held_before(path):
    """Where an earlier close that stopped half way holds the folder of the worktree at PATH, in words; None when none does."""
    shelf = store.data_folder("closed")
    for held in sorted(one.name for one in shelf.iterdir() if not one.name.endswith(GONE)) if shelf.is_dir() else []:
        try:
            kept = Held(held=held)
            if any(place == path and here.is_dir() for here, place in kept.parts()):
                return f"an earlier close holds it: bring it back by `{kept.command()}`"
        except (OSError, ValueError, KeyError):
            return f"{shelf / held}, which may hold it, cannot be read"
    return None


# --- the holding folder


def writable(retry, path, _error):
    """For `shutil.rmtree`: a folder made read-only, as a package cache's, is opened and the removal tried again; never a file, whose mode a link outside shares."""
    for one in (os.path.dirname(path), path):
        if os.path.isdir(one) and not os.path.islink(one):
            os.chmod(one, os.stat(one).st_mode | stat.S_IRWXU)
    retry(path)


def disk(path):
    return os.stat(path).st_dev


def object_files(folder):
    """Each object file of the object folder FOLDER, by its path there; the packs last, since git makes a pack before it drops the loose files it holds, and a
    pack's index after the rest of it, since git reads the pack once that is there."""
    loose = [f"{part.name}/{one}" for part in folder.iterdir() if re.fullmatch("[0-9a-f]{2}", part.name) for one in os.listdir(part) if re.fullmatch("[0-9a-f]{38,62}", one)]
    packs = [f"pack/{one}" for one in os.listdir(folder / "pack") if re.fullmatch(r"(?:pack|loose)-[0-9a-f]+\.(pack|rev|bitmap|mtimes|promisor|idx)", one)]
    return loose + sorted(packs, key=lambda one: one.endswith(".idx"))


def link_objects(source, target):
    """Links each object file of the object folder SOURCE that TARGET lacks into it, again while git cleans meanwhile; an OSError where the disk refuses a link."""
    for _ in range(10):
        before = object_files(source)
        try:
            for one in before:
                if not os.path.lexists(target / one):
                    (target / one).parent.mkdir(exist_ok=True)
                    os.link(source / one, target / one)
        except FileNotFoundError:
            continue
        if object_files(source) == before:
            return
    raise OSError(f"the object files of {source} keep changing")


def held_size():
    """The bytes all held closes take beyond the project's own object files, one linked by several counted once."""
    objects = shell.common_folder() / "objects"
    seen = {os.lstat(objects / one).st_ino for one in object_files(objects)}
    total = 0
    for folder, _, files in os.walk(store.data_folder("closed")):
        for file in files:
            found = os.lstat(os.path.join(folder, file))
            if found.st_ino not in seen:
                seen.add(found.st_ino)
                total += found.st_blocks * 512
    return total


def entry_of(path):
    """The folder git keeps for the worktree at PATH, whose own folder may be gone; a LookupError when none names it."""
    for named in (shell.common_folder() / "worktrees").glob("*/gitdir"):
        if (named.parent / named.read_text().strip()).parent.resolve() == pathlib.Path(path).resolve():
            return named.parent
    raise LookupError("git keeps no entry of it")


def own_objects(entry):
    """Each object a file of git's ENTRY of a worktree names, as its own refs, an unfinished merge or rebase, and its log do."""
    named = set()
    for folder, _, files in os.walk(entry):
        for file in files:
            if file != "index":
                named |= set(NAME.findall(pathlib.Path(folder, file).read_text(errors="replace")))
    asked = git("cat-file", "--batch-check", stdin="".join(f"{one}\n" for one in sorted(named)))
    return [line.split()[0] for line in asked.stdout.splitlines() if not line.endswith(" missing")]


def newest(folders):
    """The latest change time and the latest modification time in FOLDERS, less those of the object files a close linked, which the project's own cleaning changes; an OSError
    when anything there cannot be read."""
    def failed(error):
        raise error
    changed = modified = 0
    for top in folders:
        for folder, inner, files in os.walk(top, onerror=failed):
            for path in (folder, *(os.path.join(folder, one) for one in (*inner, *files))):
                found = os.lstat(path)
                if stat.S_ISREG(found.st_mode) and top.name == OBJECTS and path.startswith(f"{top}/objects/"):
                    continue
                if stat.S_ISREG(found.st_mode) and not os.access(path, os.R_OK):
                    raise PermissionError(errno.EACCES, "permission denied", path)
                changed, modified = max(changed, found.st_ctime), max(modified, found.st_mtime)
    return changed, modified


class Held:
    """What one close of NAME put away, or with HELD what an earlier one did: a folder with the record of where each part belongs and of each branch."""

    def __init__(self, name=None, held=None):
        self.root, self.stopped = shell.main_checkout(), False
        shelf = store.data_folder("closed")
        if held:
            self.id, self.folder = held, shelf / held
            self.record = json.loads((self.folder / RECORD).read_text())
            return
        shelf.mkdir(parents=True, exist_ok=True)
        for turn in range(100):  # two closes may fall in one second
            self.id = f"{name}-{time.strftime(STAMP, time.gmtime())}" + (f"-{turn}" if turn else "")
            self.folder = shelf / self.id
            try:
                self.folder.mkdir()
                break
            except FileExistsError:
                continue
        self.record = {"name": name, "trees": [], "branches": {}}
        self.save()

    def save(self):
        draft = self.folder / f"{RECORD}.new"
        draft.write_text(json.dumps(self.record, indent=1))
        draft.replace(self.folder / RECORD)

    def keep(self, named):
        """Links the project's object files into the held repository; an OSError when that alone does not hold all of an object of NAMED that the project holds whole."""
        there, objects = self.folder / OBJECTS, shell.common_folder() / "objects"
        if not there.is_dir():
            form = git("rev-parse", "--show-object-format", cwd=self.root).stdout.strip()
            if (done := git("init", "-q", "--bare", "--template=", f"--object-format={form}", str(there), cwd=self.root)).returncode:
                raise OSError(done.stderr.strip())
            (there / "objects" / "info").mkdir(parents=True, exist_ok=True)
            with contextlib.suppress(FileNotFoundError):  # a clone that borrows objects goes on borrowing them
                lines = (objects / "info" / "alternates").read_text().splitlines()
                (there / "objects" / "info" / "alternates").write_text("".join(f"{os.path.normpath(objects / line)}\n" for line in lines if line and line[0] != "#"))
            with contextlib.suppress(FileNotFoundError):
                shutil.copy(shell.common_folder() / "shallow", there)
        link_objects(objects, there / "objects")
        whole = lambda names, *where: not git(*where, "rev-list", "--objects", "--quiet", "--stdin", stdin="".join(f"{one}\n" for one in names), cwd=self.root).returncode
        held = f"--git-dir={there}"
        if named and not whole(named, held):  # an old log may name a commit git dropped long ago, which nothing can keep
            if lacks := [one for one in named if whole([one]) and not whole([one], held)]:
                raise OSError(f"the held object files lack a part of {lacks[0][:9]}")

    def names(self):
        return sorted(one.name for one in self.folder.iterdir())

    def is_empty(self):
        return not (self.record["trees"] or self.record["branches"])

    def added(self):
        """What lies in the folder that no close puts there."""
        return sorted({one.name for one in self.folder.iterdir()} - {RECORD, f"{RECORD}.new", OBJECTS} - {here.name for here, _ in self.parts()})

    def left(self):
        return f"{self.folder} holds nothing a close put away, and stays, since somebody put {', '.join(self.added())} there"

    def parts(self):
        """[(where it is, where it belongs)] of each folder held."""
        return [(self.folder / f"{kind}-{number}", pathlib.Path(tree[kind])) for number, tree in enumerate(self.record["trees"]) for kind in ("tree", "entry")]

    def take_tree(self, path):
        """Moves the worktree at PATH and git's entry of it in; an error leaves both where they were, or, when even the way back fails, held for good."""
        entry, number = entry_of(path), len(self.record["trees"])
        self.keep(own_objects(entry))
        self.record["trees"].append({"tree": str(path), "entry": str(entry), "missing": not path.is_dir()})
        self.save()  # before the moves, so a close that dies between them can still be undone
        (tree_here, _), (entry_here, _) = self.parts()[-2:]
        try:
            if path.is_dir():
                os.rename(path, tree_here)
            os.rename(entry, entry_here)
        except OSError:
            if tree_here.is_dir():
                self.stopped = True
                os.rename(tree_here, path)
                self.stopped = False
            self.record["trees"].pop()
            self.save()
            raise
        return entry.name

    def take_branch(self, branch, commit):
        self.keep([commit])
        settings = git("config", "--local", "-z", "--get-regexp", rf"^branch\.{re.escape(branch)}\.", cwd=self.root).stdout.split("\0")
        self.record["branches"][branch] = {"tip": commit, "settings": [line.split("\n", 1) for line in settings if "\n" in line], "origin": False}
        self.save()

    def leave_branch(self, branch):
        self.record["branches"].pop(branch, None)
        self.save()

    def close(self):
        """Notes when all was in, unless a step stopped half way, so that never goes by itself; drops a folder nothing went into."""
        if self.is_empty():
            return self.drop()
        if self.stopped:
            return
        try:
            changed, modified = newest(self.inside())
        except OSError:  # the next close cannot read it either, and names it
            changed = modified = 0
        self.record.update(at=max(time.time(), changed), modified=modified, names=self.names())
        self.save()

    def inside(self):
        return [one for one in self.folder.iterdir() if one.is_dir()]

    def drop(self):
        """Deletes what is held, renamed first, so a deletion that stops is taken up by the next close."""
        os.rename(self.folder, gone := self.folder.with_name(self.id + GONE))
        shutil.rmtree(gone, onexc=writable)

    def changed_since(self):
        """Why what is held may not go, in words; None when it is as the close left it."""
        if "at" not in self.record:
            return "a close or a restore of it stopped half way"
        if self.names() != self.record["names"]:
            return "it changed since"
        try:
            changed, modified = newest(self.inside())
        except OSError as e:
            return f"it cannot be read whole, {e}"
        return "it changed since" if changed > self.record["at"] or modified > max(self.record["at"], self.record["modified"]) else None

    def command(self):
        return f"use-landing.py --repository {shlex.quote(str(self.root))} restore {self.id}"


def held_now():
    shelf = store.data_folder("closed")
    if not (there := sorted(one.name for one in shelf.iterdir()) if shelf.is_dir() else []):
        return "held now: nothing"
    return f"held now, {held_size() / 1e6:.1f} MB beyond the project's own files: {', '.join(there)}"


def restore(held):
    """Puts back all that the close HELD took: each worktree with git's entry of it, and each branch, as a local one at its tip; lines saying so. Refuses, moving nothing, where
    something else took a place; a part already back is passed over, so a restore that stopped goes on."""
    try:
        kept = Held(held=held)
    except (OSError, ValueError):
        raise LookupError(f"nothing is held as {held}; {held_now()}") from None
    if kept.is_empty():  # its close stopped before it took anything, or a restore brought all back
        if kept.added():
            return [kept.left()]
        kept.drop()
        return [f"{held} held nothing"]
    waiting = [(here, place) for here, place in kept.parts() if here.is_dir()]
    missing = {tree["tree"] for tree in kept.record["trees"] if tree["missing"]}
    if lost := [f"{here}, which belongs at {place}," for here, place in kept.parts() if not here.is_dir() and not place.is_dir() and str(place) not in missing]:
        raise LookupError(f"nothing brought back: {' and '.join(lost)} is in neither place. Look in {kept.folder} for a renamed one: {', '.join(kept.added()) or 'it holds no other'}.")
    taken = [f"{place} exists" for _, place in waiting if os.path.lexists(place)]
    for branch, was in kept.record["branches"].items():
        if (now := landing.tip(f"refs/heads/{branch}", kept.root)) and now != was["tip"]:
            taken.append(f"branch {branch} stands at {now[:9]} now, not {was['tip'][:9]}")
    if taken:
        raise LookupError(f"nothing brought back: {'; '.join(taken)}. Move or rename that first.")
    kept.record.pop("at", None)  # a restore that stops leaves what is held for good
    kept.save()
    link_objects(kept.folder / OBJECTS / "objects", shell.common_folder() / "objects")
    for branch, was in kept.record["branches"].items():
        if (done := git("update-ref", "--create-reflog", f"refs/heads/{branch}", was["tip"], cwd=kept.root)).returncode:
            raise LookupError(done.stderr.strip())
        for key, value in was["settings"]:
            git("config", "--local", key, value, cwd=kept.root)
    for here, place in waiting:
        place.parent.mkdir(parents=True, exist_ok=True)  # git drops its folder of entries with the last one
        os.rename(here, place)
    lines = [f"worktree {tree['tree']} is back" for tree in kept.record["trees"]] + [f"branch {branch} is back at {was['tip'][:9]}" for branch, was in kept.record["branches"].items()]
    lines += [f"origin branch {branch} stays deleted: `git push origin {branch}` makes it again" for branch, was in kept.record["branches"].items() if was["origin"]]
    if kept.added():
        kept.record.update(trees=[], branches={})  # so a later close or restore knows this one ended
        kept.save()
        return lines + [kept.left()]
    kept.drop()
    return lines


def expire():
    """Deletes what earlier closes put away over HELD_DAYS ago and nobody changed since; a line for each that stays past its day."""
    lines, shelf = [], store.data_folder("closed")
    for held in sorted(one.name for one in shelf.iterdir()) if shelf.is_dir() else []:
        if held.endswith(GONE):
            try:
                shutil.rmtree(shelf / held, onexc=writable)
            except OSError as e:
                lines.append(f"{held}: its deletion began and cannot end, {e}")
            continue
        if not (was_put := put_at(held)) or time.time() - was_put < policy.HELD_DAYS * 86400:
            continue
        try:
            kept = Held(held=held)
            if kept.is_empty() and kept.added():
                lines.append(kept.left())
            elif not kept.is_empty() and (why := kept.changed_since()):
                lines.append(f"{held}: put away over {policy.HELD_DAYS} days ago and kept, {why}; bring it back by `{kept.command()}`, or delete {kept.folder}")
            else:
                kept.drop()
        except (OSError, ValueError, KeyError) as e:
            lines.append(f"{held}: put away over {policy.HELD_DAYS} days ago and kept, {shelf / held} cannot be read or deleted whole: {e}")
    return lines


def put_at(held):
    """When the close HELD began, by its name; None for a name no close gives."""
    found = re.search(r"-(\d{8}-\d{6})(-\d+)?$", held)
    try:
        return found and calendar.timegm(time.strptime(found[1], STAMP))
    except ValueError:
        return None


# --- a close


def put_branch(held, branch, is_landed, root):
    """Puts the landed BRANCH away in HELD, here and on `origin`: what went, and what stays with its reason, in words."""
    asked = git("ls-remote", "--exit-code", "origin", f"refs/heads/{branch}", cwd=root)
    remote = asked.stdout.split()[0] if asked.stdout else None  # `origin`'s own answer, since a narrow fetch leaves the tracking ref old
    local, done, stays = landing.tip(f"refs/heads/{branch}", root), [], []
    if asked.returncode not in (0, 2) and landing.tip(f"refs/remotes/origin/{branch}", root):  # that ref tells what `origin` held once, nothing of now
        stays = [f"origin branch {branch} not looked at, {asked.stderr.strip()}"]
    tips = {local, remote} - {None, ""}
    if unmerged := sorted(one[:9] for one in tips if not is_landed(one)):
        return [], [f"branch {branch} kept, unmerged commits at {', '.join(unmerged)}"]
    if remote and not landing.WORKER_BRANCH.search(branch):
        stays, remote = [f"origin branch {branch} kept, not a worker branch name"], None
    elif remote and local and remote != local:  # a restore gives one branch one tip
        stays, remote = [f"origin branch {branch} kept, it stands at {remote[:9]} and the local one stood at {local[:9]}"], None
    if not (commit := local or remote):
        return [], stays
    held.take_branch(branch, commit)
    if local:
        if (result := git("branch", "-D", branch, cwd=root)).returncode:
            held.leave_branch(branch)
            return [], [f"branch {branch} kept, {result.stderr.strip()}"]
        done.append(f"branch {branch}")
        for entry in (entry for entry in landing.records(skip=True) if entry["state"] == "OPEN" and entry["headRefName"] == branch):  # no open change outlives its branch
            landing.save(entry["number"], lambda now: {**now, "state": "CLOSED", "reason": "branch removed", "closedAt": shell.stamp()})
            done.append(f"change {entry['number']} abandoned")
    if remote:
        if (result := git("push", f"--force-with-lease=refs/heads/{branch}:{remote}", "origin", f":refs/heads/{branch}", cwd=root)).returncode:
            stays.append(f"origin branch {branch} kept, {result.stderr.strip()}")
            if not local:
                held.leave_branch(branch)
        else:
            held.record["branches"][branch]["origin"] = True
            held.save()
            done.append(f"origin branch {branch}")
    return done, stays


def remove(names, used=()):
    """Puts away each worktree of NAMES and every landed branch it owns, here and on `origin`, leaving in place and naming what `reason_to_stay` keeps, by the folders USED; a line per name with the command that brings it back, then what outlived its days and the
    checkout's fast-forward."""
    root = shell.main_checkout()
    git("fetch", "origin", cwd=root)
    refs = git("for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads", "refs/remotes/origin", cwd=root).stdout.split()
    owned = {name: sorted({ref.removeprefix("origin/") for ref in refs if model.owns(name, ref.removeprefix("origin/"))} - {"HEAD"}) for name in names}
    heads = landing.merged_heads(sorted({branch for found in owned.values() for branch in found}))
    lines = []
    for name in names:
        done, stays, place, default = [], [], shell.worktree(name), default_ref(name, root)
        held = Held(name)
        is_landed = lambda commit: any(landing.holds(commit, ref, root) for ref in (*heads, *([default] if default else [])))
        trees = trees_of(name)
        if place.exists() and not any(pathlib.Path(tree["worktree"]).resolve() == place.resolve() for tree in trees):
            stays.append(f"folder {place} kept, git lists no worktree there")
        for tree in trees:
            path = pathlib.Path(tree["worktree"])
            try:
                counted = None if (why := reason_to_stay(tree, name, used, is_landed)) else held.take_tree(path)
            except (OSError, LookupError, compatibility.OtherVersion, shell.NoAnswer) as e:
                why = f"it could not be put away, {e}; the close {name} asked for itself may be taking it: run this again once {shell.common_folder() / store.NAME / 'close-session' / 'closed.log'} says what it removed"
            if why:
                stays.append(f"worktree {path} kept, {why}")
            else:
                (store.data_folder("live-runs") / counted).unlink(missing_ok=True)  # a later worktree of this name starts its own count
                done.append("worktree" if path.resolve() == place.resolve() else f"worktree {path}")
        for branch in owned[name]:
            try:
                went, why = put_branch(held, branch, is_landed, root)
            except (OSError, LookupError, compatibility.OtherVersion, shell.NoAnswer) as e:  # what is held must still be named, with the way back
                held.stopped = held.stopped or branch in held.record["branches"]
                went, why = [], [f"branch {branch} not put away whole, {e}"]
            done, stays = done + went, stays + why
        held.close()
        said = ", ".join(done) + " removed" if done else "nothing removed" if stays else "nothing left to remove"
        lines.append(f"{name}: {said}" + "".join(f"; {reason}" for reason in stays))
        if not held.is_empty():
            lines.append(f"{name}: held " + ("until you delete it" if held.stopped else f"for {policy.HELD_DAYS} days, then deleted with its ignored files, "
                         "edits git was told to overlook and commits only a worktree's own log or refs name") + f"; bring it back by `{held.command()}`")
    lines += expire()
    if not git("remote", "get-url", "origin", cwd=root).returncode:  # with no remote, a local merge already moved the checkout
        result = landing.shown("pull", "--ff-only", cwd=root)
        lines.append("checkout fast-forwarded" if not result.returncode else f"checkout not fast-forwarded: {result.stderr.strip()}")
    return lines
