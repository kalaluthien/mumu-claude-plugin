"""What every command needs from the machine: an argv parser that answers a call it cannot read as `.github/script-template.py` says, the one `--repository <folder>`
flag, an outside tool run with a time limit, the folders of a repository and of Claude's config, the signal file a team write touches, the time now,
and the heartbeat's limits from the environment. Importing it replaces the traceback of an uncaught exception by one line naming its cause."""
import argparse
import contextlib
import functools
import json
import keyword
import os
import pathlib
import re
import shutil
import signal
import subprocess
import sys
import time

import model
import own_time
import policy

FLAG = "--repository"
WORKTREE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*")
WORKTREES = pathlib.PurePath(".claude") / "worktrees"
STORE = ("teamwork", "store.git")  # lib/store.py keeps every record in `<git common dir>/<first>/<second>`
INSTALL = {"herdr": "https://herdr.dev"}
entered = None  # the folder `--repository` moved into, so a missing relative file can say where it was looked for
asked = None  # the verb of the call, whose lines alone its help and its refusal print
ceiling = None  # seconds no tool call outlasts, set by a caller whose host kills it sooner than the tool's own limit


def report_failure(kind, error, _trace):
    """One line naming the cause of an exception no script caught, in place of a traceback."""
    said = getattr(error, "stderr", None) or ""  # a failed command's own words are the cause
    print(f"{pathlib.Path(sys.argv[0]).name}: {kind.__name__}: {' '.join(f'{error} {said}'.split())}", file=sys.stderr)


sys.excepthook = report_failure  # every script imports this module before it can fail


# --- argv


def parser(doc, **options):
    """An ArgumentParser that prints DOC on stderr and exits 2 on a call it cannot read, instead of argparse's own usage line."""
    made = argparse.ArgumentParser(add_help=False, **options)
    made.error = lambda message: refuse(doc, f"{made.prog}: {message}")
    return made


SPEC = re.compile(r"(--[a-z-]+|<[a-z-]+>)(=[^ ]*|\?|\.\.\.|\+)?")
PLUGIN = pathlib.Path(__file__).resolve().parents[1]
USAGE = re.compile(r"^(usage: \S+ ([a-z][a-z-]*)\b.*)$", re.M)
OPTION, PLACE = r"--[a-z][a-z-]*", r"<[a-z][a-z -]*>"
CODE = re.compile(r"`[^`]+`")
SENTENCE = re.compile(r"(?<=\.) (?=[A-Z`])")


def other_command(verb):
    """The command of this plugin whose usage offers VERB, so a call of the wrong command is told the right one."""
    for path in [*PLUGIN.glob("skills/*/scripts/*.py"), *PLUGIN.glob("hooks/*.py")]:
        if re.search(rf"^usage: {re.escape(path.name)} {re.escape(verb)}\b", path.read_text(), re.M):
            return path.name
    return None


# every value a command reads from policy, so a policy file that lacks one stops a command before it acts, not halfway
POLICY = ("TIERS", "CLEAR_TIERS", "MANAGER", "PRICES", "COMPACT_WINDOW", "LIVE_WORKERS", "QUEUE", "UNEVEN", "LOOK", "JOIN", "KEPT_SECONDS", "LIMITS", "WEEK_BOUND", "WEEK", "FORECAST", "MACHINE", "PACE", "RETURN_DAYS", "HELD_DAYS", "BATCHED", "WHOLE_MACHINE", "TURN_NICE", "TURN_SECONDS", "RUNNER_PLACES", "RUNNER_NICE", "CHECK_SECONDS", "CHECK_MEMORY", "MEND_SECONDS", "LIVE_RUNS", "WHOLE_CHECK", "CRITERIA", "SAME_FAILS", "FIX_VERDICTS",
          "TITLE_CHARS", "SENTENCE_WORDS", "SENTENCE_MIN_WORDS", "SENTENCE_BREAKS", "STEERING_WORDS", "EARLIER_DECISIONS", "CLAIMS", "GO_ON", "OWNER")


def require_values():
    """Exits 1 naming each value of POLICY that lib/policy.py lacks. A command that cannot work without them calls it as it loads, before its usage text takes one in."""
    if lost := [name for name in POLICY if not hasattr(policy, name)]:
        sys.exit(f"{pathlib.Path(sys.argv[0]).name}: lib/policy.py holds no {', '.join(lost)}: add each, since the commands read it")


