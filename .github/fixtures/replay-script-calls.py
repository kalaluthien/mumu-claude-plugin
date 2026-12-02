#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant a throwaway repository whose README runs a script as `python3 <script>`, and whose script has a shebang but no executable bit, and print `ok <case>`
or `FAIL <case>: <detail>` per case, then `PASS` as the last line when all hold, else `FAIL`.

usage: replay-script-calls.py

`.github/check-repository.py --skip-fixtures` on the planted repository must print a `call` line naming the README and a `mode` line naming the script, a
README that runs the script by its path and an executable script must print neither, and this repository must print none. Standard library only, Python 3.14."""

import pathlib
import subprocess
import sys
import tempfile

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
SCRIPT = "#!/usr/bin/env -S uv run --script\n# /// script\n# requires-python = \">=3.14\"\n# ///\n\"\"\"Say.\"\"\"\n"


def lines_of(root, kind):
    result = subprocess.run([sys.executable, str(CHECK), "--skip-fixtures", str(root)], capture_output=True, text=True)
    return sorted(line.split(":")[0] for line in result.stdout.splitlines() if line.startswith(kind + " "))


def plant(root, readme, executable):
    (root / "tool.py").write_text(SCRIPT)
    (root / "tool.py").chmod(0o755 if executable else 0o644)
    (root / "README.md").write_text(readme)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)


def case(name, problems):
    print("ok " + name if not problems else "FAIL {}: {}".format(name, problems))
    return not problems


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    seen = {}
    for name, readme, executable in (("bad", "Run python" + "3 tool.py now.\n", False), ("good", "Run ./tool.py now.\n", True)):
        with tempfile.TemporaryDirectory() as work:
            plant(pathlib.Path(work), readme, executable)
            seen[name] = (lines_of(work, "call"), lines_of(work, "mode"))
    holds = case("a README that runs a script through python3 is named", [] if seen["bad"][0] == ["call README.md"] else "got {}".format(seen["bad"][0]))
    holds = case("a shebang script without the executable bit is named", [] if seen["bad"][1] == ["mode tool.py"] else "got {}".format(seen["bad"][1])) and holds
    holds = case("a path call and an executable script are not named", [] if seen["good"] == ([], []) else "got {}".format(seen["good"])) and holds
    root = CHECK.parents[1]
    holds = case("this repository has neither", lines_of(root, "call") + lines_of(root, "mode")) and holds
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
