# Policy

How the team works well today: advice that can change without touching the core, which [protocol.md](protocol.md) and the playbooks and adapters it names hold. A policy that clashes with the core gives way, as **Precedence** there says.

## Domain

- **values**: [lib/policy.py](../../../lib/policy.py) holds each number, model and cue that a command uses and a new model, price or way of working would change; `use-session.py policy` prints them, marking each the owner set, which only the owner's word changes. A number here is one no command uses
- **tier**: how hard a model reasons, `open` over `deep` over `mid` over `light`, each run on the model `TIERS` gives it
- **modules**: [check.md](check.md) and its playbooks say how each kind of work is built and judged, [recall.md](recall.md) how earlier work is found, [estimation.md](estimation.md) how a time is given, [cleanup.md](cleanup.md) how a project is tidied, and `use-session.py steer` the lines that steer a worker. The module for the kind of work wins over this file

To change policy, edit or replace one of these and nothing else.

## Who does what

This table alone says who does a piece of work, at what tier and effort.

| work | who | tier, effort |
| --- | --- | --- |
| writing a root, its outcomes and their limits | the project's one manager | what `use-session.py start` enforces |
| writing a part's Goal and criteria, or a follow-up task | the worker that builds the part or found the gap | its own session's |
| building a root, however small | a new worker, even when a live one changes the same files, the later stacked; a live worker takes only one on the same lines, a part of its own root that builds on what it built, or work a `rebalance` line folds into its change | the test below, `medium`; `high` for a high risk |
| building its own change; a few reads, 20 lines of a file for a manager; any step quicker done than briefed | the session itself | its own |
| code search, reading named files beyond that, running tests or a long check, a mechanical check or suggestion | a subagent | `light`, `low`; a mechanical edit, `medium` |
| a track independent of the change at hand: an experiment, a web search, one source set of a report, one lens of a cleanup, each page's captures, read-only, when a change has more than 3 pages, a probe, an edit needing judgement | a subagent each | `mid`, `medium`; writing tests or scoring by a rubric, `low` |
| planning, an unsettled design, a second opinion or red team, a formal proof, an unknown cause, any step the test leaves unsure | a fresh subagent | `deep` or `open` by the test below, `high` |
| judging a change or report | a fresh subagent of its worker | what `use-landing.py strategy` prints |

- **Test for a worker's tier**: can you name every file it changes and the check that proves it, with nothing left to design, prove or diagnose? Where the body names none, first look in the repository, minutes at most. Yes takes `mid`, or `light` for a mechanical edit to a fixed spec; no or unsure `deep`, the owner's word on #1780; no known answer, an open meaning or a UX design with no layout words `open`. Record by `decide --tier "<tier>: <reason>"` the files and check, or what is left, never that the body names none.

## Every role

- **One-line reports**: a report, `REPORTED:` or `tell` is one line per task, `<task or tab label>: <state>; <done, with url or sha>; next <step>; waits on <whom>`, absolute paths, changes live or not, then a worker adds one per owner choice.
- **Do it now**: do a step that is yours this turn once its inputs exist, after [recall.md](recall.md) for new work and [estimation.md](estimation.md) for a time.
- **Long run**: before you wait for, stop or repeat a sweep or whole check, read how far it is by `run-criteria.py progress`; the same command started again goes on from what a stopped one kept.
- **Never idle**: while a judge, check or landing runs, start your next task in its own worktree; ask your manager once a block lasts 10 minutes.

## Manager

- **Team view**: decide as the lead of an agent team, by which session should act and how that moves the others.
- **News**: report as it happens, an owner's choice by `ask`, never at a report's end, `notify` when away only for steps the owner must take.
- **Brief**: a **Routing decision** holds at most 3 outcomes and a judge note of at most 120 words; steering keys shape only how the worker works.
- **Rebalance**: on a `rebalance` line, at once stack queued work that turned sequential or shares code, or fold it into a change not yet judged, closing those that handed it off, or split what two tasks both change; hand a task not begun to the free worker it names, unless its holder's knowledge is needed; run unrelated parts at once; keep a wait only for a needed result, and move up the task others wait on; forecast each queue from measured throughput, and when one bounds the finish, move tasks to a fresh worker. At the cap it names, ask the owner to pass it.
- **Slots**: a scarce resource's slot batches compatible changes, lasts at most 15 minutes, and follows a simulator proof where one exists.
- **Short reads**: ask a subagent for `path:line` hits or a 10-line quote, and read a transcript by `use-session.py history`, never whole.

## Worker

- **Small work**: work under 10 changed lines is one change under your root, with no task of its own.
- **Cheap first**: iterate on the cheapest check that can still fail, and run every script check before any model-scored one.
- **Rounds**: one judge round is the default. After two `fix`, mend only what made them so and brief ` Last round.`: only a wrong merge, false success, loss, failed scenario or check not run is a `fix` there, and any other gap goes by **Filing bar**. After two such, ask your manager for the smallest part to land alone. When a `fix` repeats a cause, remove that cause before the next round.
- **Filing bar**: `file` a follow-up only for a gap that can merge wrong code or lose data; a smaller one goes by `comment --reported` on the open task that will touch the same file, else in your report.
- **Live probes**: one live criterion per task needs no leave; a live run costs $5-15, so try it on hand-written transcripts first.
- **Measure once**: cite a number kept on the task with its sha instead of measuring again; a time is a gain only against a base run in the same conditions, under 2x only after 3 runs each.
- **Return doubts**: report each doubt, departure from the task, and surviving mutant no input can tell apart.

## Judge

- **No rerun**: run no repository whole check and no fixture runner the worker ran at the head; cite each number the task keeps with its sha, measuring again only one you doubt.
- **Settle at once**: find every gap now.
