#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay the team in varied scenarios, each in a scratch repository with a git board and the fake herdr `fake-herdr/herdr`, each run under a stand-in `claude` started
as the session its pane holds; print `ok <scenario>` or `fail <scenario>: <the output that failed>` per scenario, then `PASS` or `FAIL`, and exit 1
on any failure.

With no scenario named, each runs at once as a call of its own, since each keeps its own scratch repository, and the longest alone sets the wall time; then it
prints each failing scenario's last lines and `FAIL <scenario>`, then `PASS` or `FAIL`.

usage: replay-team-scenarios.py [--only <scenario>,...] [--verbose]
`--verbose` also prints each run's output."""
import json
import pathlib
import re
import shlex
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
ADAPTERS = ROOT / "skills" / "kick-off" / "references" / "adapters"
TELL = ADAPTERS / "message-herdr" / "scripts" / "tell-session.py"
RENAME = ADAPTERS / "session-herdr" / "scripts" / "rename-session.py"
agent = replay_probe.agent
VERBOSE = False


def run(box, argv, pane=None, seconds=120, **options):
    """(exit code, stdout and stderr) of ARGV run in BOX from PANE; None for a run past SECONDS."""
    done = box.run(argv, pane, timeout=seconds, **options)
    if VERBOSE:
        print(f"$ {' '.join(map(str, argv))}\n{done.stdout}{done.stderr}", file=sys.stderr)
    return done.returncode, done.stdout + done.stderr


def hook(box, pane, event, **options):
    code, out = run(box, [replay_probe.ROUTER], pane, input=json.dumps(event), **options)
    try:
        output = json.loads(out)
    except ValueError:
        return out
    return (output.get("hookSpecificOutput") or {}).get("additionalContext") or (output.get("hookSpecificOutput") or {}).get("permissionDecisionReason") \
        or output.get("reason") or out


def heartbeat(box, pane):
    """The lines the monitor prints in PANE over two polls."""
    return run(box, [ROOT / "monitors" / "print-team-gaps.py", "--polls", "2"], pane, seconds=60, TEAMWORK_MONITOR_POLL="0.2")[1]


def tell(box, name, note=None):
    return run(box, [TELL, name, note or replay_probe.write_text(box.work, "note.md", "hi")], TEAMWORK_TELL_SESSION_TIMEOUT="5")


def start(box, pane, name, args, *flags):
    return run(box, [SCRIPTS / "start-session.py", name, box.repository, args, "--model", "haiku", "--effort", "low", *flags], pane, seconds=30)


def listed(box, name):
    return next((each for each in box.herdr_state()["agents"] if each["name"] == name), {})


def workspaces(box):
    return {tab["workspace_id"] for tab in box.herdr_state()["tabs"]}


def tabs(box):
    return len(box.herdr_state()["tabs"])


def lines_about(text, name):
    return [line for line in text.splitlines() if re.search(rf"(^|\s){re.escape(name)}(:|\s)", line)]


TEAM = (agent("teamwork-manager", 1, "idle"), agent("protocol-split-worker", 2, "idle"), agent("fixture-asking-worker", 3, "idle"))


def git_team(box):
    """A manager with two workers on a git board: its start and heartbeat name the idle worker once, with what it holds, and the asking one by its `answer` line; a worker with an open goal is stopped once."""
    box.herdr(TEAM)

    def use(*argv):
        return box.python(SCRIPTS / "use-board.py", *argv, pane="w1:p1").stdout.strip()

    def filed(title):
        return int(use("file", "--title", title, "--body", replay_probe.write_text(box.work, "body.md", "Probe the team.\n")).rsplit("/", 1)[1])

    first, asked, held_one, held_two = (filed(f"Probe the team's {word} task") for word in ("first", "asked", "held", "other"))
    for number, name in ((asked, "fixture-asking-worker"), (held_one, "protocol-split-worker"), (held_two, "protocol-split-worker")):
        use("hold", number, "--holders", name)
    use("comment", asked, "--blocked", "may the probe run")
    began = hook(box, "w1:p1", {"hook_event_name": "SessionStart", "session_id": ""})
    stop = hook(box, "w1:p2", {"hook_event_name": "Stop", "stop_hook_active": False, "transcript_path": ""})
    beat = heartbeat(box, "w1:p1")
    held = f"holds #{held_two} #{held_one}"
    for out in (began, beat):
        # the asking worker waits on its manager, so its line is the manager's `answer`, not an `idle`
        if [line.split(":")[0] for line in lines_about(out, "protocol-split-worker")] != ["idle protocol-split-worker"] or held not in out \
                or lines_about(out, "idle fixture-asking-worker") or not any(line.startswith(f"answer #{asked}:") for line in out.splitlines()):
            return False, out
    return "Your goal still waits on you" in stop and f"#{held_one}" in stop, "\n".join([began, stop, beat])