def command(doc, verbs, args=None, types=None):
    """Runs the verb ARGS name, its words parsed once by its spec into the values its function takes, and exits with what that returns.
    VERBS maps each verb, or None for a command with no verb, to `(function, spec)`; a spec word is `<name>` one word, `<name>?` one or none,
    `<name>...` any, `<name>+` one or more, `--flag` a switch, `--flag=` one value, `--flag=!` one required, `--flag=*` any count, `--flag=a|b` one of these (`--flag=a` the one),
    `--flag=?` a value or none. TYPES maps a name to the parser of its value, whose ValueError or LookupError refuses the call naming the word.
    `--repository <folder>` is read first as `enter` says, and a call on teamwork's own store is refused before any verb runs. `--help` prints what DOC says `about` the verb before it. A call it cannot read prints the reason and the same on stderr, exit 2; a verb another
    command offers names that command; a `model.Refused` exits 2 and an OSError or LookupError 1, each in one line."""
    args = sys.argv[1:] if args is None else args
    global asked
    place = 0
    while args[place:] and args[place].partition("=")[0] == FLAG:
        place += 1 + (args[place] == FLAG)
    asked = args[place] if args[place:] and args[place] in verbs else None
    if {"-h", "--help"} & set(args[:args.index("--")] if "--" in args else args):
        print(about(doc, asked))
        sys.exit(0)
    prog = pathlib.Path(sys.argv[0]).name
    cut = args.index("--") if "--" in args else len(args)  # what follows is another command's, its `--repository` and `--help` too
    args = enter(args[:cut], doc) + args[cut:]
    if None not in verbs and args and not args[0].startswith("-") and args[0] not in verbs:
        elsewhere = other_command(args[0])
        refuse(doc, f"{prog}: {args[0]}: " + (f"a verb of {elsewhere}, not of {prog}" if elsewhere else f"no verb; one of {', '.join(verbs)}"))

    def typed(name, parse):
        def read(text):
            try:
                return parse(text)
            except (ValueError, LookupError) as e:
                raise argparse.ArgumentTypeError(f"{text!r}: {e}") from e
        read.__name__ = name
        return read

    made = parser(doc, prog=prog, allow_abbrev=False)
    each = {None: made} if None in verbs else {}
    if None not in verbs:
        chosen = made.add_subparsers(dest="verb", required=True)
        each = {verb: chosen.add_parser(verb, add_help=False, allow_abbrev=False) for verb in verbs}
    for verb, (function, spec) in verbs.items():
        given = each[verb]
        given.error = made.error
        given.set_defaults(function=function)
        for found in SPEC.finditer(spec):
            word, form = found.group(1), found.group(2) or ""
            name = word.strip("<>-").replace("-", "_")
            keywords = {"type": typed(name, types[name])} if name in (types or {}) else {}
            keywords |= {} if word.startswith("<") else {"dest": name + "_" * keyword.iskeyword(name)}
            if word.startswith("<"):
                given.add_argument(name, nargs={"?": "?", "...": "*", "+": "+"}.get(form), **keywords)
            elif not form:
                given.add_argument(word, action="store_true")
            elif form == "=*":
                given.add_argument(word, action="append", default=[], **keywords)
            elif form == "=?":
                given.add_argument(word, nargs="?", const="", **keywords)
            else:
                choices = form[1:].split("|") if form not in ("=", "=!") else None
                given.add_argument(word, required=form == "=!", choices=choices, **keywords)
    options = made.parse_args(args)
    try:
        if (common := common_folder()) is not None:
            refuse_store(common)
        sys.exit(options.function(options))
    except model.Refused as e:
        print(f"{prog}: {e}", file=sys.stderr)
        sys.exit(2)
    except (OSError, LookupError, subprocess.CalledProcessError) as e:
        if entered and isinstance(e, FileNotFoundError) and isinstance(e.filename, str) and not os.path.isabs(e.filename):
            sys.exit(f"{prog}: {e}; looked for {os.path.join(entered, e.filename)}, since a relative file resolves from {FLAG} {entered}")
        sys.exit(f"{prog}: {e}")


