#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run list-places.py in throwaway projects with a stand-in `gh`, print one line per step, and `PASS` last only when all pass.

usage: replay-list-places.py"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts/list-places.py"
results = []


def step(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'ok' if ok else 'fail'} {name}" + ("" if ok else f": {detail}"))


def project(root, name, files, origin=None):
    top = root / name
    for file in files:
        (top / file).parent.mkdir(parents=True, exist_ok=True)
        (top / file).write_text("three plain words\n")
    subprocess.run(["git", "init", "-q", str(top)], check=True)
    subprocess.run(["git", "-C", str(top), "add", "-A"], check=True)
    if origin:
        subprocess.run(["git", "-C", str(top), "remote", "add", "origin", origin], check=True)
    return top


def listed(environment, *folders, cwd):
    run = subprocess.run([sys.executable, str(SCRIPT), *map(str, folders)], capture_output=True, text=True, env=environment, cwd=cwd)
    return run.stdout + run.stderr


def main(args):
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as temporary:
        root = pathlib.Path(temporary).resolve()
        config, home, tools = root / "config", root / "memory", root / "tools"
        (config / "projects/one").mkdir(parents=True)
        home.mkdir()
        tools.mkdir()
        (tools / "gh").write_text("#!/bin/sh\necho me\n")
        (tools / "gh").chmod(0o755)
        (home / "MEMORY.md").write_text("# Index\n")
        (home / "lesson.md").write_text("a lesson\n")
        environment = {**os.environ, "CLAUDE_CONFIG_DIR": str(config), "PATH": f"{tools}:{os.environ['PATH']}", "CLAUDE_CODE_SESSION_ID": "s1"}

        plain = project(root, "plain", ["AGENTS.md", "main.py"])
        files = [{"path": str(path)} for path in (plain / "AGENTS.md", home / "MEMORY.md", root / "gone.md")]
        (config / "projects/one/s1.jsonl").write_text(json.dumps({"attachment": {"type": "instructions", "files": files}}) + "\n")
        text = listed(environment, cwd=plain)
        step("a file the session loaded reads as loaded at start, once", text.count(f"place {plain}/AGENTS.md: loads at start, 1 files, 3 words; change it by its repository") == 1
             and text.count("AGENTS.md") == 1, text)
        step("a loaded file that is gone is left out", "gone.md" not in text, text)
        step("with no setting the project's own memory folder is named", f"place {config}/projects/{str(plain).replace('/', '-').replace('_', '-').replace('.', '-')}/memory: read on demand, 0 files" in text, text)
        step("code is one place of the project", f"code {plain}: change it by its repository" in text and "main.py" not in text, text)

        (config / "settings.json").write_text(json.dumps({"autoMemoryDirectory": str(home)}))
        text = listed(environment, cwd=plain)
        step("the memory folder counts the files its index does not load", f"place {home}: read on demand, 1 files, 2 words; change it in place\n" in text, text)
        step("the memory folder of this repository is named before it exists", f"place {home}/plain: read on demand, 0 files, 0 words; change it in place, making it, only when you may not change the project or the lesson is this person's alone\n" in text, text)
        (home / "plain").mkdir()
        step("it says when to use it once it exists too", f"place {home}/plain: read on demand, 0 files, 0 words; change it in place, only when you may not change the project or the lesson is this person's alone\n" in listed(environment, cwd=plain))
        step("its index changes in place", f"place {home}/MEMORY.md: loads at start, 1 files, 2 words; change it in place" in text, text)

        rich = project(root, "rich", ["README.md", "docs/a/b/deep.md", "docs/a/two.md", "wiki/Home.md", ".claude/skills/ship/SKILL.md", "handbook/rule.adoc"], "git@github.com:Me/rich.git")
        text = listed(environment, rich, cwd=plain)
        step("docs, a wiki and skills are places, folded by folder", all(f"place {rich}/{name}" in text for name in ("README.md: ", "docs/a: read on demand, 2 files", "wiki: ", ".claude/skills: ")), text)
        step("a folder kind the code never names is a place", f"place {rich}/handbook: read on demand, 1 files" in text and "handbook" not in SCRIPT.read_text(), text)
        step("an origin of the signed-in account takes a change", f"code {rich}: change it by its repository" in text, text)

        other = project(root, "other", ["AGENTS.md"], "https://github.com/someone/other.git")
        text = listed(environment, other, cwd=plain)
        step("another owner's clone never takes a change", f"place {other}/AGENTS.md: read on demand, 1 files, 3 words; change it never: origin" in text and f"code {other}: change it never" in text, text)
        (tools / "gh").write_text("#!/bin/sh\nexit 1\n")
        text = listed(environment, rich, cwd=plain)
        local = project(root, "local", ["AGENTS.md"], str(root / "bare"))
        step("with no account known a path origin is not taken as yours", f"code {local}: change it never: origin" in listed(environment, local, cwd=plain))
        step("with no account known an origin is not taken as yours", f"code {rich}: change it never: origin" in text, text)

        copied = root / "copied"
        copied.mkdir()
        (copied / "AGENTS.md").write_text("words\n")
        step("a folder in no repository never takes a change", f"code {copied}: change it never: in no repository" in listed(environment, copied, cwd=plain))
        (plain / ".gitignore").write_text("cache/\n")
        (plain / "cache").mkdir()
        step("a folder its repository ignores never takes a change", f"code {plain}/cache: change it never: ignored by {plain}" in listed(environment, plain / "cache", cwd=plain))

        (rich / ".gitignore").write_text("cache/\n")
        (rich / "cache").mkdir()
        text = listed(environment, rich / "cache", cwd=plain)
        step("an ignored folder shows none of the prose around it", f"code {rich}/cache: change it never: ignored" in text and f"place {rich}" not in text, text)
        linked = project(root, "linked", ["docs/own.md", "docs/fixed.md", "wiki/GUIDE.md"])
        project(linked, "vendor", ["GUIDE.md"], "https://github.com/someone/vendor.git")
        (linked / "docs/theirs.md").symlink_to("../vendor/GUIDE.md")
        (linked / "docs/outside.md").symlink_to(other / "AGENTS.md")
        (linked / "docs/gone.md").write_text("words\n")
        subprocess.run(["git", "-C", str(linked), "add", "docs"], check=True)
        (linked / "docs/gone.md").unlink()
        (linked / "wiki/GUIDE.md").unlink()
        (linked / "wiki").rmdir()
        (linked / "wiki").symlink_to("vendor")
        (linked / "docs/fixed.md").chmod(0o444)
        text = listed(environment, linked, cwd=plain)
        step("a tracked link, to a clone inside the project or outside it, is no place", f"place {linked}/docs: read on demand, 1 files, 3 words; change it by its repository" in text
             and "theirs" not in text and "outside.md" not in text, text)
        step("a tracked file whose folder became a link is no place", f"place {linked}/wiki" not in text, text)
        step("a tracked file that was deleted is no place", "gone.md" not in text, text)
        step("a tracked read-only file never takes a change", f"place {linked}/docs/fixed.md: read on demand, 1 files, 3 words; change it never: read-only" in text, text)
        (plain / "LINK.md").symlink_to(other / "AGENTS.md")
        (config / "projects/one/s2.jsonl").write_text(json.dumps({"attachment": {"type": "instructions", "files": [{"path": str(plain / "LINK.md")}]}}) + "\n")
        text = listed(dict(environment, CLAUDE_CODE_SESSION_ID="s2"), cwd=plain)
        step("a loaded link into another owner's clone never takes a change", f"place {plain}/LINK.md: loads at start, 1 files, 3 words; change it never: origin" in text, text)

        many = project(root, "many", [f"docs/{number}/page.md" for number in range(41)])
        step("a project of many folders folds one level higher", f"place {many}/docs: read on demand, 41 files" in listed(environment, many, cwd=plain))
        locked = project(root, "locked", ["AGENTS.md"])
        locked.chmod(0o555)
        text = listed(environment, locked, cwd=plain)
        locked.chmod(0o755)
        step("a read-only project never takes a change", f"code {locked}: change it never: read-only" in text, text)
        text = listed(dict(environment, CLAUDE_CODE_SESSION_ID="none"), cwd=plain)
        step("with no transcript it says so and still lists the project", "no transcript of this session" in text and f"place {plain}/AGENTS.md: read on demand" in text, text)
        copy = root / "copy"
        shutil.copytree(SCRIPT.parents[3], copy, ignore=shutil.ignore_patterns("fixtures", "__pycache__"))
        tactics = copy / "skills/wrap-up/references/tactics"
        (tactics / "garden.md").write_text("# Garden\n\nUse when the place is a garden.\n\nRun ${CLAUDE_PLUGIN_ROOT}/run.py, then ${CLAUDE_PLUGIN_ROOT}/end.py.\n")
        script = copy / "skills/wrap-up/scripts/list-places.py"

        def call(*words):
            return subprocess.run([sys.executable, str(script), *words], capture_output=True, text=True, env=environment, cwd=plain)

        run = call()
        names = sorted(path.stem for path in tactics.iterdir())
        ask = "before each place you change, a second one too, print the one tactic that fits it, and no other"
        last = run.stdout.splitlines()[-len(names) - 2:]
        step("it ends with each tactic, a new one with no other edit, and the guard line", last[0] == f"{ask}:" and [line.split(": Use when ")[0] for line in last[1:-1]] == [f"{script} --tactic {name}" for name in names]
             and f"{script} --tactic garden: Use when the place is a garden." in last
             and last[-1] == "a change that lets through what a guard or a permission stops is registered with its reason, never made", run.stdout + run.stderr)
        run = call("--tactic", "garden")
        step("a tactic is printed whole, its paths filled in, and names the call for the next place", run.returncode == 0
             and run.stdout.startswith(f"# Garden\n\nUse when the place is a garden.\n\nRun {copy}/run.py, then {copy}/end.py.\n") and run.stdout.endswith(f"\n{ask}: {script} --tactic <name>, of {', '.join(names)}\n"), run.stdout + run.stderr)
        step("a tactic with no such name is refused", all(call(*words).returncode == 2 for words in (["--tactic", "nothing"], ["--tactic"], ["--tactic", "garden", "code"])))
        step("a missing folder is named", "no folder" in listed(environment, root / "absent", cwd=plain))
    print("PASS" if all(results) else "FAIL")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
