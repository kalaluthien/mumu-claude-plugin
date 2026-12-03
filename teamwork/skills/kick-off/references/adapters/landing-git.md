# Landing git

A change is a branch of the repository, filed and merged in local git by [use-landing.py](landing-git/scripts/use-landing.py), the project's landing; the merge pushes the base to `origin`. Each change is numbered apart from the board's tasks.

| operation | how |
| --- | --- |
| `branch` | [add-worktree.py](../../scripts/add-worktree.py) `<name> <base> [<branch>]` |
| `change` | `use-landing.py change <branch> <title> <body-file> [<base>]`, the body citing its task; it prints the change's url, whose number the heartbeat names |
| `judge` | the judge reads the change at its sha by `git diff <base>...<sha>` and `git show <sha>:<path>`, with no fetch |
| `merge` | `use-landing.py merge <change> <sha>`, a sha whose newest verdict `pick-verdict.py --change` kept is `approve`, else it refuses, as it does once the base was moved back or rewritten since that verdict; it squashes the tip when the tip's tree is the sha's change replayed with no conflict onto where the tip left the base, a rebase, which a `fix` kept since the sha's approval refuses, else the sha itself when the tip's later commits follow it; it pushes the merge to `origin`'s base as one atomic fast-forward, and only then moves the local base and the worktree that has it checked out; a repository with no `origin` skips the push |
| `abandon` | `use-landing.py abandon <change> <reason>`: its own worker or a manager may, any other session is refused; `use-landing.py find <task>...`, given a task and its parts, prints the url of each open change, whose file name is the `<change>` number, which every verb takes as written there, with no leading zero |
| `remove` | [remove-worktree.py](../../scripts/remove-worktree.py) `<name>...` |

- **Release hook**: when the merge commit tracks `.github/plan-release.py`, the merge runs that script as `plan-release.py <base sha> <merge sha> <folder>`, commits each file it writes under `<folder>`, such as a manifest's new `version`, into the merge commit at the same path, tags that commit with each tag line it prints and pushes them with the base; a non-zero exit refuses the merge with its stderr, nothing tagged or pushed.
- **Base refs**: where a playbook writes `origin/<base>`, write `<base>`, and pass `run-criteria.py --base --ref <base>`, since the local base is the one the merge moved.
- **Refused merge**: a merge that conflicts, whose base was moved back or rewritten since the verdict, that would overwrite uncommitted or ignored files in the base's worktree, or whose push `origin` refuses, changes nothing and names the cause. Judge the tip after a base moved back or rewritten. After a conflict or a refused push, pull the base and rebase, then merge the approved sha again when the `merge` row takes the rebased tip as that sha rebased, else judge the new tip; for such files, ask your manager by `BLOCKED:`. A merge that `origin` took but the local base did not is merged and its change closed: run the step its error names to bring the local base up to `origin`, and judge nothing again.
