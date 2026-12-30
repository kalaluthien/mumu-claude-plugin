# Estimation

Say when a goal ends and what it costs, every number by script.

## Steps

1. Run [use-board.py](../scripts/use-board.py) `estimate <task>...`, with no task for every open goal: it prints each goal's range from what like past tasks took, what holds it, and how often such ranges held.
2. Give the owner the range with that rate and what holds it, never one time and never as a promise.
3. Run it again when a task reaches its judge or its merge, since the range narrows there.
