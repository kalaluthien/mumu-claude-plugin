"""The auto-memory home `autoMemoryDirectory` sets, the folder of a repository under it, and every memory folder a shell can find."""
import glob
import json
import os
import pathlib
import re
import subprocess

import claude_config

# https://host/owner/repo, git@host:owner/repo and ssh://git@host/owner/repo alike
OWNER = re.compile(r"^(?:[a-z+]+://)?(?:[^@/]+@)?[^/:]+[:/]([^/]+)/[^/]+?/?$")


def git(cwd, *args):
    """A git command's stripped output at cwd, empty when it fails."""
    try:
        result = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def checkout(cwd):
    """The main checkout's root of the repository at cwd, which its worktrees share, else cwd itself."""
    common = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return pathlib.Path(common).parent if common else pathlib.Path(cwd).resolve()


def repository(cwd):
    """The repository's name: the last part of its origin's url, else its main checkout's folder name."""
    url = git(cwd, "remote", "get-url", "origin")
    if url:
        return url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1].removesuffix(".git")
    return checkout(cwd).name


def owner(url):
    """The account an origin's url names, None when it names none."""
    match = OWNER.match(url)
    return match.group(1) if match else None


def setting(path):
    """The `autoMemoryDirectory` a settings file sets, None when it sets none or cannot be read."""
    try:
        value = json.loads(pathlib.Path(path).read_text()).get("autoMemoryDirectory")
        # a `~user/` of no such user raises RuntimeError
        return pathlib.Path(value).expanduser() if isinstance(value, str) and value else None
    except (OSError, ValueError, AttributeError, RuntimeError):
        return None


def home(config=None):
    """The folder `autoMemoryDirectory` names in the user's global settings, None when unset."""
    return setting((pathlib.Path(config) if config else claude_config.folder()) / "settings.json")


def require(config=None):
    """The memory home, else an exit with a message naming the setting and the file that holds it."""
    found = home(config)
    if found:
        return found
    path = (pathlib.Path(config) if config else claude_config.folder()) / "settings.json"
    raise SystemExit(f"autoMemoryDirectory is not set: add {{\"autoMemoryDirectory\": \"~/.claude/memory\"}} to {path}")


def folders(cwd):
    """The memory folders of the project at cwd: the home and its folder for that repository, else the one Claude Code keeps for the project."""
    root = home()
    if root:
        return [root, root / repository(cwd)]
    return [claude_config.folder() / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(checkout(cwd))) / "memory"]


def pools(config=None):
    """Every memory folder: the required home and each folder under it, then each `<config>/projects/*/memory` that is no link into the home."""
    config = pathlib.Path(config) if config else claude_config.folder()
    root = require(config)
    found = []
    if root.is_dir():
        found = [str(root)] + sorted(str(path) for path in root.iterdir() if path.is_dir() and not path.name.startswith("."))
    for pool in sorted(glob.glob(os.path.join(glob.escape(str(config)), "projects", "*", "memory"))):
        if not os.path.islink(pool):
            found.append(pool)
    return found
