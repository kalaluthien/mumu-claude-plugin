#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run the real Stop hook over made-up sessions, and print `ok <case>` or `FAIL <case>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-due-sources.py"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

HOOK = pathlib.Path(__file__).resolve().parents[1] / "signal-wrap-up.py"
AT_ONCE = 8


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    held = []

    def case(name, ok, detail=""):
        held.append(bool(ok))
        print(f"ok {name}" if ok else f"FAIL {name}: {detail}")

    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        repository, data = root / "repository", root / "data"
        subprocess.run(["git", "init", "-q", str(repository)], check=True)
        environment = {**os.environ, "CLAUDE_CONFIG_DIR": str(root / "config"), "CLAUDE_PLUGIN_DATA": str(data)}
        environment.pop("HOMEWORK_WRAP_UP", None)

        def start(session, calls, hook=HOOK, cwd=repository, active=False, entrypoint="cli", line="", **extra):
            path = root / f"{session}.jsonl"
            blocks = [{"type": "tool_use", "id": f"t{number}", "name": "Read", "input": {}} for number in range(calls)]
            entries = [{"entrypoint": entrypoint}, {"type": "assistant", "message": {"content": blocks}}, {"type": "api-request-blob", "message": {"content": blocks}},
                       {"type": "api-request-blob", "message": {"content": [{"type": "tool_use", "id": "other"}]}}]
            path.write_text("".join(json.dumps(entry) + "\n" for entry in entries) + line + "\n")
            run = subprocess.Popen([sys.executable, str(hook)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env={**environment, **extra})
            run.stdin.write(json.dumps({"session_id": session, "transcript_path": str(path), "cwd": str(cwd), "stop_hook_active": active}))
            run.stdin.close()
            return run

        def said(*words, **options):
            run = start(*words, **options)
            text = run.stdout.read()
            run.stdout.close()
            return json.loads(text)["reason"] if run.wait(timeout=30) == 0 and text else text

        def kept():
            return json.loads((data / "due.json").read_text())

        case("under 25 calls nothing is asked", said("s1", 24) == "")
        text = said("s1", 25)
        case("retro is due at 25 calls, each counted once", text == "Wrap-up signal: retro due, 25 tool calls since the last. Run the wrap-up skill with this sentence before you stop.", text)
        case("retro waits for 100 more", said("s1", 124) == "" and "retro due, 100 tool calls" in said("s1", 125))
        case("a stop the hook caused asks nothing and spends nothing", said("s2", 30, active=True) == "" and "s2" not in kept()["retro"])
        case("an SDK session is never asked", said("s2", 30, entrypoint="sdk-cli") == "")
        case("a folder in no repository is never asked", said("s2", 30, cwd=root) == "")
        case("HOMEWORK_WRAP_UP=off asks nothing", said("s2", 30, HOMEWORK_WRAP_UP="off") == "" and "retro due" in said("s2", 30))

        memory = root / "memory" / repository.name
        memory.mkdir(parents=True)
        (root / "with").mkdir()
        (root / "with/settings.json").write_text(json.dumps({"autoMemoryDirectory": str(memory.parent)}))
        for index, shown in {"- [a](a.md) — you meet a\n": True, "# Index\n\n- a — you meet a; asleep: `git show abc:a.md`\n": True, "# Index\n": False}.items():
            (memory / "MEMORY.md").write_text(index)
            text = subprocess.run([sys.executable, str(HOOK.with_name("print-repository-memory.py"))], input=json.dumps({"cwd": str(repository)}), capture_output=True, text=True,
                                  env={**environment, "CLAUDE_CONFIG_DIR": str(root / "with")}).stdout
            case(f"a start {'shows' if shown else 'leaves out'} the index {index!r}", text.startswith("Memory: ") and (index.strip() in text) == shown, text)

        copy = root / "copy"
        shutil.copytree(HOOK.parents[1], copy, ignore=shutil.ignore_patterns("fixtures", "__pycache__"))
        (copy / "lib/due/garden.py").write_text('def due(stop, kept):\n    kept["seen"] = kept.get("seen", 0) + 1\n    return f"seen {kept[\'seen\']}"\n')
        said("s3", 1, hook=copy / "hooks/signal-wrap-up.py")
        text = said("s3", 1, hook=copy / "hooks/signal-wrap-up.py")
        case("a new source is asked with no other edit, its part kept", "garden due, seen 2." in text, text)

        runs = [start(f"many-{number}", 25) for number in range(AT_ONCE)]
        for run in runs:
            run.stdout.read()
            run.stdout.close()
        codes = [run.wait(timeout=30) for run in runs]
        case("runs at once lose nothing", not any(codes) and all(f"many-{number}" in kept()["retro"] for number in range(AT_ONCE)), kept())
        with open(data / "due.json", encoding="utf-8") as reader:
            before = (data / "due.json").read_text()
            said("later", 25)
            case("a save replaces the file whole", reader.read() == before and (data / "due.json").read_text() != before)
        (data / "due.json").write_text('{"retro": 3}')
        case("a broken part starts again", "retro due" in said("s4", 25))
        (data / "due.json").write_text('{"retro": {"s4": "30"}, "dream": {"since": 5}}')
        case("a value of the wrong type starts only its own part again", "retro due" in said("s4", 25) and kept()["retro"] == {"s4": 25} and kept()["dream"]["since"] == 5)
        (data / "due.json").write_text('{"retro": {"other": 60}}')
        run = start("s7", 25, line="3")
        case("a transcript line that is no entry is passed over", "retro due" in run.stdout.read() and run.wait(timeout=30) == 0 and kept()["retro"] == {"other": 60, "s7": 25}, kept())
        run.stdout.close()
        run = start("s8", 25, line='{"type": "user", "message": 3}')
        case("a stop a source fails on loses no other session's count", run.stdout.read() == "" and run.wait(timeout=30) == 0 and kept()["retro"] == {"other": 60, "s7": 25}, kept())
        run.stdout.close()
        (data / "due.json").write_text(json.dumps({"retro": {f"old-{number}": 25 for number in range(200)}}))
        said("s6", 25)
        case("only the newest 200 sessions are kept", len(kept()["retro"]) == 200 and "s6" in kept()["retro"] and "old-0" not in kept()["retro"])

        tools = root / "tools"
        tools.mkdir()
        (tools / "git").write_text("#!/bin/sh\nexec sleep 60\n")
        (tools / "git").chmod(0o755)
        case("a hung git asks nothing", said("s5", 25, PATH=f"{tools}:{os.environ['PATH']}") == "" and "s5" not in kept()["retro"])

        def answer(*words, **extra):
            run = subprocess.run([sys.executable, str(HOOK), *words], capture_output=True, text=True, env={**environment, **extra})
            return run.returncode, "usage: signal-wrap-up.py" in run.stdout, "usage: signal-wrap-up.py" in run.stderr

        case("--help prints the usage", answer("--help") == (0, True, False))
        case("a wrong call is refused", all(answer(*words) == (2, False, True) for words in (["--no-such"], ["ended", "dream"], ["s1"])))
        case("no data folder is named", answer(CLAUDE_PLUGIN_DATA="")[0] == 1)
    print("PASS" if all(held) else "FAIL")
    return 0 if all(held) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
