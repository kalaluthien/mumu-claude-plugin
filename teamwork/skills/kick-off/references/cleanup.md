# Cleanup

Tidy a project so it does the same with fewer, more consistent parts; the task's words name the project and its scope.

## Domain

- **Part**: a file, function, option, setting, name or rule something reads; one nothing reads is unused, and two that do one job are odd.
- **Implicit state machine**: states and moves kept only in scattered flags, fields or conventions.
- **Unenforced invariant**: a property the code relies on that no check guards.

## Steps

1. **List** the parts in scope, one lens per subagent (unused, odd, implicit state machines, unenforced invariants), confirming each claim by grep or a read.
2. **Choose** per finding: remove, merge, narrow, or keep with its reason marked beside the part.
3. **File** each change as a task, one per finding kind, each with a scenario that fails before and passes after; split a sweep over many files into changes that each hold one kind of edit, so a judge reads each alone.

## Rules

- **Same behaviour, fewest parts**: a removal changes nothing its users meet, shown by a scenario.
- **One form**: do one thing one way across the project; fix the odd one out, or the rule when the odd one is right.
- **Surface and enforce**: write each implicit state machine down against the owner's intent, and guard each relied-on invariant a short check can guard, as a check in the project's own check; a judgement call stays a written rule.
