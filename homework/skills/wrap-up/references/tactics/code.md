# Code

Use when a check, type or test of the project's own code could decide it, or that code misled the agent.

## Steps

1. Find the check commands and CI the project already has: a check that exists but is not run is the change.
2. Write the `Reproduce:` command first, then the smallest change that turns it to `PASS`, beside the code it guards.
3. Run the project's own checks on it.

## Rules

- **Say it in the code**: a name, type or assertion before a comment; a comment only for an outside reason the code cannot show.
