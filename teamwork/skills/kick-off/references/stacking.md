# Stacking

Build work that needs an unlanded change, or shares its files, on top of it instead of waiting.

## Rules

- **Real commits**: build on that change's own commits, several merged when you need several, never on a copy; on another worker's only once its judge has it, `depend` till then; two deep at most.
- **Follow it**: rebase onto each mend below.
- **File and merge**: file your change into the base as ever, and merge it only after what it stands on landed: rebase your own commits alone, run `verdict --since`, and on `judge again` ask a light round, never merging the approved head.
