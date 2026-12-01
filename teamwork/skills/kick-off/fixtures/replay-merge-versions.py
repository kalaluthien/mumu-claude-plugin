#!/usr/bin/env python3
"""Merge three workers' changes to one plugin through use-landing.py in a scratch repository holding this repository's `.github/plan-release.py`, and print
`ok <step>` or `fail <step>: <what differed>` for each step, then `PASS` or `FAIL`; exit 1 on any fail.

usage: replay-merge-versions.py [--verbose]
`--verbose` also prints each command's output.
- branch-listed: the repository's unreleased-plugin lister passes on a worker's branch that leaves `version` alone, since its merge releases it
- unbumped: a change that leaves `version` as it was merges as the next patch version, tagged so, the manifest's other bytes kept (its CRLF line ends and
  a nested `version` too) and its file mode, the merge message as the change's, an unchanged plugin untagged
- claimed: a change started before that merge, which claimed the same number ahead, merges as the patch version after it
- chosen: a change whose author set a higher free version merges with that version
- taken: a change whose author set a version another tag holds merges as the patch version above the highest tag
- untagged-base: a change on a base whose `version` no tag holds merges as the patch version above the base's
- unreadable-base: a change that gives a dotted `version` to a plugin whose base `version` is none merges with it
- new-plugin: a change adding a plugin merges with the version it holds
- unnamed: a change whose manifest lost its `name` is refused, `main` and its tags as they were
- odd-key: a change whose manifest writes `version` escaped, or twice, is refused, `main` and its tags as they were, since its byte edit and its parse disagree
- two-arguments: the hook called without a folder refuses an unbumped change and a taken tag, and a call it cannot read exits 2
- no-hook: with no release hook, the merge still lands, untagged and unchanged, its message the change's
- main-listed: the lister names a plugin changed on `main` with no merge, and reads HEAD in a repository with no `main`
- refused-file: a hook that writes a file git refuses to commit refuses the merge, `main` and its tags as they were
With no `.github/plan-release.py` beside this plugin, it prints `ok no-hook` and `ok refused-file` alone."""
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402

PLUGIN = pathlib.Path(__file__).resolve().parents[3]
LANDING = PLUGIN / "skills" / "kick-off" / "references" / "adapters" / "landing-git" / "scripts" / "use-landing.py"
HOOK = PLUGIN.parent / ".github" / "plan-release.py"
LISTER = PLUGIN.parent / ".github" / "list-unreleased.py"
REFUSED_HOOK = "import pathlib, sys\npathlib.Path(sys.argv[3], 'x', '.git').mkdir(parents=True)\npathlib.Path(sys.argv[3], 'x', '.git', 'y').write_text('y')\n"
TEAM = (replay_probe.agent("teamwork-manager", 1, "working"),)
MANIFEST = '{\r\n  "name": "alpha",\r\n  "meta": {"version": "9.9.9"},\r\n  "version": "%s",\r\n  "license": "Apache-2.0"\r\n}\r\n'
MESSAGE = "Change unbumped-worker (change 1)\n\nCloses #1\n"
VERBOSE = False


def run(sandbox, argv):
    done = sandbox.run(argv, timeout=60)
    if VERBOSE:
        print(f"$ {' '.join(map(str, argv))}\n{done.stdout}{done.stderr}", file=sys.stderr)
    return done.returncode, (done.stdout + done.stderr).strip()


def commit(sandbox, cwd, files):
    for name, text in files.items():
        (cwd / name).parent.mkdir(parents=True, exist_ok=True)
        (cwd / name).write_text(text)
    sandbox.git("add", ".", cwd=cwd)
    sandbox.git("commit", "-qm", f"write {', '.join(files)}", cwd=cwd)


def worker(sandbox, name, files):
    tree = sandbox.repository / ".claude" / "worktrees" / name
    sandbox.git("worktree", "add", "-q", "-b", name, tree, "main")
    commit(sandbox, tree, files)
    return sandbox.git("rev-parse", name).strip()


def land(sandbox, name, body):
    head = sandbox.git("rev-parse", name).strip()
    run(sandbox, [LANDING, "change", name, f"Change {name}", body])
    number = len(list((sandbox.repository / ".teamwork" / "changes").glob("*.json")))
    return run(sandbox, [LANDING, "merge", str(number), head])


def merged_as(sandbox):
    """The raw message of main's tip and the mode of its alpha manifest, bytes kept, since a text read would hide a changed line end."""
    raw = subprocess.run(["git", "cat-file", "commit", "main"], cwd=sandbox.repository, env=sandbox.environment, capture_output=True).stdout
    return raw.split(b"\n\n", 1)[1].decode(), sandbox.git("ls-tree", "main", "alpha/.claude-plugin/plugin.json").split()[0]


