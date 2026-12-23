# Code

Build and judge a change to a script, module, fixture, hook, monitor, live pane, guard, the landing or the board's writes, or a refactor of any of them.

## Steps

1. Build: settle a design, a boundary or a name as **Choose** of [asking.md](../asking.md#choose) says, then write the failing test or probe first, as [code-tests.md](code-tests.md) says, through the code's own interface, so it fails when the behaviour breaks; where the repository keeps none, keep it in the scratchpad as a `[check]` of the task's body, and run `run-criteria.py base --ref <base> <body-file>` until it prints `base ok` and `run-criteria.py run <body-file>` until `pass`. A fixture check prints its case names, and keeps `git` of the checkout out of its command, since the base run has no `.git`.
2. Build, a script that runs git or ends, removes or replaces something, or a call that hangs, runs on in the background or finds no command: read [code-shell.md](code-shell.md) first.
3. Build: run the fixture runners of the parts you changed, reading a failing eval case's transcript, then sweep by [run-criteria.py](../../scripts/run-criteria.py) `sweep [--since <sha of your last sweep>] <task>` in the background and make a criterion need, or drop, each hunk it names.
4. Build, what lives in, starts or reads a Claude Code session, such as a hook, monitor, workflow, eval or transcript reader: read [code-sessions.md](code-sessions.md) first.
5. Build, a hook, monitor, live pane, start script or service: probe the live copy in a new session by [try-session.py](../../scripts/try-session.py) `open --plugin <folder>` or on its host, never only its fixture; compile a pane first, quote beside each of the owner's layout words the live row that meets it, and keep text whole in a narrow width, the owner checking the looks; a check over a shell command takes its spellings from the shell's own tokenizer, and exempts a text only when no program of the call can run or follow it, judging the call whole on a token it cannot read.
6. Build, a refactor: list every user of the old form by `git grep -nw <name>`, fixtures, stored names and the words for its role included, give each one verdict (merge, delete, move, guard or keep), apply them by script, again after a rebase, and report the counts before and after; done when the suite passes as on the base, `git grep` finds no old name, and the live copy loads.
7. Build, a fault a judge or a user returned: before you edit, list the forms the old code already caught and write the one rule that covers every form, the forms being each reader of a value, each place that prints a message, and each caller of a shared function with the answers it tests for; at a second form no rule covers, make the step undoable instead of guarding it.
8. Judge: run the sweep, with `--since <sha>` when your brief names `Last judged: <sha>`, then make every mutant of the rest in this round, such as a changed call, string or path and an input of each form a caller meets, as **Mutants** of [code-tests.md](code-tests.md) says, batched one copy per file, and name each that survives.
9. Judge, a hook, monitor, live pane or guard: delegate one probe, briefed with every outcome, its limit and the head tree without the worker's scenarios, to combine behaviours as a user would and reply `PASS` or `FAIL` per outcome; rerun one of its steps before you count it.

## Rules

- **Numbers and findings**: a number, a bound or a comparison you report holds to the rules of [research.md](research.md#rules), and a finding recorded earlier is checked against today's files before you act on it.
- **One owner**: only the module that holds a state changes it, and input, output and policy come from outside, so a part goes by deleting its files and one line.
- **Recorded, not inferred**: a guard tests a fact a record already holds, or has one kept as the thing happens, before it works the fact out from traces such as a log, since each way to work it out fails in cases of its own.
- **A move is one rename**: refuse a move that needs a copy and a delete, since a delete that stops half-way leaves an undo that removes the original.
- **Usage says when**: a usage line names who calls each form and when, since an agent runs whatever the line seems to offer.
- **Refusal on real records**: before a new refusal goes to its judge, run it read-only over the records it will meet, and look at each one it refuses.
- **Shared install last**: remove what lies outside the repository only once the change that stops loading it has landed and sessions have reloaded.
- **Judge tier**: `mid`, `high`; under 10 changed lines, `mid`, `medium`.
