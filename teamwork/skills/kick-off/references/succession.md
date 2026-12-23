# Succession

Hand a manager's work to a new session, restart a peer, or end yourself.

## Cases

- **End yourself**: only at the owner's word, after naming each worker with open work and closing those the owner says, by `use-session.py close <your name>` as your last call.
- **Hand over**: `start` `<your name>-next` with `succeed <your name>`.
- **Restart a peer**: `watch` it idle, then `start` `<peer>-next` at its cwd with `succeed <peer>`.
- **Started with `succeed <name>`**: read only until you have closed that session, then `rename` yourself `<name>` and go on by **Reconcile** of [manager.md](manager.md). Read first the summary of a hand-off file, if your kick-off names one, and the owner's words beyond the board only by `use-session.py history <file>`, `--grep <words>` or `--last <n>`.