def about(doc, verb):
    """What the help DOC says of VERB: its first paragraph, the usage lines of VERB, and each later sentence on it; all of DOC for no VERB or one with no usage line.
    A sentence is on the verbs whose usage has the option or `<word>` it opens with; else on those it names as code, `` `merge` `` or `` `merge <change>` ``; else on those whose usage
    has an option it names; any other on those of the sentence before, and on every verb when none came before. So write a line that names its verb, and no text is kept twice."""
    usage = USAGE.findall(doc)
    if verb not in {name for _, name in usage}:
        return doc
    first, _, rest = doc.partition("\n\n")
    options = {name: set() for _, name in usage}
    for line, name in usage:
        options[name] |= set(re.findall(f"{OPTION}|{PLACE}", line))
    kept, on = [], set(options)
    for sentence in SENTENCE.split(" ".join(re.sub(r"^usage: .*$", "", rest, flags=re.M).split())):
        def having(words):
            return {name for name in options if options[name] & set(words)}
        opening = re.findall(rf"^`({OPTION}|{PLACE})", sentence)
        named = {name for name in options if re.search(rf"`{re.escape(name)}[ `]", sentence)}
        on = having(opening) or named or having(re.findall(OPTION, " ".join(CODE.findall(sentence)))) or on
        kept += [sentence] if verb in on else []
    return "\n".join([first, "", *(line for line, name in usage if name == verb), "", *kept])


def refuse(doc, reason=None):
    if reason:  # the docstring alone hides which argument was missing or wrong
        print("".join(letter if letter.isprintable() else repr(letter)[1:-1] for letter in reason), file=sys.stderr)  # an argument holding a newline must not cut the line
    print(about(doc, asked), file=sys.stderr)
    sys.exit(2)


def enter(args, doc):
    """ARGS without `--repository <folder>` or `--repository=<folder>`, the process moved into that folder, so every git call below it acts on that checkout, main or worktree, and
    a relative path among the other arguments (`--body`, `--text`, a body file) is read from that folder; ARGS as they were with no flag. A call with the flag twice or with no folder is refused as a call DOC cannot read, a
    folder in no git repository, or in one git cannot read, with one line, each on stderr with exit 2."""
    at = [index for index, word in enumerate(args) if word == FLAG or word.startswith(FLAG + "=")]
    if not at:
        return args
    joined = "=" in args[at[0]]
    folder = args[at[0]].partition("=")[2] if joined else "".join(args[at[0] + 1:at[0] + 2])
    if len(at) > 1:
        refuse(doc, f"{FLAG}: given twice")
    if not folder or folder.startswith("-"):
        refuse(doc, f"{FLAG}: names no folder{f', but {folder}' if folder else ''}")
    try:
        os.chdir(folder)
    except OSError as e:
        print(f"{FLAG}: {folder}: {e.strerror}", file=sys.stderr)
        sys.exit(2)
    global entered
    entered = os.getcwd()
    if common_folder() is None:
        print(f"{FLAG}: {folder} is in " + (f"a repository git cannot read: {why}" if (why := broken_repository()) else "no git repository."), file=sys.stderr)
        sys.exit(2)
    return args[:at[0]] + args[at[0] + 1 + (not joined):]


# --- outside tools


class NoAnswer(RuntimeError):
    """A call stopped at its limit, which may have done part of what it was asked."""


def run(argv, extra=0, whole=False, looked=lambda clock: None, **options):
    """subprocess.run of ARGV, stopped at its tool's limit plus EXTRA seconds, the wait the call itself asks of the tool, by a NoAnswer naming the call and the limit.
    WHOLE stops every process below it too, for a script that starts only what it waits on; a tool such as herdr may start a server that must live on. Such a script's limit counts its own time,
    and LOOKED is told its clock."""
    # git and gh move whole repositories over the network
    # kept TEAMWORK_TOOL_TIMEOUT as a seam: a replay waits seconds on a stand-in that never answers
    seconds = float(os.environ.get("TEAMWORK_TOOL_TIMEOUT") or (300 if pathlib.Path(str(argv[0])).name in ("git", "gh") else 20)) + extra
    seconds = min(seconds, ceiling or seconds)
    if options.pop("capture_output", False):
        options["stdout"] = options["stderr"] = subprocess.PIPE
    sent, check = options.pop("input", None), options.pop("check", False)
    if sent is not None:
        options["stdin"] = subprocess.PIPE
    with subprocess.Popen(argv, **options) as process:
        try:
            out, err = own_time.finish(process, seconds, sent, looked=looked) if whole else process.communicate(sent, timeout=seconds)
        except subprocess.TimeoutExpired as e:
            ended = f", so it and the {stop_all(process)} processes below it were ended: {e.clock.told()}" if whole else stop(process) or ""
            raise NoAnswer(f"{' '.join(str(word) for word in argv[:3])}: no answer within {seconds:g}s{ended}; check the state it acts on before you retry") from e
    done = subprocess.CompletedProcess(argv, process.returncode, out, err)
    if check:
        done.check_returncode()
    return done


