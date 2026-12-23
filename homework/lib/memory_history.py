import os
import pathlib
import shutil
import subprocess
import tempfile

REF = "refs/heads/main"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
TRIES = 3
# without the caller's git variables, which can send a lesson's objects into another repository
ENVIRONMENT = {**{name: value for name, value in os.environ.items() if not name.startswith("GIT_")},
               "GIT_AUTHOR_NAME": "homework", "GIT_AUTHOR_EMAIL": "homework@localhost",
               "GIT_COMMITTER_NAME": "homework", "GIT_COMMITTER_EMAIL": "homework@localhost"}


class Refused(Exception):
    pass


def directory(home):
    home = pathlib.Path(home).absolute()
    return home.parent / f"{home.name}.git"


def git(git_dir, *args, env=None, cwd=None, check=True):
    done = subprocess.run(["git", "--git-dir", str(git_dir), *args], capture_output=True, text=True, cwd=cwd,
                          env={**ENVIRONMENT, **(env or {})}, check=False)
    if check and done.returncode:
        raise Refused(f"git {args[0]} failed: {done.stderr.strip()}")
    return done


def start(git_dir):
    """Whether this call made the history: built beside and renamed whole, since another first snapshot may run."""
    if (git_dir / "HEAD").exists():
        return False
    building = git_dir.with_name(f"{git_dir.name}.{os.getpid()}.new")
    try:
        # no template, whose hooks could refuse a commit
        git(building, "init", "-q", "--bare", "-b", "main", "--template=")
        building.rename(git_dir)
        return True
    except OSError:
        if not (git_dir / "HEAD").exists():
            raise Refused(f"{git_dir} could not be made")
        return False
    finally:
        shutil.rmtree(building, ignore_errors=True)


def check_reach(home, git_dir):
    around = ["git", "-C", str(home.parent)]
    inside = subprocess.run([*around, "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True, check=False, env=ENVIRONMENT)
    if inside.stdout.strip() == "true" and subprocess.run([*around, "check-ignore", "-q", str(git_dir)], check=False, env=ENVIRONMENT).returncode:
        raise Refused(f"the repository around {home} does not ignore {git_dir.name}, so its git add would record the history; ignore /{git_dir.name} there")
    nested = next((path for path in home.rglob(".git") if path.parent != home), None)
    if nested:
        raise Refused(f"{nested.parent} is a git repository, which a snapshot records as a bare link without its files; move it out of {home}")


def snapshot(home, message):
    """(the commit of the home's files, whether this call made it)"""
    home = pathlib.Path(home).absolute()
    if not home.is_dir():
        raise Refused(f"{home} is no folder")
    git_dir = directory(home)
    made = start(git_dir)  # first, since git holds an ignore rule `memory.git/` against a folder that exists alone
    try:
        check_reach(home, git_dir)
        return commit_tree(home, git_dir, message)
    except Refused:
        if made and not git(git_dir, "rev-parse", "--verify", "-q", REF, check=False).stdout.strip():
            shutil.rmtree(git_dir, ignore_errors=True)
        raise


def commit_tree(home, git_dir, message):
    with tempfile.TemporaryDirectory(prefix="memory-index-") as folder:
        env = {"GIT_INDEX_FILE": f"{folder}/index", "GIT_WORK_TREE": str(home)}
        # forced, since an ignore rule of the person's own would drop a lesson from the history
        git(git_dir, "add", "-A", "-f", ".", env=env, cwd=home)
        tree = git(git_dir, "write-tree", env=env).stdout.strip()
        if tree == EMPTY_TREE:  # such as an unmounted folder, which would record every lesson as deleted
            raise Refused(f"{home} holds no file, so nothing was recorded")
        for _ in range(TRIES):
            tip = git(git_dir, "rev-parse", "--verify", "-q", REF, check=False).stdout.strip()
            if tip and git(git_dir, "rev-parse", f"{tip}^{{tree}}").stdout.strip() == tree:
                return tip, False
            commit = git(git_dir, "commit-tree", tree, *(["-p", tip] if tip else []), "-m", message, env=env).stdout.strip()
            if git(git_dir, "update-ref", REF, commit, tip, check=False).returncode == 0:
                git(git_dir, "gc", "--auto", "-q", check=False)
                return commit, True
        raise Refused(f"another session moved the history {TRIES} times while the snapshot was made")
