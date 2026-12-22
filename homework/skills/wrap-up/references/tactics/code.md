# Code

Use when a comment or name in any code, a hook's or script's too, is stale, needless or false, or when product code has a fault, such as one a check, type or test could catch.

A later agent believes a name or a comment as it believes a lesson, and no run tells it when one went false.

## Domain

- **Comment**: text in code that no program reads, a function's, class's or module's docstring included. Text a `--help`, a check or a documentation tool reads, and a file header a document tells its readers to read, is a document: correct it, never cut it.
- **Stays**: a comment saying what no reading of the code could: what a hard-coded value stands for or was measured from, or why, or why not, for a reason outside the code, such as another program's fault, a limit or an incident. Every other comment goes, true or not, one giving a design's own reason included.
- **Misleads**: a name, message, type or default that says other than what the code does, one name for two things, or two names for one. A name that is only short, plain or not your taste misleads no one and stays.

## Steps

1. For a mistake a check could catch, find the check commands and CI the project has: one that exists but is not run is the change. Else write the `Reproduce:` command, then the smallest change that turns it to `PASS`, beside the code it guards.
2. For code that misleads, run the project's checks, then list every comment and docstring of each file, and give each one, and each name, a verdict by the code it describes and that code's callers:
   - a comment that goes: delete it, first moving what is true and not plain from the code into a name, type or assertion where one can carry it;
   - a comment that stays, or the one clause of a docstring that does: cut it to the reason, put it beside the line it explains, and correct it only by a source you read;
   - a name that misleads: rename it for what the code does, with every use `git grep -nw <name>` finds, strings and documents included.
3. Run the checks again, and read the diff: behaviour is the same.

## Rules

- **Behaviour apart**: where the name is right and the code is wrong, or code is dead, that is a finding of its own.
- **Names others hold**: a flag, environment variable, stored key or public interface keeps its name; correct what describes it.
