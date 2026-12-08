#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Start a named agent session in herdr and send it its kick-off, placed by its role, which its kick-off arguments name:
a worker or sentinel in a new tab of its manager's workspace, a successor `<p>-next` of `succeed <p>` in a new tab of p's,
any other manager in a new workspace of its own. `--allow` turns a tool on that its role has off.

usage: start-session.py <name> <cwd> <kick-off arguments> --model <model> --effort <effort> [--allow <tool>]... [--steer <key>]... [--channel <plugin>]... [--repository <folder>]

A manager, a successor included, always runs at model opus, effort low, since it only routes and decides: each `--model` and `--effort` given for it is replaced so, and the script says so on stderr, though a tier word as its `--model` is refused as for any role.

A worker or sentinel started while its manager's heartbeat `print-team-gaps.py` runs under no process of the manager's session gets a warning on stderr naming the command that starts it.

A worker starts only on its task: kick-off arguments other than `worker <name> manager <manager> <task url>` are refused, exit 2.

`--steer` puts the steering lines of those keys (print-steering.py lists them) after the kick-off arguments; a key it refuses, exit 2, starts nothing.
`--channel` starts a sentinel listening on that channel plugin (`plugin:telegram@claude-plugins-official`), so messages sent there reach it; a plugin off Claude Code's channel allowlist starts but registers no channel; a worker or manager refuses it, exit 2, and so does an empty plugin; a plugin named twice counts once.
One bot serves one session at a time, so start at most one sentinel per channel.
`--repository` names the checkout, main or worktree, whose repository the session joins and whose worktrees its `<cwd>` may be."""
import os
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[3]  # this plugin, loaded into the new session too
sys.path.insert(0, str(ROOT / "lib"))
import agent  # noqa: E402
import background_work  # noqa: E402
import data_folder  # noqa: E402
import session  # noqa: E402
import steering_lines  # noqa: E402
import team_names  # noqa: E402
import tool_call  # noqa: E402
import usage_parser  # noqa: E402

TIERS = {"open": "fable", "deep": "opus", "mid": "sonnet", "light": "haiku"}  # agent-claude.md's Tier of a worker table
FORMS = "`<task>-worker`, `<duty>-sentinel`, `<project>-manager` or `<manager>-next`"
# kept TEAMWORK_START_SESSION_TIMEOUT as a seam: a replay waits seconds, not the time a live start gets
TIMEOUT, POLL = float(os.environ.get("TEAMWORK_START_SESSION_TIMEOUT", 120)), 1.0


def wait(name, ready, nudge, what):
    deadline = time.time() + TIMEOUT
    while time.time() < deadline:
        if ready(session.agent(name) or {}):
            return
        nudge(session.screen(name))
        time.sleep(POLL)
    raise RuntimeError(f"{name} {what} after {TIMEOUT:g}s")


def look(name, pane):
    """The command that shows NAME's pane where herdr has it now, else PANE, where it was started."""
    return session.LOOK.format((session.agent(name) or {}).get("pane_id", pane))


def trusted(folder):
    """True when FOLDER is the repository root or under its worktrees; the root is the main checkout's, also from a worktree."""
    root, trees = data_folder.main_checkout(), data_folder.worktrees()  # both None outside a repository, which no folder is inside
    return folder == root or trees in folder.parents


def accept_trust(name, cwd, kickoff):
    if not trusted(pathlib.Path(cwd)):  # a trust the owner never gave stays theirs to give
        sys.exit(f"start-session.py: {name} waits at the folder trust dialog for {cwd}, outside this repository and its worktrees; "
                 f"the owner must accept it in its pane (`{look(name, None)}`), then send it its kick-off: {kickoff}")
    session.send_keys(name, *agent.TRUST[1])


