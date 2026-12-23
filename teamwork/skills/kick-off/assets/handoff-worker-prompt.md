# Handoff worker prompt

The steering lines a manager hands a worker, one row per case, which [use-session.py](../scripts/use-session.py) `steer` and `start --steer` load by `key`; a row marked `alone` takes no other row, since its product differs.

| key | with | the task is | the line |
| --- | --- | --- | --- |
| research | alone | a research ask, whose product is a report | Count by script, start from the raw material and check each idea as new against the repository and its prior work. |
| visible-change | any | a change a person sees, not a research ask | Show the owner a drawn sample of the changed rows before you build. |
| new-mechanism | any | using a mechanism new to the repository | Read its official docs before you design. |
| piped-check | any | a `[check]` that pipes a producer into a tool | Run `run-criteria.py sample <n>=<sample-file> <body-file>`, since the base run never reaches its pass path. |
| refactoring | any | tidying, simplifying, cutting, merging or reworking | Open `references/refactoring.md` of the kick-off skill with your task and follow it. |
