#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Check the Lean 4 model of teamwork's core in `core-proofs/`: it builds with no `sorry` or `axiom`, its ledger gives every row a status,
and every trace replays alike through the Lean `replay` and through the Python core; prints `ok <case>` or `fail <case>: <detail>` per case,
then `PASS` or `FAIL`, and exits 1 on a failure.

usage: replay-core-proofs.py [build] [ledger] [replay]
- build: `lake build` of core-proofs succeeds, its build kept in core-proofs/.lake, and no `.lean` source holds `sorry` or `axiom`
- ledger: every row of core-proofs/ledger.md ends with `proved:`, `case:`, `violated:` or `out of scope:`, and each theorem a `proved:` or
  `violated:` names in backticks is a theorem of the sources
- replay: each trace in core-proofs/traces/, past events picked so that each kind and refusal shows as it first did, with cascade.jsonl a past tree cut short, then the board and the change records of the checkout this runs in, read from the two refs of
  its `.git/teamwork/store.git` as model events, replays through the Lean `replay` and through model.py and rules.py; the `final` and `breaks`
  lines and the refusals both compute must agree, and a disagreement prints the trace and both results
With no case it runs all three. It needs `lake` from elan on PATH, and finds elan's home from that `lake` when HOME is not the owner's.
Standard library only, Python 3.14."""

import collections
import datetime
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import model  # noqa: E402
import rules  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
PACKAGE = HERE / "core-proofs"
TRACES = PACKAGE / "traces"
LEDGER = PACKAGE / "ledger.md"
REPLAY = PACKAGE / ".lake" / "build" / "bin" / "replay"
CASES = ("build", "ledger", "replay")
STATUS = re.compile(r"(?:proved|case|violated|out of scope):\s*\S")
NAMED = re.compile(r"(proved|violated):([^;|]*)")
THEOREM = re.compile(r"^\s*theorem\s+([A-Za-z_][\w'.]*)", re.M)
FORBIDDEN = re.compile(r"\b(sorry|axiom)\b")
WRITER_KINDS = ("resolve", "reopen", "comment", "change", "verdict", "merge", "abandon", "start", "close", "merge_call")  # the events whose refusals the Python core also computes


# ---------------------------------------------------------------- build


def lake():
    """The `lake` command and its environment: elan's home is the folder above the `bin` holding the proxy, since a fixture run's HOME is empty."""
    found = shutil.which("lake")
    if not found:
        return None, None
    environment = dict(os.environ)
    real = pathlib.Path(found).resolve()
    if "ELAN_HOME" not in environment and real.parent.name == "bin" and (real.parent.parent / "toolchains").is_dir():
        environment["ELAN_HOME"] = str(real.parent.parent)
    return found, environment


def check_build():
    command, environment = lake()
    if not command:
        return "no `lake` on PATH; install elan"
    done = subprocess.run([command, "-d", str(PACKAGE), "build"], capture_output=True, text=True, env=environment)
    if done.returncode:
        errors = [line for line in (done.stdout + done.stderr).splitlines() if "error" in line]
        return "lake build: " + "; ".join(errors[:5] or [done.stderr.strip()[-300:]])
    for path in sorted(PACKAGE.rglob("*.lean")):
        if ".lake" in path.parts:
            continue
        for number, line in enumerate(path.read_text().splitlines(), 1):
            if FORBIDDEN.search(line):
                return f"{path.relative_to(PACKAGE)}:{number} holds `{FORBIDDEN.search(line).group(1)}`"
    return None


# ---------------------------------------------------------------- ledger


def theorems():
    return {name for path in PACKAGE.rglob("*.lean") if ".lake" not in path.parts for name in THEOREM.findall(path.read_text())}


def ledger_rows():
    """Each table row and each numbered finding of the ledger, as (its id, its text)."""
    rows = []
    for line in LEDGER.read_text().splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("| ") and cells and re.fullmatch(r"[A-Z]{1,2}\d+", cells[0]):
            rows.append((cells[0], cells[-1]))
        elif re.match(r"^\d+\. ", line):
            rows.append((line.split(".", 1)[0], line))
    return rows


def check_ledger():
    known, faults = theorems(), []
    rows = ledger_rows()
    if not rows:
        return "no rows"
    for row, text in rows:
        if not STATUS.search(text):
            faults.append(f"{row} has no status")
        for kind, names in NAMED.findall(text):
            for name in re.findall(r"`([^`]+)`", names):
                if name not in known:
                    faults.append(f"{row} names `{name}`, which is no theorem")
    return "; ".join(faults[:8]) + (f" and {len(faults) - 8} more" if len(faults) > 8 else "") if faults else None


# ---------------------------------------------------------------- the live board and changes, as extract-traces.py reads them

REF, CHANGES = "refs/teamwork-blackboard", "refs/teamwork-changes"
KEYWORD = re.compile(r"^(BLOCKED|DECIDED|REPORTED):")
FENCE = re.compile(r"^```(teamwork|decision)[ \t]*\n(.*?)^```", re.M | re.S)
STORED = re.compile(r"(?:^|refs/teamwork-blackboard/(?:.*/)?)(\d+)(?:#comment-(\d+))?$")
CITES = re.compile(r"\((?:#|task )(\d{1,18})\)")
TASK_URL = re.compile(r"refs/teamwork-blackboard/(?:[^\s#);,]*/)?(\d{1,18})\b")
MERGE_LINE = "Teamwork-Merge:"
OWN_KEYS = {"kind", "line", "text", "author", "created", "ref"}
MIGRATION_PATHS = 20  # a session's write touches a handful of files; a migration rewrites the board
DONE = re.compile(r"^## Definition of done\n(.*?)(?=^## |\Z)", re.M | re.S)
PART = re.compile(r"^\d+\.\s+\[task\]\s+#(\d+)\s+\S", re.M)
CRITERION = re.compile(r"^(?:\d+\.|[-*])\s+(?:\[[ xX]\]\s+)?\[(\w+)\]", re.M)


def git(common, *argv, data=None):
    done = subprocess.run(["git", f"--git-dir={common}", *argv], input=data, capture_output=True)
    if done.returncode:
        raise LookupError(f"git {argv[0]}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def stored(link):
    found = STORED.search(str(link or ""))
    return [int(found.group(1)), int(found.group(2) or 0)] if found else None


def unfenced(text):
    lines, fenced = [], False
    for line in text.split("\n"):
        fence = bool(re.match(r"^\s*(?:```|~~~)", line))
        lines.append("" if fenced or fence else line)
        fenced ^= fence
    return "\n".join(lines)


def links(body):
    found = DONE.search(unfenced(body))
    done = found.group(1) if found else ""
    return list(dict.fromkeys(int(n) for n in PART.findall(done))), sum(1 for kind in CRITERION.findall(done) if kind != "task")


def utc(when):
    return datetime.datetime.fromisoformat(when).astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha12(text):
    return hashlib.sha256(text.replace("\r\n", "\n").encode()).hexdigest()[:12]


def blobs(common, ids):
    output = git(common, "cat-file", "--batch", data="".join(f"{blob}\n" for blob in ids).encode()) if ids else b""
    texts, at = {}, 0
    for blob in ids:
        end = output.index(b"\n", at)
        size = int(output[at:end].split()[2])
        texts[blob] = output[end + 1:end + 1 + size].decode(errors="replace")
        at = end + 1 + size + 1
    return texts


def place(path):
    parts = path.split("/")
    for at in range(len(parts) - 1, -1, -1):
        if parts[at].isdigit():
            scope, number, rest = "/".join(parts[:at]), int(parts[at]), parts[at + 1:]
            if rest in (["task.json"], ["issue.json"]):
                return scope, number, "task", None
            if rest == ["body.md"]:
                return scope, number, "body", None
            if len(rest) == 2 and rest[0] == "comments" and re.fullmatch(r"\d+\.(json|md)", rest[1]):
                return scope, number, "comment", int(rest[1].split(".")[0])
    return None, None, "other", None


def task_fields(text):
    try:
        record = json.loads(text)
    except ValueError:
        return None
    state = record.get("state")
    if state == "OPEN":
        state = "open"
    elif state == "CLOSED":
        state = "stopped" if record.get("reason") in ("NOT_PLANNED", "not_planned") else "completed"
    return {"title": record.get("title"), "state": state, "depends": record.get("depends") or [], "labels": record.get("labels") or [],
            "commentTimes": record.get("commentTimes"), "form": "old" if "commentTimes" in record or record.get("state") in ("OPEN", "CLOSED") else "new"}


def data_of(fields):
    kept = {}
    for key in ("holders", "by", "asks"):
        if key in fields:
            kept[key] = fields[key]
    if "answers" in fields:
        kept["answers"] = [stored(link) for link in (fields["answers"] if isinstance(fields["answers"], list) else [fields["answers"]])]
    for key in ("supersedes", "again"):
        if fields.get(key):
            kept[key] = stored(fields[key])
    if "decision" in fields:
        kept["decision"] = True
    return kept


def old_fields(text):
    fields = {}
    for _, block in FENCE.findall(text):
        for line in block.splitlines():
            key, _, value = line.partition(":")
            key, value = key.strip().lower(), value.strip()
            if key == "holders":
                fields["holders"] = value.split()
            elif key in ("decided by", "by"):
                fields["by"] = value
            elif key == "answers":
                fields["answers"] = value.split()
            elif key in ("supersedes", "again", "asks"):
                fields[key] = value
            elif key == "decision":
                fields["decision"] = value
    return fields


def comment_event(text, path):
    if path.endswith(".json"):
        try:
            record = json.loads(text)
        except ValueError:
            return {"form": "unreadable"}
        if "kind" not in record:
            if isinstance(record.get("text"), str):
                return {**comment_event(record["text"], path[:-len(".json")] + ".md"), "form": "mid"}
            return {"form": "unreadable"}
        fields = {key: value for key, value in record.items() if key not in OWN_KEYS}
        return {"form": "new", "kind": record["kind"], "author": record.get("author"), **data_of(fields)}
    keyword = KEYWORD.match(text)
    fields = old_fields(text)
    kind = {"BLOCKED": "question", "REPORTED": "report"}.get(keyword and keyword.group(1)) or (("decision" if "decision" in fields else "event") if keyword else "note")
    return {"form": "old", "kind": kind, "author": None, **data_of(fields)}


def board_trace(common):
    """extract-traces.py's board events: filed, comment, state, depends, body and migrated_state, each with its commit's seq and author."""
    commits = git(common, "rev-list", "--reverse", REF).decode().split()
    meta = {}
    for line in git(common, "log", "--format=%H%x00%an%x00%aI", REF).decode().splitlines():
        sha, author, when = line.split("\0")
        meta[sha] = (author, utc(when))
    raw = git(common, "diff-tree", "--stdin", "-r", "-z", "--no-renames", "--root", data="\n".join(commits).encode() + b"\n").decode(errors="surrogateescape")
    changes, current, tokens = [], None, iter(raw.split("\0"))
    for token in tokens:
        if not token:
            continue
        if re.fullmatch(r"[0-9a-f]{40}", token):
            current = [token, []]
            changes.append(current)
        elif token.startswith(":"):
            head, path = token.split(), next(tokens)
            current[1].append((head[3], head[4], path))
    texts = blobs(common, sorted({blob for _, files in changes for blob, status, _ in files if status != "D"}))
    tasks, events, written, seq = {}, [], {}, 0
    for sha, changed in changes:
        seq += 1
        author, when = meta[sha]
        base = {"seq": seq, "committer": author, "at": when}
        migration = author == "teamwork" and len(changed) > MIGRATION_PATHS
        by_task = collections.defaultdict(list)
        for blob, status, path in changed:
            scope, number, part, index = place(path)
            if part != "other":
                by_task[number].append((blob, status, path, part, index))
        for number, items in by_task.items():
            added_task = [item for item in items if item[3] == "task" and item[1] != "D"]
            known = tasks.get(number)
            if added_task:
                fields = task_fields(texts[added_task[0][0]])
                if known is None:
                    known = tasks[number] = {"fields": fields, "body": None, "comments": {}}
                    events.append({**base, "task": number, "event": "filed", "state": fields and fields["state"], "depends": fields and fields["depends"],
                                   "form": fields and fields["form"]})
                else:
                    old, new = known["fields"] or {}, fields or {}
                    resolving = any(item[3] == "comment" and item[1] != "D" and item[4] not in known["comments"] for item in items)
                    if migration and not (resolving and old.get("state") != new.get("state")) and (old.get("state"), old.get("depends")) != (new.get("state"), new.get("depends")):
                        events.append({**base, "task": number, "event": "migrated_state", "to": [new.get("state"), new.get("depends")]})
                    elif old.get("state") != new.get("state"):
                        events.append({**base, "task": number, "event": "state", "verb": "reopen" if new.get("state") == "open" else "resolve", "to": new.get("state")})
                    if old.get("depends") != new.get("depends") and not migration:
                        events.append({**base, "task": number, "event": "depends", "to": new.get("depends")})
                    known["fields"] = fields
            if known is None:
                known = tasks[number] = {"fields": None, "body": None, "comments": {}}
            for blob, status, path, part, index in sorted((item for item in items if item[3] == "body" and item[1] != "D"), key=lambda item: item[2]):
                body_sha = sha12(texts[blob])
                parts, criteria = links(texts[blob])
                if migration:
                    pass
                elif known["body"] is not None and known["body"] != body_sha or known["body"] is None and not added_task:
                    events.append({**base, "task": number, "event": "body", "to": body_sha, "parts": parts, "criteria": criteria})
                elif known["body"] is None:
                    filed = next((event for event in reversed(events) if event["event"] == "filed" and event["seq"] == seq and event["task"] == number), None)
                    if filed is not None:
                        filed.update(body=body_sha, parts=parts, criteria=criteria)
                known["body"] = body_sha
            for blob, status, path, part, index in sorted((item for item in items if item[3] == "comment" and item[1] != "D"), key=lambda item: item[4]):
                form = "json" if path.endswith(".json") else "md"
                event = comment_event(texts[blob], path)
                if index in known["comments"]:
                    if migration or known["comments"][index][0] != form:
                        first = written[(number, index)]
                        first.update({key: value for key, value in event.items() if key != "form" and (key != "author" or value)})
                else:
                    made = {**base, "task": number, "event": "comment", "index": index, **event, "author": event.get("author") or author}
                    written[(number, index)] = made
                    events.append(made)
                known["comments"][index] = (form, blob)
    return events


def cited(entry):
    return sorted({int(number) for number in CITES.findall(entry["title"]) or TASK_URL.findall(entry["body"])[:1]})


def change_trace(common, store):
    """extract-traces.py's change events: filed, verdict, merged or abandoned, the `Teamwork-Merge:` commit that landed it, and the record's state."""
    merges, entries = collections.defaultdict(list), []
    kept = subprocess.run(["git", f"--git-dir={store}", "ls-tree", "--format=%(objectname)", CHANGES], capture_output=True, text=True).stdout.split()
    for text in blobs(store, kept).values() if kept else ():
        try:
            entries.append(json.loads(text))
        except ValueError:
            continue
    entries.sort(key=lambda entry: entry["number"])
    for base in sorted({entry.get("base") or "main" for entry in entries}):
        done = subprocess.run(["git", f"--git-dir={common}", "log", "-z", "--format=%H%x00%aI%x00%B", f"--grep={MERGE_LINE}", f"refs/heads/{base}"], capture_output=True)
        fields = done.stdout.decode(errors="replace").split("\0")
        for at in range(0, len(fields) - 2, 3):
            message = fields[at + 2]
            last = message.strip().splitlines()[-1].split() if message.strip() else []
            if last[:1] == [MERGE_LINE] and len(last) == 4 and last[1].isdigit():
                merges[int(last[1])].append({"at": utc(fields[at + 1]), "head": last[2], "named": last[3]})
    events = []
    for entry in entries:
        number = entry["number"]
        own = [{"change": number, "event": "filed", "at": entry.get("createdAt"), "branch": entry["headRefName"], "base": entry["base"], "cites": sorted(rules.cited(entry))}]
        for k, kept in enumerate(entry.get("verdicts", [])):
            own.append({"change": number, "event": "verdict", "at": kept.get("at"), "order": k, "sha": kept["sha"], "verdict": kept["verdict"]})
        if entry.get("mergeOid"):
            own.append({"change": number, "event": "merged", "at": entry.get("mergedAt"), "head": entry.get("headRefOid")})
        elif entry["state"] == "CLOSED":
            own.append({"change": number, "event": "abandoned", "at": entry.get("closedAt"), "head": entry.get("headRefOid")})
        for found in merges.get(number, []):
            own.append({"change": number, "event": "merge_commit", **found})
        own.append({"change": number, "event": "snapshot", "at": entry.get("updatedAt"), "state": entry["state"]})
        rank = {"filed": 0, "verdict": 1, "merge_commit": 2, "merged": 3, "abandoned": 3, "snapshot": 4}
        own.sort(key=lambda event: (event.get("at") or "", rank[event["event"]], event.get("order", 0)))
        events += own
    return events


def live_events():
    """The model events of this checkout's board and change records, or None with the reason when it has none."""
    done = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--path-format=absolute", "--git-common-dir"], capture_output=True, text=True)
    if done.returncode:
        return None, "not in a git checkout"
    common = pathlib.Path(done.stdout.strip())
    store = common / "teamwork" / "store.git"
    if subprocess.run(["git", f"--git-dir={store}", "rev-parse", "--verify", "--quiet", REF], capture_output=True).returncode:
        return None, f"no board in {store}"
    return normalize(board_trace(store), change_trace(common, store), []), None