def placement(name, args, role, listed):
    """The workspace NAME joins, or None for a new one of its own, or the reason it cannot start; no caller picks, so none picks wrong."""
    words = args.split()
    live = {listed_agent.get("name"): listed_agent for listed_agent in listed}
    if role != "manager":
        manager = words[3] if len(words) > 3 and words[2] == "manager" else None
        if manager not in live:
            return None, f"{manager} is not live: its {role} {name} sits in its manager's workspace, so start that manager first."
        return live[manager]["workspace_id"], None
    if words[:1] != ["succeed"]:
        return None, None
    peer = words[1] if len(words) == 2 else ""
    if name != f"{peer}-next":
        return None, f"{name} is not named {peer}-next, as the successor of {peer} is."
    if peer not in live:
        return None, f"{peer} is not live: start {name} only while the manager it succeeds runs."
    # a predecessor crowded by another project's manager hands over into a workspace of its own
    return (None if team_names.crowding(live[peer], listed) else live[peer]["workspace_id"]), None


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    parser = usage_parser.parser(__doc__, prog="start-session.py", allow_abbrev=False)
    for field in ("name", "cwd", "args"):
        parser.add_argument(field)
    parser.add_argument("--model", required=True)  # no default: the caller picks per role
    parser.add_argument("--effort", required=True)
    parser.add_argument("--allow", action="append", default=[], metavar="TOOL")  # its subagents lack a tool their session lacks: grant it per root task
    parser.add_argument("--steer", action="append", default=[], metavar="KEY")
    parser.add_argument("--channel", action="append", default=[], metavar="PLUGIN")
    options = parser.parse_args(data_folder.enter(args, __doc__))
    try:
        steering = steering_lines.lines(options.steer) if options.steer else ""
    except ValueError as e:
        print(f"start-session.py: {e}", file=sys.stderr)
        return 2
    role = next((candidate for candidate in ("worker", "sentinel") if options.args.startswith(candidate + " ")), "manager")
    named_role = team_names.role(options.name.removesuffix("-next"))
    if options.args.split()[4:6] == ["set", "remote"]:  # a stale kick-off line must fail, not start a herdr session where its sender expects a cloud one
        print("start-session.py: set remote: every session runs in herdr; leave out `set remote`.", file=sys.stderr)
        return 2
    if named_role is None:  # the heartbeat, hooks and branch cleanup know a role by its name's suffix
        print(f"start-session.py: {options.name} ends in no role suffix: name it {FORMS}.", file=sys.stderr)
        return 2
    if named_role != role:  # a worker or sentinel read as a manager would get a workspace of its own, outside its team
        print(f"start-session.py: {options.name} is named a {named_role} but its kick-off arguments start a {role}: "
              f"a worker or sentinel kick-off begins `worker <name> manager <manager>` or `sentinel <name> manager <manager>`.", file=sys.stderr)
        return 2
    task = (options.args.split()[4:5] or [""])[0]
    if role != "manager" and task.startswith("git+file:") and "teamwork-blackboard" in task and not re.search(r"/\d+(#comment-\d+)?[,.:;]?$", task):  # an unset variable sent `.../undefined`, and the worker started with no task
        print(f"start-session.py: {task} names no task: pass the url `use-board.py file` printed, after checking its exit code.", file=sys.stderr)
        return 2
    if options.model in TIERS:  # a tier word reaches claude as a model name, and the session stops at "issue with the selected model"
        print(f"start-session.py: --model {options.model}: a tier, not a model; pass {TIERS[options.model]}.", file=sys.stderr)
        return 2
    if options.channel and role != "sentinel":  # a channel delivers messages at any time, which only a sentinel's standing duty waits for
        print(f"start-session.py: --channel: only a sentinel listens on a channel, and {options.name} is a {role}.", file=sys.stderr)
        return 2
    if "" in options.channel:
        print("start-session.py: --channel: a plugin name is empty.", file=sys.stderr)
        return 2
    options.channel = list(dict.fromkeys(options.channel))  # a plugin named twice would reach `--channels` twice
    role_off = agent.TOOLS_OFF[role].split(",")
    if stray := sorted(set(options.allow) - set(role_off)):
        print(f"start-session.py: --allow {', '.join(stray)}: not a tool this role has off, which is {', '.join(role_off) or 'none'}", file=sys.stderr)
        return 2
    if role == "manager" and (options.model, options.effort) != ("opus", "low"):  # a manager that reads the agent adapter's Tier by work lines would pass high
        print(f"start-session.py: a manager runs at opus, low: using that, not {options.model}, {options.effort}.", file=sys.stderr)
        options.model, options.effort = "opus", "low"
    off = [tool for tool in role_off if tool not in options.allow]
    # a worker started on words has no task to read, hold or be judged by, and one on a url typed by hand, such as an issue page, reads no task on the board
    if role == "worker" and not re.fullmatch(r"worker \S+ manager \S+ git\+file://\S*/refs/teamwork-blackboard/(\S+/)?\d+(#comment-\d+)?", options.args):
        print("start-session.py: a worker starts on its task: its kick-off arguments are exactly `worker <name> manager <manager> <task url>`, the url copied from the board; file the task first.", file=sys.stderr)
        return 2
    listed = session.sessions()[0]
    if any(listed_agent.get("name") == options.name for listed_agent in listed):
        sys.exit(f"start-session.py: {options.name} is already live: hand it the work instead of starting another.")
    workspace, refusal = placement(options.name, options.args, role, listed)
    if refusal:
        sys.exit(f"start-session.py: {refusal}")
    if workspace and (manager_id := next((listed_agent.get("agent_session") or {} for listed_agent in listed if listed_agent.get("workspace_id") == workspace and team_names.role(listed_agent.get("name")) == "manager"), {}).get("value")) \
            and not background_work.heartbeat_running(manager_id):  # a worker started with no heartbeat running goes unwatched for as long as that lasts
        print(f"start-session.py: warning: the heartbeat of the manager of {options.name} is not running, so no gap of its team is shown, and the plugin starts it only when a session starts: "
              f"restart that manager by `succeed <name>`, or until then run `{ROOT}/monitors/print-team-gaps.py` in its session with the Monitor tool, again at each expiry, since a Monitor ends within 30 minutes.", file=sys.stderr)
    text = agent.kickoff(f"{options.args} — {steering}" if steering else options.args)
    trust = agent.TRUST[0]
    pane, sent = None, False
    try:
        cwd = str(pathlib.Path(options.cwd).resolve())
        place = session.open_tab(workspace, cwd, options.name) if workspace else session.open_workspace(cwd, team_names.project(options.name))
        session.rename(place, options.name)
        pane = place["pane_id"]
        session.start(options.name, pane, agent.KIND, agent.command(options.name, str(ROOT), options.model, options.effort, off, options.channel), TIMEOUT)
        # from here the name is the target, which herdr resolves on each call, since it may move the pane
        # a session a heartbeat event set working before herdr read it ready never reads ready, and takes a typed prompt all the same
        wait(options.name, lambda state: (state.get("interactive_ready") or state.get("agent_status") == "working") and state.get("agent_status") != "blocked",  # trust dialog
             lambda screen: trust in screen and accept_trust(options.name, cwd, text), "not ready")
        if text[:40] not in session.screen(options.name):  # the one prompt a session is sent: its kick-off
            if refusal := session.prompt(options.name, text):  # a working session would read as started with no kick-off
                raise RuntimeError(f"herdr refused the kick-off of {options.name}: {refusal}")
            sent = True
        # a session working before the prompt shows no change of status, so its box must not still hold the kick-off
        wait(options.name, lambda state: state.get("agent_status") not in (None, "idle")
             and not (agent.draft(session.screen(options.name, styled=True)) or "").startswith(text[:16]),  # typed but unsent: press Enter
             lambda screen: text[:40] in screen and session.send_keys(options.name, "enter"), "never took its kick-off")
    except tool_call.NoAnswer:  # what the session holds is unknown
        raise
    except RuntimeError as e:
        if not session.agent(options.name):
            state = f"{options.name} is not live and got no kick-off; " + (f"look at its pane with `{look(options.name, pane)}` before starting it again" if pane else "no pane was opened for it")
        elif sent:
            state = f"{options.name} is live and its kick-off was typed, but it did not start on it; look at its pane with `{look(options.name, pane)}`, and start no second one"
        elif text[:40] in session.screen(options.name) or (session.agent(options.name) or {}).get("agent_status") == "working":  # it may run its kick-off already
            state = f"{options.name} is live and its pane shows its kick-off, or it is working; read its pane with `{look(options.name, pane)}` before you send anything, and start no second one"
        else:
            state = f"{options.name} is live and got no kick-off; start no second one, look at its pane with `{look(options.name, pane)}` and send it: {text}"
        sys.exit(f"start-session.py: {e}. {state}.")
    where = f"a new tab of workspace {workspace}" if workspace else "a new workspace of its own"
    print(f"{options.name} started in {where} (pane {pane}) and took its kick-off.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
