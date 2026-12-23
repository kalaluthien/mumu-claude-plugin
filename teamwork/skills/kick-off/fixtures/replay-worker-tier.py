#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Record a task's tier and start workers on it against a fake herdr, and print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS`, or `FAIL` and exit 1:
- `unrecorded`: a worker on a task whose record gives no tier is refused before any herdr call, with the test's question and the `decide` call that answers it, and so is one on a task the board lacks;
- `recorded`: each tier starts on its model of `TIERS`, with that model named or none; the newest record counts, one without a tier changes nothing, and a url of a comment names the same task;
- `other-model`: a model above or below the recorded tier's is refused, naming the record;
- `reason`: `decide` refuses a tier it does not know, no reason, one too short, and a clear tier whose reason names no file, each with the question, and several tasks at once, posting nothing;
- `one-up`: a harder tier is taken one step at a time, an easier one at once, and the swapped worker starts on the new one;
- `others`: a manager starts with no model named, and a worker that ended is brought back on the model it ran at though its task has no tier.

usage: replay-worker-tier.py"""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "lib"))
import policy  # noqa: E402
import replay_probe  # noqa: E402

SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
QUESTION = "can you name every file it changes and the check that proves it"
CLEAR = "lib/probe.py and its runner are named, nothing is left"
UNSURE = "the form of the record is not settled"


class Board:
    def __init__(self, work):
        self.box = replay_probe.Sandbox(work)

    def use(self, *argv):
        return self.box.python(SCRIPTS / "use-board.py", *argv, claude=["--name", "x-manager"])

    def file(self, title):
        body = replay_probe.write_text(self.box.work, "body.md", replay_probe.BODY)
        return self.use("file", "--title", title, "--body", body).stdout.strip().rsplit("/", 1)[-1].removesuffix(".json")

    def tier(self, number, said, *more):
        return self.use("decide", number, *more, "--decision", "a worker takes this", "--tier", said)

    def start(self, name, number, *options, suffix=""):
        """(the finished start, the model it launched or None)"""
        self.box.herdr([replay_probe.agent("x-manager", 2)])
        self.box.calls.unlink(missing_ok=True)
        worker = name.endswith("-worker")
        url = f"git+file:///repository/.git/refs/teamwork-blackboard/teamwork/{number}{suffix}"
        done = self.box.run([SCRIPTS / "use-session.py", "start", name, self.box.worktree(name) if worker else self.box.repository,
                             f"worker {name} manager x-manager {url}" if worker else "new", "--effort", "low", *options], TEAMWORK_START_SESSION_TIMEOUT="3")
        words = [word for call in self.box.herdr_calls() if call[:2] == ["agent", "start"] for word in call]
        return done, words[words.index("--model") + 1] if "--model" in words else None


def check(board, cases):
    bare = board.file("Probe a task with no tier")
    refused, launched = board.start("a-worker", bare, "--model", "opus")
    quiet = not board.box.herdr_calls()
    lacking, never = board.start("a-worker", 99)
    cases.step("unrecorded", refused.returncode == 2 and quiet and not launched and QUESTION in refused.stderr and f"use-board.py decide {bare} " in refused.stderr and "--holders a-worker --tier" in refused.stderr
               and lacking.returncode == 2 and not never and "holds no task #99" in lacking.stderr, (refused.stderr, lacking.returncode, lacking.stderr, never))

    seen, wrong = {}, {}
    for tier, model in policy.TIERS.items():
        number = board.file(f"Probe the tier {tier}")
        board.tier(number, f"{tier}: {CLEAR}")
        url = board.use("decide", number, "--decision", "go on as planned").stdout.strip()
        seen[tier] = [board.start("a-worker", number)[1], board.start("a-worker", number, "--model", model)[1], board.start("a-worker", number, suffix="#" + url.rsplit("#", 1)[-1])[1]]
        for other in set(policy.TIERS.values()) - {model}:
            done, launched = board.start("a-worker", number, "--model", other)
            if done.returncode != 2 or launched or f"{tier}: {CLEAR}" not in done.stderr or f"not {other}" not in done.stderr:
                wrong[tier, other] = done
    cases.step("recorded", seen == {tier: [model] * 3 for tier, model in policy.TIERS.items()}, seen)
    cases.step("other-model", not wrong, wrong)

    before = board.use("read", bare).stdout
    said = [board.tier(bare, text) for text in ("huge: " + CLEAR, "deep", "deep: not sure", "mid: all of it is plain, e.g. trivial", "light: every part of it is plain")]
    several = board.tier(bare, f"mid: {CLEAR}", number)
    missing = board.tier(99, f"mid: {CLEAR}")
    cases.step("reason", missing.returncode == 1 and "no task #99" in missing.stderr and all(done.returncode == 2 and QUESTION in done.stderr for done in said) and several.returncode == 2 and board.use("read", bare).stdout == before, (said, several, missing))

    first, two, one = board.tier(bare, f"light: {CLEAR}"), board.tier(bare, f"deep: {UNSURE}"), board.tier(bare, f"mid: {CLEAR}")
    swapped, up = board.tier(bare, f"deep: {UNSURE}"), board.start("a-opus-worker", bare)[1]
    down = board.tier(bare, f"light: {CLEAR}")
    cases.step("one-up", two.returncode == 2 and "one tier at a time" in two.stderr and not any(done.returncode for done in (first, one, swapped, down)) and up == policy.TIERS["deep"], (first, two, one, swapped, up, down))

    done, launched = board.start("new-manager", None)
    held = board.file("Probe a restored worker")
    board.use("hold", held, "--holders", "gone-worker")
    rows = [{"type": "user", "cwd": str(board.box.worktree("gone-worker")), "message": {"role": "user", "content": "Run the teamwork:kick-off skill with these arguments: worker gone-worker manager x-manager git+file:///x/1"}},
            {"type": "assistant", "effort": "medium", "message": {"model": "claude-it-ran-at", "content": []}}]
    (folder := board.box.config / "projects" / "gone").mkdir(parents=True)
    replay_probe.write_text(folder, "gone-id.jsonl", "".join(json.dumps(row) + "\n" for row in rows))
    (names := board.box.config / "teamwork" / "session-names").mkdir(parents=True, exist_ok=True)
    replay_probe.write_text(names, "gone-id.json", json.dumps({"name": "gone-worker"}))
    board.box.herdr([replay_probe.agent("x-manager", 2, cwd=str(board.box.repository))])
    board.box.calls.unlink(missing_ok=True)
    back = board.box.run([SCRIPTS / "use-session.py", "restore", "gone-worker"], TEAMWORK_START_SESSION_TIMEOUT="3")
    words = [word for call in board.box.herdr_calls() if call[:2] == ["agent", "start"] for word in call]
    cases.step("others", done.returncode == 0 and launched == policy.MANAGER[0] and "claude-it-ran-at" in words, (back.stdout, back.stderr, done.stderr, words))


def main(args):
    if args:
        replay_probe.refuse_call(__doc__, replay_probe.misfit(args))
    cases = replay_probe.Cases()
    with replay_probe.scratch("worker-tier-") as work:
        check(Board(work), cases)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
