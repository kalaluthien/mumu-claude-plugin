#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Add a worker's worktree at `.claude/worktrees/<name>` of the main checkout, wherever in the checkout this runs, so it
sits beside the other workers' and remove-worktree.py finds it; print its path.

usage: add-worktree.py <name> <base> [<branch>] [--repository <folder>]
BRANCH, by default NAME, is made from BASE (`main` with no remote, `origin/main` with one); a BRANCH that exists is moved to BASE when it holds no commit that neither BASE nor a merged change holds, else refused. `--repository` names the checkout, main or worktree, whose repository this adds to."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import data_folder  # noqa: E402
import landing  # noqa: E402
import landing_git  # noqa: E402
import usage_parser  # noqa: E402


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    args = data_folder.enter(args, __doc__)
    if len(args) not in (2, 3) or any(argument.startswith("-") for argument in args):
        usage_parser.refuse_call(__doc__, usage_parser.misfit(args, "name", "base", "branch"))
    name, base, branch = args[0], args[1], args[2] if args[2:] else args[0]
    try:
        tree = data_folder.worktree(name)
    except (LookupError, ValueError) as e:
        sys.exit(f"add-worktree.py: {e}")
    main_checkout = data_folder.main_checkout()
    if landing_git.git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}", cwd=main_checkout).returncode:
        sys.exit(f"add-worktree.py: base '{base}' names no commit: pass a branch or a sha.")
    old = landing_git.git("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}", cwd=main_checkout).stdout.strip()
    ref = f"refs/heads/{branch}"  # the short name would read a tag of the same name
    ahead = landing_git.git("rev-list", "--count", f"{base}..{ref}", cwd=main_checkout).stdout.strip() if old else ""
    # its commits may not have landed, unless a merged change's head holds them, since a squash leaves them off the base
    if ahead not in ("", "0") and all(landing_git.git("merge-base", "--is-ancestor", ref, head, cwd=main_checkout).returncode for head in landing.merged_heads([branch])):
        sys.exit(f"add-worktree.py: branch {branch} holds commits {base} lacks: read `git log --oneline {base}..{branch}`, land or drop them, or pass another branch.")
    result = landing_git.git("worktree", "add", "-B" if old else "-b", branch, str(tree), base, cwd=main_checkout)
    if result.returncode:
        if old:  # `-B` moves the branch before git finds the folder taken
            landing_git.git("update-ref", ref, old, cwd=main_checkout)
        sys.exit(f"add-worktree.py: {result.stderr.strip()}")
    print(tree)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
