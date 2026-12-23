# Check

Route each change to the one playbook that says how its worker builds and checks it and how its judge judges it; the worker and the judge each load only that one, and a part it names once they reach its step.

`use-landing.py strategy` prints the first row that fits, its `Strategy:` line and the judge's tier, in the form its `--help` gives.

| case | files | playbook |
| --- | --- | --- |
| a page or artifact | `*.html`, `*.htm`, `*.css`, `*.svg` | [check/page.md](check/page.md) |
| a refactor or migration | `--refactor` | [check/code.md](check/code.md) |
| a script, module, fixture, hook, monitor, live pane, start script, service, landing or board write | `*/hooks/*`, `*/monitors/*`, `*landing*.py`, `*board*.py`, `*/start-*.py`, `*.plist`, `*.service`, `*.py`, `*.ts`, `*.tsx`, `*.js`, `*.cjs`, `*.mjs`, `*.sh`, `*.rs`, `*.go`, `*.lean`, `*.c`, `*.h`, `*.cc`, `*.cpp`, `*.hpp`, `*.java`, `*.kt`, `*.swift`, `*.zig`, `*.hs`, `*.ml`, `#!`, `*/bin/*`, `*/fixtures/*`, `*/assets/*` | [check/code.md](check/code.md) |
| a skill, rule or document | `*` | [check/instructions.md](check/instructions.md) |
| a report, with no file changed | none | [check/research.md](check/research.md) |

Each playbook runs its checks cheapest first, in the order of its steps, and reuses by sha what a costly start, such as a browser, a model call or a sweep, already showed.
