#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Print a judge's verdict for the classes of its gaps, or whether a fix made after an approval needs another judge.

usage: pick-verdict.py --gaps [<class>...] [--change <n> <head> <base>]
usage: pick-verdict.py --since <sha> [--ref <ref>] [--change <n>]

`--gaps` takes the class of each gap the round found: `code-fault` (the code does what its task or callers do not expect),
`failed-scenario` (a scenario or probe fails at the head, or passes at the base), `not-run` (a check approval rests on did not run),
`fixture-gap` (a surviving mutant or an input no criterion tries), `document`, `form`, `scope`, `release` or `other` (a gap none of these names). It prints `fix` when any is
one of the first three, else `approve` and, with a gap, a line telling the judge to list them for the worker.
`--since` lists the files the head changes against <sha>, the head a judge approved, and those the work tree changes against the head, from any folder of
the repository, a moved file under both its names. The head is compared with <sha>'s change since it left `--ref` replayed onto where the head left it, so a
file the base gained, rebased onto or merged, is never named, and a file that replay conflicts in is. `--ref` is the base of `--change`'s change, and takes no
other, else `main` by default, and names a branch, local or remote; one that holds the head is refused, as is a head or <sha> that left it from more than one commit. It prints `merge` when each is a document (`*.md`), a file under a `fixtures/` folder or a plugin's `plugin.json` that differs in its `version`
alone, else `judge again` with the other files and the other way: merge <sha> as approved, each such fix going as worker.md's Filing bar says.
`--change` keeps the verdict on the local landing's change <n>, the one record its merge accepts, refusing a head that is not the branch tip:
`--gaps` the judge's at <head>, the sha it judged, read against <base>, the sha the change's base was at then, refusing once the
base no longer holds where <head> left it, and `--since` on `merge` the approval of <sha> carried to the checkout's head, unless a `fix` was kept after
that approval. Once the changes
citing a task keep `fix` at three or more heads, a kept `fix` prints `BLOCKED due: a judge returned fix <n> times on #<task>; ask your manager by BLOCKED:`,
or, when a change record cannot be read, the line naming it.
A kept verdict records where its head left the base, and an approval is not carried once the base was moved back or rewritten past that.
Exits 0 after a verdict, 1 naming the cause when git cannot read <sha> or <ref> or the change keeps no verdict, 2 with this text for a class it
does not know or a call it cannot read. Python 3.14, with the plugin's lib."""

import fnmatch
import json
import os
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import landing  # noqa: E402
import tool_call  # noqa: E402
import usage_parser  # noqa: E402

BLOCKING = ("code-fault", "failed-scenario", "not-run")
LISTED = ("fixture-gap", "document", "form", "scope", "release", "other")
# what a fix of a listed gap may change with no judge reading it: a soft gap's fix lands here, and a later fault was made elsewhere
UNJUDGED = ("*.md", "fixtures/*", "*/fixtures/*")
MANIFEST = "*/.claude-plugin/plugin.json"
ASKS = 3  # the `fix` verdicts on one task at which its worker asks the manager, as protocol.md's Authority says


def git(root, *words):
    # a file name or text may hold bytes that are no UTF-8; each stays its own, so the name still names its file
    return tool_call.run(["git", "-C", root, "-c", "core.quotepath=false", *words], capture_output=True, text=True, errors="surrogateescape")


def replayed(root, sha, ref):
    """The tree the head would be had no fix followed SHA, SHA's change since it left REF replayed onto where the head left REF, as the merge compares them,
    the files whose replay conflicts, and the suffix git adds to a name it invents for one. A tree, since a patch's text hides a binary file's bytes and its
    line endings."""
    found = landing.replay(ref, sha, "HEAD", root)
    if found is None:
        sys.exit(f"pick-verdict: {sha} or the head left {ref} from more than one commit, so no replay shows the fix; judge the tip")
    made, new = found
    if made.returncode not in (0, 1):
        sys.exit(f"pick-verdict: git cannot replay {sha} onto {new}: {made.stderr.strip()}")
    tree, *conflicted = made.stdout.split("\0")
    invented = re.compile(f"~(?:{sha}|{new})$")
    return tree, [invented.sub("", file) for file in conflicted if file], invented


