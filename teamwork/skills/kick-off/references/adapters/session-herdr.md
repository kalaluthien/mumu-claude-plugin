# Session herdr

Each session is a herdr agent in a pane, shown by a tab, a team's tabs sharing one workspace. A host may move a pane, so name a session, never a pane id kept from an earlier read. Each operation but `screen` and `reload` is a verb of [use-session.py](../../scripts/use-session.py).

| operation | how |
| --- | --- |
| `start` | `use-session.py start <name> <cwd> "<kick-off arguments>" --effort <e> [--allow <tool>] [--steer <key>] [--fresh]`, on the tier its task records, so no `--model`, `--fresh` only where a refusal names it and the ended session is of no use; a start it cannot finish names the read that shows it (`herdr pane read <pane>`), so start no second one while it is live |
| `close` | `use-session.py close <name>` |
| `restore` | `use-session.py restore` names each session the team should have and its act; `restore --all` or `restore <name>` does it; one it names `bare` runs without its role's limits, so restart that by its name once it is idle; a tool `--allow` turned on is off again after it, and a restarted session's background agent ends, as does a command of system programs alone, such as a `sleep` loop, which `ps` ties to no session |
| `rename` | `use-session.py rename <name>` changes the shown label, while a session started with a name still writes, holds and branches by it, and one started without takes this name; a manager also `herdr workspace rename <workspace> <project>` |
| `list` | `use-session.py list`; how busy each worker was, `use-session.py hours [<n>]` |
| `screen` | `herdr agent read <pane> --source visible` |
| `answer` | `use-session.py answer <name> <choice number>`, then read its `screen` and clear a digit left in the input by `herdr pane send-keys <pane> BSpace` |
| `reload` | `herdr agent prompt <name> /reload-plugins` to each session `list` prints, then its `screen`, since a busy session runs it after its turn and a blocked one refuses it |

- **Another workspace**: `herdr pane move <pane> --new-tab --workspace <workspace id> --label <name> --no-focus`, the id from `herdr workspace list`.
