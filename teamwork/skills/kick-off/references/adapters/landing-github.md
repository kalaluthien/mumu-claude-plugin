# Landing GitHub

A change is a branch merged by a GitHub pull request, for a repository whose rules ask for one; the board stays in local refs.

| operation | how |
| --- | --- |
| `branch` | [use-landing.py](../../scripts/use-landing.py) `add <name> origin/<base> [<branch>]` |
| `change` | `git push -u origin <branch>`, then `gh pr create --base <base> --title <title> --body-file <file>`, the body citing its task; read its head by `gh pr view <n> --json files,headRefOid` before the `judge`, and push again after a commit, `--force-with-lease` after a rebase |
| `judge` | the judge reads the change by `git fetch origin`, `git diff origin/<base>...<sha>` and `git show <sha>:<path>` |
| `merge` | `gh pr merge <n> --squash --match-head-commit <sha>`, the approved sha, which `gh` refuses once the head moved: merge before you rebase, and after a rebase the approval still holds as **Land on approval** says, so a light round briefed with `Last judged: <sha>` records it on the new head |
| `abandon` | `gh pr close <n> --comment <reason>`; `gh pr list --state open --json number,title,body` lists the open ones |
| `accept` | none: only a change record here is named `unapproved` |
| `remove` | [use-landing.py](../../scripts/use-landing.py) `remove <name>...` |
| `restore` | [use-landing.py](../../scripts/use-landing.py) `restore [<held>]`, `<held>` as `remove` printed it; alone it prints what is held |

- **Live checkout**: after a merge that needs a refresh, `git -C <live checkout> pull --ff-only` before `reload`.
- **Verdict since**: after a fix, [use-landing.py](../../scripts/use-landing.py) `verdict --since <approved sha> --change <n>`, `<n>` the pull request, says `merge` or `judge again` as for a local change.
