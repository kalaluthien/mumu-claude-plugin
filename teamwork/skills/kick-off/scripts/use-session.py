#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Do one session operation in herdr: start, close, restore, list, answer, rename or tell a session, and print how busy each worker is, the steering lines, the pane call, Remote Control or a hand-off's history.

usage: use-session.py start <name> <cwd> <kick-off arguments> [--model <model>] --effort <effort> [--allow <tool>]... [--steer <key>]... [--fresh]
usage: use-session.py close <name> [--force] [--remove-worktree]
usage: use-session.py restore [<name> | --all]
usage: use-session.py list
usage: use-session.py hours [<n>]
usage: use-session.py machine
usage: use-session.py answer <name> <choice>
usage: use-session.py rename <name>
usage: use-session.py tell <name> <text-file>
usage: use-session.py steer [<key>...]
usage: use-session.py policy
usage: use-session.py pane
usage: use-session.py remote
usage: use-session.py history <hand-off> [--grep <regex>] [--last <n>]

`--repository <folder>` names the checkout whose repository a session joins.
`start` places a worker in its manager's workspace, a successor `<p>-next` (`succeed <p>`) in p's unless another project's manager shares it, any other manager in one of its own, and sends its kick-off.
`start` takes a worker only on `worker <name> manager <manager> <task url>`, in its own worktree `.claude/worktrees/<name>`, on the model of the tier `use-board.py decide --tier` recorded, refused when none is or `--model` names another; a manager runs at {MANAGER}. `start --allow` turns on a tool its role has off, unless a settings deny rule keeps it off.
`start` writes a successor's `succession/<p>-next.md` in the repository's `.git/teamwork/`, named by `hand-off: <file>`: the open tasks of p's own project, p's live team, the open questions, and the transcripts of p and those before, newest first; it refuses a field it cannot fill.
`start` refuses a worker holding a task that `restore` can bring back, unless `--fresh`. For a manager that ended, `start` takes the first row that fits: one that ended in the middle of its work, or that waits for the answer to a question it asked in that session, is resumed and told the kick-off; one that ended more than {RETURN_DAYS} days ago, starts anew; any other is resumed. `--fresh` always starts anew. A new one gets no hand-off: it reads its own open work from the board.
`close` waits while the session works, exits it once its prompt box reads empty, answers the dialogs that raises, closes its tab and drops its name from each open task's holders. `close` refuses while a task it holds has an open question or the board cannot be read, unless `--force`.
`close` of itself runs detached and logs to `.git/teamwork/close-session/closed.log`. `close --remove-worktree` then runs `use-landing.py remove <name>`, as does a `close` of a worker that held no open task.
`restore` prints a line per session of the team, whether it is back or missing, with the act that brings it back. `restore --all` does those acts, managers first, each manager by the rule of `start`, and `restore <name>` one, always resuming it, also restarting an idle session herdr resumed without its role's options, and refusing an ended worker that holds no open task; a second call changes nothing. For each worker brought back to a task it held, `restore` prints what to tell the owner.
`hours` prints what share of the last <n> hours, 4 by default, each live worker worked itself, waited while its judge, check or merge ran, and did neither, with the dollars its sessions spent by the public prices. Its last line says where the team's hours went, each worker second once: work, redo from a `fix` on its change to the next verdict, in line for the machine, running, idle; and this repository's run that took most. Above it, a line a day of what this repository's failed runs cost: `limit` for one its turn stopped, one that left with 124, or one that passed when run again on the same code, with its seconds and its repeat's wait; `fault` for any other.
`machine` prints the last reading a manager's heartbeat took of the load, the memory, the disk, the battery and the processes, the programs that use most with the session and task each works for, how each grew over
an hour and how long it held a core, those an ended session left, the line of turns, and the largest of the known folders, sized a few times a day.
`answer` picks a choice that allows only the one action asked.
`tell` types the file into a non-Claude session once it is idle.
`policy` prints each value of the work policy, one the owner set with the task that keeps their word.
`pane` asks the Tasks pane to open or come forward.
`history` prints the owner's typed messages in a hand-off's transcripts, oldest first, only those `--grep` matches (any case), the last `--last` of them, 10 by default."""
import argparse
import os
import pathlib
import re
import shlex
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]
sys.path.insert(0, str(PLUGIN / "lib"))
import agent  # noqa: E402
import board  # noqa: E402
import compatibility  # noqa: E402
import forecast  # noqa: E402
import landing  # noqa: E402
import machine  # noqa: E402
import model  # noqa: E402
import policy  # noqa: E402
import rules  # noqa: E402
import seats  # noqa: E402
import session  # noqa: E402
import shell  # noqa: E402
import store  # noqa: E402
import turns  # noqa: E402

shell.require_values()
__doc__ = __doc__.format(MANAGER=", ".join(policy.MANAGER), RETURN_DAYS=policy.RETURN_DAYS)
FORMS = "`<task>-worker`, `<project>-manager` or `<manager>-next`"
WORKER_KICKOFF = re.compile(r"worker \S+ manager \S+ git\+file://\S*/refs/teamwork-blackboard/(\S+/)?\d+(#comment-\d+)?")
# kept TEAMWORK_START_SESSION_TIMEOUT as a seam: a replay waits seconds, not the time a live session gets
# kept TEAMWORK_CLOSE_SESSION_TIMEOUT as a seam: the same
# kept TEAMWORK_TELL_SESSION_TIMEOUT as a seam: the same
# kept TEAMWORK_RENAME_SESSION_DRAFT_WAIT as a seam: the same
# kept TEAMWORK_RESTORE_SESSION_SETTLE as a seam: the same
START_TIMEOUT = float(os.environ.get("TEAMWORK_START_SESSION_TIMEOUT", 120))
CLOSE_TIMEOUT = float(os.environ.get("TEAMWORK_CLOSE_SESSION_TIMEOUT", 3600))
TELL_TIMEOUT = float(os.environ.get("TEAMWORK_TELL_SESSION_TIMEOUT", 600))
DRAFT_WAIT = float(os.environ.get("TEAMWORK_RENAME_SESSION_DRAFT_WAIT", 30))  # the owner's time to send or clear a draft, or a prompt box's to show
RESUMING = float(os.environ.get("TEAMWORK_RESTORE_SESSION_SETTLE", 8))  # a herdr just started resumes its own sessions first, so one is missing only when a second look says so
SETTLE = 8  # seconds Claude Code takes to record a name, measured at 1-6
PROMPTS = ("Do you want to proceed?", "Do you want to make this edit", "Do you want to create")  # the tool prompts a manager may answer
WIDER = ("don't ask again", "always allow", "allow all", "during this session")
OPTION = re.compile(r"^\s*(?:[>❯›]\s*)?(\d+)\.\s+(.*\S)\s*$")
TRANSCRIPTS = "## Transcripts"
TRANSCRIPT_LINE = re.compile(r"^- `([^`]+)`", re.M)


def refuse(why):
    print(f"use-session.py: {why}", file=sys.stderr)
    return 2


def wait(seconds, done, nudge=lambda: None):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if done():
            return True
        nudge()
        time.sleep(1)
    return False


def is_worktree(folder):
    """Whether FOLDER is the top of a worktree of this repository directly under its worktrees folder."""
    path = pathlib.Path(folder).resolve()
    if path.parent != shell.worktrees().resolve() or not path.is_dir() or path not in [pathlib.Path(tree["worktree"]).resolve() for tree in landing.listed()]:
        return False  # a copied worktree answers as the one it was copied from
    asked = shell.run(["git", "-C", str(path), "rev-parse", "--path-format=absolute", "--show-toplevel", "--git-common-dir"], capture_output=True, text=True)
    return [pathlib.Path(line).resolve() for line in asked.stdout.splitlines()] == [path, shell.common_folder().resolve()]


def second_session(name, team, options):
    """Why starting NAME in TEAM would make a second session of one that runs, or of a worker that can be brought back, else None; `--fresh` passes over one that ended, never one that runs."""
    tasks = board.open_tasks() or [] if team.root else []
    own, seat = team.alone(name, tasks), team.seat(name, tasks)
    if own.state == "back":
        return f"{name} is already live: hand it the work instead of starting another."
    if own.state in ("unnamed", "unsure"):
        return f"{seats.described(own)}."
    if not team.root or options.kick_off_arguments.startswith("succeed "):  # a successor stands beside the one it succeeds, and starts anew
        return None
    if seat.state == "unsure" and (other := team.alone(seats.pair(name))).lives:
        return f"{other.name} runs in the place of {name}: hand it the work instead of starting another."
    if seat.state == "missing" and seat.tasks and seats.role(name) == model.Role.WORKER and not options.fresh:
        return (f"{name} ended while it held {' '.join(f'#{number}' for number in seat.tasks)}: "
                f"bring it back with what it knew by `use-session.py restore {name}`, or pass --fresh to start anew.")


def start(options):
    name, args = options.name, options.kick_off_arguments
    role = "worker" if args.startswith("worker ") else "manager"
    off = agent.TOOLS_OFF[role].split(",")
    if (named := model.role_of(name.removesuffix("-next"))) is None:
        return refuse(f"{name} ends in no role suffix: name it {FORMS}.")
    if named != role:  # a worker read as a manager would get a workspace of its own, outside its team
        return refuse(f"{name} is named a {named} but its kick-off arguments start a {role}: a worker kick-off begins `{named} <name> manager <manager>`.")
    if role == "worker" and not WORKER_KICKOFF.fullmatch(args):
        return refuse("a worker starts on its task: its kick-off arguments are exactly `worker <name> manager <manager> <task url>`, the url copied from the board.")
    if role == "worker":
        if (root := shell.main_checkout()) is None:
            if why := shell.broken_repository():
                return refuse(f"git cannot read the repository this call stands in: {why}; {name} not started.")
            return refuse(f"this call stands in no git repository: pass `--repository <checkout>`, so the folder of {name} can be checked.")
        seat = pathlib.Path(options.cwd).resolve()
        if not (real := is_worktree(seat)) or seat.name != name:  # a worker elsewhere edits the files every session loads, or another worker's
            what = f"is the worktree of another worker, {seat.name}" if real else f"is no worktree under {shell.worktrees()}"
            if is_worktree(made := shell.worktrees() / name):
                return refuse(f"{options.cwd} {what}, not the one of {name}: start {name} in {made}.")
            return refuse(f"{options.cwd} {what}: run `use-landing.py --repository {shlex.quote(str(root))} add {shlex.quote(name)} <base>` "
                          f"and start {name} in the folder it prints.")
        number = int(re.search(r"(\d+)(?:#comment-\d+)?$", args)[1])
        try:
            task = board.fresh(number)
        except LookupError as e:
            return refuse(f"the board cannot be read, so the tier of #{number} is unknown: {e}")
        if task is None:
            return refuse(f"this board holds no task #{number}: copy the url from the board of the repository {name} works in.")
        said = model.tier(task)
        record = f"`use-board.py decide {number} --decision \"{name} holds this\" --holders {name} --tier \"<tier>: <reason>\"`"
        if not said:
            return refuse(f"#{number} has no tier on its record. The test: {agent.tier_test()} Record the answer by {record}, then start {name}.")
        tier = said.partition(":")[0]
        if options.model not in (None, policy.TIERS[tier]):
            return refuse(f"#{number} is recorded as {said!r}, which runs on {policy.TIERS[tier]}, not {options.model}: leave `--model` out, or record another answer by {record}.")
        options.model = policy.TIERS[tier]
        if week := forecast.full():
            return refuse(f"the week's usage stands at {week.percent:g}%, at or past `WEEK_BOUND` {policy.WEEK_BOUND} of lib/policy.py, which the owner set: {name} not started; it resets at {model.stamp(week.resets)}.")
    options.model = options.model or policy.MANAGER[0]
    if options.model in policy.TIERS:  # a tier word reaches claude as a model name, which it refuses
        return refuse(f"--model {options.model}: a tier, not a model; pass {policy.TIERS[options.model]}.")
    if stray := sorted(set(options.allow) - set(off)):
        return refuse(f"--allow {', '.join(stray)}: not a tool this role has off, which is {', '.join(off)}")
    try:
        steering = agent.steering(options.steer) if options.steer else ""
    except ValueError as e:
        return refuse(e)
    model_effort = (options.model, options.effort)
    if role == "manager" and model_effort != policy.MANAGER:
        print(f"use-session.py: a manager runs at {', '.join(policy.MANAGER)}: using that, not {options.model}, {options.effort}.", file=sys.stderr)
        model_effort = policy.MANAGER
    listed = session.sessions()[0]
    common = shell.asked_common_folder(options.cwd)
    team = seats.Team(common and common.parent, listed)
    cwd, trusted, trees = str(pathlib.Path(options.cwd).resolve()), shell.main_checkout(), shell.worktrees()
    returns = team.root and role == "manager" and not args.startswith("succeed ")
    if returns:
        os.chdir(team.root)  # so the board and the state are those of its own repository, not the caller's
    if refusal := second_session(name, team, options):
        sys.exit(f"use-session.py: {refusal}")
    words, workspace = args.split(), None
    if role != "manager":
        if not (row := team.live(manager := words[3])):
            sys.exit(f"use-session.py: {manager} is not live: its {role} {name} sits in its manager's workspace, so start that manager first.")
        workspace = row["workspace_id"]
    elif words[:1] == ["succeed"]:
        peer = words[1] if len(words) == 2 else ""
        if name != f"{peer}-next":
            sys.exit(f"use-session.py: {name} is not named {peer}-next, as the successor of {peer} is.")
        if not (row := team.live(peer)):
            sys.exit(f"use-session.py: {peer} is not live: start {name} only while the manager it succeeds runs.")
        workspace = None if rules.crowding(row, listed) else row["workspace_id"]
        try:
            args = f"{args} — hand-off: {write_handoff(name, peer, listed)}"
        except ValueError as e:
            sys.exit(f"use-session.py: no hand-off for {name}: {e}; nothing started.")
    pane, sent = None, False
    told = lambda: agent.kickoff(f"{args} — {steering}" if steering else args)
    if returns and (ended := seats.last_manager(name, team, board.open_tasks() or [])):
        time.sleep(RESUMING)
        listed = session.sessions()[0]
        if refusal := second_session(name, seats.Team(team.root, listed), options):
            sys.exit(f"use-session.py: {refusal}")
        anew, facts = seats.returning(ended)
        print(f"{ended.name}: {facts}" + ("; `--fresh` starts it anew." if options.fresh and not anew else "."), flush=True)
        if not (anew or options.fresh):
            return go_on(ended, told(), [tool for tool in off if tool not in options.allow])
    text = told()

    def status():
        return (session.agent(name) or {}).get("agent_status")

    def trust():  # the owner's trust is theirs to give outside this repository and its worktrees
        if agent.TRUST[0] in session.screen(name):
            if pathlib.Path(cwd) != trusted and trees not in pathlib.Path(cwd).parents:
                sys.exit(f"use-session.py: {name} waits at the folder trust dialog for {cwd}, outside this repository; the owner must accept it in its pane "
                         f"(`{session.LOOK.format(pane)}`), then send it its kick-off: {text}")
            session.send_keys(name, *agent.TRUST[1])
    try:
        place = session.open_tab(workspace, cwd, name) if workspace else session.open_workspace(cwd, model.project(name))
        session.rename(place, name)
        pane = place["pane_id"]
        session.start(name, pane, agent.KIND, agent.command(name, str(PLUGIN), *model_effort, [tool for tool in off if tool not in options.allow]), START_TIMEOUT)
        # a session a heartbeat event set working before herdr read it ready takes a typed prompt all the same
        if not wait(START_TIMEOUT, lambda: ((session.agent(name) or {}).get("interactive_ready") or status() == "working") and status() != "blocked", trust):
            raise RuntimeError(f"{name} not ready after {START_TIMEOUT:g}s")
        if text[:40] not in session.screen(name):
            if refused := session.prompt(name, text):
                raise RuntimeError(f"herdr refused the kick-off of {name}: {refused}")
            sent = True
        if not took(name, text):
            raise RuntimeError(f"{name} never took its kick-off after {START_TIMEOUT:g}s")
    except RuntimeError as e:
        look = session.LOOK.format((session.agent(name) or {}).get("pane_id", pane))
        state = (f"{name} is not live and got no kick-off; look at its pane with `{look}` before starting it again" if not session.agent(name) else
                 f"{name} is live and its kick-off was typed, but it did not start on it; look at `{look}`" if sent else
                 f"{name} is live and its pane shows its kick-off, or it is working; read `{look}` before you send anything" if text[:40] in session.screen(name) or status() == "working" else
                 f"{name} is live and got no kick-off; look at `{look}` and send it: {text}")
        sys.exit(f"use-session.py: {e}. {state}; start no second one.")
    if returns and (stale := handoff_path(name)):  # it began on none, so a later `succeed` must not take one left by a manager before it for its own; after a failed start that one may be resumed
        stale.unlink(missing_ok=True)
    print(f"{name} started in {f'a new tab of workspace {workspace}' if workspace else 'a new workspace of its own'} (pane {pane}) and took its kick-off"
          + (f", {args.rsplit(' — ', 1)[1]}." if " — hand-off: " in args else "."))


def took(name, text):
    """Whether NAME starts on the kick-off TEXT typed into it, Enter pressed again while it stays in the prompt box."""
    return wait(START_TIMEOUT, lambda: (session.agent(name) or {}).get("agent_status") not in (None, "idle") and not (agent.draft(session.screen(name, styled=True)) or "").startswith(text[:16]),
                lambda: text[:40] in session.screen(name) and session.send_keys(name, "enter"))


def go_on(seat, text, off):
    """Resume the ended manager of SEAT with the tools OFF and tell it the kick-off TEXT."""
    try:
        done = bring_back(seat, off)
    except RuntimeError as e:
        sys.exit(f"use-session.py: {seat.name} not brought back: {e}")
    refused = session.prompt(seat.name, text)
    if refused or not took(seat.name, text):
        sys.exit(f"use-session.py: {seat.name} {done}, but {f'herdr refused its kick-off: {refused}' if refused else 'it never took its kick-off'}; look at `{session.LOOK.format(seat.name)}`, start no second one and send it: {text}")
    print(f"{seat.name} {done.partition(';')[0]} and took its kick-off.")


def restore(options):
    if options.name and options.all:
        return refuse("name one session or pass --all, not both")
    if options.name and not seats.role(options.name):
        return refuse(f"{options.name} ends in no role suffix: name it {FORMS}.")
    if (root := shell.main_checkout()) is None:
        if why := shell.broken_repository():
            sys.exit(f"use-session.py: git cannot read this repository, so whose team is meant is unknown: {why}")
        return refuse("this call stands in no git repository: pass `--repository <checkout>`, whose team is meant.")

    def look():
        listed = session.sessions()[0]
        if session.live_names() is None:
            sys.exit("use-session.py: herdr gives no list, so who lives is unknown; start herdr, then run this again.")
        found = seats.Team(root, listed).look(board.tasks("open") or [], [options.name] if options.name else [])
        return [seat for seat in found if options.name in (None, seat.name)]
    found, failed, back = look(), False, []
    if (options.all or options.name) and any(seat.state == "missing" for seat in found):
        time.sleep(RESUMING)
        found = look()
    for seat in found:
        if options.name and (seat.state in ("missing", "unnamed") or seat.bare and seat.state == "back") or options.all and seat.wanted and seat.state in ("missing", "unnamed"):
            try:
                facts = ""
                if seat.state == "missing" and seats.role(seat.name) == model.Role.WORKER and not seat.tasks:  # its heartbeat would tell it to close, which puts its worktree away
                    raise RuntimeError(f"it holds no open task, so it would close itself again; give it back an open task it was the last to hold by `use-board.py decide <task> --decision \"{seat.name} holds this\" --holders {seat.name}`, then run this again, or route new work to a session you `start`")
                if seat.state == "missing" and seats.role(seat.name) == model.Role.MANAGER:
                    anew, facts = seats.returning(seat)
                    if anew and options.all:
                        name = seat.name.removesuffix("-next")
                        start(argparse.Namespace(name=name, cwd=seat.last.folder, kick_off_arguments=f"be {name} again and go on with its open tasks", model=None, effort=policy.MANAGER[1], allow=[], steer=[], fresh=False))
                        continue
                    facts += "; `restore <name>` resumes it all the same; " if anew else "; "
                told = seats.told(seat) if seat.state == "missing" and seat.tasks else None
                print(f"{'bare' if seat.bare else seat.state} {seat.name}: {facts}{revive(seat, bool(options.name))}", flush=True)
                back += [told] if told else []
            except (RuntimeError, SystemExit) as e:
                failed = True
                print(f"{'bare' if seat.bare else seat.state} {seat.name}: not brought back: {e}", flush=True)
        else:
            print(seats.described(seat), flush=True)
    if back:
        print("\n- ".join(["Once each goes on, tell the owner in one report, a line for each, asking nothing:", *back]))
    if not found:
        print("use-session.py: no open task has a holder and no session of this repository is live or a manager's, so no session is expected.")
    return 1 if failed else 0


def revive(seat, restarts):
    """Bring SEAT back by the act its state asks, a bare one restarted only when RESTARTS; what was done."""
    if seat.state == "missing":
        return bring_back(seat)
    done = []
    if seat.state == "unnamed":
        session.rename(seat.row, seat.name)
        session.name_session(seat.row["pane_id"], seat.name)
        done.append(f"named again in pane {seat.row['pane_id']}")
    if seat.bare:
        done.append(restart(seat) if restarts else f"it runs without {seats.limits(seat.name)}; to restart it with them once it is idle, run `use-session.py restore {seat.name}`")
    return "; ".join(done)


def restart(seat):
    if (status := seat.row.get("agent_status")) not in ("idle", "done"):
        return f"it runs without {seats.limits(seat.name)}, and is {status or 'in no known state'}; run this again once it is idle"
    if why := seats.unresumable(seat.name, seat.last):  # asked before it is ended, since nothing brings it back after
        raise RuntimeError(f"{why}; it still runs without {seats.limits(seat.name)}, so end it and route its work anew")
    if runs := agent.runs([seat.last.id])[seat.last.id]:  # by its processes, since its transcript still tells of work that died with herdr
        return f"it runs without {seats.limits(seat.name)}, and its background command `{runs[0][1]}` still runs, which a restart would end; run this again once that is over"
    workspace_of(seat)
    leave(seat.name, seat.row)
    if not wait(START_TIMEOUT, lambda: all(each.session != seat.last.id for each in agent.processes())):  # its process outlives its row in herdr a moment
        raise RuntimeError("it left herdr, but its process still runs; run this again once it ended")
    return bring_back(seat)


def workspace_of(seat):
    """The workspace of the manager the worker of SEAT works for, None for a manager's seat; a RuntimeError when no such manager of this repository is live."""
    if seats.role(seat.name) == model.Role.MANAGER:
        return None
    team = seats.Team(shell.main_checkout(), session.sessions()[0])
    if manager := team.live(seat.last.manager) or team.live(seats.pair(seat.last.manager)):
        return manager["workspace_id"]
    raise RuntimeError(f"its manager {seat.last.manager} is not live in this repository; bring that one back first by `use-session.py start`, or the whole team by `restore --all`")


