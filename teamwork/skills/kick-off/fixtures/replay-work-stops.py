#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Stop a worker midway in a scratch repository, with a commit, an edit, a new file and an open change, by `stop-work.py`, and check what stands after, printing `ok <case>`
or `fail <case>: <what it saw>` per case, then `PASS work stops` or `FAIL work stops`; exit 1 on any failure:
- `pause`: the session closes, the task is parked, the change stays open, the worktree stays as it was, and the task names who had it, the kept commit, the last report and the way on;
- `until`: the same with the task waiting on another one, parked by nobody;
- `drop`: the task stops, its change is abandoned, every edit stays in a branch and in the worktree, and the task that waits on it is named;
- `told-owner`: a pause and a drop print the sentence for the owner, with the title and what waited, and a pause until a task, which needs no word of theirs, prints none;
- `by-hand`: `use-board.py resolve --not-planned` names the task that waits on the stopped one, and the call it prints frees it, its other wait kept;
- `fold`: the other task names the kept commit, and what waited on the stopped task waits on it;
- `hand`: the new worker holds the task on a branch of its own with every edit;
- `running`: while a program the worker started runs, nothing changes and the program is named, still running;
- `working`, `waiting`: while the worker is at work, or idle but waiting on a background command, nothing changes and it is named;
- `queue`: while the change waits in the landing queue the stop names that merge and changes nothing; once its worker ended it the place is free, and the paused change is refused until its task has a holder again;
- `parts`: a pause parks an open part with its task;
- `rebase`, `merging`: an unfinished rebase or merge stays as it was and is told, and a new worker starts from the whole work before it;
- `several`: a worker's second worktree and its branch with no worktree are named, and `hand` asks which of several to start from;
- `refused`: a wait that cannot end or that makes a cycle, a taken name and a wrong one are refused with nothing written, kept or closed;
- `into-waiter`: a task that waited on the stopped one and takes its work over waits on it no more;
- `parked-first`: a worker whose task was parked before is still looked at and closed;
- `shared`: a change that carries another task too stays open and is named;
- `ended`: a pause until a task holds on once that task is completed, for a part and its change too;
- `owners-park`: a task the owner parked goes on only by their words;
- `taken-tree`: a new worker's name whose worktree is there without the work is refused;
- `two-forms`: a pause of the other form writes a record of its own;
- `other-change`: work under an open change for another task of the worker is named and left alone;
- `taken-up`: a dropped task goes on by the calls its record prints;
- `second-rebase`: a second worktree in the middle of a rebase is found and its edits kept;
- `picked`, `stash-only`: a commit only an unfinished pick names gets a branch, and a stash is named, also where it is all the work;
- `broken-tree`: another session's checkout whose `.git` is gone hinders no stop;
- `closed-other`: a change lands though the worker of another task it cites closed, since nobody paused that one;
- `resumed`: a second pause names the first one's snapshot as an earlier state, and the `hand` it prints goes through;
- `brought-back`: the calls the record of each pause prints bring the closed session back;
- `refolded`: a task paused twice is folded by the last state kept alone;
- `went-on`: a task paused while its worker goes on with another is handed on from the work the pause kept;
- `left-alone`: a `hand` that would start without work left alone is refused, and starts from the base only by `--from`;
- `two-trees`: what was kept of a worktree gone since is no earlier state of another;
- `part-only`: a root nobody held, dropped with its held part and reopened alone, still finds the work;
- `answered`: `hand` answers the worker's question, and refuses what is none before it writes;
- `closed-before`: a task whose worker closed before the stop still names it;
- `half`: each way killed before each of its writes in turn and called again leaves the tasks, the change and the records as one call does;
- `other-work`: a worker that holds another task stays live;
- `worker`: a worker that calls it is refused.