def stop(process):
    """Ends PROCESS by SIGTERM first, on which git removes its lock files, and by SIGKILL when it stays."""
    process.terminate()
    try:
        process.wait(5)
    except subprocess.TimeoutExpired:
        process.kill()


@contextlib.contextmanager
def stoppable():
    """Inside, a signal that asks this process to stop ends all below it first, whatever line it lands on, then raises SystemExit with 128 and its number."""
    def end(number, _frame):
        for each in before:  # `uv run` forwards a copy of the signal, which would else cut the ending short
            signal.signal(each, lambda *_: None)
        stop_all()
        sys.exit(128 + number)
    before = {}
    try:
        for number in (signal.SIGTERM, signal.SIGHUP, signal.SIGINT):
            if signal.getsignal(number) != signal.SIG_IGN:  # one the caller ignores, as a shell does for its background job, stays so
                before[number] = signal.signal(number, end)
        yield
    finally:
        for number, handler in before.items():
            if signal.getsignal(number) is end:  # once stopped, this process only leaves
                signal.signal(number, handler)


def stop_all(process=None):
    """Ends PROCESS and all below it as `stop` ends one, with what they start while they end; how many were below it. With no PROCESS it ends all below this one."""
    found = [process.pid] if process else below([os.getpid()])
    try:
        pause_all(found)
        for pid in found:
            send(pid, signal.SIGTERM)
            send(pid, signal.SIGCONT)
        end = time.monotonic() + 5
        while time.monotonic() < end and any(pid in found and state[0] != "Z" for pid, _, state in processes()):
            time.sleep(0.05)
            found += below(found)  # now, since one whose parent ends first is no longer below it
        pause_all(found)
    finally:  # a failed ps must leave none of them paused
        for pid in found:
            send(pid, signal.SIGKILL)
    return len(found) - 1


def pause_all(found):
    """Pauses FOUND and all below it, which it adds to FOUND, each once found, so none starts another or leaves the tree meanwhile."""
    new = found
    while new:
        for pid in new:
            send(pid, signal.SIGSTOP)
        new = below(found)
        found += new


def processes():
    """Every process of this machine as its id, its parent's and its state, one opening with `Z` having ended."""
    rows = [line.split() for line in run(["ps", "-A", "-o", "pid=,ppid=,stat="], capture_output=True, text=True, check=True, start_new_session=True).stdout.splitlines()]  # out of reach of a signal to the group
    return [(int(pid), int(parent), state) for pid, parent, state in rows]


def below(found):
    """The running processes that one of FOUND started, less those in FOUND."""
    return [pid for pid, parent, state in processes() if parent in found and pid not in found and state[0] != "Z"]


def send(pid, number):
    """Whether the signal NUMBER reached PID, which may have ended or run as another user."""
    try:
        os.kill(pid, number)
    except (ProcessLookupError, PermissionError):
        return False
    return True


def alive(pid):
    """Whether PID runs, also as a process this one may not signal."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def run_json(*argv):
    """The command's parsed JSON output, or None when it fails or is missing, such as a tool outside the host it needs; a RuntimeError when it hangs."""
    try:
        process = run(argv, capture_output=True, text=True)
        return json.loads(process.stdout) if process.returncode == 0 and process.stdout.strip() else None
    except (OSError, ValueError):
        return None


def missing(name):
    """The line that tells a person to install NAME when it is not on PATH, else None."""
    return None if shutil.which(name) else f"`{name}` is not installed: install it from {INSTALL[name]}"


# --- folders


def common_folder():
    """The git common folder of the current folder's repository; None outside one, or with no git."""
    try:
        return asked_common_folder(os.getcwd())
    except FileNotFoundError:  # the current folder was removed
        return None


@functools.cache  # one script call asks several times, and each git start costs milliseconds
def asked_common_folder(here):
    try:
        done = run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], cwd=here, capture_output=True, text=True)
    except OSError:
        return None
    return pathlib.Path(done.stdout.strip()) if done.returncode == 0 and done.stdout.strip() else None


