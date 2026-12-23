# Rebalancing

Act at once on a `rebalance` line of the heartbeat, so that no worker waits on another without need.

## Steps

1. Stack queued work that turned sequential or shares code, or fold it into a change not yet judged, closing those that handed it off, or split what two tasks both change.
2. `hold` a task not begun for the free worker the line names, unless its holder's knowledge is needed, and run unrelated parts at once.
3. Keep a wait only for a needed result, and move up the task others wait on; forecast each queue from measured throughput, and when one bounds the finish, move tasks to a fresh worker.
4. At the cap the line names, ask the owner to pass it.
