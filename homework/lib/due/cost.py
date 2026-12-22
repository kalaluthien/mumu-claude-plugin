"""A cost report is due once a repository's spend since its last one passes a limit; every stop adds its spend, even one that may not ask."""
import glob
import os

import cost


def due(stop, kept):  # kept kept as a seam: the hook hands every source its own part
    checkout = os.path.dirname(stop.common) if os.path.basename(stop.common) == ".git" else stop.common
    subagents = glob.glob(os.path.join(glob.escape(stop.path.removesuffix(".jsonl")), "subagents", "**", "*.jsonl"), recursive=True)
    try:
        spent, limit, reached = cost.add(checkout, stop.common, [stop.path, *subagents], stop.may_ask)
    except OSError:
        return None
    return f"${spent:,.0f} spent in this repository since the last, of ${limit:,.0f}" if reached else None
