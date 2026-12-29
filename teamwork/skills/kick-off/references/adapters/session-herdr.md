# Session herdr

Each session is a herdr agent in a pane, shown by a tab, a team's tabs sharing one workspace. A host may move a pane, so name a session, never a pane id kept from an earlier read. Each operation but `screen` and `reload` is a verb of [use-session.py](../../scripts/use-session.py).

| operation | how |
| --- | --- |
| `start` | `use-session.py start <name> <cwd> "<kick-off arguments>" --effort <e> [--allow <tool>] [--steer <key>] [--fresh]`, on the tier its task records, so no `--model`; `--fresh` for a worker only where a refusal names it and the ended session is of no use, for a manager by **Bring a manager back** of [succession.md](../succession.md); start no second one while a start it could not finish is live |
| `close` | `use-session.py close <name>` |
| `restore` | `use-session.py restore` names each session the team should have and its act; `restore --all` or `restore <name>` does it, for a manager as **Bring a manager back** says; a tool `--allow` turned on is off again after it, and a restarted session's background agent ends |
| `rename` | `use-session.py rename <name>` changes the shown label, not the name a session was started with; a manager also `herdr workspace rename <workspace> <project>` |
| `list` | `use-session.py list`; how busy each worker was, `use-session.py hours [<n>]` |
| `screen` | `herdr agent read <pane> --source visible` |
| `answer` | `use-session.py answer <name> <choice number>`, then read its `screen` and clear a digit left in the input by `herdr pane send-keys <pane> BSpace` |
| `reload` | `herdr agent prompt <name> /reload-plugins` to each session `list` prints, then its `screen`, since a blocked one refuses it |

- **Another workspace**: `herdr pane move <pane> --new-tab --workspace <id> --label <name> --no-focus`.
