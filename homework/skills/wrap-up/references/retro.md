# Retro

Use when the signal says `retro due`, the owner asks for a retro or what a project's work cost, or no other source's condition holds.

Find what this session learned, and what it spent for nothing.

## Steps

1. **Cost**, only when the owner asks what a project's work cost: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/map-session.py cost <project folder> [<YYYY-MM-DD>]` prints the total, the costliest sessions and what the total leaves out. Take steps 3 and 4 over each of those sessions, mapped by `map-session.py spend <transcript>`, which ends with its subagents; map a costly one by its transcript the same way. Then tell the owner the total, what it leaves out, and for each session what drove its cost and what would have avoided it.
2. **Map**: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/map-session.py [<transcript|session>] [<page>]` prints the work since the last retro as stretches, each with its share of the spend, its failures and output that says fail, the entries themselves in full. Read every page. What a `@<n>` still cuts, `sed -n '<n>p' <transcript> | cut -c1-6000` prints.
3. **Ask**, going down the map from its first line to its last: at each correction, each verdict or review that asks for a fix, each failure, each line that says fail and each costly stretch, what was expected, what happened, and what earliest sign or choice would have changed it. Open the lines around it wherever you cannot answer. One report often holds several, so take each of its points. Ask it too of what went better than expected, which is worth keeping, and of code whose comment or name misled. Pass over a line only when it is no trouble at all, such as a failure the work meant to see.
4. **Draft** each answer that a later agent could use, one per cause: "when <situation>, <action>, because <cause>", with its evidence and, where work was wasted, the mechanism and its count or share. Drop a draft, with its reason, when nothing outside your own opinion shows it (a failed check, a verdict, a correction, a count) or no line shows its cause; a small one is no reason to drop. Paraphrase a person's words, never quote them.

Each kept draft is a finding: carry it through the loop of [SKILL.md](../SKILL.md#loop) from **Dig** on. Ending with none is normal.