def real_name(root, invented, file):
    """FILE without the suffix INVENTED matches, when only the replayed tree holds it; a file the head or the work tree holds under such a name keeps it, since
    its text is what lands."""
    if os.path.lexists(os.path.join(root, file)) or not git(root, "cat-file", "-e", f"HEAD:{file}").returncode:
        return file
    return invented.sub("", file)


def names(root, *words):
    """The files `git WORDS`, a listing that ends each name with a NUL, lists; a listing git refuses ends the run, since it would read as nothing changed."""
    listed = git(root, *words, "-z", "--")
    if listed.returncode:
        sys.exit(f"pick-verdict: git cannot list the changed files: {listed.stderr.strip()}")
    return [file for file in listed.stdout.split("\0") if file]


def changed_files(root, baseline):
    """The files of the repository at ROOT the head changes against the tree BASELINE, and those the work tree changes against the head; apart, since a work
    tree that puts a commit back would hide what the merge takes."""
    # a repository's settings may hide a moved submodule, which the merge still takes
    diff = ("diff", "--name-only", "--no-renames", "--ignore-submodules=none")
    return names(root, *diff, baseline, "HEAD") + names(root, *diff, "HEAD") + names(root, "ls-files", "--others", "--exclude-standard")


def only_version(root, baseline, file):
    """Whether the manifest FILE, at the head and in the work tree, differs from its text at BASELINE in nothing but its `version`."""
    if any(git(root, "diff", "--summary", baseline, *at, "--", file).stdout for at in ([], ["HEAD"])):  # such as a new file mode
        return False
    try:
        texts = git(root, "show", f"{baseline}:{file}").stdout, git(root, "show", f"HEAD:{file}").stdout, pathlib.Path(root, file).read_text()
        # compared as written again, since Python holds `false` equal to `0`
        before, *after = (json.dumps({**json.loads(text), "version": None}) for text in texts)
        return all(one == before for one in after)
    except (OSError, ValueError, TypeError):
        return False


def unjudged(root, baseline, file, conflicted):
    # the replay of a conflicted manifest may hold the very side its resolution kept, such as a file the base deleted
    return any(fnmatch.fnmatchcase(file, pattern) for pattern in UNJUDGED) \
        or fnmatch.fnmatchcase(file, MANIFEST) and file not in conflicted and only_version(root, baseline, file)


def base_of(change):
    try:
        return landing.record(change)["base"]
    except LookupError as e:
        sys.exit(f"pick-verdict: {e}")


def keep(change, said, read, base=None, since=None):
    """Keeps SAID on CHANGE at READ, when a change is named, before the verdict is printed, so a verdict never shows unkept; the line saying so."""
    if not change:
        return ""
    try:
        line = f"\nKept on change {change} at {landing.verdict(change, said, read, base, since)}."
    except (OSError, LookupError) as e:
        sys.exit(f"pick-verdict: {e}")
    try:
        due = landing.sent_back(change) if said == "fix" else {}
    except LookupError as e:  # the verdict is kept, so it is still printed
        return f"{line}\nThe `fix` verdicts are not counted: {e}"
    return line + "".join(f"\nBLOCKED due: a judge returned fix {count} times on #{task}; ask your manager by BLOCKED:" for task, count in due.items() if count >= ASKS)


