# Board git

Each operation is one call of [use-board.py](../../scripts/use-board.py), each field a named option its `--help` lists. Write each `--body` or `--text` file first with the Write tool, never a bare `cat >` in a chained call, which waits on stdin.

| operation | how |
| --- | --- |
| `read` | `use-board.py read <n>`, `--as worker` or `--as judge` for your role, `--full` for whole diffs |
| `comment` | `use-board.py comment <n> --blocked <question>` to ask, `--reported <line>` to inform |
| `file` | `use-board.py file`, `--parent <n>` for a part |
| `edit` | `use-board.py edit <n> --base <body sha>`, from what `read <n> --body` prints; a title by `use-board.py title` |
| `hold` | `use-board.py hold` |
| `depend` | `use-board.py depend <n> --depends "<number> <number>"` |
| `resolve` | `use-board.py resolve <n> --summary <line>`, `--not-planned` for work given up |
| `reopen` | `use-board.py reopen` |
| `decide` | `use-board.py decide <n> --decision <sentence>` |

- **Store**: everything teamwork keeps for a repository sits in `<git common dir>/teamwork/`, whose deletion removes it all. The board is the ref `refs/teamwork-blackboard` of its bare repository `store.git`, a record as [board-record-schema.json](../../assets/board-record-schema.json) says; a task's url ends in `<folder>/<n>`, `<folder>` a path from the repository root: a project with a folder of its own reads that folder and below, the root project every folder's.
- **Format**: when a call says the store is in a later format, update teamwork to the version it names. The first write of a newer version moves the store by itself and prints the command that goes back, which the commit `move to the newest format` in the log of the moved ref keeps; [compatibility.py](../../../../lib/compatibility.py) says how a change adds a format.
- **Never GitHub**: never write team work by `gh issue` or `gh api`, which a hook refuses; the owner's own issue runs by their `! <command>`.
