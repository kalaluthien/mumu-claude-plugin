# Estimation

Say where a goal stands and how long it usually still takes, every number by script.

## Steps

1. Run [use-board.py](../scripts/use-board.py) `estimate <task>...`, with no task for every open goal: it prints each goal's stage and the one time usually left, the median of what like past tasks took from that stage, or what the goal waits for.
2. Give the owner the stage and that time as a usual one, never as a promise; where it prints no time, give none.
3. Run it again when a task reaches its judge or its merge, since the time left is counted from there.