# ---------------------------------------------------------------- raw traces as model events, every name, branch and sha made a token


class Tokens:
    """Stand-ins that keep what the model reads of a name: its form and role, `owns` between a name and a branch, and sha equality."""

    def __init__(self, names):
        self.words, self.kept, self.branches, self.shas, self.namer = {}, {}, {}, {}, {}
        self.names = sorted({name for name in names if name}, key=len, reverse=True)

    def name(self, text):
        if not text or text in ("owner", "manager"):
            return text or ""
        if text not in self.kept:
            found = model.NAME_FORM.fullmatch(text)
            role = model.role_of(text)
            if found:
                word = self.words.setdefault(found.group(1), f"p{len(self.words) + 1}")
                self.kept[text] = f"{word}-{found.group(2)}{found.group(3) or ''}"
            elif role:
                self.kept[text] = f"U{len(self.kept) + 1}-{role}"
            else:
                self.kept[text] = f"u{len(self.kept) + 1}"
        return self.kept[text]

    def branch(self, text):
        if text not in self.branches:
            prefix, _, last = text.rpartition("/")
            head = f"f{len(self.branches) + 1}/" if prefix else ""
            mark = f"w{len(self.branches) + 1}"
            owner = next((name for name in self.names if last == name or last.startswith(name + "-")), None)
            before = next((name for name in self.names if last.endswith("-" + name)), None)
            self.namer[text] = self.name(owner or before or "")  # the session a branch names filed and merged its change
            if owner:
                self.branches[text] = head + self.name(owner) + ("" if last == owner else f"-{mark}")
            elif before:
                self.branches[text] = head + f"{mark}-" + self.name(before)
            else:
                self.branches[text] = head + f"b{len(self.branches) + 1}"
        return self.branches[text]

    def sha(self, text):
        return self.shas.setdefault(text or "", f"h{len(self.shas) + 1}")


