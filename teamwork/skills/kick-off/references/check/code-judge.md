# Code judge

Judge a change to code, after the steps of [judge.md](../judge.md).

## Steps

1. Sweep: read the file your brief's `Sweep log:` names when its own `sweep of` line answers for the head you judge, as the brief says; with no such line, whatever the worker tells, run `run-criteria.py sweep <task>`, with `--since <sha>` when your brief names `Last judged: <sha>`.
2. Mutants, all in this round, by **Mutants** of [code-tests.md](code-tests.md), one copy per file:
   - In the list the change's text heads `Mutants at <sha>:`, one counts as tried when a case caught it and neither its file nor that case's runner changed since `<sha>`. Run one or two of the tried, of your own pick. When one is not caught as told, the list is void.
   - Spend the rest on what is not so tried, never taken as passed: a changed call, string or path, and an input of each form a caller meets. Before you run them, strike each that breaks the same thing as a tried one.
   - With no list, none with a sha, or a void one, make every mutant yourself.
   - Name each that survives.
3. A hook, monitor, live pane or guard: `delegate` one probe at `mid`, `medium`, briefed with every outcome, its limit and the head tree without the worker's scenarios, to combine behaviours as a user would and reply `PASS` or `FAIL` per outcome; rerun one of its steps before you count it. Of the runners that cover it, run by hand each one a check's `note` says it skipped.
