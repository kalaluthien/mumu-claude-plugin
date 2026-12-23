"""Finds the work a worker leaves when its task stops before it lands, and keeps each worktree's as a commit on a branch, touching neither its files, its index nor an
unfinished merge or rebase there."""
import dataclasses
import itertools
import os
import pathlib
import re
import shutil
import tempfile
import typing

import closing
import landing
import model
import shell
from landing import git

PICKS = {"MERGE_HEAD": "merge", "CHERRY_PICK_HEAD": "cherry-pick", "REVERT_HEAD": "revert"}


def ask(tree, *args, **options):
    done = git(*args, cwd=tree, **options)
    if done.returncode:
        raise LookupError(f"git {args[0]} in {tree}: {done.stderr.strip() or 'no answer'}")
    return done.stdout.strip()


@dataclasses.dataclass
class Place:
    """One worktree or, with no `tree`, one branch of the worker `name`: the `branch` and `head` its committed work ends at, and what is `unfinished` there, in a word."""
    name: str
    tree: typing.Optional[pathlib.Path]
    branch: typing.Optional[str]
    head: str
    dirty: bool = False
    unfinished: typing.Optional[str] = None
    apart: typing.Optional[str] = None  # why a stop leaves it alone, in words
    snapshot: bool = False  # a branch a stop kept of a worktree
    before: typing.Optional[str] = None  # on a snapshot of an unfinished merge or rebase, the commit the work before it ends at
    stale: bool = False  # a branch an earlier stop kept of a worktree that a later one kept anew
    kept: typing.Optional[str] = None  # the branch holding all that stands there, once `keep` or an earlier stop made it
    commit: typing.Optional[str] = None
    lone: tuple = ()  # branches for commits only the unfinished merge or rebase names

    def start(self):
        """What a successor starts from: all of it, or below an unfinished merge or rebase the committed work, since what stands there has conflicts or lacks commits."""
        return self.before or (None if self.unfinished else self.kept) or self.branch or self.head


def entry_of(tree):
    return pathlib.Path(ask(tree, "rev-parse", "--absolute-git-dir"))


def rebase_of(entry):
    """(branch, commit) an unfinished rebase in git's ENTRY of a worktree began at, the branch None for a detached one; None without one."""
    folder = next((entry / part for part in ("rebase-merge", "rebase-apply") if (entry / part / "head-name").is_file()), None)
    if not folder:
        return None
    named = (folder / "head-name").read_text().strip()  # the branch still stands where the rebase began
    return named.removeprefix("refs/heads/") if named.startswith("refs/heads/") else None, (folder / "orig-head").read_text().strip()


def trees_of(name):
    """The folders of NAME's worktrees, one that a rebase took off its branch too, since git then lists it on none."""
    own = {tree["worktree"] for tree in closing.trees_of(name)}
    for one in landing.listed()[1:]:
        tree = pathlib.Path(one["worktree"])
        # any other session's scratch checkout is here too, one with its `.git` gone among them
        entry = git("rev-parse", "--absolute-git-dir", cwd=tree).stdout.strip() if tree.is_dir() and "branch" not in one and "prunable" not in one else None
        if one["worktree"] in own and tree.is_dir() or entry and (began := rebase_of(pathlib.Path(entry))) and began[0] and model.owns(name, began[0]):
            yield tree, one.get("branch", "").removeprefix("refs/heads/") or None


def snapshot(tree):
    """Git's tree of all that stands in the worktree TREE but ignored files."""
    with tempfile.TemporaryDirectory() as folder:
        index = pathlib.Path(folder) / "index"  # a copy, so what is staged or in conflict there stays so
        if (own := pathlib.Path(ask(tree, "rev-parse", "--path-format=absolute", "--git-path", "index"))).exists():
            shutil.copy2(own, index)  # with its time, by which git tells an edit made in the second it was written
        env = {**os.environ, "GIT_INDEX_FILE": str(index)}
        ask(tree, "add", "--all", "--", ":/", env=env)
        return ask(tree, "write-tree", env=env)


TITLE = "Keep what stands in "


def snapshot_title(tree):
    return f"{TITLE}{tree}"


