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
- `swapped`: a file, a folder and a link that took the place of one another stop no sweep: a file or a link is taken back and put back as it was, and one whose place another has is named `not swept`
- `cargo-target`: a sweep's check gets no `CARGO_TARGET_DIR`
- `moved-checkout`: `run` says when its checks run in another checkout
- `mise-trust`: a check can run `mise` in its clone
- `mode-kept`: a file taken back and put back stays executable, so a check can start it by its path
- `build-kept`: the next sweep, of another head, finds what the last one built in `target/` and an unchanged file with its old time, which git takes for unchanged, and nothing else a check left
- `not-stale`: a file the new head changed is newer than the last build, so a build by file times makes it again
- `shared`: a clone of the repository sweeps in the same clones
- `beside`: a sweep started while another holds the clones makes its own and leaves them alone
- `cleared`: a clone that lost a file of its build, one of `.git` and a source file is made anew
- `cut-short`: so is one whose sweep a SIGKILL ended before it listed the build
- `stopped`: so is one whose sweep a SIGTERM ended in the middle of a build, at the head or of a revert
- `timed-out`: so is one in which a check was killed at its time limit
- `sealed`: what a check left read-only goes, and the build stays
- `renamed`: a file renamed only in the case of its letters stands under its new name
- `submodule`: a submodule a check filled is empty for the next sweep
- `tracked`: a repository that tracks a file in `target/` gets that alone there
- `queued`: a sweep that waited for another's turn builds on it, though the other still removes its temporary folder"""
import fcntl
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
    (folder / "clones").mkdir()
    sandbox.environment["TMPDIR"] = str(folder / "clones")  # so the clones a sweep keeps go with the rest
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
    swapped(cases, sandbox, folder)
    kept_clones(cases, sandbox, folder)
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


