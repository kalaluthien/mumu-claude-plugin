#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run sleep-files.py on throwaway memory folders, a throwaway repository and transcripts, print one line per step, and `PASS` last only when all pass.

usage: replay-sleep-files.py"""
import contextlib
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest.mock

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts/sleep-files.py"
sys.path.insert(0, str(SCRIPT.parents[3] / "lib"))
import memory_history  # noqa: E402

COMMAND = re.compile(r"asleep: `([^`]+)`")
results = []


def step(name, ok, detail=""):
    results.append(bool(ok))
    print(f"{'ok' if ok else 'fail'} {name}" + ("" if ok else f": {detail}"))


def lesson(name, size):
    head = f"---\nname: {name}\ndescription: you meet {name}\nmetadata:\n  type: feedback\n---\n\n"
    return head + (f"about {name} " * size)[:size] + f"\nthe last line of {name}\n"


SIGNAL = {"type": "system", "subtype": "stop_hook_summary", "hookErrors": ["Wrap-up signal: dream due"]}
STOP = {"type": "system", "subtype": "stop_hook_summary", "hookErrors": []}


class World:
    def __init__(self, root):
        self.root, self.config, self.home, self.farm = root, root / "config", root / "config/memory", root / "farm"
        self.home.mkdir(parents=True)
        (self.config / "settings.json").write_text(json.dumps({"autoMemoryDirectory": str(self.home)}))
        self.count = 0
        kept = {name: value for name, value in os.environ.items() if not name.startswith(("GIT_", "CLAUDE"))}
        identity = {f"GIT_{role}_{part}": "fixture@localhost" for role in ("AUTHOR", "COMMITTER") for part in ("NAME", "EMAIL")}
        self.environment = {**kept, **identity, "GIT_CONFIG_GLOBAL": os.devnull, "CLAUDE_CONFIG_DIR": str(self.config)}
        self.farm.mkdir()
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.farm), *args], capture_output=True, text=True, check=True, env=self.environment).stdout

    def fill(self, folder, files):
        """Write lessons of the sizes given, with an index line each."""
        folder.mkdir(parents=True, exist_ok=True)
        for name, size in files.items():
            (folder / f"{name}.md").write_text(lesson(name, size))
        (folder / "MEMORY.md").write_text("# Index\n\n" + "".join(f"- [{name}]({name}.md) — you meet {name}\n" for name in files))

    def work(self, *calls, cwd=None, wrapping=False, entrypoint="cli", inside=None, days=0):
        """One later session that makes these calls, a path to Read, a command to run or a whole entry; inside another's transcript, a subagent of it."""
        self.count += 1
        moment = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() + 60 - days * 86400))
        base = {"entrypoint": entrypoint, "cwd": str(cwd or self.farm), "timestamp": moment}
        entries = [{**base, "type": "user", "message": {"content": "work"}}]
        if wrapping:
            entries.append({**base, **SIGNAL})
        for call in calls:
            if isinstance(call, dict):
                entries.append({**base, **call})
                continue
            block = {"name": "Read", "input": {"file_path": str(call)}} if isinstance(call, pathlib.Path) else {"name": "Bash", "input": {"command": call}}
            entries.append({**base, "type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t", **block}]}})
        path = inside.with_suffix("") / "subagents" / f"agent-{self.count}.jsonl" if inside else self.config / "projects/-farm" / f"s{self.count}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(entry, separators=(",", ":")) + "\n" for entry in entries))
        os.utime(path, (time.time() - days * 86400,) * 2)
        return path

    def sleep(self, verb, *folders):
        run = subprocess.run([sys.executable, str(SCRIPT), verb, *map(str, folders)], capture_output=True, text=True, env=self.environment, cwd=self.root)
        return run.returncode, run.stdout + run.stderr

    def shown(self, index, cwd=None):
        """What each sleeping line's command prints, by the last line of the file it prints."""
        commands = COMMAND.findall(index.read_text())
        return [subprocess.run(shlex.split(command), capture_output=True, text=True, cwd=cwd or self.root, env=self.environment).stdout for command in commands]


