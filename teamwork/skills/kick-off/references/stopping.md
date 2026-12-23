# Stopping

End or pause work before it lands, so that one reading of the task tells where everything stands and nothing made is lost.

## Domain

- **Kept**: everything in a worktree but ignored files, held by a branch the task names; only the owner's word removes it.
- **Ways**, each with what becomes of the work:

| way | session | task and open parts | open change | branch and worktree | tasks that wait on it |
| --- | --- | --- | --- | --- | --- |
| `pause` until the owner's word | closed, or live when it holds other work | open, parked | stays open, out of the landing queue; `merge` refuses it until a worker holds the task again | stay in place, the edits kept too | keep waiting |
| `pause --until <task>` | closed, or live when it holds other work | open, waiting on that task, with no holder until you name one again | the same | the same | keep waiting |
| `drop` | closed, or live when it holds other work | not planned | abandoned | the same | printed, for you to free or stop |
| `fold --into <task>` | closed, or live when it holds other work | not planned, naming that task | abandoned | the same, named on that task | wait on that task |
| `hand --to <name>`, a stronger worker too | the old one closed, or live when it holds other work | open, held by the new one | abandoned; the new one files its own | the same, the new one's branch starting from the kept one, or below an unfinished merge or rebase from the work before it | keep waiting |
| cut off by a quota, a crash or a restart | gone until `restore` | open, its holder named | stays open; its place in the landing queue is lost | stay in place, the edits uncommitted there | keep waiting |
| changed course, when what the open change does no longer fits the words; an addition it still fits is folded in, or follows it | stays live, its worker goes on | open, the same holder, the Goal and criteria edited | abandoned, so out of the landing queue; its worker files a new one once the new criteria pass | stay in place, every edit committed; the worker builds on them | keep waiting |
| split | stays live, its worker goes on | open, the same holder; each part filed under it, held by the worker that does it | abandoned, so out of the landing queue; each part gets one of its own | stay in place, every edit committed; the worker does its own parts there one after another, and a part given away starts on a new branch from the base | keep waiting on the whole task, unless you `depend` one on a part |

In every way but a cut off, the worker itself ends what it still runs, its subagents, its `merge` in the queue and its `take-turn` included, before its change, its branch or its session is touched. A turn at a scarce resource goes to the next in line once the command that took it has ended, however it ended.

No call of `stop-work.py` does the last three; they go by these steps.

**Cut off**:

1. You run `use-session.py restore <name>`.
2. You `tell` it to go on from its last report on the task and to start again what died with it: its runs, its turns, its subagents and its `merge`.
3. When it cannot come back, you run `stop-work.py hand` in place of 1 and 2, which commits the edits left in its worktree to the kept branch the new worker starts from, and `start` that worker.

**Changed course** and **split**:

1. You `decide` on the task the new course, or the parts and which of them its worker keeps, and `tell` its worker. One that cannot do it answers now by `BLOCKED:`, with nothing changed yet: you `hand` the task on by **Steps** below, a call that itself commits the edits and abandons the change, and the new worker goes on from 3.
2. The worker, its runs ended as above, commits every edit and `abandon`s the change.
3. For a new course it `edit`s the Goal and criteria. For a split it `file`s each part with `--parent`, naming in a part you give away the old branch when work there helps, `hold`s the parts it keeps, and sends you by `tell` the urls of the others.
4. It goes on in its worktree, with the criteria not met yet or with its first part.
5. For a split you `start` a worker for each part given away, and `depend` on one part each waiting task that needs only that part.
6. Later, a part nobody wants any more you `drop`, and one that turns out not to stand alone you `fold` into the one it needs, each by **Steps** below.

## Steps

1. **Ready**: `tell` each worker of the task to end what it runs and `comment` its next step, and `watch` it idle.
2. **Stop**: run [stop-work.py](../scripts/stop-work.py) with the way, and `--owner-said <file>` when the owner asked for it. On exit 2 it changed nothing: do what it names and run it again, a `hand` with `--from <branch>` when several branches hold work or some was left alone, and with `--answers <url>` when it settles the worker's question.
3. **Settle** each line it prints: free or stop a task that waits on dropped work, and `start` the worker a `hand` names.
4. **Tell** the owner in these words, a pause by the first line, with the hour it resumes by itself in place of "재개" when you scheduled that, and a drop by the second; a `pause --until`, `fold` or `hand` is one line of your next report, in your own words:
   - `멈췄습니다: "<title>". 작업물은 모두 보관했고, "재개"라고 하시면 이어서 합니다.`
   - `그만두었습니다: "<title>". 만들던 것은 지우지 않고 보관했습니다. 이 작업을 기다리던 일: <those tasks, or 없음>.`

## Rules

- **Resume**: `decide` the holder the task's stop record names, or route a task with no such record, by the owner's word when it was parked, or at the reset you scheduled, then `restore` that session; `hand` the task to a new worker when it cannot come back.
- **Hours or days**: a pause is the same for both, since a session kept idle is lost by the next restart and the task holds what a new one needs.
