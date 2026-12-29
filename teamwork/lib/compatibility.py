"""What lets versions of teamwork share one repository's records: the format of the store, which version reads and writes it, how each format moves to the next,
and the forms an older version left in a url or a record. The rest of the plugin asks here and knows no version.

Each ref of the store carries its format in the file MARK of its own tree, so the one swap that writes the ref changes its records and its format together; a tree
with no MARK is of format 1. A version reads and writes every format in FORMATS and refuses a later one, whose records it could misread.

A new field needs no format, since a write keeps each field it does not know. Any other change of form adds a `Format`, its `version` the one the change also sets
in `plugin.json`, its `move` a function of (the ref's name, {path: text}) that gives the files in the new form and leaves those it was given as they are.
`store.Ref` runs it: a read shows the moved files and writes nothing, and the first write puts the move and itself in by one swap."""
import re
import shlex
import typing

import model
import shell

MARK = ".format"  # no scope opens with `.`, so no task's folder takes the name
UNREADABLE = "\udcff"  # written as a byte that is no UTF-8, on which each version that knows no format stops before it writes
NAME, GIT = shell.STORE
MOVER = "0.45.275"  # the last version that moves the records of one before 0.45.208


class OtherVersion(Exception):
    """Records that only another version of teamwork reads. It is no LookupError, which many a caller takes for a folder with no records, so every call and hook says it."""


class Format(typing.NamedTuple):
    number: int
    version: str  # the first that reads and writes it
    move: typing.Callable | None  # from the format before it


FORMATS = [Format(1, "0.45.208", None)]


# --- the format of a ref


def format_of(ref, mark):
    """The number of REF's format by MARK, the text of its format file or None where it has none; OtherVersion for a later one than this version knows."""
    number, version = (mark or "1 -").split()[:2]
    if int(number) > FORMATS[-1].number:
        raise OtherVersion(f"{ref} is in format {number}, which teamwork {version} and later read, and this teamwork reads up to format {FORMATS[-1].number}: "
                           f"update the plugin to {version} or later, then run this again")
    return int(number)


def newest(mark):
    """Whether MARK, as `format_of` takes it, names the newest format this version knows, whose paths it finds in a tree as it is."""
    return int((mark or "1").split()[0]) == FORMATS[-1].number


def opened(ref, files):
    """(the FILES of REF in the newest format, whether they were in an older one); OtherVersion as `format_of` raises it."""
    files = dict(files)
    steps = FORMATS[format_of(ref, files.pop(MARK, None)):]
    for step in steps:
        files = step.move(ref, files)
    return files, bool(steps)


def moved(held, files):
    """{path: its text, None for one that goes} of what a commit changes to turn the tree HELD into FILES in the newest format."""
    newest = FORMATS[-1]
    return {**{path: None for path in held if path not in files}, **{path: text for path, text in files.items() if held.get(path) != text},
            MARK: f"{newest.number} {newest.version} {UNREADABLE}\n"}


def way_back(folder, ref, before):
    """What a move prints and its commit keeps: the command that brings the commit BEFORE it back to REF of the store FOLDER, or removes a REF the move made, first
    keeping all written since under a ref named by the newest commit, so each run keeps what it takes back; a write that comes between its steps stops it."""
    git = f"git --git-dir={shlex.quote(str(folder))}"
    return (f"{ref} is now in format {FORMATS[-1].number}, which a teamwork before {FORMATS[-1].version} cannot read; to go back to one, run "
            f"`tip=$({git} rev-parse {ref}) && {git} update-ref {ref}-backup/$tip $tip && {git} update-ref {f'{ref} {before}' if before else f'-d {ref}'} $tip`, "
            f"which takes back every write since the move and keeps them under {ref}-backup/")


def codec(path):
    """The `errors` by which the file PATH of a ref is read and written."""
    return "surrogateescape" if path == MARK else "strict"


# --- what an older version left


def refuse_older(common):
    """Raises OtherVersion where the repository at COMMON still holds what an older teamwork wrote, since an empty board beside it would look like lost work."""
    changes = (common.parent / ".teamwork" if common.name == ".git" else common / NAME) / "changes"
    if changes.is_dir() or shell.run(["git", f"--git-dir={common}", "for-each-ref", "--count=1", model.REF], capture_output=True, check=True).stdout:
        raise OtherVersion(f"an older teamwork keeps this repository's records in {model.REF} and {changes}; run `use-board.py status` once with teamwork {MOVER}, "
                           f"tag teamwork-v{MOVER}, which moves them into {common / NAME}, then this again; nothing changed")


def repository(folder):
    """The git common dir, as text, whose records a url names by FOLDER, the part before the ref: the store, or in an older url the git common dir itself."""
    return folder.removesuffix(f"/{NAME}/{GIT}")


def older_change(common, text):
    """The number, as text, of the change of the repository at COMMON that TEXT names by an older url, the file of its record; None for any other text."""
    place = f"file://{common.parent / '.teamwork' if common.name == '.git' else common / NAME}/changes/"
    found = re.fullmatch(rf"{re.escape(place)}([0-9]+)\.json", text)
    return found and found[1]


def change_record(entry):
    """The change record ENTRY with what one older than 2026-12-02 lacks, its verdicts."""
    return {"verdicts": [], **entry}
