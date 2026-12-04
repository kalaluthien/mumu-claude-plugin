# Session hc

Each session is an hc (herdr-core) terminal running its agent; hc has no tabs or workspaces, so the scripts keep a session's place in its terminal's labels: `teamwork-name` its name, `workspace` its team and `session` its Claude Code session id. Its pane id and tab id are both its terminal's address, such as `t4`. Name a session, never an address kept from an earlier read: the scripts resolve the name on each call, and find your own session by its session id, else by `$HC_TERMINAL_ID`.

The scripts pick hc when `$HC_TERMINAL_ID` is set and herdr otherwise, and refuse to run with both `$HC_TERMINAL_ID` and `$HERDR_PANE_ID` set, since either host could own the session.

Every script path below resolves from this file's folder: `../../scripts/` is `teamwork/skills/kick-off/scripts/`.

| operation | how |
| --- | --- |
| `start` | [start-session.py](../../scripts/start-session.py) with the same arguments as in herdr; it runs `hc run --bg --no-parent` with the labels above; a start it cannot finish names an `hc read <terminal>` that shows it, so start no second one while it is live |
| `close` | [close-session.py](../../scripts/close-session.py) `<name>`, which kills and removes the session's terminal |
| `rename` | [rename-session.py](session-herdr/scripts/rename-session.py) `<name>`, which sets the `teamwork-name` label, since hc renames no terminal |
| `list` | [list-sessions.py](../../scripts/list-sessions.py) |
| `screen` | `hc read <terminal>` |
| `answer` | [answer-prompt.py](../../scripts/answer-prompt.py) `<name> <choice number>` |
| `reload` | `hc send <terminal> /reload-plugins` to each terminal `list` prints, then its `screen`; hc refuses a blocked one (`blocked`, exit 9) |

The owner watches an hc team from a terminal: `hc ls --table` lists the terminals and their status, and `hc attach <terminal>` shows one and takes its keys; no desktop app is needed.