def memory_home(world):
    home, index = world.home, world.home / "MEMORY.md"
    world.fill(home, {"old": 9000, "often": 9000, "cited": 9000})
    before = index.read_text()
    world.work(home / "often.md", f'cd "{home}" && cat cited.md')
    world.work(home / "often.md")
    code, text = world.sleep("fit", home)
    step("nothing sleeps within the budget", code == 0 and index.read_text() == before and len(list(home.glob("*.md"))) == 4, text)

    world.fill(home, {"old": 9000, "often": 9000, "cited": 9000, "second": 14000, "tidied": 14000})
    dream = world.work(home / "tidied.md", wrapping=True)
    world.work(home / "tidied.md", inside=dream)
    world.work(home / "tidied.md", entrypoint="sdk-cli")
    world.work(home / "tidied.md", days=31)
    world.work("ls", days=2)  # before any file here, so no chance for one
    whole = {path.name: path.read_text() for path in home.glob("*.md")}
    code, text = world.sleep("show", home)
    order = re.findall(r"^  (\w+)\.md: (\d+) uses", text, re.M)
    step("show ranks the least useful first and changes nothing", order[-2:] == [("cited", "1"), ("often", "2")] and ("tidied", "0") in order
         and {path.name: path.read_text() for path in home.glob("*.md")} == whole, text)
    code, text = world.sleep("fit", home)
    asleep = set(whole) - {path.name for path in home.glob("*.md")}
    step("the least used go first, no more of them than the budget asks", code == 0 and asleep == {"second.md", "tidied.md"}, text)
    step("the folder ends within its budget", sum(path.stat().st_size for path in home.glob("*.md") if path != index) <= 40000, text)
    step("each sleeping line keeps when it applies", "- second — you meet second; asleep: `git --git-dir " in index.read_text() and "](second.md)" not in index.read_text(), index.read_text())
    step("its command prints the whole file", set(world.shown(index)) == {whole[name] for name in asleep}, index.read_text())
    settled = index.read_text()
    world.sleep("fit", home)
    step("a second run changes nothing", index.read_text() == settled, index.read_text())

    command = next(one for one in COMMAND.findall(index.read_text()) if "second.md" in one)
    world.work(command)
    step("show names the sleeping one a session opened", "opened while asleep, so `fit` wakes it: second" in world.sleep("show", home)[1])
    code, text = world.sleep("fit", home)
    step("one opened by its command wakes", (home / "second.md").is_file() and (home / "second.md").read_text() == whole["second.md"]
         and "- [second](second.md) — you meet second" in index.read_text() and command not in index.read_text(), text)
    command = next(one for one in COMMAND.findall(index.read_text()) if "tidied.md" in one)
    (home / "tidied.md").write_text("written anew")
    world.work(command)
    text = world.sleep("fit", home)[1]
    step("a waking file replaces none of its name", "a file of its name is there" in text and (home / "tidied.md").read_text() == "written anew", text)
    step("the folder still fits after a wake", code == 0 and sum(path.stat().st_size for path in home.glob("*.md") if path != index) <= 40000, text)


def merged(world):
    home, history = world.home / "farm", world.config / "memory.git"
    world.fill(home, {"first": 9000, "other": 9000})
    world.work(home / "first.md")
    world.work(home / "first.md")
    world.sleep("fit", home)
    world.fill(home, {"joined up": 9000, "other": 9000})
    (home / "first.md").unlink()
    snapshot = SCRIPT.with_name("snapshot-memory.py")
    subprocess.run([sys.executable, str(snapshot), "dream: one cause\n\nMerged: farm/first.md -> farm/joined up.md"], check=True, capture_output=True, env=world.environment)
    world.fill(home, {"at last": 9000, "other": 9000})
    (home / "joined up.md").unlink()
    subprocess.run([sys.executable, str(snapshot), "dream: again\n\nMerged: farm/joined up.md -> farm/at last.md"], check=True, capture_output=True, env=world.environment)
    text = world.sleep("show", home)[1]
    moved = subprocess.run([sys.executable, str(SCRIPT.with_name("move-memory.py")), str(home / "other.md"), str(world.home)], capture_output=True, text=True, env=world.environment).stdout
    step("a move prints the line that keeps the uses", moved.splitlines()[-1] == "Merged: farm/other.md -> other.md" and (world.home / "other.md").is_file(), moved)
    index = world.home / "MEMORY.md"
    opened = index.read_text()
    index.write_text(opened.rstrip())
    (home / "last.md").write_text("last")
    (home / "other.md").write_text("another")
    (home / "MEMORY.md").write_text("- [last](last.md) — you meet last\n")
    said = [subprocess.run([sys.executable, str(SCRIPT.with_name("move-memory.py")), str(home / name), str(world.home)], capture_output=True, text=True, env=world.environment).stderr for name in ("MEMORY.md", "other.md", "last.md")]
    step("neither an index nor a file whose name is taken moves", "is no memory file" in said[0] and "exists; merge" in said[1] and (home / "other.md").is_file() and not said[2], said)
    step("a line moves onto a line of its own", index.read_text() == f"{opened}- [last](last.md) — you meet last\n", index.read_text())
    step("a new index opens with a title", re.match(r"# .+\n\n- \[other\]", opened), moved)
    step("a file merged twice keeps its first uses", "at last.md: 2 uses" in text and "first.md" not in text and history.is_dir(), text)


