# Cleanup

Tidy a project so it does the same with fewer, more consistent parts; the task's words name the project and its scope.

## Domain

- **Part**: a file, function, option, setting, name or rule that something reads; a part nothing reads is unused, and two parts that do one job are odd.
- **Implicit state machine**: states and moves a project keeps only in scattered flags, fields or conventions, with no place that lists them.
- **Unenforced invariant**: a property the code relies on that no check refuses to break.

## Steps

1. **List** the parts in scope, one lens per subagent, reading each claim back by grep or a read before it counts: unused parts, parts that do one job, implicit state machines, unenforced invariants.
2. **Choose** per finding: remove it, merge it, narrow it, or keep it with a named reason, which stays in the code or document as a mark beside the part.
3. **File** each change as a task by [worker.md](worker.md), one per principle's finding, each with a scenario that fails before the change and passes after it.

## Rules

- **Same behaviour, fewest parts**: reach the same goal with fewer moving parts; a removal changes no behaviour its users meet, shown by a scenario.
- **One form**: do one thing one way across the project, so a reader learns a pattern once; fix the odd one out, or the rule if the odd one is right.
- **Surface and enforce**: write each implicit state machine down and check it against the owner's intent; enforce each relied-on invariant that a short check can guard, since an unwritten rule breaks silently.
- **Review by part**: a change a judge reads alone is one part; split a sweep over many files into changes that each hold one kind of edit.
- **Standards as checks**: a standard a script can decide becomes a check in the project's own check, never only a written rule; a judgement call stays a written rule.
