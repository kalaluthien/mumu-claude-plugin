# Estimation

Estimate how long a task or a parent will take, from the hours closed tasks took.

Every number comes from a script's output, never from your head.

## Steps

1. [estimate-task-time.py](estimation/scripts/estimate-task-time.py) `[<board url>...]` prints ranges from the closed tasks' hours [list-task-durations.py](estimation/scripts/list-task-durations.py) lists. Add what its history lacks: `--expect-restarts <n>` for restarts announced now, at the restart hours [list-session-restarts.py](estimation/scripts/list-session-restarts.py) prints, and `--wait <name>=<hours>` per wait on a shared resource. Hand the owner the total range with each wait named, never a single number.
2. Rerun it at each new fact, saying which row moved the total.
3. After changing the method, or when estimates keep missing: run [backtest-estimate.py](estimation/scripts/backtest-estimate.py).