def ref_pair(value):
    return value if isinstance(value, list) and len(value) == 2 and all(isinstance(n, int) for n in value) else [0, 0]


def depth(number, parent):
    seen, at = 0, number
    while at in parent and seen < 64:
        at, seen = parent[at], seen + 1
    return seen


def board_events(raw, tokens):
    """The board's raw events as (time, model event), a commit's state events ordered as its cascade runs: a part before the parent it completes,
    and the commits' times never running back, so the board keeps its commit order."""
    out, parts, by_seq, clock = [], {}, collections.defaultdict(list), ""
    for event in raw:
        by_seq[event["seq"]].append(event)
    order = {"filed": 0, "migrated_state": 0, "body": 1, "depends": 2, "comment": 3, "state": 4}
    for seq in sorted(by_seq):
        commit = [event for event in by_seq[seq] if event["event"] in order]
        for event in commit:
            if event["event"] in ("filed", "body") and event.get("parts") is not None:
                parts[event["task"]] = event.get("parts") or []
        parent = {part: owner for owner, named in sorted(parts.items()) for part in named}
        commit.sort(key=lambda event: (order[event["event"]], -depth(event["task"], parent) if event.get("to") == "completed" else 0))
        clock = max([clock] + [moment(event.get("at")) for event in commit])
        for event in commit:
            kind, number, by = event["event"], event["task"], tokens.name(event.get("committer"))
            if kind == "filed":
                legacy = seq == 1 or event.get("form") != "new" or event.get("state") != "open"
                fields = {"task": number, "parts": event.get("parts") or [], "criteria": event.get("criteria") or 0, "depends": event.get("depends") or []}
                out.append((clock, {"e": "import", "seq": seq, **fields, "state": event.get("state") or "open"} if legacy else {"e": "file", "seq": seq, **fields, "by": by}))
            elif kind == "migrated_state":
                out.append((clock, {"e": "import", "seq": seq, "task": number, "state": event["to"][0] or "open", "parts": parts.get(number, []), "criteria": 0,
                            "depends": event["to"][1] or []}))
            elif kind == "body":
                out.append((clock, {"e": "body", "seq": seq, "task": number, "parts": event.get("parts") or [], "criteria": event.get("criteria") or 0, "by": by}))
            elif kind == "depends":
                out.append((clock, {"e": "depends", "seq": seq, "task": number, "depends": event.get("to") or [], "by": by}))
            elif kind == "state":
                out.append((clock, {"e": "reopen", "seq": seq, "task": number, "by": by} if event["to"] == "open" else
                           {"e": "resolve", "seq": seq, "task": number, "to": event["to"], "by": by}))
            elif kind == "comment":
                made = {"e": "comment", "seq": seq, "task": number, "index": event["index"], "kind": event.get("kind") or "note",
                        "by": tokens.name(event.get("author"))}
                if event.get("form") != "new":
                    made["legacy"] = True
                if isinstance(event.get("holders"), list):
                    made["holders"] = [tokens.name(name) for name in event["holders"]]
                if "by" in event or made["kind"] == "decision":
                    made["decider"] = tokens.name(event.get("by") or "")
                if event.get("asks") == "owner":
                    made["asks"] = "owner"
                if "answers" in event:
                    made["answers"] = [ref_pair(ref) for ref in event["answers"] if ref]
                for key in ("again", "supersedes"):
                    if key in event:
                        made[key] = ref_pair(event[key])
                out.append((clock, made))
    return out