def kept_clones(cases, sandbox, folder):
    """Each check builds as a compiler does, only what is newer than its last build, and tells what it found before."""
    work, git, log = folder / "built", sandbox.git, folder / "seen"
    git("clone", "-q", sandbox.repository, work, cwd=folder)
    git("checkout", "-q", "-B", "main", "origin/main", cwd=work)
    (work / "build.py").write_text(f"""import os, pathlib, shutil, subprocess, sys
target, junk = pathlib.Path("target"), pathlib.Path("junk")
with open({str(log)!r}, "a") as handle:
    print(os.getcwd(), ",".join(sorted(path.name for path in target.glob("*"))), junk.exists() or pathlib.Path("../0.built").exists(), os.stat("b.txt").st_mtime_ns, subprocess.run(["git", "diff-index", "--quiet", "HEAD"]).returncode, file=handle)
if not (target / "out").exists() or os.stat("a.txt").st_mtime_ns > (target / "out").stat().st_mtime_ns:
    (target / "deep").mkdir(parents=True, exist_ok=True)
    (target / "deep/header").touch()
    shutil.copy("a.txt", target / "out")
junk.mkdir(exist_ok=True)
print("PASS" if sys.argv[1] in (target / "out").read_text() and (target / "deep/header").exists() else "FAIL")
""")
    (work / "outside").symlink_to("/etc/hosts")  # whose time only root can set
    git("add", ".", cwd=work)
    git("commit", "-qm", "build", cwd=work)

    def sweep(text, where=work, commit=True, **more):
        """The answer of a sweep of a commit that writes TEXT in a.txt, and each line its checks told: the folder, what stood in `target`, whether a leftover or the list a sweep writes at its end stood, the time of b.txt, what `git diff-index` exited with."""
        if commit:
            (work / "a.txt").write_text(text + "\n")
            git("commit", "-qam", text, cwd=work)
        log.write_text("")
        body = replay_probe.write_text(folder, "built.md", BODY.format(command=f"python3 build.py {text}", more=""))
        done = sandbox.python(SCRIPT, "sweep", "--ref", "HEAD~1", body, cwd=where, timeout=600, **{"PYTHON_CPU_COUNT": "2", **more})
        return done, [line.split(" ") for line in log.read_text().splitlines()]
    first, was = sweep("first")
    os.utime(pathlib.Path(was[0][0], "b.txt"), ns=(10**18, 10**18))
    second, now = sweep("second")
    cases.step("build-kept", first.returncode == second.returncode == 0 and was[0][1:3] == ["", "False"] and now[0][:3] == [was[0][0], "deep,out", "False"] and now[0][3:] == [str(10**18), "0"], (first, was, second, now))
    cases.step("not-stale", ": 0 unneeded" in second.stdout and "fails at the head" not in second.stdout, second)
    git("clone", "-q", work, folder / "judge", cwd=folder)
    third, there = sweep("second", folder / "judge", commit=False)
    cases.step("shared", third.returncode == 0 and there[0][:2] == [was[0][0], "deep,out"], (third, there))
    home = pathlib.Path(was[0][0]).parent
    with (home / "lock").open() as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        beside, own = sweep("second", commit=False)
    cases.step("beside", beside.returncode == 0 and own and all(pathlib.Path(one[0]).parent != home for one in own) and own[0][1] == "", (beside, own))
    (home / "0" / "target" / "deep" / "header").unlink()
    (home / "0" / ".git" / "HEAD").unlink()
    (home / "0" / "b.txt").unlink()
    again, whole = sweep("second", commit=False)
    cases.step("cleared", again.returncode == 0 and whole[0][:2] == [was[0][0], ""], (again, whole))
    (home / "0.built").unlink()
    after, own = sweep("second", commit=False)
    cases.step("cut-short", after.returncode == 0 and own[0][:2] == [was[0][0], ""], (after, own))
    sealed = home / "0" / "sealed"
    (sealed / "inner").mkdir(parents=True)
    sealed.chmod(0o500)
    mended, anew = sweep("second", commit=False)
    cases.step("sealed", mended.returncode == 0 and anew[0][:2] == [was[0][0], "deep,out"] and not sealed.exists() and [path.name for path in home.parent.glob("run-criteria-*")] == [home.name], (mended, anew))
    for text in ("second", "changed"):  # in a commit before the swept one, so no revert gives a.txt a new time
        (work / "a.txt").write_text(text + "\n")
        (work / "b.txt").write_text(text + "\n")
        git("add", "a.txt", cwd=work)
        git("commit", "--allow-empty", "-qm", text, cwd=work)
        git("commit", "-qam", "beside", cwd=work)
        unswept, _ = sweep(text, commit=False)
    cases.step("not-stale", "b.txt:1: unneeded hunk" in unswept.stdout, unswept)

    slow, script = folder / "slow", work / "build.py"
    script.write_text(script.read_text().replace('    shutil.copy("a.txt", target / "out")\n', f"""    (target / "out").write_text("")
    try:
        while pathlib.Path({str(slow)!r}).read_text() in pathlib.Path("a.txt").read_text():
            pass
    except FileNotFoundError:
        pass
    shutil.copy("a.txt", target / "out")
"""))
    git("commit", "-qam", "slow", cwd=work)
    (work / "a.txt").write_text("third\n")
    git("commit", "-qam", "third", cwd=work)
    body = replay_probe.write_text(folder, "built.md", BODY.format(command="python3 build.py third", more=""))
    for part, text in (("the check at the head", "third"), ("a revert", "changed")):
        slow.write_text(text)
        log.write_text("")
        process = sandbox.start([sys.executable, SCRIPT, "sweep", "--ref", "HEAD~1", body], folder / "stopped.log", cwd=work, PYTHON_CPU_COUNT="2")
        replay_probe.until(lambda: log.read_text() and (source := home / "0/a.txt").exists() and text in source.read_text() and (home / "0/target/out").exists() and not (home / "0/target/out").read_text())
        # in this replay's own folder by name, else a sweep that takes the TMPDIR back would be the one stopped
        os.kill(int(next((folder / "clones").glob("run-criteria-sweep-*")).name.split("-")[3]), signal.SIGTERM)
        process.wait(60)
        slow.unlink()
        again, seen = sweep("third", commit=False)
        cases.step("stopped", again.returncode == 0 and seen[0][:2] == [was[0][0], ""], (part, again, seen, (folder / "stopped.log").read_text()[-300:]))

    slow.write_text("third")
    short = f"import runpy, sys; sys.path.insert(0, {str(SCRIPT.parents[3] / 'lib')!r}); import policy; policy.CHECK_SECONDS = 1; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name='__main__')"
    spent = sandbox.run([sys.executable, "-c", short, SCRIPT, "sweep", "--ref", "HEAD~1", body], cwd=work, timeout=600, PYTHON_CPU_COUNT="2")
    slow.unlink()
    again, seen = sweep("third", commit=False)
    cases.step("timed-out", "fails at the head" in spent.stdout and again.returncode == 0 and seen[0][:2] == [was[0][0], ""], (spent, again, seen))

    (folder / "slow-end").mkdir()
    replay_probe.write_text(folder, "slow-end/sitecustomize.py", """import functools, shutil, time
remove = shutil.rmtree
shutil.rmtree = functools.wraps(remove)(lambda *argv, **options: (time.sleep(3), remove(*argv, **options))[1])
""")
    slow.touch()
    log.write_text("")
    both = [sandbox.start([sys.executable, SCRIPT, "sweep", "--ref", "HEAD~1", body], folder / "queued-0.log", cwd=work, PYTHON_CPU_COUNT="2", PYTHONPATH=folder / "slow-end")]
    replay_probe.until(log.read_text)
    both.append(sandbox.start([sys.executable, SCRIPT, "sweep", "--ref", "HEAD~1", body], folder / "queued-1.log", cwd=work, PYTHON_CPU_COUNT="2"))
    replay_probe.until(lambda: "turn at sweep-" in (folder / "queued-1.log").read_text())
    slow.unlink()
    codes = [each.wait(120) for each in both]
    where = {line.split(" ")[0] for line in log.read_text().splitlines()}
    cases.step("queued", codes == [0, 0] and where == {was[0][0]}, (codes, where))

    git("-c", "protocol.file.allow=always", "submodule", "add", "-q", sandbox.repository, "part", cwd=work)
    (work / "util.txt").write_text("a\n")
    (work / "target").mkdir()
    (work / "target/kept").touch()
    git("add", ".", cwd=work)
    git("commit", "-qm", "part", cwd=work)
    fill = "test -z \"$(ls part)\" && ls | grep -qx {name} && touch part/filled && mkdir -p target && grep -q {text} a.txt && echo PASS || echo FAIL"
    answers = []
    for name, text in (("util.txt", "fourth"), ("Util.txt", "fifth")):
        if name != "util.txt":
            git("mv", "util.txt", name, cwd=work)
            git("commit", "-qm", "rename", cwd=work)
        (work / "a.txt").write_text(text + "\n")
        git("commit", "-qam", text, cwd=work)
        part = replay_probe.write_text(folder, "part.md", BODY.format(command=fill.format(name=name, text=text), more=""))
        answers.append(sandbox.python(SCRIPT, "sweep", "--ref", "HEAD~1", part, cwd=work, timeout=600, PYTHON_CPU_COUNT="2"))
    cases.step("submodule", answers[0].returncode == 0 and "fails at the head" not in answers[1].stdout, answers)
    cases.step("tracked", [path.name for path in (home / "0/target").iterdir()] == ["kept"], answers)
    cases.step("renamed", answers[1].returncode == 0, answers)


