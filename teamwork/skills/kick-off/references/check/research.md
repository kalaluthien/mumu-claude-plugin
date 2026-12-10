# Research

Build and judge a report that answers a question, with no repository file changed.

## Steps

1. Build: fan out one subagent per independent source set (transcripts, tasks, docs, the web), each brief naming its output form, starting from raw material such as logs or fetched pages, never a summary; map it one row per item, compute each number by a kept script, read each aggregate's boundary cases by eye, and test a predicting finding on held-out data.
2. Build: hand the draft to a red-team subagent briefed as a sceptic of the field; fix each break or state it as a limit.
3. Build: write the report to a file, findings citing their sources, then the decisions they raise ranked with the case for and against, then each criterion's command and output; post it as `REPORTED:`, listing each script and table with its sha-256.
4. Judge: open each url, file or command a claim cites and read it beside the claim; gaps come back as a new comment, judged again.

## Rules

- **Judge tier**: `mid`, `medium`.
