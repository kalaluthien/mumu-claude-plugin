# Document

Use when the place is prose a project keeps: an instruction file, a guide, a design, a wiki or a README.

## Steps

1. `Read` the whole document, and find by `git grep` every other file that states the same thing.
2. Change it where it is stated, in the form, voice and length of its neighbouring entries: correct or cut a line before adding one, and link rather than repeat.
3. Check that each path, command and link you wrote exists, and run the checks the project keeps for its documents.

## Rules

- **Loaded at start**: such a file grows by one line at most, naming the action first; move detail to a document it points to, and cut a line that changed no behaviour.
- **Condensed or moved**: list each line the new text leaves out, with its reason, for a reader who did not write it.
- **State, not story**: write what holds now; what happened stays in the commit.
