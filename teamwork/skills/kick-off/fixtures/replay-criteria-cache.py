#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run run-criteria.py on a scratch git repository whose one `[check]` logs each run. Print `ok <case>` or `fail <case>: <detail>`
per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `same-files-once`: the call twice on the same files runs the check once, and the second table says one check was replayed;
- `other-worktree-once`: the call from a second worktree of the same files, which has another path, runs the check again, since its output may hold the path;
- `detached-worktrees-run`: two detached worktrees on one commit, with equal files, each run the check, since the output may hold the path;
- `changed-file-runs`: a change to a file runs the check again;
- `fresh-runs`: `--fresh` on the same files runs it again;
- `git-state-runs`: the same files with another index, after a soft reset, run a check that reads `git status` again;
- `other-check-runs`: another check on files where a check passed runs;
- `staged-edit-runs`: a second edit staged after a first, with the same commit and status, runs the check again;
- `status-runs`: the same files, commit and index tree with a different staged state run a check that reads `git diff --cached` again;
- `base-fresh-runs`: `--base --fresh` runs the check again;
- `head-runs`: an amended commit with equal files and status runs a check that reads `git log` again;
- `branch-runs`: another branch on the same commit runs a check that reads the branch again;
- `no-git-runs`: a folder that is no git checkout runs the check on every call and keeps no memory;
- `locked-git-dir-runs`: a git dir the run cannot write still prints the table, exits 0 and keeps no memory;
- `corrupt-pass-runs`: a kept pass that no longer reads as JSON, or reads as JSON of another shape than an exit status and output, runs the check again, with no traceback;
- `failure-runs`: a check that fails runs on every call;
- `base-once`: `--base` twice runs the check once;
- `base-moves-runs`: after a commit on the base ref, `--base` runs the check again;
- `fail-reset`: on a scratch board, a criterion that failed, then passed, then fails with the first output asks nothing, and, after another output and a table that left it `unclear`, the first output again prints `BLOCKED due`, an output only an `unclear` row held does not, nor does a row passing with an output an earlier row failed with, and a table passing one of a criterion's two rows resets nothing, while another criterion that keeps failing is asked each time;
- `long-differs`: two failures that differ only on a line far past the cut of the output cell are not a repeat, and the first one again is, its cell cut to 160 characters, while an output of 160 stays whole;
- `old-pruned`: a kept pass, live transcript and sweep result written 14.5 days ago are removed by the next run, while a pass written today or 13 days ago stays;
- `reworded`: a table after the task's criterion is reworded names it by `added or reworded since the first table: 1`, and one before names none; once a
  table holds the rewording and a criterion is inserted above it, the next names the new one and the reworded one against the first table, never a
  criterion only moved down, and names the first table's row whose text is gone by `dropped since the first table: 1`, a report with no table before
  the first table read as none;
- `undecodable-row`: a check whose output holds a byte that is no UTF-8 prints its row with the byte written as `\\xNN`, under a locale that is not UTF-8 too;
- `outside-file-runs`: a check that reads a file outside the repository by its absolute path runs again once that file changed, and is replayed while it did not.

