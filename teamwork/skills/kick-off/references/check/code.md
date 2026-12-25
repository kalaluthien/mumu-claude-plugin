# Code

Build and judge a change to code of any kind, a refactor included.

## Steps

1. Build: settle a design, a boundary or a name by **Choose** of [asking.md](../asking.md#choose) and [refactoring.md](../refactoring.md), whose rules hold for a removal or a joined guard too, then write the failing test or probe first, as [code-tests.md](code-tests.md) says, through the code's own interface; where the repository keeps none, keep it in the scratchpad as a `[check]` of the task's body, until `run-criteria.py base` prints `base ok` and `run-criteria.py run` `pass`. A fixture check prints its case names and runs no `git` on the checkout, since the base run has no `.git`.
2. Build, a script that runs git or ends, removes or replaces something, or a call that hangs, runs on in the background or finds no command: read [code-shell.md](code-shell.md) first.
3. Build, what lives in, starts or reads a Claude Code session: read [code-sessions.md](code-sessions.md) first.
4. Build, a hook, monitor, live pane, start script or service: probe the live copy in a new session by [try-session.py](../../scripts/try-session.py) or on its host, never only its fixture; compile a pane first, quote beside each of the owner's layout words the live row that meets it, and keep text whole in a narrow width, the owner checking the looks. A check over a shell command takes its spellings from the shell's own tokenizer, exempts a text only when no program of the call can run or follow it, and judges the call whole on a token it cannot read.
5. Build, a refactor: follow [refactoring.md](../refactoring.md).
6. Build, a fault a judge or a user returned: before you edit, list the forms the old code already caught and write one rule for them all: each reader of a value, place that prints a message, and caller of a shared function with the answers it tests for. At a second form no rule covers, make the step undoable instead of guarding it. Code that foretells or guards an operation calls that operation, never a model of it.
7. Build: run each criterion's own command as it is written, and the fixture runners of the parts you changed: at least each that names a file you changed or a script that loads it, itself or through another, as `git grep -lw <name> -- '*fixtures/*'` lists them, or, for a module most runners name, the function or option you changed, and by a few old words of a printed sentence you changed, since a runner missed refuses the merge late, reading a failing eval case's transcript. Start a runner in the background with no `timeout` around it, since its wait for one of the machine's places counts. Then run `run-criteria.py sweep <task>` in the background before the first judge, or never, and then say why in the change's text; after each later fix run it with `--since <sha of your last sweep>`. Make a criterion need, or drop, each hunk it names.
8. Judge: follow [code-judge.md](code-judge.md).

## Rules

- **Numbers and findings**: a number, bound or comparison you report holds to [research.md](research.md#rules); check an earlier finding against today's files before you act on it.
- **Recorded, not inferred**: a guard tests a fact a record already holds, or has one kept as the thing happens, before it works the fact out from traces such as a log, since each way to work it out fails in cases of its own.
- **Pass the known shape**: a step that spares a check, such as one that carries an approval, names the one ordinary shape it passes, tests for it first and sends every other to the check, since closing each bad way as a judge finds it leaves the next one open.
- **A move is one rename**: refuse a move that needs a copy and a delete, since a delete that stops half-way leaves an undo that removes the original.
- **Usage says when**: a usage line names who calls each form and when, since an agent runs whatever the line seems to offer.
- **Refusal says facts**: a refusal names what stopped it and what must hold, no step it works out itself, such as a commit to rebase from, unless that is right in every case, since its reader follows it unchecked.
- **Refusal on real records**: before a new refusal goes to its judge, run it read-only over the records it will meet, and look at each one it refuses.
- **Judge tier**: `mid`, `high`; under 10 changed lines, `mid`, `medium`.
