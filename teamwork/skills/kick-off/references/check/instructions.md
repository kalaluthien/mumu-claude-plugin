# Instructions

Build and judge a change to a skill, rule or document.

## Steps

1. Build: `git grep` every file that states the rule, and edit it where it lives; check a size cap by `git diff --numstat <base>`, and past it cut a whole rule or ask, since words cut from a sentence to make room change what its reader does. A rule is an action an observer can tell was done, with one clause of reason and no word of attitude or style.
2. Build, a rule reversed, narrowed or dropped: find its first commit by `git log -S'<phrase>' -- <folder>` and read the owner's words on the task it cites, since only they undo their order; then run a prompt that tempts the failure the rule prevents, with and without it. Score a rule reworded to mend a miss in a sample against the old words on tasks not used to write it, the bar set first. Name each line that goes, with its reason.
3. Build, a list of recorded findings: check each against today's files before you act on it.
4. Build: read [code-sessions.md](code-sessions.md) before a run of `claude -p`; run each criterion over the rule lines, never the diff, a banned word bounded by `\b`; finish every `decide` and criteria edit before `judge`.
5. Judge: try each outcome as the role that reads the lines would, delegating none but the fresh readers a rubric needs; diff a reworded rule clause by clause against the text it replaced, and `git grep` each clause a pointer replaced in the file it names. A document hunk needs no sweep or mutant.

## Rules

- **Fail first**: replay a failure on the model and at the context length it happened at, the unchanged text first, with no higher rule in the prompt that decides the case, and write no test until that side fails, since a short clean session behaves better, and a situation that names the trap gives the answer away: ask for the whole list of steps instead; score what the bare model leaves behind, not a blatant plant it mends unaided.
- **Measured text**: load it by `--append-system-prompt-file`, and compare first-turn context only between runs with the same number of tools. Routing text is tested in one run: some 30 situations in other words, the names it returns compared by script.
- **Judge tier**: `mid`, `medium`.