usage: replay-criteria-cache.py"""
import os
import pathlib
import re
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-criteria.py"
BOARD = SCRIPT.with_name("use-board.py")
BODY = ("## Goal\n\nThe probe has a flow.\n\nPath: caller: a probe; before: nothing prints; after: it prints ok; meets: the caller's need.\n\n"
        "## Definition of done\n\n1. [check] **The probe prints ok when it runs**: `{command}` prints `ok`; on base nothing.\n")


def main(args):
    if args:
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args))
    with replay_probe.scratch("criteria-cache-") as work:
        return replay(work)


def replay(work):
    box, cases = replay_probe.Sandbox(work, commit=False), replay_probe.Cases()
    step, git, repository = cases.step, box.git, box.repository
    log = work / "runs.log"

    (repository / "a.txt").write_text("one\n")
    git("add", ".")
    git("commit", "-q", "-m", "base")

    def call(command, *options, cwd=repository):
        log.write_text("")
        body = work / "body.md"
        body.write_text(BODY.format(command=command))
        done = box.python(SCRIPT, *options, body, cwd=cwd)
        return done.stdout, done.stderr, len(log.read_text().split())

    passing = f"echo run >> {log}; grep -q one a.txt && echo ok"
    call(passing)
    out, error, runs = call(passing)
    step("same-files-once", runs == 0 and "cached: 1 checks replayed" in out and "| pass | ok |" in out, (runs, out, error))
    second = work / "second"
    git("worktree", "add", "-q", str(second), "-b", "second")
    out, error, runs = call(passing, cwd=second)
    step("other-worktree-once", runs == 1, (runs, out, error))
    for name in ("first", "second"):
        git("worktree", "add", "-q", "--detach", str(work / f"{name}-detached"))
    runs = [call(passing, cwd=work / f"{name}-detached")[2] for name in ("first", "second")]
    step("detached-worktrees-run", runs == [1, 1], runs)
    (repository / "a.txt").write_text("one two\n")
    out, error, runs = call(passing)
    step("changed-file-runs", runs == 1 and "cached" not in out, (runs, out, error))
    out, error, runs = call(passing, "--fresh")
    step("fresh-runs", runs == 1, (runs, out, error))
    clean = f"echo run >> {log}; test -z \"$(git status --porcelain)\" && echo ok"
    git("commit", "-qam", "second")
    call(clean)
    git("reset", "-q", "--soft", "HEAD~1")
    out, error, runs = call(clean)
    step("git-state-runs", runs == 1 and "| fail |" in out, (runs, out, error))
    unstaged = f"echo run >> {log}; test -z \"$(git diff --cached --name-only)\" && echo ok"
    git("reset", "-q")
    (repository / "a.txt").write_text("changed\n")
    call(unstaged)
    git("add", "a.txt")
    out, error, runs = call(unstaged)
    step("status-runs", runs == 1 and "| fail |" in out, (runs, out, error))
    git("reset", "-q")
    failing = f"echo run >> {log}; grep -q absent a.txt && echo ok"
    call(passing)
    out, error, runs = call(failing)
    step("other-check-runs", runs == 1 and "| fail |" in out, (runs, out, error))
    shown = f"echo run >> {log}; test -s a.txt && echo ok"
    for text in ("alpha\n", "beta\n"):
        (repository / "a.txt").write_text(text)
        git("add", "a.txt")
        out, error, runs = call(shown)
    step("staged-edit-runs", runs == 1 and "cached" not in out, (runs, out, error))
    call(failing)
    out, error, runs = call(failing)
    step("failure-runs", runs == 1 and "| fail |" in out, (runs, out, error))
    quoted = BODY.replace("on base nothing.", "on base `ok`.")
    body = work / "body.md"
    body.write_text(quoted.format(command=f"echo run >> {log}; echo ok"))
    log.write_text("")
    again = [box.python(SCRIPT, "--base", "--ref", "main", body).stdout for _ in range(2)]
    step("base-once", len(log.read_text().split()) == 1 and "cached: 1 checks replayed" in again[1] and "cached" not in again[0], (log.read_text(), again))
    log.write_text("")
    box.python(SCRIPT, "--base", "--ref", "main", "--fresh", body)
    step("base-fresh-runs", len(log.read_text().split()) == 1, log.read_text())
    git("commit", "-qam", "moved")
    log.write_text("")
    moved = box.python(SCRIPT, "--base", "--ref", "main", body).stdout
    step("base-moves-runs", len(log.read_text().split()) == 1 and "cached" not in moved, (log.read_text(), moved))
    git("commit", "-q", "--allow-empty", "-m", "first")
    subject = f"echo run >> {log}; git log -1 --format=%s | grep -q first && echo ok"
    call(subject)
    git("commit", "-q", "--amend", "--allow-empty", "-m", "other")
    out, error, runs = call(subject)
    step("head-runs", runs == 1 and "| fail |" in out, (runs, out, error))
    named = f"echo run >> {log}; git symbolic-ref --short HEAD | grep -q main && echo ok"
    call(named)
    git("checkout", "-q", "-b", "side")
    out, error, runs = call(named)
    step("branch-runs", runs == 1 and "| fail |" in out, (runs, out, error))
    outside = work / "outside.txt"
    outside.write_text("one\n")
    reader = f"echo run >> {log}; grep -q one {outside} && echo ok"
    call(reader)
    same = call(reader)[2]
    outside.write_text("one two\n")
    out, error, runs = call(reader)
    step("outside-file-runs", same == 0 and runs == 1 and "cached" not in out, (same, runs, out, error))
    plain = work / "plain"
    plain.mkdir()
    (plain / "a.txt").write_text("one\n")
    runs = [call(passing, cwd=plain)[2] for _ in range(2)]
    kept = git("rev-parse", "--path-format=absolute", "--git-common-dir").strip()
    olds = [pathlib.Path(kept, folder, "old-entry") for folder in ("teamwork-passes", "teamwork-live", "teamwork-clone-sweeps")]
    new, recent = pathlib.Path(kept, "teamwork-passes", "new-entry"), pathlib.Path(kept, "teamwork-passes", "recent-entry")
    for old in olds:
        old.parent.mkdir(exist_ok=True)
        old.write_text("[0, \"ok\"]")
        os.utime(old, (time.time() - 14.5 * 86400,) * 2)
    new.write_text("[0, \"ok\"]")
    recent.write_text("[0, \"ok\"]")
    os.utime(recent, (time.time() - 13 * 86400,) * 2)
    call(passing)
    step("old-pruned", not any(old.exists() for old in olds) and new.exists() and recent.exists(), ([old.exists() for old in olds], new.exists(), recent.exists()))
    step("no-git-runs", runs == [1, 1] and not list(plain.rglob("teamwork-passes")), runs)
    locked = work / "locked"
    locked.mkdir()
    (locked / "a.txt").write_text("one\n")
    git("init", "-q", "-b", "main", cwd=locked)
    git("add", ".", cwd=locked)
    git("commit", "-q", "-m", "base", cwd=locked)
    subprocess.run(["chmod", "-R", "a-w", str(locked / ".git")], check=True)
    body = work / "body.md"
    body.write_text(BODY.format(command="grep -q one a.txt && echo ok"))
    done = box.python(SCRIPT, body, cwd=locked)
    subprocess.run(["chmod", "-R", "u+w", str(locked / ".git")], check=True)
    step("locked-git-dir-runs", done.returncode == 0 and "| pass | ok |" in done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, done.stderr))
    held = (repository / "a.txt").read_text()
    (repository / "a.txt").write_text("one\n")
    seen = []
    # the others are JSON of another shape than the [exit status, output] pair a pass keeps
    for broken in ("{", "[0, 5]", '[null, "ok"]', '[true, "ok"]'):
        call(passing)
        for kept in (repository / ".git" / "teamwork-passes").iterdir():
            kept.write_text(broken)
        seen.append(call(passing))
    (repository / "a.txt").write_text(held)
    step("corrupt-pass-runs", all(runs == 1 and "| pass | ok |" in out and "Traceback" not in error for out, error, runs in seen), seen)
    replay_probe.write_text(repository, "probe.sh", "grep -q good a.txt && echo PASS || cat a.txt\n")
    # the task's other criterion always fails
    replay_probe.write_text(repository, "other.sh", "echo FAIL\n")
    scenario = BODY.replace("1. [check]", "1. [check] **The other probe keeps failing**: `sh other.sh` prints `PASS`; on base `FAIL`.\n2. [check]") \
        .replace("`{command}` prints `ok`; on base nothing.", "`sh probe.sh` prints `PASS`; on base `FAIL`.")
    author = ["--name", "probe-worker"]  # a board write is signed by a session's name
    filed = box.python(BOARD, "file", "--title", "Probe a failure count", "--body", replay_probe.write_text(work, "task.md", scenario), claude=author)
    task = filed.stdout.strip().rsplit("/", 1)[-1]
    asked, posted, table = [], filed, ""

    def post(name, text):
        return box.python(BOARD, "comment", task, "--reported", "--text", replay_probe.write_text(work, name, text.removeprefix("REPORTED: ")), claude=author)

    # the task criterion's output, per run
    runs = ("FAIL", "good", "FAIL", "OTHER", "FAIL", "NEW")
    for number, text in enumerate(runs if task else ()):
        (repository / "a.txt").write_text(f"{text}\n")
        if number == 4:  # a table that passes only one of a criterion's two rows, then one that decides nothing, keep the count
            twin = next(line for line in table.splitlines() if "| fail | OTHER |" in line).replace("| fail | OTHER |", "| pass | PASS |")
            post("mixed.md", f"{table}\n{twin}\n")
            post("undecided.md", table.replace("| fail | OTHER |", "| unclear | NEW |").replace("| fail |", "| unclear |"))
        table = box.python(SCRIPT, task).stdout
        asked.append((table.count("BLOCKED due: The probe prints ok when it runs "), "BLOCKED due: The other probe keeps failing " in table))
        posted = post(f"table-{number}.md", table)
    if task:  # a row that passes with the output an earlier row failed with asks nothing
        (repository / "a.txt").write_text("good\n")
        post("failed-as-pass.md", table.replace("| fail | NEW |", "| fail | PASS |"))
        passed = box.python(SCRIPT, task).stdout
        asked.append((passed.count("BLOCKED due: The probe prints ok when it runs "), "BLOCKED due: The other probe keeps failing " in passed))
    step("fail-reset", asked == [(0, False), (0, True), (0, True), (0, True), (1, True), (0, True), (0, True)], (task, asked, posted.stderr, table))
    replay_probe.write_text(repository, "long.sh", f"printf '%s\\n' {'x' * 1200}; cat a.txt\n")
    body = BODY.replace("`{command}` prints `ok`; on base nothing.", "`sh long.sh` prints `PASS`; on base `FAIL`.")
    filed = box.python(BOARD, "file", "--title", "Probe a long failure", "--body", replay_probe.write_text(work, "long.md", body), claude=author)
    task = filed.stdout.strip().rsplit("/", 1)[-1]
    if task:
        post("plan.md", "plan: one probe, then a long failure\nA report that holds no table, before the first table.")
    asked = []
    for number, text in enumerate(("\ud558\ub098", "\ub450\uc6b8", "\ud558\ub098") if task else ()):
        (repository / "a.txt").write_text(f"{text}\n")
        table = box.python(SCRIPT, task).stdout
        asked.append("BLOCKED due" in table)
        posted = post(f"long-{number}.md", table)
    cells = [line.split("|")[4].strip() for line in table.splitlines() if line.startswith("| 1 |")]
    exact = box.python(SCRIPT, replay_probe.write_text(work, "exact.md", BODY.format(command=f"printf {'y' * 160}")), cwd=repository).stdout
    step("long-differs", asked == [False, False, True] and [len(cell) for cell in cells] == [160] and f"| {'y' * 160} |" in exact,
         (task, asked, cells, filed.stderr, posted.stderr, table, exact))
    if task:
        sha = re.search(r"body sha: (\w+)", box.python(BOARD, "read", task).stdout).group(1)
        reworded = body.replace("sh long.sh", "sh long.sh --reworded")
        edited = box.python(BOARD, "edit", task, "--body", replay_probe.write_text(work, "reworded.md", reworded), "--reason", "rewords the check", "--base", sha, claude=author)
        after = box.python(SCRIPT, task).stdout
        post("reworded-table.md", after)
        sha = re.search(r"body sha: (\w+)", box.python(BOARD, "read", task).stdout).group(1)
        inserted = reworded.replace("1. [check] **The probe prints ok", "1. [check] **The probe prints PASS first**: `sh long.sh --first` prints `PASS`; on base `FAIL`.\n2. [check] **The probe prints ok")
        two = box.python(BOARD, "edit", task, "--body", replay_probe.write_text(work, "inserted.md", inserted), "--reason", "adds a check above", "--base", sha, claude=author)
        moved = box.python(SCRIPT, task).stdout
        named = sorted(line for line in moved.splitlines() if "since the first table" in line)
    step("reworded", task and "since the first table" not in table and "added or reworded since the first table: 1" in after
         and named == ["added or reworded since the first table: 1", "added or reworded since the first table: 2", "dropped since the first table: 1"],
         (task, edited.stderr, after, two.stderr, moved) if task else filed.stderr)
    replay_probe.write_text(repository, "bytes.sh", "printf 'a\\377b\\n'\n")
    done = box.python(SCRIPT, replay_probe.write_text(work, "bytes.md", BODY.format(command="sh bytes.sh")), cwd=repository, LC_ALL="en_US.ISO8859-1", PYTHONIOENCODING="utf-8")
    step("undecodable-row", "| fail | a\\xffb |" in done.stdout and "Traceback" not in done.stderr, (done.returncode, done.stdout, done.stderr))
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
