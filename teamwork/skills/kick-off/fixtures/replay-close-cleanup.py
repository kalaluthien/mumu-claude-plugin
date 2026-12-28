#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Close workers in scratch repositories with a bare `origin` and check what their close leaves, printing `ok <case>` or `fail <case>: <what it saw>` per case, then
`PASS close cleanup` or `FAIL close cleanup`; exit 1 on any failure. No case passes a flag to force or to ask for a removal:
- `landed`: a worker whose change `use-landing.py merge` squashed closes with its worktree, its branch and its `origin` branch out of git's lists, `git gc` spares what
  was taken, and the one command the close prints brings back each file, git's own files of the worktree, and the branch at its tip with its settings;
- `by-hand`: a branch squashed onto main by hand, no change recording it, stays and is named, since its files alone cannot tell it from unlanded work;
- `folders`: a landed worktree goes from `.worktrees`, `worktrees` and a folder outside the repository;
- `second`: the same for a second worktree and branch `<name>-<word>` the worker made;
- `no-commit`: a branch with no commit of its own goes in a repository with no remote;
- `partly`: a branch holding a commit made after its merge, one that undoes the merged work included, stays with its worktree and is named;
- `unlanded`: a branch with no change stays and is named, though main moved on in the same file with no conflict;
- `unclean`: a landed worktree with an untracked file stays with its branch, the file named and no force flag advised, as does one with a tracked file edited, staged or deleted, all with `status.showUntrackedFiles=no` set, and the worker's other landed branch goes;
- `ignored`: ignored files, a read-only folder, a link and a clone in build output with a commit only its own tag names go with a landed worktree and come back;
- `flagged`: so do edits in a file marked `skip-worktree` or `assume-unchanged`;
- `unfinished`: so do an unfinished merge, a worktree's own ref and its log, with each commit only they name;
- `alone`: a landed worktree whose unfinished merge, pick or rebase holds a commit no branch has stays and names it, also with its folder gone;
- `reftable`: in a repository whose refs git keeps as `reftable`, where a stopped pick has no file, each worktree stays and says so;
- `submodule`: a landed worktree with a submodule stays, as `git worktree remove` leaves it, also with its folder gone or its changes hidden by `ignore = all`;
- `stray`: a restore keeps what somebody put into the holding folder, and brings nothing back while a part was renamed there;
- `half`: a close killed between its two moves is named by the next one, which takes no more, and its command still brings all back;
- `stale-ref`: a `refs/remotes/origin/` ref of a branch `origin` lost long ago neither keeps a branch nor is told as one on `origin`, and stays;
- `clones`: a shallow clone, one that borrows objects and one `git maintenance` packed loose objects in each close and come back;
- `expired`: a close 8 days later deletes what was put away, read-only folders and files dated in the future included, no mode of a file linked elsewhere changed, and one 6 days later does not;
- `changed`: what was edited, edited and dated back, or lost a file since, gained a file, had a part renamed, cannot be read, has a folder that cannot be listed, changed below another `objects.git`, or has a broken record outlives its days and is named;
- `copy`: a close stopped before it took anything holds nothing, and one stopped before its first move, one whose links lack an object and one on a disk that refuses links leave the worktree, the branch and the `origin`
  branch as they were;
- `links`: no close, listing, `git gc` or deletion writes the project's object files, which the held ones are, and the listing prints the room they take;
- `reset`: a commit the default branch dropped after the close comes back, with a worktree alone as with a branch alone;
- `origin-tips`: an `origin` branch at another tip than the local one stays, named; one on `origin` alone comes back as a local branch, unless that name is taken, and a restore that stopped can be run again after its days;
- `hangs`: a push that never answers leaves the way back printed, and what is held never goes by itself;
- `way-back`: a move that fails puts the worktree back, or keeps it held for good when that fails too;
- `own-close`: a removal that finds the worktree's folder moving says that the close its session asked for may be at it, and which log tells when that ended;
- `ended`: the next close ends a deletion that stopped, and two closes in one second get a folder each;
- `spaced`: the printed command runs with a space in the repository's path;
- `expired-gc`: what was put away before a `git gc` still goes after its days;
- `worker-name`: an `origin` branch the worker owns but no script names so stays, named;
- `lease`: an `origin` branch somebody pushes to during the close stays with that commit, and nothing is held;
- `inner`: a worktree that holds another one stays and names it;
- `taken`: a restore moves nothing while a folder, a new worktree or a new branch has the old one's place, one of an unknown name says so, and it works once the place is free;
- `other-disk`: a worktree on another disk stays, with the command that removes it, also when only the move finds that out; two disks are played;
- `locked`: a landed worktree somebody locked stays with its branch, and no force flag is advised;
- `own-base`: with no remote and the main checkout on the worker's own unlanded branch, its other branch holding the same commit stays too;
- `manager`: a manager's close takes no branch;
- `detached`: a worktree on a detached commit that is not landed stays and that commit is named;
- `missing`: a landed worktree whose folder is gone goes from git's list with its branch, one gone with the folder above it stays, one on an unlanded detached commit is named, as is one with staged changes, and a person's stays registered;
- `other`: a worktree and landed branch of another name stay;
- `peer`: a worktree on the worker's branch stays when its folder bears another worker's name or a live session, or what it runs, stands in it, and the line says which;
- `headless`: with an `origin` that names no default branch, a branch merged into the local main alone stays, here and on `origin`;
- `unpushed`: a branch merged into the local main alone, which `origin` lacks, stays;
- `ahead`: an `origin` branch another clone pushed an unlanded commit to, unseen by a fetch of `main` alone, keeps that commit;
- `unreachable`: with an `origin` that does not answer, a branch only `origin`'s main holds stays, as does one with an unmerged commit pushed there, and a landed one is told as not looked at on `origin`;
- `unread`: a worktree whose state git cannot read, one locked whose folder is gone and a plain folder in the worker's place stay and are named;
- `stands`: `use-landing.py remove` called from inside the worker's second worktree removes nothing and exits 2;
- `no-list`: while herdr gives no list, one nobody can read, or no answer, `use-landing.py remove` takes nothing, says so and exits 2, and takes the landed worktree once herdr answers;
- `unlisted`: while the worker's session runs though herdr lists it nowhere, a close and a `remove` leave every worktree and branch of it and name the session, beside another name too, and one herdr lists is refused at once; one in which another such session stands stays
  alone, and all go once they ended;
- `ending`: a close waits for the worker's process, which outlives its row in herdr a moment;
- `old-git`: a git that does not know `--show-ref-format` closes as one with `files`;
- `waiting`: a worker that closes while it holds an open task keeps its worktree, and the close names the task;
- `inside`: `remove` from inside the worktree, a folder below it or by a linked `--repository` removes nothing, exits 2 and prints the call that would, which then does; nor does it take a live session's;
- `abandoned`: a `remove` that takes a landed branch abandons the change open on it;
- `close-first`: a worker that closes itself with `--remove-worktree` is closed first; its unmerged branch and worktree stay, and its task names it no more;
- `close-timeout`: a close whose wait ends exits 1 and leaves the task's holder;
- `own-change`: a worker may merge or abandon a change on its own branch, never one whose name only ends in its name nor another's, and a branch holds one open change;
- `handed`: a worker holding the task a change cites may merge it, no other worker and no manager, who may file none either.

