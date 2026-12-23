#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Do one session operation in herdr: start, close, restore, list, answer, rename or tell a session, and print the steering lines, the pane call, Remote Control or a hand-off's history.

usage: use-session.py start <name> <cwd> <kick-off arguments> --model <model> --effort <effort> [--allow <tool>]... [--steer <key>]...
usage: use-session.py close <name> [--force] [--remove-worktree]
usage: use-session.py restore [<name>]
usage: use-session.py list
usage: use-session.py answer <name> <choice>
usage: use-session.py rename <name>
usage: use-session.py tell <name> <text-file>
usage: use-session.py steer [<key>...]
usage: use-session.py policy
usage: use-session.py pane
usage: use-session.py remote
usage: use-session.py history <hand-off> [--grep <regex>] [--last <n>]

`--repository <folder>` names the checkout whose repository a session joins. `start` places a worker in its manager's workspace, a successor
`<p>-next` (`succeed <p>`) in p's unless another project's manager shares it, any other manager in a workspace of its own, and sends its kick-off; a successor's
kick-off ends `hand-off: <file>`, the file `succession/<p>-next.md` of the repository's `.git/teamwork/` it writes first from herdr's session id of p and the board: a summary of the open
tasks, p's live team and the open questions, then p's transcript and those p succeeded from, newest first, refusing to start with a field it cannot fill; a worker
starts only on `worker <name> manager <manager> <task url>`, in its own worktree `.claude/worktrees/<name>`, a manager always at {MANAGER}; `--allow` turns on a tool its role has off, unless a settings deny rule keeps it off. `close` waits while the
session works, exits it only once its prompt box reads empty, answers the dialogs that raises, closes its tab and, once it is gone, drops its name from each open task's holders, refusing while a task it holds has an open
question or the board cannot be read, unless `--force`; closing itself it runs
detached, appending to `.git/teamwork/close-session/closed.log`, and `--remove-worktree` then runs `use-landing.py remove <name>`. `restore` works out who the team is
from the board's holders, the names sessions kept, their transcripts and their processes, and prints one line per session, whether it is back or missing; with
a name it adds the calls that bring that one back with its role's options, for you to run, and starts and ends nothing itself. `answer` picks a choice that
allows only the one action asked. `tell` types the file into a non-Claude session once it is idle. `policy` prints each value of the work policy, one the owner
set with the task that keeps their word. `pane` asks the Tasks pane to open or come forward.
`history` prints the owner's typed messages in a hand-off's transcripts, oldest first, only those `--grep` matches (any case), the last `--last` of them, 10 by
default, so a successor looks up what it needs and never reads a transcript whole."""
import os
import pathlib
import re
import shlex
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
PLUGIN = HERE.parents[2]  # loaded into the new session too
sys.path.insert(0, str(PLUGIN / "lib"))
import agent  # noqa: E402
import board  # noqa: E402
import landing  # noqa: E402
import model  # noqa: E402
import policy  # noqa: E402
import rules  # noqa: E402
import seats  # noqa: E402
import session  # noqa: E402
import shell  # noqa: E402
import store  # noqa: E402

shell.require_values()
__doc__ = __doc__.format(MANAGER=", ".join(policy.MANAGER))
FORMS = "`<task>-worker`, `<project>-manager` or `<manager>-next`"
WORKER_KICKOFF = re.compile(r"worker \S+ manager \S+ git\+file://\S*/refs/teamwork-blackboard/(\S+/)?\d+(#comment-\d+)?")
# kept TEAMWORK_START_SESSION_TIMEOUT as a seam: a replay waits seconds, not the time a live session gets
# kept TEAMWORK_CLOSE_SESSION_TIMEOUT as a seam: the same
# kept TEAMWORK_TELL_SESSION_TIMEOUT as a seam: the same
# kept TEAMWORK_RENAME_SESSION_DRAFT_WAIT as a seam: the same
START_TIMEOUT = float(os.environ.get("TEAMWORK_START_SESSION_TIMEOUT", 120))
CLOSE_TIMEOUT = float(os.environ.get("TEAMWORK_CLOSE_SESSION_TIMEOUT", 3600))
TELL_TIMEOUT = float(os.environ.get("TEAMWORK_TELL_SESSION_TIMEOUT", 600))
DRAFT_WAIT = float(os.environ.get("TEAMWORK_RENAME_SESSION_DRAFT_WAIT", 30))  # the owner's time to send or clear a draft, or a prompt box's to show, before a rename or close gives up
SETTLE = 8  # seconds Claude Code takes to record a name, measured at 1-6
PROMPTS = ("Do you want to proceed?", "Do you want to make this edit", "Do you want to create")  # the tool prompts a manager may answer
WIDER = ("don't ask again", "always allow", "allow all", "during this session")  # a choice granting later actions too
OPTION = re.compile(r"^\s*(?:[>❯›]\s*)?(\d+)\.\s+(.*\S)\s*$")
TRANSCRIPTS = "## Transcripts"  # the hand-off's deeper layer, below its summary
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


def start(options):
    name, args = options.name, options.kick_off_arguments
    role = "worker" if args.startswith("worker ") else "manager"
    off = agent.TOOLS_OFF[role].split(",")
    if (named := model.role_of(name.removesuffix("-next"))) is None:  # the heartbeat and hooks know a role by its name's suffix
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
    live = {each.get("name"): each for each in listed}
    if name in live:
        sys.exit(f"use-session.py: {name} is already live: hand it the work instead of starting another.")
    words, workspace = args.split(), None
    if role != "manager":
        if (manager := words[3] if words[2:3] == ["manager"] else None) not in live:
            sys.exit(f"use-session.py: {manager} is not live: its {role} {name} sits in its manager's workspace, so start that manager first.")
        workspace = live[manager]["workspace_id"]
    elif words[:1] == ["succeed"]:
        peer = words[1] if len(words) == 2 else ""
        if name != f"{peer}-next":
            sys.exit(f"use-session.py: {name} is not named {peer}-next, as the successor of {peer} is.")
        if peer not in live:
            sys.exit(f"use-session.py: {peer} is not live: start {name} only while the manager it succeeds runs.")
        workspace = None if rules.crowding(live[peer], listed) else live[peer]["workspace_id"]
        try:
            args = f"{args} — hand-off: {write_handoff(name, peer, listed)}"
        except ValueError as e:
            sys.exit(f"use-session.py: no hand-off for {name}: {e}; nothing started.")
    text = agent.kickoff(f"{args} — {steering}" if steering else args)
    cwd, pane, sent = str(pathlib.Path(options.cwd).resolve()), None, False

    def status():
        return (session.agent(name) or {}).get("agent_status")

    def trust():  # the owner's trust is theirs to give outside this repository and its worktrees
        if agent.TRUST[0] in session.screen(name):
            if pathlib.Path(cwd) != shell.main_checkout() and shell.worktrees() not in pathlib.Path(cwd).parents:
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
        # typed but left in its box: press Enter
        if not wait(START_TIMEOUT, lambda: status() not in (None, "idle") and not (agent.draft(session.screen(name, styled=True)) or "").startswith(text[:16]),
                    lambda: text[:40] in session.screen(name) and session.send_keys(name, "enter")):
            raise RuntimeError(f"{name} never took its kick-off after {START_TIMEOUT:g}s")
    except RuntimeError as e:
        look = session.LOOK.format((session.agent(name) or {}).get("pane_id", pane))
        state = (f"{name} is not live and got no kick-off; look at its pane with `{look}` before starting it again" if not session.agent(name) else
                 f"{name} is live and its kick-off was typed, but it did not start on it; look at `{look}`" if sent else
                 f"{name} is live and its pane shows its kick-off, or it is working; read `{look}` before you send anything" if text[:40] in session.screen(name) or status() == "working" else
                 f"{name} is live and got no kick-off; look at `{look}` and send it: {text}")
        sys.exit(f"use-session.py: {e}. {state}; start no second one.")
    print(f"{name} started in {f'a new tab of workspace {workspace}' if workspace else 'a new workspace of its own'} (pane {pane}) and took its kick-off"
          + (f", {args.rsplit(' — ', 1)[1]}." if " — hand-off: " in args else "."))


def restore(options):
    if options.name and not seats.role(options.name):
        return refuse(f"{options.name} ends in no role suffix: name it {FORMS}.")
    if (root := shell.main_checkout()) is None:
        return refuse("this call stands in no git repository: pass `--repository <checkout>`, whose team is meant.")
    listed = session.sessions()[0]
    if session.live_names() is None:
        sys.exit("use-session.py: herdr gives no list, so who lives is unknown; start herdr, then run this again.")
    found = seats.Team(root, listed).look(board.tasks("open") or [], [options.name] if options.name else [])
    for seat in found:
        if options.name in (None, seat.name):
            print(seats.described(seat))
    if options.name and (steps := by_hand(next(seat for seat in found if seat.name == options.name))):
        print("\n".join(steps))
    if not found:
        print("use-session.py: no open task has a holder and no session of this repository is live or a manager's, so no session is expected.")


def by_hand(seat):
    """The calls that bring SEAT back under its name with the options of its role, [] when it needs none or none can."""
    if seat.state == "unnamed":
        return [f"Name it again: herdr agent rename {seat.row['pane_id']} {seat.name}"]
    if not (seat.state == "missing" or seat.state == "back" and seat.bare):
        return []
    if why := seats.unresumable(seat.name, seat.last):
        return [f"It cannot be resumed, since {why}: leave it running, or end it and route its work anew."]
    role = seats.role(seat.name)
    model_effort = policy.MANAGER if role == model.Role.MANAGER else (seat.last.model, seat.last.effort)
    words = shlex.join([agent.KIND, *agent.command(seat.name, str(PLUGIN), *model_effort, agent.TOOLS_OFF[role].split(",")), "--resume", seat.last.id])
    beside = "a tab of its own" if role == model.Role.MANAGER else f"a tab beside {seat.last.manager}"
    return [("Exit it by `/exit` once it is idle, then in its pane run: " if seat.bare else f"In {beside}, unless herdr is still resuming its sessions, run: ") + f"cd {shlex.quote(seat.last.folder)} && {words}",
            f"Then run `use-session.py restore {seat.name}` again: herdr lists it with no name at first."]


def transcripts(handoff):
    """The transcript paths a hand-off's text lists, newest first."""
    return TRANSCRIPT_LINE.findall(handoff.partition(TRANSCRIPTS)[2])