usage: replay-work-stops.py [--case <case>]"""
import concurrent.futures
import json
import pathlib
import re
import shlex
import subprocess
import sys
import time

SKILL = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parents[1] / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = SKILL / "scripts"
NAME, MANAGER = "probe-worker", "probe-manager"


class Team:
    def __init__(self, work):
        self.session = f"probe-{work.parent.name}-{work.name}"  # of this case alone, since the cases run together and a program is found by it machine-wide
        self.box = replay_probe.Sandbox(work, [replay_probe.agent(MANAGER, 1), {**replay_probe.agent(NAME, 2), "agent_session": {"value": self.session}}])
        self.tree = pathlib.Path(self.script("use-landing.py", "add", NAME, "main"))
        self.task, self.waiter, self.other = (self.box.task(title, pane="w1:p1") for title in ("Probe the stopped work", "Wait on the stopped work", "Take the work over"))
        self.script("use-board.py", "hold", self.task, "--holders", NAME)
        self.script("use-board.py", "depend", self.waiter, "--depends", self.task)
        replay_probe.write_text(self.tree, "done.txt", "done\n")
        self.commit(self.tree, "half")
        body = replay_probe.write_text(self.box.work, "change.md", f"Probe (task {self.task}).\n")
        self.script("use-landing.py", "change", NAME, f"Probe change (task {self.task})", body, pane="w1:p2")
        self.report = self.script("use-board.py", "comment", self.task, "--reported", "next: write the second half", pane="w1:p2")
        replay_probe.write_text(self.tree, "done.txt", "edited\n")
        replay_probe.write_text(self.tree, "new.txt", "new\n")

    def script(self, name, *argv, pane="w1:p1", ok=True, **options):
        done = self.box.python(SCRIPTS / name, *argv, pane=pane, **options)
        if ok and done.returncode:
            raise RuntimeError(f"{name} {' '.join(map(str, argv))}: {done.stdout}{done.stderr}")
        return done.stdout.strip() if ok else done

    def stop(self, *argv, **options):
        done = self.script("stop-work.py", *argv, ok=False, **options)
        return done.returncode, done.stdout + done.stderr

    def commit(self, tree, title):
        self.box.git("add", "-A", cwd=tree)
        self.box.git("commit", "-q", "-m", title, cwd=tree)

    def extra(self, name="extra.txt"):
        """A second worktree of the worker, with the file NAME uncommitted."""
        tree = self.box.work / "extra"
        self.box.git("worktree", "add", "-q", "-b", f"{NAME}-extra", tree, "main")
        replay_probe.write_text(tree, name, "extra\n")
        return tree

    def clash(self, name="done.txt"):
        """The base takes a commit of the file NAME that the worker's own conflicts with."""
        replay_probe.write_text(self.box.repository, name, "main\n")
        self.box.git("add", name)
        self.box.git("commit", "-q", "-m", "clash")

    def refile(self, *tasks):
        """The worker's open change makes way for one that cites TASKS."""
        self.script("use-landing.py", "abandon", "1", "probe", pane="w1:p2")
        self.script("use-landing.py", "change", NAME, "Probe " + " ".join(f"(task {task})" for task in tasks), replay_probe.write_text(self.box.work, "change.md", "Probe.\n"), pane="w1:p2")

    def owner(self, said, holders):
        """The owner's words SAID set who holds the task; the options and arguments of a call that quotes them."""
        options, words = self.box.decider("owner", said, MANAGER)
        self.script("use-board.py", "decide", self.task, "--decision", "The owner said so", "--holders", holders, *words, pane=None, **options)
        return {"pane": None, **options}, words[words.index("--owner-said"):]

    def read(self, task):
        return self.script("use-board.py", "read", task)

    def head(self, task):
        return self.read(task).split("\nbody sha")[0]

    def program(self):
        """A program the worker's session started, by the environment Claude Code gives it."""
        return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"], env={**self.box.environment, "CLAUDE_CODE_SESSION_ID": self.session})

    def live(self):
        return NAME in {one.get("name") for one in self.box.herdr_state()["agents"]}

    def kept(self, text):
        """Whether TEXT names a commit that holds both edits."""
        found = re.search(r"Kept: branch `(\S+)` at ([0-9a-f]{40})", text)
        return bool(found) and self.box.git("rev-parse", found[1]).strip() == found[2] and self.holds(found[2])

    def holds(self, commit):
        return self.box.git("show", f"{commit}:done.txt") + self.box.git("show", f"{commit}:new.txt") == "edited\nnew\n"

    def untouched(self):
        return self.box.git("status", "--porcelain", cwd=self.tree) == " M done.txt\n?? new.txt\n"

    def told(self, text):
        return all(word in text for word in (f"Had it: {NAME}", self.report, "To go on: ", f"Waits on it: #{self.waiter} "))


def pause(team, *more):
    code, said = team.stop("pause", team.task, *more)
    text = team.read(team.task)
    return not code and not team.live() and team.untouched() and team.kept(text) and team.told(text) and team.box.change(1)["state"] == "OPEN" and "state: open" in text, said + team.head(team.task)


def parked(team):
    ok, said = pause(team)
    return ok and "holders: owner" in said, said


def until(team):
    ok, said = pause(team, "--until", team.other)
    return ok and f"depends: #{team.other}" in said and "holders: owner" not in said, said


def drop(team):
    team.script("use-board.py", "depend", team.waiter, "--depends", f"{team.task} {team.other}")
    code, said = team.stop("drop", team.task)
    text = team.read(team.task)
    return (not code and not team.live() and team.untouched() and team.kept(text) and team.told(text) and team.box.change(1)["state"] == "CLOSED" and "state: stopped" in text
            and f"#{team.waiter} Wait on the stopped work: waits on the dropped work" in said and f'depend {team.waiter} --depends "{team.other}"' in text), said + team.head(team.task)