def bring_back(seat, off=None):
    """Resume SEAT's session with the options of its role, or the tools OFF, in the pane herdr kept for it, else in a new tab beside its manager, a manager in a workspace of its own."""
    name, last, workspace = seat.name, seat.last, workspace_of(seat)
    role = seats.role(name)
    now = seats.Team(shell.main_checkout(), session.sessions()[0]).alone(name)
    if now.state in ("back", "unnamed"):
        return "it is live by now"
    if now.state == "unsure":
        raise RuntimeError("; ".join(now.signs))
    model_effort = policy.MANAGER if role == model.Role.MANAGER else (last.model, last.effort)
    place = seats.empty_pane(seat, workspace)
    kept = place is not None
    if not kept:
        place = session.open_tab(workspace, last.folder, name) if workspace else session.open_workspace(last.folder, model.project(name.removesuffix("-next")))
    session.rename(place, name)
    session.start(name, place["pane_id"], agent.KIND, [*agent.command(name, str(PLUGIN), *model_effort, agent.TOOLS_OFF[role].split(",") if off is None else off), "--resume", last.id], START_TIMEOUT)
    if not wait(START_TIMEOUT, lambda: (session.agent(name) or {}).get("interactive_ready")):
        raise RuntimeError(f"not ready after {START_TIMEOUT:g}s; look at `{session.LOOK.format(place['pane_id'])}` and start no second one")
    return f"resumed at {model_effort[0]}, {model_effort[1]} in {'its old' if kept else 'a new'} pane {place['pane_id']}; it is idle until it is told to go on"