def write_handoff(name, peer, listed):
    """Write the hand-off NAME reads from PEER and return its path; a ValueError names the field it cannot fill, so no successor starts on a partial one."""
    by_name = {each.get("name"): each for each in listed}
    session_id = (by_name[peer].get("agent_session") or {}).get("value")
    if not session_id:
        raise ValueError(f"herdr gives {peer} no session id, so its transcript cannot be found")
    transcript = agent.transcript_of(session_id)
    if transcript is None:
        raise ValueError(f"{peer}'s session {session_id} has no transcript under {shell.config_folder() / 'projects'}")
    if (folder := store.data_folder("succession")) is None:
        raise ValueError(shell.broken_repository() or "this folder is in no repository, so it has no board to summarise")
    try:
        tasks = board.tasks("open") or []
    except LookupError as e:
        raise ValueError(f"the board cannot be read: {e}") from e
    path = folder / f"{name}.md"
    try:  # the hand-off PEER itself started on, under this same name, which this one replaces
        older = transcripts(path.read_text())
    except OSError:
        older = []
    holders = lambda task: ", ".join((model.holder_values(task) or [[]])[-1]) or "nobody"
    team = [each for each in listed if each.get("name") not in (None, peer, name) and each.get("workspace_id") == by_name[peer].get("workspace_id")]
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
    folder.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")
    return path


