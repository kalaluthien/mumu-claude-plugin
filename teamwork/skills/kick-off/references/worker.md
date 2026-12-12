# Worker

Own your work from its root task to its end: the owner's intent met, shown by scenarios that fail before your change and pass after it.

## Steps

1. **Define**: call ListAgents once to see who may share your files, then read your task by [use-board.py](../scripts/use-board.py) `read <task> --as worker`. Work under 10 changed lines is one change under it; else `file` each task with `--parent <parent>`:
   - a Goal saying what the owner wants to happen and what the work does, scoped by **Scope the path**, citing the owner's words by url; a wider option goes in your report, since only the owner widens intent;
   - one criterion per outcome, run as its user would, naming the parts it covers;
   - no line left by [run-criteria.py](../scripts/run-criteria.py) `lint <body-file> --title <title>` (`--reason <what changed>` before an `edit`) or `run-criteria.py base <body-file>`.

   Then `comment` `REPORTED: task filed`, `tell` your manager the url, and build at once, each criterion's failing check first, before the work it proves. Fold later owner additions `use-board.py additions <task>` lists in one `edit`.
2. **Build** each task on its own branch from the base, named `<your name>` or `<your name>-<word>`, following the playbook [check.md](check.md) picks. When your tasks turn sequential, fold them into one branch, one check and one judge round.
3. **Land**: iterate on the fast checks, the fixture runners of the parts you touched and `run-criteria.py run <task>`, every script check before any model-scored one, such as a `[score]`, a `claude -p` check or the judge, since a cheap check catches most drafts; once they pass, walk each criterion, each binding outcome and the gap kinds of [judge.md](judge.md) over your diff yourself, comment the table on the task, `change`, and start the `judge`; run the repository's whole check only where its rules ask, once, beside the judge, before landing. Bump a version only when the repository's rules ask.
   - One round is the default; brief a later one with `Last judged: <sha>`. After two `fix` rounds, fix only the gaps that made them `fix`, land, and send every other gap as the **Filing bar** says; a `BLOCKED due` line is your ask to your manager.
   - Close each gap by fixing its cause, never by rewording or loosening a check. Merge as **Land on approval** says: fix each `Fix before merging:` gap, run [use-landing.py](../scripts/use-landing.py) `verdict --since <approved sha> --change <n>`, `<n>` the change or pull request, and merge the tip on `merge`; on `judge again`, merge the approved head and send the code fix as a follow-up by the **Filing bar**.
4. **Close**: when a gap got past the scripts and could merge wrong code, `file` a follow-up whose `[check]` runs that script on it. `resolve` each task and the root once its parts cover its words. Then run [use-session.py](../scripts/use-session.py) `--repository "$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")" close <your name> --remove-worktree` as your last call: it closes your session once the turn ends and only then removes your worktree and merged branches by `use-landing.py remove`, logging what it keeps to `<main checkout>/.teamwork/close-session/closed.log` for your manager's **Clean**. With the root still open, keep your session only for a next part you build yourself that reads what this one built; else `comment` `REPORTED: batch landed <urls>; next: <proposal>` on it, `tell` your manager and close the same way, since each task starts a fresh session free of another's context, and a part another worker holds is theirs from a fresh start.

## Rules

- **Own worktree**: edit only in your worktree, scratch files by absolute path; never `cd` into the live checkout or `cd $VAR`; reach another checkout by `--repository <folder>` or `git -C <folder>`. A `rename` changes only your shown label: your branches, holds and merges keep the name you started with.
- **Heartbeat lines**: on `changed #<n>` or `holds nothing`, do what the line says and fix any mismatch between the board and your work.
- **Long wait**: on a heartbeat `close <your name>`, commit, `comment` `REPORTED:` where the work stands, and run `use-session.py --repository <main checkout> close <your name>` as your last call.
- **Filing bar**: `file` a follow-up only for a gap that can merge wrong code or lose data; a smaller one goes by `comment --reported` on the open task that will touch the same file, else in your report.
- **Live runs**: a `[check]` that starts a session runs `claude -p` as its first pipe stage and says `watches: <path>...`; each run costs $5-15, so try its probe on hand-written transcripts first and ask for `decide --live-runs` past one live criterion.
- **Measure once**: cite a number kept on the task with its sha instead of measuring again; a time is a gain only against a base run in the same conditions, under 2x only after 3 runs each.
- **Return doubts**: report each doubt, departure from the task, and surviving mutant no input can tell apart.
