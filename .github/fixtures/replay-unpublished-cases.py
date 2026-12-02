#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant each way a plugin tag and its GitHub release can differ in a throwaway git repository with a stand-in `gh`, and print `ok <case>` or `FAIL <case>: <detail>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-unpublished-cases.py

Each case runs `.github/list-unpublished.py` on the repository and requires its exit status and lines; the last case matches the tag pattern of `.github/workflows/publish-release.yml` against a plugin tag and an older repository-wide tag."""

import fnmatch
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

REPOSITORY = pathlib.Path(__file__).resolve().parents[2]
LISTER = REPOSITORY / ".github" / "list-unpublished.py"
WORKFLOW = REPOSITORY / ".github" / "workflows" / "publish-release.yml"
OLD, NEW = "2020-01-01T00:00:00", None  # commit dates: long ago, and now


def git(root, *argv, date=None):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    if date:
        env["GIT_COMMITTER_DATE"] = env["GIT_AUTHOR_DATE"] = date
    subprocess.run(["git", "-C", str(root), *argv], check=True, capture_output=True, env=env)


def run_case(tags, releases, gh_works=True, origin=True, gh_present=True, own_copy=False, branch=None, check_repository=False):
    """The lister's exit status and lines on a repository holding TAGS (name: commit date or None for now), `gh` listing RELEASES, with an `origin` remote when ORIGIN, RELEASES a string being what `gh` prints as it is, no `gh` on the path unless GH_PRESENT, a branch named BRANCH, and the lister run as a copy inside the repository with no argument when OWN_COPY, or `.github/check-repository.py --skip-fixtures` run on its copy of `.github` when CHECK_REPOSITORY."""
    with tempfile.TemporaryDirectory() as work:
        root, bin_dir = pathlib.Path(work, "repo"), pathlib.Path(work, "bin")
        root.mkdir()
        bin_dir.mkdir()
        git(root, "init", "-q")
        if origin:
            git(root, "remote", "add", "origin", "https://example.invalid/x.git")
        for count, (tag, date) in enumerate(tags.items()):
            git(root, "commit", "-q", "--allow-empty", "-m", f"change {count}", date=date)
            git(root, "tag", tag)
        if branch:
            git(root, "branch", branch)
        listing = releases if isinstance(releases, str) else "[" + ",".join('{"tagName":"%s"}' % name for name in releases) + "]"
        if gh_present:
            stand_in = bin_dir / "gh"
            check = '[ "$*" = "release list --limit 5000 --json tagName" ] || { echo "unexpected arguments: $*" >&2; exit 1; }'  # the call the lister makes
            stand_in.write_text(f"#!/bin/sh\n{check + chr(10) + 'echo ' + repr(listing) if gh_works else 'echo no sign-in >&2; exit 1'}\n")
            stand_in.chmod(0o755)
        else:
            (bin_dir / "git").symlink_to(shutil.which("git"))
        path = f"{bin_dir}:{os.environ['PATH']}" if gh_present else str(bin_dir)
        lister = [sys.executable, str(LISTER), str(root)]
        if own_copy:
            (root / ".github").mkdir()
            shutil.copy(LISTER, root / ".github" / LISTER.name)
            lister = [sys.executable, str(root / ".github" / LISTER.name)]
            if check_repository:
                shutil.copytree(REPOSITORY / ".github", root / ".github", dirs_exist_ok=True)
                lister = [sys.executable, str(root / ".github" / "check-repository.py"), "--skip-fixtures", str(root)]
        result = subprocess.run(lister, capture_output=True, text=True, env={**os.environ, "PATH": path})
        return result.returncode, result.stdout.splitlines()


