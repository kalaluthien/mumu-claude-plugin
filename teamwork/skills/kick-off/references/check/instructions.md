# Instructions

Build and judge a change to a skill, rule or document.

## Steps

1. Build: `git grep` every file that states the rule, and edit it where it lives; check a size cap by `git diff --numstat <base>`.
2. Build: run each criterion over the rule lines, never the diff, a banned word bounded by `\b`; finish every `decide` and criteria edit before `judge`.
3. Judge: try each outcome as the role that reads the lines would, delegating none; diff a reworded rule clause by clause against the text it replaced, and `git grep` each clause a pointer replaced in the file it names. A document hunk needs no sweep or mutant.

## Rules

- **Judge tier**: `mid`, `medium`.
