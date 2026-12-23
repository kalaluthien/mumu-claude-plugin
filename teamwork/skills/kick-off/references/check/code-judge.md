# Code judge

Judge a change to code, after the steps of [judge.md](../judge.md).

## Steps

1. Run `run-criteria.py sweep <task>`, with `--since <sha>` when your brief names `Last judged: <sha>`, then make every mutant of the rest in this round by **Mutants** of [code-tests.md](code-tests.md), such as a changed call, string or path and an input of each form a caller meets, one copy per file, and name each that survives.
2. A hook, monitor, live pane or guard: `delegate` one probe at `mid`, `medium`, briefed with every outcome, its limit and the head tree without the worker's scenarios, to combine behaviours as a user would and reply `PASS` or `FAIL` per outcome; rerun one of its steps before you count it. Run by hand each runner that covers it and that a check's `note` names with a `skip`.
