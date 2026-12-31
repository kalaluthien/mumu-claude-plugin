#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check that a decision by the owner is accepted for words they typed in another session, and for no others, on a scratch git board with a manager that decides, the manager of another project,
under a stand-in `claude`, each with a transcript; print `ok <case>` or `fail <case>: <what it saw>` per case, then `PASS owner elsewhere` or `FAIL owner elsewhere`, and exit 1 on any failure:
- `by-worker`: so do words typed in a worker's session;
- `by-name`, `by-id`, `queued`, `picked`: words typed there, while a turn ran too, or picked in a dialog there, record an owner decision that keeps the session's id as a field and in its text;
- `newest`: of two sessions of the name that both hold the words, the one that wrote last is kept;
- `earlier-session`: so do words typed in an earlier session of the same name, the record keeping that one's id;
- `unnamed`: without `--typed-in` the same words exit 2, the refusal naming the option;
- `two-parts`, `one-part-unsaid`: a prompt and a pick with an empty line between are two quotes, the pick with its option's description, and one the owner never said refuses both;
- `own-words`: words typed in the deciding session alone, named as typed there, exit 2;
- `sent-<kind>`: the words of a peer's message, a subagent's, a hook's, a notification's and a kick-off there exit 2, as do an option not picked and words said by the agent there;
- `one-shot`, `one-shot-pick`, `unmarked`: a prompt and a pick a `claude -p` wrote into that transcript, and a row that does not say what wrote it, exit 2;
- `subagent-file`, `glob`, `unknown`: a path to a subagent's transcript, a pattern and a name no session has, in place of a session, exit 2;
- `no-team`: words a person typed in a session kept under no team name, one that only ends as a worker's among them, or under none, named by its id, exit 2;
- `not-owner`, `raw-not-owner`, `raw-report`: a decision of the manager's own that names a session exits 2, by the script and by the board module, as does a report by that;
- `raw`: a write by the board module that names the session yet quotes words nobody typed there is refused;
- `alone`: `--typed-in` without `--owner-said` exits 2.
Each refusal leaves the board as it was.

