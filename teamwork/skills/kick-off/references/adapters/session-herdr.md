# Session herdr

Each session is a herdr agent in a herdr pane, shown by a herdr tab, and a team's tabs share one herdr workspace. herdr may move a pane, and a shell's `$HERDR_PANE_ID` keeps the pane it started in, so name a session, never a pane id kept from an earlier read: herdr resolves the name on each call, and the scripts find your own session by its session id.

Every script path below resolves from this file's folder: `../../scripts/` is `teamwork/skills/kick-off/scripts/`, never `teamwork/scripts/`, which does not exist.

| operation | how |
| --- | --- |
| `start` | [start-session.py](../../scripts/start-session.py) `<name> <cwd> "<kick-off arguments>" --model <m> --effort <e> [--allow <tool>] [--steer <key>] [--channel <plugin>]`, the model of the tier as the agent adapter says; `--channel` makes a sentinel listen on a channel plugin, a worker or manager refusing it; it takes no flag for the place; a start it cannot finish says whether the session is live and whether it got its kick-off, and names a `herdr pane read <pane>` that shows it, so start no second one while it is live |
| `close` | [close-session.py](../../scripts/close-session.py) `<name>` |
| `rename` | [rename-session.py](session-herdr/scripts/rename-session.py) `<name>`; a manager also `herdr workspace rename <workspace> <project>` |
| `list` | [list-sessions.py](../../scripts/list-sessions.py), since a hand-written parse of `herdr agent list` raises `KeyError: 'name'` on an unnamed session |
| `screen` | `herdr agent read <pane> --source visible`, since a read of a blocked session without it fails `agent_not_idle` |
| `answer` | [answer-prompt.py](../../scripts/answer-prompt.py) `<name> <choice number>`, which may leave the digit in the input box: read its `screen` and clear it by `herdr pane send-keys <pane> BSpace` before the session sends it as a prompt |
| `reload` | `herdr agent prompt <name> /reload-plugins` to each name `list` prints, then its `screen`, since the call exits 0 once typed, not once run: a busy session runs it after its turn, one at a tool prompt herdr recognises refuses it (`agent_blocked`, exit 1), and an unrecognised dialog reads `idle` and takes the text |
