#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run `run-criteria.py sweep`, `run` and `base` on a temporary repository, and print `ok` or `fail` per case, then `PASS` or `FAIL`.

usage: replay-hunk-revert.py

- `one-needed`, `both-needed`, `hunk-alone`: a sweep names each hunk no check needs, a Markdown one never
- `head`: the summary names the head it swept
- `since`: `--since` sweeps only later hunks
- `paid`, `unclear-revert`: a hunk whose check may not run or lost its slot reads `not swept`, never unneeded
- `fails-at-head`: a check that fails at the head is not swept
- `table-same`: `run` prints the criteria table alone
- `killed`: SIGTERM ends a sweep, its check and its folders
- `base-last-fail`: `base` reads the last line of a check
- `cargo-target`: a sweep's check gets no `CARGO_TARGET_DIR`
- `moved-checkout`: `run` says when its checks run in another checkout
- `mise-trust`: a check can run `mise` in its clone
- `mode-kept`: a file taken back and put back stays executable, so a check can start it by its path"""
import os
import pathlib
import shutil
import signal
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-criteria.py"
BODY = ("A summary of the probe.\n\n## Goal\n\nThe probe has a flow.\n\nPath: caller: a probe; meets: the caller\n\n## Definition of done\n\n"
        "1. [check] **The probe prints PASS when it runs**: `{command}` prints `PASS`; on base `FAIL`{more}.\n")
CHECK = "import pathlib, sys; print('PASS' if all(pathlib.Path(f).read_text().split()[:len(w.split(','))] == w.split(',') for f, w in zip(sys.argv[1::2], sys.argv[2::2])) else 'FAIL')"


def main():
    replay_probe.no_words(__doc__)
    with replay_probe.scratch("hunk-revert-") as folder:
        return replay(folder)


def replay(folder):
    cases = replay_probe.Cases()
    sandbox = replay_probe.Sandbox(folder, commit=False)
    work, git = sandbox.repository, sandbox.git
    (work / "check.py").write_text(CHECK + "\n")
    for name, text in (("a.txt", "old\n"), ("b.txt", "one\nold\n"), ("two.txt", "1\n2\n3\n4\n5\n6\n7\n8\n"), ("notes.md", "Old words.\n")):
        (work / name).write_text(text)
    git("add", ".")
    git("commit", "-q", "-m", "base")
    git("checkout", "-q", "-b", "change")
    for name, text in (("a.txt", "new\n"), ("two.txt", "1\nX\n3\n4\n5\n6\nY\n8\n"), ("notes.md", "New words.\n")):
        (work / name).write_text(text)
    git("commit", "-qam", "change")
    (work / "b.txt").write_text("one\nnew\n")
    git("commit", "-qam", "change b")
    two = "1,X,3,4,5,6,Y,8"

    def sweep(*files, more="", options=()):
        command = "python3 check.py " + " ".join(f"{name} '{text}'" for name, text in files)
        body = replay_probe.write_text(folder, "body.md", BODY.format(command=command.replace("'", '"'), more=more))
        done = sandbox.python(SCRIPT, *(options or ("sweep", "--ref", "main")), body, cwd=work, timeout=600)
        return done.returncode, done.stdout, done.stderr

    code, out, error = sweep(("a.txt", "new"))
    cases.step("one-needed", code == 1 and "b.txt:2: unneeded hunk" in out and "two.txt:2: unneeded hunk" in out and "a.txt:" not in out and "notes.md" not in out, (code, out, error))
    code, out, error = sweep(("a.txt", "new"), ("b.txt", "one,new"), ("two.txt", two))
    cases.step("both-needed", code == 0 and ": 0 unneeded" in out and "unneeded hunk" not in out, (code, out, error))
    code, out, error = sweep(("a.txt", "new"), ("b.txt", "one,new"), ("two.txt", "1,X"))
    cases.step("hunk-alone", code == 1 and "two.txt:7: unneeded hunk" in out and "two.txt:2:" not in out, (code, out, error))
    code, out, error = sweep(("a.txt", "new"), options=("sweep", "--ref", "main", "--since", "HEAD~1"))
    cases.step("head", f" at {git('rev-parse', 'HEAD').strip()[:12]} against " in out, out)
    cases.step("since", code == 1 and "sweep of 1 hunks changed since" in out and "b.txt:2: unneeded hunk" in out and "two.txt" not in out, (code, out, error))
    code, out, error = sweep(("a.txt", "new"), more="; paid: 1")
    cases.step("paid", code == 0 and "b.txt:2: not swept by 1" in out and "unneeded hunk" not in out, (code, out, error))
    code, out, error = sweep(("a.txt", "gone"))
    cases.step("fails-at-head", "1: fails at the head, not swept" in out, (code, out, error))
    code, out, error = sweep(("a.txt", "new"), more="; slot: `grep -q new b.txt`")
    cases.step("unclear-revert", "b.txt:2: not swept by 1" in out and "b.txt:2: unneeded hunk" not in out, (code, out, error))
    code, out, error = sweep(("a.txt", "new"), options=("run",))
    lines = out.splitlines()
    cases.step("table-same", code == 0 and lines[0].startswith("REPORTED: criteria at ") and lines[2] == "| # | criterion | result | output | sha-256 |"
               and lines[4].startswith("| 1 | The probe prints PASS when it runs | pass | PASS | ") and len(lines) == 5, (code, out, error))
    killed(cases, sandbox, folder)
    body = replay_probe.write_text(folder, "base.md", BODY.format(command="echo note; python3 check.py a.txt new", more=""))
    done = sandbox.python(SCRIPT, "base", "--ref", "main", body, cwd=work, timeout=600)
    cases.step("base-last-fail", done.returncode == 0 and "| base ok |" in done.stdout, (done.returncode, done.stdout, done.stderr))
    body = replay_probe.write_text(folder, "cargo.md", BODY.format(command='test -z "${CARGO_TARGET_DIR+set}" && python3 check.py a.txt new', more=""))
    done = sandbox.python(SCRIPT, "sweep", "--ref", "main", body, cwd=work, timeout=600, CARGO_TARGET_DIR=folder / "shared-target")
    cases.step("cargo-target", done.returncode == 1 and "b.txt:2: unneeded hunk" in done.stdout and "fails at the head" not in done.stdout, (done.returncode, done.stdout, done.stderr))
    git("worktree", "add", "-q", folder / "other", "HEAD")
    done = sandbox.python(SCRIPT, "--repository", work, "run", body, cwd=folder / "other", timeout=600)
    cases.step("moved-checkout", f"checks run in {work.resolve()}, which --repository names, not in {(folder / 'other').resolve()}" in done.stderr, (done.returncode, done.stdout, done.stderr))
    git("checkout", "-q", "-b", "script", "main")
    notes = os.cpu_count() or 2  # more than the sweep has clones, so each clone takes a hunk back after it put one back
    for note, said in (("note", "FAIL"), ("NOTE", "PASS")):
        (work / "run.sh").write_text("#!/bin/sh\n" + f"echo {note}\n:\n" * notes + f"echo {said}\n")
        (work / "run.sh").chmod(0o755)
        git("add", "run.sh")
        git("commit", "-qm", "script")
    body = replay_probe.write_text(folder, "script.md", BODY.format(command="./run.sh", more=""))
    done = sandbox.python(SCRIPT, "sweep", "--ref", "script~1", body, cwd=work, timeout=600)
    cases.step("mode-kept", done.stdout.count("unneeded hunk") == notes and f"run.sh:{2 * notes + 2}:" not in done.stdout, (done.returncode, done.stdout, done.stderr))
    if shutil.which("mise"):
        git("checkout", "-q", "-b", "pinned", "main")
        (work / "mise.toml").write_text('[env]\nPROBE = "1"\n')
        git("add", "-A")
        git("commit", "-qm", "pin")
        (work / "b.txt").write_text("one\nnew\n")
        (work / "a.txt").write_text("new\n")
        git("commit", "-qam", "change")
        command = 'mise -C . env >/dev/null && case $MISE_TRUSTED_CONFIG_PATHS in kept:*) python3 check.py a.txt new;; esac'
        body = replay_probe.write_text(folder, "mise.md", BODY.format(command=command, more=""))
        swept = sandbox.python(SCRIPT, "sweep", "--ref", "pinned~1", body, cwd=work, timeout=600, MISE_TRUSTED_CONFIG_PATHS="kept")
        based = sandbox.python(SCRIPT, "base", "--ref", "pinned~1", body, cwd=work, timeout=600, MISE_TRUSTED_CONFIG_PATHS="kept")
        cases.step("mise-trust", swept.returncode == 1 and "b.txt:2: unneeded hunk" in swept.stdout and "fails at the head" not in swept.stdout
                   and based.returncode == 0 and "| base ok |" in based.stdout, (swept.stdout, swept.stderr, based.stdout, based.stderr))
    else:
        print("skip mise-trust: mise is not installed")
    return cases.finish()


def killed(cases, sandbox, folder):
    temporary, marker = folder / "tmp", folder / "sleeper.pid"
    dead = subprocess.Popen([sys.executable, "-c", ""])
    dead.wait()
    (temporary / f"run-criteria-sweep-{dead.pid}-x" / "0").mkdir(parents=True)
    # the head passes at once and each revert sleeps, so the signal meets a run waiting on its thread pool
    command = f"if grep -q new a.txt; then echo PASS; else echo $$ > {marker}; exec sleep 600; fi"
    body = replay_probe.write_text(folder, "killed.md", BODY.format(command=command, more=""))
    process = sandbox.start([sys.executable, SCRIPT, "sweep", "--ref", "main", body], folder / "killed.log", TMPDIR=temporary)
    end = time.monotonic() + 120
    while not (marker.exists() and marker.read_text().strip()) and time.monotonic() < end:
        time.sleep(0.05)
    held = [path.name for path in temporary.iterdir()]
    for name in held:  # the run itself, since the stand-in `claude` above it would not pass the signal on
        os.kill(int(name.split("-")[3]), signal.SIGTERM)
    try:
        code = process.wait(timeout=120)
    except subprocess.TimeoutExpired:
        code = process.kill()
    sleeper = int(marker.read_text()) if marker.exists() else 0
    time.sleep(0.5)
    try:
        os.kill(sleeper, 0) if sleeper else None
        gone = not sleeper
    except ProcessLookupError:
        gone = True
    left = [path.name for path in temporary.iterdir()]
    cases.step("killed", code == 143 and len(held) == 1 and not left and gone, (code, held, left, gone, (folder / "killed.log").read_text()[-300:]))


if __name__ == "__main__":
    sys.exit(main())