def change_events(raw, tokens):
    """The change records' raw events as (time, model event), each change's times never running back."""
    out, named, clock, branches, cites = [], {}, {}, {}, {}
    for event in raw:
        if event["event"] == "merge_commit":
            named.setdefault(event["change"], event["named"])
        elif event["event"] == "filed":
            branches[event["change"]] = event["branch"]
            cites[event["change"]] = event.get("cites", [])
    for event in raw:
        number, kind = event["change"], event["event"]
        clock[number] = at = max(clock.get(number, ""), moment(event.get("at")))
        if kind == "filed":
            out.append((at, {"e": "change", "change": number, "branch": tokens.branch(event["branch"]), "base": tokens.branch(event["base"]),
                             "by": tokens.namer[event["branch"]], "cites": event.get("cites", [])}))
        elif kind == "verdict":
            out.append((at, {"e": "verdict", "change": number, "sha": tokens.sha(event["sha"]), "approve": event["verdict"] == "approve"}))
        elif kind == "merged":
            head = tokens.sha(event.get("head"))
            out.append((at, {"e": "merge", "change": number, "head": head, "named": tokens.sha(named[number]) if number in named else head,
                             "by": tokens.namer.get(branches.get(number), ""), "cites": cites.get(number, [])}))
        elif kind == "abandoned":
            out.append((at, {"e": "abandon", "change": number}))
        elif kind == "snapshot":
            out.append((at, {"e": "record", "change": number, "state": event["state"]}))
    return out


