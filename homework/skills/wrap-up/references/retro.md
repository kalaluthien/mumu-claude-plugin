# Retro

Keep what this session learned where the next agent will meet it. A lesson handed over by the owner skips to step 4.

## Steps

1. **Candidates**: list candidates since the last wrap-up: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/list-candidates.py`.
2. **Lenses**: over them and the session ask what was intended, what happened, why, and what to sustain or improve. Then look through these lenses, the first seven from the retrospective skill in [Matt Pocock's skills](https://github.com/mattpocock/skills), each with the evidence that calls for it:
   - **Navigation**: finding a file or fact took long: a pointer where the search began.
   - **Checks**: a mistake a check could have caught: first read the repository's own check commands and CI, since one that exists but is unwired is the finding.
   - **Mechanical or judgement**: a fixed pattern (a banned call, a path rule) becomes a check, never a written rule; only a judgement call is written.
   - **Steering size**: an instruction file grown large: move detail out, behind a pointer.
   - **No-ops**: an instruction that changed no behaviour: cut it.
   - **Tool economy**: an expensive call that a cheaper command would answer.
   - **Information access**: a fact the agent could not reach: give it read access.
   - **Steering**: an `owner` or `override` candidate, where the owner corrected or redirected: the instruction or default that would have made it unneeded.
   - **Interface**: each `guard` candidate is handled, as `SKILL.md`'s **Dig** says: drop it, reason `guard worked`, unless that rule makes it a finding. Each `refusal`, `failure` or `hook` candidate, and any other tool, script or hook whose usage line or message misled or cost a step: name each one and its owner, then route the fix by who owns the tool, a patch to it when its repository is the owner's, as the Foreign repositories rule tells, else a memory lesson with the workaround, plus a wrapper or hook in the owner's repository when one fits; or drop it with a reason.

   Then dig each finding by `SKILL.md`'s **Dig**, reporting each guess in step 8.
3. **Drafts**: draft each answer worth keeping, one per verified root cause, paraphrasing owner text, never quoting it, since memory may be pushed:
   - improve: "when <situation>, do <action>, because <the broken assumption, the last why>", then `checked: <the line or read that verified it>` and, for a fix outside memory, its `Reproduce:`;
   - sustain, an owner-accepted choice or a detour that worked: "when <situation>, keep <action>, because <what it saved>";
   - a procedure worked out: its steps as run.

   Keep the most severe, the costliest to repeat first, telling the owner how many were dropped:

   | drafts | 1–3 | 4 | 5–6 | 7–8 | 9–11 | 12–14 | 15+ |
   | --- | --- | --- | --- | --- | --- | --- | --- |
   | kept | all | 3 | 4 | 5 | 6 | 7 | 8 |

4. **Destination**: route each lesson to the first row it fits:

   | the lesson | destination |
   | --- | --- |
   | something a check could decide | a hook, script, lint rule or CI step, placed as its repository's `AGENTS.md` says, as a patch |
   | a procedure that worked again, or how a subagent should work | a memory file placed by the rows below, its frontmatter marked `skill: <plugin>:<skill>` for the skill that owns the work, or `skill: new <name>`; a dream asks the owner whether to write it into the skill |
   | must be known before its situation shows, by `SKILL.md`'s **Placement test**, and holds only in one project | that project's `AGENTS.md`, as a patch |
   | wrong or harmful outside this repository, such as its paths or one-off setup | `<home>/<repo>/`, one memory file each |
   | any other lesson, a fact, a trap, a preference or a procedure | `<home>/`, one memory file each, a must-know-first one with the index line that test asks for; move this repository's copy there by `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/move-memory.py <file> <home>`, and delete another repository's copy as a patch. |

   **Patch**: a destination marked patch is never written in place, since the repository takes changes by branch only. Land it yourself: a worktree of `<root>`, the change committed on a branch there, then landed as that repository's `AGENTS.md` or its memory entry says (`~/.claude` takes a pull request: push, open it, merge it once with `gh pr merge --squash --delete-branch`), since a command handed to the owner stalls a step your tools can do. Only a tool's refusal ends in a handed command, its reason named, and the unrun step kept as a unified diff at `<data>/patches/<today>-<topic>.patch`, its paths relative to `<root>`, checked by `git -C <root> apply --check`.

5. **Operation**: read every memory folder afresh, `<home>` with its folders and `<config>/projects/*/memory/`. Take the first operation that fits:
   - **Confirm**: an entry says it already: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/count-confirmations.py <file>`.
   - **Extend**: an entry on the same subject or mechanism: add to it.
   - **Add**: a new memory file whose frontmatter has `name`, `description`, `metadata.type`, `metadata.confirmed: 1` and `metadata.last-confirmed: <today>`, justified in one line: the nearest entry and why it could not be extended, or that none exists.

   An extend or add to another repository's folder or pool is a patch, as step 4 says; skip a confirm there.

   An extend or add cites evidence: a candidate's time, a url or a `path:line`.
6. **Edit**: edit only the lines that change, `MEMORY.md` over a fresh read, since other sessions write it. Delete or correct any entry this session showed wrong. Then run `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/list-drift.py <config> <folder>` on each folder you wrote and fix each `bad header` line for your file before the report, since only a dream would find a headerless file otherwise. Then record the home in its history, even when you edited nothing: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/snapshot-memory.py <config> 'retro <today>: <topic>'`, a topic without a quote mark, which prints `snapshot unchanged` when you wrote nothing, since a lesson a later session overwrites must stay readable; on `snapshot refused`, tell the owner its reason in your report.
7. **Repeat**: a repeat an entry should have prevented: confirm it, and hand its project's manager, by `SendMessage`, a task to make it a check or a skill step, naming which, the lesson, the repeat's evidence and its `Reproduce:`, never a GitHub issue. With no live manager, start one as `SKILL.md`'s **Hand over** says. The hand-over asks first: show the owner the task's title and send it only on their yes.

8. **Report**: tell the owner each lesson filed: its operation, text, file and `checked:` source, then each guess in one line, and an add's one line; for a patch, its merged pull request or commit, or, only after a refusal, the refusal and the line `! git -C <root> apply <patch file>`; with no lesson and no guess, say nothing.
