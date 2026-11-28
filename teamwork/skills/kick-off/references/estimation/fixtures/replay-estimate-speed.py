#!/usr/bin/env python3
"""Count a task's hours from its change's first commit, and time the estimate on this repository's history, and print `ok <case>` or `fail <case>: <what it saw>`
per case, then `PASS estimate speed` or `FAIL estimate speed`; exit 1 on any failure:
- `change-start`: on a scratch board, `list-task-durations.py` lists from its change's first commit, HOURS before the close, with the source `change`, a task
  that two merged changes cite as `(task 1)` and `(#1)` in their titles, from the earlier change's author time, and one it cites by the first url in its body, and from its creation, with the source `created`, a task only an open
  change cites and one whose change's commits git no longer holds;
- `speed`: `estimate-task-time.py` on a copy of this repository's board, changes and history prints a total within LIMIT seconds; `skip speed` when this
  is no git checkout or it has no board.

usage: replay-estimate-speed.py"""
import datetime
import json
import pathlib
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
PLUGIN = HERE.parents[4]
sys.path.insert(0, str(PLUGIN / "lib"))
import replay_probe  # noqa: E402

SCRIPTS = HERE.parent / "scripts"
KICK_OFF = PLUGIN / "skills" / "kick-off"
BOARD = KICK_OFF / "scripts" / "use-board.py"
LANDING = KICK_OFF / "references" / "adapters" / "landing-git" / "scripts" / "use-landing.py"
REF = "refs/teamwork-blackboard"
HOURS = 3
LIMIT = 20


def script(box, path, *argv, cwd=None):
    done = box.python(path, *argv, cwd=cwd)
    if done.returncode:
        raise RuntimeError(f"{path.name} {' '.join(map(str, argv))}: {done.stdout}{done.stderr}")
    return done.stdout


def land(box, branch, title, body, first, merge=True):
    """A change on BRANCH titled TITLE with BODY, first authored at FIRST and committed now, as a rebase leaves it, merged when MERGE."""
    tree = box.work / branch
    box.git("worktree", "add", "-q", "-b", branch, str(tree), "main")
    box.clock(first)
    box.environment.pop("GIT_COMMITTER_DATE")
    replay_probe.write_text(tree, f"{branch}.txt", "work\n")
    box.git("add", "-A", cwd=tree)
    box.git("commit", "-q", "-m", "work", cwd=tree)
    box.clock(None)
    replay_probe.write_text(tree, f"{branch}.txt", "more work\n")
    box.git("commit", "-q", "-am", "more work", cwd=tree)
    number = script(box, LANDING, "change", branch, title, replay_probe.write_text(box.work, f"{branch}.md", body), cwd=tree).strip().rsplit("/", 1)[-1].removesuffix(".json")
    if merge:
        script(box, LANDING, "merge", number, box.git("rev-parse", branch).strip(), cwd=tree)
    return number


def change_start(box, cases):
    body = replay_probe.write_text(box.work, "body.md", replay_probe.BODY)
    urls = [script(box, BOARD, "file", "--title", f"Probe the change start {n}", "--body", body).strip() for n in range(1, 5)]
    first = (datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0) - datetime.timedelta(hours=HOURS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    land(box, "by-title", "Probe change (task 1)", "Probe it.\n", first)
    later = (datetime.datetime.strptime(first, "%Y-%m-%dT%H:%M:%SZ") + datetime.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    land(box, "again", "Probe a later change to the same task (#1)", "Probe it.\n", later)
    land(box, "by-url", "Probe change by its url", f"Probe it. Task: {urls[1]}\nIt follows {urls[2]}.\n", first)
    land(box, "unmerged", "Probe an open change (#3)", "Probe it.\n", first, merge=False)
    lost = land(box, "lost", "Probe a change whose commits are gone (#4)", "Probe it.\n", first)
    record = box.repository / ".teamwork" / "changes" / f"{lost}.json"
    record.write_text(json.dumps({**json.loads(record.read_text()), "headRefOid": "0" * 40}))
    for n in range(1, 5):
        script(box, BOARD, "resolve", str(n), "--summary", "Done.")
    rows = {row[0]: row for row in (line.split("\t") for line in script(box, SCRIPTS / "list-task-durations.py").splitlines())}
    sources = {n: rows.get(n, [None] * 7)[6] for n in "1234"}
    cited = all(rows.get(n, [None] * 7)[3] == first and HOURS <= float(rows[n][5]) < HOURS + 0.2 for n in "12")
    cases.step("change-start", cited and sources == {"1": "change", "2": "change", "3": "created", "4": "created"},
               f"printed {list(rows.values())}, wanted tasks 1 (cited as `(task 1)` and in a later `(#1)` title, the earlier first commit's author time kept) and 2 (by the first url in the body) from {first}, about {HOURS} h, source change, "
               f"and 3 (its change open, its url second in another body) and 4 (its commits gone) from their creation")


def copy(box):
    """A scratch clone of this repository with its board and change records; None outside a git checkout or with no board."""
    found = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=PLUGIN, capture_output=True, text=True)
    common = pathlib.Path(found.stdout.strip()) if found.returncode == 0 else None
    if common is None or subprocess.run(["git", "--git-dir", str(common), "rev-parse", "-q", "--verify", REF], capture_output=True).returncode:
        return None
    clone = box.work / "copy"
    box.git("clone", "-q", "--no-checkout", str(common), str(clone), cwd=box.work)
    box.git("fetch", "-q", "--no-tags", str(common), f"+{REF}:{REF}", cwd=clone)
    if (common.parent / ".teamwork" / "changes").is_dir():
        shutil.copytree(common.parent / ".teamwork" / "changes", clone / ".teamwork" / "changes")
    return clone


def speed(box, cases):
    clone = copy(box)
    if clone is None:
        print("skip speed: no git checkout or no board")
        return
    task = next(path.split("/")[-2] for path in box.git("ls-tree", "-r", "--name-only", REF, cwd=clone).splitlines() if path.endswith("/task.json"))
    began = time.monotonic()
    done = box.python(SCRIPTS / "estimate-task-time.py", task, cwd=clone, timeout=LIMIT * 6)
    took = time.monotonic() - began
    total = any(line.startswith("total\t") for line in done.stdout.splitlines())
    cases.step("speed", done.returncode == 0 and total and took <= LIMIT, f"exit {done.returncode} in {took:.1f} s, printed {done.stdout[-300:]!r}{done.stderr[-300:]}")


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    cases = replay_probe.Cases("estimate speed")
    with replay_probe.scratch("estimate-speed-") as work:
        box = replay_probe.Sandbox(work)
        try:
            change_start(box, cases)
        except RuntimeError as e:
            cases.step("change-start", False, str(e))
        speed(box, cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
