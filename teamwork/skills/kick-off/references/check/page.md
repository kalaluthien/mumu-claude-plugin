# Page

Build and judge a change to a page or artifact a person looks at.

## Steps

1. Build: change a fixture page first, then what uses it, and run the page's own render check, where its skill or repository ships one, on every changed page in one run until it prints `ok`.
2. Build: in one browser start per round, capture each changed page at 390 px and 1200 px under the scratchpad, the page file's sha-256 in the name, and look at each; past 3 pages, one read-only subagent per page. A page behind a login uses a signed-in browser: check one is connected first and `BLOCKED:` at once when none is.
3. Judge: reuse the captures whose page sha-256 is unchanged, capture the rest in one browser start, and try each outcome yourself.
4. Judge: when the change also holds a script, judge it as [code.md](code.md) says.

## Rules

- **Judge tier**: `mid`, `high`; under 10 changed lines, `mid`, `medium`.
