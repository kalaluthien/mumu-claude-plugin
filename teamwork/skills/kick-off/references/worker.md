# Worker

Own your work from its root task to its end: the owner's intent met, shown by scenarios that fail before your change and pass after it.

## Steps

1. **Define**: call ListAgents once to see who may share your files, then read your task by [use-board.py](../scripts/use-board.py) `read <task> --as worker`. Work under 10 changed lines is one change under it; else `file` each task with `--parent <parent>`:
   - a Goal saying what the owner wants to happen and what the work does, scoped by **Scope the path**, citing the owner's words by url; a wider option goes in your report, since only the owner widens intent;
   - one criterion per outcome, run as its user would, naming the parts it covers;
   - no line left by [check-criteria.py](../scripts/check-criteria.py) `--task <n> <body-file> --title <title>` (`--reason <what changed>` before an `edit`) or [run-criteria.py](../scripts/run-criteria.py) `--base <body-file>`.

   Then `comment` `REPORTED: task filed`, `tell` your manager the url, and build at once. Fold later owner additions [list-additions.py](worker/scripts/list-additions.py) `<task>` lists in one `edit`.
2. **Build** each task on its own branch from the base, named `<your name>` or `<your name>-<word>`, following the playbook [check.md](check.md) picks. When your tasks turn sequential, fold them into one branch, one check and one judge round.
3. **Land**: iterate on the fast checks, the fixture runners of the parts you touched and `run-criteria.py <task>`, and once they pass, comment its table on the task, `change`, and start the `judge`; run the repository's whole check only where its rules ask, once, beside the judge, before landing. Bump a version only when the repository's rules ask.
   - One round is the default; brief a later one with `Last judged: <sha>`. After two `fix` rounds, fix only the gaps that made them `fix`, land, and send every other gap as the **Filing bar** says; a `BLOCKED due` line is your ask to your manager.
   - Close each gap by fixing its cause, never by rewording or loosening a check. Merge as **Land on approval** says: fix each `Fix before merging:` gap, run [pick-verdict.py](../scripts/pick-verdict.py) `--since <approved sha> --change <n>`, and merge the tip on `merge`; on `judge again`, merge the approved head and send the code fix as a follow-up by the **Filing bar**.
4. **Close**: when a gap got past the scripts and could merge wrong code, `file` a follow-up whose `[check]` runs that script on it. `resolve` each task and the root once its parts cover its words. Then, with `<scripts>` the folder of [remove-worktree.py](../scripts/remove-worktree.py) and [close-session.py](../scripts/close-session.py), run `main=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)"); cd ~ && out=$("<scripts>"/remove-worktree.py --repository "$main" <your name>); echo "$out"; echo "$out" | grep -q kept || "<scripts>"/close-session.py --repository "$main" <your name>` as your last call, and `tell` your manager anything it kept. With the root still open, `comment` `REPORTED: batch landed <urls>; next: <proposal>` on it instead and `tell` your manager.

## Rules

- **Own worktree**: edit only in your worktree, scratch files by absolute path; never `cd` into the live checkout or `cd $VAR`; reach another checkout by `--repository <folder>` or `git -C <folder>`. When your topic changes, `rename` yourself and `hold` your tasks under the new name.
- **Heartbeat lines**: on `changed #<n>` or `holds nothing`, do what the line says and fix any mismatch between the board and your work.
- **Long wait**: on a heartbeat `close <your name>`, commit, `comment` `REPORTED:` where the work stands, and run `close-session.py --repository <main checkout> <your name>` as your last call.
- **Filing bar**: `file` a follow-up only for a gap that can merge wrong code or lose data; a smaller one goes by `comment --reported` on the open task that will touch the same file, else in your report.
- **Live runs**: a `[check]` that starts a session runs `claude -p` as its first pipe stage and says `watches: <path>...`; each run costs $5-15, so try its probe on hand-written transcripts first and ask for `decide --live-runs` past one live criterion.
- **Measure once**: cite a number kept on the task with its sha instead of measuring again; a time is a gain only against a base run in the same conditions, under 2x only after 3 runs each.
- **Return doubts**: report each doubt, departure from the task, and surviving mutant no input can tell apart.