usage: replay-close-cleanup.py [--case <case>]"""
import os
import pathlib
import re
import shlex
import shutil
import sys
import threading
import time
import uuid

SKILL = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parents[1] / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = SKILL / "scripts"
NAME = "probe-worker"


class Team:
    """A sandbox whose repository tracks `a.txt`, ten lines long, on `main`, pushed to a bare `origin` when REMOTE."""

    def __init__(self, work, remote=True):
        work.mkdir()
        self.box = replay_probe.Sandbox(work)
        self.root, self.origin, self.count = self.box.repository, work / "origin.git", 0
        self.commit(self.root, "a.txt", "".join(f"line {n}\n" for n in range(10)))
        if remote:
            self.box.git("init", "-q", "--bare", "-b", "main", self.origin, cwd=work)
            self.box.git("remote", "add", "origin", self.origin)
            self.box.git("push", "-q", "-u", "origin", "main")
            self.box.git("remote", "set-head", "origin", "main")

    def commit(self, tree, name, text):
        replay_probe.write_text(tree, name, text)
        self.box.git("add", "-A", cwd=tree)
        self.box.git("commit", "-q", "-m", f"write {name}", cwd=tree)

    def script(self, name, *argv, **options):
        done = self.box.python(SCRIPTS / name, *argv, **options)
        if done.returncode:
            raise RuntimeError(f"{name} {' '.join(map(str, argv))}: {done.stdout}{done.stderr}")
        return done.stdout.strip()

    def tree(self, branch=NAME, folder=None):
        """A worktree on the new BRANCH, where `use-landing.py add` puts it, or at FOLDER."""
        if folder is None:
            return pathlib.Path(self.script("use-landing.py", "add", branch, "main"))
        self.box.git("worktree", "add", "-q", "-b", branch, folder, "main")
        return pathlib.Path(folder)

    def merge(self, tree, branch=NAME):
        """BRANCH's change filed, approved and merged by the scripts."""
        self.count += 1
        body = replay_probe.write_text(self.box.work, "body.md", "Probe.\n")
        self.script("use-landing.py", "change", branch, "Probe change", body)
        head, base = self.box.git("rev-parse", branch).strip(), self.box.git("rev-parse", "main").strip()
        self.script("use-landing.py", "verdict", "--change", self.count, "--head", head, "--base", base)
        self.script("use-landing.py", "merge", self.count, head)

    def squash(self, branch=NAME):
        self.box.git("merge", "-q", "--squash", branch)
        self.box.git("commit", "-q", "-m", f"squash {branch}")

    def close(self, name=NAME):
        done = self.box.python(SCRIPTS / "use-session.py", "close", name)
        return done.stdout + done.stderr

    def landing(self, *argv, who=None, cwd=None):
        return self.box.python(SCRIPTS / "use-landing.py", *argv, claude=["--name", who] if who else None, cwd=cwd)

    def restore(self, said):
        """What the command the close printed in SAID prints, run as printed."""
        return self.script("use-landing.py", *shlex.split(re.search(r"`use-landing.py (--repository .+? restore \S+)`", said)[1]))

    def whole(self, *trees):
        """All a restore must bring back of TREES: each file with its mode and bytes, the files git keeps for the worktree, and the branches with their settings."""
        folders = [folder for tree in trees for folder in (tree, pathlib.Path(self.box.git("rev-parse", "--absolute-git-dir", cwd=tree).strip()))]
        files = {str(path): (path.lstat().st_mode, os.readlink(path) if path.is_symlink() else path.read_bytes() if path.is_file() else None) for folder in folders for path in [folder, *folder.rglob("*")]}
        return files, self.box.git("for-each-ref", "refs/heads"), sorted(line for line in self.box.git("config", "--local", "--list").splitlines() if line.startswith("branch."))

    def undone(self, *trees):
        """Whether a close takes TREES out of git's lists and folders, `git gc` spares what it took, and the command it prints brings all back as it was; what was said."""
        before = self.whole(*trees)
        said = self.close()
        listed = self.box.git("worktree", "list", "--porcelain")
        gone = not any(tree.exists() or str(tree) in listed for tree in trees)
        self.box.git("reflog", "expire", "--expire=now", "--all")
        self.box.git("gc", "-q", "--prune=now")
        back = self.restore(said) if gone else ""
        after = self.whole(*trees) if gone else None
        left = self.held()
        moved = sorted(path for path in before[0].keys() | after[0].keys() if before[0].get(path) != after[0].get(path)) if after else []
        return gone and before == after and not left, f"{said}{back}; differs: {moved[:5]}, {before[1:]} {after and after[1:]}; left: {left}"

    def held(self):
        return sorted((self.root / ".git" / "teamwork" / "closed").glob("*"))

    def later(self, days, code=""):
        """What a close of a worker that holds nothing prints DAYS from now, CODE run first in its process."""
        done = self.box.python("-c", f"""import sys, time
sys.path.insert(0, {str(SKILL.parents[1] / 'lib')!r})
now = time.time
time.time = lambda: now() + {days} * 86400
import closing
{code}
print("\\n".join(closing.remove(["nobody-worker"])))""")
        return done.stdout + done.stderr

    def branches(self):
        return set(self.box.git("for-each-ref", "--format=%(refname:lstrip=2)", "refs/heads").split()) - {"main"}


def landed(team):
    lone = team.tree(f"{NAME}-lone", team.box.work / "lone")  # a branch whose worktree is gone already
    team.commit(lone, "l.txt", "work\n")
    team.merge(lone, f"{NAME}-lone")
    team.box.git("worktree", "remove", lone)
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.box.git("push", "-q", "-u", "origin", NAME, cwd=tree)
    team.merge(tree)
    tip = team.box.git("rev-parse", NAME).strip()
    done, said = team.undone(tree)
    return done and NAME not in team.box.git("branch", cwd=team.origin) and f"`git push origin {NAME}` makes it again" in said and f"back at {tip[:9]}" in said, said


def by_hand(team):
    team.commit(team.tree(), "b.txt", "work\n")
    team.squash()
    team.box.git("push", "-q", "origin", "main")
    said = team.close()
    return team.branches() == {NAME} and f"branch {NAME} kept" in said, said


def folders(team):
    seen = []
    for at, folder in enumerate((team.root / ".worktrees", team.root / "worktrees", team.box.work / "elsewhere")):
        name = f"probe{at}-worker"
        tree = team.tree(name, folder / name)
        team.commit(tree, f"{at}.txt", "work\n")
        team.merge(tree, name)
        said = team.close(name)
        seen.append((not tree.exists(), said))
    return all(gone for gone, _ in seen) and not team.branches(), seen


def second(team):
    trees = [team.tree(), team.tree(f"{NAME}-more", team.root / ".claude" / "worktrees" / "more")]
    for at, (tree, branch) in enumerate(zip(trees, (NAME, f"{NAME}-more"))):
        team.commit(tree, f"{at}.txt", "work\n")
        team.merge(tree, branch)
    said = team.close()
    return not any(tree.exists() for tree in trees) and not team.branches(), said


def no_commit(team):
    tree = team.tree()
    said = team.close()
    return not tree.exists() and not team.branches(), said


def partly(team):
    trees = [team.tree(), team.tree(f"{NAME}-undone", team.box.work / "undone")]
    for tree, branch, name in zip(trees, (NAME, f"{NAME}-undone"), ("b.txt", "u.txt")):
        team.commit(tree, name, "work\n")
        team.merge(tree, branch)
    team.commit(trees[0], "c.txt", "later\n")
    team.box.git("rm", "-q", "u.txt", cwd=trees[1])
    team.box.git("commit", "-q", "-m", "undo", cwd=trees[1])
    said = team.close()
    return team.branches() == {NAME, f"{NAME}-undone"} and all(tree.exists() and f"worktree {tree} kept, unmerged commits" in said for tree in trees), said


