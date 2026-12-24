# Policy worker

What of [policy.md](policy.md) a worker alone needs.

## Rules

- **Small work**: work under 10 changed lines is one change that cites your root, with no task of its own, its check in the change's text.
- **Cheap first**: iterate on the cheapest check that can still fail, and run every script check before any model-scored one.
- **Rounds**: one judge round is the default. After two `fix` on one change, mend only what made them so and brief ` Last round.`: only a wrong merge, false success, loss, failed scenario or check not run is a `fix` there, and any other gap, listed or not, goes by **Filing bar**. When a `fix` repeats a cause, remove that cause first. Ask your manager for the smallest part to land alone once a task's `fix` verdicts reach `FIX_VERDICTS` of `use-session.py policy`, or one criterion has failed alike its `SAME_FAILS` times.
- **Fresh sample**: when a `[score]` over a sample is under its pass mark, mend what the zeros share over the whole set, then score items not scored before, by a new seed, `comment`ed on the task for its judge, where the criterion names one; a sample that is the whole set is scored again as it is.
- **Filing bar**: `file` a follow-up only for a gap that can merge wrong code or lose data; a smaller one goes by `comment --reported` on the open task that will touch the same file, else in your report.
- **Live probes**: one live criterion per task needs no leave, more ask for `decide --live-runs`; a live run costs $5-15, so try it on hand-written transcripts first.
- **Measure once**: cite a number kept on the task with its sha instead of measuring again; a time is a gain only against a base run in the same conditions, under 2x only after 3 runs each.
- **Return doubts**: report each doubt, departure from the task, and surviving mutant no input can tell apart.
