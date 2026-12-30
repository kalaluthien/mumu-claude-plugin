# Stopping

End or pause work before it lands, with nothing made lost.

## Domain

| the work | way |
| --- | --- |
| waits for the owner's word | `pause` |
| waits for another task | `pause --until <task>` |
| nobody wants any more | `drop` |
| belongs in another task | `fold --into <task>` |
| needs another worker, a stronger one too | `hand --to <name>`, with `--from <branch>` when it is to start from one of several |
| was cut off by a quota, a crash or a restart | **Cut off** |
| meets the weekly limit | **Week's end** |
| has new words its open change no longer fits; an addition it still fits is folded in, or follows it | **Changed course** |
| is to be done in parts | **Split** |

`stop-work.py --help` says what each of the first five does to the task, its change and those that wait on it. A worker's session closes unless it holds other work, and every branch, worktree and edit but ignored files is kept: only the owner's word removes one.

## Steps

1. **Ready**: `tell` each worker of the task to end what it runs and `comment` its next step, and `watch` it idle.
2. **Stop**: run [stop-work.py](../scripts/stop-work.py) with the way, and `--owner-said <file>` when the owner asked for it.
3. **Settle** each line it prints: free or stop a task that waits on dropped work, and `start` the worker a `hand` names.
4. **Tell** the owner the sentence it prints for a pause or a drop, with the hour a scheduled pause resumes by itself in place of "재개".

## Ways without a call

**Week's end**: the heartbeat tells each session by itself: `near`, save; `full`, stop at a sound point and start nothing; `go on`, take the next act your task notes, whether you stopped or the limit cut you off. A session that is gone comes back as **Cut off** says.

**Cut off**: `use-session.py restore <worker>`, `restore --all` for a whole team, or for a manager alone **Bring a manager back** of [succession.md](succession.md), then `tell` it to go on from its last report on the task and to start again what died with it: its runs, turns, subagents and `merge`. Ask nobody first, whatever ended it, then tell the owner what `restore` prints, once. When it cannot come back, `stop-work.py hand` keeps the edits left in its worktree for the worker you `start`.

**Changed course** and **Split**:

1. You `decide` on the task the new course, or the parts and which of them its worker keeps, and `tell` its worker. One that cannot do it answers now by `BLOCKED:`, with nothing changed: you `hand` the task on, and the new worker goes on from 3.
2. The worker commits every edit and `abandon`s the change.
3. For a new course it `edit`s the Goal and criteria. For a split it `file`s each part with `--parent`, naming in one you give away the old branch when work there helps, `hold`s the parts it keeps, and sends you by `tell` the urls of the others.
4. It goes on in its worktree, while you `start` a worker for each part given away, on a new branch from the base, and `depend` on one part each waiting task that needs only that part.

## Rules

- **Resume**: `decide` the holder the task's stop record names, or route a task with no such record, by the owner's word when it was parked, or at the reset you scheduled, then `restore` that session; `hand` the task to a new worker when it cannot come back.
