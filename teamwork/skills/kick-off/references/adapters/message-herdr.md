# Message herdr

herdr types a message into the receiver's pane and keeps no reply path, so the receiver replies by `comment` on the task the message names.

| operation | how |
| --- | --- |
| `tell` | [use-session.py](../../scripts/use-session.py) `tell <name> <text-file>` |
| `watch` | `herdr agent wait <name> --until idle --until done`, since a session that finished a turn is `done` |
