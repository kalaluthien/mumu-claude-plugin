# Landing git

A change is a branch filed and merged in local git by [use-landing.py](../../scripts/use-landing.py), the merge pushing the base to `origin`; changes are numbered apart from tasks, each a record of `refs/teamwork-changes` in the board's [store](board-git.md), one commit per write.

| operation | how |
| --- | --- |
| `branch` | `use-landing.py add <name> <base> [<branch>]` |
| `change` | `use-landing.py change <branch> <title> <body-file> [<base>]`, the body citing its task; it prints the change's url |
| `judge` | the judge reads the record by `use-landing.py read <change>` and notes `git rev-parse <base>` first, then reads the change by `git diff <that sha>...<sha>` and `git show <sha>:<path>`, with no fetch |
| `merge` | `use-landing.py merge <change> <sha>`, `<sha>` a head whose newest verdict kept by `use-landing.py verdict --change` is `approve`, or carried to the tip by `use-landing.py verdict --since <sha> --change <n>`; it squashes the tip when the tip is that sha's change with no conflict on a moved base, rebased or with the base merged in, else the sha itself when the tip's later commits follow it, and pushes before it moves the local base; `use-landing.py queue` prints the merges under way |
| `abandon` | `use-landing.py abandon <change> <reason>`, by its own worker or a manager; `use-landing.py find <task>...` prints each open change of the tasks |
| `accept` | `use-landing.py accept <change> --owner-said <file>`, by a manager, once the owner says a merge its heartbeat names `unapproved` stands |
| `remove` | `use-landing.py remove <name>...` |

- **Release hook**: when the merge commit tracks `.github/plan-release.py`, the merge runs it as `plan-release.py <base sha> <merge sha> <folder>`, commits each file it writes, tags the commit with each tag it prints and pushes them with the base; a non-zero exit refuses the merge.
- **Merge check**: when the base moved since a judge first read the change, also when the head took that move in, and the merge commit tracks `.github/check-merge.py`, the merge runs `check-merge.py <base sha> <merge sha>` in a scratch worktree first, refusing on a non-zero exit, since two changes that each passed can break together; it may outlast a tool call, so run such a merge in the background.
- **Queue**: merges started together land in the order they asked, so start yours once approved and message nobody about order. A merge reads the base at its turn; one refused, killed or longer than an hour in its turn gives way, and is merged again by its own worker. A merge that needs the whole check takes in the waiting ones that merge cleanly over it: one check runs on them all, each lands as its own commit with its own tag, and when it fails each is checked alone, so a refusal is always about your own change.
- **Local branches**: push no work branch to `origin`, since `change`, the judge and `merge` read the local one; only `merge` pushes, the base and its tags.
- **Overlaps**: `use-landing.py overlaps [<file>...]` prints which open branches change the files yours changes, or the files you name, and where they or the base conflict with it; run it while you build and before `change`.
- **Base refs**: where a playbook writes `origin/<base>`, write `<base>`, since the local base is the one the merge moves.
- **Version clash**: where the base and a change both moved a plugin's `version` and nothing else conflicts, the merge takes the base's and lets the release hook set the next one, dropping a version you picked; every other conflict, and a clash in a plugin the change leaves otherwise as the base has it, is its worker's.
- **Refused merge**: an open question to the owner on a task the change cites, a conflict, a base moved back or rewritten since the verdict, files the merge would overwrite in the base's worktree, or a push `origin` refuses, changes nothing and names the cause. After a conflict or a refused push, pull the base and rebase or merge it in, then merge the approved sha again, judging only a tip whose conflict you resolved. A local base move that fails says `read <base> before you retry`; with `origin` holding the commit, bring the local base up to it and merge nothing again, since a merge whose commit the base already holds, known by its `Teamwork-Merge:` line, adds nothing and closes the change as merged.
- **Git by hand**: before you rebase, remove a worktree or ask whether work has landed, read **Git** of [code-shell.md](../check/code-shell.md#git).
