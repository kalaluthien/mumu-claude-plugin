# Estimation

Estimate how long a task or a team's queue takes, every number from a script.

## Steps

1. Run [use-board.py](../scripts/use-board.py) `estimate <task>...`, adding `--restarts <n>` for the restarts you expect and `--wait <name>=<hours>` per shared-resource wait; it prints each task's range from the hours closed tasks took, and the total; hand the owner the range with each wait named.
2. Rerun it at each new fact, naming the row that moved the total; when estimates keep missing, run `use-board.py backtest`.
