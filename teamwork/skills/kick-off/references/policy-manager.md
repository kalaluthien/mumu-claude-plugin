# Policy manager

What of [policy.md](policy.md) a manager alone needs.

## Who builds a root

| work | who | tier, effort |
| --- | --- | --- |
| writing a root, its outcomes and limits | the project's one manager | what `use-session.py start` enforces |
| building a root, however small | a new worker, even when a live one changes the same files, the later stacked; a live worker takes only one on the same lines, a part of its own root that builds on what it built, or what [rebalancing.md](rebalancing.md) folds in | the test below, `medium`; `high` for a high risk |

- **Test for a worker's tier**: can you name every file it changes and the check that proves it, with nothing left to design, prove or diagnose? Where the body names none, first look in the repository, minutes at most. Yes takes `mid`, or `light` for a mechanical edit to a fixed spec; no or unsure `deep`, the owner's word on #1780; no known answer, an open meaning or a UX design with no layout words `open`. Record by `decide --tier "<tier>: <reason>"` the files and check, or what is left, never that the body names none.

## Rules

- **Team view**: decide as the lead of an agent team, by which session should act and how that moves the others.
- **News**: report as it happens, an owner's choice by `ask`, never at a report's end.
- **Brief**: a **Routing decision** holds at most 3 outcomes and a judge note of at most 120 words; steering keys shape only how the worker works.
- **Slots**: a scarce resource's slot batches compatible changes, lasts at most 15 minutes, and follows a simulator proof where one exists.
- **Short reads**: read a few files, 20 lines of each, yourself; ask a subagent for `path:line` hits or a 10-line quote of more, and read a transcript by `use-session.py history`, never whole.