def counted(world):
    home, farm = world.home, world.home / "farm"
    world.fill(home, {"a": 100, "b": 100, "c": 100})
    world.fill(farm, {"d": 100})
    (home / "README.md").write_text("what this folder is")
    world.work("ls")
    world.sleep("fit", home)
    parent = world.work(f'cd "{home}" && cat {{a,b}}.md', "echo 'Wrap-up signal: quoted'", f'sed -n 1,5p "{home}/c.md"')
    world.work(home / "a.md", inside=parent)
    world.work(farm / "d.md", inside=parent)
    (world.root / "other").mkdir()
    world.work("ls", cwd=world.root / "other")
    text = world.sleep("show", home, farm)[1]
    step("a folder's own README is no lesson", "README.md" not in text, text)
    step("a brace names each file, and a quoted signal ends no count", all(f"{name}.md: 1 uses in 3 sessions" in text for name in "abc"), text)
    step("a subagent's open is its session's, and only the repository's sessions count for its folder", "d.md: 1 uses in 2 sessions" in text, text)


def ranked(world):
    home = world.home
    world.fill(home, {"big": 30000, "x": 8000, "y": 8000})
    world.work("ls", days=2)  # before the files were recorded, so no chance for them
    world.work("ls")
    world.sleep("fit", home)
    world.work(f"cat '{home}/x.md'")
    for _ in range(4):
        world.work("ls")
    (home / "new.md").write_text(lesson("new", 8000))
    text = world.sleep("show", home)[1]
    step("a new file, which had no chance yet, is worth more than one opened once in five", "new.md: 0 uses in 0 sessions" in text and "x.md: 1 uses in 6 sessions" in text and text.index("  x.md") < text.index("  new.md"), text)
    home.chmod(0o555)
    (home / "x.md").write_text(lesson("x", 45000))
    text = world.sleep("fit", home)[1]
    home.chmod(0o755)
    step("a file that could not go has its command written already", "not changed further" in text and (home / "x.md").is_file() and ":x.md" in (home / "MEMORY.md").read_text(), text)
    (home / "x.md").write_text(lesson("x", 8000))
    world.work(COMMAND.findall((home / "MEMORY.md").read_text())[0])
    text = world.sleep("fit", home)[1]
    step("one just woken sleeps again when it is the least useful, and more useful ones stay", "woke big.md" in text and lesson("big", 30000) in world.shown(home / "MEMORY.md")
         and {path.name for path in home.glob("*.md")} == {"x.md", "y.md", "new.md", "MEMORY.md"}, text)