def told_owner(team):
    title = re.match(r"#\d+ (.+)", team.read(team.task))[1]
    said = [team.stop(*call)[1] for call in (("pause", team.task, "--until", team.other), ("pause", team.task), ("drop", team.task), ("drop", team.waiter))]
    lines = [[line for line in one.splitlines() if line.startswith("tell the owner: ")] for one in said]
    return lines == [[], [f'tell the owner: 멈췄습니다: "{title}". 작업물은 모두 보관했고, "재개"라고 하시면 이어서 합니다.'],
                     [f'tell the owner: 그만두었습니다: "{title}". 만들던 것은 지우지 않고 보관했습니다. 이 작업을 기다리던 일: Wait on the stopped work.'],
                     ['tell the owner: 그만두었습니다: "Wait on the stopped work". 만들던 것은 지우지 않고 보관했습니다. 이 작업을 기다리던 일: 없음.']], "\n---\n".join(said)


def stopped_by_hand(team):
    team.script("use-board.py", "depend", team.waiter, "--depends", f"{team.task} {team.other}")
    said = team.script("use-board.py", "resolve", team.task, "--not-planned", "--summary", "Not needed")
    call = re.search(r"`use-board.py (depend .+?)`", said)
    freed = bool(call) and team.script("use-board.py", *shlex.split(call[1]))
    return bool(freed) and f"depends: #{team.other}\n" in team.head(team.waiter) + "\n", said + team.head(team.waiter)


def fold(team):
    code, said = team.stop("fold", team.task, "--into", team.other)
    return (not code and not team.live() and team.untouched() and team.kept(team.read(team.other)) and team.box.change(1)["state"] == "CLOSED" and "state: stopped" in team.head(team.task)
            and "--holders <name> --tier" in team.read(team.other)  # a `start` refuses a task with no tier
            and f"depends: #{team.other}" in team.head(team.waiter)), said + team.head(team.task) + team.head(team.waiter)


def hand(team):
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker")
    head = team.head(team.task)
    return (not code and not team.live() and team.untouched() and team.told(team.read(team.task)) and team.holds("probe-opus-worker") and "(was probe-opus-worker)" in head
            and team.box.change(1)["state"] == "CLOSED"), said + head


def running(team):
    before = team.read(team.task)
    process = team.program()
    try:
        code, said = team.stop("drop", team.task)
        return code == 2 and "time.sleep(600)" in said and process.poll() is None and team.live() and team.read(team.task) == before, said
    finally:
        process.kill()
        process.wait()


def working(team):
    before = team.read(team.task)
    team.box.herdr([{**one, "agent_status": "working"} if one["name"] == NAME else one for one in team.box.herdr_state()["agents"]])
    code, said = team.stop("pause", team.task)
    return code == 2 and f"{NAME} is at work" in said and team.live() and team.read(team.task) == before, said


def waiting(team):
    """A worker idle in herdr whose transcript shows a background command still running."""
    call = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "sleep 600", "run_in_background": True}}]}}
    begun = {"type": "user", "toolUseResult": {"backgroundTaskId": "abc"}, "message": {"content": [{"type": "tool_result", "tool_use_id": "t1", "content": "Command running in background with ID: abc"}]}}
    folder = team.box.config / "projects" / "probe"
    folder.mkdir(parents=True)
    replay_probe.write_text(folder, f"{team.session}.jsonl", "".join(json.dumps(line) + "\n" for line in (call, begun)))
    before = team.read(team.task)
    code, said = team.stop("pause", team.task)
    return code == 2 and "waits on a subagent or a background command" in said and team.live() and team.read(team.task) == before, said


def parts(team):
    part = team.box.task("Do a part of it", "--parent", team.task, holders=NAME, pane="w1:p1")
    code, said = team.stop("pause", team.task)
    return not code and not team.live() and all("holders: owner" in team.head(one) for one in (team.task, part)), said + team.head(part)


