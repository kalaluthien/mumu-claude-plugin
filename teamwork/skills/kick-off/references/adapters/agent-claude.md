# Agent Claude

A subagent is an `Agent` call of a Claude Code session.

| operation | how |
| --- | --- |
| `delegate` | an `Agent` call naming its `model` by tier: `open` `fable`, `deep` `opus`, `mid` `sonnet`, `light` `haiku`; a code search may use `Explore` |
| `compact` | prompt yourself `/compact Keep only: <what>.` |

- **Publishing tool**: `Artifact`.
- **Refused step**: auto mode refuses by outcome, and no `DECIDED:` lifts it, such as `rm` outside a worktree or a `close` of a live session; hand the owner `! <command>`, or for a rule or guard file `! git -C <worktree> apply <patch-path>`, checked first by `git apply --check`. A refused or interrupted call may still have run: read its effect back before redoing it.

## Tier by work

A worker takes the cheapest tier whose root fits, at effort `medium`, `high` for a high risk, and moves up one tier when the work proves harder, as the manager's **Swap up** says; a subagent takes the tier and effort of its work.

| tier | model | a worker's root | a subagent's work, effort |
| --- | --- | --- | --- |
| `light` | `haiku` | a mechanical edit to a fixed spec | running tests or a long check, code search, reading named files, `low`; a mechanical edit, `medium` |
| `mid` | `sonnet` | builds to a known approach, with no design or order left to judge | an experiment, a web search, an edit needing judgement, reading captures, a probe, `medium`; writing tests or scoring by a rubric, `low` |
| `deep` | `opus` | needs a design only reading the code settles, or an order of tasks that is a judgement | planning, an unsettled design, debugging an unknown cause, `high` |
| `open` | `fable` | has no known answer, an open meaning, or a UX design with no layout words | the same as a worker's root |
