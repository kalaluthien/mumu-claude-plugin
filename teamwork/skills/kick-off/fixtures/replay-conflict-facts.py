#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Ask use-landing.py and the heartbeat which open branches collide, in a scratch repository with three workers' worktrees, and print `ok <case>` or
`fail <case>: <what it saw>` per case, then `PASS` or `FAIL`; exit 1 on any fail.

usage: replay-conflict-facts.py [--case <name>]   (no argument: every one in turn)
- signal: a worker's heartbeat says `rebase #1` for a change that conflicts with its base, where both sides also changed another file alike, the shape
  `git merge-tree --quiet` calls clean, as it did for the real heads 6f2e9126b and 8cb604c24; and says nothing for a change that merges cleanly
- overlaps: `use-landing.py overlaps` in a worker's worktree names each other open branch that changes a file this one changes, with those files, a file
  not committed or not added yet included, and says which conflicts with this branch and in what file, a renamed one too, alike
  from a subfolder; it names no branch that shares no file, and none that landed (known limit: one is named
  again when the base and this branch both edit its landed line later),
  while a commit after its landing names that commit's files alone, also once it took the base in, and a
  later edit of a file this branch renamed still conflicts
- base: `overlaps` names the files in which this branch conflicts with its base, and once rebased no longer does; `--ref` names another base, for `strategy` too; it
  names them again once a landed branch edits its file anew with no rebase, as the merge would, and says no more of a file not committed in the base's checkout;
  a manifest whose version line alone conflicts, which the merge settles, is not among them
- before-work: `overlaps <file>` and `strategy <file>`, in a worktree with no change yet, name the open branch that changes that file, and `strategy` still prints its playbook; a branch
  whose worktree is gone but whose change is open is named too, for a file given by its absolute path, and one that adds
  a file to a folder this branch moved conflicts with it though they share no file"""
import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

LANDING = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "use-landing.py"
BASE = {"part/.head/v.txt": "1\n", "part/tail/x.txt": "1\n", "shared.txt": "1\n", "other.txt": "1\n", "long.txt": "".join(f"line {n}\n" for n in range(20))}
WORKERS = ("one-worker", "two-worker", "far-worker")


class Team:
    def __init__(self, work):
        self.work = work
        self.sandbox = replay_probe.Sandbox(work, [replay_probe.agent("x-manager", 1, "working"),
                                                   *(replay_probe.agent(name, pane, "working") for pane, name in enumerate(WORKERS, 2))])
        self.commit(self.sandbox.repository, BASE, "base files")

    def commit(self, tree, files, message):
        for name, text in files.items():
            (tree / name).parent.mkdir(parents=True, exist_ok=True)
            replay_probe.write_text(tree, name, text)
        self.sandbox.git("add", "-A", cwd=tree)
        self.sandbox.git("commit", "-q", "-m", message, cwd=tree)

    def use(self, *argv, cwd=None, check=True):
        done = self.sandbox.python(LANDING, *argv, cwd=cwd)
        if check and done.returncode:
            raise RuntimeError(f"use-landing.py {' '.join(map(str, argv))}: exit {done.returncode}: {done.stdout}{done.stderr}")
        return done.stdout

    def tree(self, name, files=None):
        """NAME's worktree, its branch changing FILES when given."""
        tree = pathlib.Path(self.use("add", name, "main").strip())
        if files:
            self.commit(tree, files, f"work of {name}")
        return tree

    def change(self, name, tree):
        body = replay_probe.write_text(self.work, "body.md", "Probe change. Closes #1.\n")
        return self.use("change", name, f"Probe {name}", body, cwd=tree).strip()

    def land(self, name, number, tree):
        self.change(name, tree)
        head, base = (self.sandbox.git("rev-parse", ref).strip() for ref in (name, "main"))
        self.use("verdict", "--change", number, "--head", head, "--base", base, cwd=tree)
        self.use("merge", number, head, cwd=tree)

    def heartbeat(self, pane):
        done = self.sandbox.python(replay_probe.MONITOR, "--polls", "1", pane=f"w1:p{pane}", timeout=60, TEAMWORK_MONITOR_POLL="0")
        return f"exit {done.returncode}: {done.stdout}{done.stderr}"