def places(name, number):
    """Each `Place` of the worker NAME, but the branches kept for another task than NUMBER. The newest branch a stop kept of a worktree says what it last left there: it is that
    worktree's `kept` while the same still stands, and one of its own, `apart`, once the worktree went on."""
    found, stands, unfinished_there = [], {}, set()
    for tree, branch in trees_of(name):
        entry, head = entry_of(tree), ask(tree, "rev-parse", "--verify", "HEAD^{commit}")
        unfinished, held = next((word for ref, word in PICKS.items() if not git("rev-parse", "--verify", "--quiet", ref, cwd=tree).returncode), None), snapshot(tree)
        dirty = bool(ask(tree, "status", "--porcelain", "--untracked-files=normal"))
        stands[snapshot_title(tree)] = (held, head)
        unfinished_there |= set(closing.unfinished_commits(entry))
        if began := rebase_of(entry):
            unfinished, (branch, head) = "rebase", began
        found.append(Place(name, tree, branch, head, dirty, unfinished))
    trees, own, newest, kept = list(found), {place.branch for place in found}, {}, []
    for line in git("for-each-ref", "--sort=version:refname", "--sort=creatordate", "--format=%(refname:lstrip=2)%09%(objectname) %(tree) %(parent)%09%(contents:subject)%09%(trailers:key=Before,valueonly,separator=)", "refs/heads", cwd=shell.main_checkout()).stdout.splitlines():
        branch, commits, rest = line.split("\t", 2)
        title, before = rest.rsplit("\t", 1)
        head, held, *parents = commits.split()
        task = re.search(r"-kept-(\d+)", branch)
        if branch in own or not model.owns(name, branch) or model.role_of(branch) and branch != name or task and int(task[1]) != number:
            continue
        place = Place(name, None, branch, head)
        if not task:
            found.append(place)
        elif title.startswith(TITLE):
            newest[title] = branch
            place.snapshot, place.before = True, before or None
            kept.append((title, (held, parents[0]), place))
        elif head not in unfinished_there:
            place.apart = "it is a commit only an earlier unfinished merge or rebase named"
            found.append(place)
    for title, state, place in kept:
        tree = next((one for one in trees if snapshot_title(one.tree) == title), None)
        if (last := newest[title]) != place.branch:
            place.stale, place.apart = True, f"a later stop kept `{last}` of the same worktree"
        elif tree and stands[title] == state:
            tree.kept = place.branch
            continue
        elif tree:
            place.apart = f"it is an earlier state of the worktree {tree.tree}, which went on from it"
        found.append(place)
    return found


def stashes(places):
    """(commit, title) of each `git stash` made on a branch of PLACES; a stash is the whole repository's, so only its title tells whose it is."""
    lines = git("stash", "list", "--format=%H %gs", cwd=shell.main_checkout()).stdout.splitlines()
    return [tuple(line.split(" ", 1)) for line in lines if any(place.branch and re.match(rf"\S+ (WIP on|On) {re.escape(place.branch)}:", line) for place in places)]


def landed():
    """Whether a commit is in the base or in the head of a merged change."""
    root = shell.main_checkout()
    base = ask(root, "rev-parse", "HEAD")
    heads = [entry["headRefOid"] for entry in landing.records() or [] if entry.get("mergedAt")]
    return lambda commit: any(landing.holds(commit, head, root) for head in (base, *heads))


def new_branch(root, name, commit):
    """The branch NAME, or NAME-2 and on where another commit has it, that holds COMMIT."""
    for branch in (name if n == 1 else f"{name}-{n}" for n in itertools.count(1)):
        found = landing.tip(f"refs/heads/{branch}", root)
        if not found:
            ask(root, "update-ref", f"refs/heads/{branch}", commit, "")  # the empty old value refuses a branch made meanwhile
        if found in (None, "", commit):
            return branch


def keep(place, name):
    """Sets on PLACE the branch and commit that hold what stands in its worktree but for ignored files: a new branch NAME with one commit on top, of no edit where all is committed,
    so that each stop leaves its own mark and nothing is told from how branches look; or the one an earlier call or stop made, while the same still stands."""
    if not place.tree:
        place.kept, place.commit = place.branch, place.head
        return
    tree, entry = place.tree, entry_of(place.tree)
    head = ask(tree, "rev-parse", "--verify", "HEAD^{commit}")
    lone = [one for one in closing.unfinished_commits(entry) if not landing.holds(one, head, tree)
            and not ask(tree, "for-each-ref", "--count=1", "--contains", one, f"--exclude=refs/heads/{name}*",
                    *([f"--exclude=refs/heads/{place.branch}"] if place.unfinished == "rebase" else []), "refs/heads")]  # the rebase's own branch leaves its commits once it ends
    # a branch each and never a parent, since a successor's merge would take a parent's work for done
    place.lone = tuple(new_branch(tree, f"{name}-unfinished", one) for one in (ask(tree, "merge-base", "--independent", *lone).split() if lone else ()))
    place.kept = place.kept or new_branch(tree, name, ask(tree, "commit-tree", snapshot(tree), "-p", head, "-m", snapshot_title(tree), *(["-m", f"Before: {place.head}"] if place.unfinished else [])))
    place.commit = landing.tip(f"refs/heads/{place.kept}", tree)