usage: replay-owner-elsewhere.py"""
import json
import os
import pathlib
import re
import sys

SKILL = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SKILL.parents[1] / "lib"))
import replay_probe  # noqa: E402

USE = SKILL / "scripts" / "use-board.py"
LIB = SKILL.parents[1] / "lib"
REF = "refs/teamwork-blackboard"
TYPED, QUEUED, PICKED, EARLIER, OWN, BOTH = "keep the page 390 px wide", "only one turn at a time", "measure first", "never two at once", "typed to the decider alone", "said in both sessions"


def human(text, **fields):
    return {"type": "user", "entrypoint": "cli", "origin": {"kind": "human"}, "message": {"role": "user", "content": text}, **fields}


def dialog(number, picked, **fields):
    """The rows of an AskUserQuestion dialog in which a person picked PICKED, not the option beside it."""
    asks = {"questions": [{"question": "Which first?", "options": [{"label": picked, "description": f"it means {picked}"}, {"label": f"not {picked}", "description": "it means no"}]}]}
    return [{"type": "assistant", "entrypoint": "cli", "message": {"role": "assistant", "content": [{"type": "tool_use", "id": f"ask-{number}", "name": "AskUserQuestion", "input": asks}]}, **fields},
            {"type": "user", "entrypoint": "cli", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"ask-{number}", "content": picked}]},
             "toolUseResult": {**asks, "answers": {"Which first?": picked}}, **fields}]


# the words of each row that is not the owner's, by case
OTHERS = {"sent-peer": ("a peer says yes", [human("a peer says yes", origin={"kind": "peer"})]),
          "sent-subagent": ("a subagent says yes", [human("<agent-message>a subagent says yes</agent-message>", origin={"kind": "peer"})]),
          "sent-hook": ("a hook says yes", [{"type": "attachment", "entrypoint": "cli", "attachment": {"type": "hook_additional_context", "content": ["a hook says yes"]}}]),
          "sent-notification": ("a notification says yes", [human("a notification says yes", origin={"kind": "task-notification"})]),
          "sent-kickoff": ("start the probe tonight", [human("Run the teamwork:kick-off skill with these arguments: start the probe tonight")]),
          "sent-unpicked": (f"not {PICKED}", []),
          "sent-agent": ("the owner agreed to it", [{"type": "assistant", "entrypoint": "cli", "message": {"role": "assistant", "content": [{"type": "text", "text": "the owner agreed to it"}]}}]),
          "one-shot": ("a script says yes", [human("a script says yes", entrypoint="sdk-cli")]),
          "one-shot-pick": ("a script picks this", dialog(2, "a script picks this", entrypoint="sdk-cli")),
          "unmarked": ("nobody says who", [{key: value for key, value in human("nobody says who").items() if key != "entrypoint"}])}


def main():
    replay_probe.no_words(__doc__)
    with replay_probe.scratch("owner-elsewhere-") as work:
        return replay(replay_probe.Sandbox(work), work)


def replay(box, work):
    cases = replay_probe.Cases("owner elsewhere")
    manager, other, earlier = box.session("probe-manager", OWN), box.session("other-manager"), box.session("other-manager-before")
    there, before = other["CLAUDE_CODE_SESSION_ID"], earlier["CLAUDE_CODE_SESSION_ID"]
    projects, names = box.config / "projects" / "sandbox", box.config / "teamwork" / "session-names"
    names.mkdir(parents=True, exist_ok=True)
    queued = {"type": "attachment", "entrypoint": "cli", "attachment": {"type": "queued_command", "prompt": QUEUED, "origin": {"kind": "human"}, "commandMode": "prompt", "humanTurn": True}}
    for session_id, rows in ((there, [human(TYPED), human(BOTH), queued, *dialog(1, PICKED), "no object", *(row for _, rows in OTHERS.values() for row in rows)]), (before, [human(EARLIER), human(BOTH)])):
        (projects / f"{session_id}.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
        (names / f"{session_id}.json").write_text(json.dumps({"name": "other-manager"}))
        os.utime(projects / f"{session_id}.jsonl", (when := 2_000_000_000 if session_id == there else 1_000_000_000, when))
    loose, unkept, close, hand = [box.session(name) for name in ("other-helper", "other-unkept", "Other-worker", "other-worker")]
    for session in loose, unkept, close, hand:
        (projects / f"{session['CLAUDE_CODE_SESSION_ID']}.jsonl").write_text(json.dumps(human(TYPED)) + "\n")
    for name, session in (("other-helper", loose), ("Other-worker", close), ("other-worker", hand)):
        (names / f"{session['CLAUDE_CODE_SESSION_ID']}.json").write_text(json.dumps({"name": name}))
    nested = projects / there / "subagents" / "agent-1.jsonl"
    nested.parent.mkdir(parents=True)
    nested.write_text(json.dumps(human("a brief says yes")) + "\n")

    def use(*argv):
        return box.python(USE, *map(str, argv), **manager)

    def ref():
        return box.store("rev-parse", "-q", "--verify", REF).strip()

    def decide(words, *argv):
        return use("decide", task, "--decision", "do as the owner said.", "--by", "owner", "--owner-said", replay_probe.write_text(work, "said.txt", words + "\n"), *argv)

    def refused(case, why, run):
        held = ref()
        done = run()
        cases.step(case, done.returncode != 0 and why in done.stderr and ref() == held, f"exit {done.returncode}, board moved {ref() != held}: {done.stderr}")

    filed = use("file", "--title", "Probe the owner's words", "--body", replay_probe.write_text(work, "body.md", replay_probe.BODY))
    if filed.returncode:
        return replay_probe.fail(f"the task was not filed: {filed.stderr}")
    task = filed.stdout.strip().rsplit("/", 1)[-1]
    for case, words, called, kept in (("by-name", TYPED, "other-manager", there), ("by-id", TYPED, there, there), ("queued", QUEUED, "other-manager", there), ("picked", PICKED, "other-manager", there),
                                      ("newest", BOTH, "other-manager", there), ("two-parts", f"{TYPED}\n\n{PICKED}", "other-manager", there), ("by-worker", TYPED, "other-worker", hand["CLAUDE_CODE_SESSION_ID"]), ("earlier-session", EARLIER, "other-manager", before)):
        done = decide(words, "--typed-in", called)
        paths = [path for path in box.store("ls-tree", "-r", "--name-only", REF).split() if re.search(rf"(^|/){task}/comments/\d+\.json$", path)] if done.returncode == 0 else []
        stored = json.loads(box.store("show", f"{REF}:{max(paths)}")) if paths else {}
        cases.step(case, stored.get("by") == "owner" and stored.get("typed_in") == kept and "\n> " + words.replace("\n\n", "\n\n> ") + "\n" in stored["text"] and f"Typed in the session {kept}" in stored["text"]
                   and (f'"{PICKED}", said: it means {PICKED}\n' in stored["text"]) == (PICKED in words) and "it means no" not in stored["text"], f"exit {done.returncode} {done.stderr}; stored {stored}")
    unsaid = "no words the owner typed or picked in"
    refused("unnamed", "--typed-in <its name or id>", lambda: decide(TYPED))
    refused("one-part-unsaid", "an empty line between the words of two prompts or picks", lambda: decide(f"{TYPED}\n\na peer says yes", "--typed-in", "other-manager"))
    refused("own-words", f"{unsaid} the session {there}", lambda: decide(OWN, "--typed-in", there))
    for case, (words, _) in OTHERS.items():
        refused(case, unsaid, lambda: decide(words, "--typed-in", "other-manager"))
    refused("subagent-file", unsaid, lambda: decide("a brief says yes", "--typed-in", f"{there}/subagents/agent-1"))
    refused("glob", unsaid, lambda: decide(TYPED, "--typed-in", "*"))
    refused("unknown", unsaid, lambda: decide(TYPED, "--typed-in", "nobody-manager"))
    for session in loose, unkept, close:
        refused("no-team", "where only a manager or a worker counts", lambda: decide(TYPED, "--typed-in", session["CLAUDE_CODE_SESSION_ID"]))
    only = "only a decision by the owner names the session"
    refused("not-owner", only, lambda: use("decide", task, "--decision", "do it.", "--by", "probe-manager", "--owner-said", work / "said.txt", "--typed-in", there))
    own = f"import board; board.comment({task}, 'ANSWER: do it.', {{'decision': 'do it.', 'by': 'probe-manager', 'typed_in': '{there}'}})"
    refused("raw-not-owner", only, lambda: box.run([sys.executable, "-c", own], PYTHONPATH=str(LIB), **manager))
    note = f"import board; board.comment({task}, 'REPORTED: it is done.', {{'typed_in': '{there}'}})"
    refused("raw-report", only, lambda: box.run([sys.executable, "-c", note], PYTHONPATH=str(LIB), **manager))
    raw = f"import board; board.comment({task}, 'ANSWER: do it.\\n\\n> a peer says yes\\n', {{'decision': 'do it.', 'by': 'owner', 'typed_in': '{there}'}})"
    refused("raw", unsaid, lambda: box.run([sys.executable, "-c", raw], PYTHONPATH=str(LIB), **manager))
    refused("alone", "goes only with that", lambda: use("decide", task, "--decision", "do it.", "--typed-in", there))
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main())