def naming(output, name):
    return [line for line in output.splitlines() if name in line]


def signal(team, cases):
    clash = team.tree("one-worker", {"part/.head/v.txt": "one\n", "part/tail/x.txt": "alike\n"})
    clean = team.tree("two-worker", {"other.txt": "two\n"})
    team.change("one-worker", clash)
    team.change("two-worker", clean)
    team.commit(team.sandbox.repository, {"part/.head/v.txt": "main\n", "part/tail/x.txt": "alike\n"}, "main moves")
    said, quiet = team.heartbeat(2), team.heartbeat(3)
    cases.step("signal", said.startswith("exit 0") and "rebase #1" in said and quiet.startswith("exit 0") and "rebase #" not in quiet, f"{said} | {quiet}")


def overlaps(team, cases):
    one = team.tree("one-worker", {"part/.head/v.txt": "one\n", "part/tail/x.txt": "alike\n", "shared.txt": "one\n", "late.txt": "one\n"})
    (one / "long.txt").unlink()
    team.commit(one, {"moved.txt": BASE["long.txt"].replace("line 9\n", "one\n")}, "move long.txt")
    two = team.tree("two-worker", {"part/.head/v.txt": "two\n", "part/tail/x.txt": "alike\n", "long.txt": BASE["long.txt"].replace("line 9\n", "two\n")})
    far = team.tree("far-worker", {"far.txt": "far\n"})

    def seen(name, *argv, tree=one):
        return (naming(team.use("overlaps", *argv, cwd=tree), name) or [""])[0]

    said = team.use("overlaps", cwd=one)
    line, below = seen("two-worker"), seen("two-worker", tree=one / "part")
    _, _, clash = line.partition("conflicts")
    wrong = [name for name, right in {
        "files": "part/.head/v.txt" in line and "part/tail/x.txt" in line and "shared.txt" not in line,
        "conflicts": "part/.head/v.txt" in clash and "part/tail/x.txt" not in clash and "moved.txt" in clash,
        "subfolder": below == line, "own": not naming(said, "one-worker:"), "apart": not naming(said, "far-worker")}.items() if not right]
    replay_probe.write_text(far, "shared.txt", "not committed\n")
    replay_probe.write_text(far, "late.txt", "not added\n")
    early = seen("far-worker")
    team.land("two-worker", "1", two)
    after = seen("two-worker")
    team.commit(two, {"shared.txt": "two again\n"}, "more work of two-worker")
    again, mine = seen("two-worker"), seen("one-worker", tree=two)
    team.land("two-worker", "2", two)
    team.commit(two, {"third.txt": "two\n"}, "third work of two-worker")
    third = seen("two-worker", "third.txt")
    team.commit(team.sandbox.repository, {"other.txt": "main\n"}, "main moves")
    team.sandbox.git("merge", "-q", "--no-edit", "main", cwd=two)
    taken = seen("two-worker", "third.txt", "other.txt")
    team.commit(two, {"long.txt": BASE["long.txt"].replace("line 9\n", "two again\n")}, "edit long.txt again")
    renamed, back = (seen(name, tree=tree) for name, tree in (("one-worker", two), ("two-worker", one)))
    team.sandbox.git("reset", "-q", "--hard", "main~3", cwd=two)
    team.commit(two, {"other.txt": "anew\n"}, "the branch starts anew")
    anew = seen("two-worker", "other.txt")
    shutil.rmtree(far)
    gone = seen("far-worker", "far.txt")
    wrong += [name for name, right in {
        "early": "shared.txt" in early and "late.txt" in early, "landed": not after, "again": "shared.txt" in again and "part/" not in again,
        "own landing": "shared.txt" in mine and "part/" not in mine, "third": "third.txt" in third and "shared.txt" not in third,
        "base taken in": "third.txt" in taken and "other.txt" not in taken, "folder gone": not gone,
        "rename after landing": "moved.txt" in renamed.partition("conflicts")[2] and "moved.txt" in back.partition("conflicts")[2],
        "started anew": "other.txt" in anew and "part/" not in anew}.items() if not right]
    cases.step("overlaps", not wrong, f"{wrong}: {said} | {below} | {early} | {after} | {again} | {mine} | {third} | {taken} | {gone} | {renamed} | {back} | {anew}")