def queue(team):
    team.script("use-landing.py", "verdict", "--change", "1", "--head", team.box.git("rev-parse", NAME).strip(), "--base", team.box.git("rev-parse", "main").strip())
    merge = [sys.executable, SCRIPTS / "use-landing.py", "merge", "1", team.box.git("rev-parse", NAME).strip()]
    team.box.put_change(9, {**team.box.change(1), "number": 9, "state": "CLOSED"})  # a turn reads the base of its change
    ahead = "import landing, time\nwith landing.turn(9, 'x', 'other-worker', lambda own: None): time.sleep(600)"
    started = [team.box.start([sys.executable, "-c", ahead], team.box.work / "ahead.log", PYTHONPATH=SKILL.parents[1] / "lib")]
    try:
        waits = lambda who: any(who in line for line in team.script("use-landing.py", "queue").splitlines())
        wait_for(lambda: waits("other-worker"))
        started.append(team.box.start(merge, team.box.work / "merge.log", pane="w1:p2"))
        wait_for(lambda: waits("change 1 "))
        code, refused = team.stop("pause", team.task)
        if code != 2 or f"{NAME}'s merge of change 1 is in the landing queue" not in refused or not team.live():
            return False, refused
        started[1].kill()  # as its worker ends it when told
        started[1].wait()
        code, said = team.stop("pause", team.task)
        if code or waits("change 1 "):
            return False, said
    finally:
        for process in started:
            process.kill()
            process.wait()
    late = team.box.run(merge, claude=["--name", NAME])
    if not late.returncode or "is paused" not in late.stderr:
        return False, late.stdout + late.stderr
    team.owner("go on", NAME)
    landed = team.box.run(merge, claude=["--name", NAME])
    return not landed.returncode and team.box.change(1)["mergedAt"] is not None, landed.stdout + landed.stderr


def wait_for(done):
    until = time.monotonic() + 120
    while not done():
        if time.monotonic() > until:
            raise RuntimeError("the queue never showed the merge")
        time.sleep(0.2)


def rebase(team):
    team.box.git("commit", "-qam", "edit", cwd=team.tree)
    whole = team.box.git("rev-parse", NAME).strip()
    team.clash()
    team.box.run(["git", "rebase", "main"], cwd=team.tree)
    state = team.box.git("status", cwd=team.tree)
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker")
    return not code and team.box.git("status", cwd=team.tree) == state and "An unfinished rebase stands in" in team.read(team.task) and team.box.git("rev-parse", "probe-opus-worker").strip() == whole, said


def merging(team):
    team.box.git("commit", "-qam", "edit", cwd=team.tree)
    team.clash()
    team.box.run(["git", "merge", "main"], cwd=team.tree)
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker")
    return (not code and team.box.git("rev-parse", "MERGE_HEAD", cwd=team.tree) == team.box.git("rev-parse", "main") and "An unfinished merge stands in" in team.read(team.task)
            and team.box.git("rev-parse", "probe-opus-worker") == team.box.git("rev-parse", NAME)), said


def several(team):
    extra = team.extra()
    team.box.git("branch", f"{NAME}-loose", NAME)
    team.script("use-landing.py", "abandon", "1", "probe", pane="w1:p2")
    before = team.read(team.task)
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker")
    if code != 2 or "--from" not in said or team.read(team.task) != before or not team.live():
        return False, said
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker", "--from", NAME)
    text = team.read(team.task)
    return not code and team.holds("probe-opus-worker") and f"`{NAME}-loose` at" in text and str(extra) in text, said


def refused(team):
    """Each call that cannot end well is refused before it writes anything."""
    team.box.git("branch", "probe-taken-worker", team.box.git("commit-tree", "main^{tree}", "-m", "other work").strip())
    closed = team.box.task("Close this one first", pane="w1:p1")
    team.script("use-board.py", "resolve", closed, "--not-planned", "--summary", "Not needed")
    team.script("use-board.py", "depend", team.other, "--depends", team.waiter)  # the target waits on what waits on the stopped task
    before = [team.read(one) for one in (team.task, team.waiter, team.other)]
    for call in (["pause", team.task, "--until", "99"], ["pause", team.task, "--until", closed], ["pause", team.task, "--until", team.waiter], ["pause", team.task, "--until", team.task],
                 ["fold", team.task, "--into", team.other], ["fold", team.task, "--into", closed], ["hand", team.task, "--to", "probe-taken-worker"], ["hand", team.task, "--to", "nobody"]):
        code, said = team.stop(*call)
        if code != 2 or [team.read(one) for one in (team.task, team.waiter, team.other)] != before or not team.live() or "-kept-" in team.box.git("branch"):
            return False, f"{call}: {said}"
    return True, ""


def into_waiter(team):
    code, said = team.stop("fold", team.task, "--into", team.waiter)
    return not code and f"depends: \n" in team.head(team.waiter).replace("depends:\n", "depends: \n") + "\n" and "state: stopped" in team.head(team.task), said + team.head(team.waiter)


def parked_first(team):
    team.owner("stop here", "owner")
    process = team.program()
    try:
        code, said = team.stop("drop", team.task)
        if code != 2 or "time.sleep(600)" not in said:
            return False, said
    finally:
        process.kill()
        process.wait()
    code, said = team.stop("drop", team.task)
    return not code and not team.live(), said


def lands(team, change="1"):
    """Whether a merge of CHANGE by the worker is refused as paused."""
    head = team.box.git("rev-parse", NAME).strip()
    team.script("use-landing.py", "verdict", "--change", change, "--head", head, "--base", team.box.git("rev-parse", "main").strip())
    done = team.box.run([sys.executable, SCRIPTS / "use-landing.py", "merge", change, head], claude=["--name", NAME])
    return not (done.returncode and "is paused" in done.stderr), done.stdout + done.stderr


