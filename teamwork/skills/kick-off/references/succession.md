# Succession

Hand a manager's work to a new session, restart a peer, or end yourself.

## Cases

- **End yourself**: only at the owner's word, after naming each worker with open work and closing those the owner says, by `use-session.py close <your name>` as your last call.
- **Hand over**: `start` `<your name>-next` with `succeed <your name>`.
- **Restart a peer**: `watch` it idle, then `start` `<peer>-next` at its cwd with `succeed <peer>`.
- **Bring a manager back**: `start` it with its words, or with the whole team by `restore --all`, and the first row that fits decides, as the output says. `restore <manager>` always resumes it and `start --fresh` never does, each only when the owner asks for that.

  | the manager | what happens |
  | --- | --- |
  | runs | refuses: hand it the work |
  | ended in the middle of its work, or a question it asked in that session waits for an answer | resumes the session that wrote last |
  | ended more than `RETURN_DAYS` days ago, a value of `use-session.py policy` | starts anew, with no hand-off: it reads its own open work from the board |
  | any other | resumes the session that wrote last |

- **Started with `succeed <name>`**: read only until you have closed that session, then `rename` yourself `<name>` and go on by **Reconcile** of [manager.md](manager.md).
- **Started with a `hand-off: <file>`**: read first the summary of that file, and the owner's words beyond the board only by `use-session.py history <file>`, `--grep <words>` or `--last <n>`.