def herdr_receiver(box, status_now, expect_code, expect):
    """A non-Claude receiver in STATUS_NOW told by tell-session.py."""
    box.herdr([agent("protocol-split-worker", 1, "working"), agent("receiver-codex", 2, status_now)])
    code, out = tell(box, "receiver-codex")
    return code == expect_code and re.search(expect, out) is not None, out


def tell_claude(box):
    """A Claude receiver, idle or working, told by tell-session.py with a text file or with a second argument that is no file: refused within 2 s, naming SendMessage, and never prompted."""
    box.herdr([agent("protocol-split-worker", 1, "working"), agent("idle-worker", 2, "idle"), agent("busy-worker", 3, "working")])
    outs = []
    for name, before in (("idle-worker", "idle"), ("busy-worker", "working")):
        for note in (None, "not a file"):
            started = time.time()
            code, out = tell(box, name, note)
            outs.append(out)
            if code != 1 or time.time() - started > 2 or "SendMessage" not in out or listed(box, name)["agent_status"] != before:
                return False, "\n".join(outs)
    return True, "\n".join(outs)


def send_failed(box):
    """A send herdr refuses says why, and nothing reaches the receiver."""
    box.herdr([agent("protocol-split-worker", 1, "working"), agent("refuse-codex", 2, "idle")])
    code, out = tell(box, "refuse-codex")
    return code == 1 and "not delivered to refuse-codex: agent_pane_closed" in out and listed(box, "refuse-codex")["agent_status"] == "idle", out


def monitor_restart(box):
    """The heartbeat stopped and started again names each gap it named before, none lost and none twice."""
    box.herdr(TEAM)
    first, second = (heartbeat(box, "w1:p1").splitlines() for _ in range(2))
    return bool(first) and sorted(first) == sorted(second) and len(set(first)) == len(first), "\n".join(first + ["-- restart --"] + second)


def two_managers(box):
    """Two managers of two projects in one workspace: neither is told to close the other, each is told to move to a workspace of its own,
    and a successor misnamed is refused."""
    box.herdr([*TEAM, agent("other-manager", 4, "idle"), agent("other-task-worker", 5, "idle")])
    outs = {pane: hook(box, pane, {"hook_event_name": "SessionStart", "session_id": ""}) for pane in ("w1:p1", "w1:p4")}
    ok = all([line.split(":")[0] for line in lines_about(output, other)] == ["shared workspace"] and f"`start` `{me}-next` with `succeed {me}`" in output for output, me, other in
             ((outs["w1:p1"], "teamwork-manager", "other-manager"), (outs["w1:p4"], "other-manager", "teamwork-manager")))
    code, out = start(box, "w1:p1", "third-manager", "succeed teamwork-manager")
    return ok and code == 1 and "not named teamwork-manager-next" in out, "\n".join([*outs.values(), out])


def worker_placement(box):
    """A worker and a sentinel started from a pane in another workspace land in their manager's; one naming a manager not live
    is refused with nothing opened, and no placement flag is taken."""
    box.herdr([*TEAM, agent("other-task-worker", 1, "idle", "w2")])
    before = workspaces(box)
    outs = [start(box, "w2:p1", "place-task-worker", "worker place-task-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1"),
            start(box, "w2:p1", "place-duty-sentinel", "sentinel place-duty-sentinel manager teamwork-manager x")]
    tabs_before = tabs(box)
    refused = [start(box, "w1:p1", "lost-task-worker", "worker lost-task-worker manager gone-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1"),
               *(start(box, "w1:p1", "flag-task-worker", "worker flag-task-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1", *flags)
                 for flags in (["--team"], ["--beside", "teamwork-manager"]))]
    ok = all(code == 0 for code, _ in outs) and listed(box, "place-task-worker").get("workspace_id") == listed(box, "place-duty-sentinel").get("workspace_id") == "w1" \
        and workspaces(box) == before and tabs(box) == tabs_before \
        and refused[0][0] == 1 and "gone-manager is not live" in refused[0][1] and all(code == 2 for code, _ in refused[1:])
    return ok, "\n".join(out for _, out in outs + refused)


