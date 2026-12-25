# Gathering

Advice for work that stands on an unlanded change, or lands together with other parts; **Nothing unread** alone always holds.

## Rules

- **Real commits**: build on the other change's own commits, several merged when you need several. A copied commit passes the scripts unseen, so only a judge can tell that it is another's work.
- **Follow it**: rebase onto each mend below. Work no judge has read yet is a base too, when doing yours again costs less than the wait.
- **Land a stack**: file each change into the base they all land on, never into the lower one's branch, since an open change keeps its base; land from the bottom up, each as **Another's commit** of [landing-git.md](adapters/landing-git.md) says; or by its top alone, for every task below, in place of the lower changes.
- **Nothing unread**: a head whose judge was told `Stands on:` never lands with the commits below it: merge the rebased tip, once `verdict --since` or a light round approves it. A top that lands alone is judged from the base, with no `Stands on:`.
- **Gather parts**: give each part a commit with its name in it, so a fault can be found, and split when a judge can no longer read it all at once, since one failure holds every part. A change that closes several tasks names each in its title as `(task <n>)`, since `merge` looks for an open question to the owner only there.
- **Feed one branch**: each worker builds in its own worktree on its own branch, and the one who lands the work takes them in by `git merge`. Leave a feeding branch unfiled, so nothing lands twice.
