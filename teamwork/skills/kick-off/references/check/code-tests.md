# Code tests

Write a test so that its pass and fail mean what they say.

## Cases

- **Vary the kind**: fuzz with a fixed seed over kinds of input, not values alone: a moved file, CRLF, a missing key, an edit that leaves nothing else changed, a mark in free text that means nothing there. Print how many runs reached the case you fuzz for.
- **Every state it reads**: before you write code that reads a stored record, list each state its schema and the verbs that write it allow, such as a task held, let go, stopped or reopened and a change open, landed or abandoned; give each a case, or name it as left out.
- **Either order**: a case for either order of each state another program can change, and for an item that leaves, changes and comes back between two reads; where such signs may disagree, take every order of single acts up to a length.
- **Stop between writes**: end a step of several writes before and after each one, then call it again or undo it, and compare; a script that calls the library below another command has a case for each guard that command has.
- **Own subject**: a live scenario makes and removes what it works on; to show that a run needs no shared folder, hide it from that one process, never move it.
- **Fails on the base**: give new behaviour a case of its own, never an assertion in an old one; read the criterion a case proves before you edit the case to pass.
- **Past each bound**: a bound, window or filter the change adds has a case it alone decides.
- **One for several**: a batch or shared queue has a case per way one member differs: there twice, newer, refused, withdrawn or failed midway.
- **Read, ask, write back**: a tool that writes a model's answer back later keeps the hash of what it read, or the old text goes over a person's mend, and knows a finished write by the run's id, not its label.
- **A whole corpus mended**: before you call it clean, read every hit of a cruder pattern than the one you mended by.
- **As its check runs it**: a case about signals, priority or the environment sets them itself: a merge's check brings nice 10, an ignored `SIGINT` and its turn's variables.

## Stand-ins

- **True to a record**: a stand-in has the keys of one real record and names no production address.
- **Never by a clock**: it blocks on a pipe the test holds, since a sleep that ends by itself lets broken code pass, and its wait helper fails on a time-out; take a lock's hold time from the real one at a busy hour; show that a call does not wait by the calls it got, never by a time limit.
- **Ages far from the bound**: a date or age a case hands a real process sits minutes from the bound it tests, since a busy machine may take over a minute to start that process; the bound itself is tried by a call that is given `now`.
- **Ends by itself**: a process a case starts in a session of its own stops after a count that lasts minutes, not hours, since a runner killed by `SIGKILL` ends nothing it started.

## Mutants

- **Sound start**: run the unchanged copy first and stop when it fails; refuse a mutant that equals the original or whose anchor is not found once.
- **Bounded**: a mutant of code that ends processes or removes folders reaches only stand-ins; remove each mutant's copy once it answered.
- **Harmless is a claim**: before you call a survivor harmless or drop a guard, feed both versions a tab, newline, quote and empty value.
- **Rewritten case**: rerun every mutant the old case killed, a judge's too.
- **Read each verdict**: a kill counts by its message and a survivor by the run's pass line, never by exit code.
- **Undo by text**: take a plant out by its own text, never by `git checkout <file>`, which loses unstaged edits.

## Races

- Run a new case four at once before you call it clean. On a timeout run base and head back to back, three times; show a race mended by some 15 runs without the mend and 15 with.
- Where a case fails only under load, run it with more callers of the file it shares, and print what it last set beside what that file holds, before you blame the clock.
