# Agent Claude

A subagent is an `Agent` call of a Claude Code session.

| operation | how |
| --- | --- |
| `delegate` | an `Agent` call naming its `model` by tier: `open` `fable`, `deep` `opus`, `mid` `sonnet`, `light` `haiku`; a code search may use `Explore` |
| `compact` | prompt yourself `/compact Keep only: <what>.` |

- **Publishing tool**: `Artifact`.
- **Refused step**: auto mode refuses by outcome, and no `DECIDED:` lifts it, such as `rm` outside a worktree or a `close` of a live session; hand the owner `! <command>`, or for a rule or guard file `! git -C <worktree> apply <patch-path>`, checked first by `git apply --check`. A refused or interrupted call may still have run: read its effect back before redoing it.

## Who does what

This table alone says who writes a task, which session does a piece of work and when a subagent does, at what tier, model and effort.

| work | who | tier, effort |
| --- | --- | --- |
| writing a root, its outcomes and their limits | the project's one manager, started by the owner or another manager; its worker checks them before building | `deep` `opus`, `low` |
| writing a part's Goal and criteria | the worker that builds it, checked by itself with the lint and the base run before it builds, and by its manager's **Task review** while it builds | its own session's |
| writing a follow-up task | the worker that found the gap; its manager reviews it before routing it | its own session's |
| building a root | a new worker the manager starts, even when a live one changes the same files, the later ordered by `depend`; a live worker takes only a part of its own root that builds on what it built, or work a `rebalance` line has the manager fold into its change | by the test below, `medium`; `high` for a high risk |
| building its own change, whatever its size; a few reads, 20 lines of a file for a manager; any step quicker done than briefed | the session itself | its own |
| code search, reading named files beyond that, running tests or a long check, a mechanical check or suggestion | a subagent | `light` `haiku`, `low`; a mechanical edit, `medium` |
| a track independent of the change at hand: an experiment, a web search, one source set of a report, one lens of a cleanup, each page's captures, read-only, when a change has more than 3 pages, a probe, an edit needing judgement | a subagent each | `mid` `sonnet`, `medium`; writing tests or scoring by a rubric, `low` |
| planning, an unsettled design, a second opinion or red team, a formal proof, an unknown cause, any step the test leaves unsure | a fresh subagent | `deep` `opus`, `high`; with no known answer, an open meaning or a UX design with no layout words, `open` `fable` |
| judging a change or report | a fresh subagent of its worker | what `use-landing.py strategy` prints |

- **Test for a worker's tier**: before starting, can you name every file the work changes and the check that proves it, with nothing left to design, prove or diagnose? Yes takes `mid` `sonnet`, or `light` `haiku` for a mechanical edit to a fixed spec; no or unsure takes `deep` `opus`; no known answer, an open meaning or a UX design with no layout words takes `open` `fable`. Work that proves harder moves up one tier, as the manager's **Swap up** says.
- **Subagent's bounds**: brief it with the ask verbatim, its bounds and its inputs as links, and leave your own view out of a brief for a judgement. It writes no board record, asks nobody but its caller and starts no subagent, but for a judge's one probe and the fresh readers a rubric it scores needs.