def main(args):
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    holds = True
    # name: (tags, releases, gh works, exit status, line that must be printed or None)
    cases = {
        "every plugin tag has a release": ({"a-v1.0": OLD, "a-v1.1": OLD}, ["a-v1.0", "a-v1.1"], True, 0, "2 tags, 0 unpublished"),
        "a plugin tag without a release is named": ({"a-v1.0": OLD, "b-v2.0": OLD}, ["a-v1.0"], True, 1, "unpublished b-v2.0: no GitHub release; run `gh release create b-v2.0 --verify-tag --title b-v2.0`"),
        "an older repository-wide tag needs no release": ({"v0.9.0": OLD, "a-v1.0": OLD}, ["a-v1.0"], True, 0, "1 tags, 0 unpublished"),
        "a tag made just now waits for its workflow": ({"a-v1.0": NEW}, [], True, 0, "1 tags, 0 unpublished"),
        "a gh that cannot list releases fails": ({"a-v1.0": OLD}, [], False, 1, "unpublished gh: it cannot list the GitHub releases; sign in with `gh auth login` and run it in a clone whose remote is on GitHub"),
    }
    for name, (tags, releases, works, status, line) in cases.items():
        got_status, lines = run_case(tags, releases, works)
        good = got_status == status and line in lines
        print(("ok " if good else "FAIL ") + name + ("" if good else f": exit {got_status}, {lines}"))
        holds = holds and good
    got_status, lines = run_case({"a-v1.0": OLD}, [], True, origin=False)
    good = got_status == 0 and lines == ["0 tags, 0 unpublished"]
    print(("ok " if good else "FAIL ") + "a repository with no origin has no releases to compare" + ("" if good else f": exit {got_status}, {lines}"))
    holds = holds and good
    for name, kwargs, tags in (("a gh that prints no JSON fails", {"releases": "not json"}, {"a-v1.0": OLD}), ("no gh on the path fails", {"releases": [], "gh_present": False}, {"a-v1.0": OLD})):
        got_status, lines = run_case(tags, **kwargs)
        good = got_status == 1 and lines and lines[0].startswith("unpublished gh:")
        print(("ok " if good else "FAIL ") + name + ("" if good else f": exit {got_status}, {lines}"))
        holds = holds and good
    got_status, lines = run_case({"b-v1.0": OLD, "a-v1.0": OLD}, [])
    good = [line.split(":")[0] for line in lines[:2]] == ["unpublished a-v1.0", "unpublished b-v1.0"]
    print(("ok " if good else "FAIL ") + "tags without a release are printed in name order" + ("" if good else f": {lines}"))
    holds = holds and good
    for name, words, status in (("-h prints the usage", ["-h"], 0), ("an unknown flag exits 2", ["--x"], 2), ("two arguments exit 2", ["a", "b"], 2)):
        done = subprocess.run([sys.executable, str(LISTER), *words], capture_output=True, text=True)
        good = done.returncode == status
        print(("ok " if good else "FAIL ") + name + ("" if good else f": exit {done.returncode}"))
        holds = holds and good
    got_status, lines = run_case({"a-v1.0": OLD}, [], own_copy=True, branch="b-v2.0")
    good = got_status == 1 and lines[-1] == "1 tags, 1 unpublished"
    print(("ok " if good else "FAIL ") + "the lister run with no argument reads its own repository's tags and not its branches" + ("" if good else f": exit {got_status}, {lines}"))
    holds = holds and good
    got_status, lines = run_case({"a-v1.0": OLD}, [], own_copy=True, check_repository=True)
    good = any(line.startswith("unpublished a-v1.0:") for line in lines)
    print(("ok " if good else "FAIL ") + "the repository check lists a tag without a release" + ("" if good else f": exit {got_status}, {lines}"))
    holds = holds and good
    pattern = re.search(r'tags:\s*\["([^"]+)"\]', WORKFLOW.read_text()).group(1)
    good = fnmatch.fnmatchcase("teamwork-v0.45.51", pattern) and not fnmatch.fnmatchcase("v0.1.0", pattern)
    print(("ok " if good else "FAIL ") + "the workflow's tag pattern matches a plugin tag and not an older repository-wide tag")
    holds = holds and good
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