def unlanded(team):
    tree = team.tree()
    lines = (tree / "a.txt").read_text()
    team.commit(tree, "a.txt", lines.replace("line 9", "line nine"))
    team.commit(team.root, "a.txt", lines.replace("line 0", "line zero"))
    team.box.git("push", "-q", "origin", "main")
    team.box.git("branch", f"{NAME}-lone", team.box.git("commit-tree", "main^{tree}", "-p", "main", "-m", "lone").strip())
    said = team.close()
    return team.branches() == {NAME, f"{NAME}-lone"} and f"branch {NAME}-lone kept, unmerged" in said and f"branch {NAME} kept" in said, said


def unclean(team):
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.merge(tree)
    team.box.git("branch", f"{NAME}-old", "main")
    replay_probe.write_text(tree, "notes.txt", "mine\n")
    others = {word: team.tree(f"{NAME}-{word}", team.box.work / word) for word in ("edited", "staged", "deleted")}  # each in a tracked file
    for word, other in others.items():
        (other / "a.txt").unlink() if word == "deleted" else replay_probe.write_text(other, "a.txt", "mine\n")
    team.box.git("add", "a.txt", cwd=others["staged"])
    team.box.git("config", "status.showUntrackedFiles", "no")
    said = team.close()
    stay = all(f"worktree {other} kept, it holds uncommitted or untracked files, a.txt" in said for other in others.values()) and (others["edited"] / "a.txt").read_text() == "mine\n"
    return stay and (tree / "notes.txt").exists() and team.branches() == {NAME, *(f"{NAME}-{word}" for word in others)} and "notes.txt" in said and str(tree) in said and f"branch {NAME} kept" in said and "--force" not in said, said


def ignored(team):
    team.commit(team.root, ".gitignore", "*.env\ndata/\nnode_modules/\n")
    team.box.git("push", "-q", "origin", "main")
    tree = team.tree()
    replay_probe.write_text(tree, "keys.env", "mine\n")
    (tree / "data").mkdir()
    replay_probe.write_text(tree / "data", "measured.csv", "1\n")
    (tree / "data").chmod(0o500)
    (tree / "node_modules").mkdir()
    (tree / "node_modules" / "link").symlink_to("../keys.env")
    team.box.git("clone", "-q", team.origin, tree / "node_modules" / "part", cwd=team.box.work)
    team.commit(tree / "node_modules" / "part", "own.txt", "mine\n")
    team.box.git("tag", "mine", cwd=tree / "node_modules" / "part")
    return team.undone(tree)


def locked(team):
    tree = team.tree()
    team.box.git("worktree", "lock", "--reason", "in use", tree)
    said = team.close()
    return tree.exists() and team.branches() == {NAME} and "in use" in said and "override" not in said, said


def own_base(team):
    team.tree()
    team.box.git("checkout", "-q", "-b", f"{NAME}-wip")
    team.commit(team.root, "b.txt", "work\n")
    team.box.git("branch", f"{NAME}-early")
    said = team.close()
    return {f"{NAME}-wip", f"{NAME}-early"} <= team.branches(), said


def unfinished(team):
    trees = [team.tree(), team.tree(f"{NAME}-ref", team.box.work / "ref")]
    base = team.box.git("rev-parse", "HEAD").strip()
    lone = lambda word: team.box.git("commit-tree", f"{base}^{{tree}}", "-p", base, "-m", word).strip()
    team.box.git("merge", "-q", "--no-commit", "--no-ff", merged := lone("held by the merge and a branch"), cwd=trees[0])
    team.box.git("branch", "person", merged)
    team.box.git("update-ref", "refs/worktree/keep", kept := lone("held by the worktree's own ref"), cwd=trees[1])
    team.box.git("tag", "-a", "-m", "own", "own", base)
    team.box.git("update-ref", "refs/worktree/tag", tag := team.box.git("rev-parse", "own").strip(), cwd=trees[1])
    team.box.git("tag", "-d", "own")
    team.box.git("reset", "-q", "--hard", dropped := lone("held by the log alone"), cwd=trees[1])
    team.box.git("reset", "-q", "--hard", base, cwd=trees[1])
    log = [pathlib.Path(team.box.git("rev-parse", "--absolute-git-dir", cwd=tree).strip(), "logs", "HEAD").read_text() for tree in trees]
    before, said = [team.box.git("for-each-ref", cwd=tree) for tree in trees], team.close()
    team.box.git("reflog", "expire", "--expire=now", "--all")
    team.box.git("gc", "-q", "--prune=now")
    gone, back = not any(tree.exists() for tree in trees), team.restore(said)
    there = [team.box.git("cat-file", "-t", one).strip() for one in (merged, kept, dropped, tag)]
    return gone and there == ["commit"] * 3 + ["tag"] and before == [team.box.git("for-each-ref", cwd=tree) for tree in trees] and dropped in log[1] \
        and team.box.git("rev-parse", "MERGE_HEAD", cwd=trees[0]).strip() == merged, f"{said}{back}{there}"