def swapped(cases, sandbox, folder):
    work, git = sandbox.repository, sandbox.git

    def lay(name, text):
        (work / name).parent.mkdir(exist_ok=True)
        (work / name).write_text(text)
    git("checkout", "-q", "-b", "swapped", "main")
    for name in ("file", "folder/inner", "linked/inner"):
        lay(name, "old\n")
    for name in ("tool", "to-link"):
        lay(name, "#!/bin/sh\necho old\n")
    (work / "tool").chmod(0o755)
    for name, target in (("link", "a.txt"), ("unlinked", "a.txt"), ("gone", "a.txt"), ("to-file", "a.txt")):
        (work / name).symlink_to(target)
    git("add", "-A")
    git("update-index", "--add", "--cacheinfo", f"160000,{git('rev-parse', 'HEAD').strip()},part")  # a submodule
    git("commit", "-qm", "before")
    (work / "tool").rename(work / "real")
    for name in ("file", "link", "unlinked", "gone", "to-file", "to-link"):
        (work / name).unlink()
    for name in ("folder", "linked"):
        shutil.rmtree(work / name)
    for name, text in (("file/inner", "new\n"), ("folder", "new\n"), ("unlinked", "new\n"), ("elsewhere/inner", "new\n"), ("to-file", "new\n"), ("newer", "new\n"), ("a.txt", "new\n")):
        lay(name, text)
    for name, target in (("link", "b.txt"), ("added", "b.txt"), ("linked", "elsewhere"), ("tool", "real"), ("to-link", "newer")):
        (work / name).symlink_to(target)
    git("add", "-A")
    git("commit", "-qm", "swap")
    # `link`, `to-file` and `to-link` are needed whole, though one hunk of the last two taken back alone would pass, and `./tool` runs before and after; a folder's listing in `folder`, a target written as the bytes of `gone`, or a link put back as a file would fail the check for another file
    command = "! grep -q inner folder 2>/dev/null && test $(readlink link) = b.txt && test ! -e gone -o -L gone && test ! -e added -o -L added && ./tool && grep -q new to-link && grep -q new to-file && test ! -L to-file && python3 check.py a.txt new"
    body = replay_probe.write_text(folder, "swapped.md", BODY.format(command=command, more=""))
    done = sandbox.python(SCRIPT, "sweep", "--ref", "swapped~1", body, cwd=work, timeout=600)
    told = [line.split(": ", 1) for line in done.stdout.splitlines()[1:]]
    left = {line[0] for line in told if line[1:] == ["not swept: a folder, a submodule or another file has its place"]}
    unneeded = {line[0].split(":")[0] for line in told if line[1:] == ["unneeded hunk"]}
    cases.step("swapped", done.returncode == 1 and left == {"file:1", "folder/inner:1", "linked/inner:1", "part:1"} and unneeded == {"added", "elsewhere/inner", "file/inner", "folder", "gone", "linked", "tool", "unlinked"} and len(told) == 14, (done.returncode, done.stdout, done.stderr))


