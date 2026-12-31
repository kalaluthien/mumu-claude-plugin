# Code

Build and judge a change to code.

## Steps

1. Build: settle a design or a name by **Choose** of [asking.md](../asking.md#choose), then `git grep` each place that writes or reads a value before you change what it means or how it is made, and write the failing test or probe first, as [code-tests.md](code-tests.md) says, through the code's own interface; where the repository keeps none, keep it in the scratchpad as a `[check]` of the task's body, until `run-criteria.py base` prints `base ok` and `run-criteria.py run` `pass`. A fixture check prints its case names and runs no `git` on the checkout, since the base run has no `.git`.
2. Build, a script that runs git or ends, removes or replaces something, or a call that hangs, runs on in the background or finds no command: read [code-shell.md](code-shell.md) first.
3. Build, what lives in, starts or reads a Claude Code session: read [code-sessions.md](code-sessions.md) first.
4. Build, a hook, monitor, live pane, start script or service: probe the live copy in a new session by [try-session.py](../../scripts/try-session.py) or on its host, never only its fixture; for a pane, quote beside each of the owner's layout words the live row that meets it, the owner checking the looks. A check over a shell command takes its spellings from the shell's own tokenizer, exempts a text only when no program of the call can run or follow it, and judges the call whole on a token it cannot read.
5. Build, a refactor, a removal or a joined guard: follow [refactoring.md](../refactoring.md).
6. Build, a fault a judge or a user returned: before you edit, list the forms the old code caught and each other way to the same act, and write one rule for them all: each place that prints a message and caller of what the mend changes, with the answers it tests for. At a second form no rule covers, make the step undoable instead of guarding it. Code that guards an operation calls it, never a model of it.
7. Build: run each criterion's own command as written, and at least each fixture runner that names a file you changed or a script that loads it, itself or through another, as `git grep -lw <name> -- '*fixtures/*'` lists them, or, for a module most runners name, the function or option you changed, and by a few old words of a printed sentence you changed. Start a runner in the background with no `timeout` around it, since its wait for one of the machine's places counts. Then run `run-criteria.py sweep <task>` in the background before the first judge, or never, and say why in the change's text; after each later fix run it with `--since <sha of your last sweep>`. Make a criterion need, or drop, each hunk it names. Where you tried mutants, put in the change's text, headed `Mutants at <sha>:`, each one with the case that caught it, as the script that tried them printed it, and run that script anew after a later fix.
8. Judge: follow [code-judge.md](code-judge.md).

## Rules

- **Recorded, not inferred**: a guard tests a fact a record holds, never traces such as a log.
- **Pass the known shape**: a step that spares a check names the one ordinary shape it passes and sends every other to the check.
- **A move is one rename**: refuse a move that needs a copy and a delete.
- **Refusal says facts**: a refusal names what stopped it and what must hold, and a step only when it is right in every case; before its judge, run a new one read-only over the records it will meet.
- **Judge tier**: `mid`, `high`; under 10 changed lines, `mid`, `medium`.