def broken_repository():
    """Why git cannot read the repository the current folder lies in, as with a broken `config`, which `common_folder` answers like none; else None, also in a folder
    that was removed or below an empty `.git`. It raises nothing, since its callers are saying what failed already."""
    try:
        here = pathlib.Path.cwd()
    except OSError:
        return None
    try:
        if common_folder() or not any(place.is_symlink() or place.is_file() or place.is_dir() and any(place.iterdir()) for place in (folder / ".git" for folder in (here, *here.parents))):
            return None
        return " ".join(run(["git", "rev-parse", "--git-common-dir"], capture_output=True, text=True).stderr.split()) or "git cannot read the repository here"
    except (OSError, NoAnswer) as e:  # no permission to look, or no git to ask
        return str(e)


@functools.cache
def refuse_store(common):
    """Refuses the git folder COMMON when it is teamwork's store, a draft or a copy of it, which git takes for a repository."""
    name, git = STORE
    if common.name == ".git":
        return
    owner = common.parent.parent
    if common.parent.name == name and common.name.startswith(git) and (owner / "HEAD").is_file():  # its place tells it before its first ref too
        raise model.Refused(f"{common} is where teamwork keeps its records, not a repository: name the repository, {owner.parent if owner.name == '.git' else owner}")
    refs = run(["git", f"--git-dir={common}", "for-each-ref", "--format=%(refname)"], capture_output=True, text=True).stdout.split()
    alone = refs and all(ref.startswith(f"refs/{name}-") for ref in refs) and not (common / "description").exists()  # a store is made with no template of git's
    if alone or f"refs/{name}-changes" in refs:  # a bare repository an older teamwork wrote has its own refs beside the board's, and never that one
        raise model.Refused(f"{common} is a copy of a teamwork store, not a repository: name the repository whose records you want")


def main_checkout():
    """The main checkout of the current folder's repository, the same from any of its worktrees; None outside one."""
    common = common_folder()
    return common.parent if common else None


def worktrees():
    """The folder `<main checkout>/.claude/worktrees` that holds every worktree; None outside a repository."""
    root = main_checkout()
    return root / WORKTREES if root else None


def worktree(name):
    """The path `<main checkout>/.claude/worktrees/<NAME>`; ValueError for a NAME that is not one segment of letters, digits and `-` opening with a letter or digit, or whose
    path is itself a link, which a removal would follow to another folder; LookupError outside a repository."""
    folder = worktrees()
    if folder is None:
        raise LookupError("run it inside the repository")
    if not WORKTREE_NAME.fullmatch(name):
        raise ValueError(f"{name!r} is no worktree name: use one word of letters, digits and `-`, as `<task>-worker`")
    path = folder / name
    if path.is_symlink():
        raise ValueError(f"{name!r} is a link in {folder}, not a worktree")
    return path


def config_folder():
    """The Claude config folder: CLAUDE_CONFIG_DIR, else ~/.claude."""
    return pathlib.Path(os.environ.get("CLAUDE_CONFIG_DIR") or pathlib.Path.home() / ".claude")


# --- the team's change signal, in teamwork's own folder of the repository, so a write wakes only its own repository's readers


@functools.cache
def signal_file():
    """The signal file of the current folder's repository, found once, since a process stays in one repository; None outside one."""
    common = common_folder()
    return common and common / "teamwork" / "tasks-changed"


def touch():
    """Marks a change, which the task pane and the heartbeat wait on; nothing outside a repository, which has no reader to wake."""
    path = signal_file()
    if path is not None and path.parent.is_dir():
        path.touch()


def signal_stamp():
    """When the signal file last changed, in nanoseconds; 0 when it is missing or outside a repository."""
    try:
        return signal_file().stat().st_mtime_ns
    except (AttributeError, OSError):
        return 0


# --- time


def stamp(seconds=None):
    """SECONDS since the epoch, else now, as the board stamps its records."""
    return model.stamp(time.time() if seconds is None else seconds)


def limits():
    """The heartbeat's limits, each `TEAMWORK_<NAME>_SECONDS` when set, else its default in `policy.LIMITS`."""
    return {name: float(os.environ.get(f"TEAMWORK_{name.upper()}_SECONDS", default)) for name, default in policy.LIMITS.items()}