def session_events(raw, tokens):
    """Each named session's first sight, and the starts, closes and merges its calls made that exited 0, outside a scratch repository."""
    out, seen, clock = [], set(), {}
    for event in raw:
        name = event.get("name")
        if event.get("probe") or not name:
            continue
        clock[name] = at = max(clock.get(name, ""), moment(event.get("at")))
        if name not in seen:
            seen.add(name)
            out.append((at, {"e": "seen", "name": tokens.name(name)}))
        if event["event"] != "call" or event.get("exit") != 0:
            continue
        for call in event["calls"]:
            if call.get("scratch"):
                continue
            if call["script"] == "start-session.py" and call.get("name"):
                out.append((at, {"e": "start", "name": tokens.name(call["name"]), "role": call.get("role") or "", "assigned": bool(call.get("task")),
                            "manager": tokens.name(call.get("manager") or name)}))
            elif call["script"] == "close-session.py":
                for closed in call.get("names") or []:
                    if not closed.startswith("-"):
                        out.append((at, {"e": "close", "name": tokens.name(closed), "by": tokens.name(name), "force": bool((call.get("flags") or {}).get("--force"))}))
            elif call["script"] == "use-landing.py" and call.get("op") == "merge" and str(call.get("change", "")).isdigit():
                out.append((at, {"e": "merge_call", "by": tokens.name(name), "change": int(call["change"])}))
    return out


