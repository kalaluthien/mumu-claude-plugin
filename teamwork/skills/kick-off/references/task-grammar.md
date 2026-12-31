# Task grammar

How a task is written: prose a person reads, and data as options of `use-board.py`. A write this grammar refuses posts nothing and names the fix.

## Words

- **outcome**: a behaviour the owner's words ask for, seen by running the system, or a question a report answers
- **limit**: the end of an outcome, `Leaves out: <the odd inputs or cases>; a miss there costs <what>.` It names only what is not done, since a thing still to be built is an outcome, and bounds the work only in cases the owner's words do not name, and never drops, delays or weakens what they ask for, hold fixed or forbid; where only such a limit is left, write `No limit: <the words that ask for all>`, which still asks for no input made only on purpose (**Intent** of [gaps.md](gaps.md))
- **scope the path**: a change's scope takes in every flow that runs it: callers, the steps before and after, and whoever meets its result

## Records

A comment opens with a keyword the posting verb writes: `BLOCKED` asks a question, and the asker goes on with what the answer does not touch; `REPORTED` informs, each finding citing its source; `DECIDED` decides, or records an event of `hold`, `depend` or `edit`, which binds nothing. Each record keeps its author, time and the fields of [board-record-schema.json](../assets/board-record-schema.json); the holder `owner` alone parks a task, and a worker's `read` leaves out a `judge note`. Nothing is edited or deleted; the latest value wins.

- **Binds**: a decision binds its task and its parts until one in the same tree supersedes it by `decide --supersedes <url>`; only a decision `--by owner` supersedes the owner's.
- **Questions**: a `BLOCKED` (`comment --again <url>` repeats one) stays open until a decision `--answers` its url, `--by owner` for one asked of the owner (`--asks owner`, with numbered `--option`s).

## Body

A root's body opens with one plain sentence, then the owner's words verbatim and a `Why:` line. A task's body holds only `## Goal`, the intent with its purpose, each guess marked `(guess)` and a `Path:` line naming the flow of the changed part, and `## Definition of done`, one item per line opening `N.` or `-`, each a criterion or a part `N. [task] #n <title>`. After `file`, only `edit` changes it, taking the whole new body.

- **criterion**: `1. [check] **<name>**: <details>`, a scenario command that runs the real system and prints `PASS`, on base `FAIL`, never only a text scan, nor piping a run into `grep -q`, nor that a fresh reader finds none of an open kind, since each new reader names more; or `[score]`, a yes-or-no rubric over a named sample scored at base and head, its pass mark set after measuring the base. A document task's check is a `claude -p` run or a `[score]`.
- **time limit**: a limit on a run counts its own time, by `limit-run <seconds> -- <command>`, so a busy Mac fails no sound run; a time promised to a person counts the wall, and the criterion says `wall`.
- **Fresh sample**: a `[score]` over a sample under its pass mark is mended over the whole set, then scored on items not scored before, by a new seed `comment`ed on the task; a sample that is the whole set is scored again as it is.
- **covers**: each criterion names the parts it checks as backticked paths, folders or `<path>#<section>`, a Markdown heading's anchor, so `run-criteria.py since <sha>` re-judges only what a fix touched.
- **frozen**: after the first judge, only a `DECIDED:` of the manager or owner changes or removes a criterion; its worker may add one, or a `covers:` path, telling its judge.
- **costly**: a `[check]` that spends money says `paid: <n>`, unquoted, the most runs a sweep gives it; one needing a scarce resource says ``slot: `<command>` ``, the project's test that the caller holds its slot, and runs only then; one that starts a session runs `claude -p` as its first pipe stage and says `watches: <path>...`.
- **Plain words**: a title, decision, summary line or criterion name is read at once by someone who knows no history: one idea, everyday words, no task number.

## States

A task is open, completed or stopped, with one parent at most. `reopen`, or an `edit` adding a part, opens it with its closed ancestors; a parent with no criterion completes with its last part. An open task waits, first match, on an open owner question, on the holder `owner` (`parked`), on an open task it depends on, else on its holders.
