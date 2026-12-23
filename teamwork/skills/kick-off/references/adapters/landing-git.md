# Landing git

A change is a branch filed and merged in local git by [use-landing.py](../../scripts/use-landing.py), whose `--help` says what each call refuses, keeps and prints; the merge pushes the base to `origin`. Changes are numbered apart from tasks, each a record in the board's [store](board-git.md).

| operation | how |
| --- | --- |
| `branch` | `use-landing.py add <name> <base> [<branch>]` |
| `change` | `use-landing.py change <branch> <title> <body-file> [<base>]`, the body citing its task; run again to correct the text, which then needs a light round |
| `judge` | the judge reads the record by `use-landing.py read <change>` and notes `git rev-parse <base>` first, then reads the change by `git diff <that sha>...<sha>` and `git show <sha>:<path>`, with no fetch |
| `merge` | `use-landing.py merge <change> <sha>` in the background, `<sha>` a head whose newest verdict is `approve`; `use-landing.py queue` prints the merges under way, `use-landing.py mend <change> <runner>...` names one that mends the base; when a merge ends by naming `use-landing.py check`, start that in the background, tell your manager of a fault it ends with, and mend one of yours |
| `turn` | `take-turn <resource> [--alone \| --light] -- <command>...` in the background, the same as `use-landing.py turn`, `--light` for a command that is light as `take-turn --help` says; start no merge inside one |
| `abandon` | `use-landing.py abandon <change> <reason>`, by its own worker or a manager; `use-landing.py find <task>...` prints each open change of the tasks |
| `accept` | `use-landing.py accept <change> --owner-said <file>`, by a manager |
| `remove` | `use-landing.py remove <name>...` |
| `restore` | `use-landing.py restore [<held>]` |

- **Queue**: merges land in the order they asked, except that one the repository lets land unchecked passes one being checked, so start yours once it is approved and what it stands on landed, and message nobody about order. A shared check that fails is run again for each alone, so a refusal is about your own change; its worker merges again one refused, killed or past an hour.
- **Early conflict**: a `rebase` line of your heartbeat names a merge ahead that conflicts with your waiting one, and what to do at once; the old place is lost.
- **Fault of the base**: of the failed runners a refusal names, fix the cases only your change fails, tell your manager of the base's, and merge again once the mend lands. The worker who files the mend names it by `mend` at once, before its judge, so the waiting merges hold for it, one mend at a time.
- **Another's commit**: `merge` refuses a head that holds one another change, open or landed, was filed or judged at; `change` and `verdict` say so ahead. Once every change it names landed, run `git rebase --onto <base> <the last commit below your first>`, never from the other's tip, since an amended one leaves its old commits among yours; `verdict --since` then carries the approval, or on `judge again` a light round reads that your diff is the same. When yours takes its place, as on a swap, `abandon` the other first.
- **Local branches**: push no work branch to `origin`, since everything here reads the local one. Where a playbook writes `origin/<base>`, write `<base>`.
- **Refused merge**: it changes nothing and names the cause. After a conflict or a refused push, pull the base and rebase or merge it in, then merge the approved sha again, judging only a tip whose conflict you resolved. One that says `read <base> before you retry` did not move the local base: with `origin` holding the commit, bring the base up to it and merge nothing again.
- **Git by hand**: before you rebase, remove a worktree or ask whether work has landed, read **Git** of [code-shell.md](../check/code-shell.md#git).
