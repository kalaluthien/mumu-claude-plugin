# herdr inventory (worktree herdr-core-worker, read-only)

Paths are relative to the worktree root. SH = teamwork/lib/session_herdr.py. FAKE = teamwork/skills/kick-off/fixtures/fake-herdr/herdr.
All live calls go through `json_command.run("herdr", ...)` (teamwork/lib/json_command.py:6; returns parsed stdout JSON or None on non-zero exit / missing binary / bad JSON) or `subprocess.run(["herdr", ...])` directly. Success shape is `{"result": {...}}`; errors are `{"error": {"code", "message"}}` on stdout, non-zero exit.

## 1. Commands

Live sites first; "doc" = prose in SKILL/reference; "fixture" = replay runners / fake.

| # | Command | Flags | Output fields / error strings read | Live call sites | Doc / fixture sites |
|---|---|---|---|---|---|
| 1 | `agent list` | none | `result.agents[]`: `name`, `agent` (kind, compared to agent.KIND "claude"/codex), `pane_id`, `tab_id`, `workspace_id`, `agent_status` (idle/working/blocked/done), `agent_session.value`, `interactive_ready`. Non-zero exit or empty stdout = "no list" (None) | SH:25 (sessions), SH:45 (live_names, cached 2s); homework/skills/wrap-up/scripts/close-dreamer.py:35 (reads `result` object `.agents`, `pane_id`, `name` endswith `-dreamer`, `agent_status`, `tab_id`); homework/skills/wrap-up/scripts/start-dreamer.py:93 (`name`, `agent_status` not in idle/done, `tab_id`). Consumers of the fields: teamwork/lib/team_gaps.py:76,124,142,171,179,222,223,256,289; teamwork/lib/team_names.py:36,47; teamwork/lib/message_herdr.py:14,28,31,50; teamwork/skills/kick-off/scripts/{answer-prompt.py:51,close-session.py:32-49,list-sessions.py:24-29,start-session.py:44,77,86,141,147,162-177}; teamwork/skills/kick-off/references/adapters/session-herdr/scripts/rename-session.py:61-75; teamwork/hooks/route-event.py:353; teamwork/monitors/print-team-gaps.py:127-128 | doc: session-herdr.md:12; fixture: FAKE:17,78; replay_probe.py:276 (counts `agent list` calls); replay-heartbeat-failures.py (fails/garbles `agent list`) |
| 2 | `agent read <pane>` | `--source visible`, `--ansi` (styled) | stdout is plain screen text (not JSON); error `agent_not_idle` (doc only: read of a blocked session without `--source visible`) | SH:55 (`screen`) | doc: session-herdr.md:13; FAKE:17,128; replay-heartbeat-lines.py:82 intercepts `agent read w1:p8` |
| 3 | `agent start <name>` | `--kind <kind>`, `--pane <pane>`, `--timeout <ms>` (clamped 3001..300000), `-- <argv...>` | exit 0 = ok; stdout+stderr substrings `"agent_not_ready"` (trust dialog, treated as started), `"timeout"` (start waited out; then `name_late` polls list for pane and `agent rename`), `"agent_pane_busy"` (retry until deadline), `agent_name_taken` (dreamer retry); result key `agent` truthy = success (dreamer) | SH:86 (start); homework/skills/wrap-up/scripts/start-dreamer.py:62 (`--kind claude --pane --timeout 120000 --`) | fixture: FAKE:18,104-127 (name-keyword behaviors); replay-start-channel.py:27 reads `agent start` calls |
| 4 | `agent rename <pane\|name> <name>` | none | result ignored (raises RuntimeError on failure via `herdr()` helper) | SH:101 (name_late); teamwork/skills/kick-off/references/adapters/session-herdr/scripts/rename-session.py:75 (`session.herdr("agent","rename",...)`) | FAKE:18,133 |
| 5 | `agent prompt <pane\|name> <text>` | none | success exit 0; failure `json.loads(stdout)["error"]["code"]`: `agent_blocked`, `agent_pane_closed`, `agent_not_found`; else raw text / `exit N` | SH:109 (`prompt`); callers: start-session.py:165, close-session.py:39 (`/exit`), message_herdr.py:34, rename-session.py:82 (`/rename <name>`); homework/skills/wrap-up/scripts/start-dreamer.py:121 (`herdr("agent","prompt", pane, prompt)`) | doc: session-herdr.md:15 (`/reload-plugins`); FAKE:18,141-166 |
| 6 | `agent send-keys <pane\|name> <keys...>` | none (keys: `enter`, `down`, ...) | result ignored | SH:119 (`send_keys`); callers: start-session.py:66,171; close-session.py:45 | doc: session-herdr.md:14 (also writes `herdr pane send-keys <pane...` for clearing a digit; possibly an inconsistency, unsure: the doc says `pane send-keys`, code only calls `agent send-keys`); FAKE:19,167 |
| 7 | `agent wait <name>` | `--until idle`, `--until done`, `--timeout <ms>` | only exit code 0 = reached; error `timeout` (fake) | SH:128 (`wait_idle`); caller message_herdr.py:30 | doc: message-herdr.md:8; FAKE:19,176 |
| 8 | `pane list` | none | `result.panes[]`: `pane_id`, `tab_id`, `workspace_id`, `label` (pane label = name, kept after agent exits). None (failure) -> falls back to `pane close` | SH:138 (`close`) | FAKE:20,187 (fake does NOT output `label`: only pane_id/tab_id/workspace_id, so `close` there degrades to name-less path; unsure) |
| 9 | `pane close <pane>` | none | ignored | SH:140,149 | FAKE:20,189 |
| 10 | `pane send-text <pane> <text>` | none | via `herdr()` helper (raises on failure) | SH:123 (`answer`, tool-prompt choice digit) | FAKE:20,136 |
| 11 | `pane rename <pane> <name>` | none | ignored | SH:79 (`rename`) | FAKE:20,193 (accepted, not shown) |
| 12 | `pane read <pane>` | none | plain screen text | no live call; only in the string `LOOK = "herdr pane read {}"` (SH:9), shown to humans by start-session.py:53 | FAKE:20,128 |
| 13 | `pane get <pane>` | none | `pane.workspace_id` (`field(..., "pane", "workspace_id")`) | homework/skills/wrap-up/scripts/start-dreamer.py:105 | NOT in FAKE CALLS (fake refuses it; homework runners do not use the fake) |
| 14 | `tab list` | `--workspace <id>` | `result.tabs[]`: `label` (and `tab_id`, `workspace_id` in fake) | SH:59 (`tabs`); callers team_gaps.py:142,171 | FAKE:21,185 |
| 15 | `tab create` | `--workspace <id>`, `--cwd <dir>`, `--label <name>`, `--no-focus` | `result.root_pane` (-> `pane_id`, `tab_id`); dreamer also reads `root_pane.pane_id`, `tab.tab_id` | SH:70 (`open_tab`); start-session.py:156; homework/skills/wrap-up/scripts/start-dreamer.py:109 | FAKE:21,94 |
| 16 | `tab rename <tab_id> <name>` | none | ignored | SH:78 | FAKE:22,99 |
| 17 | `tab close <tab_id>` | none | ignored | SH:152 (via `close`); homework close-dreamer.py:48; start-dreamer.py:104,115 | FAKE:22,189 |
| 18 | `workspace create` | `--cwd`, `--label`, `--no-focus` | `result.root_pane` | SH:74 (`open_workspace`); start-session.py:156 | FAKE:23,96 |
| 19 | `workspace close <workspace_id>` | none | ignored | SH:152 (when last pane) | FAKE:23,189 |
| 20 | `workspace rename <workspace> <project>` | none | none | NO live code site found: doc only | doc: teamwork/skills/kick-off/references/adapters/session-herdr.md:11 (a manager "also" runs it). Not in FAKE CALLS. UNSURE whether an agent runs it from prose (not scripted) |
| - | bare `herdr` (start the multiplexer) | | | | README.md:48 (install/start step) |
| - | availability probe `which herdr` | | | teamwork/lib/install_line.py:4,9 via session.NEEDS (SH:11) from teamwork/hooks/route-event.py:349 (SessionStart: `` `herdr` is not installed: install it from https://herdr.dev ``); homework start-dreamer.py:90 `shutil.which("herdr")` | replay-hook-guards.py:17,179-185 |

Distinct subcommands: 19 callable (rows 1-19, with `pane get` only in homework) plus `workspace rename` in docs only = 20.

Dynamic construction (all statically resolvable, none unresolved):
- SH:62-66 `herdr(*argv)` helper prefixes "herdr"; used at SH:70,74,101,123 and rename-session.py:75.
- SH:152 `run("herdr", *(("workspace","close",id) if last else ("tab","close",id)))` -> two commands.
- SH:55 `*(["--ansi"] if styled else [])`; SH:86 `*argv` after `--`.
- homework close-dreamer.py:22-25 and start-dreamer.py:37-40 `herdr(*words)` helpers wrap `subprocess.run(["herdr", *words])` (timeouts 60 s / 180 s).
- SH:65 error text `herdr {argv[:2]} failed`.

## 2. Environment variables

| Variable | Read sites | Meaning |
|---|---|---|
| `HERDR_PANE_ID` | SH:30 (own pane, fallback when session id not matched); homework/skills/wrap-up/scripts/close-dreamer.py:60; homework/skills/wrap-up/scripts/start-dreamer.py:86 (missing -> "no herdr here", starts none); doc session-herdr.md:3 | This shell's pane id as herdr started it (does not follow a moved pane) |
| `CLAUDE_CODE_SESSION_ID` (matched against `agent_session.value` from herdr) | SH:26 | Claude's own, joined with herdr's list |
| `HERDR_*` prefix | teamwork/lib/replay_probe.py:28 (scrubbed from sandbox env); teamwork/hooks/fixtures/replay-task-pane.ts:96 (scrub regex); .github/list-misnamed.py:29 (`OUTSIDE_PREFIXES` allows `HERDR_`) | guard so fixtures cannot reach a live herdr |
| `TERM_PROGRAM=herdr`, `HERDR_SOCKET_PATH`, `HERDR_ENV` | none found in any file | not used |
| `TEAMWORK_FAKE_HERDR_STATE` | FAKE:48; replay_probe.py:158; replay-task-pane.ts:97; replay-worker-resume.py:122 | fake state JSON file (required) |
| `TEAMWORK_FAKE_HERDR_LOG` | FAKE:51; replay_probe.py:158,281 | argv call log |
| `TEAMWORK_FAKE_HERDR_REFUSED` | FAKE:58; replay_probe.py:159; replay-task-pane.ts:98 | refused-call log |
| `TEAMWORK_FAKE_HERDR_CONFIG` | FAKE:143-144; replay_probe.py:161 | Claude config dir for recorded `/rename` transcripts |

## 3. herdr state files and paths read

None. No plugin file reads `~/.config/herdr`, a socket, a log, or any herdr file; everything goes through the CLI and `HERDR_PANE_ID`. Indirect: `/rename` effect is verified in Claude's transcript (`<config>/projects/.../<agent_session.value>.jsonl`, `custom-title`), written by Claude Code, not herdr (rename-session.py:44-93). `README.md:11,32,48-49,99,119` link https://herdr.dev. teamwork/lib/install_line.py:4 holds that URL.

## 4. The fake herdr (FAKE)

Executable Python, put first on PATH. State in `$TEAMWORK_FAKE_HERDR_STATE` JSON (`agents`, `tabs`, `n`). Calls not in CALLS are refused (exit 1, `error.code=invalid_command`, appended to REFUSED log, which fails the runner).

Whitelisted (verb noun: positional count, options): agent list; agent read(1; --source, --ansi); agent start(1; --kind --pane --timeout, needs `--` command); agent rename(2); agent prompt(2); agent send-keys(>=2); agent wait(1; --until --timeout); pane read(1); pane send-text(2); pane rename(2); pane list; pane close(1); tab list(--workspace); tab create(--workspace --cwd --label --no-focus); tab rename(2); tab close(1); workspace create(--cwd --label --no-focus); workspace close(1). Not implemented: `pane get`, `workspace rename`, `tab` flags beyond those.

Fields emitted in agent list: name, pane_id, tab_id, workspace_id, agent ("claude"), agent_status, interactive_ready, agent_session{value} (if state sets), minus internal keys (ticks, screen, move, move_after, lists, hidden). `tab create`/`workspace create` return `root_pane{pane_id, tab_id}`; `tab list` returns tabs{tab_id, workspace_id, label}; `pane list` returns panes{pane_id, tab_id, workspace_id} (no `label`); `agent wait` returns `{agent}`.
Errors emulated: invalid_command, timeout, agent_not_found, agent_blocked, agent_pane_closed.
Name-keyword behaviors: trust, slow, blocked, unblock, unseen, late, never, refuse, flip, move/moving, busy, heartbeat, stale, asleep, dialog, mute.

Users of the fake:
- teamwork/lib/replay_probe.py (Sandbox: state file, PATH, log, refusals; `herdr()`, `herdr_state()`, `herdr_calls()`, `agent()` helpers)
- teamwork/skills/kick-off/fixtures/: replay-team-scenarios.py, replay-option-calls.py, replay-heartbeat-lines.py (also wraps the fake in a shell shim to intercept `agent read w1:p8` and `tab list`), replay-worker-resume.py, replay-start-channel.py, replay-write-gate.py, replay-landing-scenario.py, replay-change-wakes.py, replay-board-scenario.py
- teamwork/monitors/fixtures/replay-heartbeat-failures.py (shell shim around the fake that injects failures / garbled output)
- teamwork/hooks/fixtures/replay-hook-guards.py, teamwork/hooks/fixtures/replay-task-pane.ts (sets PATH and STATE directly, no Sandbox)
- .github/check-repository.py:840 and .github/fixtures/replay-runner-offline.py:18,32 put a refusing stand-in `herdr` (exit non-zero) on PATH for every fixture run.

## 5. Per file

| Path | Purpose | Refs | Kind |
|---|---|---|---|
| teamwork/lib/session_herdr.py | session port adapter: all agent/tab/pane/workspace calls | 36 | live code |
| teamwork/lib/message_herdr.py | message port adapter: tell via `agent prompt`/`wait` | 4 | live code |
| teamwork/lib/session.py | session port, imports the adapter | 4 | live code |
| teamwork/lib/install_line.py | install hint URL for missing `herdr` | 1 | live code |
| teamwork/lib/agent_claude.py | Claude agent-kind facts (comments on herdr typing) | 3 | live code (comments only) |
| teamwork/lib/replay_probe.py | fixture sandbox wiring the fake | 29 | fixture helper |
| teamwork/skills/kick-off/scripts/start-session.py | start a session in a herdr tab/workspace | 7 | live code |
| teamwork/skills/kick-off/scripts/close-session.py | close (comment only) | 1 | live code |
| teamwork/skills/kick-off/scripts/answer-prompt.py | answer tool prompt (comment only) | 1 | live code |
| teamwork/skills/kick-off/references/adapters/session-herdr/scripts/rename-session.py | rename tab/pane/agent + /rename | 7 | live code |
| teamwork/skills/kick-off/references/adapters/message-herdr/scripts/tell-session.py | tell a session | 4 | live code |
| teamwork/monitors/print-team-gaps.py | heartbeat monitor (herdr list via session) | 2 | live code |
| teamwork/hooks/draw-task-pane.tsx | pane draw (comment) | 1 | live code (comment) |
| homework/skills/wrap-up/scripts/start-dreamer.py | start Dreamer in a new herdr tab | 22 | live code |
| homework/skills/wrap-up/scripts/close-dreamer.py | close Dreamer's tab | 11 | live code |
| homework/skills/wrap-up/SKILL.md | wrap-up skill | 1 | skill prose |
| homework/skills/wrap-up/references/dream.md | dream playbook mention | 2 | skill prose |
| teamwork/skills/kick-off/references/adapters/session-herdr.md | session adapter table of commands | 8 | skill prose |
| teamwork/skills/kick-off/references/adapters/message-herdr.md | message adapter table | 4 | skill prose |
| teamwork/skills/kick-off/references/adapters.md | adapter index | 2 | skill prose |
| teamwork/skills/kick-off/fixtures/fake-herdr/herdr | the fake | 16 | fixture |
| teamwork/skills/kick-off/fixtures/replay-team-scenarios.py | team scenarios | 42 | fixture |
| teamwork/monitors/fixtures/replay-heartbeat-failures.py | heartbeat failure modes | 26 | fixture |
| teamwork/skills/kick-off/fixtures/replay-option-calls.py | option/help calls | 11 | fixture |
| teamwork/skills/kick-off/fixtures/replay-heartbeat-lines.py | heartbeat lines | 11 | fixture |
| teamwork/skills/kick-off/fixtures/replay-worker-resume.py | worker resume | 8 | fixture |
| teamwork/hooks/fixtures/replay-hook-guards.py | hook guards, install message | 7 | fixture |
| teamwork/hooks/fixtures/replay-task-pane.ts | task pane | 6 | fixture |
| teamwork/skills/kick-off/fixtures/replay-start-channel.py | channel start | 3 | fixture |
| teamwork/skills/kick-off/fixtures/replay-write-gate.py / replay-landing-scenario.py / replay-change-wakes.py / replay-board-scenario.py | misc | 1 each | fixture |
| .github/check-repository.py | stand-in `claude`/`herdr` for runners | 4 | check script |
| .github/fixtures/replay-runner-offline.py | refusing stand-ins | 2 | fixture |
| .github/list-misnamed.py | allows `HERDR_` env prefix | 1 | check script |
| README.md | install/requirements/usage | 6 | docs |

## Totals

37 files, 297 case-insensitive herdr lines (git grep -c) in teamwork, homework, .github and README. Live-code files: 14 (teamwork 12, homework 2). Distinct commands: 19 invoked in code (agent: list, read, start, rename, prompt, send-keys, wait; pane: list, close, send-text, rename, read(string only), get(homework only); tab: list, create, rename, close; workspace: create, close) + `workspace rename` in docs only. Env vars: 1 read (`HERDR_PANE_ID`, 4 sites) + fixture-only `TEAMWORK_FAKE_HERDR_*`. herdr state files read: 0.

## Unsure / unresolved

- No call is unresolvable statically.
- `workspace rename`: documented (session-herdr.md:11), never called in code.
- session-herdr.md:14 mentions `herdr pane send-keys <pane...`, but code and fake only have `agent send-keys`; real CLI may have both (unsure).
- `pane read` used only as a hint string (SH:9, start-session.py:53) and in the fake.
- `pane get` (start-dreamer.py:105) is not covered by the fake.
- Fake `pane list` omits `label`, which `session_herdr.close` filters on; with the fake `close` therefore returns None/degrades (unverified; I did not run it).
- Error-code matches in `start` use substring search on stdout+stderr (`"agent_not_ready"`, `"timeout"`, `"agent_pane_busy"`); `agent_name_taken` only in start-dreamer.py.
