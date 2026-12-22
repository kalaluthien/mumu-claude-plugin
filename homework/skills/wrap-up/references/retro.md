# Retro

Use when the signal says `retro due`, the owner asks for a retro or what a project's work cost, or no other source's condition holds.

Find what this session learned.

## Steps

1. **Candidates**: list candidates since the last wrap-up: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/list-candidates.py`.
2. **Lenses**: over them and the session ask what was intended, what happened, why, and what to sustain or improve. Then look through these lenses, the first seven from the retrospective skill in [Matt Pocock's skills](https://github.com/mattpocock/skills), each with the evidence that calls for it:
   - **Navigation**: finding a file or fact took long: a pointer where the search began.
   - **Checks**: a mistake a check could have caught: first read the repository's own check commands and CI, since one that exists but is unwired is the finding.
   - **Mechanical or judgement**: a fixed pattern (a banned call, a path rule) becomes a check, never a written rule; only a judgement call is written.
   - **Steering size**: an instruction file grown large: move detail out, behind a pointer.
   - **No-ops**: an instruction that changed no behaviour: cut it.
   - **Tool economy**: an expensive call that a cheaper command would answer.
   - **Code**: a comment or name in code this session read or changed that goes or misleads, as [code.md](tactics/code.md#domain) says: one finding per file.
   - **Information access**: a fact the agent could not reach: give it read access.
   - **Steering**: an `owner` or `override` candidate, where the owner corrected or redirected: the instruction or default that would have made it unneeded.
   - **Interface**: a `guard` candidate is handled, so drop it unless the same refusal came again or the code refused a right step. Each `refusal`, `failure` or `hook` candidate, and any other tool, script or hook whose usage line or message misled or cost a step, is a finding about that tool, or is dropped with a reason.

3. **Drafts**: draft each answer worth keeping, one per cause:
   - improve: "when <situation>, do <action>, because <the broken assumption>";
   - sustain, an owner-accepted choice or a detour that worked: "when <situation>, keep <action>, because <what it saved>";
   - a procedure worked out: its steps as run.

   Keep the most severe, the costliest to repeat first, and report how many were dropped:

   | drafts | 1–3 | 4 | 5–6 | 7–8 | 9–11 | 12–14 | 15+ |
   | --- | --- | --- | --- | --- | --- | --- | --- |
   | kept | all | 3 | 4 | 5 | 6 | 7 | 8 |

Each kept draft is a finding: carry it through the loop of [SKILL.md](../SKILL.md#loop) from **Dig** on.

## When the owner asks what work cost

1. `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/map-session.py cost <project folder> [<YYYY-MM-DD>]` prints the total, the costliest sessions and what the total leaves out.
2. For each of those sessions, `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/map-session.py <transcript>` prints its work in stretches, then its subagents, each with its share of the spend; map a costly subagent by its transcript the same way. Find what drove the costly ones, such as a check run again, a failure met again or a long wait, opening a line by `sed -n '<n>p' <transcript> | cut -c1-6000` for its `@<n>`.
3. Tell the owner the total, what it leaves out, and for each session what drove its cost and what would have avoided it. Each cause a change could remove is a finding too, its mechanism and count its evidence.
