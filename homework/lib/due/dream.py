"""A dream is due for a place a session works in once the place outgrew its budget or a week passed since the last ask; one session is asked, for all."""
import time

import memory
import memory_home

WEEK, DAY = 7 * 86400, 86400


def size(folder):
    """The bytes of a memory folder's files, its index aside."""
    return sum(path.stat().st_size for path in folder.glob("*.md") if path.name != "MEMORY.md" and path.is_file())


def due(stop, kept):
    # what all worktrees share; a submodule or a bare repository has no checkout beside it, so its git folder stands for it
    checkout = memory_home.git(stop.cwd, "rev-parse", "--path-format=absolute", "--git-common-dir").removesuffix("/.git")
    now, places = time.time(), {checkout: 0, **{str(folder): size(folder) for folder in memory_home.folders(stop.cwd) if folder.is_dir()}}
    due = []
    for place, held in places.items():
        over = held > memory.BUDGET
        since = now - kept.setdefault(place, 0 if over else now)
        # a day between asks, so the dream a session is running has time to end
        if since >= WEEK or over and since >= DAY:
            due.append(f"{place} holds {held} bytes of {memory.BUDGET}" if over else f"{place} had none for a week")
    if not due or not stop.may_ask:
        return None
    kept.update(dict.fromkeys(places, now))  # one dream covers them all
    return ", ".join(due)
