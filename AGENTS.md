# Agents

Every change to this repository follows these rules. They live only here, never in a `CLAUDE.md`. A plugin keeps the rules for its users in its skills and the rules for its makers in `docs/<plugin>/`.

## Repository

- **Read first**: before you change a plugin, read `docs/<plugin>/` where it exists. Read [making-plugins.md](docs/making-plugins.md) before you add, rename, move or replace a part, change a skill or a pane, choose where a plugin keeps state, or judge one version of an agent system against another.
- **Live checkout**: every session runs the plugins from this checkout, so an edit here is live at once; work in a worktree. After a merge, bring this checkout up to `main`: scripts and `references/` files then work at once. Have each running session run `/reload-plugins` if a `SKILL.md`, a `hooks.json` or a pane changed, and restart a changed monitor that does not restart itself. Reload first of all when a hook's script moved, since that hook is off until then.
- **Checks**: commit, then run `.github/check-repository.py --skip-fixtures` before you ask for a review. Fix the cause of each line it prints, never the check.
- **Landing**: land a change by a merge in local git, never a GitHub pull request, as [landing-git.md](teamwork/skills/kick-off/references/adapters/landing-git.md) says. The change cites its task. A fresh subagent that did not write it reviews the diff and approves the exact commit; then the author merges by `use-landing.py merge`, which pushes `main`.
- **Releases**: leave `version` alone. That merge raises it and pushes the plugin's tag; without both, a user's cached copy never updates.

## Plugin layout

- **Plugins stand alone**: a plugin works with every other plugin removed and names nothing of theirs. Copy shared code or drop it.
- **Scripts**: put a script in the folder of the hook, monitor or skill that runs it, and put code that two parts share in `lib/`. Start a Python script from `.github/script-template.py`, whose comments hold the rules for Python. In any language a comment says only why the code is so.
- **Trying a change**: run what you changed. Use what a person sees as they will: every control, at each screen size, a phone's too. Keep cases worth replaying in `fixtures/` with a runner that replays them; make no `tests/` or `evals/` folder.
- **One version**: when you replace a part, remove everything in the repository that only the old part needed.
- **Rules kept**: state a rule once, where whoever changes the thing reads it, and name the check that holds it, if one does. When a rule and the code differ, mend both in one change.
