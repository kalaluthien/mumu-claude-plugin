"""The landing port: worktrees and branches of workers, and the changes a worker proposes for its base, each a record `<n>.json` of the store's ref
`refs/teamwork-changes` holding its title, body, branch and base, each judge verdict by the head it judged, and once merged the head it took. A merge squashes
that head onto the base, pushes it to `origin` first when there is one, then moves the local base; `.github/plan-release.py` and `.github/check-merge.py`,
when the merge commit tracks them, release and check it. Merges started together land in turn, each by a ticket in the data folder QUEUE. Merged GitHub pull requests count as merged changes for cleanup."""
import contextlib
import fnmatch
import functools
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.parse

import agent
import compatibility
import model
import own_time
import policy
import rules
import shell
import store
import turns

RELEASE_HOOK, CHECK_HOOK = ".github/plan-release.py", ".github/check-merge.py"
# kept TEAMWORK_CHECK_SECONDS as a seam: a replay waits seconds on a merge that outlasts its turn
CHECK_SECONDS = float(os.environ.get("TEAMWORK_CHECK_SECONDS") or 3600)  # a repository's whole check takes far longer than a git call
RELEASE_SECONDS = 280
QUEUE = "landing-queue"
FAULTS = "landing-faults"  # the runners the queue found failing on the base itself, and the change that mends them
UNCHECKED = "landing-unchecked"  # by base, the commit a whole check last covered, kept once CHECK_HOOK let a merge land with its check behind it
MOVES = "landing-moves"  # the line of the merges about to move a base, which none does beside another
ROUNDS = 2  # checks a merge runs in vain, for what landed meanwhile, before it lets none pass it
BEHIND = "behind"  # CHECK_HOOK's one answer that lets a merge land first
FAILED = re.compile(r"fixture (.+?): (?:exit [0-9]+, )?")  # how CHECK_HOOK names a runner that failed, its failed cases there or indented beneath
CASE = re.compile(r"(?:fail|FAIL) ([^\s:][^:]*)|option (.+?)(?= gave | was refused| read nothing|: takes |$)")  # an option line's case is the whole call, since one script takes many
MERGE_LINE = "Teamwork-Merge:"  # the last line of a merge's commit, `<change> <head squashed> <sha asked for>` after it
WORKER_BRANCH = re.compile(r"-worker(-[A-Za-z0-9]+)?$")  # only such a branch is deleted on `origin`; another may be somebody's live branch
TAKEN = re.compile(rf"{re.escape(model.SCHEME)}://(?P<store>\S+)/{store.CHANGES}/(?P<number>\d{{1,18}}) (?P<sha>[0-9a-f]{{7,64}}) (?P<paths>\S.*)")
UNJUDGED = ("*.md", "fixtures/*", "*/fixtures/*")  # what a fix of a listed gap may change with no judge reading it
PLUGIN_FILE = ".claude-plugin/plugin.json"
MANIFEST = f"*/{PLUGIN_FILE}"
VERSION = re.compile(rb'("version"\s*:\s*")[^"\\]*(")')


def git(*argv, cwd=None, stdin=None, errors=None, env=None):
    return shell.run(["git", *argv], cwd=cwd, input=stdin, capture_output=True, text=True, errors=errors, env=env)


def shown(*argv, cwd=None):
    """`git` for a command that moves a ref or a checkout: a hung one may have moved it already, so its caller reads what holds."""
    try:
        return git(*argv, cwd=cwd, errors="backslashreplace")
    except shell.NoAnswer as e:
        return subprocess.CompletedProcess(argv, 124, "", str(e))


def tip(ref, cwd=None):
    return model.Sha.parse(git("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", cwd=cwd).stdout.strip())


def holds(ancestor, ref, cwd=None):
    return not git("merge-base", "--is-ancestor", ancestor, ref, cwd=cwd).returncode


# --- change records


LEDGER = store.Ref(store.CHANGES)


def path_of(number):
    return f"{number}.json"


def read(number):
    path = path_of(number)
    try:
        entry = json.loads(LEDGER.read(path))
        if not isinstance(entry["title"], str) or entry["number"] != number:
            raise ValueError("wrong title or number")
        return compatibility.change_record(entry)
    except Exception as e:  # whatever a hand-edited record raises, the cause to name is that record
        raise LookupError(f"cannot read {store.CHANGES}:{path}: {e!r}") from e


def numbers():
    LEDGER.view()
    return sorted(int(path.removesuffix(".json")) for path in {*LEDGER.files, *(LEDGER.pending or ())})


def records(skip=False):
    """Every change record, oldest first; None outside a repository. SKIP leaves out one that cannot be read, for a read a monitor polls."""
    if shell.common_folder() is None:
        return None
    found = []
    for number in numbers():
        try:
            found.append(read(number))
        except LookupError as e:
            if not skip:
                raise
            print(f"landing: left out, {e}", file=sys.stderr)
    return found


def is_record(number):
    return shell.common_folder() is not None and int(number) in numbers()


def record(number):
    if not is_record(number):
        raise LookupError(f"no change {number} in this repository")
    return read(int(number))


def base_of(number):
    """The base branch of change NUMBER, a record here or else a GitHub pull request, so one call serves either landing; LookupError for neither."""
    try:
        return record(number)["base"]
    except LookupError:
        if pull := gh("view", str(number), fields="baseRefName"):
            return pull["baseRefName"]
        raise LookupError(f"no change {number} in this repository, and no pull request {number} on GitHub")


def url(entry):
    return f"{model.SCHEME}://{urllib.parse.quote(str(LEDGER.folder))}/{store.CHANGES}/{entry['number']}"


def number_of(text):
    """The change number TEXT names, given alone or by this repository's url of it, an older teamwork's included; ValueError for any other text."""
    common = shell.common_folder()
    if common:
        text = compatibility.older_change(common, text) or text.removeprefix(f"{model.SCHEME}://{urllib.parse.quote(str(common / store.NAME / store.GIT))}/{store.CHANGES}/")
    if not re.fullmatch(r"[0-9]{1,18}", text):
        raise ValueError("is no change's number, nor its url in this repository")
    return int(text)


def save(number, update):
    """Writes change NUMBER, the next free one for None, as UPDATE makes it of the newest record (None for a new one), as one commit signed by the writing
    session's name, run again when another write came first, so none is lost; the record written."""
    def change():
        found = numbers()
        at = number or max(found, default=0) + 1
        entry = {**update(read(at) if at in found else None), "number": at, "updatedAt": shell.stamp()}
        LEDGER.stage(path_of(at), json.dumps(entry))
        return entry
    LEDGER.author = agent.writer().name
    return LEDGER.write(change)


def find(tasks):
    """The url of each open change citing one of TASKS."""
    found = records()
    if found is None:
        raise LookupError("run it inside the repository")
    return [url(entry) for entry in found if entry["state"] == "OPEN" and rules.cited(entry) & set(tasks)]


def by_task():
    """{task number: the changes citing it}."""
    found = {}
    for entry in records(skip=True) or []:
        for number in rules.cited(entry):
            found.setdefault(number, []).append(entry)
    return found


def committed(name):
    """The task numbers cited by the subjects of the commits not on the main checkout's branch, on any branch NAME owns."""
    main = shell.main_checkout()
    owned = [ref for ref in git("for-each-ref", "--format=%(refname)", "refs/heads", cwd=main).stdout.split() if model.owns(name, ref)]
    return {int(number) for number in rules.SUBJECT_CITES.findall(git("log", "--format=%s", *owned, "--not", "HEAD", cwd=main).stdout)} if owned else set()


def conflicts(number):
    """Whether the change cannot merge cleanly into its base now; None when its branch or base is gone."""
    entry = record(number)
    head, base = tip(f"refs/heads/{entry['headRefName']}"), tip(f"refs/heads/{entry['base']}")
    return None if not head or not base else not merged_tree(base, head)[0]


def merged(one, other, *options):
    """(git's tree of OTHER merged into ONE, None when it cannot merge them; the files that conflict, a renamed one by its new name; whether nothing conflicts, which files alone do not say)."""
    # from the root, since git names files from the folder it runs in; `--quiet` calls some conflicts clean
    made = git("merge-tree", "--write-tree", "--no-messages", "--name-only", "-z", *options, one, other, cwd=shell.main_checkout(), errors="surrogateescape")
    tree, *files = made.stdout.split("\0")
    return tree if made.returncode in (0, 1) else None, set(files) - {""}, not made.returncode


def left_base(base, ref, landings):
    """The commit whose diff to REF is REF's work not landed yet: the newest head in LANDINGS, `(head, merge commit)` each, whose merge REF has not taken in
    from BASE, else where REF left BASE; None for a REF that shares no commit with it."""
    fork = next(iter(forks(base, ref)), None)
    return next((head for head, merged in landings if fork and holds(head, ref) and not holds(merged, fork)), fork)


def changed_files(start, ref, tree):
    """The files REF changes since START, with those not committed yet in TREE, its worktree or None."""
    listed = [("diff", "--name-only", "--no-renames", "-z", start, *([] if tree else [ref]))] + ([("ls-files", "--others", "--exclude-standard", "-z")] if tree else [])
    return {file for argv in listed if start for file in git(*argv, cwd=tree, errors="surrogateescape").stdout.split("\0")} - {""}


@functools.cache
def files_between(start, sha):
    """The code files that differ between two commits, which never change."""
    return rules.code_files(changed_files(start, sha, None))


def unlanded():
    """Every open change with its `files`, the code files it changes itself, without those of the changes it stands on."""
    every = records(skip=True) or []
    tips = {entry["number"]: tip(f"refs/heads/{entry['headRefName']}") for entry in every if entry["state"] == "OPEN"}
    heads = {}  # each commit a change was at when it was filed, judged or read now
    for entry in every:
        if entry["state"] != "OPEN" and not entry.get("mergeOid"):  # an abandoned one's branch may be filed again as another change
            continue
        for sha in {entry.get("headRefOid"), tips.get(entry["number"]), *(kept["sha"] for kept in entry["verdicts"])} - {None}:
            heads.setdefault(sha, set()).add(entry["number"])
    found = []
    for entry in every:
        if sha := tips.get(entry["number"]):
            fork = left_base(entry["base"], sha, ())
            below = git("rev-list", f"{fork}..{sha}").stdout.split() if fork else []
            start = next((commit for commit in below if commit != sha and heads.get(commit, set()) - {entry["number"]}), fork)
            found.append({**entry, "files": files_between(start, sha) & files_between(fork, sha) if fork else set()})  # both, since a branch may have merged the base in after that head
    return found


