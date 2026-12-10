# Message Claude

A message reaches a Claude Code session, or the owner, through Claude Code's own tools.

| operation | how |
| --- | --- |
| `tell` | `SendMessage` to the session's name |
| `ask` | `AskUserQuestion` |
| `notify` | `PushNotification`, only while Remote Control is active, which [print-remote-control.py](message-claude/scripts/print-remote-control.py) prints; else keep the step in your tab |
| `watch` | the heartbeat's idle line for a worker of your team; else `SendMessage` to its name with `notify_when_idle: true` and no message |
