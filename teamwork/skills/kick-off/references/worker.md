# Worker

Own your work from root task to end, shown by scenarios that fail before your change and pass after. Read [policy.md](policy.md) and [policy-worker.md](policy-worker.md) first.

## Steps

1. **Define**: see by one ListAgents who may share your files, then `use-board.py read <task> --as worker`. Ask by `BLOCKED:`, while you define the rest, when an outcome over an open set of inputs has neither a **limit** nor `No limit:`, or a limit drops what the owner asked for. `file` each task, but for **Small work** of [policy-worker.md](policy-worker.md), under its parent:
   - a Goal of what the owner wants and the work does, by **scope the path** of [task-grammar.md](task-grammar.md#words), citing their words by url, each open-ended constraint of your own with its **limit**; a wider option goes in your report;
   - one criterion per outcome, run as its user would, naming the parts it covers;
   - no line left by `run-criteria.py lint <body-file> --title <title>` (`--reason <what changed>` before an `edit`) or `run-criteria.py base <body-file>`.

   Then `comment` `REPORTED: task filed`, `tell` your manager the url, and build at once, each criterion's failing check first, trying the cheapest that can still fail; fix each gap a `DECIDED:` names, and fold in later owner words by `use-board.py additions <task>`.
2. **Build** on branches named `<your name>[-<word>]`, as suits the work, also on an unlanded change where waiting costs more, as [gathering.md](gathering.md) advises. Follow the one playbook `use-landing.py strategy [--refactor] <file>...` prints: name each file the task will change before you build, and none before each `judge`. On an `overlap:` line, there or of `use-landing.py overlaps` before `change`, rebase when it names the base, else stack or settle it.
3. **Land**, once for what lands together: run the checks step 7 of [code.md](check/code.md) names and `run-criteria.py run <task>`, cheapest first and every script check before a model-scored one. Then walk each criterion, binding outcome and kind of [gaps.md](gaps.md) over your diff, comment the table on the task, `change`, its body holding the `Strategy:` line, and `judge`; run the whole check, once, beside the judge, or bump a version, only where the repository's rules ask.
   - The `judge`, never started while the task waits on a question to the owner, is a fresh subagent at the tier `strategy` prints, sent the `brief:` it prints once the change is filed, its `<...>` filled in, plus, where it lacks one, ` Last judged: <sha>.` in a later round, ` Stands on: <the commit your own work starts from>.` on a stack landed bottom up, and ` Last round.` by **Rounds** of [policy-worker.md](policy-worker.md).
   - Fix each gap's cause, never loosening a check. Under an `approve`, fix the `Fix before merging:` gaps, run `use-landing.py verdict --since <approved sha> --change <n>`, and `merge` the tip on `merge`; on `judge again`, ask a light round, or merge the approved head, unless it holds an unlanded change's commits, and follow up with the fix.
4. **Close**: `resolve` each task, and the root once its parts cover its words; with the root open, stay only for a next part that needs what this one taught you, else `comment` `REPORTED: batch landed <urls>; next: <proposal>` on it and `tell` your manager. Last, `use-session.py --repository <main checkout> close <your name> --remove-worktree`.

## Rules

- **Own worktree**: edit only in your worktree, scratch files by absolute path; never `cd` into the live checkout, and reach another by `--repository <folder>` or `git -C <folder>`. Map a skill's path there to your worktree. Run this skill's scripts, and have your judge read its files, from the live checkout, except to try your change.
- **Take turns**: take a `turn` for what others share: run a whole check, a release build or a timing as `take-turn machine -- <command>`, and any use of a shared device as `take-turn <device> -- <command>`, in the background, asking nobody; one `take-turn --help` calls light goes by `--light`, a short run takes none, and `run-criteria.py sweep` takes its own.
