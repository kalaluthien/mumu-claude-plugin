# Auto memory

Use when the place is a memory folder: lesson files behind a `MEMORY.md` index.

## Domain

- **Folder**: `<home>`, the folder `autoMemoryDirectory` names in `<config>/settings.json`, holds what is true for every project; `<home>/<repository>/`, named after the origin, only a lesson whose project you may not change, or this person's alone. With no such setting, the one folder `list-places.py` prints for the project holds both and is the `<home>` of each command here, step 4 naming it as a third word.
- **File**: one situation with its lessons under it, since one file per lesson would push the index past its load limit. Its frontmatter is `name`, the file name without `.md`; `description`; and under `metadata:` `type` (`user`, `feedback`, `project` or `reference`). Its body ends with a `When it applies:` and a `When it is wrong:` line.
- **Index line**: `- [<title>](<file>.md) — <the description, word for word>`. Only the index loads at start, so the line names the moment an agent sees before the situation, such as the task or command that leads there. `MEMORY.md` holds a title and index lines only.
- **Sleeping line**: `- <title> — <when it applies>; asleep: `<command>``. The file left the folder to keep it small, and the command prints it whole; running it when the line's moment comes is a use, so the next dream wakes the file. Never delete such a line by hand, nor write its lesson as a new file.
- **History**: the git directory `<home>.git` holds every state of the folder; `git --git-dir <home>.git log --oneline -i -G '<word>' -- '*.md'` finds a lesson that slept or went.

## Steps

1. `Read` the index and each file near the finding afresh, since other sessions write them, and search the history for the finding's own words.
2. Take the first that fits: an entry says it already, change nothing; a sleeping file or the history says it, and no commit since calls it false, bring that file back under its index line; an entry is wrong, correct or delete it; an entry shares its subject or cause, extend it; else add a file and its index line. A file in the wrong folder moves by `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/move-memory.py <file> <folder>`.
3. Run `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/list-drift.py <config> <folder>` and fix each line about your file.
4. Run `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/snapshot-memory.py <config> 'retro <today>: <topic>'`, so a lesson a later session overwrites stays readable; report a `snapshot refused` line.

## Rules

- **Paraphrase**: never quote the owner or record a secret's value, since memory may be pushed.
