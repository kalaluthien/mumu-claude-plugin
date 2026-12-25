# Code sessions

Start, probe or read a Claude Code session by script, or build the hook, monitor, mod, workflow or eval that lives in one. These flags and fields age: read `claude --help`, or one real record, first.

## Start by script

- **Where**: never `claude -p` with its cwd in a worker's worktree, since the start hook makes it that worker, but a scratch folder with `--tools Read`; `--allowedTools` only approves beforehand, and `Read` there reads any path.
- **Clean run**: `--setting-sources "" --strict-mcp-config` with `CLAUDE_CODE_DISABLE_CLAUDE_MDS=1 CLAUDE_CODE_DISABLE_AUTO_MEMORY=1`.
- **Live words**: a bare run carries out the commands a prompt names, so probe such a prompt by a replay of recorded output. A child that must meet a guard never runs in `bypassPermissions`.
- **In a pane**: a child inherits `HERDR_PANE_ID` and is taken for the pane's session; a login shell builds `PATH` anew, so a stand-in's folder goes first in its profile. Leave a session by `/exit`, never a kill.

## Walls

- **Trusted side**: keep every file the side outside a wall reads or writes after the start where the walled side cannot write, and try the wall with an app opened, a job submitted, another terminal, preferences and the clipboard too.

## Parts of a plugin

- **Hooks**: they fire in `claude -p` too, where the entrypoint reads `sdk-cli`. `CLAUDE_PLUGIN_DATA` reaches a hook, not the model's shell, so a skill's body passes it on. A hook that rewrites a call by `updatedInput` voids auto mode's verdict on every later call of that response, such as a `SendMessage`; a `deny` does not. A module a hook imports reads no settings file at import, since a broken one stops every hook.
- **Stop hook probe**: from an empty folder, `claude -p --setting-sources project --settings <file with that hook alone> --output-format stream-json --verbose --include-hook-events "<prompt>" </dev/null`.
- **Mods**: bind each `on("<event>", hook)` by a literal name to a top-level function, declare each file's own atoms, start a watch on the first event of any kind, and write no state in a `ui.render` hook, which stops the drawing. A pane opened unasked shows only from 144 columns, and a session of `try-session.py` has 120.
- **Workflows**: `args` carries paths, since a script has no filesystem; each step names its `model`.
- **Monitors**: an event line points at a file and carries no request's text. Nothing restarts a plugin's monitor, so it re-executes itself on a change.
- **Evals**: they overstate how often a skill fires, so count that in live runs on the model that will run it.
- **`uv run --script`**: such a script hands its children uv's own `VIRTUAL_ENV` and `PATH`, so one that runs a caller's command puts both back.
- **New machine-wide state**: try a branch that adds a file under `~/.claude/<plugin>/` with a scratch `CLAUDE_CONFIG_DIR`, and keep a new kind of file out of each folder the live version lists.

## Transcripts

- **Messages**: one that arrives while the agent works is an `attachment` of type `queued_command`, its `prompt` a string or a list, its sender in `origin.kind`, where `human` also covers text another session typed into the pane.
- **Kinds**: code that sorts a session's time or state has a case for every record kind real transcripts hold.
- **Turn's end**: the `system` record `stop_hook_summary`, never the next `user` record, since a compaction's summary is one.
- **Cost**: a finished session's dollars, subagents included, are in its last `cost-state` record; a live one has none, and a subagent's tokens are under `<session id>/subagents/`.
