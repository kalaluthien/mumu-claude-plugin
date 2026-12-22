# Contract

Write the findings as one contract the checker accepts and a blind reader can rebuild the subject from.

## Domain

A contract holds the records every paperwork contract holds, as [contract.md](../../../lib/contract.md) defines them: sources, terms, levels, tags, areas, claims, questions and parts. This skill adds nodes, edges and scenarios.

- **top**: `title`, `purpose`, `sources`, `terms`, `levels`, `areas`, `nodes`, `edges`, `scenarios`, `claims`, `questions`; the nodes, edges and areas are one list each for the whole subject, and a level is a view of them.
- **evidence**: nodes, edges, areas and claims take `evidence` and `basis`; each of them but a claim cites a source, or a claim `on` it says in `fault` why none settles it.
- **aliases**: a node, an area or a term may list in `aliases` the words a reader searches it by that its name lacks, such as `아마존` for `AWS`; the page's search finds a node or an area by each as by its name, and takes a term's alias for the term itself; [writing.md](writing.md) says which to write.
- **level**: shows the nodes and areas whose `level` names it and the edges that leave those nodes, one node at least; a node opens it.
- **node**: `id`, `label`, `tag`, `level` (the level that shows it), `area` (an area of the node's own level, or left out), `opens` (a level's id), `files` (the ids of the sources that are this node, where it is one or more files), `purpose`, `info`, `aliases`.
- **edge**: `id`, `from`, `to`, `label`, `tag`, `many`, `info`; the id says what the edge does, such as `takes-items`, and holds neither end's id, so moving an end leaves it true. A static edge reads as the sentence `<from label> <label> <to label>`, which holds for one `to` unless `many` is true, read aloud as "each of" before the `to` label: set it only where one `from` relates to several of what the `to` node stands for. A `transition` edge joins two states; its label is the event, and `info` holds its `guard` and `action`.
- **area**: the core area with its `tag`, `level` and `info`. An area tagged `region` holds the states of one thing, exactly one current, and names the first in `info.initial`; two regions of a level run side by side. A state answers each event of its region: a transition takes it, or its `ignores` item lists it as changing nothing, its `refuses` item as turned down, or its `terminal` item ends the lifecycle; `ignores` and `refuses` name an event by its transition's label, and an event that changes no state is listed in `ignores`, since an edge joins two different nodes.
- **info**: the items the element's tag fixes, each in its form.
- **scenario**: `id`, `title` (a slug), `purpose`, `principle` (true for the story that shows the contract's purpose met), `steps`. A step is `{"at": <node or edge id>, "note": <text>}`: the record it names says what happens.
- **part**: `${CLAUDE_PLUGIN_ROOT}/skills/system/scripts/check-contract.py split <contract> <folder>` writes the parts: `top.json`, its `levels` the level ids in order, and `levels/<id>.json`, one level with its areas and nodes and the edges that leave them; an edit goes into the one part file it changes.

`${CLAUDE_PLUGIN_ROOT}/skills/system/examples/self/contract.json` is a whole one, of this skill.

## Steps

1. Copy the rebuild questions [extract.md](extract.md) wrote into `questions`, each with no answer yet.
2. Choose the levels: the whole subject first, with about five to twelve nodes, a deeper level as many as its question needs; open a node into a level only where a rebuild question lies inside it.
3. Word every text by [writing.md](writing.md). Write each node with its tag, purpose and the items of its tag; `${CLAUDE_PLUGIN_ROOT}/skills/system/scripts/check-contract.py tags` prints each tag's items and forms, and [tags.md](tags.md) says where each tag comes from. An item holds what the subject says, in its form: `terminal` holds what ends there, such as "the order is archived".
4. Write each relation as an edge, and each lifecycle as a region of states joined by transitions.
5. Write the scenarios as paths over those records, and the claims, each that does not hold with its `fault`, then answer each question: name in `answers` the records that answer it, or the claim whose `fault` says why none does.
6. Check: run `${CLAUDE_PLUGIN_ROOT}/skills/system/scripts/check-contract.py check <contract> --root <subject root>`, adding `--part <part>`, such as `--part levels/<id>`, to print only the breaks of each part edited; an edit can break another part that reads it, so take the contract as checked only when the whole check, or `make-page.py`, which checks again every part whose view the edit changed, prints no break; the `rules` call says what each rule asks.
7. Read aloud: run the `read <contract>` call and correct each line that is false of the subject.
8. Ask the gaps: run the `gaps <contract>` call and answer each open question from the sources by [extract.md](extract.md), or record a claim `on` the record it names whose `fault` says why no source answers it.
9. Score: run `${CLAUDE_PLUGIN_ROOT}/skills/system/scripts/score-contract.py <contract> --root <subject root>` and correct each quoted value it prints, or its evidence.
10. Sort the edges: run `${CLAUDE_PLUGIN_ROOT}/skills/system/scripts/sort-edges.py <contract> --root <subject root>`; for each relation it prints, add the edge, correct it, or record a claim whose `fault` says what is missing.
11. Measure: give the contract alone to a fresh subagent and ask it what it would have to guess to rebuild the subject; each guess is a finding to add or a claim with a `fault` to record.

## Rules

- **One place per word**: a shown word sits in one record's `label`; every other record uses the id, so a rename changes one record.
- **No drawing field**: no record holds a field for a position, a colour or a size; the page's code decides them.
- **Catalogue apart**: an item's key in `info` is the catalogue's `name`, never shown; its shown name is the catalogue's `label`, so a new shown name changes `assets/tags.json`, or the shared `lib/tags.json` for a tag both skills use, alone, and an item given another form changes the catalogue and the records that hold it, which `check <contract> --tags <file>` checks against a changed copy first; `statement`, `guard`, `action`, `initial` and `terminal` stay text and `ignores` and `refuses` lists, since the `read` and `gaps` calls read them so, and the `--tags` check refuses a catalogue that reforms or renames one; the catalogue fixes each item in one record, so a tag never fixes an item every element of its kind holds.
- **Add to its record**: a new finding goes into the record it is about, and a step names that record instead of saying it again.
- **Narrowest claim**: a claim's `on` names the smallest record it is about, since `gaps` asks nothing more of a record a claim with a `fault` names.
- **One level each**: a node or an area names one level, the one whose question it answers, so moving one that no edge or area holds changes its record alone, and the checker names each edge and area a held one would strand, which move or are cut with it; another level names it in a text as `{id}`.
- **Braces in a path**: the checker reads braces round lowercase words, digits and `-`, as in `/orders/{id}`, as a record's name even between backticks, and refuses the contract when no node, edge or area has that id. Keep such a path as its source writes it only in an item of the code form, between backticks when `score-contract.py` is to look it up; elsewhere write the parameter as a placeholder, such as `/orders/<id>`.
- **Quote the source's words only**: `score-contract.py` looks up every backticked text of a record in the files it cites, leaving out only a placeholder such as `<caller>`; where the words round a placeholder are yours, put the backticks round the placeholder alone, never round the whole cell.
- **Evidence lines drift**: `check --root` refuses a cited line only past its file's end, so a line that an edit of the source moved passes unseen. Write the contract by a script that finds each cited line by a text it holds; for one kept as JSON alone, carry each cited line from the old file to the edited one by the equal blocks of Python's `difflib.SequenceMatcher`, cite anew each line no block holds, then check again.
- **Cite a file, not a url**: neither the checker nor `score-contract.py` opens a source whose `path` is a url, a `git+file` one included: its lines go unchecked, and a quote only it holds is not scored, or is printed as missing when the record also cites a file. Where a file under the subject's root holds the fact, cite that file by its path from the root.
