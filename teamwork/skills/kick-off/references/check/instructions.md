# Instructions

Build and judge a change to a skill, rule or document.

## Domain

- **Rule line**: a line that carries a rule; a criterion runs over these lines, never over the diff.

## Steps

1. Build: `git grep` every file that states the rule; past 5 files, a `light`, `low` subagent lists them.
2. Build: edit the rule where it lives; check any size cap with `git diff --numstat origin/<base>`.
3. Build: run each criterion over the rule lines; bound a pattern for a banned word by `\b` and run it over every file it will meet, planned citations too.
4. Build: finish every `decide` and criteria edit before `judge`, since a change mid-review returns stale findings.
5. Judge: try each outcome yourself at the head, as the role that reads the lines would, delegating no probe; diff a reworded rule clause by clause against the text it replaced, and `git grep` each clause a rule cut to a pointer dropped in the file it now names.

## Rules

- **Cheap first**: the lints and `run-criteria.py` before any reading by a subagent.
- **No sweep**: a document hunk is named always by `--hunks`, so the judge runs no hunk sweep or mutant of its own on one.
- **Judge tier**: `mid`, `medium`.
