"""A dream is due once enough memory files changed since the last one and a look for repeats or preferences has aged, once a session."""
import glob
import os
import time

import memory_home
import stamp

LIMIT = 8


def changed(since):
    """How many memory files have a modification time after SINCE, each real file once, since two memory folders may be one folder; an index is left
    out, since it only lists the others."""
    files = (path for pool in memory_home.pools() for path in glob.glob(os.path.join(glob.escape(pool), "*.md")))
    return len({os.path.realpath(path) for path in files if os.path.basename(path) != "MEMORY.md" and os.path.isfile(path) and os.path.getmtime(path) > since})


def due(stop, kept):
    since = kept.setdefault("since", time.time())
    asked = kept.setdefault("asked", [])
    if not stop.may_ask or stop.session in asked or not memory_home.home() or stamp.running(stop.data):
        return None
    files = changed(since)
    if files < LIMIT or not any(stamp.due(os.path.join(stop.data, folder)) for folder in stamp.HOURS):
        return None
    asked.append(stop.session)
    return f"{files} memory files changed since the last, of {LIMIT}"


def ended(kept):
    """Count the changed files from now on, and let every session be asked for the next dream."""
    kept.clear()
    kept["since"] = time.time()
