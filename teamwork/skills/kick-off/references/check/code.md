# Code

Build and judge a change to a script, module, fixture, hook, monitor, live pane, guard, the landing or the board's writes, or a refactor of any of them.

## Steps

1. Build: write the failing test or probe first, through the code's own interface, so it fails when the behaviour breaks; where the repository keeps none, keep it in the scratchpad as a `[check]` of the task's body, and run `run-criteria.py --base --ref <base> <body-file>` until it prints `base ok` and `run-criteria.py <body-file>` until `pass`. A fixture check prints its case names, and keeps `git` of the checkout out of its command, since the base run has no `.git`.
2. Build: run the fixture runners of the parts you changed, reading a failing eval case's transcript, then sweep by [run-criteria.py](../../scripts/run-criteria.py) `--hunks [--since <sha of your last sweep>]` in the background and make a criterion need, or drop, each code line it names; `--each` judges hunks one by one, and `--fresh` reruns a replayed pass you doubt.
3. Build, a hook, monitor, live pane, start script or service: probe the live copy in a new session or on its host, never only its fixture; compile a pane first, quote beside each of the owner's layout words the live row that meets it, and keep text whole in a narrow width, the owner checking the looks; while your branch changes board code, call the live checkout's `use-board.py`; a check over a shell command takes its spellings from the shell's own tokenizer.
4. Build, a refactor: list every user of the old form by `git grep -nw <name>`, give each one verdict (merge, delete, move, guard or keep), apply them by script, and report the counts before and after; done when the suite passes as on the base, `git grep` finds no old name, and the live copy loads.
5. Judge: run the sweep, with `--since <sha>` when your brief names `Last judged: <sha>`, then make every mutant of the rest in this round, such as a changed call, string or path and an input of each form a caller meets, batched one copy per file, and name each that survives.
6. Judge, a hook, monitor, live pane or guard: delegate one probe at `mid`, `medium`, briefed with every outcome and the head tree without the worker's scenarios, to combine behaviours as a user would and reply `PASS` or `FAIL` per outcome; rerun one of its steps before you count it.

## Rules

- **Judge tier**: `mid`, `high`; under 10 changed lines, `mid`, `medium`.