def transcripts(handoff):
    return TRANSCRIPT_LINE.findall(handoff.partition(TRANSCRIPTS)[2])


def handoff_path(name):
    """Where the hand-off to the manager NAME, or to its successor, is kept; None in no repository."""
    folder = store.data_folder("succession")
    return folder and folder / f"{name.removesuffix('-next')}-next.md"


def write_handoff(name, peer, listed):
    """Write the hand-off NAME reads from the live PEER, and return its path; a ValueError names the field it cannot fill, so no successor starts on a partial one."""
    row = next((each for each in listed if each.get("name") == peer), {})
    session_id = (row.get("agent_session") or {}).get("value")
    if not session_id:
        raise ValueError(f"herdr gives {peer} no session id, so its transcript cannot be found")
    transcript = agent.transcript_of(session_id)
    if transcript is None:
        raise ValueError(f"{peer}'s session {session_id} has no transcript under {shell.config_folder() / 'projects'}")
    if (path := handoff_path(name)) is None:
        raise ValueError(shell.broken_repository() or "this folder is in no repository, so it has no board to summarise")
    try:
        tasks = board.tasks("open", board.scope_of({"name": peer}))
    except LookupError as e:
        raise ValueError(f"the board cannot be read: {e}") from e
    try:  # the hand-off PEER itself started on, which this one replaces
        older = transcripts(path.read_text())
    except OSError:
        older = []
    holders = lambda task: ", ".join((model.holder_values(task) or [[]])[-1]) or "nobody"
    team = [each for each in listed if each.get("name") not in (None, peer, name) and each.get("workspace_id") == row.get("workspace_id")]
    asked = [(task, question) for task in tasks for question in model.open_questions(task)]
    lines = [f"# Hand-off to {name} from {peer}", "",
             f"Read this summary first. Look up anything more by `use-session.py history {path}` with `--grep <regex>` or `--last <n>`, which prints only the "
             "owner's typed messages from the transcripts below; never read a transcript whole.", "", "## Summary", "",
             f"Open tasks ({len(tasks)}):", *([f"- #{task['number']} {task['title']}; held by {holders(task)}" for task in tasks] or ["- none"]), "",
             f"Live team ({len(team)}):", *([f"- {each['name']}: {each.get('agent_status', '-')}" for each in team] or ["- none"]), "",
             f"Open questions ({len(asked)}):", *([f"- #{task['number']}, asked of {question['fields'].get('asks') or 'its manager'}: {model.first_line(question['ask'])}"
                                                   for task, question in asked] or ["- none"]), "",
             TRANSCRIPTS, "", f"Newest first: {peer}'s, then each it succeeded from.", "",
             f"- `{transcript}` ({peer}, session {session_id})", *[f"- `{each}`" for each in older if each != str(transcript)]]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path