def unfiled_conflicts(owned):
    """`(branch, base, files)` per branch in a worktree that OWNED says yes to and no open change holds, whose merge into the main checkout's branch, the base a change
    of it would take, `merge` would refuse for conflicts in FILES; none for one whose every commit landed."""
    main = shell.main_checkout()
    base, found = git("symbolic-ref", "--quiet", "--short", "HEAD", cwd=main).stdout.strip(), []
    filed = {entry["headRefName"] for entry in records(skip=True) or [] if entry["state"] == "OPEN"}
    for branch in sorted(branch for branch in worktree_branches() if base and branch != base and branch not in filed and owned(branch)):
        into, ref = f"refs/heads/{base}", f"refs/heads/{branch}"
        # a squash leaves the commits it landed in conflict with the base; asked last, since it may read GitHub
        tree, files = merged_tree(into, ref)
        if not tree and not any(holds(ref, head) for head in merged_heads([branch])):
            found.append((branch, base, files))
    return found


def worktree_branches():
    """{branch: its worktree's folder} for each worktree whose folder is there."""
    return {tree["branch"].removeprefix("refs/heads/"): tree["worktree"] for tree in listed() if "branch" in tree and os.path.isdir(tree["worktree"])}


def overlaps(base, named=()):
    """A line for BASE when the head conflicts with it, then one per other branch, in a worktree or an open change and not landed, that changes a file the
    head's branch changes or NAMED holds; a conflict is read from commits alone."""
    root = git("rev-parse", "--show-toplevel").stdout.strip()
    if not root or not tip(base):
        raise LookupError(f"no branch {base} in this repository" if root else "run it inside the repository")
    trees, landed = worktree_branches(), {}
    for entry in reversed(records(skip=True)):
        if entry["state"] == "OPEN":
            trees.setdefault(entry["headRefName"], None)
        elif entry.get("mergeOid"):
            landed.setdefault(entry["headRefName"], []).append((entry["headRefOid"], entry["mergeOid"]))
    own = git("symbolic-ref", "--quiet", "--short", "HEAD").stdout.strip()
    start = left_base(base, "HEAD", landed.get(own, ()))
    mine = changed_files(start, "HEAD", root) | {os.path.relpath(os.path.realpath(file), os.path.realpath(root)) for file in named}
    head = tip("HEAD")
    work, (lands, clash) = merged(base, head)[0], merged_tree(base, head)
    lines = [] if lands or not clash else [f"{base}: this branch conflicts with it in {', '.join(clash)}; rebase onto it"]
    for branch in sorted(set(trees) - {own, base}):
        ref = f"refs/heads/{branch}"
        if not tip(ref) or not (start := left_base(base, ref, landed.get(branch, ()))):
            continue
        shared, theirs = mine & changed_files(start, ref, trees[branch]), merged(base, ref)[0]
        # both on the base first, since commits a merge squashed would conflict with the other branch though they landed
        clash = merged(work, theirs, f"--merge-base={base}")[1] if work and theirs else set()
        said = [f"also changes {', '.join(sorted(shared))}"] * bool(shared) + [f"conflicts with this branch in {', '.join(sorted(clash))}"] * bool(clash)
        lines += [f"{branch}: {'; '.join(said)}"] if said else []
    return lines


def change(branch, title, body, writer, base=None):
    """Files BRANCH as a change into BASE, by default the main checkout's branch, or gives the open change on BRANCH a new TITLE and BODY, its earlier text and
    verdicts kept, when `rules.write_refusals` lets WRITER; its url."""
    if shell.common_folder() is None:
        raise LookupError("run it inside the repository")
    if not title.strip():
        raise LookupError("no change filed: the title is empty")
    if refusals := rules.write_refusals("change", None, {"headRefName": branch}, writer):
        raise LookupError("no change filed: " + "; ".join(refusals))
    if held := [entry["number"] for entry in records() if entry["state"] == "OPEN" and entry["headRefName"] == branch]:
        with store.alone(store.data_folder(QUEUE)):  # no merge takes its ticket between the look at the queue and the write
            entry = save(held[0], lambda now: retold(opened(held[0], now), title, body, writer, base))
        tell_held_back(held[0], entry["base"])
        return url(entry)
    base = base or git("symbolic-ref", "--short", "HEAD", cwd=shell.main_checkout()).stdout.strip()
    for name in (branch, base):
        if not tip(f"refs/heads/{name}"):
            raise LookupError(f"no branch {name} in this repository")
    if done := [entry["number"] for entry in records() if entry.get("mergeOid") and (entry["headRefName"], entry["base"]) == (branch, base) and entry["headRefOid"] == tip(f"refs/heads/{branch}")]:
        raise LookupError(f"change {done[-1]} merged all of {branch} into {base}, and a merged change keeps its text; commit before you file another")

    def filed(_):
        if held := [entry["number"] for entry in records() if entry["state"] == "OPEN" and entry["headRefName"] == branch]:
            raise LookupError(f"change {held[0]} was filed on {branch} meanwhile, and a branch holds one open change")
        return {"title": title, "body": body, "headRefName": branch, "base": base, "state": "OPEN", "verdicts": [], "createdAt": shell.stamp(), "filedOid": filed_head(branch)}
    entry = save(None, filed)
    tell_held_back(entry["number"], base)
    return url(entry)


def retold(entry, title, body, writer, base):
    """The open change ENTRY with TITLE and BODY as its text, the earlier one kept in `texts`; LookupError when that is no change of text or its merge has begun."""
    number, branch = entry["number"], entry["headRefName"]
    if (title, body) == (entry["title"], entry["body"]):
        raise LookupError(f"change {number} is open on {branch} with this text, and a branch holds one open change: push to it, or merge or abandon it first")
    if not tip(f"refs/heads/{entry['base']}"):
        raise LookupError(f"change {number} keeps its text, since its base {entry['base']} is gone; abandon it, then file {branch} again into a branch that is there")
    if base and base != entry["base"]:
        raise LookupError(f"change {number} is open on {branch} into {entry['base']}, not {base}; abandon it to file one into {base}")
    if number in [ticket["change"] for ticket in tickets()]:  # the merge may have written the old text into its commit already
        raise LookupError(f"change {number} keeps its text, since its merge is under way; stop that merge first")
    if earlier := earlier_landing(number, entry):  # a merge killed before it wrote the record
        raise LookupError(f"change {number} keeps its text, since {entry['base']} already holds it as {earlier[0][:9]}; merge it again to record that")
    old = {"title": entry["title"], "body": entry["body"], "until": shell.stamp(), "by": writer.name}
    return {**entry, "title": title, "body": body, "texts": [*entry.get("texts", []), old]}


def opened(number, entry=None):
    entry = entry or record(number)
    if entry["state"] != "OPEN":
        raise LookupError(f"change {number} is closed")
    return entry


def abandon(number, reason, writer):
    """Closes the open change NUMBER unmerged, its REASON kept, when `rules.write_refusals` lets WRITER; its url."""
    entry = opened(number)
    refusals = rules.write_refusals("abandon", number, entry, writer) + ([] if reason.strip() else ["an abandon names its reason"])
    if refusals:
        raise LookupError(f"change {number} stays open: " + "; ".join(refusals))
    return url(save(number, lambda now: {**opened(number, now), "state": "CLOSED", "headRefOid": tip(f"refs/heads/{entry['headRefName']}"), "reason": reason.strip(),
                                         "closedAt": shell.stamp()}))


def accept(number, said, writer):
    """Keeps on the merged change NUMBER, which no judge approved, the owner's words SAID that it stands, when `rules.write_refusals` lets WRITER; its url."""
    entry = record(number)
    if not entry.get("mergedAt") or approved_once(entry):
        raise LookupError(f"change {number} is no merge without an approve verdict, so there is nothing to accept")
    quoted = rules.quoted(said)
    if refusals := rules.write_refusals("accept", number, {**entry, "text": quoted}, writer):
        raise LookupError(f"change {number} stays unaccepted: " + "; ".join(refusals))
    return url(save(number, lambda now: {**now, "accepted": {"said": said.strip(), "by": writer.name, "at": shell.stamp()}}))


# --- verdicts


def forks(base, head):
    return git("merge-base", "--all", base, head).stdout.split()


def heads_had(entry, kept):
    """Each head the change ENTRY was filed or judged at, and for an open one those of an earlier change in KEPT on its branch, of which that branch still holds the commits."""
    had = lambda one: {one.get("filedOid"), *(verdict["sha"] for verdict in one["verdicts"])} - {None}
    branch = entry["headRefName"]
    earlier = [one for one in kept if one["headRefName"] == branch and one["number"] < entry["number"]] if entry["state"] == "OPEN" else []
    return had(entry) | {sha for one in earlier for sha in had(one) if holds(sha, f"refs/heads/{branch}")}


def filed_head(branch):
    """The tip of BRANCH, which its new change keeps as its own; None for one that is or was another open change's head, on which it is stacked with no commit of its own yet."""
    head, kept = tip(f"refs/heads/{branch}"), records(skip=True)
    others = [entry for entry in kept if entry["state"] == "OPEN" and entry["headRefName"] != branch]
    return None if any(head in {tip(f"refs/heads/{entry['headRefName']}"), *heads_had(entry, kept)} for entry in others) else head


def held_back(entry, base, head):
    """Why `merge` refuses HEAD of the change ENTRY: it holds a head that another change, open or landed as a squash, was filed or judged at, and BASE does not; None when it holds none. Of two open
    changes that had the same head each is refused for the other, since no record tells whose work it is; abandoning one frees the other."""
    own = git("rev-list", "--reverse", head, "--not", base).stdout.split()
    others, kept = {}, records(skip=True) if own else []
    for other in kept:
        had = heads_had(other, kept)
        if other["number"] != entry["number"] and (other["state"] == "OPEN" or other.get("mergeOid")) and (shared := [sha for sha in own if sha in had]):
            others[other["number"]] = shared[-1], other
    if not others:
        return None
    named = " and ".join(f"{sha[:9]} of change {number}, which " + (f"landed as {other['mergeOid'][:9]}" if other.get("mergeOid") else "has not landed") for number, (sha, other) in others.items())
    waits = " and ".join(f"change {number}" for number, (_, other) in others.items() if not other.get("mergeOid"))
    return f"its head holds {named}; " + (f"once {waits} landed, or is abandoned as this one takes its place, " if waits else "") + f"rebase your own commits alone by `git rebase --onto {entry['base']} <the last commit below your first>`"


def tell_held_back(number, base):
    """Says what would hold the change NUMBER back at its merge into BASE; it is filed and judged all the same, since it may stand on one it needs."""
    entry = record(number)
    if why := held_back(entry, tip(f"refs/heads/{base}"), tip(f"refs/heads/{entry['headRefName']}")):
        print(f"change {number}: `merge` refuses it for now: {why}", file=sys.stderr, flush=True)


def dropped(entry, commits):
    """The first of COMMITS the base of ENTRY no longer holds, which a base moved back or rewritten leaves inside the head unjudged."""
    return next((commit for commit in commits if not holds(commit, f"refs/heads/{entry['base']}")), None)


