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
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import agent  # noqa: E402
import policy  # noqa: E402
import shell  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[3]
SCRIPTS = ROOT / "skills" / "kick-off" / "scripts"
ADAPTERS = ROOT / "skills" / "kick-off" / "references" / "adapters"
TELL = SCRIPTS / "use-session.py"
RENAME = SCRIPTS / "use-session.py"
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
    return run(box, [TELL, "tell", name, note or replay_probe.write_text(box.work, "note.md", "hi")], TEAMWORK_TELL_SESSION_TIMEOUT="5")


def start(box, pane, name, args, *flags):
    return run(box, [SCRIPTS / "use-session.py", "start", name, box.worktree(name) if name.endswith("-worker") else box.repository, args, "--model", "haiku", "--effort", "low", *flags], pane, seconds=30)


def listed(box, name):
    return next((each for each in box.herdr_state()["agents"] if each["name"] == name), {})


def workspaces(box):
    return {tab["workspace_id"] for tab in box.herdr_state()["tabs"]}


def tabs(box):
    return len(box.herdr_state()["tabs"])


def recorded(box, name, *typed):
    """The herdr `agent_session` of a session NAME whose transcript holds each prompt of TYPED, as a successor's hand-off needs."""
    return {"agent_session": {"value": box.session(name, *typed)["CLAUDE_CODE_SESSION_ID"]}}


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
    """A non-Claude receiver in STATUS_NOW told by `use-session.py tell`."""
    box.herdr([agent("protocol-split-worker", 1, "working"), agent("receiver-codex", 2, status_now)])
    code, out = tell(box, "receiver-codex")
    return code == expect_code and re.search(expect, out) is not None, out


def tell_claude(box):
    """A Claude receiver, idle or working, told by `use-session.py tell` with a text file or with a second argument that is no file: refused naming SendMessage, herdr asked only once for its list, so the refusal waits for no one and types nothing."""
    box.herdr([agent("protocol-split-worker", 1, "working"), agent("idle-worker", 2, "idle"), agent("busy-worker", 3, "working")])
    outs = []
    for name, before in (("idle-worker", "idle"), ("busy-worker", "working")):
        for note in (None, "not a file"):
            box.calls.unlink(missing_ok=True)
            code, out = tell(box, name, note)
            outs.append(out)
            if code != 1 or [call[:2] for call in box.herdr_calls()] != [["agent", "list"]] or "SendMessage" not in out or listed(box, name)["agent_status"] != before:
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
    """A worker started from a pane in another workspace lands in its manager's; one naming a manager not live
    is refused with nothing opened, and no placement flag is taken."""
    box.route_task("light")
    box.herdr([*TEAM, agent("other-task-worker", 1, "idle", "w2")])
    before = workspaces(box)
    outs = [start(box, "w2:p1", "place-task-worker", "worker place-task-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1")]
    tabs_before = tabs(box)
    refused = [start(box, "w1:p1", "lost-task-worker", "worker lost-task-worker manager gone-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1"),
               *(start(box, "w1:p1", "flag-task-worker", "worker flag-task-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1", *flags)
                 for flags in (["--team"], ["--beside", "teamwork-manager"]))]
    ok = all(code == 0 for code, _ in outs) and listed(box, "place-task-worker").get("workspace_id") == "w1" \
        and workspaces(box) == before and tabs(box) == tabs_before \
        and refused[0][0] == 1 and "gone-manager is not live" in refused[0][1] and all(code == 2 for code, _ in refused[1:])
    return ok, "\n".join(out for _, out in outs + refused)


def worker_workspace(box):
    """A name ending in one role whose kick-off arguments name another is refused with nothing opened, since a worker
    read as a manager would get a workspace of its own outside its team."""
    box.herdr(TEAM)
    before, tabs_before = workspaces(box), tabs(box)
    refused = [start(box, "w1:p1", "stray-task-worker", "manager stray-task-worker"),
               start(box, "w1:p1", "stray-other-manager", "worker stray-other-manager manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1")]
    ok = all(code == 2 and "kick-off arguments start a" in out for code, out in refused) and workspaces(box) == before and tabs(box) == tabs_before
    return ok, "\n".join(out for _, out in refused)


