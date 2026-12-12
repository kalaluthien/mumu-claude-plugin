---
name: wrap-up
description: Use when a wrap-up signal arrives, to keep a lesson, or when the owner asks for a project's cost, token or time breakdown.
user-invocable: false
---

# wrap-up

Close a stretch of work so the next session starts ahead: keep what this session learned (retro), tidy what earlier sessions kept, find what keeps going wrong and learn how the owner works (dream), and show what a project's work cost (cost).

## Domain

- **Signal**: the Stop hook's sentence opening `Wrap-up signal:`, carrying lesson points `<p>` of threshold `<t>`, this session's first retro `<f>`: `due`, `asked` or `at <n> of <limit> tool calls`, memory files changed `<m>` of limit `<l>`, and `cost report due` when this repository's spend since its last cost report passed its limit and hours. With none in sight, print this session's: `"${CLAUDE_PLUGIN_ROOT}/hooks/signal-wrap-up.py" ${CLAUDE_SESSION_ID}`.
- **Memory**: what loads into an agent before it acts: instruction files, auto-memory, whose `MEMORY.md` index loads at start and each file only when read, and project skills, whose descriptions load at start.
- **Instruction file**: a file that loads whole in every session: `CLAUDE.md`, `AGENTS.md` and each `rules/*.md` with no `paths:`, at `<config>` and in a project; the owner's "rules" means these, and "memory" the auto-memory.
- **Memory file**: one situation, its lessons under it, since one lesson per file would push the index past its load limit. Its frontmatter is `name` (the file name without `.md`), `description` (the same words as its index line), and under `metadata:` `type` (`user`, `feedback`, `project` or `reference`), `confirmed` and `last-confirmed`, which Claude Code reads and `list-drift.py` checks; its body ends with a `When it applies:` line, the situation that should recall it, and a `When it is wrong:` line, the condition that would make it false. Its index line is `- [<title>](<file>.md) — <when it applies>`, since only the index is read before the situation arises; a `MEMORY.md` holds a title and index lines only.
- **Placement test**: a lesson loads in every session, in an instruction file, when an agent meets its situation with no sign that would send it to the memory index first; else it is a memory file. A must-know-first lesson goes in `<config>/rules/machine.md` when it holds only on this machine, in the project's `AGENTS.md` when only in one project, else in `<config>/rules/<topic>.md`, which stays private, never in the published `<config>/CLAUDE.md`.
- **Dig**: find a case's root cause by asking why, each answer the cause of the one before, citing the transcript line or a fresh read of the file, `git log` or usage line it names, never a digest; an uncited answer is a guess no fix rests on. Keep a cause only if removing it would have prevented every example, so a lesson memory held when the case recurred is no root. Stop at the first kept cause an instruction, check, script or tool could change; two causes branch. A mistake code refused rightly, by a hook, guard, script check or classifier, is handled and gets no fix or lesson; a refusal of a right step, or one the owner objected to, is a finding of the code that refused. Cases ending at one cause share one fix. A fix outside memory carries `Reproduce:`, a command replaying the case where the fix lands that prints `FAIL` now and `PASS` once fixed, kept as the change's check; a memory fix names its repeat's key, whose `seen since` shows it failed.
- **Memory home**: `<home>` is the folder `autoMemoryDirectory` names in `<config>/settings.json`, whose `MEMORY.md` loads in every session and holds the lessons true for every project; a lesson goes there by default, and only one wrong or harmful outside a repository sits in `<home>/<repo>/`, which the SessionStart hook names at start. With no `autoMemoryDirectory` the memory scripts exit 1 and name the setting, since a lesson has no shared home to go to.
- `<data>` is what Bash prints for `"${HOMEWORK_DATA:-${CLAUDE_PLUGIN_DATA}}"`, since `start-dreamer.py` sets `HOMEWORK_DATA` to the folder of the session that started a Dreamer, whose `--plugin-dir` gives it another `${CLAUDE_PLUGIN_DATA}`; and `<config>` is the folder the owner names, else `${CLAUDE_CONFIG_DIR:-$HOME/.claude}`.

## Route

Take every row whose condition holds, in order, and copy its playbook's steps verbatim into the todo list, a step not done staying as `skip: <reason>`.

| when | playbook |
| --- | --- |
| `<p>` reaches `<t>`, this session's first retro `<f>` is `due`, or the owner asks to keep a lesson | [references/retro.md](references/retro.md) |
| `<m>` reaches `<l>`, and `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/list-sessions.py due "${HOMEWORK_DATA:-${CLAUDE_PLUGIN_DATA}}/dejavu"` or `... due "${HOMEWORK_DATA:-${CLAUDE_PLUGIN_DATA}}/habit"` prints `due`; neither alone starts a dream | [references/dream.md](references/dream.md) |
| the owner asks in their own words for a project's cost, token, usage or time breakdown, or the signal says `cost report due` | [references/cost.md](references/cost.md) |
| typed with no signal and no row fits | [references/retro.md](references/retro.md) |

## Rules

- **No waiting**: ask the owner only whether to hand a repeat, a preference or a fix that widens a permission or a guard over and what to do with each skill lesson, since these ask first; do each other step yourself, a slash command only a person types too: with `HERDR_PANE_ID` set, send it by `herdr agent prompt $HERDR_PANE_ID "/<command> <args>"` to the session's own pane, and if it does not run, type it by `pane send-text` then `send-keys enter`; outside herdr, ask the owner. Leave the owner only what no tool can do, and report.
- **Retro: this project only**: retro writes only `<home>` and this repository's folder. A change to `<config>/CLAUDE.md`, another repository's memory, a hook, a script or a skill is landed by you as its repository takes changes, handing the owner a `!` command only after a tool refuses a step, as [references/retro.md](references/retro.md) step 4 says.
- **Dream: every project**: dream reads every project, the roots `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/list-projects.py <config>` prints, and writes every memory folder in place, since one session's tidy should reach all the owner's work.
- **Hand over**: dream writes a memory fix itself. Any other fix, to a skill, hook, script, instruction file or document, goes to whoever is in charge of that project: a live session `ListAgents` shows in that project's root, by `SendMessage` with the fix and its reason. With no one in charge, start that project's manager session the way the project's own rules or team skill start one, and hand it the fix; only where the project has no such way, make the fix in that repository and land it the way its `AGENTS.md` takes changes, leaving no branch, worktree or stash of yours behind. Open no GitHub issue and write no GitHub comment for this work: a project's tasks, findings and hand-overs sit on its git-refs board, which its manager session writes, so the `SendMessage` is the hand-over.
- **Foreign repositories**: before writing, handing over or landing a fix outside memory, run `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/check-repository-owner.py "$(gh api user -q .login)" <root>`. On `foreign`, such as an installed plugin's copy or another person's clone, write nothing there, hand nothing over and land nothing: find a way around it in what the owner manages, such as a memory file, a rule in `<config>/rules/`, a setting, or a wrapper or hook in the owner's own repository; else write the change as a patch in `<data>/patches/` and show its path, applying nothing. Retro follows this rule too.
- **Repository first**: file nothing the repository or its history already states, and change a repository's file only the way it takes changes, as its `AGENTS.md` says.
- **Outcome**: when the hook asked, end with `"${CLAUDE_PLUGIN_ROOT}/hooks/signal-wrap-up.py" outcome "<home>" ${CLAUDE_SESSION_ID} filed` if anything was filed, fixed or recorded, else the same with `empty`, so the hook asks less often after empty wrap-ups.