def killed(cases, sandbox, folder):
    temporary, marker = folder / "tmp", folder / "sleeper.pid"
    dead = subprocess.Popen([sys.executable, "-c", ""])
    dead.wait()
    (temporary / f"run-criteria-sweep-{dead.pid}-x" / "0").mkdir(parents=True)
    # the head passes at once and each revert sleeps, so the signal meets a run waiting on its thread pool
    command = f"if grep -q new a.txt; then echo PASS; else echo $$ > {marker}; exec sleep 600; fi"
    body = replay_probe.write_text(folder, "killed.md", BODY.format(command=command, more=""))
    process = sandbox.start([sys.executable, SCRIPT, "sweep", "--ref", "main", body], folder / "killed.log", TMPDIR=temporary)
    replay_probe.until(lambda: marker.exists() and marker.read_text().strip())
    held = [path.name for path in temporary.glob("run-criteria-sweep-*")]
    for name in held:  # the run itself, since the stand-in `claude` above it would not pass the signal on
        os.kill(int(name.split("-")[3]), signal.SIGTERM)
    try:
        code = replay_probe.ended(process)
    except subprocess.TimeoutExpired:
        code = process.kill()
    sleeper = int(marker.read_text()) if marker.exists() else 0
    time.sleep(0.5)
    try:
        os.kill(sleeper, 0) if sleeper else None
        gone = not sleeper
    except ProcessLookupError:
        gone = True
    left = [path.name for path in temporary.glob("run-criteria-sweep-*")]
    cases.step("killed", code == 143 and len(held) == 1 and not left and gone, (code, held, left, gone, (folder / "killed.log").read_text()[-300:]))


if __name__ == "__main__":
    sys.exit(main())