def role_names(box):
    """A session starts only under a name ending in a role suffix, however long its stem; any other name is refused with the allowed forms
    named and nothing opened, since the heartbeat lists a session by that suffix."""
    box.route_task("light")
    box.herdr([agent("teamwork-manager", 1, "idle", **recorded(box, "teamwork-manager")), *TEAM[1:]])
    long_stem = "x" * 40
    allowed = [start(box, "w1:p1", f"{long_stem}-worker", f"worker {long_stem}-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1"),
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
    box.herdr([agent("teamwork-manager", 1, "idle", **recorded(box, "teamwork-manager")), *TEAM[1:],
               agent("crowded-manager", 1, "idle", "w3", **recorded(box, "crowded-manager")), agent("other-manager", 2, "idle", "w3")])
    outs = [start(box, "w1:p2", "fresh-manager", "fresh"),
            start(box, "w1:p2", "teamwork-manager-next", "succeed teamwork-manager"),
            start(box, "w1:p2", "crowded-manager-next", "succeed crowded-manager")]
    placed = [listed(box, name).get("workspace_id") for name in ("fresh-manager", "teamwork-manager-next", "crowded-manager-next")]
    labels = {tab["workspace_id"]: tab["label"] for tab in box.herdr_state()["tabs"]}
    ok = all(code == 0 for code, _ in outs) and placed[0] not in ("w1", "w3", None) and placed[1] == "w1" \
        and placed[2] not in ("w1", "w3", None, placed[0]) and labels.get(placed[0]) == "fresh-manager"
    return ok, "\n".join(out for _, out in outs) + f"\nplaced {placed}"


def succeed_twice(box):
    """(the outputs, the two hand-off texts) of `teamwork-manager` succeeded twice from a board holding a task with an open owner question: first a manager whose
    owner typed one sentence, then, as if renamed, a successor whose owner typed two more."""
    def use(*argv):
        return box.python(SCRIPTS / "use-board.py", *argv, pane="w1:p1").stdout.strip()
    number = use("file", "--title", "Probe the hand-off task", "--body", replay_probe.write_text(box.work, "body.md", "Probe the hand-off.\n")).rsplit("/", 1)[1]
    use("comment", number, "--blocked", "may the probe ship", "--asks", "owner", "--option", "yes", "--option", "no")
    outs, texts = [], []
    for typed in (["Keep the export in csv only, said once."], ["Ship the pane narrow.", "Then rest."]):
        box.herdr([agent("teamwork-manager", 1, "idle", **recorded(box, f"teamwork-manager-{len(outs)}", *typed)), *TEAM[1:]])
        outs.append(start(box, "w1:p1", "teamwork-manager-next", "succeed teamwork-manager"))
        found = re.search(r"hand-off: (\S+\.md)", outs[-1][1])
        texts.append(pathlib.Path(found[1]).read_text() if found else "")
    return number, outs, texts


def succession_handoff(box):
    """A successor started by the script names a hand-off file in its output and kick-off; it opens with a summary naming the open task, its owner question
    and the live workers, then the predecessor's transcript, and on the second succession the transcript that predecessor succeeded from below it."""
    number, outs, texts = succeed_twice(box)
    paths = [str(next((box.config / "projects").glob(f"*/{box.session(name)['CLAUDE_CODE_SESSION_ID']}.jsonl"))) for name in ("teamwork-manager-0", "teamwork-manager-1")]
    summary, _, deeper = texts[1].partition("## Transcripts")
    ok = all(code == 0 for code, _ in outs) and f"#{number} Probe the hand-off task" in summary and "asked of owner: " in summary and "may the probe ship" in summary \
        and "protocol-split-worker" in summary and "fixture-asking-worker" in summary and "use-session.py history" in summary \
        and paths[0] in texts[0] and 0 <= deeper.find(paths[1]) < deeper.find(paths[0])
    return ok, "\n".join(out for _, out in outs) + "\n" + "\n---\n".join(texts)


def succession_history(box):
    """`use-session.py history` on the latest hand-off finds an owner sentence present only in the predecessor's transcript, and one only in the transcript it
    succeeded from, neither in the hand-off itself; `--last 1` prints only the newest owner message."""
    _, outs, texts = succeed_twice(box)
    handoff = re.search(r"hand-off: (\S+\.md)", outs[1][1])
    if not handoff:
        return False, "\n".join(out for _, out in outs)
    history = lambda *argv: run(box, [SCRIPTS / "use-session.py", "history", handoff[1], *argv])
    older, newer, last = history("--grep", "CSV ONLY"), history("--grep", "pane narrow"), history("--last", "1")
    ok = "csv only" not in texts[1] and "narrow" not in texts[1] and all(code == 0 for code, _ in (older, newer, last)) \
        and "Keep the export in csv only, said once." in older[1] and "narrow" not in older[1] and "Ship the pane narrow." in newer[1] \
        and "Then rest." in last[1] and "narrow" not in last[1] and "csv" not in last[1]
    return ok, "\n".join(out for _, out in (older, newer, last))


def succession_refused(box):
    """A successor of a manager herdr gives no session id, or one whose transcript is missing, is refused naming the missing field, with no tab opened."""
    outs = []
    for more, why in (({}, "no session id"), ({"agent_session": {"value": "no-such-session"}}, "has no transcript")):
        box.herdr([agent("teamwork-manager", 1, "idle", **more), *TEAM[1:]])
        before = tabs(box)
        code, out = start(box, "w1:p1", "teamwork-manager-next", "succeed teamwork-manager")
        outs.append((code == 1 and why in out and "nothing started" in out and tabs(box) == before, out))
    return all(ok for ok, _ in outs), "\n".join(out for _, out in outs)


def moved_me(box):
    """A session whose pane moved, its shell's HERDR_PANE_ID left naming another session's pane, still finds itself by its session id."""
    (box.repository / "teamwork").mkdir()
    me = [SCRIPTS / "use-board.py", "scope"]
    box.herdr([agent("teamwork-manager", 15, "idle", "w4", agent_session={"value": "moved-id"}), agent("other-manager", 1, "idle", "w9")])
    code, out = run(box, me, "w9:p1", claude=["--name", "teamwork-manager"], CLAUDE_CODE_SESSION_ID="moved-id")
    # with no session id listed, as for an agent herdr gives none, the pane it started in still finds it
    box.herdr([agent("teamwork-manager", 15, "idle", "w4"), agent("other-manager", 1, "idle", "w9")])
    code_pane, out_pane = run(box, me, "w4:p15", CLAUDE_CODE_SESSION_ID="moved-id")
    return code == code_pane == 0 and out.strip() == out_pane.strip() == "teamwork", out + out_pane


BOX = "─" * 20 + " teamwork-manager ─\n❯ {draft}\n" + "─" * 40 + "\n  -- INSERT --"


def rename(box, session_id, seconds=60, variables=(), **more):
    """`use-session.py rename` run by the manager in w9:p1, with the environment VARIABLES, whose /rename the fake herdr records in the sandbox's transcript, as Claude Code does."""
    box.herdr([agent("teamwork-manager", 1, "idle", "w9", agent_session={"value": session_id}, **more)])
    return run(box, [RENAME, "rename", "renamed-manager"], "w9:p1", seconds=seconds, CLAUDE_CODE_SESSION_ID=session_id, **dict(variables))


def hinted_rename(box):
    """A box showing only Claude Code's dim hint, `Press up to edit queued messages`, is empty, so the session is renamed."""
    code, out = rename(box, "hint-id", screen=BOX.format(draft="\x1b[2mPress up to edit queued messages\x1b[0m"))
    return code == 0 and out.strip() == "renamed to renamed-manager", out


def kept_draft(box):
    """A session whose prompt box holds an unsent draft is sent no `/rename`: the script says why it did not rename, and the draft stays."""
    code, out = rename(box, "draft-id", variables={"TEAMWORK_RENAME_SESSION_DRAFT_WAIT": "2"}, screen=BOX.format(draft="half a sentence"))
    typed = (box.config / "projects").exists()  # the fake herdr writes a transcript only for a typed `/rename`
    return code == 1 and out.startswith("not renamed to renamed-manager: the prompt box holds an unsent draft") and not typed, out


def draft_close(box):
    """A session is typed `/exit`, --force or not, only once its prompt box reads empty, a late one too, and the dialog that raises is answered: a draft, shown,
    scrolled or cut off by its pane, a dialog, a menu and a prompt it is blocked at get no key and are named, closing itself too, its refusal logged."""
    argv = [sys.executable, SCRIPTS / "use-session.py", "close", "draft-manager"]

    def screen(shown, status="idle", **fields):
        box.herdr([agent("draft-manager", 1, status, "w9", screen=shown, **fields)])

    def close(shown, *flags, wait="2", **fields):
        screen(shown, **fields)
        return run(box, [*argv, *flags], seconds=60, TEAMWORK_RENAME_SESSION_DRAFT_WAIT=wait)

    def kept(shown, named, **fields):
        code, out = close(shown, "--force", **fields)
        untouched = listed(box, "draft-manager").get("screen") == shown  # a key or `/exit` would change it
        return code == 1 and named in out and untouched, out

    def closed(shown, **options):
        code, out = close(shown, **options)
        return code == 0 and not listed(box, "draft-manager"), out

    def late_box():
        timer = threading.Timer(3, screen, [BOX.format(draft="")])
        timer.start()
        result = closed("starting up", wait="30")
        timer.join()
        return result

    def self_kept():
        screen(BOX.format(draft="my own words"))
        run(box, argv, "w9:p1", seconds=60, **box.session("draft-manager"))
        log, until = pathlib.Path(box.repository) / ".git" / "teamwork" / "close-session" / "closed.log", time.monotonic() + 30
        while time.monotonic() < until and not (log.exists() and "'my own words'" in log.read_text()):
            time.sleep(0.2)
        return log.exists() and "'my own words'" in log.read_text() and bool(listed(box, "draft-manager")), "self close logged no refusal"

    menu = lambda title: "─" * 40 + f"\n  {title}\n  ❯ 1. first\n  enter to confirm · esc to cancel"
    scrolled = BOX.format(draft="").replace("─ teamwork-manager ─", "─ ↑ 50 more ─")
    dialog = "▔" * 40 + "\n  Background work is running"
    checks = [kept(BOX.format(draft="half a sentence"), "'half a sentence'"), kept(scrolled, "'↑ 50 more'"), kept("a notice\n\n" + "─" * 40, "'cut off by the pane'"),
              *(kept(shown, "dialog or menu") for shown in (menu("Select model"), menu("Settings  Status  Config"), menu("Resume Session"), dialog)),
              kept(BOX.format(draft=""), "dialog or menu", status="blocked"), self_kept(),
              closed(BOX.format(draft="\x1b[2mPress up to edit queued messages\x1b[0m")), late_box(), closed(BOX.format(draft=""), exit_screen=dialog)]
    return all(passed for passed, _ in checks), "".join(out for passed, out in checks if not passed)


def close_unread_board(box):
    """A close, by the manager or by the worker itself, refuses while the board stops with an error, as after an older session's write a day after the move or with a
    damaged store, and prints that error; `--force` still closes and keeps the worktree, passed by the manager or by the worker itself, and a close from no repository closes too."""
    names = ("unread-worker", "outside-worker", "leaving-worker")
    seats = lambda: box.herdr([agent("probe-manager", 1), *(agent(name, 2 + at, screen=BOX.format(draft="")) for at, name in enumerate(names))])
    seats()
    board = [sys.executable, SCRIPTS / "use-board.py"]
    filed = run(box, [*board, "file", "--title", "Probe a held task", "--body", replay_probe.write_text(box.work, "unread.md", replay_probe.BODY)])
    task = filed[1].strip().rsplit("/", 1)[-1]
    set_up = [filed, run(box, [*board, "hold", task, "--holders", names[0]]), run(box, [*board, "comment", task, "--blocked", "which way?"], claude=["--name", names[0]])]
    close = lambda name, *flags, **options: run(box, [sys.executable, SCRIPTS / "use-session.py", "close", name, *flags], seconds=60, **options)
    store, tree = pathlib.Path(box.repository) / ".git" / "teamwork" / "store.git", box.worktree(names[0])
    damaged = []
    for path, text in ((store / "refs" / "teamwork-blackboard", "garbage\n"), (store / "refs" / "teamwork-blackboard", "1" * 40 + "\n"), (store / "HEAD", "")):
        whole = path.read_text()
        path.write_text(text)
        damaged.append(close(names[0]))
        path.write_text(whole)
    error = "an older teamwork wrote"
    box.git("update-ref", "refs/teamwork-blackboard", "main")  # what an older session writes
    refused, own = close(names[0]), close(names[0], pane="w1:p2")
    kept = bool(listed(box, names[0]))
    forced, outside = close(names[0], "--force"), close(names[1], cwd=box.work)
    left, end = close(names[2], "--force", pane="w1:p4"), time.monotonic() + 30
    while listed(box, names[2]) and time.monotonic() < end:  # its close runs on after the call
        time.sleep(0.2)
    ok = all(code == 0 for code, _ in set_up) and kept and left[0] == 0 and not listed(box, names[2]) and all(code == 1 and error in out and "nothing closed" in out for code, out in (refused, own)) \
        and all(code == 1 and "is damaged" in out and "nothing closed" in out for code, out in damaged) and tree.exists() \
        and forced[0] == 0 and not listed(box, names[0]) and outside[0] == 0 and not listed(box, names[1])
    return ok, "\n".join(f"{code} {out}" for code, out in (*set_up, *damaged, refused, own, forced, outside, left)) + f"\nkept: {kept}"


def close_broken_repository(box):
    """A close, by the manager or by the worker itself, refuses while git cannot read the repository, printing git's own error, as does a start or
    a call with `--repository`; from a folder in no repository, one that was removed or one with an empty `.git`, and by `--force`, it
    still closes. So it goes where `.git` is a link to nothing or nobody may read it, and asking for the cause with no git on PATH raises nothing."""
    names = ("asking-worker", "outside-worker", "gone-worker", "lost-worker", "barred-worker")
    box.herdr([agent("probe-manager", 1, **recorded(box, "probe-manager", "route the work")), *(agent(name, 2 + at, screen=BOX.format(draft="")) for at, name in enumerate(names))])
    board = [sys.executable, SCRIPTS / "use-board.py"]
    filed = run(box, [*board, "file", "--title", "Probe a held task", "--body", replay_probe.write_text(box.work, "broken.md", replay_probe.BODY)])
    task, tree = filed[1].strip().rsplit("/", 1)[-1], box.worktree(names[0])
    set_up = [filed, run(box, [*board, "hold", task, "--holders", names[0]]), run(box, [*board, "comment", task, "--blocked", "which way?"], claude=["--name", names[0]])]
    close = lambda name, *flags, **options: run(box, [sys.executable, SCRIPTS / "use-session.py", "close", name, *flags], seconds=60, **options)
    (below := tree / "below").mkdir()
    box.git("worktree", "add", "-q", "--detach", far := box.work / "far")  # outside the repository's folder, so only its `.git` file names it
    config = pathlib.Path(box.repository) / ".git" / "config"
    whole = config.read_text()
    config.write_text("[core\n")
    refused = [close(names[0]), close(names[0], cwd=tree), close(names[0], cwd=below), close(names[0], cwd=far), close(names[0], pane="w1:p2", cwd=tree)]
    use = [sys.executable, SCRIPTS / "use-session.py", "--repository", box.repository]
    named = [run(box, [*use, "close", names[0]], seconds=60),
             run(box, [*use[:2], "start", "new-worker", tree, "worker new-worker manager probe-manager git+file:///r/.git/refs/teamwork-blackboard/teamwork/1", "--model", "haiku", "--effort", "low"]),
             run(box, [*use[:2], "start", "probe-manager-next", box.repository, "succeed probe-manager", "--model", "opus", "--effort", "low"])]
    plain = run(box, [*use[:3], box.work, "close", names[0]])
    kept = bool(listed(box, names[0]))
    (empty := box.work / "empty" / ".git").mkdir(parents=True)
    outside = [close(names[1], cwd=empty.parent)]
    for at, flags in enumerate(((), ("--force",)), 2):  # from a folder removed under the call
        gone = box.work / f"gone{at}"
        gone.mkdir()
        call = shlex.join(map(str, [sys.executable, SCRIPTS / "use-session.py", "close", names[at], *flags]))
        outside.append(run(box, ["sh", "-c", f"cd {shlex.quote(str(gone))} && rmdir {shlex.quote(str(gone))} && {call}"], seconds=60))
    forced = close(names[0], "--force")
    config.write_text(whole)
    (dangling := box.work / "dangling").mkdir()
    (dangling / ".git").symlink_to(box.work / "nowhere")
    refused_there = close(names[0], cwd=dangling)
    config.parent.chmod(0)
    barred = [close(names[4]), close(names[4], "--force")]
    config.parent.chmod(0o755)
    no_git = run(box, [sys.executable, "-c", f"import sys; sys.path.insert(0, {str(ROOT / 'lib')!r}); import shell; print('said', shell.broken_repository())"], PATH="")
    ok = all(code == 0 for code, _ in set_up) and kept and all(code == 1 and "bad config" in out and "nothing closed" in out for code, out in refused) \
        and all(code != 0 and "bad config" in out for code, out in named) and plain[0] == 2 and "is in no git repository" in plain[1] \
        and barred[0][0] == 1 and "nothing closed" in barred[0][1] and barred[1][0] == 0 and refused_there[0] == 1 and "nothing closed" in refused_there[1] and no_git[0] == 0 and "'git'" in no_git[1] and all(code == 0 for code, _ in outside) and not any(listed(box, name) for name in names[1:]) \
        and forced[0] == 0 and not listed(box, names[0]) and tree.exists()
    return ok, "\n".join(f"{code} {out}" for code, out in (*set_up, *refused, *named, plain, *outside, forced, refused_there, *barred, no_git)) + f"\nkept: {kept}"


def heartbeat_start(box):
    """A worker a heartbeat event set working before herdr read it ready, its pane showing no kick-off, is typed its kick-off once and called started; one whose pane already shows it is typed nothing; one read neither ready nor working, or blocked, is
    called not ready; one that stays idle, or shows no status, after its kick-off is reported as typed, one already showing it that never starts as showing it; a working one that refuses it is not called started, and one that
    leaves it in its box is sent Enter."""
    box.route_task("light")
    box.herdr(TEAM)
    code, out = run(box, [SCRIPTS / "use-session.py", "start", "heartbeat-worker", box.worktree("heartbeat-worker"), "worker heartbeat-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                          "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="10")
    typed = [prompt.endswith("worker heartbeat-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1") for prompt in listed(box, "heartbeat-worker").get("prompts", [])]
    box.herdr(TEAM)
    shown_code, shown = run(box, [SCRIPTS / "use-session.py", "start", "busy-heartbeat-worker", box.worktree("busy-heartbeat-worker"), "worker busy-heartbeat-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                                  "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="10")
    again = listed(box, "busy-heartbeat-worker").get("prompts", [])
    said = {}
    for name, words in (("asleep-worker", "not ready"), ("dialog-worker", "not ready"), ("unseen-worker", "its kick-off was typed"), ("refuse-heartbeat-worker", "herdr refused the kick-off"),
                        ("stale-worker", "its pane shows its kick-off")):
        box.herdr(TEAM)
        refused, said[name] = run(box, [SCRIPTS / "use-session.py", "start", name, box.worktree(name), f"worker {name} manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                                        "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="3")
        if refused != 1 or words not in said[name] or "Traceback" in said[name]:
            return False, f"{name} exited {refused}: {said[name]}"
    box.herdr(TEAM)
    muted, silent = run(box, [SCRIPTS / "use-session.py", "start", "mute-worker", box.worktree("mute-worker"), "worker mute-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                              "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="3")
    if muted != 1 or "its kick-off was typed" not in silent:
        return False, f"mute-worker exited {muted} with no status after its kick-off: {silent}"
    box.herdr(TEAM)
    boxed, held = run(box, [SCRIPTS / "use-session.py", "start", "slow-heartbeat-worker", box.worktree("slow-heartbeat-worker"), "worker slow-heartbeat-worker manager teamwork-manager git+file:///tmp/board/.git/refs/teamwork-blackboard/teamwork/1",
                            "--model", "haiku", "--effort", "low"], "w1:p1", seconds=60, TEAMWORK_START_SESSION_TIMEOUT="10")
    if boxed or listed(box, "slow-heartbeat-worker").get("screen"):
        return False, f"slow-heartbeat-worker exited {boxed} with its kick-off in its box: {held}"
    return code == 0 and "took its kick-off" in out and typed == [True] and shown_code == 0 and again == [], f"{out}\n{shown} typed {again}"


def startup_context(box):
    """The SessionStart context of a worker at a fresh start, one whose board read fails included, names the kick-off skill and holds it off every
    heartbeat line until its prompt arrives; on a resume, a compaction or a clear, with no source, or for a manager, it names the playbook."""
    box.herdr(TEAM)

    def context(pane, source=None, **options):
        return hook(box, pane, {"hook_event_name": "SessionStart", "session_id": "", **({"source": source} if source else {})}, **options)

    held = [context("w1:p2", "startup"), context("w1:p2", "startup", cwd=box.work)]
    followed = [*(context(pane, source) for pane in ("w1:p2",) for source in ("resume", "compact", "clear", None)), context("w1:p1", "startup", cwd=box.work)]
    hold = "run the teamwork:kick-off skill with the arguments of your kick-off prompt, and act on no heartbeat line before that prompt arrives."
    return all(re.fullmatch(rf"You are \S+, a teamwork worker: {re.escape(hold)}", (out.splitlines() or [""])[0]) for out in held) \
        and all(re.match(r"You are \S+, a teamwork (worker|manager): follow \S+/\1\.md and \S+/policy\.md\.", out) for out in followed), "\n".join([*held, *followed])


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
    rename = shlex.join([sys.executable, "-c", "import agent; agent.record_name('renamed-worker')"])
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


def lint_names_span(box):
    """`run-criteria.py lint` refuses a criterion whose prose span `rmctl probe` stands before `on base` as no scenario, exit 1."""
    body = ("## Goal\n\nThe device answers.\n\nPath: caller: a probe; meets: probe.py; after: nothing.\n\n## Definition of done\n\n"
            "1. [check] **The device answers the probe it is sent**: `sh -c \"python3 probe.py && echo PASS || echo FAIL\"` prints `PASS`; it drives `rmctl probe`; "
            "on base `FAIL`; covers: `probe.py`\n")
    done = box.python(SCRIPTS / "run-criteria.py", "lint", replay_probe.write_text(box.work, "body.md", body))
    out = done.stdout + done.stderr
    return done.returncode == 1 and bool(re.search(r"^1: not a scenario", out, re.M)), out


def lint_title_beside_body(box):
    """`run-criteria.py lint` lints a title beside a body in one run: exit 0 on a clean pair, exit 1 with a `write:` line on a title one character past the cap;
    a clean title alone still exits 0."""
    body = replay_probe.write_text(box.work, "clean.md", "## Goal\n\nThe device answers the probe it is sent.\n\nPath: caller: a probe; meets: probe.py; after: nothing.\n\n"
                                   "## Definition of done\n\n1. [check] **The device answers the probe it is sent**: `sh -c \"python3 probe.py && echo PASS || echo FAIL\"` "
                                   "prints `PASS`; on base `FAIL`; covers: `probe.py`\n")
    lint = lambda *argv: box.python(SCRIPTS / "run-criteria.py", "lint", *argv)
    title = ("Answer " + "probe " * policy.TITLE_CHARS)[:policy.TITLE_CHARS - 1] + "s"
    clean, long, alone = lint("--title", title, body), lint("--title", title + "s", body), lint("--title", title)
    return (clean.returncode == 0 and not clean.stdout and long.returncode == 1 and "write: the title has" in long.stdout and alone.returncode == 0 and not alone.stdout), str((clean, long, alone))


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
    "succession_handoff": succession_handoff,
    "succession_history": succession_history,
    "succession_refused": succession_refused,
    "kept-draft": kept_draft, "draft-close": draft_close, "close-unread-board": close_unread_board, "close-broken-repository": close_broken_repository,
    "hinted-rename": hinted_rename,
    "heartbeat-start": heartbeat_start,
    "startup-context": startup_context,
    "resumed-without-name": resumed_without_name,
    "lint-names-span": lint_names_span,
    "lint-title-beside-body": lint_title_beside_body,
}


def main(args):
    global VERBOSE
    parser = shell.parser(__doc__)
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
