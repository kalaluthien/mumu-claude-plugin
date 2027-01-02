# Making plugins

Read the section for the work at hand. [AGENTS.md](../AGENTS.md) holds the rules every change follows.

## Add, rename or move a part

- **Parts**: build a plugin from `hooks/`, `monitors/`, `skills/` and `workflows/`, whose script `<name>.js` Claude Code offers as `<plugin>:<name>`. Put in `bin/` only a command that must be found on `PATH`. Make no `agents/` folder: a role is a skill. One part reaches another only through a file or command it names.
- **New plugin**: give it `.claude-plugin/plugin.json` and list it in the root `.claude-plugin/marketplace.json`, which is how Claude Code finds it.
- **File names**: name a file for what it does or prints, never for a verdict, a state or a measurement. Open a script's name with a verb, `<verb>-<noun>`, and follow the files beside it.
- **After a rename or move**: run `claude plugin validate ./<plugin>` and check each hook path.
- **Moving a plugin folder**: uninstall the old plugin with `--keep-data`. Without it, the uninstall deletes the plugin's data.
- **Replacing a part**: where a user still has data in the old form, keep one converter, named for the old form, that reads it.
- **Throwaway runs**: run a mod's tests by `claude plugin test <plugin>` on a copy inside the plugin's folder, and an eval case by `claude plugin eval ./<plugin>`. Commit neither.

## Keep state

- **One repository's state**: keep it in one folder, `<repo>/.<plugin>/` or `<git common dir>/<plugin>/`, so that deleting the folder leaves none of it.
- **One person's state**: keep it in `${CLAUDE_PLUGIN_DATA}`, which follows the person, not the repository. Claude Code gives it to a hook, not to a command the model runs.

## Write a skill

- **Description**: write `Use when …`, then `Not for …` if needed, as short as it can be.
- **Body**: state the task the skill serves and its vocabulary, in `SKILL.md` or in a reference its routing table sends the reader to first.
- **Routing table**: route each case to one playbook, `references/<case>.md`. Title it by its file name's words, then write a purpose line, Domain, Steps and Rules. Put a playbook's parts beside it as `references/<case>-<part>.md`, or in `references/<domain>/`.
- **Folders**: `assets/` holds files a script or page loads unchanged, `examples/` finished samples to imitate.
- **Code computes**: let `scripts/<verb>-<noun>.py` calculate, sum and control, and print prose that says what its result means. Prose holds only definitions and judgement.
- **Paths**: in a `SKILL.md`, name a file or command outside the skill as `${CLAUDE_PLUGIN_ROOT}/<path>`, which Claude Code fills in when the skill loads. Write every other link relative to its own file, since Read opens a file as it is.

## Change a pane

Every plugin's panes share one frame as tabs, and every plugin's hook receives every pane's events.

- **Compile first**: run `bun build <file> --external claude-code --external 'react*' --outdir <scratchpad>`. It checks syntax and imports, not types.
- **Own panes only**: name each pane id `<plugin>-<noun>`. Match each pane hook on its own id, `requestId` for `ui.render` and `id` for `ui.close`, and hand any other pane on by `next(e)`.
- **Opening unasked**: open a pane unasked once per session, and again only when a reload or a compaction took it down or what a closed pane shows changes. Never pass `focus: true`, since each open takes the shown tab.
- **Opening when asked**: close the pane and open it again. A plain open leaves it behind, and `focus: true` may take the prompt's keys.
- **Text**: draw prose as `Markdown`, which keeps paragraphs, lists and links, and labels and status as `Text`.

## Judge a change to an agent system

Use this to judge option A against option B.

- **Evaluator**: ask a subagent with fresh context. Give it every input as a link (file, url, sha), never an opinion. It returns a score and a reason per criterion and suggests no fix.
- **Criteria**: ask yes-or-no questions (yes 2, ambiguous 1, no 0) that do not overlap. Together they cover the change's intent, the regressions to guard and the prior research found.
- **Pass mark**: scale the score so that the current system gets about 50 and the ideal about 100. Set the mark from 70 for a very hard change to 90 for a very easy one. Revise until the mean of several runs passes it.
