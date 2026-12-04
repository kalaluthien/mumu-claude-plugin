# Plan: move teamwork and homework from herdr to herdr-core

Task: git+file:///Users/hyungmokim/workspace/plugins/.git/refs/teamwork-blackboard/teamwork/1707. Probed on 2026-12-04 with herdr-core `hc 0.1.23` (source `herdrdev/herdr-core` at `53ff0d0`) beside herdr 0.9.5, on base `4daf6f855`.

## How the probes ran

- `hc` was installed with the project's own `distribution/install.sh`, `HC_INSTALL_DIR` set to a scratch folder outside `$HOME`, so no `Herdr Core.app`, no `~/.local/bin/hc` and no started core (`install.sh:82-85,104`).
- Every call went through [run-isolated-hc.sh](herdr-core-probes/run-isolated-hc.sh): `XDG_STATE_HOME`, `XDG_CONFIG_HOME`, `XDG_DATA_HOME`, `XDG_RUNTIME_DIR`, `HC_SOCKET` and `HC_SESSION=probe` all under the scratch folder, every `HERDR_*` variable unset; `config.toml` held `notes = false`.
- Checked after the first start: the core (pid 81803, parent 1, a one-shot launchd job with `KeepAlive` false) listened only on the scratch socket (`lsof`), and `~/.config/herdr-core`, `~/.local/state/herdr-core` and `~/Library/Application Support/herdr-core` did not exist. herdr's folder `~/.config/herdr` was only listed.
- Claude Code ran inside hc only after the owner's yes (task comment-3), with a `herdr` shim first on `PATH` that logs and refuses; `command -v herdr` inside the terminal printed the shim. The shim logged 0 calls.
- At the end: every terminal killed and removed, `hc server stop` → `{"stopped":true}`, no `herdr-core` process left.
- Logs, in run order: [probe-setup.log](herdr-core-probes/probe-setup.log) (the start checks above, the help texts and the schema's 36 methods), [probe-shell.log](herdr-core-probes/probe-shell.log), [probe-more.log](herdr-core-probes/probe-more.log), [probe-claude.log](herdr-core-probes/probe-claude.log), [-2](herdr-core-probes/probe-claude-2.log), [-3](herdr-core-probes/probe-claude-3.log), [-4](herdr-core-probes/probe-claude-4.log). `<probe-home>` stands for the scratch folder.

## 1. Where the plugins use herdr

37 files, 297 lines (`git grep -c -i herdr`); 14 files are live code, the rest prose, fixtures, checks and docs. Every live call is in these files; every other module goes through the session port `teamwork/lib/session.py:14` (`import session_herdr as adapter`).

| file | what it does with herdr |
| --- | --- |
| `teamwork/lib/session_herdr.py` | the session adapter: every row of table 2 marked SH |
| `teamwork/lib/message_herdr.py` | `tell` to a non-Claude session: reads `agent_status`, calls `wait_idle`, `prompt`, `screen` (lines 14-55) |
| `teamwork/lib/session.py` | picks the adapter, fixed to herdr (line 14) |
| `teamwork/lib/install_line.py` | `which herdr` at SessionStart through `NEEDS` (lines 4, 9; `route-event.py:349`) |
| `teamwork/lib/team_gaps.py`, `team_names.py` | read `pane_id`, `tab_id`, `workspace_id`, `agent_status`, tab `label` |
| `teamwork/skills/kick-off/scripts/{start-session,close-session,list-sessions,answer-prompt}.py` | call the port; `start-session.py:53` prints `LOOK` (`herdr pane read`) |
| `teamwork/skills/kick-off/references/adapters/session-herdr/scripts/rename-session.py` | `agent rename` (line 75), `/rename` prompt (line 82) |
| `teamwork/hooks/route-event.py`, `teamwork/monitors/print-team-gaps.py` | read the list through the port (353; 127-128) |
| `homework/skills/wrap-up/scripts/start-dreamer.py`, `close-dreamer.py` | their own `herdr(*words)` helpers (37-40; 22-25): `agent list`, `agent start`, `agent prompt`, `pane get`, `tab create`, `tab close`, `HERDR_PANE_ID` |
| `teamwork/skills/kick-off/fixtures/fake-herdr/herdr` | the fake: 18 verb pairs, state in `TEAMWORK_FAKE_HERDR_STATE`, refuses every other call |
| fixtures and checks | `teamwork/lib/replay_probe.py:28,158-161,276-281`, `teamwork/hooks/fixtures/replay-task-pane.ts:96-98`, `teamwork/monitors/fixtures/replay-heartbeat-failures.py`, `.github/check-repository.py:840`, `.github/fixtures/replay-runner-offline.py`, `.github/list-misnamed.py:29` (`HERDR_` prefix) |
| prose | `references/adapters/session-herdr.md`, `message-herdr.md`, `adapters.md`, `protocol.md` (pane, tab, workspace), `README.md:48` |

The full table with every call site is [herdr-inventory.md](herdr-core-probes/herdr-inventory.md).

## 2. Each herdr call and its herdr-core counterpart

Probe: the log and command that showed it. SH = `teamwork/lib/session_herdr.py`, HW = homework's dreamer scripts.

| herdr call (flags; fields or errors read) | used at | herdr-core counterpart | probe |
| --- | --- | --- | --- |
| `agent list` → `result.agents[]`: `name`, `agent`, `pane_id`, `tab_id`, `workspace_id`, `agent_status`, `agent_session.value`, `interactive_ready` | SH:25,45; HW close:35, start:93 | `hc ls --json` gives only `address`, `name`, `agent`, `cwd`, `state`, `turn`; status and labels need `hc get <t> --json` per terminal (`status.state`, `status.app`, `labels`, `foreground.argv`, `title`) or one `hc events` stream. No session id, no layout ids. | shell log: `ls --json`, `get probe-sh --json` |
| `agent_status` `idle`/`working`/`blocked`/`done` | SH, message_herdr:28, team_gaps | `status.state` from OSC 7501: Claude Code 2.1.336 reports `idle` at start, `done` after a turn, `blocked` with `kind: question` and `msg` at a dialog; `null` for a plain shell and after `/exit` | claude log: `get` → `{"app":"claude-code","state":"idle"}`; -2: `"state":"done"`; -3: `"state":"blocked","kind":"question"` |
| `agent_session.value` (own session by `CLAUDE_CODE_SESSION_ID`) | SH:27,31 | missing. hc shows the session id nowhere (`get` JSON has none); Claude printed it only at exit (`--resume 30fd243e-…`). Workaround: start Claude with `--session-id <uuid>` and `hc run --label session=<uuid>` | claude -4: `read` after `/exit`; schema has no session field |
| `HERDR_PANE_ID` (own pane) | SH:30; HW close:60, start:86 | `HC_TERMINAL_ID`, set in every hc terminal (`t1`), absent in `hc exec`. The terminal showed no `HERDR_PANE_ID`, but the probe wrapper had unset every `HERDR_*` before starting the core, so whether hc strips them by itself is unshown (its changelog 0.1.23 says terminals start from the login environment) | shell log: `HCID=t1`; more log: `exec` → `HCID=none` |
| `interactive_ready` | SH (list) | missing; `status.state` `idle` after start stands in | claude log: `idle` 8 s after start |
| `agent start <name> --kind --pane --timeout -- argv`; errors `agent_pane_busy`, `agent_not_ready`, `timeout`, `agent_name_taken` | SH:86; HW start:62 | `hc run --bg --name <n> --cwd <dir> --label … [--no-parent] -- argv`: starts a new terminal, no pane to fill, so no busy-pane retry; name rule 1-32 of `a-z0-9-_.`; `name_taken` exit 1, bad name `invalid_params` exit 6 | shell log: `run` twice, `Bad_Name`. Claude's folder-trust dialog, which herdr reports as `agent_not_ready`, was not seen: the probe folder was already trusted; in hc it likely shows as `blocked`, unprobed (section 6) |
| `agent prompt <pane> <text>` → `agent_blocked`, `agent_pane_closed`, `agent_not_found` | SH:109; message_herdr:34; close-session:39; HW start:121 | `hc send <t> <text> --json`: blocked → `kind: blocked` exit 9; unknown → `not_found` exit 3; finished → `finished` exit 11; `--if idle` refuses `done` (exit 10), so a ready check must accept `idle` or `done` itself | claude -3: `send` while blocked; shell log: `send nonexistent`; more log: `send` after exit; claude -2: `--if idle` on `done` |
| `agent wait <n> --until idle --until done --timeout <ms>` | SH:128; message_herdr:30 | `hc wait <t> --timeout <s> --json`: returns at the next status stop with `status` `done` or `blocked`; seconds, not ms; `--output X` for plain programs. A timeout also exits 0, with `"ended":false,"reason":"timeout"`, so the adapter must read `reason` and `status`, never the exit code, where `wait_idle` reads the exit code today | claude -2, -3: `wait` → `done`, then `blocked`; more log: `--output DONE-MARK`; shell log: `wait --output HCID= --timeout 10` → `"reason":"timeout"`, exit 0 |
| `agent read <pane> --source visible [--ansi]` | SH:55 | `hc read <t>` prints the screen; `--lines N` adds history; no ANSI option in `read --help` | shell log: `read`; probe-setup log: `hc read --help` |
| `agent send-keys <pane> <keys…>` | SH:119; start-session:66,171; close-session:45 | `hc keys <t> <keys…>` with names `enter`, `esc`, `up`, `ctrl+c`, letters, digits | shell log: `keys … enter`; claude -4: `keys 1` |
| `pane send-text <pane> <digit>` (choice without Enter) | SH:123 | `hc keys <t> 1` picks a dialog choice; status went `blocked` → `done` | claude -4: `keys probe-claude 1` |
| `agent rename`, `pane rename`, `tab rename` | SH:78-79,101; rename-session:75 | no rename of an hc name: `label name=x` changes a label only, `get x` → `not_found`. Claude's `/rename x` sets the terminal `title` to `x`, but Claude also retitles each turn. Workaround: a label `teamwork-name=<n>` plus `/rename` | more log: `label probe-b name=renamed`, `get renamed`; claude -4: `"title":"probe-renamed"` |
| `pane list` → `panes[]` `label`, `pane_id`, `tab_id`, `workspace_id`; `pane close` | SH:138-152 | `hc kill <t>` then `hc rm <t>`; `ls --all` shows `finished` with `reason` | shell log: `kill`, `rm`, `ls --all` |
| `pane get <pane>` → `pane.workspace_id` | HW start:105 | missing; a `workspace` label read by `hc get` stands in | more log: `ls --label workspace=teamwork` |
| `tab create --workspace --cwd --label --no-focus` → `root_pane`; `workspace create`; `tab list --workspace` → `tabs[].label`; `tab close`, `workspace close`; `workspace rename` (prose only) | SH:59,70,74,152; HW | missing in hc: it has no tabs, panes or workspaces (`hc --help`; schema has 36 methods, none for layout). Grouping by labels works: `run --label workspace=<p> --label tab=<n>`, `ls --label workspace=<p>`. Visible layout lives only in the desktop app (`herdr-app do tab.new`, per #1373), not probed | more log: `ls --label … --table`; `schema.json` method list |
| `which herdr` (`NEEDS`) | install_line:9; HW start:90 | `which hc` (or `herdr-core`) | `--version` → `hc 0.1.23` |
| event stream: none used today | | `hc events --terminal <t> --json`: JSON lines for `foreground` and `finished`, could replace polling `agent list` | more log: events seen |

Totals, of the 20 herdr commands: 5 map one to one (`agent read`, whose `--ansi` colour stays unprobed as section 6 says, `agent send-keys`, `pane read`, `pane send-text` → `keys`, `pane close` → `kill` and `rm`); 4 map with changed flags, fields or errors (`agent list`, `agent start`, `agent prompt`, `agent wait`); 11 have no hc command and are rebuilt on labels (every `tab` and `workspace` command, `agent rename`, `pane rename`, `pane list`, `pane get`). Beside the commands, the session id and `interactive_ready` are missing and `HERDR_PANE_ID` maps to `HC_TERMINAL_ID`.

## 3. Transition: both hosts at once

**Rule**: the session port picks its adapter once per process from the environment it runs in, so a session started in herdr keeps herdr and one started in hc keeps hc, and the two never mix inside one team.

- **Pick**: `teamwork/lib/session.py` imports `session_herdr` when `HERDR_PANE_ID` is set, `session_hc` when `HC_TERMINAL_ID` is set, and herdr otherwise; `TEAMWORK_SESSION_HOST=herdr|hc` overrides for a script outside both. With both set, such as herdr run inside an hc terminal, the port refuses to guess and names the override, since either host could own the session. Both variables were observed: herdr sets `HERDR_PANE_ID` in this session's shell, hc set `HC_TERMINAL_ID=t1` and no `HERDR_*` (shell log). The same rule in homework's dreamer scripts, copied, since plugins stand alone (`AGENTS.md` **Plugins stand alone**).
- **Team placement**: a manager starts its workers on its own host; a team in herdr stays in herdr until every member is closed. A team moves only by its manager's succession onto the new host.
- **Owner's view**: herdr shows tabs; hc shows nothing by itself, so the owner watches an hc team by `hc attach <name>`, `hc ls --table`, or the desktop app. Which one is the owner's call (decision 1 below).
- **Fake and fixtures**: a second fake `teamwork/skills/kick-off/fixtures/fake-hc/hc` with the observed JSON shapes and exit codes of table 2 (`ls`, `get`, `run`, `send`, `keys`, `wait`, `read`, `label`, `kill`, `rm`), refusing every other call as the herdr fake does; each fixture runner that uses `fake-herdr` runs once per host, picked by the variable above; `replay_probe.py` scrubs `HC_*` as it scrubs `HERDR_*`; `.github/list-misnamed.py` allows the `HC_` prefix. A replay of the probe logs in this folder keeps the fake honest: a runner diffs the fake's answer to each logged command against the log.

## 4. Steps

Each step lands alone, keeps herdr the default, and leaves every live herdr team working.

| # | step | check (fails before, passes after) | rollback |
| --- | --- | --- | --- |
| 1 | Add `fake-hc` and a runner that replays this folder's probe logs against it | the runner prints `PASS` when every logged command's fake answer matches its kind, exit code and fields; on base the fake is missing, `FAIL` | delete the fake and runner; nothing calls them |
| 2 | Add `teamwork/lib/session_hc.py` with every port function of `session.py`'s docstring, mapped as table 2; layout as labels `workspace`, `tab`, `teamwork-name`, `session`; `start` passes `--session-id` and `--label session=<id>` | a fixture runs the kick-off scripts (`start-session`, `list-sessions`, `close-session`, `answer-prompt`, `tell-session`) on `fake-hc` and prints `PASS`; the whole check on herdr is unchanged | delete the module; `session.py` does not import it yet |
| 3 | Make `session.py` pick the adapter by the rule in section 3; same for `message_herdr` → `message_hc`; `NEEDS` per adapter | every herdr fixture still passes, and the same fixtures with `HC_TERMINAL_ID` set pass on `fake-hc`; a live herdr session's `list-sessions.py` output is byte-identical before and after | revert one commit; with no `HC_TERMINAL_ID` set, nothing changed path |
| 4 | Homework dreamer scripts get the same pick and an hc path, with homework's own copies of both fakes (plugins stand alone) and a new runner `homework/skills/wrap-up/fixtures/replay-dreamer-hosts.py` that starts and closes a dreamer on each fake | the new runner prints `PASS` for both hosts; on base it does not exist and the dreamer scripts call no `hc`, so it prints `FAIL` | revert the homework commit |
| 5 | Prose: `adapters.md` gains a `session-hc.md` row "the team runs in hc"; `protocol.md`'s pane, tab, workspace define their hc meaning (terminal, label); `README.md` names both installs | `check-repository.py` passes; a `claude -p` run of the kick-off route on each host picks the right playbook | revert the prose commit |
| 6 | Live trial: one manager and one worker in an isolated hc core (own `HC_SESSION`, own socket), a real small task, while every other team stays in herdr | the trial team files, judges and merges a 1-line change; `herdr agent list` of the other teams is unchanged | `hc kill` and `hc rm` the trial terminals, `hc server stop`; the herdr teams never saw it |
| 7 | Switch: new teams start in hc; herdr teams finish and close | none left in herdr for 7 days | start the next team in herdr again; the herdr adapter is still there |
| 8 | Remove herdr: delete `session_herdr.py`, `message_herdr.py`, `fake-herdr`, the herdr prose and the pick rule | the whole check passes with no `herdr` on PATH | revert the removal commit |

Steps 1-5 change no behaviour of a herdr session; step 3 is the first that runs new code in a herdr session, and its check compares live output byte for byte.

## 5. Decisions for the owner

1. **How the owner sees an hc team**: `hc attach` and `hc ls --table` in a terminal (0 installs), or the Herdr desktop app (1 install, needs a window; not probed). Recommended: terminal first, app later.
2. **Start now or wait**: hc is "preview", one release every 2 to 9 days (0.1.21 2026-11-12, 0.1.22 2026-11-22, 0.1.23 2026-12-01, `CHANGELOG.md`). Steps 1-5 cost little and hold no risk to herdr; steps 6-8 wait until the owner wants to move. Recommended: steps 1-5 now, 6 when the owner says.
3. **Wider option**: replace the polling of `agent list` with one `hc events` stream in the heartbeat monitor; less load, more code. Offered, not planned.

## 6. Not probed

- The Herdr desktop app and its layout commands (`herdr-app do tab.new` and the rest): not installed, it needs a window.
- Claude's folder-trust dialog at start (`agent_not_ready` in herdr): the probe folder was already trusted, so how hc reports it, and how `start` detects it, is unknown.
- A Claude Code permission dialog: auto mode was on, so only a question dialog (`kind: question`) was seen; a permission dialog's `kind` is unknown.
- A teamwork-named session (`*-worker`, `*-manager`) inside hc: the probe session had no team name, so teamwork's hooks and heartbeat monitor took their no-team path; the shim logged 0 herdr calls, which shows nothing about a team session.
- `claude --session-id` with `hc run`, the `--label session=` workaround, and `hc run -- claude` direct (the probe ran Claude from a shell).
- Core survival over logout, reboot or sleep, `--keep`, and remote machines (`hc machine`, `--on`).
- ANSI colour output of `hc read` (used by `screen(…, styled=True)`).
- Two hc cores on one machine at once, and hc's per-terminal resource use against herdr's.
- Load: `hc get` per terminal in a team of 8 sessions every heartbeat.
