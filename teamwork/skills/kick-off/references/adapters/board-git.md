# Board git

Each operation is one call of [use-board.py](../../scripts/use-board.py), each field a named option its `--help` lists. Write each `--body` or `--text` file first with the Write tool, never a bare `cat >` in a chained call, which waits on stdin.

| operation | how |
| --- | --- |
| `read` | `use-board.py read <n>`, `--as worker` or `--as judge` for your role, `--full` for whole diffs |
| `comment` | `use-board.py comment <n> --blocked <question>` to ask, `--reported <line>` to inform |
| `file` | `use-board.py file`, `--parent <n>` for a part |
| `edit` | `use-board.py edit <n> --base <body sha>`, from what `read <n> --body` prints; a title by `use-board.py title` |
| `hold` | `use-board.py hold` |
| `depend` | `use-board.py depend <n> --depends <numbers>` |
| `resolve` | `use-board.py resolve <n> --summary <line>`, `--not-planned` for work given up |
| `reopen` | `use-board.py reopen` |
| `decide` | `use-board.py decide <n> --decision <sentence>` |

- **Store**: everything teamwork keeps for a repository sits in `<git common dir>/teamwork/`, whose deletion removes it all. The board is the commit `refs/teamwork-blackboard` names in its bare repository `store.git`, one commit per write: each task is `<folder>/<n>/` with `task.json`, `body.md` and `comments/<k>.json`, `<k>` in four digits, each record as [board-record-schema.json](../../assets/board-record-schema.json) says; its url is `git+file://<git common dir>/teamwork/store.git/refs/teamwork-blackboard/<folder>/<n>`. `<folder>` is a path from the repository root: a project with a folder of its own reads that folder and below, the root project every folder's.
- **Never GitHub**: never write team work by `gh issue` or `gh api`, which a hook refuses; the owner's own issue runs by their `! <command>`.