def check_held(number, entry, sha):
    kept = [one for one in entry["verdicts"] if one["sha"] == sha][-1:]
    if lost := dropped(entry, [fork for one in kept for fork in one.get("forks", [])]):
        raise LookupError(f"change {number}: {entry['base']} was moved back or rewritten since the verdict at {sha[:9]}, no longer holding {lost[:9]}; judge the tip")


def verdict(number, said, read_at, base=None, since=None, text=1, gaps=()):
    """Keeps SAID on change NUMBER at READ_AT, which must be its branch tip, read against BASE, the sha the base was at, with TEXT, the number of the text read, and GAPS, the judge's lines;
    or with SINCE, an approved head, the approval carried to the tip. The tip's sha; LookupError, nothing kept, naming why not."""
    said, entry = model.Verdict(said), opened(number)
    text = rules.text_number(entry) if since else text
    head, base_tip = tip(f"refs/heads/{entry['headRefName']}"), tip(f"refs/heads/{entry['base']}")
    if not head or not base_tip:
        raise LookupError(f"change {number}: no branch {entry['headRefName'] if not head else entry['base']} in this repository")
    if tip(read_at) != head:
        raise LookupError(f"change {number}: the files were read at {read_at}, not at the tip of {entry['headRefName']} ({head}); judge the tip")
    left = None
    if since is None:
        noted = tip(base) if re.fullmatch(r"[0-9a-f]{7,64}", base or "") else None
        if not noted or not (left := forks(noted, head)):
            raise LookupError(f"change {number}: name the sha {entry['base']} was at when the head was read, one the head shares")
        if noted != base_tip and (lost := dropped(entry, left)):
            raise LookupError(f"change {number}: {entry['base']} was moved back or rewritten while the head was judged, no longer holding {lost[:9]}; judge the tip again")
    else:
        approved = check_approved(number, since)
        for kept in (approved, head):
            check_held(number, entry, kept)
        if rejected := rules.sent_back_after(entry, approved):
            raise LookupError(f"change {number}: a judge returned fix at {rejected} after approving {since}; judge the tip")
    kept = {"sha": head, "verdict": said, "at": shell.stamp(), "forks": left or forks(f"refs/heads/{entry['base']}", head), "text": text, **({} if since else {"gaps": list(gaps)})}

    def judged(now):
        if text != (now_at := rules.text_number(opened(number, now))):
            raise LookupError(f"change {number}: its newest text is {now_at}, changed at {now['texts'][-1]['until']}, and the verdict is on text {text};"
                              f" read it by `use-landing.py read {number}`, then keep the verdict with `--text {now_at}`" if now_at > 1 else
                              f"change {number}: it has one text, so there is no text {text}")
        return {**now, "verdicts": [*now["verdicts"], kept]}
    save(number, judged)
    tell_held_back(number, entry["base"])
    return head


def check_here(number):
    """LookupError when this folder stands at no tip of the change NUMBER, whose fix a comparison made here would not see."""
    here = tip("HEAD")
    branch = (opened(number) if is_record(number) else gh("view", str(number), fields="headRefName") or {}).get("headRefName")
    head = tip(f"refs/heads/{branch}") if branch else None
    if head and here != head:  # a clone need not have the branch of a pull request
        raise LookupError(f"change {number}: this folder stands at {here[:9]}, not at the tip of {branch} ({head[:9]}); run it in the worktree of {branch}")


def check_approved(number, since):
    """The commit SINCE names, whose approval on the open change NUMBER can carry; LookupError naming why none can."""
    entry, approved = opened(number), tip(since)
    if not approved or not rules.approved(entry, approved):
        raise LookupError(f"change {number}: {unapproved(entry, approved or since)}, so no approval carries to the tip")
    return approved


def unapproved(entry, sha):
    """Why SHA has no approval on ENTRY, in words that follow `change <n>:`."""
    newest = [kept for kept in entry["verdicts"] if kept["sha"] == sha][-1:]
    if newest and newest[0]["verdict"] == model.Verdict.APPROVE:
        changed = entry["texts"][newest[0].get("text", 1) - 1]["until"]
        return f"{sha} was approved before its text changed at {changed}; have a judge read the new text in a light round"
    return f"no judge approved {sha}"


def sent_back(number):
    """{task: how many heads of the changes citing it keep a `fix`}, of each task the change NUMBER cites."""
    found = {task: set() for task in rules.cited(record(number))}
    for entry in records(skip=True):
        for task in rules.cited(entry) & set(found):
            found[task] |= {kept["sha"] for kept in entry["verdicts"] if kept["verdict"] == model.Verdict.FIX}
    return {task: len(heads) for task, heads in found.items()}


def replay(base, judged, head, cwd=None):
    """JUDGED's change since it left BASE replayed onto where HEAD left BASE, as `git merge-tree` prints the tree and each conflicted file; None when either
    left BASE from more than one commit."""
    bases = [forks(base, ref) if cwd is None else git("merge-base", "--all", base, ref, cwd=cwd).stdout.split() for ref in (judged, head)]
    if any(len(found) != 1 for found in bases):
        return None
    return git("merge-tree", "--write-tree", "--no-messages", "--name-only", "-z", f"--merge-base={bases[0][0]}", bases[1][0], judged, cwd=cwd, errors="surrogateescape")


def fix_files(sha, base):
    """The files a fix since SHA, an approved head, changes that a judge must read: each the head or the work tree changes against SHA's change replayed onto
    where the head left BASE, but a document, a fixture or a manifest differing in its `version` alone."""
    root = git("rev-parse", "--show-toplevel").stdout.strip()
    ref = next((name for name in (f"refs/heads/{base}", f"refs/remotes/origin/{base}") if tip(name, root)), None)
    approved = tip(sha, root)
    if not ref or not approved:
        raise LookupError(f"git cannot read {base if not ref else sha}")
    made = replay(ref, approved, "HEAD", root)
    if made is None or made.returncode not in (0, 1):
        raise LookupError(f"{sha} or the head left {base} from more than one commit, or git cannot replay it, so no replay shows the fix; judge the tip")
    tree, *conflicted = made.stdout.split("\0")

    def listed(*words):
        return git("-c", "core.quotepath=false", *words, "-z", cwd=root, errors="surrogateescape").stdout.split("\0")
    diff = ("diff", "--name-only", "--no-renames", "--ignore-submodules=none")
    changed = {*listed(*diff, tree, "HEAD"), *listed(*diff, "HEAD"), *listed("ls-files", "--others", "--exclude-standard"), *conflicted} - {""}

    def unjudged(file):
        if any(fnmatch.fnmatchcase(file, pattern) for pattern in UNJUDGED):
            return True
        if not fnmatch.fnmatchcase(file, MANIFEST) or file in conflicted:
            return False
        try:
            texts = git("show", f"{tree}:{file}", cwd=root).stdout, git("show", f"HEAD:{file}", cwd=root).stdout, pathlib.Path(root, file).read_text()
            before, *after = (json.dumps({**json.loads(text), "version": None}) for text in texts)
            return all(one == before for one in after)
        except (OSError, ValueError, TypeError):
            return False
    return sorted(file for file in changed if not unjudged(file))


