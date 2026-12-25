# Code shell

Run git, or a call that ends, removes or replaces something, by hand or in a script that holds on another person's machine.

## Calls

- **Is it running**: an empty `ps | grep` proves nothing, and on macOS `pgrep -f` finds not itself but another shell carrying the same words: ask the tool's own state, or wait on `kill -0 <pid>`, before you start a second run. A call moved to the background still runs: neither delete its output nor start it again.
- **Is it there**: ask by `test -e <path>`, never `ls`, which turns an honest absence into a failed call.
- **Command gone**: a `claude` missing from `PATH`, or a tool the harness runs through it, may be updating itself: run the call again before you look for a cause or reinstall it, and read the time of its link by `ls -l`.
- **Limits to look up**: read `man` on the machine at hand before you rely on GNU options, `bash` past 3.2, or whole `ps` output that decodes; a system binary drops `DYLD_*` on macOS, so a wrapper sets it again.

## Git

- **A person's config**: pass what you parse by, such as `--src-prefix=a/ --dst-prefix=b/`, `--pretty=medium` and `-c submodule.recurse=false`, and read each exit code, since an option that refuses to run prints nothing and reads as "not found". `rerere` can answer `git apply -3` with your old side and report success: pass `-c rerere.enabled=false`, then look for a token of the patch.
- **Hooks**: a relative `core.hooksPath` resolves in each worktree, where an untracked hook is missing without a word.
- **Clean is not whole**: a clean merge can still name what the other side moved: import each merged module, and list every call of a function whose parameters or result either side changed.
- **Is it landed**: a squashed landing leaves no ancestry and a shallow clone answers "no", so read the landing's record; to decide by a merge, run it in an empty bare folder with `GIT_OBJECT_DIRECTORY` set and no global config, since a merge driver may drop one side with no conflict.
- **After `git add`** only `git checkout HEAD -- <path>` undoes an edit.
- **A conflict at every step** of a rebase: `git reset --soft` to the merge base, one commit, one rebase. Chain no `git add` or check onto a rebase that may stop, since it commits the markers or passes on a half-rebased tree.
- **Before a worktree goes**: `git worktree remove` deletes ignored files, edits under `skip-worktree` or `assume-unchanged` and a detached commit without a word: look by `git status --porcelain --ignored --untracked-files=normal --ignore-submodules=none`, `git ls-files -v` and `git for-each-ref --contains HEAD`. Whether git would refuse: `git worktree move <tree> <git common dir>/HEAD/none` moves nothing and prints a lock or a submodule as the reason, else `failed to move`.
- **What origin holds**: ask `git ls-remote --heads origin`, never `refs/remotes`; delete by `--force-with-lease=<ref>:<sha>`.
- **No checkout is a claim**: a failed git call never means "not a repository" before a removal.
- **Moving a ref's data**: a file `<git common dir>/refs/<name>.lock` refuses every write to that ref while reads go on, except in a reftable repository. Rehearse the move and the way back on copies of real repositories, old and new writers at once.
