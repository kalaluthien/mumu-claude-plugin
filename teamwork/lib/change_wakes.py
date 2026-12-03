"""Which change to a held task wakes its worker now and which waits for a batch, and the one line that carries the changed records.

- `BATCHED`: the record kinds that wait until BATCH_SECONDS after the first record not yet shown; every other kind wakes at the poll that reads it, and a record
  its own worker wrote wakes no one, since the worker knows it. A body edit comes with the editor's record, so it wakes as that record does.
- `line(seen, task, me, now)`: the change line due now for a held task, or None.
- `number(url)`: a record's number, the `<k>` of its `#comment-<k>`, which `use-board.py read <task> --since <k>` reads past."""
import os

import board_text

BATCHED = {"report", "event"}
BATCH_SECONDS = float(os.environ.get("TEAMWORK_BATCH_SECONDS", 300))  # a holder, label or report change seldom asks for a step, so several ride one wake
CHECK = "then fix any mismatch between its decisions, its `holders` and your progress"


def number(url):
    return int(url.rsplit("-", 1)[-1])


def said(record):
    return f"comment-{number(record['url'])} {record['kind']} by {board_text.quote(record['author'], 40)}: {board_text.quote(record['line'])}"


def line(seen, task, me, now):
    """The `changed` line for TASK once a record after the last shown one, by a session other than ME, changed it: at once when such a record is not BATCHED,
    else once the first one has waited BATCH_SECONDS; None otherwise. SEEN, kept by the caller across polls, maps each task to what was last shown of it, and
    the first sight of a task shows nothing, so a restart wakes no one. NOW is a clock reading in seconds. TASK is a board task
    its worker holds, so it holds at least the record that named its holder, and every record's url ends `#comment-<k>`, as the board writes it."""
    records = task["comments"]
    last = number(records[-1]["url"])  # a held task has at least the record that named its holder
    kept = seen.setdefault(task["number"], {"cursor": last, "since": None})
    new = [record for record in records if number(record["url"]) > kept["cursor"] and record["author"] != me]
    if not new:
        kept["cursor"] = last  # only the worker's own records came, so the next line starts after them
        return None
    kept["since"] = now if kept["since"] is None else kept["since"]
    if all(record["kind"] in BATCHED for record in new) and now - kept["since"] < BATCH_SECONDS:
        return None
    cursor = kept["cursor"]
    kept.update(cursor=last, since=None)
    named = ", ".join(f"comment-{number(record['url'])}" for record in new)
    return "; ".join([f"changed #{task['number']} ({named}): read only these by `use-board.py read {task['number']} --since {cursor}`, {CHECK}", *map(said, new)])
