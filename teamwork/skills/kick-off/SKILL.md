---
name: kick-off
description: Use when a session is made its project's manager, by the owner or by another session, or is started as a worker by its manager. Not for the judge or another subagent, whose brief names the files it reads.
user-invocable: false
---

# kick-off

Turn the owner's intent into merged work: one manager per project routes it, workers define and do it.

Arguments: $ARGUMENTS

## Route

`Read` [references/protocol.md](references/protocol.md), then the first row's playbook that fits and the policy it names.

| arguments | role | playbook |
| --- | --- | --- |
| `worker <name> manager <manager>`, then its task url | worker | [references/worker.md](references/worker.md) |
| `succeed <name>` | manager | [references/succession.md](references/succession.md), then [references/manager.md](references/manager.md) from its **Reconcile** |
| anything else | manager | [references/manager.md](references/manager.md) |