def ended(team):
    """A pause until a task still holds once that task is completed, for a part and its change too."""
    part = team.box.task("Do a part", "--parent", team.task, pane="w1:p2")
    team.refile(part)
    code, said = team.stop("pause", team.task, "--until", team.other)
    if code or f"#{team.other}" not in team.head(part):
        return False, said + team.head(part)
    team.script("use-board.py", "resolve", team.other, "--summary", "Done")
    through, said = lands(team, "2")
    return not through, said


def owners_park(team):
    """Only the owner's words take away a pause of theirs."""
    team.owner("stop here", "owner")
    before = team.read(team.task)
    for call in (["pause", team.task, "--until", team.other], ["hand", team.task, "--to", "probe-opus-worker"]):
        code, said = team.stop(*call)
        if code != 2 or "only the owner's word" not in said or team.read(team.task) != before or not team.live():
            return False, said
    return True, ""


def taken_tree(team):
    team.script("use-landing.py", "add", "probe-opus-worker", "main")
    before = team.read(team.task)
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker")
    return code == 2 and "lacks this work" in said and team.read(team.task) == before and team.live(), said


def two_forms(team):
    code, said = team.stop("pause", team.task, "--until", team.other)
    if code:
        return False, said
    code, said = team.stop("pause", team.task)
    text = team.read(team.task)
    newest = text.rsplit("REPORTED: work stopped: ", 1)[1]
    return not code and newest.startswith("paused until the owner's word") and f"once #{team.other} is completed and at the owner's word" in newest, said + newest


def other_change(team):
    """A branch whose open change is for another task the worker holds is named and left."""
    team.script("use-board.py", "hold", team.other, "--holders", NAME)
    team.refile(team.other)
    code, said = team.stop("drop", team.task)
    text = team.read(team.task)
    return not code and team.live() and "- Left alone, since its open change" in text and f"for #{team.other}" in text and "edits uncommitted there" in text and "-kept-" not in team.box.git("branch"), said + text


def taken_up(team):
    """A dropped task goes on by the calls its record prints."""
    code, said = team.stop("drop", team.task)
    team.script("use-board.py", "reopen", team.task)
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker")
    return not code and team.holds("probe-opus-worker"), said


def second_rebase(team):
    """A second worktree that a rebase took off its branch is found, its edits kept."""
    extra = team.extra("clash.txt")
    team.commit(extra, "extra")
    team.clash("clash.txt")
    team.box.run(["git", "rebase", "main"], cwd=extra)
    replay_probe.write_text(extra, "lone.txt", "lone\n")
    code, said = team.stop("drop", team.task)
    held = [one for one in team.box.git("branch", "--format=%(refname:short)").split() if "-kept-" in one and "lone.txt" in team.box.git("ls-tree", "--name-only", one)]
    return not code and held and f"`{held[0]}`" in team.read(team.task) and str(extra) in team.read(team.task), said


