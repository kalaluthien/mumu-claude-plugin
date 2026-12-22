---
name: wrap-up
description: Use when a wrap-up signal arrives, to keep a lesson, or when the owner asks what a project's work cost.
user-invocable: false
---

# wrap-up

Turn what a stretch of work showed into a change a later agent meets, by one loop over the terms of [references/model.md](references/model.md), which `Read` first.

## Domain

- **Signal**: the Stop hook's sentence opening `Wrap-up signal:`, which names each source that is due and why.
- `<config>` is `${CLAUDE_CONFIG_DIR:-$HOME/.claude}`, and `<data>` what Bash prints for `"${HOMEWORK_DATA:-${CLAUDE_PLUGIN_DATA}}"`.

## Loop

Copy these steps into the todo list, a step not done staying as `skip: <reason>`.

1. **Notice**: follow each source the signal names, `references/<source>.md`, one that starts a long run last. With no signal, `grep -m1 "^Use when" ${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/references/*.md` prints each source's condition to match with the owner's words. A lesson the owner hands you is a finding already.
2. **Dig**: settle each finding's cause by asking why, each answer the cause of the one before and citing the transcript line or fresh read that shows it; an uncited answer is a guess no change rests on. Keep a cause only if removing it would have prevented every example, and stop at the first one a change could remove. Findings with one cause are one. A mistake code refused rightly once is handled and gets no change; the same refusal met again is a finding, its cost the repeats, and a refusal of a right step is one about the code that refused.
3. **Place**: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/list-places.py [<project folder>...]` prints each place in reach and how it takes a change. A finding that a place, a repository or the history of either already states, and that was not missed, gets no new text: confirm it where the place counts that, then drop it with that reason. Else choose:
   - what a check can decide, or a tool's own message can say, goes in code, since it acts where a sentence is only read;
   - a finding already stated yet missed moves to a stronger place: one met earlier, then code;
   - any other goes where its readers are those it holds for, no more and no fewer, and at the latest moment still before its situation; a file loaded at every start takes only what nothing earlier would point to.
4. **Change**: `grep -m1 "^Use when" ${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/references/tactics/*.md` prints each tactic with the place it is for. Name the place you chose first, then `Read` the one tactic for it and no other, and draft the change by it. A change whose failure a command can show carries `Reproduce:`, which prints `FAIL` now and `PASS` once changed.
5. **End** each finding by the first row that fits, waiting for no one:

   | when | end |
   | --- | --- |
   | the way is `never` | change nothing there and send nothing: put a way around it in a place you may change, else register it as a patch |
   | it widens a permission or weakens a guard | register it with its reason, never do it |
   | the way is `in place` | done: make the change now |
   | a live session, or whoever the project's files name, holds that place or its work, or your own role bars you from landing there | delegate it: send the finding, its evidence, the change and its `Reproduce:`; register it when nothing can carry the message |
   | you can finish and check it now | done: change it on a branch in a worktree of its own and land it as the project's rules say, leaving no branch, worktree or stash behind |
   | any other | register it |

   Register where the project's files say its open work is kept, never as a GitHub issue or comment; where they name no such place, as a patch `<data>/patches/<today>-<topic>.patch` that `git apply --check` accepts.
6. **Report** one line per finding: its end, the text, the place and its evidence, then each guess; with none, say nothing.
