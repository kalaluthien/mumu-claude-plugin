# Estimation

Estimate how long a task or a team's queue takes, every number from a script.

## Steps

1. Run [estimate-task-time.py](estimation/scripts/estimate-task-time.py) `[<board url>...]`, which prints ranges from the hours [list-task-durations.py](estimation/scripts/list-task-durations.py) lists for closed tasks, adding `--expect-restarts <n>` at the hours [list-session-restarts.py](estimation/scripts/list-session-restarts.py) prints and `--wait <name>=<hours>` per shared-resource wait; hand the owner the range with each wait named.
2. Rerun it at each new fact, naming the row that moved the total; when estimates keep missing, run [backtest-estimate.py](estimation/scripts/backtest-estimate.py).
