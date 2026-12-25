# Policy

Advice on how the team works well, which gives way to the core by **Precedence** of [protocol.md](protocol.md).

## Domain

- **tier**: how hard a model reasons, `open` over `deep` over `mid` over `light`, each run on the model `use-session.py policy` prints with every other value a command uses
- **modules**: [check.md](check.md) and its playbooks, [recall.md](recall.md), [estimation.md](estimation.md), [refactoring.md](refactoring.md), [rebalancing.md](rebalancing.md), both role policies, and [gathering.md](gathering.md) but its **Nothing unread**; that of the work at hand wins over this file

## Who does what

| work inside a task | who | tier, effort |
| --- | --- | --- |
| code search, reading more named files, running tests, a mechanical check | a subagent | `light`, `low`; a mechanical edit, `medium` |
| a track independent of the change: an experiment, a web search, one source set, a probe, an edit needing judgement | a subagent each | `mid`, `medium`; writing tests or scoring by a rubric, `low` |
| planning, an unsettled design, a second opinion, a proof, an unknown cause, any step you are unsure of | a fresh subagent | `deep`, or `open` where no answer is known or the meaning or a UX design is open, `high` |

## Every role

- **One-line reports**: a report, `REPORTED:` or `tell` is one line per task, `<task or tab label>: <state>; <done, with url or sha>; next <step>; waits on <whom>`, absolute paths, changes live or not, then a worker adds one per owner choice.
- **Do it now**: do a step that is yours this turn once its inputs exist, yourself when briefing takes longer, after [recall.md](recall.md) for new work; give a time by [estimation.md](estimation.md).
- **Long run**: before you wait for, stop or repeat a sweep or whole check, read `run-criteria.py progress`; the same command goes on from what was kept.
- **Never idle**: while a judge, check or landing runs, start your next task in its own worktree.