def wrong_call(args):
    """Why ARGS, what is left of a call that fits neither form once `--change` and its values are taken, are refused."""
    if not args:
        return "missing --gaps or --since"
    if args[0] == "--gaps":
        wrong = next(name for name in args[1:] if name not in BLOCKING + LISTED)
        return usage_parser.misfit([wrong]) if wrong.startswith("--") else f"--gaps: unknown class {wrong or repr(wrong)}"
    if args[0] != "--since":
        return usage_parser.misfit(args[:1])
    if len(args) < 2 or args[1].startswith("-"):
        return f"--since {''.join(args[1:2])}: wants a sha"
    if args[2:3] != ["--ref"]:
        return usage_parser.misfit(args[2:])
    if len(args) < 4 or args[3].startswith("-"):
        return f"--ref {''.join(args[3:4])}: wants a ref"
    return usage_parser.misfit(args[4:])


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    named = "--change" in args
    at = args.index("--change") if named else len(args)
    width = 4 if args[:1] == ["--gaps"] else 2
    change, judged, base_read = ("".join(args[at + place:at + min(place + 1, width)]) for place in (1, 2, 3))
    args = args[:at] + args[at + width:]
    if named and not (change.isdigit() and (width == 2 or base_read)):
        usage_parser.refuse_call(__doc__, f"--change {change}: wants a change number" if not change.isdigit()
                                 else "--change: wants the judged <head> and the <base> sha it was read against after the number")
    gaps = args[1:]
    if args[:1] == ["--gaps"] and all(name in BLOCKING + LISTED for name in gaps):
        blocking = sorted({name for name in gaps if name in BLOCKING})
        kept = keep(change, "fix" if blocking else "approve", judged, base_read)
        if blocking:
            print(f"fix\nA gap of class {', '.join(blocking)} sends the change back.{kept}")
        elif gaps:
            print(f"approve\nList the {len(gaps)} gaps under `Fix before merging:`; the worker fixes them and runs `pick-verdict.py --since <this head>` before it merges.{kept}")
        else:
            print(f"approve{kept}")
        return 0
    ref = dict(zip(args[2::2], args[3::2])).get("--ref")
    if args[:1] == ["--since"] and len(args) in (2, 4) and not any(word.startswith("-") for word in args[1::2]) and args[2:3] in ([], ["--ref"]):
        top = tool_call.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if top.returncode:
            sys.exit(f"pick-verdict: git cannot read {args[1]}: {top.stderr.strip()}")
        root = top.stdout.rstrip("\n")
        base = base_of(change) if change else None
        if base and ref and ref != base:
            sys.exit(f"pick-verdict: change {change} merges into {base}, so --ref names no other: {ref}")
        # the base is a branch, which a tag of its name would shadow; any other commit, such as one of the head's own, would hide what lies below it
        name = base or ref or "main"
        branches = [full for full in (f"refs/heads/{name}", f"refs/remotes/{name}", name)
                    if full.startswith(("refs/heads/", "refs/remotes/")) and not git(root, "show-ref", "--verify", "--quiet", full).returncode]
        if not branches:
            sys.exit(f"pick-verdict: git cannot read {name} as a branch, so name the branch the change merges into")
        ref = branches[0]
        commits = []
        for named_ref in (args[1], ref, "HEAD"):
            read = git(root, "rev-parse", "--verify", f"{named_ref}^{{commit}}")
            if read.returncode:
                sys.exit(f"pick-verdict: git cannot read {named_ref}: {read.stderr.strip()}")
            commits.append(read.stdout.strip())
        sha, at, head = commits
        if not git(root, "merge-base", "--is-ancestor", head, at).returncode:
            sys.exit(f"pick-verdict: {ref} holds the head, so a replay onto it shows no fix; name the base the change merges into")
        tree, conflicted, invented = replayed(root, sha, ref)
        changed = {real_name(root, invented, file) for file in changed_files(root, tree)}
        judged = sorted(file for file in changed | set(conflicted) if not unjudged(root, tree, file, conflicted))
        if judged:
            named = ", ".join(judged).encode(errors="surrogateescape").decode(errors="backslashreplace")
            print(f"judge again\nThe fix changes what no judge read: {named}. Brief the judge with `Last judged: {args[1]}`;"
                  f" or, for a gap the approval listed, merge {args[1]} as approved, each such fix going as the Filing bar of worker.md says.")
        else:
            kept = keep(change, "approve", git(root, "rev-parse", "HEAD").stdout.strip(), since=args[1])
            print(f"merge\nThe fix changes only documents, fixtures and the version, so the approval holds.{kept}")
        return 0
    usage_parser.refuse_call(__doc__, wrong_call(args))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