def alone(team):
    base = team.box.git("rev-parse", "HEAD").strip()
    commits, trees = [], []
    for word in ("merge", "pick", "rebase", "rewritten", "stopped-pick", "stopped-revert", "stopped-rebase", "autostash", "paused-merge", "paused-apply", "gone"):
        trees.append(tree := team.tree() if word == "stopped-rebase" else team.tree(f"{NAME}-{word}", team.box.work / word))  # detached, only the folder of NAME is still its own
        entry = pathlib.Path(team.box.git("rev-parse", "--absolute-git-dir", cwd=tree).strip())
        commits.append(lone := team.box.git("commit-tree", f"{base}^{{tree}}", "-p", base, "-m", word).strip())
        for folder in ("sequencer", "rebase-merge"):
            (entry / folder).mkdir()
        if word in ("merge", "gone"):
            team.box.git("merge", "-q", "--no-commit", "--no-ff", lone, cwd=tree)
        elif word == "pick":
            replay_probe.write_text(entry, "sequencer/todo", f"pick {lone[:7]} later\n")
        elif word == "rewritten":  # as `rebase --rebase-merges` leaves a label
            team.box.git("update-ref", "refs/rewritten/onto", lone, cwd=tree)
        elif word in ("stopped-pick", "stopped-revert", "stopped-rebase", "autostash"):
            replay_probe.write_text(entry, {"stopped-pick": "CHERRY_PICK_HEAD", "stopped-revert": "REVERT_HEAD", "stopped-rebase": "REBASE_HEAD", "autostash": "MERGE_AUTOSTASH"}[word], f"{lone}\n")
        elif word.startswith("paused-"):  # HEAD on its branch and a rebase folder of either backend: not finished
            replay_probe.write_text(entry, "REBASE_HEAD", f"{lone}\n")
            if word == "paused-apply":
                (entry / "rebase-merge").rename(entry / "rebase-apply")
        else:
            replay_probe.write_text(entry, "rebase-merge/done", f"pick {lone} # done\n")
        if word == "stopped-rebase":  # as after `rebase --quit`: no rebase folder, HEAD detached
            (entry / "rebase-merge").rmdir()
            team.box.git("checkout", "-q", "--detach", cwd=tree)
    finished = team.tree(f"{NAME}-finished", team.box.work / "finished")  # HEAD on its branch: the file a finished rebase left holds nothing
    replay_probe.write_text(pathlib.Path(team.box.git("rev-parse", "--absolute-git-dir", cwd=finished).strip()), "REBASE_HEAD", team.box.git("commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "replaced").strip() + "\n")
    shutil.rmtree(trees[-1])
    said = team.close()
    return not finished.exists() and all(tree.exists() for tree in trees[:-1]) and str(trees[-1]) in team.box.git("worktree", "list") and all(f"holds {one[:9]}" in said for one in commits), said


def reftable(team):
    team.box.git("refs", "migrate", "--ref-format=reftable")
    tree, base = team.tree(), team.box.git("rev-parse", "HEAD").strip()
    lone = team.box.git("commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "held by the pick").strip()
    team.box.git("update-ref", "CHERRY_PICK_HEAD", lone, cwd=tree)
    said = team.close() + team.later(8)
    return tree.exists() and team.box.git("rev-parse", "CHERRY_PICK_HEAD", cwd=tree).strip() == lone and "refs as reftable" in said, said


def submodule(team):
    (part := team.box.work / "part").mkdir()
    team.box.git("init", "-q", "-b", "main", cwd=part)
    team.commit(part, "p.txt", "part\n")
    allow = ("-c", "protocol.file.allow=always")
    team.box.git(*allow, "submodule", "--quiet", "add", part, "part")
    team.box.git("config", "-f", ".gitmodules", "submodule.part.ignore", "all")
    team.box.git("commit", "-qam", "add part")
    team.box.git("push", "-q", "origin", "main")
    trees = [team.tree(), team.tree(f"{NAME}-hidden", team.box.work / "hidden"), team.tree(f"{NAME}-gone", team.box.work / "gone")]
    bare = team.tree(f"{NAME}-bare", team.box.work / "bare")  # its submodule was never fetched, so git removes it
    for tree in trees:
        team.box.git(*allow, "submodule", "--quiet", "update", "--init", cwd=tree)
    team.box.git("switch", "-q", "-c", "mine", cwd=trees[0] / "part")
    team.commit(trees[0] / "part", "mine.txt", "unpushed\n")
    team.box.git("switch", "-q", "--detach", "main", cwd=trees[0] / "part")
    replay_probe.write_text(trees[1] / "part", "p.txt", "mine\n")
    shutil.rmtree(trees[2])
    said = team.box.python(SCRIPTS / "use-session.py", "close", NAME, LC_ALL="de_DE.UTF-8", LANGUAGE="de").stdout + team.later(8)
    return all((tree / "part" / "p.txt").exists() for tree in trees[:2]) and str(trees[2]) in team.box.git("worktree", "list") and not bare.exists() \
        and said.count("containing submodules") == 2 and "a submodule's repository" in said, said


def stray(team):
    trees = [team.tree(), team.tree(f"{NAME}-more", team.box.work / "more")]
    said = team.close()
    held = team.held()[0]
    (held / "tree-0").rename(held / "mine")
    try:
        refused = team.restore(said)
    except RuntimeError as e:
        refused = str(e)
    still = not any(tree.exists() for tree in trees) and "in neither place" in refused and "mine" in refused
    (held / "mine").rename(held / "tree-0")
    replay_probe.write_text(held, "notes.txt", "mine\n")
    back = team.restore(said)
    late = team.later(8, "closing.Held('idle-worker'); (closing.Held('empty-worker').folder / 'own.txt').write_text('mine')") + team.later(17)
    own = next(one for one in team.held() if (one / "own.txt").exists())  # beside a close that took nothing
    again = team.script("use-landing.py", "restore", own.name)
    still = still and (own / "own.txt").exists() and "somebody put own.txt there" in again and late.count("holds nothing a close put away") >= 2 and "stopped half way" not in late and not any(one.name.startswith("idle") for one in team.held())
    return still and all((tree / "a.txt").exists() for tree in trees) and (held / "notes.txt").exists() and "somebody put notes.txt there" in back, refused + back + late


def half(team):
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.merge(tree)
    before = team.whole(tree)
    team.later(0, f"""import os
def rename(source, target, rename=closing.os.rename):
    rename(source, target)
    if "tree-0" in str(target):
        os._exit(9)
closing.os.rename = rename
closing.remove([{NAME!r}])""")
    held = team.held()
    said = team.close()
    late = team.later(8)
    back = team.restore(said) if "restore" in said else ""
    return len(held) == 1 and "an earlier close holds it" in said and team.whole(tree) == before and not team.held(), said + late + back


def stale_ref(team):
    tree = team.tree()
    base = team.box.git("rev-parse", "HEAD").strip()
    lone = team.box.git("commit-tree", f"{base}^{{tree}}", "-p", base, "-m", "never landed").strip()
    refs = [f"refs/remotes/origin/{NAME}{word}" for word in ("", "-old", "-moved")]
    team.box.git("config", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main")
    team.box.git("push", "-q", "origin", f"main:refs/heads/{NAME}-moved")  # `origin` holds a landed tip where the ref names another
    for ref in refs:
        team.box.git("update-ref", ref, lone)
    said = team.close()
    return not tree.exists() and not team.branches() and said.count("origin branch") == 1 and "kept" not in said and f"{NAME}-moved" not in team.box.git("branch", cwd=team.origin) and [team.box.git("rev-parse", ref).strip() for ref in refs] == [lone] * 3, said


def clones(team):
    team.commit(team.root, "c.txt", "more\n")
    team.box.git("push", "-q", "origin", "main")
    seen, root = [], team.root
    for word, how in (("shallow", ("--depth=1",)), ("borrowed", ("--shared",)), ("packed", ())):
        place = team.box.work / word
        team.box.git("clone", "-q", *how, f"file://{team.origin}" if word == "shallow" else team.origin, place, cwd=team.box.work)
        (tree := place / ".claude" / "worktrees" / NAME).parent.mkdir(parents=True)
        team.box.git("worktree", "add", "-q", "-b", NAME, tree, cwd=place)
        if word == "packed":
            team.box.git("commit", "-q", "--allow-empty", "-m", "loose", cwd=place)
            for _ in range(2):  # the first packs the loose files, the second drops them
                team.box.git("maintenance", "run", "--task=loose-objects", cwd=place)
            if not list((place / ".git" / "objects" / "pack").glob("loose-*.pack")):
                return False, "git made no loose pack"
        done = team.box.python(SCRIPTS / "use-landing.py", "--repository", place, "remove", NAME)
        gone = not tree.exists()
        held = re.search(r" restore (\S+?)`", done.stdout)
        back = team.box.python(SCRIPTS / "use-landing.py", "--repository", place, "restore", held[1]) if held else done
        seen.append((word, gone and (tree / "c.txt").exists() and not team.box.git("status", "--porcelain", cwd=tree), done.stdout + done.stderr + back.stdout + back.stderr))
    return all(passed for _, passed, _ in seen), seen


def expired(team):
    trees = [team.tree(), team.tree(f"{NAME}-more", team.box.work / "more")]
    (trees[1] / "cache").mkdir()
    replay_probe.write_text(team.root, ".git/info/exclude", "cache/\n")
    replay_probe.write_text(trees[1] / "cache", "part", "made\n")
    os.utime(trees[1] / "cache" / "part", (2 ** 32, 2 ** 32))  # a time in the future, as an archive may carry
    (store := team.box.work / "store").write_text("shared\n")
    os.link(store, trees[1] / "cache" / "shared")  # as a package manager's cache does
    store.chmod(0o444)
    (trees[1] / "cache").chmod(0o500)
    said = team.close()
    early, held = team.later(6), team.held()
    late = team.later(8)
    return len(held) == 1 and not team.held() and store.stat().st_mode & 0o777 == 0o444, said + early + late


def changed(team):
    seen = []
    for word in ("edited", "back-dated", "deleted", "added", "renamed", "unreadable", "unlisted", "nested", "no-record"):
        name = f"{word}-worker"
        team.commit(team.tree(name), f"{word}.txt", "work\n")
        team.merge(None, name)
        if word in ("unlisted", "nested"):
            replay_probe.write_text(team.root, ".git/info/exclude", "cache/\n")
            (inner := team.root / ".claude" / "worktrees" / name / "cache" / "objects.git" / "objects").mkdir(parents=True)
            replay_probe.write_text(inner, "part", "made\n")
        team.close(name)
        held = next(one for one in team.held() if one.name.startswith(word))
        file = held / "tree-0" / f"{word}.txt"
        if word in ("edited", "back-dated"):
            file.write_text("mine\n")
        if word == "back-dated":
            os.utime(file, (1, 1))
        elif word == "deleted":
            file.unlink()
        elif word == "added":
            replay_probe.write_text(held, "notes.txt", "mine\n")
        elif word == "renamed":
            (held / "tree-0").rename(held / "mine")
        elif word == "unreadable":
            file.chmod(0)
        elif word == "unlisted":
            (held / "tree-0" / "cache").chmod(0)
        elif word == "nested":
            replay_probe.write_text(held / "tree-0", "cache/objects.git/objects/part", "mine\n")
        elif word == "no-record":
            (held / "record.json").write_text("junk")
        seen.append(held)
    said = team.later(8)
    named = all(held.exists() and held.name in said for held in seen) and said.count("it changed since") == 6 and said.count("cannot be read") == 3
    seen[5].joinpath("tree-0", "unreadable.txt").chmod(0o644)
    seen[6].joinpath("tree-0", "cache").chmod(0o755)
    return named and all((held / "objects.git" / "HEAD").exists() for held in seen), said


def copy(team):
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.box.git("push", "-q", "origin", NAME)
    team.merge(tree)
    before = team.whole(tree)
    empty = team.later(0, f"""import os
closing.Held({NAME!r})
os._exit(9)""")
    empty += team.script("use-landing.py", "restore", team.held()[0].name)
    seen = [team.later(0, f"""import os
def stop(*_):
    os._exit(9)
closing.os.rename = stop
closing.remove([{NAME!r}])""")]
    whole = team.whole(tree) == before and len(team.held()) == 1
    for change in ("""def link_objects(source, target, link=closing.link_objects):
    link(source, target)
    for one in closing.object_files(target):
        (target / one).unlink()
closing.link_objects = link_objects""", """import errno
def link(*_):
    raise OSError(errno.EPERM, "no links here")
closing.os.link = link"""):
        seen.append(team.later(0, f"{change}\nprint(closing.remove([{NAME!r}]))"))
        whole = whole and team.whole(tree) == before and len(team.held()) == 1
    return whole and "held nothing" in empty and NAME in team.box.git("branch", cwd=team.origin) and seen[1].count("the held object files lack a part") == 2 and seen[2].count("no links here") == 2, seen


def links(team):
    """The history holds 3 MB that no worktree does, so what the listing counts of the object files shows in its number."""
    (team.root / "big.bin").write_bytes(os.urandom(3_000_000))
    team.commit(team.root, "c.txt", "big\n")
    team.box.git("rm", "-q", "big.bin")
    team.box.git("commit", "-q", "-m", "drop")
    team.box.git("push", "-q", "origin", "main")
    team.box.git("repack", "-q", "-d")
    team.commit(team.tree(), "b.txt", "work\n")
    team.merge(None)
    objects = team.root / ".git" / "objects"
    seen = lambda: {path.name: (path.stat().st_ino, path.stat().st_mode, path.read_bytes()) for path in [*objects.glob("[0-9a-f]" * 2 + "/*"), *objects.glob("pack/pack-*")]}
    room = lambda: float(re.search(r"held now, ([0-9.]+) MB", team.script("use-landing.py", "restore"))[1])
    before, said = seen(), team.close()
    linked = all(path.stat().st_ino == before[path.name][0] for path in team.held()[0].glob("objects.git/objects/pack/pack-*"))
    team.tree("second-worker")
    team.close("second-worker")
    rooms = [room()]
    team.box.git("gc", "-q", "--prune=now")
    after = seen()
    rooms.append(room())
    team.later(8)
    return linked and all(after[name] == was for name, was in before.items() if name in after) and seen() == after and not team.held() and rooms[0] < 1 and 3 < rooms[1] < 5, f"{said}{rooms}"


def reset(team):
    """A close that takes a worktree alone, and one that takes a branch alone, each at a commit only `main` holds."""
    tree = team.tree()
    team.commit(team.root, "b.txt", "work\n")
    team.box.git("checkout", "-q", "--detach", "main", cwd=tree)
    team.box.git("branch", "-D", NAME)
    team.box.git("branch", "lone-worker")
    before, tip = team.whole(tree)[0], team.box.git("rev-parse", "main")
    said = [team.close(), team.close("lone-worker")]
    team.box.git("reset", "-q", "--hard", "HEAD~1")
    team.box.git("reflog", "expire", "--expire=now", "--all")
    team.box.git("gc", "-q", "--prune=now")
    whole = lambda: team.box.python("-c", f"import subprocess, sys; sys.exit(subprocess.run(['git', 'rev-list', '--objects', '--quiet', {tip.strip()!r}]).returncode)", cwd=team.root).returncode == 0
    lost, seen = not whole(), []
    for one in said:
        team.restore(one)
        seen.append(whole())
        if len(seen) == 1:
            same = team.whole(tree)[0] == before
            team.box.git("worktree", "remove", tree)
            team.box.git("gc", "-q", "--prune=now")
    return lost and seen == [True, True] and same and team.box.git("rev-parse", "lone-worker") == tip, [said, seen]


def origin_tips(team):
    """A local branch behind `origin`, both landed, and a branch on `origin` alone, whose name is taken before the restore."""
    behind, lone = f"{NAME}-behind", f"{NAME}-lone"
    team.commit(team.root, "b.txt", "work\n")
    team.box.git("push", "-q", "origin", "main", f"main:{behind}", f"main:{lone}")
    team.box.git("branch", behind, "main~1")
    tip, said = team.box.git("rev-parse", "main").strip(), team.close()
    there = team.box.git("branch", cwd=team.origin)
    named = behind in there and lone not in there and f"origin branch {behind} kept, it stands at {tip[:9]}" in said and not team.branches()
    team.box.git("branch", lone, "main~1")
    refused = team.box.python(SCRIPTS / "use-landing.py", "restore", team.held()[0].name)
    stands = refused.returncode == 1 and f"branch {lone} stands at" in refused.stderr and team.branches() == {lone} and len(team.held()) == 1
    team.box.git("branch", "-D", lone)
    team.later(0, f"""import os

closing.link_objects = lambda *_: os._exit(9)
closing.restore({team.held()[0].name!r})""")
    stands = stands and "a close or a restore of it stopped half way" in team.later(8)
    back = team.restore(said)
    return named and stands and team.box.git("rev-parse", lone).strip() == tip and f"`git push origin {lone}`" in back and behind not in back.partition("origin branch")[2], said + refused.stderr + back


def hangs(team):
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.box.git("push", "-q", "origin", NAME)
    team.merge(tree)
    before = team.whole(tree)
    said = team.later(0, f"""def git(*words, git=closing.git, **options):
    if words[0] == "push":
        raise closing.shell.NoAnswer("the push gave no answer")
    return git(*words, **options)
closing.git = git
print("\\n".join(closing.remove([{NAME!r}])))""")
    late = team.later(8)
    kept = len(team.held()) == 1 and "a close or a restore of it stopped half way" in late
    return not tree.exists() and kept and "the push gave no answer" in said and "held until you delete it" in said and bool(team.restore(said)) and team.whole(tree) == before, said + late


def way_back(team):
    """A close whose second move fails, once with the way back open and once with it closed as well."""
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.merge(tree)
    before, seen = team.whole(tree), []
    for shut in (False, True):
        seen.append(team.later(0, f"""import os
def rename(source, target, rename=os.rename):
    if os.path.basename(target) == "entry-0" or {shut} and os.path.basename(source) == "tree-0":
        raise OSError(1, "no move")
    rename(source, target)
closing.os.rename = rename
print("\\n".join(closing.remove([{NAME!r}])))"""))
        if not shut:
            stayed = team.whole(tree)[0] == before[0] and not list(team.held()[0].glob("tree-*")) if team.held() else team.whole(tree)[0] == before[0]
            if team.held():
                team.restore(seen[0])
    late = team.later(8)
    kept = len(team.held()) == 1 and "a close or a restore of it stopped half way" in late
    return stayed and kept and bool(team.restore(seen[1])) and team.whole(tree)[0] == before[0], [*seen, late]


def own_close(team):
    """A removal whose move fails, as when the session's own close takes the worktree at the same time."""
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.merge(tree)
    said = team.later(0, f"""import os
def rename(source, target, rename=os.rename):
    if os.path.basename(target) == "tree-0":
        raise OSError(2, "no such folder")
    rename(source, target)
closing.os.rename = rename
print("\\n".join(closing.remove([{NAME!r}])))""")
    return f"the close {NAME} asked for itself may be taking it: run this again once " in said and "/teamwork/close-session/closed.log says what it removed" in said and tree.is_dir(), said


def ended(team):
    """A deletion that stopped, ended by the next close, and two closes in one second, each in a folder of its own."""
    team.tree()
    team.close()
    held = team.held()[0]
    held.rename(held.with_name(f"{held.name}.gone"))
    said = team.later(0, """time.gmtime = lambda *_: (2026, 1, 1, 0, 0, 0, 0, 1, 0)
print(closing.Held("a-worker").id, closing.Held("a-worker").id)""")
    return "a-worker-20260101-000000 a-worker-20260101-000000-1" in said and not any(one.name.endswith(".gone") for one in team.held()), said


def spaced(team):
    team.root = team.box.repository = team.root.rename(team.root.with_name("a repo"))
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.merge(tree)
    return team.undone(tree)


def expired_gc(team):
    """A `git gc` between the close and its day changes the links' count alone."""
    team.commit(team.tree(), "b.txt", "work\n")
    team.merge(None)
    team.close()
    time.sleep(1.1)
    team.box.git("gc", "-q", "--prune=now")
    said = team.later(8)
    return not team.held(), said


def worker_name(team):
    """An `origin` branch the worker owns whose name `landing.WORKER_BRANCH` does not match."""
    branch = f"{NAME}-two-words"
    team.box.git("push", "-q", "origin", f"main:{branch}")
    said = team.close()
    return branch in team.box.git("branch", cwd=team.origin) and f"origin branch {branch} kept, not a worker branch name" in said, said


def lease(team):
    """A commit pushed to a branch on `origin` alone between the reading of its tip and its removal."""
    team.box.git("push", "-q", "origin", f"main:{NAME}")
    later = team.box.git("commit-tree", "main^{tree}", "-p", "main", "-m", "later").strip()
    said = team.later(0, f"""import subprocess
def git(*words, git=closing.git, **options):
    if words[0] == "push":
        subprocess.run(["git", "push", "-q", "origin", "{later}:refs/heads/{NAME}"], check=True)
    return git(*words, **options)
closing.git = git
print("\\n".join(closing.remove([{NAME!r}])))""")
    return team.box.git("rev-parse", NAME, cwd=team.origin).strip() == later and f"origin branch {NAME} kept" in said and not team.held(), said


def inner(team):
    tree = team.tree()
    replay_probe.write_text(team.root, ".git/info/exclude", "in/\n")
    team.tree("person", tree / "in")
    said = team.close()
    return (tree / "in").exists() and f"it holds the worktree {tree / 'in'}" in said, said


def taken(team):
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.merge(tree)
    before, said = team.whole(tree), team.close()
    tree.mkdir()
    blocked = team.box.python(SCRIPTS / "use-landing.py", "restore", team.held()[0].name)
    apart = not team.branches() and f"{tree} exists" in blocked.stderr
    tree.rmdir()
    new = team.tree()
    refused = team.box.python(SCRIPTS / "use-landing.py", "restore", team.held()[0].name)
    stands = new.is_dir() and team.branches() == {NAME} and len(team.held()) == 1  # nothing moved
    second = team.close()
    unknown = team.box.python(SCRIPTS / "use-landing.py", "restore", "gone-worker-20260101-000000")
    team.restore(said)
    return apart and refused.returncode == 1 and "nothing brought back" in refused.stderr and f"branch {NAME} stands at" in refused.stderr and stands \
        and unknown.returncode == 1 and "nothing is held as" in unknown.stderr and team.whole(tree) == before, said + refused.stderr + second + unknown.stderr


def other_disk(team):
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.merge(tree)
    before = team.whole(tree)
    seen = [team.later(0, f"{apart}\nprint(closing.remove([{NAME!r}]))") for apart in (
        f"closing.disk = lambda path: str(path) == {str(tree)!r}", """import errno
def rename(source, target, rename=closing.os.rename):
    if "tree-0" in str(target):
        raise OSError(errno.EXDEV, "two disks")
    rename(source, target)
closing.os.rename = rename""")]
    return team.whole(tree) == before and not team.held() and f"`git worktree remove {tree}` removes it" in seen[0] and "two disks" in seen[1], seen


def manager(team):
    team.box.git("branch", "probe-manager-notes")
    said = team.close("probe-manager")
    return team.branches() == {"probe-manager-notes"}, said


def detached(team):
    tree = team.tree()
    team.box.git("checkout", "-q", "--detach", cwd=tree)
    team.commit(tree, "b.txt", "work\n")
    head = team.box.git("rev-parse", "HEAD", cwd=tree).strip()
    said = team.close()
    return tree.exists() and head[:9] in said, said


def missing(team):
    gone, lost, theirs = team.tree(f"{NAME}-gone", team.box.work / "gone"), team.tree(), team.tree("person", team.box.work / "person")
    team.commit(gone, "b.txt", "work\n")
    team.merge(gone, f"{NAME}-gone")
    heads = []
    for tree in (lost, theirs):
        team.box.git("checkout", "-q", "--detach", cwd=tree)
        team.commit(tree, "c.txt", f"{tree.name}\n")
        heads.append(team.box.git("rev-parse", "HEAD", cwd=tree).strip())
        tree.rename(tree.with_name(f"{tree.name}-moved"))
    shutil.rmtree(gone)
    staged = team.tree(f"{NAME}-staged", team.box.work / "staged")
    replay_probe.write_text(staged, "s.txt", "mine\n")
    team.box.git("add", "s.txt", cwd=staged)
    shutil.rmtree(staged)
    away = team.tree(f"{NAME}-away", team.box.work / "drive" / "away")
    away.parent.rename(team.box.work / "unplugged")
    said = team.close()
    listed = team.box.git("worktree", "list", "--porcelain")
    back = team.restore(said)
    said += back
    return str(gone) in team.box.git("worktree", "list", "--porcelain") and f"{NAME}-gone" in back and all(head in listed for head in heads) and str(staged) in listed and str(away) in listed and "as of a drive not plugged in" in said and "it holds staged changes" in said and str(gone) not in listed and heads[0][:9] in said, said


def other(team):
    tree = team.tree("another-worker")
    said = team.close()
    return tree.exists() and team.branches() == {"another-worker"}, said


def peer(team):
    lent = team.tree(f"{NAME}-lent", team.root / ".claude" / "worktrees" / "peer-worker")
    stood = team.tree(f"{NAME}-stood", team.box.work / "stood")
    (stood / "inner").mkdir()
    run = team.tree(f"{NAME}-run", team.box.work / "run")
    team.box.herdr([replay_probe.agent("some-worker", 2, cwd=str(stood / "inner")), replay_probe.agent("a-worker", 3, cwd=str(team.root), foreground_cwd=str(run))])
    said = team.close()
    return all(tree.exists() for tree in (lent, stood, run)) and team.branches() == {f"{NAME}-lent", f"{NAME}-stood", f"{NAME}-run"} and "it is the worktree of peer-worker" in said \
        and said.count("a live session stands in it") == 2, said


def headless(team):
    team.box.git("remote", "set-head", "origin", "--delete")
    team.box.git("config", "remote.origin.followRemoteHEAD", "never")
    team.commit(team.tree(), "b.txt", "work\n")
    team.box.git("push", "-q", "origin", NAME)
    team.box.git("merge", "-q", "--ff-only", NAME)
    said = team.close()
    return team.branches() == {NAME} and NAME in team.box.git("branch", cwd=team.origin) and f"branch {NAME} kept" in said, said


def unpushed(team):
    team.commit(team.tree(), "b.txt", "work\n")
    team.box.git("merge", "-q", "--ff-only", NAME)
    said = team.close()
    return team.branches() == {NAME} and f"branch {NAME} kept" in said, said


def ahead(team):
    team.box.git("config", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main")
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    team.box.git("push", "-q", "origin", NAME)
    team.merge(tree)
    clone = team.box.work / "clone"
    team.box.git("clone", "-q", "-b", NAME, team.origin, clone, cwd=team.box.work)
    team.commit(clone, "c.txt", "later\n")
    team.box.git("push", "-q", "origin", NAME, cwd=clone)
    said = team.close()
    head = team.box.git("rev-parse", "HEAD", cwd=clone).strip()
    return team.box.git("rev-parse", NAME, cwd=team.origin).strip() == head and f"branch {NAME} kept, unmerged commits at {head[:9]}" in said, said


def unreachable(team):
    team.commit(team.tree(), "b.txt", "work\n")
    pushed = team.tree(f"{NAME}-pushed", team.box.work / "pushed")
    team.commit(pushed, "c.txt", "more\n")
    team.box.git("push", "-q", "origin", f"{NAME}-pushed")
    clone = team.box.work / "clone"
    team.box.git("clone", "-q", team.origin, clone, cwd=team.box.work)
    team.box.git("pull", "-q", "--ff-only", team.root, NAME, cwd=clone)
    team.box.git("push", "-q", "origin", "main", cwd=clone)
    team.tree(f"{NAME}-done", team.box.work / "done")
    team.box.git("update-ref", f"refs/remotes/origin/{NAME}-done", "main")
    team.origin.rename(away := team.box.work / "away.git")
    said = team.close()
    return team.branches() == {NAME, f"{NAME}-pushed"} and f"origin branch {NAME}-done not looked at" in said and pushed.exists() and f"{NAME}-pushed" in team.box.git("branch", cwd=away), said


def flagged(team):
    trees = [team.tree(f"{NAME}-{flag.partition('-')[0]}", team.box.work / flag) for flag in ("skip-worktree", "assume-unchanged")]
    for tree in trees:
        team.box.git("update-index", f"--{tree.name}", "a.txt", cwd=tree)
        replay_probe.write_text(tree, "a.txt", "mine\n")
    return team.undone(*trees)


def unread(team):
    broken, gone = team.tree(f"{NAME}-broken", team.box.work / "broken"), team.tree(f"{NAME}-gone", team.box.work / "gone")
    replay_probe.write_text(team.root / ".git" / "worktrees" / "broken", "index", "junk")
    team.box.git("worktree", "lock", gone)
    shutil.rmtree(gone)
    (place := team.root / ".claude" / "worktrees" / NAME).mkdir(parents=True)
    said = team.close()
    return broken.exists() and place.exists() and team.branches() == {f"{NAME}-broken", f"{NAME}-gone"} \
        and all(words in said for words in ("index file smaller than expected", "its folder is missing", "git lists no worktree there")), said


def stands(team):
    trees = [team.tree(), team.tree(f"{NAME}-more", team.box.work / "more")]
    done = team.box.python(SCRIPTS / "use-landing.py", "remove", NAME, cwd=trees[1])
    return done.returncode == 2 and all(tree.exists() for tree in trees), done.stdout + done.stderr


def no_list(team):
    tree, seen = team.tree(), []
    for broken in ("exit 1", "echo junk", "exec sleep 60"):
        (herdr := replay_probe.write_text(team.box.bin, "herdr", f"#!/bin/sh\n{broken}\n")).chmod(0o755)  # before the fake one on PATH
        done = team.box.python(SCRIPTS / "use-landing.py", "remove", NAME, **({"TEAMWORK_TOOL_TIMEOUT": 6} if "sleep" in broken else {}))
        seen.append((done.returncode, "herdr gives no list" in done.stderr, tree.exists() and team.branches() == {NAME}))
    herdr.unlink()
    said = team.script("use-landing.py", "remove", NAME)
    return seen == [(2, True, True)] * 3 and not tree.exists(), f"{seen} {said}"


def unlisted(team):
    """The worker's session runs while herdr lists none, then a session of no name in the worker's second worktree."""
    tree, second, own_id, refused = team.tree(), team.tree(f"{NAME}-second"), str(uuid.uuid4()), []
    replay_probe.keep_session(team.box, NAME, own_id, tree)
    with replay_probe.ClaudeProcess(team.box, own_id, "--resume", own_id) as running:
        for script, *words in (("use-session.py", "close", NAME), ("use-landing.py", "remove", "other-worker", NAME)):
            done = team.box.python(SCRIPTS / script, *words)
            refused.append((done.returncode != 0 and tree.exists() and second.exists() and team.branches() == {NAME, f"{NAME}-second"} and NAME in done.stderr
                            and f"pid {running.process.pid}" in done.stderr, done.stdout, done.stderr))
        team.box.herdr([replay_probe.agent(NAME, 2, agent_session={"value": own_id}, cwd=str(tree))])
        began = time.time()
        done = team.box.python(SCRIPTS / "use-landing.py", "remove", NAME)
        refused.append((done.returncode == 2 and "still live" in done.stderr and time.time() - began < 10, done.stderr))  # one herdr lists is not waited for
        team.box.herdr([])
    with replay_probe.ClaudeProcess(team.box, str(uuid.uuid4()), folder=second):
        stood = team.close()
        left = not tree.exists() and second.exists() and team.branches() == {f"{NAME}-second"} and f"worktree {second} kept, a live session stands in it" in stood
    said = team.close()
    return all(ok for ok, *_ in refused) and left and not second.exists() and not team.branches(), (refused, stood, said)


def ending(team):
    """The worker's process outlives its row in herdr a moment, and the close waits for it."""
    tree, own_id = team.tree(), str(uuid.uuid4())
    replay_probe.keep_session(team.box, NAME, own_id, tree)
    with replay_probe.ClaudeProcess(team.box, own_id, "--resume", own_id) as running:
        team.box.herdr([replay_probe.agent(NAME, 2, agent_session={"value": own_id}, cwd=str(tree))])

        def end():
            while team.box.herdr_state()["agents"]:
                time.sleep(0.1)
            time.sleep(2)
            running.__exit__()
        threading.Thread(target=end, daemon=True).start()
        said = team.close()
    return not tree.exists() and not team.branches(), said


def old_git(team):
    """A git older than 2.45 prints the flag it does not know back."""
    tree, real = team.tree(), shutil.which("git")
    (git := replay_probe.write_text(team.box.bin, "git", f"""#!/bin/sh\ncase "$*" in *--show-ref-format*) echo --show-ref-format;; *) exec {shlex.quote(real)} "$@";; esac\n""")).chmod(0o755)
    said = team.close()
    git.unlink()
    return not tree.exists() and not team.branches(), said


def waiting(team):
    tree = team.tree()
    task = team.box.task("Probe a held task", holders=NAME)
    said = team.close()
    return tree.exists() and team.branches() == {NAME} and f"it still held #{task}" in said, said


def inside(team):
    tree, link = team.tree(), team.box.work / "linked-checkout"
    (tree / "sub").mkdir()
    link.symlink_to(team.root)
    refused = [team.landing("remove", NAME, cwd=tree), team.landing("remove", NAME, cwd=tree / "sub"), team.landing("remove", NAME, "--repository", link, cwd=tree)]
    team.box.herdr([replay_probe.agent(NAME, 2)])
    refused.append(team.landing("remove", NAME))
    team.box.herdr([])
    stays, said = tree.is_dir(), refused[0].stderr
    # the stand-in shell is at the sandbox's $HOME, which is where the printed call moves to
    ran = replay_probe.sh("sh", "-c", said.split("Run: ", 1)[-1].strip(), cwd=tree, environment=team.box.environment, check=False)
    return stays and [done.returncode for done in refused] == [2] * 4 and "cd ~ && " in said and f"use-landing.py --repository {team.root.resolve()}" in said \
        and ran.returncode == 0 and not tree.exists(), [(done.returncode, done.stderr) for done in (*refused, ran)]


def abandoned(team):
    tree = team.tree()
    team.script("use-landing.py", "change", NAME, "Probe change", replay_probe.write_text(team.box.work, "body.md", "Probe.\n"))
    # a second change, merged at the tip by hand, so the branch counts as landed
    team.box.put_change(2, {**team.box.change(1), "number": 2, "state": "CLOSED", "mergedAt": "2026-12-11T00:00:00Z", "headRefOid": team.box.git("rev-parse", NAME).strip()})
    said = team.script("use-landing.py", "remove", NAME)
    return not tree.exists() and team.box.change(1)["state"] == "CLOSED", said


def close_first(team):
    team.box.herdr([replay_probe.agent(NAME, 2)])
    tree, task = team.tree(), team.box.task("Probe a held task", holders=NAME)
    team.commit(tree, "work.txt", "unmerged\n")
    closing = team.box.python(SCRIPTS / "use-session.py", "close", NAME, "--remove-worktree", pane="w1:p2", cwd=tree, TEAMWORK_CLOSE_SESSION_TIMEOUT="20")
    log, end = team.root / ".git" / "teamwork" / "close-session" / "closed.log", time.monotonic() + 120
    while "kept" not in (text := log.read_text() if log.exists() else "") and time.monotonic() < end:  # the detached close runs on after the call
        time.sleep(0.2)
    live, held = team.box.herdr_state()["agents"], team.script("use-board.py", "read", task)
    return closing.returncode == 0 and not live and tree.exists() and team.branches() == {NAME} and 0 <= text.find(f"{NAME} exited") < text.find(f"branch {NAME} kept") \
        and "\nholders: \n" in held, [closing.stdout, closing.stderr, live, text, held]


def close_timeout(team):
    team.box.herdr([replay_probe.agent(NAME, 2, "working")])
    task = team.box.task("Probe a held task", holders=NAME)
    closing = team.box.python(SCRIPTS / "use-session.py", "close", NAME, TEAMWORK_CLOSE_SESSION_TIMEOUT="1")
    held = team.script("use-board.py", "read", task)
    return closing.returncode == 1 and f"\nholders: {NAME}\n" in held, [closing.returncode, closing.stderr, held]


def own_change(team):
    seen, body = [], replay_probe.write_text(team.box.work, "body.md", "Probe change. Closes #1.\n")
    for at, (branch, allowed) in enumerate(((NAME, True), (f"replay-{NAME}", False), ("refactor-lead-worker", False)), 1):
        tree = team.tree(branch)
        team.commit(tree, f"{at}.txt", "work\n")
        team.script("use-landing.py", "change", branch, "Probe change", body, cwd=tree)
        second = team.landing("change", branch, "Probe change", body, cwd=tree)
        merged = team.landing("merge", at, "HEAD", who=NAME, cwd=tree)
        dropped = team.landing("abandon", at, "taken over by another task", who=NAME, cwd=tree)
        state = team.box.change(at)["state"]
        seen.append((second.returncode == 1 and "holds one open change" in second.stderr and merged.returncode and allowed != ("may not write a merge" in merged.stderr)
                     and (dropped.returncode, state) == ((0, "CLOSED") if allowed else (1, "OPEN")), branch, second.stderr, merged.stderr, dropped.stderr, state))
    foreign = team.landing("add", NAME, "main", f"w1-{NAME}")
    return all(row[0] for row in seen) and foreign.returncode == 1 and f"is not {NAME}'s" in foreign.stderr, (seen, foreign.stderr)


def handed(team):
    tree = team.tree()
    team.commit(tree, "b.txt", "work\n")
    cited = [team.box.task(f"Probe a task of {holder}", holders=holder) for holder in ("heir-worker", "stray-worker")][0]
    body = replay_probe.write_text(team.box.work, "body.md", "Probe change.\n")
    team.script("use-landing.py", "change", NAME, f"Probe change (task {cited})", body, cwd=tree)
    barred = {who: "may not write a merge" in team.landing("merge", "1", "HEAD", who=who, cwd=tree).stderr for who in ("heir-worker", "other-worker", "stray-worker", "teamwork-manager")}
    filed = team.landing("change", "teamwork-manager", "Probe change", body, who="teamwork-manager").stderr
    return barred == {who: who != "heir-worker" for who in barred} and "may not write a change" in filed, (barred, filed)


CASES = {"landed": landed, "by-hand": by_hand, "folders": folders, "second": second, "no-commit": no_commit, "partly": partly, "unlanded": unlanded,
         "unclean": unclean, "ignored": ignored, "locked": locked, "own-base": own_base, "unfinished": unfinished, "alone": alone, "reftable": reftable, "submodule": submodule, "stray": stray, "half": half, "stale-ref": stale_ref, "clones": clones, "expired": expired, "changed": changed, "copy": copy, "links": links, "reset": reset, "origin-tips": origin_tips, "hangs": hangs, "way-back": way_back, "own-close": own_close, "ended": ended, "spaced": spaced, "inner": inner, "expired-gc": expired_gc, "worker-name": worker_name, "lease": lease, "taken": taken, "other-disk": other_disk,
         "manager": manager, "detached": detached, "missing": missing, "other": other, "peer": peer, "headless": headless, "unpushed": unpushed, "ahead": ahead, "unreachable": unreachable,
         "flagged": flagged, "unread": unread, "stands": stands, "no-list": no_list, "unlisted": unlisted, "ending": ending, "old-git": old_git, "waiting": waiting,
         "inside": inside, "abandoned": abandoned, "close-first": close_first, "close-timeout": close_timeout, "own-change": own_change, "handed": handed}


if __name__ == "__main__":
    sys.exit(replay_probe.run_together(__doc__, CASES, "close-cleanup-", lambda work: Team(work, remote=work.name not in ("no-commit", "own-base", "reset")), "close cleanup"))
