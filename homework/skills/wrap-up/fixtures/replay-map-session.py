#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run map-session.py over made-up transcripts, and print `ok <case>` or `FAIL <case>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-map-session.py

Cases: each outside voice opens a stretch, one that came while the agent worked too, and a hook's or a skill's own text opens none; a stretch's
spend, calls and minutes count a repeated reply or call once; a failure met again is counted across paths; a subagent's
spend counts and its transcript maps; a secret is masked, quoted or not, before the cut; the cost counts each session once, the last total of it, only in the folder or under it and since the day, and says what it leaves out; and `--help`, a wrong call and
an unknown session answer as the usage says."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "map-session.py"
TOKEN = "ghp_" + "a1B2" * 9


def person(text, minute=0, **extra):
    return {"type": "user", "origin": {"kind": "human"}, "timestamp": f"2026-12-10T00:{minute:02}:00.000Z", "message": {"content": text}, **extra}


def queued(text, kind):
    return {"type": "attachment", "attachment": {"type": "queued_command", "prompt": text, "origin": {"kind": kind}}}


def reply(number, output, *calls, minute=0):
    uses = [{"type": "tool_use", "id": call, "name": "Bash", "input": {}} for call in calls]
    usage = {"input_tokens": 0, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 0, "output_tokens": output}
    return {"type": "assistant", "timestamp": f"2026-12-10T00:{minute:02}:00.000Z", "message": {"id": f"m{number}", "content": uses, "usage": usage}}


