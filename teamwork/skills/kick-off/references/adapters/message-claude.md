# Message Claude

A message reaches a Claude Code session, or the owner, through Claude Code's own tools.

| operation | how |
| --- | --- |
| `tell` | `SendMessage` to the session's name; one that names a board record goes in a later call than the write, with the url that write printed |
| `ask` | `AskUserQuestion` |
| `notify` | `PushNotification`, only while Remote Control is active, which [use-session.py](../../scripts/use-session.py) `remote` prints; else keep the step in your tab |
| `watch` | the heartbeat's idle line for a worker of your team; else `SendMessage` to its name with `notify_when_idle: true` and no message |