def worker_workspace(box):
    """A name ending in one role whose kick-off arguments name another is refused with nothing opened, since a worker or sentinel
    read as a manager would get a workspace of its own outside its team."""
    box.herdr(TEAM)
    before, tabs_before = workspaces(box), tabs(box)
    refused = [start(box, "w1:p1", "stray-task-worker", "manager stray-task-worker"),
               start(box, "w1:p1", "stray-duty-sentinel", "teamwork-manager"),
               start(box, "w1:p1", "stray-other-manager", "worker stray-other-manager manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1")]
    ok = all(code == 2 and "kick-off arguments start a" in out for code, out in refused) and workspaces(box) == before and tabs(box) == tabs_before
    return ok, "\n".join(out for _, out in refused)


def role_names(box):
    """A session starts only under a name ending in a role suffix, however long its stem; any other name is refused with the allowed forms
    named and nothing opened, since the heartbeat lists a session by that suffix."""
    box.herdr(TEAM)
    long_stem = "x" * 40
    allowed = [start(box, "w1:p1", f"{long_stem}-worker", f"worker {long_stem}-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1"),
               start(box, "w1:p1", "duty-sentinel", "sentinel duty-sentinel manager teamwork-manager x"),
               start(box, "w1:p1", "odd-manager", "odd"),
               start(box, "w1:p1", "teamwork-manager-next", "succeed teamwork-manager")]
    tabs_before = tabs(box)
    refused = [start(box, "w1:p1", "bare-task", "worker bare-task manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1"),
               start(box, "w1:p1", "bare-lead", "bare")]
    ok = all(code == 0 for code, _ in allowed) and all(code == 2 and "<task>-worker" in out and "<manager>-next" in out for code, out in refused) \
        and tabs(box) == tabs_before
    return ok, "\n".join(out for _, out in allowed + refused)


def manager_placement(box):
    """A manager opens a workspace of its own; a successor joins its predecessor's workspace, or opens its own when another project's
    manager shares that workspace."""
    box.herdr([*TEAM, agent("crowded-manager", 1, "idle", "w3"), agent("other-manager", 2, "idle", "w3")])
    outs = [start(box, "w1:p2", "fresh-manager", "fresh"),
            start(box, "w1:p2", "teamwork-manager-next", "succeed teamwork-manager"),
            start(box, "w1:p2", "crowded-manager-next", "succeed crowded-manager")]
    placed = [listed(box, name).get("workspace_id") for name in ("fresh-manager", "teamwork-manager-next", "crowded-manager-next")]
    labels = {tab["workspace_id"]: tab["label"] for tab in box.herdr_state()["tabs"]}
    ok = all(code == 0 for code, _ in outs) and placed[0] not in ("w1", "w3", None) and placed[1] == "w1" \
        and placed[2] not in ("w1", "w3", None, placed[0]) and labels.get(placed[0]) == "fresh-manager"
    return ok, "\n".join(out for _, out in outs) + f"\nplaced {placed}"


def moved_me(box):
    """A session whose pane moved, its shell's HERDR_PANE_ID left naming another session's pane, still finds itself by its session id."""
    (box.repository / "teamwork").mkdir()
    me = [SCRIPTS.parent / "references/manager/scripts" / "print-scope-folder.py", "--me"]
    box.herdr([agent("teamwork-manager", 15, "idle", "w4", agent_session={"value": "moved-id"}), agent("other-manager", 1, "idle", "w9")])
    code, out = run(box, me, "w9:p1", claude=["--name", "teamwork-manager"], CLAUDE_CODE_SESSION_ID="moved-id")
    # with no session id listed, as for an agent herdr gives none, the pane it started in still finds it
    box.herdr([agent("teamwork-manager", 15, "idle", "w4"), agent("other-manager", 1, "idle", "w9")])
    code_pane, out_pane = run(box, me, "w4:p15", CLAUDE_CODE_SESSION_ID="moved-id")
    return code == code_pane == 0 and out.strip() == out_pane.strip() == "teamwork", out + out_pane


