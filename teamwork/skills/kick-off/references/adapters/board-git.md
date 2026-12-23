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

- **Store**: everything teamwork keeps for a repository sits in `<git common dir>/teamwork/`, and deleting that folder removes it all; the board is the commit `refs/teamwork-blackboard` names in its bare repository `store.git`, one commit per write, shared by every worktree: each task is `<folder>/<n>/` with `task.json`, `body.md` and `comments/<k>.json`, `<k>` in four digits, each record as [board-record-schema.json](../../assets/board-record-schema.json) says. Its url is `git+file://<git common dir>/teamwork/store.git/refs/teamwork-blackboard/<folder>/<n>`, one without `teamwork/store.git/` opens it too, and numbers are unique across the repository. `<folder>` is a path from the repository root; a project with a folder of its own reads that folder and below, in its task pane and its manager's gaps too; the root project reads every folder's. `file` goes to `--scope`, the parent's folder with `--parent`, else the manager's project folder or the root.
- **Local only**: a clone, fetch or push of the repository leaves the board behind; copy it by `git --git-dir=<git common dir>/teamwork/store.git push <remote> refs/teamwork-blackboard:refs/boards/teamwork` and back by the same `fetch <remote> refs/boards/teamwork:refs/teamwork-blackboard`, in a clone with no store yet after `git init --bare <git common dir>/teamwork/store.git`.
- **Older layout**: the first call in a repository whose board still sits in its own `refs/teamwork-blackboard`, and its other records in `.teamwork/`, moves them all into the folder. The old places stay readable for a day, but for the change records of a bare repository, and refuse writes, so a session on the older code fails by name, naming `teamwork-blackboard.lock`; never remove that file, but run the live checkout's script; that day `git gc` prints a lock error for it but packs, and `git maintenance run` and `git reflog expire --all` fail. The first call after that day removes the old places, or nothing when an older session wrote there since; until then a deleted folder comes back from them.
- **Never GitHub**: team work is written only by these calls, never `gh issue` or a `gh api` write, which the plugin's hook refuses; the owner's own issue runs by their `! <command>`.
