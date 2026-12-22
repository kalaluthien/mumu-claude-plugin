import transcript

FIRST, NEXT = 25, 100
SESSIONS_KEPT = 200


def due(stop, kept):
    calls = len({block.get("id") for entry in stop.entries for block in transcript.blocks_of(entry, "tool_use")})
    last = kept.get(stop.session)
    if not stop.may_ask or calls < (FIRST if last is None else last + NEXT):
        return None
    kept.pop(stop.session, None)
    kept[stop.session] = calls
    for session in list(kept)[:-SESSIONS_KEPT]:
        del kept[session]
    return f"{calls - (last or 0)} tool calls since the last"
