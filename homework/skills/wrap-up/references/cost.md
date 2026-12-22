# Cost

Use when the owner asks in their own words for a project's cost, token, usage or time breakdown, or the signal says `cost due`.

Show the owner what one project's Claude Code work cost in a window: every token, dollar and minute, broken down so the next cycle knows what to cut.

## Domain

- **Project**: a repository or one of its top-level folders, such as one plugin; its sessions are those `count-cost.py` takes by content, wherever they started.
- **Window**: the span the owner named, else the last 48 hours; transcripts older than about a week are gone, so a longer window is a lower bound.
- **Breakdown**: one way to split the total, every bucket of it adding to 100%: **purpose** (the session's name or task, grouped into areas), **type** (model, role, token kind, speed, tool), **validity** (kept or redone) and **time** (day, agent hours, wall-clock hours).
- **Redone**: work a later step repeated: a change judged again, a session restarted under the same name, a command rerun after it failed. The count is a lower bound, since a rerun that leaves no trace, such as a device run through an MCP tool, is not seen.
- **Cost cue**: the Stop hook adds each stop's spend to `<main checkout>/.homework/cost-since-report.json` and says `cost due` once it passes `HOMEWORK_COST_LIMIT` dollars (500) and `HOMEWORK_COST_HOURS` hours (24) since the last report or cue; a report `--keep` keeps starts it again. A two-week backtest set these, giving one cue a day of heavy work.
- **Milestone**: the end of a release, a cycle of tasks or a large batch of merges; a moment to run this report and compare it with the previous one, though only the owner's ask starts it.
- **Previous report**: the count `--keep` kept in `<main checkout>/.homework/cost-reports/<project path or repository>/`, the newest whose window ended before this one's.
- **Price table**: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/assets/price-table.json`, list prices in USD per million tokens with the page and date they came from; a fast-mode reply costs its model's `fast` times, a `us` inference_geo reply `geo_us` times.

## Steps

1. **Window and project**: take both from the owner's words; ask only when the project is unclear. On a signal's `cost due`, the project is this repository and the window runs from the previous report's end, else the last 7 days. At a milestone, offer this report to the owner when they have not asked.
2. **Prices**: open the table's `source` page; when its date is over a month old or a price differs, update the table as this repository takes changes, and until it lands pass the corrected copy by `--prices <file>`.
3. **Count**: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/count-cost.py <project-folder> --since <when> [--until <when>] [--name <word>] --json <scratchpad>/counts.json --keep`, which prints the previous report's path. Pass `--name` when the folder's name is a common word that other projects' lines also contain.
4. **Read the counts**: check the sessions taken, those started outside the project folder above all, by their names; for each `WARNING unpriced` line, add the model's price from the page and count again, never leaving its tokens at $0.
5. **Notes**: write `<scratchpad>/notes.json` in Korean, formal -습니다: `title`; `findings`, the three to five largest facts first; `areas`, each purpose bucket mapped to an area the owner knows; `cuts`, the cheapest cuts for the next cycle, each with the dollars it would save; `limits`, each data limit, the redone lower bound and any unpriced model among them.
6. **Render**: `${CLAUDE_PLUGIN_ROOT}/skills/wrap-up/scripts/render-cost-report.py <scratchpad>/counts.json <scratchpad>/notes.json <scratchpad>/cost-report.html`, adding `--previous <path>` when step 3 printed one, open the page once, and send it to the owner as a file.

## Rules

- **Content, not folder**: a session counts by what it worked on, never by the folder it started in, since a session started at home that worked on the project would otherwise go missing.
- **No silent zero**: a model the table lacks is named in the report and priced from the page before a total is given.
- **One stated table**: give one total, from the stated table; when two tables disagree, show both totals and why.
- **Every bucket**: every breakdown adds to 100%; a `FAIL` line from `count-cost.py` stops the report until it is fixed.
- **Compare like with like**: compare with the previous report per day of window, and name in `findings` each change over a quarter.
- **Judgement in notes**: the scripts count; only the findings, areas, cuts and limits are written by hand.
