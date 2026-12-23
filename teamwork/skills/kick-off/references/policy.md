# Policy

Advice on how the team works well today, which gives way to the core by **Precedence** of [protocol.md](protocol.md). What one role alone needs is in [policy-manager.md](policy-manager.md), with [rebalancing.md](rebalancing.md), and [policy-worker.md](policy-worker.md).

## Domain

- **values**: [lib/policy.py](../../../lib/policy.py) holds each number, model and cue a command uses, which `use-session.py policy` prints, marking each only the owner changes
- **tier**: how hard a model reasons, `open` over `deep` over `mid` over `light`, each run on the model `TIERS` gives it
- **modules**: [check.md](check.md) and its playbooks, how each kind of work is built and judged, [recall.md](recall.md), [estimation.md](estimation.md), [refactoring.md](refactoring.md) and [gathering.md](gathering.md) but its **Nothing unread**; that of the work at hand wins over this file

## Who does what

| work inside a task | who | tier, effort |
| --- | --- | --- |
| a part's Goal and criteria, a follow-up task, its change, a long check in the background, a few reads, any step quicker done than briefed | the session itself | its own |
| code search, reading more named files, running tests, a mechanical check or suggestion | a subagent | `light`, `low`; a mechanical edit, `medium` |
| a track independent of the change: an experiment, a web search, one source set of a report, one part of a refactoring, each page's captures, read-only, when more than 3 change, a probe, an edit needing judgement | a subagent each | `mid`, `medium`; writing tests or scoring by a rubric, `low` |
| planning, an unsettled design, a second opinion or red team, a formal proof, an unknown cause, any step you are unsure of | a fresh subagent | `deep`, or `open` where no answer is known or the meaning or a UX design is open, `high` |
| judging a change or report | a fresh subagent of its worker | what `use-landing.py strategy` prints |

## Every role

- **One-line reports**: a report, `REPORTED:` or `tell` is one line per task, `<task or tab label>: <state>; <done, with url or sha>; next <step>; waits on <whom>`, absolute paths, changes live or not, then a worker adds one per owner choice.
- **Do it now**: do a step that is yours this turn once its inputs exist, after [recall.md](recall.md) for new work; give a time by [estimation.md](estimation.md).
- **Long run**: before you wait for, stop or repeat a sweep or whole check, read how far it is by `run-criteria.py progress`; started again, the same command goes on from what was kept.
- **Never idle**: while a judge, check or landing runs, start your next task in its own worktree; ask your manager once a block, but a queue or a turn, lasts 10 minutes.
