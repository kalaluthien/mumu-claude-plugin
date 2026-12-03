#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Tell a session herdr lists the text in the file, once it is idle or done, and print `delivered to <name>`, with how, or
`not delivered to <name>: <reason>` and exit 1, at once for a session of the kind the team runs, which its own message adapter tells. TEAMWORK_TELL_SESSION_TIMEOUT (default 600) bounds the wait in seconds.

usage: tell-session.py <name> <text-file>"""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[6] / "lib"))
import message_herdr  # noqa: E402
import session  # noqa: E402
import usage_parser  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if len(args) != 2 or any(argument.startswith("--") for argument in args):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args, "name", "text-file"))
    name = args[0]
    # the kind check comes first, so a Claude receiver is refused whatever the second argument holds
    if refusal := message_herdr.refusal(name, session.agent(name)):
        sys.exit(f"not delivered to {name}: {refusal}")
    try:
        text = pathlib.Path(args[1]).read_text().strip()
    except OSError as e:
        usage_parser.refuse_call(__doc__, f"<text-file> {args[1]}: cannot read it: {e.strerror}")
    # kept TEAMWORK_TELL_SESSION_TIMEOUT as a seam: a replay waits seconds, not the hour a live session gets
    delivered, how = message_herdr.tell(name, text, float(os.environ.get("TEAMWORK_TELL_SESSION_TIMEOUT", 600)))
    if not delivered:
        sys.exit(f"not delivered to {name}: {how}")
    print(" ".join(filter(None, ["delivered to", name, how])))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