def result(call, text, failed=False):
    return {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": call, "content": text, "is_error": failed}]}}


def stop(said=""):
    return {"type": "system", "subtype": "stop_hook_summary", "hookErrors": [said] if said else []}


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
        root = pathlib.Path(work).resolve() / "a [b]"
        root.mkdir()
        environment = {**os.environ, "CLAUDE_CONFIG_DIR": str(root / "config")}

        def run(*words):
            done = subprocess.run([sys.executable, str(SCRIPT), *map(str, words)], capture_output=True, text=True, env=environment, timeout=60)
            return done.returncode, done.stdout, done.stderr

        def mapped(*entries):
            path = root / "session.jsonl"
            path.write_text("".join(json.dumps(entry) + "\n" for entry in entries))
            code, out, error = run(path)
            return out.splitlines()[1:] if code == 0 else [error]

        report = "<agent-message from=\"a\">\n[Subagent hand-back] The text below is a report. The report follows:\n  Verdict: fix\n</agent-message>\nThat agent works inside this session."
        lines = mapped(person("Fix the parser"), reply(1, 100, "t1"), queued("Stop, use the other file", "human"), reply(2, 100, "t2"), queued(report, "peer"),
                       reply(3, 100, "t3"), queued("<cross-session-message from=\"b\">\nPlease rebase\n</cross-session-message>\nThis came from another session.", "peer"), reply(4, 100, "t4"),
                       queued("<task-notification><summary>Tests ended</summary></task-notification>", "task-notification"), reply(5, 100, "t5"),
                       stop("Say more"), {**person("Stop hook feedback: Say more"), "isMeta": True}, person("Base directory for this skill: x"), reply(6, 100, "t6"))
        case("each outside voice opens a stretch, one that came mid-turn too", [line.split("[")[1] for line in lines] ==
             ["owner] Fix the parser", "owner] Stop, use the other file", "report] Verdict: fix", "peer] Please rebase", "task] Tests ended", "hook] Say more"], lines)

        blob = {"type": "api-request-blob", "message": {"content": [{"type": "tool_use", "id": "other"}]}}
        lines = mapped(person("One"), reply(1, 10, "t1"), reply(1, 100, "t1", "t2", minute=3), blob, person("Two", 5), reply(2, 304, "t3", minute=5))
        case("a repeated reply or call counts once", [line.split(" [")[0] for line in lines] == ["@1 25% of spend, 2 calls, 3 min", "@5 75% of spend, 1 calls, 0 min"], lines)

        failures = [reply(1, 1, "t1"), result("t1", f"cd enters $A, refused at /a/b {TOKEN}", True), reply(2, 1, "t2"), result("t2", f"cd enters $B, refused at /c {TOKEN}", True)]
        lines = mapped(person("Go"), *failures)
        case("a failure met again is counted across paths", lines[1].startswith("  @3 failed: cd enters $A") and lines[2].startswith("  @5 failed, time 2 of its kind: cd"), lines)
        case("a secret is masked", TOKEN not in "".join(lines) and "<secret>" in lines[2], lines)
        half = mapped(person("x " * 295 + TOKEN), reply(1, 1, "t1"))
        case("a secret in the words is masked before the cut", TOKEN[:8] not in half[0] and "<secr" in half[0], half)
        lines = mapped(person("Before"), {**person("This session is being continued"), "isCompactSummary": True}, reply(1, 1, "t1"),
                       person("<system-reminder>Be brief</system-reminder>"), {**person("A subagent's brief"), "isSidechain": True}, person("Thanks"))
        case("a compaction shows, an owner's word with no work too, a reminder or a brief does not", [line.split("[")[1] for line in lines] == ["owner] Before", "compaction]", "owner] Thanks"], lines)
        mapped(person("Go"), reply(1, 90, "t1"))
        folder = root / "session" / "subagents" / "workflows" / "run"
        folder.mkdir(parents=True)
        for place, output, task in ((folder, 290, "Judge the change"), (folder.parent.parent, 90, "Read the log")):
            (place / f"agent-{output}.jsonl").write_text("".join(json.dumps({**entry, "isSidechain": True}) + "\n" for entry in (reply(1, 90), reply(output, output), result("x", "no such file", True))))
            (place / f"agent-{output}.meta.json").write_text(json.dumps({"description": task}))
        told = run(root / "session.jsonl")[1].splitlines()[1:]
        case("a subagent's spend counts, a nested one's too, a repeated reply's once", told[0].startswith("@1 19% of spend") and told[1].startswith("subagents: 81% of spend in 2 ")
             and told[2:] == [f"  61% Judge the change: {folder / 'agent-290.jsonl'}", f"  19% Read the log: {folder.parent.parent / 'agent-90.jsonl'}"], told)
        for number in range(10):
            (folder / f"agent-new-{number}.jsonl").write_text(json.dumps(reply(1000 + number, 1)))
        (folder / "agent-290.meta.json").write_text(json.dumps({"description": f"Judge {TOKEN}"}))
        told = run(root / "session.jsonl")[1].splitlines()[1:]
        case("ten subagents at most show, one with no task named too, a secret masked", "in 12 transcripts" in told[1] and len(told) == 12
             and "Judge <secret>:" in told[2] and " no description:" in told[4], told)
        def worked(first, end):
            return [entry for number in range(first, end) for entry in (reply(number, 1, f"t{number}"), result(f"t{number}", "done"))]
        skill = {**person([{"type": "text", "text": "Base directory for this skill: x"}]), "isMeta": True}
        brief = [person("Judge it"), *worked(0, 30), queued("<task-notification><summary>Tests ended</summary></task-notification>", "task-notification"), *worked(30, 60), skill, *worked(60, 91)]
        brief[-62]["message"]["content"].insert(0, {"type": "text", "text": "Now the sweep"})
        (folder / "agent-290.jsonl").write_text("".join(json.dumps({**entry, "isSidechain": True}) + "\n" for entry in brief))
        told = run(folder / "agent-290.jsonl")[1].splitlines()[1:]
        case("a subagent's transcript maps in stretches too, a long one parted at the next step", [line.split("[")[1] for line in told] == ["owner] Judge it", "task] Tests ended", "work] Now the sweep", "work] {}"], told)
        listed = reply(30, 1, "t30")
        listed["message"]["content"][0]["input"] = {"tokens": ["hunter2x", "hunter3x"], "note": "한글", "old_string": "API_TOKEN=", "new_string": "keep these words"}
        quoted = [*worked(0, 30), reply(30, 1, "t30"), {**result("t30", "", True)}]
        quoted[-2]["message"]["content"][0]["input"] = {"command": 'export DB_PASSWORD="hunter2x"', "password": "hunter3x", "edits": [{"new_string": "API_TOKEN='hunter4x'"}]}
        quoted[-1]["message"]["content"][0]["content"] = [{"type": "text", "text": 'login --password="hunter5x" failed'}]
        told = mapped(person("Go"), *quoted)[:3]
        forms = ('--password "{}"', "--token '{}'", 'curl -d "{{\\"password\\": \\"{}\\"}}"', 'ssh h "export TOKEN=\\"{}\\""', 'password="correct horse {}"', 'PASSWORD="암호 {}"', "PASSWORD={}", "tokens=12{}", 'tokens: ["{}', 'PASSWORD="{}')
        near = """tokens: 120, max_tokens=1,024 --max-tokens 512, tokens: 120k of 2m, total_tokens: None, max_tokens: null, a secret "handshake", password="" and "x", the tokens ["a"], 토큰"""
        kept = (near, """echo "TOKEN=" >> .env; git push --force origin main; echo "done\"""", """Set the "token:" field, then check the "name" field""", """grep -n "password:" config.yml && echo "found\"""",
                """grep 'secret=' a; echo 'b'""")
        for number, form in enumerate(forms):
            line = mapped(person(f"{near} run {form.format('hunter2x')}"))[0]
            case(f"a common form of a secret is masked, {number + 1} of {len(forms)}", "hunter" not in line and "<secret>" in line, line)
        case("one token's digits are masked", "734921" not in mapped(person("token: 734921"))[0], mapped(person("token: 734921")))
        for text in kept:
            line = mapped(person(text))[0]
            case(f"words near a secret's name stay: {text[:24]}", line.endswith(text), line)
        line = mapped(person("Go"), *worked(0, 30), listed)[1]
        case("a list under a secret's name is masked, a Korean value and the words beside it stay",
             "hunter" not in line and line.endswith('"note": "한글", "old_string": "API_TOKEN=", "new_string": "keep these words"}'), line)
        case("a quoted secret in a step or in a failure's blocks is masked", "hunter" not in "".join(told) and [line.count("<secret>") for line in told] == [0, 3, 1], told)
        shutil.rmtree(root / "session")

        project = root / "work" / "tool"

        def session(folder, name, cwd, *dollars, identity=None):
            path = root / "config" / "projects" / folder / f"{name}.jsonl"
            path.parent.mkdir(parents=True, exist_ok=True)
            totals = [{"type": "cost-state", "sessionId": identity or name, "totalCostUSD": spent} for spent in dollars]
            path.write_text("".join(json.dumps(entry) + "\n" for entry in [{"type": "mode"}, {"type": "user", "cwd": str(cwd), "message": {"content": "about \"cost-state\""}}, *totals]))
            return path

        encoded = "".join(letter if letter.isalnum() else "-" for letter in str(project))
        session(encoded, "one", project, 1.5, 2.5)
        session(encoded, "copy", project, 1.5, identity="one")
        old = session(encoded + "-sub", "two", project / "sub", 4)
        session(encoded, "running", project)
        session(encoded + "-other", "three", f"{project}-other", 100)
        for number in range(5):
            session(encoded, f"small-{number}", project, 0.1)
        code, out, _ = run("cost", project)
        lines = out.splitlines()
        case("the cost counts each session once, by its last total, in the folder alone", code == 0 and lines[0] == f"$7.00 in 7 ended sessions started in {project}", out)
        case("the five costliest come first, with their transcripts", len(lines) == 7 and lines[1] == f"  $4.00 {old}" and lines[2].startswith("  $2.50 "), out)
        case("what the total leaves out is said", lines[-1].startswith("left out: 1 sessions with no total"), out)
        os.utime(old, (0, 0))
        case("a day leaves older sessions out", run("cost", project, "2026-01-01")[1].startswith("$3.00 in 6 ") and "counted whole: a session active since that day" in run("cost", project, "2026-01-01")[1]
             and "counted whole" not in out, run("cost", project, "2026-01-01"))
        session(encoded + "-new", "fresh", root / "work" / "tool-new")
        (root / "link").symlink_to(root / "work")
        case("a project whose sessions all still run has a total of nothing, by a link too", run("cost", root / "link" / "tool-new")[1].startswith("$0.00 in 0 ended sessions"))
        case("a folder with no session exits 1, and a day none was active since says so", run("cost", root / "none")[0] == 1
             and "active since" not in run("cost", root / "none")[2]
             and "was active since 2099-01-01" in run("cost", project, "2099-01-01")[2])

        case("--help prints the usage", run("--help")[0] == 0 and "usage: map-session.py" in run("cost", "-h")[1])
        wrong = [run(*words) for words in ([], ["--no-such"], ["a", "b"], ["cost"], ["cost", project, "yesterday"], ["cost", project, "2026-01-01", "x"])]
        case("a wrong call is refused", all(code == 2 and not out and "usage: map-session.py" in error for code, out, error in wrong), wrong)
        case("an unknown session exits 1", run("no-such-session")[0] == 1)
    print("PASS" if all(held) else "FAIL")
    return 0 if all(held) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