def moment(text):
    return (text or "")[:19].ljust(19, "0")


def normalize(board, changes, sessions):
    """BOARD, CHANGES and SESSIONS, raw events as extract-traces.py writes them, as one ordered stream of model events: each source keeps its own
    order, and the sources interleave by time, a board commit first at a tie."""
    names = {event.get(key) for event in board for key in ("committer", "author", "by")}
    names |= {name for event in board for name in event.get("holders") or [] if isinstance(name, str)}
    names |= {event.get("name") for event in sessions} | {call.get(key) for event in sessions for call in event.get("calls", []) for key in ("name", "manager")}
    tokens = Tokens(name for name in names if isinstance(name, str) and model.role_of(name))
    timed = [(at, rank, k, event) for rank, pairs in enumerate((board_events(board, tokens), change_events(changes, tokens), session_events(sessions, tokens)))
             for k, (at, event) in enumerate(pairs)]
    cites = {event["change"]: event["cites"] for _, _, _, event in timed if event["e"] == "change"}
    for _, _, _, event in timed:
        if event["e"] == "merge_call":  # the tasks the change cites, whose holder may merge it too
            event["cites"] = cites.get(event["change"], [])
    return [event for _, _, _, event in sorted(timed, key=lambda item: item[:3])]


# ---------------------------------------------------------------- the Python core's replay