def state(sandbox):
    """The version in main's alpha manifest and the tags on main's tip."""
    shown = sandbox.git("show", "main:alpha/.claude-plugin/plugin.json")
    return json.loads(shown)["version"], sorted(sandbox.git("tag", "--points-at", "main").split()), shown


def scenario(sandbox, cases, hook):
    """HOOK is `real`, this repository's release hook, `none` or `refused`, one that writes a file git refuses."""
    repository = sandbox.repository
    files = {"alpha/.claude-plugin/plugin.json": MANIFEST % "1.0.0", "alpha/a.txt": "one\n", "beta/.claude-plugin/plugin.json": '{"name": "beta", "version": "3.1.0"}\n'}
    if hook != "none":
        files[".github/plan-release.py"] = HOOK.read_text() if hook == "real" else REFUSED_HOOK
    if hook == "real":
        files[".github/list-unreleased.py"] = LISTER.read_text()
    commit(sandbox, repository, files)
    sandbox.git("tag", "alpha-v1.0.0")
    sandbox.git("tag", "beta-v3.1.0")
    body = replay_probe.write_text(sandbox.work, "body.md", "Closes #1\n")
    worker(sandbox, "unbumped-worker", {"alpha/a.txt": "two\n"})
    worker(sandbox, "claimed-worker", {"alpha/b.txt": "three\n", "alpha/.claude-plugin/plugin.json": MANIFEST % "1.0.1"})
    if hook == "none":
        code, out = land(sandbox, "unbumped-worker", body)
        version, tags, _ = state(sandbox)
        cases.step("no-hook", code == 0 and version == "1.0.0" and tags == [] and (repository / "alpha/a.txt").read_text() == "two\n"
                   and merged_as(sandbox)[0] == MESSAGE, f"exit {code}: {out}; {merged_as(sandbox)}")
        return
    if hook == "refused":
        before = sandbox.git("rev-parse", "main")
        code, out = land(sandbox, "unbumped-worker", body)
        cases.step("refused-file", code == 1 and "not committed" in out and sandbox.git("rev-parse", "main") == before
                   and sorted(sandbox.git("tag").split()) == ["alpha-v1.0.0", "beta-v3.1.0"], f"exit {code}: {out}")
        return
    direct = [sys.executable, repository / ".github" / "plan-release.py"]
    listed = run(sandbox, [sys.executable, repository / ".claude" / "worktrees" / "unbumped-worker" / ".github" / "list-unreleased.py"])
    cases.step("branch-listed", listed[0] == 0 and listed[1].endswith("2 plugins, 0 unreleased"), listed)

    code, out = land(sandbox, "unbumped-worker", body)
    version, tags, _ = state(sandbox)
    cases.step("unbumped", code == 0 and version == "1.0.1" and tags == ["alpha-v1.0.1"] and merged_as(sandbox) == (MESSAGE, "100644")
               and (repository / "alpha/.claude-plugin/plugin.json").read_bytes() == (MANIFEST % "1.0.1").encode() and (repository / "alpha/a.txt").read_text() == "two\n"
               and sandbox.git("rev-list", "--count", "main").strip() == "2" and not sandbox.git("status", "--porcelain", "--", "alpha").strip(),
               f"exit {code}: {out}; version {version}, tags {tags}; {merged_as(sandbox)}; {(repository / 'alpha/.claude-plugin/plugin.json').read_bytes()!r}")

    code, out = land(sandbox, "claimed-worker", body)
    version, tags, _ = state(sandbox)
    cases.step("claimed", code == 0 and version == "1.0.2" and tags == ["alpha-v1.0.2"] and (repository / "alpha/b.txt").exists(),
               f"exit {code}: {out}; version {version}, tags {tags}")

    worker(sandbox, "chosen-worker", {"alpha/c.txt": "four\n", "alpha/.claude-plugin/plugin.json": MANIFEST % "1.1.0"})
    code, out = land(sandbox, "chosen-worker", body)
    version, tags, _ = state(sandbox)
    cases.step("chosen", code == 0 and version == "1.1.0" and tags == ["alpha-v1.1.0"], f"exit {code}: {out}; version {version}, tags {tags}")

    sandbox.git("tag", "alpha-v1.2.0", "main~3")
    sandbox.git("tag", "alpha-v1.3.0", "main~3")
    worker(sandbox, "taken-worker", {"alpha/d.txt": "five\n", "alpha/.claude-plugin/plugin.json": MANIFEST % "1.2.0"})
    stale = run(sandbox, [*direct, "main", "unbumped-worker"])
    taken = run(sandbox, [*direct, "main", "taken-worker"])
    unread = run(sandbox, [*direct, "main"]), run(sandbox, [*direct, "-x", "main", "taken-worker"])
    cases.step("two-arguments", stale[0] == 1 and "not above 1.1.0" in stale[1] and taken[0] == 1 and "alpha-v1.2.0 is taken" in taken[1]
               and [code for code, _ in unread] == [2, 2], f"{stale} {taken} {unread}")
    code, out = land(sandbox, "taken-worker", body)
    version, tags, _ = state(sandbox)
    cases.step("taken", code == 0 and version == "1.3.1" and tags == ["alpha-v1.3.1"], f"exit {code}: {out}; version {version}, tags {tags}")

    commit(sandbox, repository, {"alpha/.claude-plugin/plugin.json": MANIFEST % "1.4.0"})
    worker(sandbox, "untagged-base-worker", {"alpha/e.txt": "six\n"})
    code, out = land(sandbox, "untagged-base-worker", body)
    version, tags, _ = state(sandbox)
    cases.step("untagged-base", code == 0 and version == "1.4.1" and tags == ["alpha-v1.4.1"], f"exit {code}: {out}; version {version}, tags {tags}")

    commit(sandbox, repository, {"beta/.claude-plugin/plugin.json": '{"name": "beta", "version": "next"}\n'})
    worker(sandbox, "unreadable-base-worker", {"beta/.claude-plugin/plugin.json": '{"name": "beta", "version": "3.2.0"}\n'})
    code, out = land(sandbox, "unreadable-base-worker", body)
    tags = sorted(sandbox.git("tag", "--points-at", "main").split())
    cases.step("unreadable-base", code == 0 and tags == ["beta-v3.2.0"], f"exit {code}: {out}; tags {tags}")

    worker(sandbox, "new-plugin-worker", {"gamma/.claude-plugin/plugin.json": '{"name": "gamma", "version": "0.1.0"}\n'})
    code, out = land(sandbox, "new-plugin-worker", body)
    tags = sorted(sandbox.git("tag", "--points-at", "main").split())
    cases.step("new-plugin", code == 0 and tags == ["gamma-v0.1.0"], f"exit {code}: {out}; tags {tags}")

    worker(sandbox, "unnamed-worker", {"beta/.claude-plugin/plugin.json": '{"version": "3.2.0"}\n'})
    before, tags = sandbox.git("rev-parse", "main"), sandbox.git("tag")
    code, out = land(sandbox, "unnamed-worker", body)
    cases.step("unnamed", code == 1 and "beta: its manifest holds no dotted" in out and sandbox.git("rev-parse", "main") == before and sandbox.git("tag") == tags,
               f"exit {code}: {out}")

    before, tags = sandbox.git("rev-parse", "main"), sandbox.git("tag")
    refused = []
    for name, text in (("escaped-worker", '{"name": "gamma", "\\u0076ersion": "0.1.0", "x": 1}\n'), ("twice-worker", '{"name": "gamma", "version": "0.0.9", "version": "0.1.0", "x": 1}\n')):
        worker(sandbox, name, {"gamma/.claude-plugin/plugin.json": text})
        refused.append(land(sandbox, name, body))
    cases.step("odd-key", all(code == 1 and "could not be set to 0.1.1 in place" in out for code, out in refused) and sandbox.git("rev-parse", "main") == before
               and sandbox.git("tag") == tags, refused)

    commit(sandbox, repository, {"alpha/z.txt": "unmerged\n"})
    on_main = run(sandbox, [sys.executable, repository / ".github" / "list-unreleased.py"])
    trunk = sandbox.init(sandbox.work / "trunk", commit=False)
    sandbox.git("checkout", "-q", "-b", "trunk", cwd=trunk)
    commit(sandbox, trunk, {"alpha/.claude-plugin/plugin.json": MANIFEST % "1.0.0"})
    sandbox.git("tag", "alpha-v1.0.0", cwd=trunk)
    no_main = run(sandbox, [sys.executable, repository / ".github" / "list-unreleased.py", trunk])
    cases.step("main-listed", on_main[0] == 1 and "unreleased alpha: 1 files changed since alpha-v1.4.1, first alpha/z.txt; merge a change to it through the landing" in on_main[1]
               and no_main == (0, "1 plugins, 0 unreleased"), f"{on_main} {no_main}")


def main(args):
    global VERBOSE
    if any(argument != "--verbose" for argument in args):
        print(__doc__, file=sys.stderr)
        return 2
    VERBOSE = "--verbose" in args
    cases = replay_probe.Cases()
    for hook in ("real", "none", "refused") if HOOK.exists() and LISTER.exists() else ("none", "refused"):
        with replay_probe.scratch("merge-versions-") as work:
            try:
                scenario(replay_probe.Sandbox(work, TEAM, commit=False), cases, hook)
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                cases.step("scenario", False, str(e)[-400:])
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
