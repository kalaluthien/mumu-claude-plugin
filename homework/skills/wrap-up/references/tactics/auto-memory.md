# Auto memory

Use when the place is a memory folder: lesson files behind a `MEMORY.md` index.

## Domain

- **Folder**: `<home>`, the folder `autoMemoryDirectory` names in `<config>/settings.json`, holds what is true for every project; `<home>/<repository>/`, named after the origin, only what is wrong or harmful outside that repository. With no such setting, the one folder `list-places.py` prints for the project holds both, and step 4 falls away.
- **File**: one situation with its lessons under it, since one file per lesson would push the index past its load limit. Its frontmatter is `name`, the file name without `.md`; `description`; and under `metadata:` `type` (`user`, `feedback`, `project` or `reference`), `confirmed` and `last-confirmed`. Its body ends with a `When it applies:` and a `When it is wrong:` line.
- **Index line**: `- [<title>](<file>.md) — <the description, word for word>`. Only the index loads at start, so the line names the moment an agent sees before the situation, such as the task or command that leads there. `MEMORY.md` holds a title and index lines only.

## Steps

1. `Read` the index and each file near the finding afresh, since other sessions write them.
2. Take the first that fits: an entry says it already, `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/count-confirmations.py <file>`; an entry is wrong, correct or delete it; an entry shares its subject or cause, extend it; else add a file with `confirmed: 1` and today's `last-confirmed`, and its index line. A file in the wrong folder moves by `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/move-memory.py <file> <folder>`.
3. Run `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/list-drift.py <config> <folder>` and fix each line about your file.
4. Run `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/snapshot-memory.py <config> 'retro <today>: <topic>'`, so a lesson a later session overwrites stays readable; report a `snapshot refused` line.

## Rules

- **Paraphrase**: never quote the owner or record a secret's value, since memory may be pushed.