def close(options):
    name, root = options.name, shell.main_checkout()
    own = session.own_name() == name
    try:
        held = [task for task in board.tasks("open") or [] if rules.holds(task, name)]
    except LookupError as e:
        # an unread board may hold a question the worker waits on; outside a repository there is none to read
        if not options.force and (why := shell.broken_repository() or (e if root else None)):
            sys.exit(f"use-session.py: the board cannot be read, so what {name} holds is unknown: {why}; nothing closed. Mend the board, or pass --force.")
        held = []
    asked = [(task.get("url"), model.first_line(question["ask"])) for task in held for question in model.open_questions(task)]
    if asked and not own and not options.force:
        print("\n".join(f"{url} {question}" for url, question in asked))
        return refuse(f"{name} waits on {len(asked)} open question(s) above; answer each by `decide --answers <url>`, or pass --force; nothing closed.")
    if own and not os.environ.get("TEAMWORK_CLOSE_SESSION_DETACHED"):  # detached, so it outlives the Bash call that asked for it
        log = subprocess.DEVNULL
        if root:  # nothing reads the detached run's output, a refusal included, so it goes to a file
            (folder := shell.common_folder() / store.NAME / "close-session").mkdir(parents=True, exist_ok=True)  # by its path, since a forced close outlives a store that cannot be read
            log = open(folder / "closed.log", "a")
        subprocess.Popen([sys.executable, __file__, "close", name, "--force", *(["--remove-worktree"] if options.remove_worktree else [])],
                         env={**os.environ, "TEAMWORK_CLOSE_SESSION_DETACHED": "1"}, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        print(f"{name} closes once this turn ends" + (", then its worktree is removed" if options.remove_worktree else "") + (f", the output appended to {log.name}." if log != subprocess.DEVNULL else "."))
        return 0
    silent = f"use-session.py: herdr gives no list, so whether {name} lives is unknown; nothing closed."
    if session.find(name) is None:
        sys.exit(silent)
    # a list herdr does not give, as while it restarts, ends no wait below, so a session at work is never typed into nor taken for gone
    if not wait(CLOSE_TIMEOUT, lambda: (found := session.find(name)) is not None and found.get("agent_status") != "working"):
        sys.exit(f"use-session.py: {name} still at work after {CLOSE_TIMEOUT:g}s; nothing closed.")
    if (listed := session.find(name)) is None:
        sys.exit(silent)
    if listed:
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
            sys.exit(silent)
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
            sys.exit(f"use-session.py: {name} is still live after {CLOSE_TIMEOUT:g}s; its tab stays open.")
        closed = session.close(listed)
        print(f"{name} exited and its {closed} closed." if closed else f"{name} exited; " + (
            f"herdr gave no list of panes, so its own stays open, labelled {name}; close it by hand." if closed is None else "herdr shows its pane no more, so nothing more closed."))
    else:
        print(f"{name} is not live; nothing to close.")
    for task in [task for task in board.tasks("open") or [] if rules.holds(task, name)] if held else []:  # only once it is gone, so a live session keeps its tasks
        board.comment(task["number"], f"{model.ANSWER}: {name} closed, so it holds this no more.", {"holders": [one for one in model.holder_values(task)[-1] if one != name]})
    if options.remove_worktree:  # from the home folder, since a removal refuses a caller standing in the worktree it removes
        sys.stdout.flush()
        python = getattr(sys, "_base_executable", None) or sys.executable  # outside uv's cache, which a detached close outlives
        return subprocess.run([python, HERE / "use-landing.py", *(["--repository", str(root)] if root else []), "remove", name], cwd=pathlib.Path.home(), timeout=CLOSE_TIMEOUT).returncode


def list_sessions(_options):
    listed, _ = session.own()
    for each in (each for each in listed if each.get("name")):
        print(each["name"], each.get("pane_id", "-"), each.get("workspace_id", "-"), each.get("agent_status", "-"))
    if not listed:
        print(f"use-session.py: {session.EMPTY}")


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


shell.command(__doc__, {"start": (start, "<name> <cwd> <kick-off-arguments> --model=! --effort=! --allow=* --steer=*"),
                        "close": (close, "<name> --force --remove-worktree"), "restore": (restore, "<name>?"), "list": (list_sessions, ""), "answer": (answer, "<name> <choice>"),
                        "rename": (rename, "<name>"), "tell": (tell, "<name> <text-file>"), "steer": (steer, "<key>..."), "policy": (show_policy, ""), "pane": (pane, ""), "remote": (remote, ""),
                        "history": (history, "<hand-off> --grep= --last=")}, types={"last": positive})
