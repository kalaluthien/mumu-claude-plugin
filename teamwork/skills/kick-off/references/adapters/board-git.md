# Board git

Each operation is one call of [use-board.py](../../scripts/use-board.py), each field a named option and the keyword line written by the script; write each `--body` or `--text` file first with the Write tool, never a bare `cat >` in a chained call, which waits on stdin.

| operation | how |
| --- | --- |
| `read` | `use-board.py read <n> [--as worker\|judge]` |
| `comment` | `use-board.py comment <n> --blocked <question>` to ask, `--reported <line>` to inform, `[--text <file>]` |
| `file` | `use-board.py file --title <title> --body <file> [--scope <folder>] [--parent <n>]` |
| `edit` | `use-board.py edit <n> --body <file> --reason <what changed> --base <body sha>`, from what `read <n> --body` prints; a title by `use-board.py title <n> --title <title>` |
| `hold` | `use-board.py hold <n> --holders <names>`, `""` for none |
| `depend` | `use-board.py depend <n> --depends <numbers>`, `""` for none |
| `resolve` | `use-board.py resolve <n> --summary <line> [--not-planned]` |
| `reopen` | `use-board.py reopen <n>` |
| `decide` | `use-board.py decide <n> --decision <sentence> [--text <file>] [--judge-note <file>]` |

- **Store**: the board is the commit `refs/teamwork-blackboard` names in the repository, one commit per write, shared by every worktree: each task is `<folder>/<n>/` with `task.json`, `body.md` and `comments/<k>.json`, each record as [board-record-schema.json](../../assets/board-record-schema.json) says. Its url is `git+file://<git common dir>/refs/teamwork-blackboard/<folder>/<n>`, and numbers are unique across the repository. `<folder>` is a path from the repository root; a project reads its folder and below, while the task pane and a manager's gaps show every folder's. `file` goes to `--scope`, the parent's folder with `--parent`, else the manager's project folder or the root. A call meeting a record in an older form exits 2 naming it: run [convert-records.py](../../scripts/convert-records.py) `[--repository <folder>]` once, which saves the board as `refs/teamwork-blackboard-backup/4` first.
- **Local only**: a plain clone, fetch or push leaves the board behind, and `git push --mirror` deletes it from a remote; copy it by `git push <remote> refs/teamwork-blackboard:refs/boards/teamwork` and back by `git fetch <remote> refs/boards/teamwork:refs/teamwork-blackboard`.
- **Never GitHub**: team work is written only by these calls, never `gh issue` or a `gh api` write, which the plugin's hook refuses; the owner's own issue runs by their `! <command>`.