def unheard(name):
    return f"use-session.py: herdr gives no list, so whether {name} lives is unknown; nothing closed."


def leave(name, listed):
    """Exit the session NAME, herdr's LISTED, typing `/exit` only into an empty prompt box, and answer the dialogs that raises; its last row in herdr once it is gone."""
    draft = None

    def gone_or_box():
        nonlocal draft
        if session.find(name) == {}:
            return True
        draft = agent.draft(session.screen(name, styled=True))
        return draft is not None

    # only an empty box gets a key: telling a dialog from a menu or a draft by its words has sent keys into both
    if listed.get("agent_status") != "blocked":
        wait(DRAFT_WAIT, gone_or_box)
    if (found := session.find(name)) is None:
        sys.exit(unheard(name))
    if found:
        if draft:  # a typed /exit would be sent as one line with it
            sys.exit(f"use-session.py: {name}'s prompt box holds an unsent draft, {draft!r}, which /exit would send; nothing closed.")
        if draft is None:  # Enter in a menu or dialog picks, and may save, its highlighted row
            sys.exit(f"use-session.py: {name} shows a prompt, dialog or menu, or no prompt box, where /exit and Enter could pick from it; nothing closed.")
        if refused := session.prompt(name, agent.EXIT):
            sys.exit(f"use-session.py: herdr did not type /exit into {name}: {refused}; nothing closed.")
    answered = set()

    def dialogs():
        nonlocal listed
        listed, screen = session.agent(name) or listed, agent.dialog_region(session.screen(name))
        for text, key in agent.DIALOGS:
            if text in screen and text not in answered:
                answered.add(text)
                return session.send_keys(name, key)
    if not wait(CLOSE_TIMEOUT, lambda: session.find(name) == {}, dialogs):
        sys.exit(unheard(name) if session.find(name) is None else f"use-session.py: {name} is still live after {CLOSE_TIMEOUT:g}s; its tab stays open.")
    return listed