class Mirror:
    """The same model events through model.py and rules.py: a comment's refusals by `rules.write_refusals`, `model.decision_refusals` and the park
    rule over `model.status`, a merge's by `rules.approved` and `rules.sent_back_after`, an abandon's by `rules.write_refusals`, a task's final
    state by `model.status` and `model.open_questions`; a task's state follows the board's records as written."""

    def __init__(self):
        self.tasks, self.changes, self.sessions, self.lines = {}, {}, {}, []
        self.seq, self.moved, self.refs = None, set(), {}  # refs: each trace comment's ref to the model's, which a close's hold comments shift

    def view(self, number, parents=None):
        task = self.tasks[number]
        return {"number": number, "state": task["state"], "body": None, "comments": task["comments"], "parent": (parents or {}).get(number)}

    def views(self):
        """Every task as `model.decision_refusals` reads a tree, each with the first task whose body names it as its parent."""
        parents = {}
        for owner, task in sorted(self.tasks.items(), reverse=True):
            parents.update({part: owner for part in task["parts"]})
        return {number: self.view(number, parents) for number in self.tasks}

    def comment(self, label, event):
        number = event["task"]
        if number not in self.tasks:
            return None if event.get("legacy") else self.lines.append(f"refuse {label}")
        task = self.tasks[number]
        fields = {key: event[key] for key in ("holders", "asks") if key in event}
        if "decider" in event:
            fields["by"] = event["decider"]
        moved = lambda ref: "{}#comment-{}".format(*self.refs.get(tuple(ref), tuple(ref)))
        if "answers" in event:
            fields["answers"] = [moved(ref) for ref in event["answers"]]
        for key in ("again", "supersedes"):
            if key in event:
                fields[key] = moved(event[key])
        if event["kind"] == "decision":
            fields["decision"] = True
        author = event["by"]
        k = len(task["comments"]) + 1
        made = {"kind": event["kind"], "fields": fields, "author": author, "created": "", "ref": f"{number}#comment-{k}", "url": f"{number}#comment-{k}",
                "line": "", "text": ""}
        if not event.get("legacy"):
            writer = model.Writer(author, model.strict_role(author), ("owner words",))
            found = rules.write_refusals("comment", number, {**fields, "text": "> owner words"}, writer)
            names = fields.get("holders")
            if names is not None:
                if model.PARK_HOLDER in names:
                    found += [] if names == [model.PARK_HOLDER] else ["owner holds alone"]
                elif fields.get("by") != model.PARK_HOLDER and model.status(self.view(number)).parked:
                    found.append("only the owner's word unparks")
            if event["kind"] == "decision":
                found += model.decision_refusals(number, fields, self.views())
            if found or task["state"] != "open" and names is not None:
                return self.lines.append(f"refuse {label}")
        task["comments"].append(made)
        self.refs[number, event["index"]] = (number, k)

    def merge(self, label, event):
        entry = self.changes.get(event["change"])
        if not entry or entry["state"] != "OPEN" or rules.write_refusals("merge", event["change"], {**entry, "held": self.holding(event["by"])}, self.writer(event["by"])):
            return self.lines.append(f"refuse {label}")
        named, head = event["named"], event["head"]
        if not rules.approved(entry, named) or head != named and rules.sent_back_after(entry, named) is not None:
            return self.lines.append(f"refuse {label}")
        entry.update(state="MERGED", landed=head)

    def move(self, label, event):
        """A resolve or reopen: refused on a closed task, or completing one with a part not closed as completed by `model.completed`, unless an
        earlier write of its commit already moved it there."""
        number, target = event["task"], event.get("to", "open")
        task = self.tasks.get(number)
        if task is None:
            return self.lines.append(f"refuse {label}")
        if event["seq"] != self.seq:
            self.seq, self.moved = event["seq"], set()
        if task["state"] == target and number in self.moved:
            return None
        if event["e"] == "resolve" and (task["state"] != "open" or target == "completed" and
                                         not all(part in self.tasks and model.completed(self.tasks[part]) for part in task["parts"])):
            return self.lines.append(f"refuse {label}")
        task["state"] = target
        self.moved.add(number)

    @staticmethod
    def writer(name):
        return model.Writer(name, model.strict_role(name), ())

    def holding(self, name):
        return [number for number, task in self.tasks.items() if task["state"] == "open" and rules.holds(self.view(number), name)]

    def handle(self, i, event):
        kind = event["e"]
        label = f"{i} {kind} " + (f"change {event['change']}" if "change" in event else f"#{event.get('task', 0)}")
        number = event.get("task")
        if kind == "import":
            task = self.tasks.setdefault(number, {"comments": []})
            task.update(state=event["state"], parts=event["parts"], criteria=event["criteria"], depends=event["depends"])
        elif kind == "file":
            self.tasks.setdefault(number, {"comments": []}).update(state="open", parts=event["parts"], criteria=event["criteria"], depends=event["depends"])
        elif kind == "body" and number in self.tasks:
            self.tasks[number].update(parts=event["parts"], criteria=event["criteria"])
        elif kind == "depends" and number in self.tasks:
            self.tasks[number]["depends"] = event["depends"]
        elif kind in ("resolve", "reopen"):
            self.move(label, event)
        elif kind == "comment":
            self.comment(label, event)
        elif kind == "change":
            if event["change"] in self.changes or rules.write_refusals("change", None, {"headRefName": event["branch"]}, self.writer(event["by"])) \
                    or any(entry["headRefName"] == event["branch"] and entry["state"] == "OPEN" for entry in self.changes.values()):
                return self.lines.append(f"refuse {label}")
            self.changes[event["change"]] = {"number": event["change"], "headRefName": event["branch"], "base": event["base"], "state": "OPEN", "verdicts": [], "landed": None,
                                             "title": "".join(f"(task {task})" for task in event.get("cites", [])), "body": ""}
        elif kind == "verdict":
            entry = self.changes.get(event["change"])
            if not entry or entry["state"] != "OPEN":
                return self.lines.append(f"refuse {label}")
            entry["verdicts"].append({"sha": event["sha"], "verdict": model.Verdict.APPROVE if event["approve"] else model.Verdict.FIX})
        elif kind == "merge":
            self.merge(label, event)
        elif kind == "abandon":
            entry = self.changes.get(event["change"])
            if not entry or entry["state"] != "OPEN" or rules.write_refusals("abandon", event["change"], entry, model.Writer("manager", model.Role.MANAGER, ())):
                return self.lines.append(f"refuse {label}")
            entry["state"] = "ABANDONED"
        elif kind == "record":
            entry = self.changes.get(event["change"])
            shown = "absent" if entry is None else "OPEN" if entry["state"] == "OPEN" else "CLOSED"
            if shown != event["state"]:
                self.lines.append(f"breaks {label} A2")
        elif kind == "seen":
            self.sessions[event["name"]] = "live"
        elif kind == "start":
            name, role, manager = event["name"], event["role"], event.get("manager")
            if self.sessions.get(name) in ("live", "starting") or model.strict_role(name) != role or role == "worker" and not event["assigned"] \
                    or role != "manager" and self.sessions.get(manager) != "live":
                return self.lines.append(f"refuse {label}")
            self.sessions[name] = "live"
        elif kind == "close":
            name = event["name"]
            held = self.holding(name)
            if event["by"] != name and not event["force"] and any(model.open_questions(self.view(number)) for number in held) or event.get("live"):
                return self.lines.append(f"refuse {label}")  # `live`: the session outlasted the wait, so nothing closed
            self.sessions[name] = "closed"
            for number in held:  # the close drops its name from each open task it holds, by a hold comment
                comments = self.tasks[number]["comments"]
                names = [one for one in model.holder_values(self.view(number))[-1] if one != name]
                comments.append({"kind": "event", "fields": {"holders": names}, "author": event["by"], "created": "", "ref": f"{number}#comment-{len(comments) + 1}",
                                 "url": f"{number}#comment-{len(comments) + 1}", "line": "", "text": ""})
        elif kind == "merge_call":
            entry = self.changes.get(event["change"])
            if entry and rules.write_refusals("merge", event["change"], {**entry, "held": self.holding(event["by"])}, self.writer(event["by"])):
                self.lines.append(f"refuse {label}")

    def finals(self):
        out = []
        for number, task in sorted(self.tasks.items()):
            view = self.view(number)
            blocked = lambda one: [d for d in one["depends"] if not (d in self.tasks and model.completed(self.tasks[d]))]
            status = model.status(view, blocked(task), None, [bool(blocked(self.tasks[p])) for p in task["parts"] if p in self.tasks and self.tasks[p]["state"] == "open"])
            holders = "none" if status.recorded is None else ",".join(status.recorded) or "-"
            out.append(f"final task {number} state={task['state']} holders={holders} parked={int(status.parked)} questions={len(model.open_questions(view))} "
                       f"owner={int(status.owner_since is not None)} wait={status.wait.value}")
        for number, entry in sorted(self.changes.items()):
            approved = "-" if entry["landed"] is None else str(int(rules.approved(entry, entry["landed"])))
            out.append(f"final change {number} state={entry['state'].lower()} verdicts={len(entry['verdicts'])} approved={approved}")
        out += sorted(f"final session {name} state={state}" for name, state in self.sessions.items())
        return out