def wrapped(world):
    """A wrap-up's own opens, by how it starts and ends."""
    home = world.home
    names = ("compacted", "reported", "handed", "called", "after", "peer", "foreign", "queued", "later")
    world.fill(home, dict.fromkeys(names, 100))
    told = {"type": "user", "origin": {"kind": "task-notification"}}
    launch = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_1", "name": "Agent", "input": {"prompt": "check"}}]}}
    skill = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "toolu_2", "name": "Skill", "input": {"skill": "homework:wrap-up"}}]}}
    begun = {"type": "user", "toolUseResult": {"isAsync": True, "status": "async_launched", "agentId": "a1"},
             "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "launched"}]}}
    ended = world.work(SIGNAL, launch, begun, {"type": "user", "isCompactSummary": True, "message": {"content": "the summary so far"}}, home / "compacted.md", STOP,
               {**told, "message": {"content": "<tool-use-id>toolu_1</tool-use-id>"}}, home / "reported.md", STOP,
               {"type": "user", "isMeta": True, "origin": {"kind": "peer", "senderTaskId": "a1"}, "message": {"content": "its report"}}, home / "handed.md", STOP,
               {"type": "user", "isMeta": True, "origin": {"kind": "peer", "senderTaskId": "a2"}, "message": {"content": "a peer's words"}}, home / "peer.md", STOP,
               {**told, "message": {"content": "<tool-use-id>toolu_9</tool-use-id>"}}, home / "foreign.md", STOP,
               {"type": "attachment", "attachment": {"type": "queued_command", "prompt": "<tool-use-id>toolu_1</tool-use-id>"}}, home / "queued.md", days=1)
    world.work(home / "later.md", inside=ended)
    world.work(skill, home / "called.md", STOP, home / "after.md")
    text = world.sleep("show", home)[1]
    step("a compaction ends no wrap-up, its subagent's report goes on with it, and the skill's call starts one",
         all(f"{name}.md: 0 uses" in text for name in ("compacted", "reported", "handed", "called")), text)
    step("its stop ends it, so what a peer or another task asks for next counts", all(f"{name}.md: 1 uses" in text for name in ("after", "peer", "foreign", "queued", "later")), text)


def shows(world):
    """A document printed from a past commit is a use of it in the repository the command names."""
    docs, other = world.farm / "docs", world.root / "other farm"
    docs.mkdir()
    for name in ("far", "beside", "theirs", "others"):
        (docs / f"{name}.md").write_text(f"# {name}\n")
    world.git("add", "-A")
    world.git("commit", "-qm", "docs")
    subprocess.run(["git", "init", "-q", str(other)], check=True)
    world.work(f"git -C {world.farm} show HEAD:docs/far.md", f"git --git-dir={world.farm}/.git show HEAD:docs/beside.md", cwd=other)
    world.work(f"git -C '{other}' show HEAD:docs/theirs.md", f"git --git-dir '{other}/.git' show HEAD:docs/others.md")
    text = world.sleep("show", docs)[1]
    step("a show counts where -C or --git-dir points, not where it ran", all(f"{name}.md: {count} uses" in text for name, count in {"far": 1, "beside": 1, "theirs": 0, "others": 0}.items()), text)


def many(world):
    world.fill(world.home, {f"n{number}": 500 for number in range(130)})
    with open(world.home / "MEMORY.md", "a") as handle:
        handle.write("- old — you meet old; asleep: `git --git-dir x.git show abc:old.md`\n")
    world.work("ls")
    world.sleep("fit", world.home)
    text = (world.home / "MEMORY.md").read_text()
    left = len(list(world.home.glob("n*.md")))
    step("no line written in this run leaves the index", 0 < left < 100 and len(re.findall("asleep: ", text)) == 130 - left and "- old" not in text, text[-300:])


def untouched(world):
    lone = world.home / "unvisited"
    world.fill(lone, {"a": 30000, "b": 30000})
    code, text = world.sleep("fit", lone)
    step("a place no session worked in stays", code == 0 and len(list(lone.glob("*.md"))) == 3 and "no session worked here" in text, text)


def crowded(world):
    home = world.home / "farm"
    world.fill(home, {"kept": 100})
    line = "- gone {n} — you meet {n}; asleep: `git --git-dir x.git show abc:{n}.md`\n"
    (home / "MEMORY.md").write_text("# Index\n\n- [kept](kept.md) — you meet kept\n" + "".join(line.format(n=n) for n in range(120)))
    world.work("git --git-dir x.git show abc:119.md")
    said = world.sleep("fit", home)[1]
    text = (home / "MEMORY.md").read_text()
    step("one whose command prints nothing stays asleep, with its line", "still asleep: - gone 119" in said and "gone 119 " in text and not (home / "119.md").exists(), said)
    step("a full index loses its oldest sleeping lines", len(re.findall("^- ", text, re.M)) == 100 and "gone 119 " in text and "gone 21 " in text and "gone 20 " not in text and "](kept.md)" in text, text[:300])


def documents(world):
    docs = world.farm / "docs"
    docs.mkdir()
    for name in ("named", "read", "plain", "edited"):
        (docs / f"{name}.md").write_text(f"# The {name} guide\n\nHow {name} works.\n\n" + f"about {name} " * 1000 + f"\nthe last line of {name}\n")
    (world.farm / "AGENTS.md").write_text("Read docs/named.md first.\n")
    (docs / "README.md").write_text("# Docs\n")
    world.git("add", "-A")
    world.git("commit", "-qm", "docs")
    (world.farm / "blob.bin").write_bytes(b"\0plain.md\0")
    (world.farm / ".claude").mkdir()
    (world.farm / ".claude/command.md").write_text("x" * 50000)
    world.git("add", "-A")
    world.git("commit", "-qm", "more")
    whole = (docs / "plain.md").read_text()
    (docs / "README.md").write_text("# Docs\n" + "".join(f"- [Page {n}](page{n}.md)\n" for n in range(105)) + "- Old — you meet it; asleep: `git show abc:docs/old.md`")
    world.git("commit", "-qam", "index")
    with open(docs / "edited.md", "a") as handle:
        handle.write("words no commit holds\n")
    world.work("cat docs/read.md")
    apart = world.root / "apart"
    world.git("worktree", "add", "-q", str(apart), "-b", "tidy")
    step("a worktree counts the uses of its repository", "read.md: 1 uses in 1 sessions" in world.sleep("show", apart / "docs")[1], world.sleep("show", apart / "docs")[1])
    world.fill(world.home, {"note": 100})
    code, text = world.sleep("fit", world.farm)
    step("the project's top fits its memory and names a full folder of documents, untouched", code == 1 and f"{world.home}: " in text
         and re.search(rf"{docs}: \d+ of 40000 bytes, over by \d+: run `fit {docs}`", text) and (docs / "plain.md").is_file(), text)
    step("the top changes no index", (docs / "README.md").read_text().endswith("docs/old.md`") and "left the index" not in text, text)
    (docs / "README.md").write_text("# Docs\n")
    world.git("commit", "-qm", "short index", "docs/README.md")
    step("show at the top lists the files of a full folder, its index aside", "  plain.md: 0 uses" in world.sleep("show", world.farm)[1] and "  README.md:" not in world.sleep("show", world.farm)[1])
    code, text = world.sleep("fit", docs)
    left = {path.name for path in docs.glob("*.md")}
    step("in a repository a named, an edited and a read file stay", left == {"named.md", "read.md", "edited.md", "README.md"}, text)
    step("its index says when to open the sleeping one", "- The plain guide — How plain works.; asleep: `git show " in (docs / "README.md").read_text(), (docs / "README.md").read_text())
    step("its command prints the whole document in the repository", world.shown(docs / "README.md", world.farm) == [whole], (docs / "README.md").read_text())
    step("a file an agent loads by its name stays", "stays: an agent loads it by its name" in world.sleep("show", world.farm / ".claude")[1])
    step("the change waits for a branch to land it", "D docs/plain.md" in world.git("status", "--porcelain") and world.git("log", "--format=%s") == "short index\nindex\nmore\ndocs\n")
    for name in ("named", "read"):
        (docs / f"{name}.md").write_text("x" * 30000)
    code, text = world.sleep("fit", docs)
    step("files that must stay leave it over, told by how much", code == 1 and re.search(r"over by \d+", text), text)
    step("a folder with no history is refused", world.sleep("fit", world.root)[0] == 1)


def documents_wake(world):
    deep = world.farm / "docs/deep"
    deep.mkdir(parents=True)
    (deep / "one.md").write_text("---\ntags: ops\n---\n# One\n\n- an item\n" + "x" * 30000 + "\n")
    (world.farm / "docs/two.md").write_text("---\n---\nUse when two.\n\n---\n# Two\n---\n" + "x" * 30100 + "\n")
    (world.farm / "docs/three.md").write_text("# Three\n" + "x" * 20000 + "\n")
    world.git("add", "-A")
    world.git("commit", "-qm", "docs")
    whole, index = (deep / "one.md").read_text(), world.farm / "docs/README.md"
    world.work("ls")
    world.sleep("fit", world.farm / "docs")
    step("a header is no first words", "- Two — Use when two.; asleep: " in index.read_text(), index.read_text())
    step("a line whose file opens with a list names no item", "- One — you need what One holds; asleep: " in index.read_text(), index.read_text())
    world.git("add", "-A")
    world.git("commit", "-qm", "sleep")
    deep.rmdir()
    world.work(next(one for one in COMMAND.findall(index.read_text()) if "one.md" in one))
    text = world.sleep("fit", world.farm / "docs")[1]
    step("a document opened by its command in the repository wakes in its folder", (deep / "one.md").is_file() and (deep / "one.md").read_text() == whole
         and "- [One](deep/one.md) — " in index.read_text(), text)


def top_wakes(world):
    """The top's `fit` wakes documents though it puts none to sleep."""
    docs = world.farm / "문서"
    docs.mkdir()
    (docs / "one.md").write_text("# One\n\nHow one.md works.\n" + "x" * 45000 + "\n")
    (docs / "README.md").write_text("# Docs\n\n- [One](one.md) — you meet one\n")
    world.git("add", "-A")
    world.git("commit", "-qm", "docs")
    world.work("ls")
    world.sleep("fit", docs)
    step("the index's own line for a file keeps it awake no longer", not (docs / "one.md").exists())
    world.git("commit", "-qam", "sleep")
    world.work(COMMAND.findall((docs / "README.md").read_text())[0])
    step("show at the top names a sleeper opened, though every document of its folder sleeps", "`fit` wakes it: One" in world.sleep("show", world.farm)[1])
    (world.home / "farm").mkdir()
    text = world.sleep("fit", world.farm)[1]
    step("an empty memory folder is no place", "not changed further" not in text, text)
    step("fit at the top wakes it", (docs / "one.md").is_file() and "- [One](one.md) — you meet one" in (docs / "README.md").read_text(), text)
    world.git("add", "-A")
    world.git("commit", "-qm", "awake")
    world.sleep("fit", docs)
    world.git("commit", "-qam", "asleep again")
    world.git("mv", "문서", "guides")
    world.git("commit", "-qm", "rename")
    docs = world.farm / "guides"
    world.work(COMMAND.findall((docs / "README.md").read_text())[0])
    text = world.sleep("fit", world.farm)[1]
    step("one asleep in a folder renamed since wakes in it", (docs / "one.md").is_file() and "- [One](one.md) — " in (docs / "README.md").read_text() and not (world.farm / "문서").exists(), text)
    (docs / "one.md").write_text("small\n")
    (docs / "a guide.md").write_text("# A guide\n" + "x" * 45000 + "\n")
    (world.farm / "AGENTS.md").write_text("Read [it](guides/a%20guide.md).\n")
    world.git("add", "-A")
    world.git("commit", "-qm", "guide")
    text = world.sleep("fit", docs)[1]
    step("a document a link names with %20 stays", (docs / "a guide.md").is_file(), text)


def landed(world):
    docs = world.farm / "docs"
    docs.mkdir()
    for name in ("one two", "changed", "small"):
        (docs / f"{name}.md").write_text(f"# {name}\n\nAbout {name}.\n" + "x" * (100 if name == "small" else 30000) + "\n")
    (world.farm / "AGENTS.md").write_text("Open docs/small when it is small.\n")
    world.git("add", "-A")
    world.git("commit", "-qm", "docs")
    whole, branch, index = (docs / "one two.md").read_text(), world.root / "branch", docs / "README.md"
    world.work("ls")

    def tidy(name, change):
        """One dream on a branch that lands as one squashed commit."""
        world.git("worktree", "add", "-q", "-b", name, str(branch))
        if change:
            (branch / "docs/changed.md").write_text("# changed\n\nCorrected.\n" + "x" * 30000 + "\n")
            subprocess.run(["git", "-C", str(branch), "commit", "-qam", "correct"], check=True, env=world.environment)
        text = world.sleep("show", branch / "docs")[1] + world.sleep("fit", branch / "docs")[1]
        subprocess.run(["git", "-C", str(branch), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(branch), "commit", "-qm", "sleep"], check=True, env=world.environment)
        world.git("merge", "-q", "--squash", name)
        world.git("commit", "-qm", name)
        world.git("worktree", "remove", str(branch))
        world.git("branch", "-qD", name)
        return text

    text = world.sleep("show", docs)[1]
    step("one named without its ending stays, and the index is no document", "small.md: 0 uses in 1 sessions, 125 bytes; stays: AGENTS.md names it" in re.sub(r"\d+ bytes", "125 bytes", text), text)
    text = tidy("first", True)
    step("a document the branch changed stays", (docs / "changed.md").is_file() and "stays: the default branch does not hold it as it is" in text and not (docs / "one two.md").exists(), text)
    clone = world.root / "clone"
    subprocess.run(["git", "clone", "-q", "--no-local", str(world.farm), str(clone)], check=True)
    step("the command of a name with a space prints it in a fresh clone of the squashed base", world.shown(index, clone) == [whole], index.read_text())
    first = COMMAND.findall(index.read_text())[0]
    world.work(first)
    (docs / "changed.md").write_text("small now\n")
    world.git("commit", "-qam", "room")
    tidy("second", False)
    (docs / "changed.md").write_text("x" * 30000)
    world.git("commit", "-qam", "full")
    woken = (docs / "one two.md").is_file()
    (docs / "small.md").write_text("x" * 5000)
    world.git("commit", "-qam", "fuller")
    world.work("cat docs/changed.md")
    world.work("cat docs/changed.md")
    tidy("third", False)
    again = COMMAND.findall(index.read_text())
    step("one that sleeps again gets a new command, so its old open wakes it no more", woken and len(again) == 1 and "one two" in again[0] and again[0] != first
         and "opened while asleep" not in world.sleep("show", docs)[1], f"{woken} {first} {again}")


def linked(world):
    """An index line that tells of one file and links another."""
    home = world.home
    world.fill(home, {"a": 30000, "b": 20000})
    index = home / "MEMORY.md"
    line = "- [b](b.md) — you meet b, after [a](a.md)"
    index.write_text(f"# Index\n\n- [a](a.md) — you meet a\n{line}\n")
    world.work(home / "b.md")
    text = world.sleep("fit", home)[1]
    lines = index.read_text().splitlines()
    step("only the sleeping file's own line goes", not (home / "a.md").exists() and line in lines and sum("— you meet a" in one for one in lines) == 1, index.read_text() + text)


def off_default(world):
    """A dream while the main checkout is on a feature branch, which lands squashed and goes for good."""
    docs = world.farm / "docs"
    docs.mkdir()

    def write(name):
        (docs / f"{name}.md").write_text(f"# {name}\n\nAbout {name}.\n" + "x" * 30000 + "\n")
        world.git("add", "-A")
        world.git("commit", "-qm", name)

    write("held")
    whole = (docs / "held.md").read_text()
    world.git("branch", "-qm", "master")  # the one case not on `main`
    world.git("switch", "-qc", "feature")
    write("fresh")
    world.work("ls")
    text = world.sleep("show", docs)[1] + world.sleep("fit", docs)[1]
    step("a file only another branch holds stays, told why", (docs / "fresh.md").is_file() and re.search("fresh.md: .*stays: the default branch does not hold it", text), text)
    world.git("add", "-A")
    world.git("commit", "-qm", "sleep")
    world.git("switch", "-q", "master")
    world.git("merge", "-q", "--squash", "feature")
    world.git("commit", "-qm", "landed")
    world.git("branch", "-qD", "feature")
    world.git("reflog", "expire", "--expire=now", "--all")
    world.git("gc", "-q", "--prune=now")
    step("its command outlives the branch it was written on", not (docs / "held.md").exists() and world.shown(docs / "README.md", world.farm) == [whole], text)
    world.git("branch", "-qm", "trunk")
    write("late")
    text = world.sleep("fit", docs)[1]
    step("with no default branch to name nothing sleeps", {"fresh.md", "late.md"} <= {path.name for path in docs.iterdir()}, text)
    world.git("update-ref", "refs/remotes/origin/trunk", "HEAD")
    world.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
    text = world.sleep("fit", docs)[1]
    step("a remote names the default branch, whatever it is called", "asleep " in text, text)


def guarded(world):
    history, lesson_file, hook = world.config / "memory.git", world.home / "a.md", world.root / "template/hooks/reference-transaction"
    hook.parent.mkdir(parents=True)
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)

    def record(**variables):
        return subprocess.Popen([sys.executable, str(SCRIPT.with_name("snapshot-memory.py")), "one"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**world.environment, **variables})

    def held(*args):
        return subprocess.run(["git", "--git-dir", str(history), *args], capture_output=True, text=True, env=world.environment)

    # the person's own settings, whose template no history may take
    (world.root / ".gitconfig").write_text(f"[init]\n\ttemplateDir = {world.root}/template\n")
    del world.environment["GIT_CONFIG_GLOBAL"]
    world.environment["HOME"] = str(world.root)
    git_dir, before = world.farm / ".git", sorted(world.farm.rglob("*"))
    for name, value in {"GIT_DIR": git_dir, "GIT_COMMON_DIR": git_dir, "GIT_OBJECT_DIRECTORY": git_dir / "objects", "GIT_INDEX_FILE": git_dir / "index",
                        "GIT_WORK_TREE": world.farm}.items():
        shutil.rmtree(history, ignore_errors=True)
        said = []
        for text in ("first", "second"):
            lesson_file.write_text(text)
            said.append(record(**{name: str(value)}).communicate()[0])
        step(f"the caller's {name} sends no lesson elsewhere", held("show", "main:a.md", "main~:a.md").stdout == "secondfirst" and not held("fsck").returncode and sorted(world.farm.rglob("*")) == before, said)
    said = []
    for _ in range(3):
        shutil.rmtree(history)
        said += [run.communicate()[0] for run in [record() for _ in range(6)]]
    step("first snapshots made at once refuse none", not any("refused" in one for one in said), said)

    git = memory_history.git

    def another():
        """Another session's first snapshot, which ends while this one is made."""
        git(history, "init", "-q", "--bare", "--template=")
        git(history, "update-ref", memory_history.REF, git(history, "commit-tree", memory_history.EMPTY_TREE, "-m", "another").stdout.strip())

    def overtaken(git_dir, *words, **options):
        if words[0] == "init":
            another()
        return git(git_dir, *words, **options)

    def refused(*words):
        another()
        raise memory_history.Refused

    shutil.rmtree(history)
    with unittest.mock.patch.object(memory_history, "git", overtaken):
        made = memory_history.start(history)
    step("one overtaken takes the other's history and leaves nothing beside", not made and held("log", "--format=%s", "main").stdout == "another\n" and len(list(world.config.glob("memory.git*"))) == 1, made)
    shutil.rmtree(history)
    with unittest.mock.patch.object(memory_history, "commit_tree", refused), contextlib.suppress(memory_history.Refused):
        memory_history.snapshot(world.home, "one")
    step("a refusal removes no history another wrote in", held("log", "--format=%s", "main").stdout == "another\n")
    shutil.rmtree(history)
    lesson_file.unlink()
    said = record().communicate()[0]
    step("an empty home is refused, so no lesson is recorded as gone", "holds no file" in said and not history.exists(), said)
    git(history, "init", "-q", "--bare", "--template=")
    record().communicate()
    step("a refusal leaves the history another is making", history.exists())
    lesson_file.write_text("kept")
    (world.home / ".gitignore").write_text("*.md\n")
    said = record().communicate()[0]
    step("a file an ignore rule names is recorded", held("show", "main:a.md").stdout == "kept", said)
    shutil.rmtree(history)
    subprocess.run(["git", "init", "-q", "--template=", str(world.home / "inner")], check=True, env=world.environment)
    said = record().communicate()[0]
    step("a repository within the home is refused", "is a git repository" in said and not history.exists(), said)
    shutil.rmtree(world.home / "inner")
    subprocess.run(["git", "init", "-q", "--template=", str(world.config)], check=True, env=world.environment)
    said = record().communicate()[0]
    step("a repository around that would record the history is refused", "does not ignore memory.git" in said and not history.exists(), said)
    for rule in ("memory.git/", "/memory.git/", "/memory.git"):
        (world.config / ".gitignore").write_text(f"{rule}\n")
        shutil.rmtree(history, ignore_errors=True)
        said = record().communicate()[0]
        step(f"one that ignores {rule} is not", held("show", "main:a.md").stdout == "kept", said)


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    for case in (memory_home, merged, counted, ranked, wrapped, shows, many, untouched, crowded, documents, documents_wake, top_wakes, landed, linked, off_default, guarded):
        with tempfile.TemporaryDirectory() as folder:
            try:
                case(World(pathlib.Path(folder).resolve()))
            except (OSError, subprocess.SubprocessError, LookupError) as error:
                step(f"{case.__name__} runs", False, repr(error))
    print("PASS" if all(results) else "FAIL")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