BOX = "─" * 20 + " teamwork-manager ─\n❯ {draft}\n" + "─" * 40 + "\n  -- INSERT --"


def rename(box, session_id, seconds=60, variables=(), **more):
    """rename-session.py run by the manager in w9:p1, with the environment VARIABLES, whose /rename the fake herdr records in the sandbox's transcript, as Claude Code does."""
    box.herdr([agent("teamwork-manager", 1, "idle", "w9", agent_session={"value": session_id}, **more)])
    return run(box, [RENAME, "renamed-manager"], "w9:p1", seconds=seconds, CLAUDE_CODE_SESSION_ID=session_id, **dict(variables))


def hinted_rename(box):
    """A box showing only Claude Code's dim hint, `Press up to edit queued messages`, is empty, so the session is renamed."""
    code, out = rename(box, "hint-id", screen=BOX.format(draft="\x1b[2mPress up to edit queued messages\x1b[0m"))
    return code == 0 and out.strip() == "renamed to renamed-manager", out


def kept_draft(box):
    """A session whose prompt box holds an unsent draft is sent no `/rename`: the script says why it did not rename, and the draft stays."""
    code, out = rename(box, "draft-id", variables={"TEAMWORK_RENAME_SESSION_DRAFT_WAIT": "2"}, screen=BOX.format(draft="half a sentence"))
    typed = (box.config / "projects").exists()  # the fake herdr writes a transcript only for a typed `/rename`
    return code == 1 and out.startswith("not renamed to renamed-manager: the prompt box holds an unsent draft") and not typed, out


