# Instructions

Build and judge a change to a skill, rule or document.

## Steps

1. Build: `git grep` every file that states the rule, and edit it where it lives; add a line only where an agent without it goes wrong with a real loss and no tool's message can say it, and take as much text off that page, by whole rules, since words cut from a sentence change what its reader does. A rule is an action an observer can tell was done, with one clause of reason and no word of attitude or style.
2. Build, a rule reversed, narrowed or dropped: find its first commit by `git log -S'<phrase>' -- <folder>` and read the owner's words on the task it cites, since only they undo their order; then run a prompt that tempts the failure the rule prevents, with and without it. Score a rule reworded to mend a miss in a sample against the old words on tasks not used to write it, the bar set first. Name each line that goes, with its reason.
3. Build: read [code-sessions.md](code-sessions.md) before a run of `claude -p`; run each criterion over the rule lines, never the diff, a banned word bounded by `\b`; finish every `decide` and criteria edit before `judge`.
4. Judge: try each outcome as the role that reads the lines would, delegating none but the fresh readers a rubric needs; diff a reworded rule clause by clause against the text it replaced, and `git grep` each clause a pointer replaced in the file it names. A document hunk needs no sweep or mutant.

## Rules

- **Fail first**: replay a failure on the model and at the context length it happened at, the unchanged text first, with no higher rule in the prompt that decides the case, and write no test until that side fails. A situation that names the trap gives the answer away: ask for the whole list of steps instead.
- **Measured text**: load it by `--append-system-prompt-file`; test routing text in one run over some 30 situations in other words.
- **Judge tier**: `mid`, `medium`.
