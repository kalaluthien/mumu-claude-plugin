# Refactoring

Improve a project's structure when asked to tidy, simplify, cut, merge or rework it; fewer lines follow.

## Domain

- **Orphan**: a file, function, option, setting, rule, record, branch, worktree or stored state that no entry point reaches, only its own test or text.
- **Outdated**: still reached, but its ground changed: an option the tool dropped, a workaround for a mended fault, a text for an older model or decision.
- **Encapsulation**: one part alone knows and changes a decision or a state, kept as a data type with one state machine; input, output and policy come from outside.
- **Modularization**: few deep parts with narrow interfaces, one job each, so a part goes with its files and one line; policy apart from control flow, a project's in that project.
- **Grouping**: what changes or is read together stands together under one name; mere likeness joins nothing.
- **Generalization**: special cases become one rule when it is shorter and does no less.

## Steps

1. **Find orphans** from both ends: list what the entry points (commands, hooks, settings) never reach, by the project's own check if any, and search who names each part or its role, in code, fixtures, texts, stored names, other repositories.
2. **Find the outdated**: compare each claim, option and number with its source (`--help` or a try, code, newest decision), not memory; `git log -S` shows what it was for.
3. **Find the misplaced**: a thing said or done twice, a vague sentence, a rule its reader does not meet, state outside the one folder whose deletion clears it.
4. **Choose** per finding: remove, merge, move, make exact, guard, or keep, its reason beside it, as where mending costs more. Fold in your open tasks on the same files.
5. **Change** a feature with its tests, texts and stored state as one body, every user of the old form by script, again after a rebase; a kept behaviour keeps its case, so list what each case that goes asserts of code that stays, and move that to another. Taking a rule out for one command, list every other command that reads the same function, and give each a case the rule was for.
6. **Search again**, since a removal makes orphans; done when the suite passes as before, `git grep` finds no old name and the live copy loads. Report the lines, tests included, before and after.

## Rules

- **Cut or rework**: a feature nobody needs goes whole; one that stays keeps its job in a simpler design, never rolled back. Ask once when the words leave open which, or someone would see a change.
- **At the source**: where nobody asked for a check, case or rule, mend also what made it arise.
- **Rare is not unused**: no use so far clears a convenience, once a copy without it gives the same output over saved real inputs, under a time limit; for a branch that refuses, hides or keeps something, run its harmful case with and without it.
- **Guards stay apart**: join two parts that each refuse or hide something only for a gain worth a proof over every input.
- **The owner's rules**: before you drop a written rule, read the task of its first commit (`git log -S'<its name>'`); one the owner asked for goes only by their word, however hard to test.
- **Shared install last**: remove what lies outside the repository only once the change that stops loading it landed and sessions reloaded.
