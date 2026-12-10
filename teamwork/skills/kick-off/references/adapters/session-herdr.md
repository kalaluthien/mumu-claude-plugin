# Session herdr

Each session is a herdr agent in a pane, shown by a tab, a team's tabs sharing one workspace; under hc (herdr-core), when `$HC_TERMINAL_ID` is set, it is a terminal whose labels keep its place: `teamwork-name` its name, `workspace` its team, `session` its Claude Code session id. The scripts refuse when `$HERDR_PANE_ID` is set too. A host may move a pane, so name a session, never a pane id kept from an earlier read.

| operation | how |
| --- | --- |
| `start` | [start-session.py](../../scripts/start-session.py) `<name> <cwd> "<kick-off arguments>" --model <m> --effort <e> [--allow <tool>] [--steer <key>] [--channel <plugin>]`, the model by tier, `--channel` a sentinel's alone; a start it cannot finish names the read that shows it (`herdr pane read <pane>`, `hc read <terminal>`), so start no second one while it is live |
| `close` | [close-session.py](../../scripts/close-session.py) `<name>` |
| `rename` | [rename-session.py](session-herdr/scripts/rename-session.py) `<name>`, which under hc sets the `teamwork-name` label; a herdr manager also `herdr workspace rename <workspace> <project>` |
| `list` | [list-sessions.py](../../scripts/list-sessions.py) |
| `screen` | `herdr agent read <pane> --source visible`; `hc read <terminal>` |
| `answer` | [answer-prompt.py](../../scripts/answer-prompt.py) `<name> <choice number>`, then read its `screen` and clear a digit left in the input by `herdr pane send-keys <pane> BSpace` |
| `reload` | `herdr agent prompt <name> /reload-plugins`, or `hc send <terminal> /reload-plugins`, to each session `list` prints, then its `screen`, since a busy session runs it after its turn and a blocked one refuses it |

The owner watches an hc team by `hc ls --table`, and `hc attach <terminal>` shows one and takes its keys.