def python_lines(events):
    mirror = Mirror()
    for i, event in enumerate(events, 1):
        mirror.handle(i, event)
    return mirror.lines + mirror.finals()


def comparable(lines):
    """The lines both sides compute: each `final`, each `breaks` label and rule, and each refusal of an event the Python core also gates."""
    kept = collections.Counter()
    for line in lines:
        if line.startswith("final "):
            kept[line] += 1
        elif line.startswith("breaks "):
            kept[line.split(":")[0]] += 1
        elif line.startswith("refuse ") and line.split()[2] in WRITER_KINDS:
            kept[line.split(":")[0]] += 1
    return kept


def lean_lines(events):
    done = subprocess.run([str(REPLAY)], input="".join(json.dumps(event) + "\n" for event in events), capture_output=True, text=True)
    if done.returncode:
        raise RuntimeError(f"replay exited {done.returncode}: {done.stderr.strip()[-300:]}")
    return done.stdout.splitlines()


def replay_one(name, events):
    """(a summary, the disagreement) of one trace."""
    lean, python = lean_lines(events), python_lines(events)
    left, right = comparable(lean), comparable(python)
    refused = collections.Counter(line.split()[2] for line in lean if line.startswith("refuse "))
    broken = collections.Counter(next(word for word in line.split(":")[0].split() if re.fullmatch(r"[AD]\d+", word)) for line in lean if line.startswith("breaks "))
    finals = sum(line.startswith("final ") for line in lean)
    summary = f"{name}: {len(events)} events, {finals} final states, refused {dict(sorted(refused.items()))}, breaks {dict(sorted(broken.items()))}"
    if left == right:
        return summary, None
    only_lean, only_python = sorted((left - right).elements()), sorted((right - left).elements())
    return summary, f"{name}: Lean alone {only_lean[:6]}; Python alone {only_python[:6]}"


def check_replay():
    if not REPLAY.exists():
        return "no replay exe; run the build case first", []
    faults, summaries = [], []
    traces = sorted(TRACES.glob("*.jsonl"))
    if not traces:
        faults.append(f"no traces in {TRACES.relative_to(HERE)}")
    for path in traces:
        events = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        summary, fault = replay_one(path.name, events)
        summaries.append(summary)
        faults += [fault] if fault else []
    try:
        events, reason = live_events()
    except LookupError as e:
        events, reason = None, str(e)
    if events is None:
        summaries.append(f"live board: skipped, {reason}")
    else:
        summary, fault = replay_one("live board and changes", events)
        summaries.append(summary)
        faults += [fault] if fault else []
    return ("; ".join(faults) if faults else None), summaries


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if any(arg not in CASES for arg in args):
        print(__doc__, file=sys.stderr)
        return 2
    failed = False
    for case in args or CASES:
        notes = []
        if case == "build":
            fault = check_build()
        elif case == "ledger":
            fault = check_ledger()
        else:
            fault, notes = check_replay()
        for note in notes:
            print(f"  {note}")
        print(f"fail {case}: {fault}" if fault else f"ok {case}")
        failed |= bool(fault)
    print("FAIL" if failed else "PASS")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
