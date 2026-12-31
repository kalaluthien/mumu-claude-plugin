# Agents

The working rules of this repository and of every plugin in it. Each rule carries a bold name, so others can cite it. A plugin's own rules live in its skills, never here. A rule a check enforces names that check, whose docstring holds the mechanics; change the check, not this file.

## Repository

- **Live checkout**: sessions load the plugins from this checkout, so after `git pull --ff-only` a merged script or `references/` file works at once, a monitor's code at its restart, or at its next poll for a monitor that re-execs itself on a change, and a `SKILL.md` or `hooks.json` at `/reload-plugins`, which the merging session prompts each running session to run, first when a hook's script moved, since that hook stays off until then.
- **No CLAUDE.md**: rules sit only in `AGENTS.md`, since a second file splits them.
- **Landing**: a change lands by a merge in local git that cites its task, once a fresh subagent that did not write it reviews the diff from the merge base, or from the head of the unlanded change it stands on, or, of a feature taken over from an approved change, what `use-landing.py strategy` names, and approves its head sha, which a rebase that leaves that diff the same keeps unless a `fix` followed it or the base was moved back or rewritten, as does a fix of the gaps that approval listed for which `use-landing.py verdict --since <that sha>` prints `merge`; its author merges and pushes `main`, releasing as **Releases** says, with no GitHub pull request. The ruleset on `main` refuses a force-push or deletion and holds no `pull_request` rule, since the one merging account cannot approve its own change; `.github/CODEOWNERS` only requests the owner's review.
- **Releases**: every merge that changes a plugin sets its `version` in `plugin.json` and pushes the tag `<plugin>-v<version>` with `main`, since a user's cached copy updates only when `version` changes; a change leaves `version` alone unless its author picks a higher free one. `.github/plan-release.py` sets the next patch version at the merge, refuses a merge that breaks this and prints the tags; `.github/list-unreleased.py` lists a plugin no tag covers; `.github/workflows/publish-release.yml` releases at each push of `main` every tag that has no release; `.github/list-unpublished.py` lists a tag with no release.
- **Plugin manifests**: each plugin carries `.claude-plugin/plugin.json` and is listed in the root `.claude-plugin/marketplace.json`, which is how Claude Code finds it.
- **Moving a plugin folder**: uninstall the old plugin with `--keep-data`, since an uninstall without it deletes the plugin's data, and check each hook path after the move.
- **Nothing unreached**: reach every file, function and import of a plugin from an entry point (the manifest, `hooks/hooks.json`, `monitors/monitors.json`, a `SKILL.md`, a file at the plugin's root) or remove it; `.github/list-unreached.py` defines reach and lists what fails it.
- **Repository checks**: a check that serves every plugin sits in `.github/` and names no plugin; `.github/check-repository.py` runs them all with every fixture runner and is the whole check, its docstring naming what each enforces and how a passed runner is replayed. A landing waits for it only when the base, since the first judge read it, changed a file the change also changes, as `.github/check-merge.py` tells; every other lands first and one check behind covers it.

## Plugin layout

- **One form**: the three plugins share one layout and one script form, which `.github/check-repository.py` enforces through `list-misnamed.py`, `list-misplaced-references.py`, `list-cross-plugin-names.py`, `list-lone-parts.py`, `list-unreached.py` and its script-header check.
- **Main parts**: build a plugin from `hooks/`, `monitors/`, `skills/` and `workflows/` (a workflow script `<name>.js`, offered as `<plugin>:<name>`); a part reaches another only through a file or command it names.
- **Plugins stand alone**: a plugin names no other plugin's files, commands or skills and works with every other plugin removed; shared code is copied or dropped.
- **No agents**: a plugin has no `agents/` folder; a role is a skill.
- **Scripts beside their user**: a script sits in the folder of the hook, monitor, skill or reference domain that runs it, one per use, never in a root `scripts/` folder; code two parts share is a module in `lib/`, and a script imports no other script.
- **bin for PATH only**: `bin/` holds only a command that must be found on `PATH`.
- **Plugin commands**: run a throwaway plugin test by `claude plugin test <plugin>` on a copy inside the plugin's folder, an eval case by `claude plugin eval ./<plugin>`, and after a rename or move `claude plugin validate ./<plugin>`.
- **No tests or evals**: no `tests/` or `evals/` folder; check a change by running it and by Evaluation below. A part may keep in `fixtures/` what a runner replays; a fixture no runner replays goes.
- **One version**: a merge that replaces a part takes out every file, name and mention, anywhere in the repository, that only the old part explains; one converter, named for the old form, reads the data a user still has in it.
- **Rules kept**: state a rule of a plugin once, where whoever changes the thing reads it, with the check that holds it or the reason only an eye can; where rule and code differ, one change mends both.
- **Names**: a file name says what the file does or prints, never a verdict, state or measurement, a script's opening with a verb, `<verb>-<noun>`; a new file follows its siblings'. `.github/list-misnamed.py` holds the forms and exceptions.
- **Environment names**: an environment variable a plugin reads is `<PLUGIN>_<WORDS>`, since every plugin's scripts share one environment.
- **State homes**: a plugin keeps one repository's state in one folder, `<repo>/.<plugin>/` or `<git common dir>/<plugin>/`, whose deletion leaves none of it, and one person's in `${CLAUDE_PLUGIN_DATA}`, one follows the repository, the other the person. Teamwork's machine-wide line of turns sits in `<Claude config>/teamwork/turns/`, since a worker's command gets no `${CLAUDE_PLUGIN_DATA}`.
- **Hook command**: a `hooks.json` or `monitors.json` command is `"\"${CLAUDE_PLUGIN_ROOT}\"/hooks/<script>"`, the root alone quoted, `monitors/` for a monitor.
- **Script form**: a Python script copies the form of `.github/script-template.py`, whose comments say each part's rule, and imports only the standard library or its plugin's `lib/`; `.github/check-repository.py` checks the answer to an unknown flag.
- **Word names**: a Python name is the whole word it stands for, snake_case, UPPER_CASE for a constant, CapWords for a class, never a lone capital; `n`, `k`, `e`, `i` for a count, key, error, index stay.
- **Paths**: a `SKILL.md` names a command or file outside its skill as `${CLAUDE_PLUGIN_ROOT}/<path>`, substituted when the skill loads; every other link is relative to its file, since Read opens a file verbatim.

## Mods

Every plugin's panes share one frame as tabs, and every plugin's hook receives every pane's events.

- **Compile first**: compile a changed pane by `bun build <file> --external claude-code --external 'react*' --outdir <scratchpad>`, which checks syntax and imports, not types.
- **Prefixed names**: name each pane id `<plugin>-<noun>`.
- **Own panes only**: match each pane hook on its own id (`requestId` for `ui.render`, `id` for `ui.close`), or hand any other pane on by `next(e)`.
- **Raise when asked**: open a pane unasked only once per session, or again when a reload or a compaction took it down or what a closed pane shows changes, never with `focus: true`, since each open takes the shown tab; on the person's ask close and open it again, since a plain open leaves it behind and `focus: true` may take the prompt's keys.
- **Prose as Markdown**: draw a pane's prose as `Markdown` and its labels and status as `Text`, since `Markdown` keeps paragraphs, lists and links.

## Skills

- **Description**: `Use when …`, then optionally `Not for …`, as short as it can be.
- **Body**: the task the skill serves and its vocabulary (domain concepts and protocols), in the body or in a reference its routing table sends the reader to first.
- **Routing table**: `SKILL.md` routes each case to a playbook `references/<case>.md`, titled by its file name's words, a purpose line, then Domain, Steps, Rules, one file per case.
- **Skill folders**: `assets/` holds files a script or page loads unchanged, `examples/` finished samples to imitate.
- **Reference layout**: a skill's folder holds `SKILL.md`, `references/`, `assets/`, `examples/`, `scripts/` and `fixtures/` only, a playbook's parts beside it as `references/<case>-<part>.md` or in `references/<domain>/`; `.github/list-misplaced-references.py` holds the layout and lists a breach.
- **Code computes**: calculation, aggregation and control go to `scripts/<verb>-<noun>.py`, which prints prose saying what its result means; prose carries only definitions and judgement.
- **Comments say why**: a comment says only why the code is so, kept current.

## Evaluation

Try what a person sees by **Tried as used**, and judge a change to an agent system, such as option A against option B, by the rest:

- **Tried as used**: before you hand over what a person sees, use it running, as they will, every control at each screen size they use, a phone's too; no check, picture or judge stands in for it.
- **Fresh evaluator**: the evaluator is a fresh-context subagent, given every input as links (files, urls, shas), never an opinion.
- **Scores, not fixes**: it returns a score and a reason per criterion, and suggests no fix.
- **Binary criteria**: split the judgement into yes-or-no questions (yes 2, ambiguous 1, no 0), mutually exclusive and together exhaustive within the change's intent, the regressions to guard and the prior research found.
- **Pass mark**: scale so the current system scores about 50 and the ideal about 100; set the pass mark from 70 for a very hard change to 90 for a very easy one, and revise until the mean of several runs passes it.
