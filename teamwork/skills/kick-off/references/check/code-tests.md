# Code tests

Write a test so that its pass and its fail mean what they say.

## Cases

- **Vary the kind**: fuzz with a fixed seed over kinds of input, not values alone: a moved file, a nested copy, CRLF, a missing key, an edit that leaves nothing else changed. Print how many runs reached the case you fuzz for.
- **Recorded calls**: a change that answers calls a log holds is run on that log's own lines, whole, since a call you write yourself is the tidy form; the commonest shape, such as a leading `--repository`, is the one left out.
- **First sight**: a watcher that tells news by what it last saw meets an item that leaves, changes and comes back between two reads, and one that arrives already changed; `SIGSTOP` it to put both writes into one read.
- **Either order**: for each state the code reads that another program can change, such as who has the turn, what is marked or who moved the base, hold a case for either order.
- **Every form of a setting**: change it in each form its reader accepts, optional parts left out.
- **Stop between writes**: a step of several writes is ended before and after each one, then undone and compared, what the probe itself changes left out.
- **Own subject**: a live scenario makes and removes what it works on; to show that a run needs no shared folder, hide it from that one process, never move it.
- **Regression case**: chain it after the new case, since alone it passes on the base.
- **Edited scenario**: read the criterion it proves before you edit it to pass, since an easier case under the same name still prints `PASS`.
- **New property**: a refactor's property that fails on the base is narrowed to what the base does, and the fault goes to the task that owns the rule.

## Stand-ins

- **True to a record**: it rests in the ordinary state, has the keys of one real record, since a key left out and one set to null differ, and names no production address.
- **Two readings**: where a measurement leaves two readings of the real thing, it passes only what both allow.

## Mutants

- **Sound start**: run the unchanged copy first and stop when it fails, since no later result would prove anything; refuse a mutant that equals the original or whose anchor is not found once.
- **Bounded**: a mutant of code that ends processes or removes folders reaches only stand-ins; afterwards list the processes it started as well as the folders.
- **Harmless is a claim**: before you call a survivor harmless, or drop a guard as needless, feed both versions the inputs that make the step differ, such as a tab, a newline, a quote and an empty value, and write down which.
- **Copies go**: remove a mutant's copy or a trial home once it answered, since each holds the whole tree.
- **Rewritten case**: rerun every mutant the old case killed, a judge's included.
- **Which code**: before a probe runs again on your fix, read which copy it loads; how a tool judges a case is said by its own function, never by a probe that writes the rule anew.

## Load and results

- **No time limit as proof**: show that a call does not wait by the exact list of calls the stand-in got, since a limit of seconds fails under load; a stand-in that sleeps a second a call finds every such limit. Slow a command, and run the runners that time it with that sleep too.
- **Races**: run a new case four at once before you call it clean; on a timeout, run base and head back to back, three times.
- **Virtual clock**: test a bash script that waits on `SECONDS` with a `BASH_ENV` file that unsets it and has `sleep` add to it.
- **Seen, then said**: post a result in a later call than its run, from each result line, never from the exit code or the notice that a job ended.