def unclosable(name, root):
    """Why a close of NAME from the checkout ROOT would shut another repository's session, or free the tasks of one that still runs, else None."""
    seat = seats.Team(root, session.sessions()[0]).alone(name)
    if seat.state == "unnamed":
        return f"{name} still runs, though herdr lost its name: run `use-session.py restore {name}`, then close it"
    return seats.described(seat) if seat.state == "unsure" else None


def close(options):
    name, root = options.name, shell.main_checkout()
    own = session.own_name() == name
    try:
        held = [task for task in board.tasks("open") or [] if rules.holds(task, name)]
        done_here = root is not None and model.role_of(name) == model.Role.WORKER and not held  # one still holding a task comes back to its worktree
    except (LookupError, compatibility.OtherVersion) as e:
        # an unread board may hold a question the worker waits on; outside a repository there is none to read
        if not options.force and (why := shell.broken_repository() or (e if root else None)):
            sys.exit(f"use-session.py: the board cannot be read, so what {name} holds is unknown: {why}; nothing closed. Mend the board, or pass --force.")
        held, done_here = [], False
    removes = options.remove_worktree or done_here
    asked = [(task.get("url"), model.first_line(question["ask"])) for task in held for question in model.open_questions(task)]
    if asked and not own and not options.force:
        print("\n".join(f"{url} {question}" for url, question in asked))
        return refuse(f"{name} waits on {len(asked)} open question(s) above; answer each by `decide --answers <url>`, or pass --force; nothing closed.")
    if own and not os.environ.get("TEAMWORK_CLOSE_SESSION_DETACHED"):  # detached, so it outlives the Bash call that asked for it
        log = subprocess.DEVNULL
        if root:
            (folder := shell.common_folder() / store.NAME / "close-session").mkdir(parents=True, exist_ok=True)  # by its path, since a forced close outlives a store that cannot be read
            log = open(folder / "closed.log", "a")
        # by its real path, since uv deletes the environment that ran this command when the command ends
        subprocess.Popen([os.path.realpath(sys.executable), __file__, "close", name, "--force", *(["--remove-worktree"] if options.remove_worktree else [])],
                         env={**os.environ, "TEAMWORK_CLOSE_SESSION_DETACHED": "1"}, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print(f"{name} closes once this turn ends" + (", then its landed branches and worktrees are put away" if removes else "") + (f", the output appended to {log.name}." if log != subprocess.DEVNULL else "."))
        return 0
    if session.find(name) is None:
        sys.exit(unheard(name))
    if refusal := unclosable(name, root):
        sys.exit(f"use-session.py: {refusal}; nothing closed.")
    # a list herdr does not give, as while it restarts, ends no wait below, so a session at work is never typed into nor taken for gone
    if not wait(CLOSE_TIMEOUT, lambda: (found := session.find(name)) is not None and found.get("agent_status") != "working"):
        sys.exit(unheard(name) if session.find(name) is None else f"use-session.py: {name} still at work after {CLOSE_TIMEOUT:g}s; nothing closed.")
    if (listed := session.find(name)) is None:
        sys.exit(unheard(name))
    if refusal := unclosable(name, root):  # herdr may have restarted meanwhile
        sys.exit(f"use-session.py: {refusal}; nothing closed.")
    if listed:
        listed = leave(name, listed)
        closed = session.close(listed)
        print(f"{name} exited and its {closed} closed." if closed else f"{name} exited; " + (
            f"herdr did not answer, so its own stays open, labelled {name}; close it by hand." if closed is None else "herdr shows its pane no more, so nothing more closed."))
    else:
        print(f"{name} is not live; nothing to close.")
    for task in [task for task in board.tasks("open") or [] if rules.holds(task, name)] if held else []:  # only once it is gone, so a live session keeps its tasks
        board.comment(task["number"], f"{model.ANSWER}: {name} closed, so it holds this no more.", {"holders": [one for one in model.holder_values(task)[-1] if one != name]})
    if not removes and root and model.role_of(name) == model.Role.WORKER:
        print(f"{name}: its branches and worktrees are kept, since " + (f"it still held {', '.join('#' + str(task['number']) for task in held)}" if held else "the board could not be read")
              + f"; once that is settled, run `use-landing.py remove {name}`.")
    if removes:  # from the home folder, since a removal refuses a caller standing in the worktree it removes
        sys.stdout.flush()
        python = getattr(sys, "_base_executable", None) or sys.executable  # outside uv's cache, which a detached close outlives
        return subprocess.run([python, HERE / "use-landing.py", *(["--repository", str(root)] if root else []), "remove", name], cwd=pathlib.Path.home(), timeout=CLOSE_TIMEOUT).returncode


def list_sessions(_options):
    listed, _ = session.own()
    for each in (each for each in listed if each.get("name")):
        print(each["name"], each.get("pane_id", "-"), each.get("workspace_id", "-"), each.get("agent_status", "-"))
    if not listed:
        print(f"use-session.py: {session.EMPTY}")


def hours(options):
    span = options.n or 4
    since = time.time() - span * 3600
    listed, _ = session.own()
    workers = [each["name"] for each in listed if model.role_of(each.get("name")) == model.Role.WORKER]
    found = session.hours_spent(listed, workers, span)
    for name in workers:
        if sum((spent := found.get(name, {})).values()):
            replies = agent.replies(agent.transcripts(shell.worktree(name), since), since)
            print(f"{name}: " + ", ".join(f"{state} {percent}%" for state, percent in rules.share(spent).items()) + f" of {sum(spent.values()) / 3600:.1f} hours, " + (f"{forecast.spent(replies):.2f} dollars by the public prices" if replies else "no dollars read"))
        else:
            print(f"{name}: no transcript of these hours")
    print("approximate, from each running session's transcript: a turn that waits on its own command counts as worked" if workers else "use-session.py: no worker is live.")
    print(forecast.week_words(forecast.kept_week(), time.time()))
    if workers:
        team = session.hours_spent(listed, workers, span, rules.redone(landing.records(skip=True) or [], workers, time.time()))
        logged = turns.logged(since)
        print("\n".join([*rules.lost_lines(rules.lost(logged, turns.repository())), "team: " + rules.losses_text(rules.losses(team, logged, turns.repository()))]))


def show_machine(_options):
    print("\n".join(machine.details(time.time())))


def answer(options):
    name, choice = options.name, options.choice.strip()
    live = session.agent(name)
    if not live or live.get("agent_status") != "blocked":
        sys.exit(f"use-session.py: {name} {'waits at no prompt' if live else 'is not live'}; nothing answered.")
    lines = session.screen(name).splitlines()
    first = max((at for at, line in enumerate(lines) if (found := OPTION.match(line)) and found[1] == "1"), default=None)
    if first is None:
        sys.exit(f"use-session.py: {name}'s screen shows no numbered choices; nothing answered.")
    choices = {}
    for line in lines[first:]:
        if found := OPTION.match(line):
            choices[found[1]] = found[2]
        elif line.strip():
            break
    question = next((line.strip() for line in reversed(lines[:first]) if line.strip()), "")
    if not question.startswith(PROMPTS):
        sys.exit(f"use-session.py: \"{question}\" is not on the list of prompts a manager answers; `ask` the owner.")
    if choice not in choices or any(word in choices[choice].lower().replace("’", "'") for word in WIDER):
        sys.exit(f"use-session.py: {name}'s prompt has no choice {choice} that allows only this one action (it has {', '.join(choices)}); `ask` the owner.")
    session.answer((session.agent(name) or live)["pane_id"], choice)  # send-text takes only a pane, which herdr may have moved
    print(f"{name} answered \"{question}\" with {choice}. {choices[choice]}")


def rename(options):
    """A typed `/rename` can land garbled, so the name Claude Code records is read back from the transcript, and the prompt sent again, up to three times."""
    name = options.name
    _, me = session.own_interactive()
    session_id = (me.get("agent_session") or {}).get("value")
    if not me or not session_id:
        sys.exit(f"not renamed to {name}: {'no herdr session owns this pane' if not me else 'herdr gives this session no id, so its transcript cannot be read'}")
    try:
        agent.record_name(name)
    except ValueError as e:
        sys.exit(f"not renamed to {name}: {e}")
    session.rename(me, name)
    session.name_session(me.get("name") or me["pane_id"], name)
    transcript, refused = lambda: agent.transcript_of(session_id), None
    for _ in range(3):
        # the draft is only read, never touched: a typed prompt would splice into it
        if not wait(DRAFT_WAIT, lambda: agent.draft(session.screen(name, styled=True)) in ("", None)):
            sys.exit(f"not renamed to {name}: the prompt box holds an unsent draft, which a typed prompt would splice into")
        if agent.draft(session.screen(name, styled=True)) is None:
            sys.exit(f"not renamed to {name}: its screen shows no prompt box")
        before = len(agent.titles(transcript()))
        if not (refused := session.prompt(name, f"/rename {name}")) and wait(SETTLE, lambda: agent.titles(transcript())[before:][-1:] == [name]):
            return print(f"renamed to {name}")
        time.sleep(SETTLE if refused else 0)
    sys.exit(f"not renamed to {name}: " + (f"herdr refused the prompt: {refused}" if refused else f"Claude Code recorded {agent.titles(transcript())[-1:]}"))


def tell(options):
    name = options.name
    if refusal := session.tell_refusal(name, session.agent(name)):  # first, so a Claude receiver is refused whatever the file
        sys.exit(f"not delivered to {name}: {refusal}")
    try:
        text = pathlib.Path(options.text_file).read_text().strip()
    except OSError as e:
        shell.refuse(__doc__, f"use-session.py: <text-file> {options.text_file}: cannot read it: {e.strerror}")
    delivered, how = session.tell(name, text, TELL_TIMEOUT)
    if not delivered:
        sys.exit(f"not delivered to {name}: {how}")
    print(" ".join(filter(None, ["delivered to", name, how])))


def steer(options):
    if not options.key:
        for row in agent.steering_rows():
            print(f"{row['key']}{' (alone)' if row['with'] == 'alone' else ''}: {row['case']}")
        return print("Pass the keys that fit as `--steer <key>` to `use-session.py start`, or here for the lines to `tell` a live worker.")
    try:
        print(agent.steering(options.key))
    except ValueError as e:
        return refuse(e)


def show_policy(_options):
    for name, value in vars(policy).items():
        if name.isupper() and name != "OWNER":
            print(f"{name} = {value!r}" + (f"  # the owner's word, kept in task {policy.OWNER[name]} of the plugin's own repository" if name in policy.OWNER else ""))


def pane(_options):  # the pane module watches its own session's Bash calls for this one
    print("use-session.py: the Tasks pane opens or comes forward as this call ends, in a manager session whose plugins are loaded")


def history(options):
    try:
        listed = transcripts(pathlib.Path(options.hand_off).read_text())
    except OSError as e:
        sys.exit(f"use-session.py: <hand-off> {options.hand_off}: cannot read it: {e.strerror}")
    if not listed:
        sys.exit(f"use-session.py: {options.hand_off} lists no transcript under `{TRANSCRIPTS}`; it is no hand-off.")
    try:
        pattern = re.compile(options.grep or "", re.IGNORECASE)
    except re.error as e:
        return refuse(f"--grep {options.grep}: not a regular expression: {e}")
    for gone in (each for each in listed if not pathlib.Path(each).is_file()):
        print(f"use-session.py: {gone} is gone, so its messages are not searched.", file=sys.stderr)
    found = [(pathlib.Path(each).stem[:8], said) for each in reversed(listed) for said in agent.typed(each) if pattern.search(said)]
    shown = found[-(options.last or 10):]
    for session_id, said in shown:
        print(f"[{session_id}] " + said.strip().replace("\n", "\n    "))
    print(f"history: the last {len(shown)} of {len(found)} owner messages" + (f" matching {options.grep!r}" if options.grep else "")
          + f" across {len(listed)} transcript(s), oldest first" + ("; raise --last to see earlier ones." if len(found) > len(shown) else "."))


def positive(text):
    if (n := int(text)) < 1:
        raise ValueError("not a positive count")
    return n


def remote(_options):
    on = agent.remote_control(agent.own_id())
    print("active: Remote Control is on in this session; send a `notify` push where a step says to." if on else
          "inactive: Remote Control is off in this session; send no push, and keep the step in your tab.")


shell.command(__doc__, {"start": (start, "<name> <cwd> <kick-off-arguments> --model= --effort=! --allow=* --steer=* --fresh"),
                        "close": (close, "<name> --force --remove-worktree"), "restore": (restore, "<name>? --all"), "list": (list_sessions, ""), "hours": (hours, "<n>?"), "machine": (show_machine, ""), "answer": (answer, "<name> <choice>"),
                        "rename": (rename, "<name>"), "tell": (tell, "<name> <text-file>"), "steer": (steer, "<key>..."), "policy": (show_policy, ""), "pane": (pane, ""), "remote": (remote, ""),
                        "history": (history, "<hand-off> --grep= --last=")}, types={"last": positive, "n": positive})