def heartbeat_start(box):
    """A worker a heartbeat event set working before herdr read it ready, its pane showing no kick-off, is typed its kick-off once and called started; one whose pane already shows it is typed nothing; one read neither ready nor working, or blocked, is
    called not ready; one that stays idle, or shows no status, after its kick-off is reported as typed, one already showing it that never starts as showing it; a working one that refuses it is not called started, and one that
    leaves it in its box is sent Enter."""
    box.herdr(TEAM)
    code, out = run(box, [SCRIPTS / "start-session.py", "heartbeat-worker", box.repository, "worker heartbeat-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                          "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="10")
    typed = [prompt.endswith("worker heartbeat-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1") for prompt in listed(box, "heartbeat-worker").get("prompts", [])]
    box.herdr(TEAM)
    shown_code, shown = run(box, [SCRIPTS / "start-session.py", "busy-heartbeat-worker", box.repository, "worker busy-heartbeat-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                                  "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="10")
    again = listed(box, "busy-heartbeat-worker").get("prompts", [])
    said = {}
    for name, words in (("asleep-worker", "not ready"), ("dialog-worker", "not ready"), ("unseen-worker", "its kick-off was typed"), ("refuse-heartbeat-worker", "herdr refused the kick-off"),
                        ("stale-worker", "its pane shows its kick-off")):
        box.herdr(TEAM)
        refused, said[name] = run(box, [SCRIPTS / "start-session.py", name, box.repository, f"worker {name} manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                                        "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="3")
        if refused != 1 or words not in said[name] or "Traceback" in said[name]:
            return False, f"{name} exited {refused}: {said[name]}"
    box.herdr(TEAM)
    muted, silent = run(box, [SCRIPTS / "start-session.py", "mute-worker", box.repository, "worker mute-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                              "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="3")
    if muted != 1 or "its kick-off was typed" not in silent:
        return False, f"mute-worker exited {muted} with no status after its kick-off: {silent}"
    box.herdr(TEAM)
    boxed, held = run(box, [SCRIPTS / "start-session.py", "slow-heartbeat-worker", box.repository, "worker slow-heartbeat-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                            "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="10")
    if boxed or listed(box, "slow-heartbeat-worker").get("screen"):
        return False, f"slow-heartbeat-worker exited {boxed} with its kick-off in its box: {held}"
    return code == 0 and "took its kick-off" in out and typed == [True] and shown_code == 0 and again == [], f"{out}\n{shown} typed {again}"


def startup_context(box):
    """The SessionStart context of a worker or sentinel at a fresh start, one whose board read fails included, names the kick-off skill and holds it off every
    heartbeat line until its prompt arrives; on a resume, a compaction or a clear, with no source, or for a manager, it names the playbook."""
    box.herdr((*TEAM, agent("fixture-duty-sentinel", 4, "idle")))

    def context(pane, source=None, **options):
        return hook(box, pane, {"hook_event_name": "SessionStart", "session_id": "", **({"source": source} if source else {})}, **options)

    held = [context("w1:p2", "startup"), context("w1:p4", "startup"), context("w1:p2", "startup", cwd=box.work)]
    followed = [*(context(pane, source) for pane in ("w1:p2", "w1:p4") for source in ("resume", "compact", "clear", None)), context("w1:p1", "startup", cwd=box.work)]
    hold = "run the teamwork:kick-off skill with the arguments of your kick-off prompt, and act on no heartbeat line before that prompt arrives."
    return all(re.fullmatch(rf"You are \S+, a teamwork (worker|sentinel): {re.escape(hold)}", (out.splitlines() or [""])[0]) for out in held) \
        and all(re.match(r"You are \S+, a teamwork (worker|sentinel|manager): follow \S+/\1\.md\.", out) for out in followed), "\n".join([*held, *followed])


def resumed_without_name(box):
    """A session started as a worker and resumed without `--name` decides on the board as that worker, one that never started named does not, of the session starts only a compaction keeps a name recorded since the start, and a clear carries a resumed session's name, or the name a rename gave it, to its new id within that process only."""
    box.herdr(TEAM)
    session_id = "00000000-0000-4000-8000-000000000001"
    named, resumed = ({"claude": words, "CLAUDE_CODE_SESSION_ID": session_id} for words in (["--name", "restored-worker"], ["--resume", session_id]))
    record = box.config / "teamwork" / "session-names" / f"{session_id}.json"

    def began(session, source, of=session_id):
        return hook(box, None, {"hook_event_name": "SessionStart", "session_id": of, "source": source}, **session)

    def use(*argv):
        done = box.python(SCRIPTS / "use-board.py", *argv, **resumed)
        return done.returncode, done.stdout + done.stderr

    body = replay_probe.write_text(box.work, "body.md", "Probe a resume.\n")
    filed = box.python(SCRIPTS / "use-board.py", "file", "--title", "Probe a resumed session", "--body", body, **named).stdout.strip()
    task = filed.rsplit("/", 1)[-1]
    decide = ("decide", task, "--decision", "keep the probe.", "--by", "restored-worker")
    before = use(*decide)
    printed = [began(named, "startup"), began(resumed, "resume")]
    after = use(*decide)
    if not record.exists():
        return False, "\n".join(map(str, [filed, "no name kept", before, after, *printed]))
    kept = []
    for source in ("compact", "resume", "startup", "clear"):
        record.write_text(json.dumps({"name": "renamed-worker"}))
        printed.append(began(named, source))
        kept.append(json.loads(record.read_text())["name"])
    record.write_text(json.dumps({"name": "restored-worker"}))
    cleared = record.with_name("00000000-0000-4000-8000-000000000002.json")
    # one process resumes the session and then clears it, as `/clear` does
    other, stale = (record.with_name(f"00000000-0000-4000-8000-00000000000{end}.json") for end in (3, 0))
    starts = [shlex.join([sys.executable, str(replay_probe.ROUTER)]) + " <<'EOF'\n" + json.dumps({"hook_event_name": "SessionStart", "session_id": of, "source": source}) + "\nEOF"
              for source, of in (("resume", session_id), ("resume", other.stem), ("clear", cleared.stem))]
    # an older record of the same process, which the clear must not take
    age = shlex.join([sys.executable, "-c", "import json, os, sys; record = json.load(open(sys.argv[1])); json.dump({**record, 'name': 'stale-worker'}, open(sys.argv[2], 'w')); os.utime(sys.argv[2], (0, 0))",
                      str(record), str(stale)])
    printed.append(run(box, ["/bin/sh", "-c", "\n".join([starts[0], age, *starts[1:], "true"])], **resumed)[1])
    borrowed = other.exists()  # a resume takes no other session's name
    stale.unlink(missing_ok=True)
    carried = cleared.exists() and json.loads(cleared.read_text())["name"]
    cleared.unlink(missing_ok=True)
    printed.append(began(resumed, "clear", of=cleared.stem))  # another process, which the record is not
    stray = cleared.exists()
    # one process resumes the session, renames it and clears it
    rename = shlex.join([sys.executable, "-c", "import board_writers; board_writers.record('renamed-worker')"])
    printed.append(run(box, ["/bin/sh", "-c", "\n".join([starts[0], f"PYTHONPATH={shlex.quote(str(ROOT / 'lib'))} {rename}", starts[2], "true"])], **resumed)[1])
    renamed = cleared.exists() and json.loads(cleared.read_text())["name"]
    cleared.unlink(missing_ok=True)
    record.write_text(json.dumps({"name": "restored-worker"}))
    record.write_text("{")
    broken = began(resumed, "resume")
    printed.append(broken)
    broken = "Traceback" in broken or "Traceback" in before[1] or record.read_text() != "{"
    record.unlink()
    printed += [began(named, "compact"), began(named, "startup", of="")]
    files = [path.name for path in record.parent.iterdir()]
    return before[0] != 0 and after[0] == 0 and kept == ["renamed-worker", "restored-worker", "restored-worker", "restored-worker"] and carried == "restored-worker" and renamed == "renamed-worker" and not stray and not borrowed and not broken and files == [record.name], "\n".join(map(str, [filed, before, after, kept, carried, renamed, stray, borrowed, broken, files, *printed]))


def unrunnable_watches(box):
    """check-criteria.py refuses a live check whose `watches:` names a backticked path, an absolute one, one under the home folder, one climbing out by `..`
    or one of no word, or two joined by a comma, first or after a good one, each exit 1 with a `watches` line and its fix, and passes the same check watching a
    bare path inside the repository or the repository itself, `.`, and a check that starts no session whatever it says it watches."""
    live = ("## Goal\n\nThe guide reads well.\n\nPath: caller: a reader; meets: docs/guide.md; after: nothing.\n\n## Definition of done\n\n"
            "1. [check] **The guide passes a reader's probe**: `claude -p \"Read docs/guide.md and print PASS or FAIL\" | tail -1` prints `PASS`; watches: {paths}; "
            "on base `FAIL`; covers: `docs/guide.md`\n")
    runs = {}
    for name, paths in (("backticked", "`docs/guide.md`"), ("outside", "/tmp/elsewhere/guide.md"), ("home", "~/guide.md"), ("above", "docs/../../guide.md"),
                        ("wordless", "- -"), ("second", "docs/guide.md /tmp/elsewhere/guide.md"),
                        ("comma", "docs/guide.md, src/"), ("bare", "docs/guide.md"), ("root", ".")):
        done = box.python(SCRIPTS / "check-criteria.py", replay_probe.write_text(box.work, f"{name}.md", live.format(paths=paths)))
        runs[name] = (done.returncode, done.stdout + done.stderr)
    # a check that starts no session keys nothing by its watches, so its paths are never refused
    session = "claude -p \"Read docs/guide.md and print PASS or FAIL\" | tail -1"
    plain = box.python(SCRIPTS / "check-criteria.py", replay_probe.write_text(box.work, "plain.md", live.replace(session, "sh -c \"python3 probe.py\"")
                                                                                  .format(paths="/tmp/elsewhere/guide.md")))
    runs["plain"] = (plain.returncode, plain.stdout + plain.stderr)
    refused = [name for name, (code, out) in runs.items() if code == 1 and re.search(r"^1: .*watches not runnable", out, re.M) and "- watches not runnable: name each watched path bare, with no backticks or commas" in out]
    return refused == ["backticked", "outside", "home", "above", "wordless", "second", "comma"], str(runs)


def lint_names_span(box):
    """check-criteria.py refuses a criterion whose prose span `rmctl probe` stands before `on base`, naming that span and saying to unquote it or move it after `on base`."""
    body = ("## Goal\n\nThe device answers.\n\nPath: caller: a probe; meets: probe.py; after: nothing.\n\n## Definition of done\n\n"
            "1. [check] **The device answers the probe it is sent**: `sh -c \"python3 probe.py && echo PASS || echo FAIL\"` prints `PASS`; it drives `rmctl probe`; "
            "on base `FAIL`; covers: `probe.py`\n")
    done = box.python(SCRIPTS / "check-criteria.py", replay_probe.write_text(box.work, "body.md", body))
    out = done.stdout + done.stderr
    return done.returncode == 1 and bool(re.search(r"^1: .*`rmctl probe`", out, re.M)) and "unquote it or move it after `on base`" in out, out


def lint_title_beside_body(box):
    """check-criteria.py lints a title beside a body in one run: exit 0 on a clean pair, the body after the title too, read from stdin as `-`, exit 1
    with a `write:` line on a title past 40 characters; a clean title alone still exits 0, and a title beside a second title or a reason, before or after
    it, or before a word that is no file, is refused as a usage error, exit 2, never dropped unread."""
    body = replay_probe.write_text(box.work, "clean.md", "## Goal\n\nThe device answers the probe it is sent.\n\nPath: caller: a probe; meets: probe.py; after: nothing.\n\n"
                                   "## Definition of done\n\n1. [check] **The device answers the probe it is sent**: `sh -c \"python3 probe.py && echo PASS || echo FAIL\"` "
                                   "prints `PASS`; on base `FAIL`; covers: `probe.py`\n")
    clean = box.python(SCRIPTS / "check-criteria.py", body, "--title", "Answer the probe a device is sent")
    long = box.python(SCRIPTS / "check-criteria.py", "--title", "Answer every probe each device is sent by the team", body)
    alone = box.python(SCRIPTS / "check-criteria.py", "--title", "Answer the probe a device is sent")
    piped = box.python(SCRIPTS / "check-criteria.py", "--title", "Answer the probe a device is sent", "-", input=body.read_text())
    stray = box.python(SCRIPTS / "check-criteria.py", "--title", "Answer the probe a device is sent", "no-such-body")
    long_title = ["--title", "Answer every probe each device is sent by the team"]
    beside_text = [box.python(SCRIPTS / "check-criteria.py", *(long_title + [flag, "Short"] if after else [flag, "Short"] + long_title))
                   for flag in ("--title", "--reason") for after in (True, False)]
    return (clean.returncode == 0 and not clean.stdout and long.returncode == 1 and "write: the title has" in long.stdout
            and alone.returncode == 0 and not alone.stdout and piped.returncode == 0 and not piped.stdout and stray.returncode == 2
            and "unexpected argument no-such-body" in stray.stderr and all(done.returncode == 2 for done in beside_text)), str((clean, long, alone, piped, stray, beside_text))


SCENARIOS = {
    "git-team": git_team,
    "herdr-idle": lambda box: herdr_receiver(box, "idle", 0, r"^delivered to receiver-codex$"),
    "herdr-busy": lambda box: herdr_receiver(box, "working", 0, r"^delivered to receiver-codex after its turn$"),
    "herdr-prompt": lambda box: herdr_receiver(box, "blocked", 1, r"^not delivered to receiver-codex: blocked at a tool prompt"),
    "tell-claude": tell_claude,
    "send-failed": send_failed,
    "monitor-restart": monitor_restart,
    "two-managers": two_managers,
    "worker-placement": worker_placement,
    "worker-workspace": worker_workspace,
    "role-names": role_names,
    "manager-placement": manager_placement,
    "moved-me": moved_me,
    "kept-draft": kept_draft,
    "hinted-rename": hinted_rename,
    "heartbeat-start": heartbeat_start,
    "startup-context": startup_context,
    "resumed-without-name": resumed_without_name,
    "unrunnable-watches": unrunnable_watches,
    "lint-names-span": lint_names_span,
    "lint-title-beside-body": lint_title_beside_body,
}


def main(args):
    global VERBOSE
    parser = usage_parser.parser(__doc__)
    parser.add_argument("--only", default="")
    parser.add_argument("--verbose", action="store_true")
    options = parser.parse_args(args)
    VERBOSE = options.verbose
    if not options.only and not VERBOSE:
        return replay_probe.run_every(__file__, "--only", list(SCENARIOS))
    cases = replay_probe.Cases(only=[name for name in options.only.split(",") if name])
    with replay_probe.scratch("team-scenarios-") as work:
        for name, scenario in SCENARIOS.items():
            if cases.wanted(name):
                ok, out = scenario(replay_probe.Sandbox(work / name))
                cases.step(name, ok, out)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