def taken_over(entry):
    """What a light judge of the change ENTRY reads, as its brief says it, for each `Taken from:` line of its text; "" with none, and LookupError naming why only a full judge will do."""
    lines = re.findall(r"^Taken from:[ \t]*(.*?)[ \t]*$", entry["body"], re.M)
    if not lines:
        return ""
    head = tip("HEAD")
    base = git("merge-base", entry["base"], head).stdout.strip()
    left = {file: count for count, file in changed_lines(base, head)}
    unapproved = {}  # of each taken file, the lines this change puts in that no approved file it is named with holds
    total = sum(left.values())
    told, taken, same, ranges, commands, over = [], [], [], [], [], []
    for line in lines:
        if not (named := TAKEN.fullmatch(line)):
            raise LookupError(f"`Taken from: {line}` is not in the form `Taken from: <url of the change> <approved sha> <path there>[=<path here>]...`")
        folder = pathlib.Path(urllib.parse.unquote(named["store"]))
        objects = folder.parent.parent / "objects"
        environment = {**os.environ, "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(objects)}  # so git compares files of two repositories, and fetches nothing
        sha, covered = approval(folder, named["number"], named["sha"], environment)
        told.append(f"{line.split(' ')[0]} at {sha}")
        for pair in named["paths"].split():
            there, _, here = pair.partition("=")
            here = here or there
            if there not in covered:
                raise LookupError(f"the change approved at {sha} did not change {there}, so name the one that did")
            pair = f"{sha}:{there}", f"{head}:{here}"
            shown = git("diff", "--unified=0", "--no-color", "--no-ext-diff", *pair, env=environment, errors="surrogateescape")
            if shown.returncode:
                raise LookupError(f"git cannot compare {there} at {sha} with {here} here: {shown.stderr.strip()}")
            taken.append(here)
            if here not in unapproved:  # a file may be named twice
                put, gone = lines_swapped(git("diff", "--unified=0", "--no-color", "--no-ext-diff", base, head, "--", f":(top,literal){here}", errors="surrogateescape").stdout)
                if gone:  # no judge of the source saw what stood here
                    over.append(f"{here}, {gone} lines")
                    commands.append(f"`git diff {shlex.join((base, head, '--', f':/{here}'))}`")
                total += len(put) - left.pop(here, 0)  # what stood here says nothing of how much is as approved
                unapproved[here] = put
            other, _ = lines_swapped(shown.stdout)
            if 0 not in other | unapproved[here] or not other:  # else a binary file, which differs as a whole
                unapproved[here] = unapproved[here] & other
            if not shown.stdout:
                same.append(here)
                continue
            ranges.append(f"{here}:" + ",".join(f"{at}-{int(at) + int(size) - 1}" if int(size or 1) > 1 else at for at, size in re.findall(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", shown.stdout, re.M)))
            commands.append(f"`GIT_ALTERNATE_OBJECT_DIRECTORIES={shlex.quote(str(objects))} git diff {shlex.join(pair)}`")
    if (differing := sum(map(len, unapproved.values())) + sum(left.values())) * 2 > total:
        raise LookupError(f"{differing} of the {total} lines it changes differ from what was approved, which is most of it")
    names = {name for file in map(pathlib.PurePath, taken) for name in (file.name, *([] if file.suffix == ".md" else [file.stem]))}  # an import leaves the suffix out
    calls = {}
    for row in git("grep", "--full-name", "-z", "-n", "-I", "-w", "-F", *(word for name in sorted(names) for word in ("-e", name)), head, "--", ":/", *(f":(top,exclude,literal){file}" for file in taken), errors="surrogateescape").stdout.split("\n")[:-1]:  # a line may hold what `splitlines` cuts at
        file, at, _ = row.split("\0", 2)
        calls.setdefault(file.removeprefix(f"{head}:"), []).append(at)
    return (f" Taken from: {', '.join(told)}, approved there, so judge by **Taken over**; the same as approved: {', '.join(same) or 'none'}; differing: {', '.join(ranges) or 'none'}; "
            f"taken out of what stood in their place: {', '.join(over) or 'none'}; changed beside them: {', '.join(left) or 'none'}; calling them: {', '.join(f'{file}:{chr(44).join(at)}' for file, at in calls.items()) or 'none'}."
            + (f" See what differs by {', '.join(commands)}." if commands else ""))


def changed_lines(*argv, env=None):
    """(how many lines differ, the file) of each file `git diff ARGV` lists, an edited line counted once and a binary file as one line."""
    shown = git("diff", "--numstat", "--no-renames", "-z", *argv, env=env, errors="surrogateescape")
    if shown.returncode:
        raise LookupError(f"git cannot compare {' and '.join(argv)}: {shown.stderr.strip()}")
    rows = [row.split("\t", 2) for row in shown.stdout.split("\0") if "\t" in row]  # two blobs of other names have those in rows of their own
    return [(1 if added == "-" else max(int(added), int(removed)), file) for added, removed, file in rows]


def lines_swapped(shown):
    """(the numbers of the lines that SHOWN, a diff of one file with no context, puts in, how many it takes out), an edited line in both and a binary file as one line, numbered 0."""
    if re.search(r"^Binary files ", shown, re.M):
        return {0}, 1
    put, gone = set(), 0
    for taken, at, size in re.findall(r"^@@ -\d+(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", shown, re.M):
        put.update(range(int(at), int(at) + int(size or 1)))
        gone += int(taken or 1)
    return put, gone


def approval(folder, number, sha, environment):
    """(the full SHA, the files a judge approved there) by the record of change NUMBER in the store FOLDER, SHA a head approved in it or the commit it landed as; LookupError with no such approval."""
    try:
        files, _ = compatibility.opened(store.CHANGES, store.contents(folder, store.CHANGES))
        entry = compatibility.change_record(json.loads(files[f"{number}.json"]))
    except (store.GitFailed, compatibility.OtherVersion, KeyError, ValueError) as e:
        raise LookupError(f"no verdict can be read of change {number} in {folder}: {e}") from e
    commit = git("rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", env=environment).stdout.strip()
    if commit and commit == entry.get("mergeOid") and approved_once(entry) and "accepted" not in entry:
        start = f"{commit}^"
    elif commit and rules.approved(entry, commit) and not rules.sent_back_after(entry, commit) and (forked := [kept for kept in entry["verdicts"] if kept["sha"] == commit][-1].get("forks")):
        start = forked[0]
        own = set(git("rev-list", commit, "--not", start, env=environment).stdout.split())
        for name, text in files.items():  # a judge told `Stands on:` read none of what lies below
            other = json.loads(text)
            if name != f"{number}.json" and own & {other.get("filedOid"), other.get("headRefOid"), *(kept["sha"] for kept in other.get("verdicts", []))}:
                raise LookupError(f"{sha} holds a head of change {other['number']}, which the judge of change {number} may not have read; name the commit it landed as")
    else:
        raise LookupError(f"change {number} in {folder} keeps no approval of {sha}")
    return commit, {file for _, file in changed_lines(start, commit, env=environment)}


# --- the queue of merges


def tickets():
    """The merges under way, first to land first, each its ticket as a dict with `path`."""
    folder = store.data_folder(QUEUE)
    if folder is None:
        raise LookupError("run it inside the repository")
    return turns.tickets(folder)


def passed(ticket):
    """Whether TICKET's turn outlasted CHECK_SECONDS, as a frozen merge's does. The next one landing beside it is safe: neither the push nor the base's
    move takes a commit whose parent is no longer the base."""
    return not ticket.get("queued") and turns.outlasted({**ticket, "limit": CHECK_SECONDS})


@contextlib.contextmanager
def turn(number, sha, name, early):
    """Waits until every merge that asked before this one of change NUMBER at SHA by session NAME landed, gave up, died or was passed, and holds the turn inside,
    as a function that starts its time anew, writes the fields it is given and returns the ticket, and None; or, with no turn, that function and the commit EARLY landed of its waiting ticket, asked at each change of the queue or the base."""
    folder = store.data_folder(QUEUE)
    with turns.ticket(folder, {"change": number, "sha": sha, "by": name}) as (start, path):
        shown = looked = clash = landed = None
        base = f"refs/heads/{record(number)['base']}"
        while True:
            with store.alone(folder):  # so no two take the turn when a mend is named between their looks
                kept = faults()
                mend, held = kept["mend"], kept["mend"] not in (None, number) and not hold_over(kept)
                # a mend waits only for the merge that has the turn, and the others for a mend that waits
                queued = tickets()
                ahead = [one["change"] for one in queued
                         if one["path"] != path and not passed(one) and (one["turn"] if mend == number else one["path"] < path or one["change"] == mend)]
                if not ahead and not held:
                    start()
                    break
            told = (f"change {number} holds until change {mend}, which mends the base, lands or is abandoned, {mend_seconds() / 60:g} minutes at most" if held
                    else f"change {number} waits to land after change {', '.join(map(str, ahead))}")
            if told != shown:
                print(told, file=sys.stderr, flush=True)
                shown = told
            if (seen := (mend, held, tip(base), [(one["path"], one.get("checks"), one.get("with"), one.get("holds")) for one in queued])) != looked:
                looked = seen
                if not held and (landed := early(next(one for one in queued if one["path"] == path))):
                    break
                with contextlib.suppress(Exception):  # a word of advice ends no merge
                    if (lines := clash_lines(number=number)) and lines != clash:
                        print(lines[0], file=sys.stderr, flush=True)
                        clash = lines
            time.sleep(0.5)
        yield start, landed


@contextlib.contextmanager
def moving(number):
    """Inside, no other merge moves a base or settles what it lands with, but one that takes the place of a frozen one: git itself then refuses the later move."""
    with turns.wait(store.data_folder(MOVES), {"change": number, "limit": CHECK_SECONDS}, lambda one: not turns.outlasted(one), lambda _: None, None) as begin:
        begin()
        yield


def clear(ticket, holds_now, holder=None):
    """The merge of the waiting TICKET, made on the base as it is, when it may land before those ahead of it while one of them is checked: CHECK_HOOK answers BEHIND for it over what landed since
    its judge and over each of them. Else None: it waits for its turn, which also says why it is refused. HOLDER, the ticket that has the turn, asks it before its check, whatever it marked by then."""
    mend = faults()["mend"]  # it lands before the others though it asked later, also once they hold for it no more
    ahead = [one for one in tickets() if one["path"] != ticket["path"] and not passed(one) and (one["turn"] or ticket["change"] != mend and (one["path"] < ticket["path"] or one["change"] == mend))]
    if not (holder or any(one.get("checks") for one in ahead)) or any(one.get("holds") or "sha" not in one or one["path"] != (holder or {}).get("path") and ticket["change"] in one.get("with", []) for one in ahead):
        return None
    with contextlib.suppress(LookupError, shell.NoAnswer):
        entry, base, head, *rest = asked(ticket, holds_now)
        mine = made(ticket, entry, base, head, *rest)
        if not hook(mine["commit"]) or due(base, entry, mine["commit"]):
            return None
        for one in ahead:
            try:
                other, _, its_head, *_ = asked(one, holds_now)
            except LookupError:  # refused at its turn, so nothing of it lands
                continue
            if other["base"] == entry["base"] and (over := landed_on(one["change"], base, its_head)) and (not (both := landed_on(ticket["change"], over, head)) or first(base, over, both)):
                return None
        return mine
    return None


def pass_by(own, holds_now):
    """Lands the merge of the waiting ticket OWN once it is `clear`; its commit, else None."""
    with moving(own["change"]):
        if not (mine := clear(own, holds_now)):
            return None
        keep_checked(mine["entry"]["base"], mine["base"], first=True)
        try:
            land([mine])
        except Unmoved:
            raise
        except LookupError:  # tried again at its turn, which says it
            return None
        return mine["commit"]


def order(found, kept):
    """FOUND, the merges under way, first to land first: the one that has the turn, those its check took in, the mend that KEPT names, then the rest as they asked."""
    holder = next((one for one in found if one["turn"] and not passed(one)), {})
    return sorted((one for one in found if not passed(one)), key=lambda one: (one is not holder, one["change"] not in holder.get("with", []), one["change"] != kept["mend"], one["path"]))


def forecast():
    """[(ticket, clash)] of each merge under way that nothing but another could refuse, first to land first, as if each landed and was released in turn: CLASH None where it lands, else
    [(change, files)] of those that land before it and conflict with it, no file where git names none, empty when it conflicts with the base itself."""
    landed, said = {}, []  # by base, each change landed so far with its head and its commit, the base's own tip first
    for ticket in order([one for one in tickets() if "sha" in one], faults()):
        with contextlib.suppress(Exception):  # its own turn says why
            number, entry = ticket["change"], opened(ticket["change"])
            base, at = tip(f"refs/heads/{entry['base']}"), tip(f"refs/heads/{entry['headRefName']}")
            before = landed.setdefault(entry["base"], [(None, base, base)])
            if number in [one for one, *_ in before]:
                continue
            head = landed_head(number, entry, base, tip(ticket["sha"]), at)
            if commit := landed_on(number, before[-1][-1], head):
                before.append((number, head, commit))
                said.append((ticket, None))
                continue
            # each ahead alone on the base, since the names of a conflict need not be those of the files the one ahead touched
            alone = [(one, landed_on(one, base, other)) for one, other, _ in before[1:]]
            clash = [(one, commit) for one, commit in alone if commit and not merged_tree(commit, head)[0]] if merged_tree(base, head)[0] else None
            if clash == []:  # only several together conflict with it, and any may be one of them
                clash = [(one, before[-1][-1]) for one, *_ in before[1:]]
            # git names a file that meets a folder `<file>~<commit>`
            said.append((ticket, [(one, sorted({name.removesuffix(f"~{commit}").removesuffix(f"~{head}") for name in merged(commit, head)[1]})) for one, commit in clash or ()]))
    return said


@functools.lru_cache(512)  # a waiting merge asks again at each change of the queue
def landed_on(number, base, head):
    """The released commit of HEAD, of change NUMBER, merged into the commit BASE; None when they conflict."""
    tree = merged_tree(base, head)[0]
    return tree and release(number, base, git("commit-tree", tree, "-p", base, stdin="forecast\n").stdout.strip())[0]


def clash_lines(name=None, number=None):
    """What a worker does about the merges ahead that conflict with its waiting one, for each change the session NAME asked for, or for change NUMBER alone; of a change queued twice the newer head counts."""
    newest = {ticket["change"]: (ticket, clash) for ticket, clash in forecast() if number in (None, ticket["change"])}
    lines = []
    for change, (ticket, clash) in newest.items():
        if clash and not ticket["turn"] and name in (None, ticket["by"]):
            lines.append(f"rebase #{change}: its merge waits and conflicts with {told_clash(clash)}, so its turn refuses it when what it conflicts with has landed. "
                         f"Settle the conflict now on a throwaway branch that holds {' and '.join(f'change {other}' for other, _ in clash)}; once change {clash[-1][0]} landed, rebase onto the base, have the tip judged and merge it again. The old place is lost. "
                         "Where this change merges into that branch cleanly, the conflict is with the version a release writes, so only that rebase is left")
    return lines


def told_clash(clash):
    return " and ".join(f"change {other}" + (f" in {', '.join(files)}" if files else "") for other, files in clash) + ", which " + ("lands" if len(clash) == 1 else "land") + " before it"


# --- a fault of the base, which refuses every merge until its mend lands


def faults():
    """What the queue knows of the base's faults: `runners`, each {`base`, `change`, `at`} of the refused merge that found it, `mend`, the open change named their mend, `of`, the runners it mends, `named`, when, and `session`, the process of the session that named it;
    a mend that landed takes its runners with it, and an abandoned one leaves them."""
    kept = store.load(FAULTS, "faults.json", {"runners": {}, "mend": None, "of": []})
    if not kept["mend"] or (entry := record(kept["mend"]))["state"] == "OPEN":
        return kept
    return {"runners": {runner: found for runner, found in kept["runners"].items() if not entry.get("mergeOid") or runner not in kept["of"]}, "mend": None, "of": []}


def keep_faults(update):
    """Writes `faults` as UPDATE makes it of the newest."""
    store.keep(FAULTS, "faults.json", lambda: update(faults()))


def mend_seconds():
    # read when asked, since the hook imports this module and must work with a broken policy file
    # kept TEAMWORK_MEND_SECONDS as a seam: a replay waits a second for a mend's time to end
    return float(os.environ.get("TEAMWORK_MEND_SECONDS") or policy.MEND_SECONDS)


def hold_over(kept):
    """Why the other merges no longer hold for the open mend `faults` KEPT names, though it still lands before those not begun; None while they hold."""
    if time.time() - kept["named"] > (limit := mend_seconds()):
        return f"its {limit / 60:g} minutes are over"
    if kept["session"]:
        try:
            os.kill(kept["session"], 0)
        except ProcessLookupError:
            return "the session that named it ended"
        except PermissionError:  # another user's process took the number
            return "the session that named it ended"
    return None


def failures(out):
    """({each runner the check's output OUT names as failed: (the cases it names, its last lines that name none, such as a crash's)}, OUT's other lines but a summary, which opens with its result, and a note, which a passing check prints too)."""
    runners, loose, cases = {}, [], None
    for line in out.splitlines():
        if found := FAILED.match(line):
            cases, ends = runners.setdefault(found[1], (set(), set()))
            said = line[found.end():]
            if not CASE.match(said):
                ends.add(said)
        elif line[:1].isspace() and cases is not None:
            said = line.strip()
        else:
            cases = None
            loose.append(line)
            continue
        if named := CASE.match(said):
            cases.add(named[1] or named[2])
    return runners, [line for line in loose if line.strip() and not re.match(r"(?:ok|PASS|FAIL)\b|note ", line)]


def fault_lines(out):
    """{each runner the check's output OUT names as failed: what it said, as OUT holds it}, since a fault that shows only at times cannot be seen by running it again."""
    said, runner = {}, None
    for line in out.splitlines():
        runner = found[1] if (found := FAILED.match(line)) else runner if line[:1].isspace() else None
        if runner:
            said.setdefault(runner, []).append(line.strip())
    return {runner: "\n  ".join(lines) for runner, lines in said.items()}


def mend(number, runners, writer, held):
    """Names the open change NUMBER the mend of RUNNERS, which a refused merge found failing on the base or, for one that fails only at times, that NUMBER edits, in another change, when WRITER, who holds the tasks HELD, may merge it: every other merge then holds until it lands,
    is abandoned or `hold_over` says why not. Naming it again adds RUNNERS and starts no new time."""
    if refusals := rules.write_refusals("merge", number, {**opened(number), "held": held}, writer):
        raise LookupError(f"change {number} mends nothing: " + "; ".join(refusals))

    base, head = (tip(f"refs/heads/{opened(number)[key]}") for key in ("base", "headRefName"))
    edited = changed_files(next(iter(forks(base, head)), None), head, None)

    def named(kept):
        if unknown := [runner for runner in runners if runner not in kept["runners"]]:
            raise LookupError(f"no refused merge found {', '.join(unknown)} failing; it found {', '.join(kept['runners']) or 'none'}")
        # nothing shows that the base has such a fault, so only the change that repairs the runner itself passes the others for it
        if foreign := [runner for runner in runners if "times" in kept["runners"][runner] and (runner.split(" ")[0] not in edited or set(kept["runners"][runner]["times"]) == {number})]:
            raise LookupError(f"the base passed {', '.join(foreign)} alone, so its mend is a change that edits it and is not the one it failed in")
        if (other := kept["mend"]) not in (None, number):
            raise LookupError(f"change {other} already mends {', '.join(kept['of'])}, and one mend lands at a time")
        return {**kept, "mend": number, "of": list(dict.fromkeys([*kept["of"], *runners])), "named": kept["named"] if other else time.time(), "session": agent.nearest()[0]}
    keep_faults(named)


def passes(runners=None):
    """Marks in `faults` each of RUNNERS, every one for None, that the base was just seen to pass; a mend may still be named for it, since a fault may show only at times."""
    def marked(kept):
        return {**kept, "runners": {runner: {**seen, "passed": True} if runners is None or runner in runners else seen for runner, seen in kept["runners"].items()}}
    if marked(kept := faults()) != kept:
        keep_faults(marked)


def blamed(number, base, refused, machine):
    """The refusal REFUSED of change NUMBER with whose fault each runner is that failed: the base's own, kept in `faults`, or this change's, told apart by the cases each names.
    It runs inside the turn MACHINE, since its copies at once would load the next merge's check."""
    mended = "Rebase onto the base, fix what broke and judge the tip again."
    if not refused.runners:
        return LookupError(f"{refused}\n{mended}")
    names = ", ".join(refused.runners)
    try:
        done = run_hook(number, base, base, machine, *refused.runners)
    except LookupError:
        done = None
    found = failures(done.stdout)[0] if done else {}
    if done is None or done.returncode != bool(found):  # as a check that takes no runner names, or crashed
        return LookupError(f"{refused}\nNot known whether the base fails {names} too: its {CHECK_HOOK} gave no answer for them alone.\n{mended}")
    shared = [runner for runner in refused.runners if runner in found]
    said = [str(refused)]
    own = [runner for runner in refused.runners if runner not in shared]
    here, there = ({runner: seen[runner][0] for runner in shared} for seen in (refused.runners, found))
    more = {runner: here[runner] - there[runner] for runner in shared if there[runner] and here[runner] - there[runner]}
    # cases alone tell whose a failure is, so one side naming none, or ending in other words, clears nobody
    unsure = [runner for runner in shared if runner not in more and not (here[runner] and there[runner] and refused.runners[runner][1] <= found[runner][1])]
    if own:
        passes(own)
        keep_faults(lambda kept: {**kept, "runners": {**kept["runners"], **{runner: {"base": base, "change": number, "at": shell.stamp(), "passed": True, "times": [*seen.get("times", []), number]}
                                                                            for runner in own if "times" in (seen := kept["runners"].get(runner, {"times": []}))}}})
        said.append(f"The base passes {', '.join(own)}, so this change broke them, unless they fail only at times: then land the change that mends them before anything is queued again, "
                    f"named by `use-landing.py mend <change> {shlex.join(own)}`.")
    said += [f"The base passes {runner}'s {', '.join(sorted(cases))}, so this change broke it, unless it fails only at times." for runner, cases in more.items()]
    said += [f"{runner} may fail here in a way of its own: it ends in {', '.join(sorted(refused.runners[runner][1] or here[runner]))}, and on the base in {', '.join(sorted(found[runner][1] or there[runner]))}."
             for runner in unsure]
    if refused.loose:
        said.append(f"The check also printed {'; '.join(refused.loose[:3])}, which no run of the base covers: what fails there is this change's until the base shows it too.")
    if own or more or unsure or refused.loose:
        said.append(mended)
    if shared:
        keep_faults(lambda kept: {**kept, "runners": {**kept["runners"], **{runner: {"base": base, "change": number, "at": shell.stamp()} for runner in shared
                                                                                if not (seen := kept["runners"].get(runner, {})).get("landed") or seen.get("passed")}}})  # else the check behind already said which landing may have broken it
        said.append(f"The base fails {', '.join(shared)} too{', and that' if not (more or unsure) else '; what the base fails'} is no fault of this change. Tell your manager; whoever mends it files the mend and names it by "
                    f"`use-landing.py mend <change> {shlex.join(shared)}`, and it lands first. Then merge this one again.")
    return LookupError("\n".join(said))


# --- merge


def clobbered(holder, base, commit):
    """The files of HOLDER's worktree the move from BASE to COMMIT would write over: one with uncommitted changes it changes, or one in the way of a path it adds."""
    moved = git("diff", "--name-status", "--no-renames", "-z", base, commit).stdout.split("\0")
    dirty = set(git("diff", "--name-only", "-z", "HEAD", cwd=holder).stdout.split("\0"))
    return sorted(path for status, path in zip(moved[::2], moved[1::2]) if path in dirty or status == "A" and os.path.lexists(os.path.join(holder, path)))


def merged_tree(base, head):
    """(the tree of HEAD merged into BASE, None when they conflict; the files that conflict). Of all conflicts a script settles one alone: a plugin's `version` line both sides moved,
    by merging again with BASE's version on every side, since the release hook, which BASE must track, sets the next one."""
    tree, files, clean = merged(base, head)
    sides, clashing = ([], ()) if clean else one_version(base, head)
    if sides:
        tree, left, clean = merged(base, sides[1], f"--merge-base={sides[0]}")
        # a plugin left as BASE has it gets no release, so the version its author set would vanish unsaid
        clean, files = clean and not any(git("rev-parse", f"{tree}:{folder}").stdout == git("rev-parse", f"{base}:{folder}").stdout for folder in clashing), left or files
    return (tree, []) if clean else (None, sorted(files))


def one_version(base, head):
    """([the tree of the fork, that of HEAD], the plugins), each plugin whose version line both sides moved holding BASE's version in both; ([], ()) when none did."""
    left = forks(base, head)
    if len(left) != 1 or git("cat-file", "-e", f"{base}:{RELEASE_HOOK}").returncode:
        return [], ()
    fork, clashing = left[0], {}
    for folder in git("ls-tree", "-d", "-z", "--name-only", "--full-tree", base, errors="surrogateescape").stdout.rstrip("\0").split("\0"):
        texts = [shell.run(["git", "show", f"{ref}:{folder}/{PLUGIN_FILE}"], capture_output=True).stdout for ref in (base, fork, head)]  # bytes, to keep each line end
        versions = [version_in(text) for text in texts]
        if None not in versions and len(set(versions)) == 3:
            clashing[folder] = [VERSION.sub(lambda found: found[1] + versions[0] + found[2], text, count=1) for text in texts[1:]]
    return [with_files(ref, {f"{folder}/{PLUGIN_FILE}": texts[k] for folder, texts in clashing.items()}) for k, ref in enumerate((fork, head)) if clashing], clashing


def version_in(text):
    """The version the manifest TEXT holds, as bytes; None when it holds none, or when VERSION finds a nested object's first, which an edit would change."""
    try:
        held = json.loads(text)
        return held["version"].encode() if json.loads(VERSION.sub(rb"\1\2", text, count=1)) == {**held, "version": ""} else None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


def with_files(ref, files):
    """The tree of REF with the bytes FILES maps each path to, a path REF holds."""
    with tempfile.TemporaryDirectory() as scratch:
        index = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(scratch, "index"))}
        shell.run(["git", "read-tree", ref], env=index, check=True)
        for path, text in files.items():
            blob = shell.run(["git", "hash-object", "-w", "--stdin"], input=text, capture_output=True, check=True).stdout.decode().strip()
            mode = git("ls-tree", "--full-tree", ref, "--", path).stdout.split()[0]
            shell.run(["git", "update-index", "--cacheinfo", f"{mode},{blob},{path}"], env=index, check=True)
        return shell.run(["git", "write-tree"], env=index, capture_output=True, text=True, check=True).stdout.strip()


def first(fork, base, commit):
    """Whether COMMIT, known to be right over FORK, is checked before it lands on BASE, which its own CHECK_HOOK says: not when that answers BEHIND to `--when <fork> <base> <commit>`,
    and for every other answer, as of one that knows no such question."""
    with tempfile.TemporaryDirectory() as scratch:
        script = pathlib.Path(scratch, "check-merge.py")
        script.write_text(git("show", f"{commit}:{CHECK_HOOK}").stdout)
        try:
            said = shell.run([sys.executable, str(script), "--when", fork, base, commit], RELEASE_SECONDS, whole=True, capture_output=True, text=True, errors="replace")
        except shell.NoAnswer:
            return True
    return bool(said.returncode) or said.stdout.strip() != BEHIND


def due(base, entry, commit):
    """Whether CHECK_HOOK runs before COMMIT lands on BASE: as it answers itself for what BASE took since a judge first read ENTRY's change, nothing or more, but not when a whole check passed on this very tree."""
    forks = entry["verdicts"][0].get("forks") or []
    if not hook(commit) or checked_tree(commit):
        return False
    if len(forks) != 1 or first(forks[0], base, commit):
        return True
    keep_checked(entry["base"], base, first=True)
    return False


def checked_tree(commit):
    """Whether the turns log holds a whole run of CHECK_HOOK that passed within a day on the tree of COMMIT. A check started by hand is not known from another command there, so it does not count."""
    tree = git("rev-parse", f"{commit}^{{tree}}").stdout.strip()
    return any(row.get("whole") and row["tree"] == tree and row["exit"] == 0 for row in turns.logged(time.time() - 86400))


def hook(commit):
    """The blob of CHECK_HOOK at COMMIT; empty where it tracks none."""
    found = git("rev-parse", "--verify", "--quiet", f"{commit}:{CHECK_HOOK}")
    return "" if found.returncode else found.stdout.strip()


def run_hook(number, base, commit, machine, *runners, started=None, all_failed=False):
    """CHECK_HOOK's run as `check-merge.py <base sha> <merge sha> [<runner>...]` in a scratch worktree of COMMIT for change NUMBER, None for the base itself, inside the turn MACHINE; STARTED runs it in place of `shell.run`.
    ALL_FAILED says that RUNNERS are all that the whole check on COMMIT failed, so the log takes this run for that check run again."""
    whose, left = (f"change {number}", "nothing was merged") if number else ("the check behind the landings", "they stay unchecked")
    with tempfile.TemporaryDirectory() as scratch:
        tree = pathlib.Path(scratch, "merged")
        if (added := git("worktree", "add", "-q", "--detach", str(tree), commit)).returncode:
            raise LookupError(f"{whose}: no worktree of the merged tree for {CHECK_HOOK}, so {left}: {added.stderr.strip()}")
        # the log tells two runs on the same code by the tree's own sha, since a merge played again is another commit, and by the runners chosen, but for all that failed, which
        # passing alone show the whole check's failure as the hour's
        machine.about = {**machine.about, "tree": git("rev-parse", f"{commit}^{{tree}}").stdout.strip(), "args": turns.hashed(CHECK_HOOK, *(() if all_failed else runners)), "whole": not runners}
        try:
            return machine.run([sys.executable, CHECK_HOOK, base, commit, *runners], lambda argv, environment: (started or shell.run)(
                argv, CHECK_SECONDS, whole=True, looked=machine.looked, cwd=tree, env=environment, close_fds=False, capture_output=True, text=True, errors="replace"))
        except GaveWay:
            raise
        except shell.NoAnswer as e:
            raise LookupError(f"{whose}: {CHECK_HOOK} gave no answer, so {left}: {e}") from e
        finally:
            git("worktree", "remove", "--force", str(tree))


class CheckFailed(LookupError):
    """A refusal by CHECK_HOOK, with what `failures` reads from its output."""
    runners, loose = {}, []


def check(number, base, commit, machine):
    """Runs CHECK_HOOK on COMMIT over BASE inside the turn MACHINE; CheckFailed with its last lines when it fails."""
    done = run_hook(number, base, commit, machine)
    if done.returncode:
        said = "\n".join((done.stdout + done.stderr).strip().splitlines()[-10:])
        failed = CheckFailed(f"change {number}: the merged tree fails {CHECK_HOOK} (exit {done.returncode}), so nothing was merged:\n{said}")
        failed.runners, failed.loose = failures(done.stdout)
        raise failed


# --- the one check behind the landings CHECK_HOOK let go first


class GaveWay(shell.NoAnswer):
    """The check behind was stopped, since a merge waits for its own; `gave_way` tells the turns log that no limit stopped it."""
    gave_way = True


def checked():
    """{base name: the commit a whole check last covered}, a base only once CHECK_HOOK answered BEHIND for a merge onto it."""
    return store.load(UNCHECKED, "checked.json", {})


def keep_checked(name, commit, first=False):
    """Notes COMMIT as covered where `checked` knows the base NAME, and, with FIRST, only where it does not."""
    def moved():
        kept = checked()
        return None if (name in kept) == first or kept.get(name) and holds(commit, kept[name]) else {**kept, name: commit}
    store.keep(UNCHECKED, "checked.json", moved)


def unchecked():
    """[(base name, commit last covered, tip, changes landed since)] of each base whose tip no whole check covers, though it tracks CHECK_HOOK."""
    found = []
    for name, commit in checked().items():
        at = tip(f"refs/heads/{name}")
        if at and at != commit and hook(at) and not checked_tree(at):
            bodies = git("log", "--reverse", "-z", "--format=%B", f"{commit}..{at}", errors="replace").stdout.split("\0")
            lines = [body.strip().split("\n")[-1].split() for body in bodies if body.strip()]
            found.append((name, commit, at, [words[1] for words in lines if words[:1] == [MERGE_LINE] and len(words) == 4]))
    return found


def wanted():
    """Whether a merge waits for its check or runs it: one of this repository, which covers what landed before it too, or another's, in the machine's line by the name of its CHECK_HOOK."""
    line = turns.tickets(turns.folder_of(policy.WHOLE_MACHINE))
    return any(one.get("checks") and not passed(one) for one in tickets()) or any(one["command"] == pathlib.Path(CHECK_HOOK).name and not turns.outlasted(one) for one in line)


def yielding(argv, seconds, looked, **options):
    """`shell.run` of ARGV as `run_hook` calls it, ended by a GaveWay once a merge is `wanted`."""
    for name in ("whole", "capture_output", "text", "errors"):
        options.pop(name)
    with tempfile.TemporaryFile("w+", errors="replace") as out, tempfile.TemporaryFile("w+", errors="replace") as err, \
         subprocess.Popen(argv, stdout=out, stderr=err, **options) as process:
        clock = own_time.Clock(process.pid)
        while process.poll() is None:
            clock.look()
            if (late := looked(clock) or clock.own > seconds) or wanted():
                shell.stop_all(process)
                raise shell.NoAnswer(f"no answer within {seconds:g}s: {clock.told()}") if late else GaveWay("a merge waits for its check")
            time.sleep(0.5)
        clock.end()
        out.seek(0)
        err.seek(0)
        return subprocess.CompletedProcess(argv, process.returncode, out.read(), err.read())


def check_behind(writer):
    """Runs CHECK_HOOK on the tip of each base that landings moved with no check, for all of them at once, again while more land, and gives way to a merge that waits for its own check; what it found, in words.
    A LookupError names a fault of the base, kept in `faults`, with the changes it may come from. It ends at once beside another."""
    if os.environ.get(turns.HELD):
        raise model.Refused("the check behind takes the machine's turn itself, so start it outside `use-landing.py turn`")
    folder, said = store.data_folder(UNCHECKED), []
    with turns.ticket(folder / "runs", {"by": writer.name}) as (_, path):
        if any(one["path"] < path for one in turns.tickets(folder / "runs")):
            return "another call checks what landed, and takes up what lands meanwhile"
        while left := unchecked():
            if wanted():
                time.sleep(0.5)
                continue
            with turns.hold(policy.WHOLE_MACHINE, writer.name, ["use-landing.py", "check"], CHECK_SECONDS + turns.GRACE) as machine:  # under its own name, since `wanted` knows a merge's by CHECK_HOOK's
                if wanted() or not (left := unchecked()):  # as it waited for the machine
                    continue
                with contextlib.suppress(GaveWay):
                    said.append(checked_behind(*left[0], machine))
    return "\n".join(said) or "a whole check covers all that landed"


def checked_behind(name, before, at, changes, machine):
    """The words for a pass of CHECK_HOOK on AT, the tip of the base NAME, over BEFORE, the commit last covered, for the CHANGES since; a failed runner is tried again, alone and under load."""
    whose = f"change {', '.join(changes)}" if changes else "a commit no change landed"
    machine.about = {"changes": [int(change) for change in changes]}
    done, words = run_hook(None, before, at, machine, started=yielding), ""
    if done.returncode:
        runners, loose = failures(done.stdout)
        again = run_hook(None, at, at, machine, *runners, started=yielding, all_failed=not loose) if runners else None
        lines = fault_lines(done.stdout) | (fault_lines(again.stdout) if again else {})
        found = {runner: {"said": lines[runner]} for runner in (failures(again.stdout)[0] or runners if again.returncode else ())} if again else {}
        if loose or not runners:  # what no runner names is the check's own, by its name
            found[CHECK_HOOK] = {"said": "; ".join(loose[:3]) or (done.stderr.strip().splitlines() or [f"exit {done.returncode}"])[-1]}
        once = [runner for runner in runners if runner not in found]
        words = f"{', '.join(once)} failed once and passed when tried again, so it fails only at times:" + "".join(f"\n  {lines[runner]}" for runner in once) if once else ""
        if found:
            keep_faults(lambda kept: {**kept, "runners": {**kept["runners"], **{runner: {"base": at, "landed": changes, "at": shell.stamp(), **more} for runner, more in found.items()}}})
            raise LookupError(f"{name} fails {', '.join(found)} at {at[:9]}" + "".join(f"\n  {more['said']}" for more in found.values()) + f"\nIt comes from {whose}, all landed since the last whole check that passed. "
                              f"Tell your manager; whoever mends it files the mend and names it by `use-landing.py mend <change> {shlex.join(found)}`, and it lands first." + (f"\n{words}" if words else ""))
        words = f"; {words}"
    keep_checked(name, at)
    passes()
    return f"{name} passes its whole check at {at[:9]}, with {whose}{words}"


def release(number, base, commit):
    """COMMIT with the files RELEASE_HOOK writes folded into its tree, and the tags it prints; COMMIT and no tags when the repository tracks no hook."""
    source = git("show", f"{commit}:{RELEASE_HOOK}")
    if source.returncode:
        return commit, []
    with tempfile.TemporaryDirectory() as scratch:
        script, written = pathlib.Path(scratch, "plan-release.py"), pathlib.Path(scratch, "written")
        script.write_text(source.stdout)
        written.mkdir()
        planned = shell.run([sys.executable, str(script), base, commit, str(written)], RELEASE_SECONDS, whole=True, capture_output=True, text=True)
        if planned.returncode:
            raise LookupError(f"change {number}: the release hook refused, so nothing was merged: {planned.stderr.strip()}")
        index = {**os.environ, "GIT_INDEX_FILE": str(pathlib.Path(scratch, "index"))}

        def indexed(*argv, stdin=None):
            done = shell.run(["git", *argv], env=index, input=stdin, capture_output=True, text=True)
            if done.returncode:
                raise LookupError(f"change {number}: the release hook's files were not committed, so nothing was merged: {done.stderr.strip()}")
            return done.stdout.strip()
        indexed("read-tree", commit)
        for path in (path for path in written.rglob("*") if path.is_file()):
            indexed("update-index", "--add", "--cacheinfo", f"100644,{indexed('hash-object', '-w', '--', str(path))},{path.relative_to(written).as_posix()}")
        message = git("cat-file", "commit", commit).stdout.split("\n\n", 1)[1]
        return indexed("commit-tree", indexed("write-tree"), "-p", f"{commit}^", "-F", "-", stdin=message), planned.stdout.split()


def push(number, base_name, commit, tags):
    """Pushes COMMIT to `origin` as the new tip of BASE_NAME with TAGS, atomically; whether it pushed, False with no `origin`."""
    if git("remote", "get-url", "origin").returncode:
        return False
    result = shown("push", "--atomic", "--porcelain", "origin", f"{commit}:refs/heads/{base_name}", *(f"refs/tags/{tag}" for tag in tags))
    if not result.returncode or shown("ls-remote", "origin", f"refs/heads/{base_name}").stdout.split()[:1] == [commit]:
        return True
    raise LookupError(f"change {number}: origin refused the push of {base_name}, so nothing was merged: {' | '.join(result.stderr.strip().splitlines()[-4:])}")


def landed_head(number, entry, base, sha, head):
    """The commit a merge of the approved SHA squashes: HEAD, the tip, when it is SHA's change rebased, else SHA when the tip's later commits follow it."""
    if not rules.approved(entry, sha):
        raise LookupError(f"change {number}: {unapproved(entry, sha)}, and a worker merges only a head and a text a judge approved;"
                          " the judge keeps its verdict by `use-landing.py verdict [--gaps <file>] --change <n> --head <head> --base <base>`")
    check_held(number, entry, sha)
    made = replay(base, sha, head)
    if made is not None and made.returncode == 0 and made.stdout.split("\0")[0] == git("rev-parse", f"{head}^{{tree}}").stdout.strip():
        if head != sha and (rejected := rules.sent_back_after(entry, sha)):
            raise LookupError(f"change {number}: a judge returned fix at {rejected} after approving {sha}; judge the tip")
        return head
    if holds(sha, head):
        return sha
    raise LookupError(f"change {number}: {sha} is not the tip of {entry['headRefName']} ({head}), and the tip is not it rebased; judge the tip again")


def earlier_landing(number, entry):
    """(the commit on the base whose MERGE_LINE says it squashed a head of change NUMBER for a sha it keeps a verdict at, that head), or None."""
    judged = {kept["sha"] for kept in entry["verdicts"]}
    found = git("log", "-z", "--format=%H%n%B", f"--grep={MERGE_LINE} {number} ", f"refs/heads/{entry['base']}", errors="replace").stdout
    for one in filter(None, found.split("\0")):
        lines = one.strip().split("\n")
        words = lines[-1].split()
        if words[:2] == [MERGE_LINE, str(number)] and len(words) == 4 and words[3] in judged:
            return lines[0], words[2]


def listed():
    """Each worktree `git worktree list` names, the main checkout first, as {`worktree`: its path, `HEAD`: its commit, `branch`: its ref}, a key only where git prints it."""
    blocks = git("worktree", "list", "--porcelain", "-z").stdout.split("\0\0")
    return [{key: value for key, _, value in (line.partition(" ") for line in block.split("\0") if line)} for block in blocks if block]


def worktree_of(branch):
    return next((tree["worktree"] for tree in listed() if tree.get("branch") == f"refs/heads/{branch}"), None)


def ready(number, sha, writer, holds_now):
    """(record, base tip, head to squash, approved commit, merged tree) of change NUMBER as they are now; LookupError naming what keeps it from landing."""
    entry = opened(number)
    if refusals := rules.write_refusals("merge", number, {**entry, "held": holds_now(entry, writer)}, writer):
        raise LookupError(f"change {number} stays open: " + "; ".join(refusals))
    head, base = tip(f"refs/heads/{entry['headRefName']}"), tip(f"refs/heads/{entry['base']}")
    if not head or not base:
        raise LookupError(f"change {number}: no branch {entry['headRefName'] if not head else entry['base']} in this repository")
    # only a sha names what the judge approved; a branch name would follow the tip
    if not re.fullmatch(r"[0-9a-f]{7,64}", sha) or not (named := tip(sha)):
        raise LookupError(f"change {number}: {sha} is not the tip of {entry['headRefName']} ({head}), and the tip is not it rebased; judge the tip again")
    if earlier := earlier_landing(number, entry):
        commit, took = earlier
        save(number, lambda now: {**now, "state": "CLOSED", "headRefOid": took, "baseOid": tip(f"{commit}^"), "mergeOid": commit, "mergedAt": shell.stamp()})
        raise LookupError(f"change {number}: {entry['base']} already holds it as {commit[:9]}, so nothing was merged; the change is now closed as merged")
    head = landed_head(number, entry, base, named, head)
    if why := held_back(entry, base, head):
        raise LookupError(f"change {number}: {why}")
    tree = merged_tree(base, head)[0]
    if not tree:
        raise LookupError(f"change {number} conflicts with {entry['base']}; rebase it")
    return entry, base, head, named, tree


def merge(number, sha, writer, holds_now):
    """Squashes the approved SHA's change onto its base as one commit, released and checked as the repository asks, pushes it and moves the local base, in turn with the other merges,
    when `rules.write_refusals` lets WRITER, who holds the open tasks HOLDS_NOW lists for the record and the writer, asked again at the turn; the new commit. A merge that needs the check
    takes in those waiting behind it, so one check serves all, and one CHECK_HOOK lets go passes those that are checked. A change whose commit the base already holds is recorded as merged, by a LookupError that says so."""
    if os.environ.get(turns.HELD):  # a merge ahead may wait for the very turn this one would hold while it waits
        raise model.Refused("a merge takes the machine's turn itself, so start it outside `use-landing.py turn`")
    ready(number, sha, writer, holds_now)  # told before the wait, not after it
    with turn(number, sha, writer.name, lambda own: pass_by(own, holds_now)) as (start, landed), contextlib.ExitStack() as holding:
        if landed:
            return landed
        if (commit := record(number).get("mergeOid")) and tip(sha) in git("log", "-1", "--format=%B", commit).stdout.split()[-2:]:  # a merge before it took this one in
            return commit
        own, machine, vain = start(), None, 0
        while True:
            with moving(number):  # so one it takes in does not pass it meanwhile
                stack = stacked(own, holds_now, not own.get("alone") and faults()["mend"] != number)
                others = [one["change"] for one in stack[1:]]
                start(**{"with": others})
            base, last = stack[0]["base"], stack[-1]["commit"]
            checks = stack[0]["due"]
            if checks and not machine:
                start(queued=True, checks=True)  # its wait for the machine is no part of its own time, and a mend named meanwhile still waits for it
                machine = holding.enter_context(turns.hold(policy.WHOLE_MACHINE, writer.name, [CHECK_HOOK], CHECK_SECONDS + turns.GRACE))
                machine.holds.append(start.hold)
                own = start(queued=False)
                continue  # others may have asked, or the base moved, meanwhile
            if others:
                print(f"change {number} shares one check with change {', '.join(map(str, others))}", file=sys.stderr, flush=True)
            start()
            try:
                if checks:
                    machine.about = {"changes": [number, *others]}
                    check(number, base, last, machine)
                refused = None
            except LookupError as e:
                refused = e
            if not refused:
                with moving(number):
                    if not (now := as_now(stack, holds_now)):
                        continue
                    if moved := now[0]["base"] != base:
                        if not checks:  # it was let go over another base
                            continue
                        if first(base, now[0]["base"], now[-1]["commit"]):
                            vain += 1
                            start(holds=vain >= ROUNDS)
                            continue
                    try:
                        land(now)
                        if checks:
                            if moved:  # by hand maybe, so nothing noted yet that the base holds more than was checked
                                keep_checked(now[0]["entry"]["base"], base, first=True)
                            keep_checked(now[0]["entry"]["base"], base if moved else last)  # the check behind covers what landed beside this one
                            passes()
                        return now[0]["commit"]
                    except Unmoved:
                        raise
                    except LookupError as e:
                        refused = e
            if not others:  # else it may be another's fault, so each is tried alone first
                start()  # the base's run has a time of its own
                raise blamed(number, base, refused, machine) if isinstance(refused, CheckFailed) else refused
            print(f"change {number}: the changes checked together do not land together, whichever is at fault, so each is checked alone now: {refused}", file=sys.stderr, flush=True)
            for one in stack[1:]:
                mark_alone(one["path"])
            own["alone"] = True


class Unmoved(LookupError):
    """The base here did not move to the merges, whatever `origin` took, so its worker reads the base before anything is tried again."""


def mark_alone(path):
    """Notes on the waiting ticket at PATH that its merge shares no check, as it was in one that failed."""
    with contextlib.suppress(FileNotFoundError), path.open("r+") as handle:
        turns.write(handle, {**json.load(handle), "alone": True})


def asked(ticket, holds_now):
    """`ready` for the merge TICKET stands for, under the name of the session that asked."""
    return ready(ticket["change"], ticket["sha"], model.Writer(ticket["by"], model.strict_role(ticket["by"]), ()), holds_now)


def stacked(own, holds_now, shared):
    """The merge of the ticket OWN and, when SHARED and it needs the check, of each ticket behind it that merges cleanly over those before, first to land first, a change once: each its ticket
    with the `entry`, `head` and `named` it was made of, its `base`, the commit before it, its `commit`, released, and its `tags`, and the first with whether its check is `due`. Only OWN's failure is raised."""
    found = [made(own, *asked(own, holds_now))]
    first = found[0]
    first["due"] = due(first["base"], first["entry"], first["commit"])
    if not shared or not first["due"]:
        return found
    holder = worktree_of(first["entry"]["base"])
    clashing = []
    with contextlib.suppress(Exception):  # a forecast ends no merge
        clashing = [ticket["path"] for ticket, clash in forecast() if clash is not None]  # so none passes one before it that this check cannot take
    for ticket in tickets():
        # code from before checks were shared writes no `sha`
        if ticket["path"] <= own["path"] or ticket["path"] in clashing or "sha" not in ticket or ticket.get("alone") or ticket["change"] in [one["change"] for one in found] or clear(ticket, holds_now, own):
            continue  # one that is clear lands by itself, with no wait for this check
        with contextlib.suppress(LookupError, shell.NoAnswer):  # it learns why at its own turn
            entry, base, head, named, _ = asked(ticket, holds_now)
            if entry["base"] == first["entry"]["base"] and base == first["base"] and (tree := merged_tree(found[-1]["commit"], head)[0]):
                one = made(ticket, entry, found[-1]["commit"], head, named, tree)
                # one that changes the hook would have those before it checked by another hook or by none
                if hook(one["commit"]) == hook(first["commit"]) and not (holder and clobbered(holder, one["base"], one["commit"])):
                    found.append(one)
    return found


def made(ticket, entry, base, head, named, tree):
    """TICKET with the released commit on BASE of the merged TREE of HEAD, which merges for the approved NAMED, as `stacked` returns it."""
    number = ticket["change"]
    squashed = git("commit-tree", tree, "-p", base, "-F", "-", stdin=f"{entry['title']} (change {number})\n\n{entry['body'].rstrip()}\n\n{MERGE_LINE} {number} {head} {named}\n")
    if squashed.returncode:
        raise LookupError(f"change {number}: no commit made: {squashed.stderr.strip()}")
    commit, tags = release(number, base, squashed.stdout.strip())
    return {**ticket, "entry": entry, "base": base, "head": head, "named": named, "commit": commit, "tags": tags}


def as_now(stack, holds_now):
    """STACK, whose check took minutes, when each merge of it may still land as it was made; made anew where the base moved, None when they no longer land together, a LookupError when the first may not land."""
    first, waiting, now = stack[0], {ticket["path"] for ticket in tickets()}, []
    for one in stack:
        try:
            entry, base, head, named, _ = asked(one, holds_now)
        except LookupError:
            if one is first:
                raise
            return None
        if one["path"] not in waiting or (head, named, entry["title"], entry["body"]) != (one["head"], one["named"], one["entry"]["title"], one["entry"]["body"]):
            return None
        if base != first["base"]:
            over = now[-1]["commit"] if now else base
            if not (tree := merged_tree(over, head)[0]):
                return None
            now.append(made(one, entry, over, head, named, tree))
    return now or stack


def land(stack):
    """Moves the base at once to the last commit of STACK, with every tag, here and on `origin`, and records each change as merged; run inside a `turn`."""
    number, name, base, commit = stack[0]["change"], stack[0]["entry"]["base"], stack[0]["base"], stack[-1]["commit"]
    tags = {tag: one["commit"] for one in stack for tag in one["tags"]}
    holder = worktree_of(name)
    if holder and (files := clobbered(holder, base, commit)):
        raise LookupError(f"change {number}: {holder} holds uncommitted or untracked files, {', '.join(files[:5])}, which the merge would overwrite; move them aside")
    def untag():
        for tag, tagged in tags.items():  # only this merge names its commits, so a tag on one is its own
            if tip(f"refs/tags/{tag}") == tagged:
                shown("tag", "-d", tag)
    try:
        for tag, tagged in tags.items():
            if (done := shown("tag", tag, tagged)).returncode:
                raise LookupError(f"change {number}: tag {tag} was not made, so nothing was merged: {done.stderr.strip()}")
        pushed = push(number, name, commit, tags)
    except (LookupError, RuntimeError):
        untag()
        raise
    # an autostash would put the person's changes back without what they had staged
    moved = shown("merge", "--ff-only", "--no-autostash", "--quiet", commit, cwd=holder) if holder else shown("update-ref", f"refs/heads/{name}", commit, base)
    landed = tip(f"refs/heads/{name}") == commit
    if pushed or landed:
        for one in stack:
            fields = {"state": "CLOSED", "headRefOid": one["head"], "baseOid": one["base"], "mergeOid": one["commit"], "tags": one["tags"], "mergedAt": shell.stamp()}
            save(one["change"], lambda now, fields=fields: {**now, **fields})
    else:
        untag()
    if not landed:
        raise Unmoved(f"change {number}: {moved.stderr.strip()}; read {name} before you retry" + (f"; {holder} may hold the merge's files, so commit none of them" if holder else ""))


# --- merged changes and pull requests, for cleanup and the heartbeat


def gh(*argv, fields="number,headRefName,headRefOid,mergedAt"):
    """The JSON FIELDS `gh pr ARGV` printed, ARGV opening with `list` or `view`; None when the repository is not on GitHub or the read failed."""
    if not (os.environ.get("GH_REPO") or re.search(r"github\.com[:/]", git("remote", "get-url", "origin").stdout)):
        return None
    try:
        result = subprocess.run(["gh", "pr", *argv, "--json", fields], capture_output=True, text=True, timeout=15)
        return json.loads(result.stdout) if not result.returncode else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def approved_once(entry):
    return model.Verdict.APPROVE in [kept["verdict"] for kept in entry["verdicts"]]


def pulls(state="open", limit=None, branch=None):
    """Changes as `number`, `headRefName`, `headRefOid`, `mergedAt` and, for a record, `approved`, true too once the owner accepted it, and `ready`, whether its newest verdict approves the text it has now, newest first, with merged pull requests whose branch this repository still holds at
    that head unless STATE is open; None outside a repository."""
    found = records(skip=True)
    if found is None:
        return None
    local = [{"number": entry["number"], "headRefName": entry["headRefName"], "mergedAt": entry.get("mergedAt"), "approved": approved_once(entry) or "accepted" in entry,
              "ready": any(rules.approved(entry, kept["sha"]) for kept in entry["verdicts"][-1:]),
              "headRefOid": entry.get("headRefOid") or tip(f"refs/heads/{entry['headRefName']}")}
             for entry in sorted(found, key=lambda entry: (entry["updatedAt"], entry["number"]), reverse=True)
             if state in ("all", entry["state"].lower()) and branch in (None, entry["headRefName"])]
    if state == "open":
        return local[:limit]
    held = set(git("for-each-ref", "--format=%(refname:lstrip=2) %(objectname)", "refs/heads", "refs/remotes/origin").stdout.replace("origin/", "").splitlines())
    remote = gh("list", "--state", "merged", "--search", "sort:updated-desc", "--limit", str(limit or 100), *(["--head", branch] if branch else [])) or []
    return sorted(local + [pull for pull in remote if f"{pull['headRefName']} {pull['headRefOid']}" in held], key=lambda pull: pull["mergedAt"] or "", reverse=True)[:limit]


def merged_heads(branches):
    """The heads of the merged changes: the newest, and each of BRANCHES by its name, since the newest alone would forget an old merge of that branch."""
    return {pull["headRefOid"] for changes in [pulls("closed"), *(pulls("closed", branch=branch) for branch in branches)] for pull in changes if pull["mergedAt"]}


def changed_since(stamp):
    """Whether a change was filed or merged since STAMP (an ISO time), here or as a pull request."""
    if any(entry["updatedAt"] >= stamp for entry in records(skip=True) or []):
        return True
    found = gh("list", "--state", "merged", "--limit", "1", "--search", "sort:updated-desc")
    return bool(found) and found[0]["mergedAt"] >= stamp


# --- worktrees


def add(name, base, branch):
    """Adds the worktree `.claude/worktrees/NAME` on BRANCH made from BASE; a BRANCH that exists moves to BASE only when no commit of it is unlanded."""
    tree, root = shell.worktree(name), shell.main_checkout()
    if not model.owns(name, branch):
        raise LookupError(f"branch {branch} is not {name}'s: name it {name} or {name}-<word>, so its worker owns it")
    ref = f"refs/heads/{branch}"  # the short name would read a tag of the same name
    if not tip(base, root):
        raise LookupError(f"base '{base}' names no commit: pass a branch or a sha.")
    old = tip(ref, root)
    # a squash leaves a branch's commits off the base, so a merged change's head that holds them counts as landed
    if old and not holds(ref, base, root) and not any(holds(ref, head, root) for head in merged_heads([branch])):
        raise LookupError(f"branch {branch} holds commits {base} lacks: read `git log --oneline {base}..{ref}`, land or drop them, or pass another branch.")
    result = git("worktree", "add", "-B" if old else "-b", branch, str(tree), base, cwd=root)
    if result.returncode:
        if old:  # `-B` moves the branch before git finds the folder taken
            git("update-ref", ref, old, cwd=root)
        raise LookupError(result.stderr.strip())
    return tree
