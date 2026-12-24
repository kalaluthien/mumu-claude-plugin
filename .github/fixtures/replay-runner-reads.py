#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run `.github/check-repository.py` on a throwaway git root whose Python fixture runners each read the root one way and log each run, change
one file at a time, and print `ok <case>` or `FAIL <case>: <detail>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-runner-reads.py

Runners: `reader` opens a file it asks about before and after, `lister` lists a folder it asks about before and after, `stat` asks
whether a path exists, `child` starts a Python child that opens a file, `access` opens a file and asks whether it runs, `asker` only asks whether a file runs, `moder` reads a file outside its plugin and makes it run on its first run, `sizer` asks a
file's size, `kinds` asks whether each entry of a folder is a file, `maker` makes and removes a folder of the root, `writer` opens a
file only to write, `script` runs an executable Python script of the root from its folder, which opens a file, `opener` opens a folder by `os.open`,
`compiled` imports a module whose `.pyc` is compiled and one that lists a folder, `dirfd` opens a file and makes a folder, each named in bytes relative to a `dir_fd`, and
removes a temporary folder, `editor` reads a file outside its plugin and changes it on its first run, `gone` opens a file by its full
path from a folder since removed, `closed` opens a file after closing every descriptor above 2, `mute` makes the trace's log read-only
and finds a read refused, `replaced` replaces itself by `os.execvp` with a Python found second on `PATH` that opens a file, `launcher` starts a Python child by `os.posix_spawn` that opens a file, `quiet` sets
and drops a variable, signals itself and its group, forks and walks a folder, `changer` copies a file with its times, truncates and chowns the copy and
enters a folder of the root that is missing. The untraced ones keep the plugin
rule: `untraced` starts a Python child with no trace in its environment, `linker` reads a file through a link of the root, `outlink` one through a link outside it, `duped` opens
a file relative to a `dir_fd` it duplicated, `reused` one relative to a descriptor number closed and given to another folder,
`pythonpath` starts a Python child whose `PYTHONPATH` it replaced, `isolated` one with `-W ignore -I`, `popped` one after it removed
`PYTHONPATH` from its own environment, `unset` one after `os.unsetenv`, `spawned` one by `multiprocessing` after it removed
`PYTHONPATH`, `optioned` runs a Python script of the root whose first line passes `-I`, `shelled` runs `/bin/sh` under a Python name,
`readlinked` reads a link of the root by `os.readlink`, `adrift` stats `.` in a folder since removed, `shadowed` starts a Python child
with another `sitecustomize` first on `PYTHONPATH`, `swapped` replaces itself with a Python given `-I`, `early` starts a Python child
that loads `subprocess` before the trace and runs `true`, `eraser` removes the trace's log and exits; and each runner that starts another program: `shell` runs `sh` on a file of the
root, `executable` a shell script of the root, `pathed` one found by a folder of the root it put on `PATH`, `git` `git status` inside
the root, `box` `git init` outside it, `folder` `test -d` on a folder of the root, `wrapped` `sh` by `nice`, `named` `awk` outside the
root on a file it named in its environment, `programmed` `awk -f` on a program of the root, `standin` a shell script it wrote outside the
root, `forked` `sh` by `multiprocessing` with its environment kept, `spawner` `sh` by `os.posix_spawn`, `system` `true` by
`os.system`, and `relay` `sh`, which reads a file of the root and then replaces itself with Python.
Cases:
- `first`: the first check runs every runner;
- `replayed`: a second check on the same files runs only `editor` and `moder`, since the file each read changed, in bytes or in mode, while it ran;
- `elsewhere`, `github`, `root`: changes to a file of the plugin no traced runner read, under `.github/` and at the root, checked at once,
  run the untraced runners alone;
- `read`, `listed`, `statted`, `child-read`, `script-read`, `opened`, `compiled-read`, `dirfd-read`, `import-listed`, `mode`, `asked`, `sized`, `kinded`, `made`, `unwritten`: a change to the file `reader` read, a new file in the
  folder `lister` listed, the path `stat` asked for coming into being, a change to the file `child` or `script` read and a new
  file in the folder `opener` opened, a change to the source of the module `compiled` imported or to the file `dirfd` opened, a new file in the folder the module `compiled` imported listed,
  the file `access` or `asker` asked about no longer running, the file `sizer` asked about growing, an entry `kinds` asked about becoming a folder, a file in the folder `maker` made and the file
  `writer` opened going away each run that runner beside the untraced ones;
- `gone-read`, `closed-read`, `replaced-read`, `launched-read`, `walked`, `entered`, `linked`: a change to the file `gone`, `closed`, `replaced` or the child of `launcher` read, a
  new file in the folder `quiet` walked, the folder `changer` entered coming into being and an entry of the folder `lister` listed
  becoming a link to a file of the same bytes each run that runner beside the untraced ones;
  the changes to a file's bytes or a folder's entries are checked by one check, and the changes of mode, size, kind, link or folder by a second;
- `compiled-later`: the module `compiled` imported from its source being compiled afterwards replays `compiled`, since bytecode is no read of its own;
- `kept`: the file `reader` read put back as it was, beside a change elsewhere in the plugin, runs the untraced ones alone, since the record of
  that earlier read is kept beside the newer one;
- `failed`: a failing runner runs again on the same files, and the others are replayed;
- `fresh`: `--fresh` runs every runner;
- `interpreter`: a check by an interpreter of another real path runs every traced runner, and the untraced ones as their marker allows;
- `other-check`: a copy of the check whose source differs runs every traced runner, since it reads no record this one wrote;
- `own-site`: a `sitecustomize` first on `PYTHONPATH` still loads in a runner `--fresh <runner>` names, which alone runs;
- `relinked`: the path `stat` asked for becoming a link to a file of the same size runs `stat` beside the untraced ones.
Exits 0 on `PASS`, 1 on `FAIL`, 2 with this text for any argument. Standard library only, Python 3.14."""

import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
HEAD = "import os, pathlib, subprocess, sys, tempfile\nopen(os.environ['RUNNERS_LOG'], 'a').write('{name}\\n')\n"
RUNNERS = {
    "reader": "pathlib.Path('alpha/data/read.txt').exists()\nopen('alpha/data/read.txt').read()\npathlib.Path('alpha/data/read.txt').exists()\nsys.exit(1 if pathlib.Path('alpha/fail-reader').exists() else 0)\n",
    "lister": "pathlib.Path('alpha/listed').exists()\nos.listdir('alpha/listed')\npathlib.Path('alpha/listed').exists()\n",
    "stat": "pathlib.Path('alpha/flag').exists()\n",
    "child": "subprocess.run([sys.executable, '-c', 'open(\"alpha/data/child.txt\").read()'], check=True)\n",
    "access": "open('alpha/data/mode.sh').read()\nos.access('alpha/data/mode.sh', os.X_OK)\n",
    "asker": "os.access('alpha/data/ask.sh', os.X_OK)\n",
    "moder": "open('beta/moded.txt').read()\nif not os.access('beta/moded.txt', os.X_OK):\n    os.chmod('beta/moded.txt', 0o755)\n",
    "sizer": "os.path.getsize('alpha/data/size.txt')\n",
    "kinds": "[entry.is_file() for entry in os.scandir('alpha/kinds')]\n",
    "programmed": "subprocess.run(['awk', '-f', os.path.abspath('alpha/data/prog.awk')], cwd=tempfile.mkdtemp(), check=True, stdin=subprocess.DEVNULL)\n",
    "readlinked": "os.readlink('alpha/data/link.txt')\n",
    "maker": "os.mkdir('alpha/made')\nos.rmdir('alpha/made')\n",
    "writer": "try:\n    os.close(os.open('alpha/written.txt', os.O_WRONLY))\nexcept OSError:\n    pass\n",
    "standin": "tool = pathlib.Path(tempfile.mkdtemp(), 'tool')\ntool.write_text('#!/bin/sh\\ncat ' + os.path.abspath('alpha/data/read.txt') + ' >/dev/null\\n')\ntool.chmod(0o755)\n"
               "subprocess.run(['./tool'], cwd=tool.parent, check=True)\n",
    "spawned": "import multiprocessing.util\nos.environ.pop('PYTHONPATH')\nos.waitpid(multiprocessing.util.spawnv_passfds(os.fsencode(sys.executable), [os.fsencode(sys.executable), b'-c', b'pass'], []), 0)\n",
    "script": "subprocess.run(['./tool.py'], cwd='alpha/data', check=True)\n",
    "box": "subprocess.run(['git', 'init', '-q'], cwd=tempfile.mkdtemp(), check=True)\n",
    "forked": "import multiprocessing.util\nos.waitpid(multiprocessing.util.spawnv_passfds(b'/bin/sh', [b'sh', b'-c', b'true'], []), 0)\n",
    "reused": "other = os.open('beta', os.O_RDONLY)\nfolder = os.open('alpha/data', os.O_RDONLY)\nos.close(folder)\nassert os.dup(other) == folder\n"
              "os.close(os.open('edited.txt', os.O_RDONLY, dir_fd=folder))\n",
    "opener": "os.close(os.open('alpha/opened', os.O_RDONLY))\n",
    "named": "os.environ['NAMED'] = os.path.abspath('alpha/data/named.txt')\nsubprocess.run(['awk', 'BEGIN { while ((getline line < ENVIRON[\"NAMED\"]) > 0) n++ }'], cwd=tempfile.mkdtemp(), check=True)\n",
    "compiled": "sys.path.insert(0, 'alpha/lib')\nimport listing\ntry:\n    import compiled\nexcept NameError:\n    pass\n",
    "dirfd": "folder = os.open('alpha/data', os.O_RDONLY)\nos.close(os.open(b'dirfd.txt', os.O_RDONLY, dir_fd=folder))\nwith tempfile.TemporaryDirectory() as scratch:\n    os.makedirs(os.path.join(scratch, 'sub', 'deeper'))\n"
             "    inner = os.open(scratch, os.O_RDONLY)\n    os.mkdir(b'named', dir_fd=inner)\n    os.close(inner)\n",
    "duped": "folder = os.dup(os.open('alpha', os.O_RDONLY))\nos.close(os.open('data/read.txt', os.O_RDONLY, dir_fd=folder))\n",
    "pathed": "subprocess.run(['run.sh'], cwd=tempfile.mkdtemp(), env={**os.environ, 'PATH': os.path.abspath('alpha/data') + os.pathsep + os.environ['PATH']}, check=True)\n",
    "linker": "open('alpha/data/link.txt').read()\n",
    "editor": "edited = pathlib.Path('beta/edited.txt')\nif edited.read_text() == 'one\\n':\n    edited.write_text('two\\n')\n",
    "untraced": "subprocess.run([sys.executable, '-c', 'pass'], check=True, env={'PATH': os.environ['PATH']})\n",
    "isolated": "subprocess.run([sys.executable, '-W', 'ignore', '-I', '-c', 'pass'], check=True)\n",
    "shell": "subprocess.run(['sh', 'alpha/data/run.sh'], check=True)\n",
    "git": "subprocess.run(['git', 'status', '--short'], check=True, stdout=subprocess.DEVNULL)\n",
    "folder": "subprocess.run(['test', '-d', 'alpha/listed'], check=True)\n",
    "executable": "subprocess.run(['alpha/data/run.sh'], check=True)\n",
    "pythonpath": "subprocess.run([sys.executable, '-c', 'import mod'], env={**os.environ, 'PYTHONPATH': 'alpha/lib'}, check=True)\n",
    "popped": "os.environ.pop('PYTHONPATH')\nsubprocess.run([sys.executable, '-c', 'pass'], check=True)\n",
    "optioned": "subprocess.run(['alpha/data/isolated.py'], check=True)\n",
    "unset": "os.unsetenv('PYTHONPATH')\nsubprocess.run([sys.executable, '-c', 'pass'], check=True)\n",
    "wrapped": "subprocess.run(['nice', 'sh', os.path.abspath('alpha/data/run.sh')], cwd=tempfile.mkdtemp(), check=True)\n",
    "shelled": "subprocess.run(['python3', os.path.abspath('alpha/data/run.sh')], executable='/bin/sh', cwd=tempfile.mkdtemp(), check=True)\n",
    "gone": "target = os.path.abspath('alpha/data/gone.txt')\nscratch = tempfile.mkdtemp()\nos.chdir(scratch)\nos.rmdir(scratch)\nopen(target).read()\n",
    "adrift": "scratch = tempfile.mkdtemp()\nos.chdir(scratch)\nos.rmdir(scratch)\ntry:\n    os.stat('.')\nexcept OSError:\n    pass\n",
    "closed": "os.closerange(3, 256)\nopen('alpha/data/closed.txt').read()\n",
    "mute": "log = os.open(os.environ['CHECK_REPOSITORY_TRACE'].split(os.pathsep)[-1], os.O_RDONLY)\nos.fchmod(log, 0o400)\ntry:\n    open('alpha/data/read.txt').read()\n    sys.exit('read with no note')\n"
            "except PermissionError:\n    os.fchmod(log, 0o600)\n",
    "shadowed": "site = tempfile.mkdtemp()\npathlib.Path(site, 'sitecustomize.py').write_text('')\n"
                "subprocess.run([sys.executable, '-c', 'pass'], env={**os.environ, 'PYTHONPATH': site + os.pathsep + os.environ['PYTHONPATH']}, check=True)\n",
    "replaced": "links = tempfile.mkdtemp()\nos.symlink(sys.executable, os.path.join(links, 'python3'))\nos.environ['PATH'] = tempfile.mkdtemp() + os.pathsep + links\n"
                "os.execvp('python3', ['python3', '-c', 'open(\"alpha/data/replaced.txt\").read()'])\n",
    "swapped": "os.execv(sys.executable, [sys.executable, '-I', '-c', 'pass'])\n",
    "spawner": "os.waitpid(os.posix_spawn('/bin/sh', ['sh', '-c', 'true'], os.environ), 0)\n",
    "launcher": "os.waitpid(os.posix_spawn(sys.executable, [sys.executable, '-c', 'open(\"alpha/data/launched.txt\").read()'], os.environ), 0)\n",
    "outlink": "link = os.path.join(tempfile.mkdtemp(), 'link')\nos.symlink(os.path.abspath('alpha/data/read.txt'), link)\nopen(link).read()\n",
    "eraser": "os.remove(os.environ['CHECK_REPOSITORY_TRACE'].split(os.pathsep)[-1])\nos._exit(0)\n",
    "early": "subprocess.run([sys.executable, '-c', 'import subprocess; subprocess.run([\"true\"], check=True)'], env={**os.environ, 'PYTHONWARNINGS': 'ignore::subprocess.SubprocessError'}, check=True)\n",
    "system": "os.system('true')\n",
    "quiet": "os.environ['QUIET'] = '1'\nos.environ.pop('QUIET')\nos.kill(os.getpid(), 0)\nos.killpg(os.getpgid(0), 0)\nlist(os.walk('alpha/walked'))\nchild = os.fork()\nif not child:\n    os._exit(0)\nos.waitpid(child, 0)\n",
    "relay": "subprocess.run(['sh', '-c', 'cat alpha/data/read.txt >/dev/null; exec \"$0\" -c pass', sys.executable], check=True)\n",
    "changer": "import shutil\ncopy = shutil.copy2(__file__, tempfile.mkdtemp())\nos.truncate(copy, 0)\nos.chown(copy, -1, -1)\ntry:\n    os.chdir('alpha/absent')\nexcept OSError:\n    pass\n",
}
UNTRACED = ["adrift", "box", "duped", "early", "eraser", "executable", "folder", "forked", "git", "isolated", "linker", "named", "optioned", "outlink", "pathed", "popped", "programmed", "pythonpath",
            "readlinked", "relay", "reused", "shadowed", "shell", "shelled", "spawned", "spawner", "standin", "swapped", "system", "unset", "untraced", "wrapped"]


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    passed = True

    def step(name, held, detail):
        nonlocal passed
        print(f"ok {name}" if held else f"FAIL {name}: {' '.join(str(detail).split())[:900]}")
        passed = passed and held

    with tempfile.TemporaryDirectory() as scratch:
        work, log = pathlib.Path(scratch, "root"), pathlib.Path(scratch, "runs.log")
        environment = {**os.environ, "RUNNERS_LOG": str(log), "HOME": scratch, "TMPDIR": scratch}  # each probe leaves a temporary folder of its own
        environment.pop("PYTHONPATH", None)
        for name, body in RUNNERS.items():
            path = work / "alpha" / "fixtures" / f"replay-{name}.py"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(HEAD.format(name=name) + body)
        for name in ("read", "other", "child", "named", "dirfd", "size", "gone", "closed", "replaced", "launched"):
            (work / "alpha" / "data").mkdir(parents=True, exist_ok=True)
            (work / "alpha" / "data" / f"{name}.txt").write_text("one\n")
        (work / "alpha" / "data" / "run.sh").write_text("#!/bin/sh\ntrue\n")
        (work / "alpha" / "data" / "tool.py").write_text("#!/usr/bin/env python3\nopen('tool.txt').read()\n")
        (work / "alpha" / "data" / "tool.txt").write_text("one\n")
        (work / "alpha" / "data" / "prog.awk").write_text("BEGIN { exit 0 }\n")
        (work / "alpha" / "data" / "mode.sh").write_text("#!/bin/sh\n")
        (work / "alpha" / "data" / "ask.sh").write_text("#!/bin/sh\n")
        (work / "alpha" / "written.txt").write_text("one\n")
        (work / "alpha" / "kinds").mkdir()
        (work / "alpha" / "kinds" / "entry").write_text("one\n")
        (work / "alpha" / "data" / "isolated.py").write_text(f"#!{sys.executable} -I\nopen('alpha/data/tool.txt').read()\n")
        for name in ("run.sh", "tool.py", "isolated.py", "mode.sh", "ask.sh"):
            (work / "alpha" / "data" / name).chmod(0o755)
        (work / "alpha" / "listed").mkdir()
        (work / "alpha" / "walked").mkdir()
        (work / "alpha" / "walked" / "old.txt").write_text("one\n")
        (work / "alpha" / "opened").mkdir()
        (work / "alpha" / "data" / "link.txt").symlink_to("other.txt")
        (work / "beta").mkdir()
        (work / "beta" / "edited.txt").write_text("one\n")
        (work / "beta" / "moded.txt").write_text("one\n")
        (work / "alpha" / "lib").mkdir()
        (work / "alpha" / "lib" / "mod.py").write_text("")
        (work / "alpha" / "lib" / "compiled.py").write_text("")
        (work / "alpha" / "lib" / "listing.py").write_text("import os\nNAMES = os.listdir('alpha/imported')\n")
        (work / "alpha" / "imported").mkdir()
        # compiled from the root and under the runners' HOME, since `sys.pycache_prefix`, which Apple's Python sets from HOME, keeps bytecode by the folder's real path
        subprocess.run([sys.executable, "-m", "py_compile", "alpha/lib/compiled.py"], cwd=work, env=environment, check=True)
        (work / "alpha" / "listed" / "old.txt").write_text("one\n")
        (work / ".github").mkdir()
        (work / ".github" / "notes.txt").write_text("one\n")
        (work / "notes.txt").write_text("one\n")
        subprocess.run(["git", "init", "-q", work], check=True)

        def check(*options, extra=None):
            subprocess.run(["git", "-C", work, "add", "-A"], check=True)
            log.write_text("")
            done = subprocess.run([sys.executable, str(CHECK), *options, str(work)], capture_output=True, text=True, env={**environment, **(extra or {})})
            return sorted(log.read_text().split()), done.stdout.strip().splitlines()[-1:]

        def change(path, text="two\n"):
            (work / path).write_text(text)

        def settle(batch):
            """One check after a batch of changes, each owned by one runner: the untraced ones and exactly those runners run."""
            got = check()
            for name, runner in batch:
                step(name, runner in got[0] and got[0] == sorted(set(UNTRACED) | {runner for _, runner in batch}), got)
            batch.clear()

        batch = []
        got = check()
        step("first", got[0] == sorted(RUNNERS), got)
        got = check()
        step("replayed", got[0] == ["editor", "moder"], got)
        for path in ("alpha/data/other.txt", ".github/notes.txt", "notes.txt"):
            change(path)
        got = check()
        for name in ("elsewhere", "github", "root"):
            step(name, got[0] == UNTRACED, got)
        for name, runner, path in (("read", "reader", "alpha/data/read.txt"), ("listed", "lister", "alpha/listed/new.txt"), ("statted", "stat", "alpha/flag"),
                                   ("child-read", "child", "alpha/data/child.txt"),
                                   ("script-read", "script", "alpha/data/tool.txt"), ("opened", "opener", "alpha/opened/new.txt"), ("compiled-read", "compiled", "alpha/lib/compiled.py"), ("dirfd-read", "dirfd", "alpha/data/dirfd.txt"), ("import-listed", "compiled", "alpha/imported/new.txt"),
                                   ("gone-read", "gone", "alpha/data/gone.txt"), ("closed-read", "closed", "alpha/data/closed.txt"), ("replaced-read", "replaced", "alpha/data/replaced.txt"), ("launched-read", "launcher", "alpha/data/launched.txt"),
                                   ("walked", "quiet", "alpha/walked/new.txt")):
            change(path)
            batch.append((name, runner))
        settle(batch)
        for name, runner, alter in (("mode", "access", lambda: (work / "alpha" / "data" / "mode.sh").chmod(0o644)),
                                    ("asked", "asker", lambda: (work / "alpha" / "data" / "ask.sh").chmod(0o644)),
                                    ("sized", "sizer", lambda: change("alpha/data/size.txt", "three\n")),
                                    ("kinded", "kinds", lambda: ((work / "alpha" / "kinds" / "entry").unlink(), (work / "alpha" / "kinds" / "entry").mkdir(),
                                                                 change("alpha/kinds/entry/inner.txt"))),
                                    ("unwritten", "writer", lambda: (work / "alpha" / "written.txt").unlink()),
                                    ("entered", "changer", lambda: ((work / "alpha" / "absent").mkdir(), change("alpha/absent/x.txt"))),
                                    ("linked", "lister", lambda: ((work / "alpha" / "listed" / "old.txt").unlink(), (work / "alpha" / "listed" / "old.txt").symlink_to("../data/named.txt"),
                                                                  change("alpha/data/other.txt", "four\n"))),
                                    ("made", "maker", lambda: ((work / "alpha" / "made").mkdir(), change("alpha/made/x.txt")))):
            alter()
            batch.append((name, runner))
        settle(batch)
        subprocess.run([sys.executable, "-m", "py_compile", "alpha/lib/listing.py"], cwd=work, env=environment, check=True)
        got = check()
        step("compiled-later", "compiled" not in got[0], got)
        (work / "alpha" / "made" / "x.txt").unlink()
        (work / "alpha" / "made").rmdir()
        check()
        change("alpha/data/read.txt", "one\n")
        change("alpha/data/other.txt", "three\n")
        got = check()
        step("kept", got[0] == UNTRACED, got)
        change("alpha/fail-reader", "")
        check()
        got = check()
        step("failed", got[0] == ["reader"] and "1 failures" in got[1][0], got)
        (work / "alpha" / "fail-reader").unlink()
        got = check("--fresh")
        step("fresh", got[0] == sorted(RUNNERS), got)
        # a copy has a real path of its own, as another interpreter does, and finds its library by PYTHONHOME
        other = pathlib.Path(scratch, "python3")
        shutil.copy(os.path.realpath(sys.executable), other)
        log.write_text("")
        done = subprocess.run([str(other), str(CHECK), str(work)], capture_output=True, text=True, env={**environment, "RUNNERS_LOG": str(log), "PYTHONHOME": sys.base_prefix})
        got = sorted(log.read_text().split()), done.stdout.strip().splitlines()[-1:]
        step("interpreter", got[0] == sorted(RUNNERS), got)
        copy = pathlib.Path(scratch, "copy", ".github", "check-repository.py")
        copy.parent.mkdir(parents=True)
        copy.write_text(CHECK.read_text() + "# another version\n")
        log.write_text("")
        subprocess.run([sys.executable, str(copy), str(work)], capture_output=True, text=True, env=environment)
        got = sorted(log.read_text().split())
        step("other-check", got == sorted(set(RUNNERS) - set(UNTRACED)), got)
        site = pathlib.Path(scratch, "site")
        site.mkdir()
        (site / "sitecustomize.py").write_text("import os, sys\nif sys.argv[0].endswith('replay-reader.py'):\n    open(os.environ['RUNNERS_LOG'], 'a').write('own-site\\n')\n")
        got = check("--fresh", "alpha/fixtures/replay-reader.py", extra={"PYTHONPATH": str(site)})
        step("own-site", got[0] == ["own-site", "reader"], got)
        (work / "alpha" / "flag").unlink()
        (work / "alpha" / "flag").symlink_to("data/named.txt")
        change("alpha/data/other.txt", "five\n")
        got = check()
        step("relinked", got[0] == sorted(UNTRACED + ["stat"]), got)
    print("PASS" if passed else "FAIL")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
