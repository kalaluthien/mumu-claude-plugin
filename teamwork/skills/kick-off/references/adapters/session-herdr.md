# Session herdr

Each session is a herdr agent in a pane, shown by a tab, a team's tabs sharing one workspace. A host may move a pane, so name a session, never a pane id kept from an earlier read. Each operation but `screen` and `reload` is a verb of [use-session.py](../../scripts/use-session.py).

| operation | how |
| --- | --- |
| `start` | `use-session.py start <name> <cwd> "<kick-off arguments>" --model <m> --effort <e> [--allow <tool>] [--steer <key>]`, the model by tier; a start it cannot finish names the read that shows it (`herdr pane read <pane>`), so start no second one while it is live |
| `close` | `use-session.py close <name>` |
| `restore` | `use-session.py restore` names each session the team should have; `restore <name>` prints the calls that bring one back, for you to run; one it names `bare` runs without its role's limits |
| `rename` | `use-session.py rename <name>`; a manager also `herdr workspace rename <workspace> <project>` |
| `list` | `use-session.py list` |
| `screen` | `herdr agent read <pane> --source visible` |
| `answer` | `use-session.py answer <name> <choice number>`, then read its `screen` and clear a digit left in the input by `herdr pane send-keys <pane> BSpace` |
| `reload` | `herdr agent prompt <name> /reload-plugins` to each session `list` prints, then its `screen`, since a busy session runs it after its turn and a blocked one refuses it |

- **Another workspace**: `herdr pane move <pane> --new-tab --workspace <workspace id> --label <name> --no-focus`, the id from `herdr workspace list`.