def picked(team):
    """A commit only an unfinished pick names gets a branch, and a stash is named."""
    team.box.git("stash", cwd=team.tree)
    stash = team.box.git("rev-parse", "stash@{0}").strip()
    lone = team.box.git("commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "lone", cwd=team.tree).strip()
    entry = pathlib.Path(team.box.git("rev-parse", "--absolute-git-dir", cwd=team.tree).strip())
    replay_probe.write_text(entry, "CHERRY_PICK_HEAD", lone + "\n")
    code, said = team.stop("drop", team.task)
    return not code and f"{NAME}-kept-{team.task}-unfinished" in team.box.git("branch", "--contains", lone) and stash in team.read(team.task), said + team.read(team.task)


def answered(team):
    """A hand settles the worker's question, and one that answers no question is refused first."""
    before = team.read(team.task)
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker", "--answers", f"{team.task}#comment-1")
    if code != 2 or team.read(team.task) != before or not team.live():
        return False, said
    asked = team.script("use-board.py", "comment", team.task, "--blocked", "Is a stronger worker better?", pane="w1:p2").split()[-1]
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker", "--answers", asked)
    return not code and "open questions: 0" in team.read(team.task), said


def broken_tree(team):
    """Another session's scratch checkout whose `.git` is gone hinders no stop."""
    team.box.git("worktree", "add", "-q", "--detach", team.box.work / "scratch", "main")
    (team.box.work / "scratch" / ".git").unlink()
    code, said = team.stop("drop", team.task)
    return not code and not team.live(), said


def closed_other(team):
    """A change is not paused because the worker of another task it cites closed."""
    team.script("use-board.py", "hold", team.other, "--holders", "probe-gone-worker")
    team.script("use-board.py", "hold", team.other, "--holders", "")
    team.refile(team.task, team.other)
    return lands(team, "2")


def resumed(team):
    """After a pause, a resume and a commit, a second pause names the first one's snapshot as an earlier state, and the `hand` it prints goes through."""
    team.stop("pause", team.task)
    options, words = team.owner("go on", NAME)
    team.commit(team.tree, "whole")
    code, said = team.stop("pause", team.task)
    record = team.read(team.task).rsplit("REPORTED: work stopped: ", 1)[1]
    if code or "it is an earlier state of the worktree" not in record or f"`stop-work.py hand {team.task} --to <name> --owner-said <file>`" not in record:
        return False, said + record
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker", *words, **options)
    return not code and team.box.git("rev-parse", "probe-opus-worker^{tree}") == team.box.git("rev-parse", f"{NAME}^{{tree}}"), said


def brought_back(team):
    """The calls the record of each pause prints bring the closed session back."""
    for way in ("word", "task"):
        one = Team(team.box.work / way)
        replay_probe.keep_session(one.box, NAME, one.session, one.tree, replay_probe.kick_off(NAME, MANAGER, one.task), ("claude-sonnet-5-6", "medium"))
        one.stop("pause", one.task, *(["--until", one.other] if way == "task" else []))
        time.sleep(1.1)  # the board keeps whole seconds, and the new hold is to be later than the session's last write
        if way == "task":
            one.script("use-board.py", "resolve", one.other, "--summary", "Done")
        one.owner("go on", NAME)
        done = one.script("use-session.py", "restore", NAME, ok=False)
        if done.returncode or not one.live():
            return False, f"{way}: {done.stdout}{done.stderr}"
    return True, ""


def went_on(team):
    """A task paused while its worker goes on with another is handed on from the work the pause kept, with the worktree as it was, once it moved on, and after a drop; after more pauses, with edits or a step back between them, from the kept state `--from` names, each being named when it is missing, and with an open change from its branch."""
    for way in ("still", "moved", "again", "dropped", "committed", "back"):
        one = Team(team.box.work / way)
        one.script("use-board.py", "hold", one.other, "--holders", NAME)
        one.stop("drop" if way == "dropped" else "pause", one.task)
        options, words = one.box.decider("owner", "hand it on", MANAGER)
        if way == "dropped":
            one.script("use-board.py", "reopen", one.task)
        for turn in {"again": ("more",), "committed": ("commit",), "back": ("more", "less")}.get(way, ()):
            if turn == "more":
                one.script("use-landing.py", "abandon", "1", "probe", pane="w1:p2")  # no open change tells which branch is meant
            one.script("use-board.py", "decide", one.task, "--decision", "Go on with this work", "--holders", NAME, *words, pane=None, **options)
            if turn == "less":
                (one.tree / "more.txt").unlink()
            else:
                replay_probe.write_text(one.tree, "more.txt", "more\n")
            if turn == "commit":
                one.commit(one.tree, "more")
            one.stop("pause", one.task)
        if way in ("moved", "dropped"):
            replay_probe.write_text(one.tree, "other.txt", "other\n")
            one.commit(one.tree, "other")
        first, second = f"{NAME}-kept-{one.task}", f"{NAME}-kept-{one.task}-2"
        call = ["hand", one.task, "--to", "probe-opus-worker", *words[words.index("--owner-said"):]]
        code, said = one.stop(*call, pane=None, **options)
        start = {"again": second, "committed": second, "back": f"{first}-3"}.get(way, first)
        if way in ("again", "back"):  # with an open change its branch tells which is meant
            if code != 2 or "`--from`" not in said or f"`{first if start == second else second}`" not in said:
                return False, f"{way}: {said}"
            code, said = one.stop(*call, "--from", start, pane=None, **options)
        if code or one.box.git("rev-parse", "probe-opus-worker") != one.box.git("rev-parse", start) or not one.live():
            return False, f"{way}: {said}"
    return True, ""


def refolded(team):
    """A task paused twice while its worker goes on with another is folded there by a merge of the last state kept alone, also once the worktree moved on or, after a step back, is gone."""
    for way in ("again", "moved", "back"):
        one = Team(team.box.work / way)
        one.script("use-board.py", "hold", one.other, "--holders", NAME)
        one.script("use-landing.py", "abandon", "1", "probe", pane="w1:p2")
        one.stop("pause", one.task)
        options, words = one.box.decider("owner", "go on", MANAGER)
        for turn in ("more", "less") if way == "back" else ("more",):
            one.script("use-board.py", "decide", one.task, "--decision", "Go on with this work", "--holders", NAME, *words, pane=None, **options)
            (replay_probe.write_text(one.tree, "more.txt", "more\n") if turn == "more" else (one.tree / "more.txt").unlink())
            one.stop("pause", one.task)
        if way == "moved":
            replay_probe.write_text(one.tree, "other.txt", "other\n")
            one.commit(one.tree, "other")
        elif way == "back":
            one.box.git("worktree", "remove", "--force", one.tree)
        code, said = one.stop("fold", one.task, "--into", one.other, *words[words.index("--owner-said"):], pane=None, **options)
        merges = set(re.findall(r"`git merge (\S+)`", one.read(one.other)))
        if code or merges != {f"{NAME}-kept-{one.task}" + ("-3" if way == "back" else "-2")}:
            return False, f"{way}: merges {merges}: {said}"
    return True, ""


def resolved(team):
    """A task paused in a conflicted merge, or rebase, whose worker ends it for the other task it holds, is handed on from the work before it, also by the branch kept of a worktree gone since."""
    for way, gone in (("merge", False), ("rebase", False), ("merge", True)):
        one = Team(team.box.work / f"{way}-{gone}")
        git = lambda *args: one.box.git("-c", "core.editor=true", *args, cwd=one.tree)
        if not gone:
            one.script("use-board.py", "hold", one.other, "--holders", NAME)
        for branch, text in ((NAME, "mine"), ("side", "theirs")):
            git("checkout", "-q", *(["-b", branch, "main"] if branch == "side" else [branch]))
            replay_probe.write_text(one.tree, "both.txt", f"{text}\n")
            git("add", "-A")
            git("commit", "-q", "-m", text)
        git("checkout", "-q", NAME)
        before = one.box.git("rev-parse", NAME)
        subprocess.run(["git", way, "side"], cwd=one.tree, capture_output=True)  # it stops at the conflict
        one.stop("pause", one.task)
        kept = one.box.git("show", f"{NAME}-kept-{one.task}:both.txt")
        if gone:
            one.box.git("worktree", "remove", "--force", one.tree)
        else:
            replay_probe.write_text(one.tree, "both.txt", "both\n")
            git("add", "-A")
            git(*(("commit", "-q", "-m", "end it") if way == "merge" else ("rebase", "--continue")))
        if way == "rebase" and not one.box.git("for-each-ref", "--contains", before.strip(), "refs/heads"):
            return False, "no branch holds the work from before the rebase"
        options, words = one.box.decider("owner", "hand it on", MANAGER)
        code, said = one.stop("hand", one.task, "--to", "probe-opus-worker", *(["--from", f"{NAME}-kept-{one.task}"] if gone else []), *words[words.index("--owner-said"):], pane=None, **options)
        if code or "<<<<" not in kept or one.box.git("rev-parse", "probe-opus-worker") != before:
            return False, f"{way}, gone {gone}: {said}"
    return True, ""


def left_alone(team):
    """A hand that would start without work left alone is refused, and starts from the base only when told."""
    team.script("use-board.py", "hold", team.other, "--holders", NAME)
    team.refile(team.other)
    before = team.read(team.task)
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker")
    if code != 2 or "may be of it was left alone" not in said or team.read(team.task) != before:
        return False, said
    code, said = team.stop("hand", team.task, "--to", "probe-opus-worker", "--from", "main")
    return not code and team.box.git("rev-parse", "probe-opus-worker") == team.box.git("rev-parse", "main"), said


def two_trees(team):
    """What was kept of a worktree gone since is no earlier state of another."""
    extra = team.extra()
    team.stop("pause", team.task)
    team.box.git("worktree", "remove", "--force", extra)
    code, said = team.stop("pause", team.task)
    team.stop("drop", team.task)
    text = team.read(team.task).rsplit("REPORTED: work stopped: ", 1)[1]
    return "earlier state" not in text and "that is in no worktree" in text and "--owner-said <file with the owner's words>" in text, said + text


def part_only(team):
    """A root nobody held, dropped with its held part and reopened alone, still finds the work."""
    part = team.box.task("Do a part", "--parent", team.other, holders=NAME, pane="w1:p1")
    team.script("use-board.py", "hold", team.task, "--holders", "")
    team.script("use-landing.py", "abandon", "1", "probe", pane="w1:p2")
    code, said = team.stop("drop", team.other)
    team.script("use-board.py", "reopen", team.other)
    code, said = team.stop("hand", team.other, "--to", "probe-opus-worker")
    return not code and "new.txt" in team.box.git("ls-tree", "--name-only", "probe-opus-worker"), said


def stash_only(team):
    team.box.git("reset", "-q", "--soft", "main", cwd=team.tree)
    team.box.git("add", "-A", cwd=team.tree)
    team.box.git("stash", cwd=team.tree)
    code, said = team.stop("drop", team.task)
    return not code and team.box.git("rev-parse", "stash@{0}").strip() in team.read(team.task), said


def shared(team):
    team.refile(team.task, team.other)
    code, said = team.stop("drop", team.task)
    return not code and team.box.change(2)["state"] == "OPEN" and f"stays open, since it also carries #{team.other}" in team.read(team.task), said


def cut(team, at, *call):
    """CALL killed at the write numbered AT, counted over the board and the change records: its exit code, 9 when killed, and what it said, the last line counting the writes."""
    code = ("import atexit, os, runpy, sys\nsys.path.insert(0, sys.argv[2])\nimport store\nleft, write = int(sys.argv[1]), store.Ref.write\ndone = []\n"
            "def counted(self, *argv, **options):\n    if len(done) == left:\n        os._exit(9)\n    done.append(1)\n    return write(self, *argv, **options)\n"
            "store.Ref.write = counted\natexit.register(lambda: print(len(done)))\nsys.argv = sys.argv[3:]\nrunpy.run_path(sys.argv[0], run_name='__main__')\n")
    done = team.box.run([sys.executable, "-c", code, at, SKILL.parents[1] / "lib", SCRIPTS / "stop-work.py", *call], pane="w1:p1")
    return done.returncode, done.stderr + done.stdout


def outcome(team):
    """What a stop leaves, but for what a second call may add: each task's state, holders and waits, the change, and the branch of the new worker."""
    heads = [re.sub(r"(?m)^(body sha|labels|scope).*\n?", "", team.head(one)) for one in (team.task, team.waiter, team.other)]
    records = [team.read(one).count("REPORTED: work stopped") + team.read(one).count("REPORTED: this takes over") for one in (team.task, team.other)]
    return heads, records, team.box.change(1)["state"], team.live(), team.holds("probe-opus-worker") if "probe-opus-worker" in team.box.git("branch") else None


def half(team):
    """Each way killed before each write of its own process in turn, and called again."""
    calls = {"pause": ["pause", team.task], "until": ["pause", team.task, "--until", team.other], "drop": ["drop", team.task], "fold": ["fold", team.task, "--into", team.other],
             "hand": ["hand", team.task, "--to", "probe-opus-worker"]}

    def whole(way):
        one = Team(team.box.work / way)
        code, said = cut(one, -1, *calls[way])
        if code:
            raise RuntimeError(f"{way}: {said}")
        return outcome(one), int(said.split()[-1])

    def killed(way, at):
        one = Team(team.box.work / f"{way}-{at}")
        if (code := cut(one, at, *calls[way])[0]) != 9:
            return f"{way} was not killed at write {at}: exit {code}"
        code, said = one.stop(*calls[way])
        if found := outcome(one) != ends[way][0] and outcome(one) or code:
            return f"{way} killed at write {at}: {said}\n{found}\nin place of\n{ends[way][0]}"
        return ""

    with concurrent.futures.ThreadPoolExecutor(6) as pool:  # each on a team of its own
        ends = dict(zip(calls, pool.map(whole, calls)))
        cuts = [(way, at) for way in calls for at in range(ends[way][1])]
        found = [said for said in pool.map(lambda one: killed(*one), cuts) if said]
    return len(cuts) >= len(calls) and not found, "\n".join(found)


def closed_before(team):
    team.script("use-session.py", "close", NAME)
    return parked(team)


def other_work(team):
    team.script("use-board.py", "hold", team.other, "--holders", NAME)
    code, said = team.stop("drop", team.task)
    return not code and team.live() and f"since it holds #{team.other} too" in said and "state: stopped" in team.head(team.task), said


def worker(team):
    code, said = team.stop("drop", team.task, pane="w1:p2")
    return code == 2 and "a manager stops work" in said and team.live(), said


CASES = {"pause": parked, "until": until, "drop": drop, "told-owner": told_owner, "by-hand": stopped_by_hand, "fold": fold, "hand": hand, "running": running, "working": working, "waiting": waiting, "queue": queue, "parts": parts, "rebase": rebase, "merging": merging, "several": several, "refused": refused, "into-waiter": into_waiter, "parked-first": parked_first, "shared": shared, "ended": ended, "owners-park": owners_park,
         "taken-tree": taken_tree, "two-forms": two_forms, "other-change": other_change, "taken-up": taken_up, "second-rebase": second_rebase, "picked": picked, "broken-tree": broken_tree, "closed-other": closed_other, "resumed": resumed, "brought-back": brought_back, "went-on": went_on, "refolded": refolded, "resolved": resolved,
         "left-alone": left_alone, "two-trees": two_trees,
         "part-only": part_only, "stash-only": stash_only, "answered": answered,
         "closed-before": closed_before, "half": half, "other-work": other_work, "worker": worker}


if __name__ == "__main__":
    sys.exit(replay_probe.run_together(__doc__, CASES, "work-stops-", Team, "work stops"))
