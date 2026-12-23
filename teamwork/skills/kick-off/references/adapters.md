# Adapters

What does each port's operations: the first adapter of a port whose condition holds, read when you first need it.

## Ports

- **board**: `read`, `comment`, `file`, `edit`, `hold`, `depend`, `resolve`, `reopen`, `decide`
- **landing**: `branch`, `change`, `judge`, `merge`, `turn`, `abandon`, `accept`, `remove`, `restore`
- **message**: `tell` a session, `ask` the owner in your tab, `notify` the owner away, `watch` until a session is idle
- **session**: `start`, `close`, `restore`, `rename`, `list`, `screen`, `answer`, `reload`
- **agent**: `delegate` to a subagent, `compact` your context

## Adapters

| port | adapter | when |
| --- | --- | --- |
| board | [board-git.md](adapters/board-git.md) | always |
| landing | [landing-git.md](adapters/landing-git.md) | the repository's rules land a change by a merge in local git, or say nothing of it |
| landing | [landing-github.md](adapters/landing-github.md) | those rules ask for a GitHub pull request |
| message | [message-claude.md](adapters/message-claude.md) | the receiver is the owner or a Claude Code session, as every one teamwork starts |
| message | [message-herdr.md](adapters/message-herdr.md) | a receiver of another kind herdr lists, such as Codex |
| session | [session-herdr.md](adapters/session-herdr.md) | the team runs in herdr |
| agent | [agent-claude.md](adapters/agent-claude.md) | you are a Claude Code session |
