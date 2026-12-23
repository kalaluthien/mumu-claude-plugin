import json
import pathlib
import re
import subprocess

import claude_config

# https://host/owner/repo, git@host:owner/repo and ssh://git@host/owner/repo alike
OWNER = re.compile(r"^(?:[a-z+]+://)?(?:[^@/]+@)?[^/:]+[:/]([^/]+)/[^/]+?/?$")


def git(cwd, *args):
    try:
        result = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=5, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return result.stdout.strip() if result.returncode == 0 else ""


def main_checkout(cwd):
    common = git(cwd, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return pathlib.Path(common).parent if common else pathlib.Path(cwd).resolve()


def repository(cwd):
    url = git(cwd, "remote", "get-url", "origin")
    if url:
        return url.rstrip("/").rsplit("/", 1)[-1].rsplit(":", 1)[-1].removesuffix(".git")
    return main_checkout(cwd).name


def owner(url):
    match = OWNER.match(url)
    return match.group(1) if match else None


def home():
    try:
        value = json.loads((claude_config.folder() / "settings.json").read_text()).get("autoMemoryDirectory")
        return pathlib.Path(value).expanduser() if value else None
    except (OSError, ValueError, AttributeError, RuntimeError, TypeError):
        return None


def folders(cwd):
    root = home()
    if root:
        return [root, root / repository(cwd)]
    # Claude Code names a project's folder by its path, each other character a dash
    return [claude_config.folder() / "projects" / re.sub(r"[^A-Za-z0-9]", "-", str(main_checkout(cwd))) / "memory"]