def base(team, cases):
    one = team.tree("one-worker", {"shared.txt": "one\n"})
    before = team.use("overlaps", cwd=one)
    team.sandbox.git("branch", "trunk")
    team.commit(team.sandbox.repository, {"shared.txt": "main\n"}, "main moves")
    moved, below, other = team.use("overlaps", cwd=one), team.use("overlaps", cwd=one / "part"), team.use("overlaps", "--ref", "trunk", cwd=one)
    team.sandbox.git("rebase", "-q", "-X", "theirs", "main", cwd=one)
    rebased = team.use("overlaps", cwd=one)
    planned = team.use("strategy", "--ref", "trunk", cwd=one)
    team.land("one-worker", "1", one)
    team.commit(one, {"shared.txt": "one again\n"}, "edit it again with no rebase")
    replay_probe.write_text(team.sandbox.repository, "shared.txt", "not committed\n")
    again = naming(team.use("overlaps", cwd=one), "main:")
    [line] = naming(moved, "main") or [""]
    manifest, version = "plugin/.claude-plugin/plugin.json", '{"version": "0.1.%s"}\n'
    team.commit(team.sandbox.repository, {".github/plan-release.py": "", manifest: version % 0}, "a plugin")
    team.sandbox.git("reset", "-q", "--hard", "main", cwd=one)
    team.commit(one, {"shared.txt": "one more\n", manifest: version % 5}, "a line and a version")
    team.commit(team.sandbox.repository, {"shared.txt": "main more\n", manifest: version % 1}, "main moves both")
    settled = naming(team.use("overlaps", cwd=one), "main:")
    wrong = [name for name, right in {
        "moved": "conflict" in line and " shared.txt" in line, "subfolder": below == moved, "clean": "conflict" not in before + rebased,
        "ref": not naming(other, "main: this branch") and naming(planned, "main: also"),
        "again": len(again) == 1 and "conflict" in again[0] and " shared.txt" in again[0],
        "version": len(settled) == 1 and " shared.txt" in settled[0] and "plugin.json" not in settled[0]}.items() if not right]
    cases.step("base", not wrong, f"{wrong}: {before} | {moved} | {below} | {other} | {rebased} | {planned} | {again} | {settled}")


def before_work(team, cases):
    one = team.tree("one-worker")
    two = team.tree("two-worker", {"shared.txt": "two\n"})
    asked, planned, free = (team.use(*argv, cwd=one) for argv in (("overlaps", "shared.txt"), ("strategy", "shared.txt"), ("overlaps", "other.txt")))
    team.sandbox.git("mv", "part/tail", "part/end", cwd=one)
    team.sandbox.git("commit", "-q", "-m", "move a folder", cwd=one)
    team.commit(two, {"part/tail/new.txt": "two\n"}, "a file in the old folder")
    folder = naming(team.use("overlaps", cwd=one), "two-worker")
    team.change("two-worker", two)
    team.sandbox.git("worktree", "remove", str(two))
    kept = team.use("overlaps", one / "shared.txt", cwd=one)
    cases.step("before-work", len(folder) == 1 and "conflict" in folder[0] and len(naming(kept, "two-worker")) == 1 and all(len(naming(said, "two-worker")) == 1 and "shared.txt" in said for said in (asked, planned)) and "Strategy: " in planned
               and not naming(free, "two-worker"), f"{asked} | {planned} | {free} | {kept} | {folder}")


CASES = {"signal": signal, "overlaps": overlaps, "base": base, "before-work": before_work}


def main(args):
    if not args:
        return replay_probe.run_every(__file__, "--case", CASES)
    if len(args) != 2 or args[0] != "--case" or args[1] not in CASES:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args) if args[0] != "--case" else "--case: wants a name of " + ", ".join(CASES) if len(args) <= 2 else replay_probe.misfit(args[2:]))
    cases = replay_probe.Cases()
    with replay_probe.scratch("conflict-facts-") as work:
        try:
            CASES[args[1]](Team(work), cases)
        except RuntimeError as e:
            cases.step(args[1], False, str(e)[-400:])
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
