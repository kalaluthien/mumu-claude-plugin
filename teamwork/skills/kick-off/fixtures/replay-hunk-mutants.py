#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Run run-criteria.py `--hunks` on a temporary git repository whose change adds a script that calls git with an argument list, decodes
its output, writes it by two codecs and joins two tests by `and`, adds a line to a script that held all three kinds already, and adds the
checker under `fixtures/` that holds them too. Print `ok <case>` or `fail <case>: <detail>` per case, then `PASS` or `FAIL`, and exit 1 on any failure:
- `survivors-named`: with `--each`, a check that needs only the scripts' last lines makes `--hunks` name, as surviving mutants with what each becomes, the
  argument list without its second and without its third element, a subscript's tuple without its slice, each of the three codecs swapped, and
  the `and` without each operand, beside the argument's index, and the two lines that print what it does not read as unneeded lines, exit 1; fourteen mutants are made, each script raising at its first line, the list without `git` and a pair without
  either word among them, which stop the script, and none for the tuple without its last element, which is no Python, a pair that is
  assigned to, a codec no Python knows or its second argument, one that is no text, or a word that names a codec given to another call;
- `all-killed`: a check that reads what the script prints and writes for a name outside ASCII, an empty one and a refused one names none, fourteen made, exit 0;
- `one-per-line`: the same sweep without `--each` makes one mutant per line, the kind of highest yield, so it names the number of the git call's line, not its list, and the `and` without its second operand and the tuple without its slice, not their other mutants or their lines' removal: nine made, six named;
- `yield-order`: on a change whose lines each hold two kinds next to each other in that order, the sweep names, in line order, the earlier kind of each line;
- `spare-file`: a Python file whose one hunk no criterion needs is named an unneeded hunk and gets no mutant, not even its raise at its first line;
- `old-lines-spared`: neither sweep names a line the change did not add, nor a line of the checker under `fixtures/`;
- `error-handler`: on a change that adds a script naming error handlers by `errors=` and by place, to `decode`, `encode` and `str`, beside one that is a variable, `None` or `True` and a handler's name given to another call, and that adds a handler on its own line to a
  call of a script that named one already, a check that reads only bytes every handler reads alike makes `--hunks` name each added text handler as a surviving mutant, and one that reads a byte outside UTF-8 names none;
- `odd-handler`: on a change that adds a script naming as a handler a text holding a NUL, a lone surrogate and a name the registry lacks, and as a codec the first two, and calling `str` on a handler's name alone, `--hunks` ends and names no error handler;
- `progress-file`: while a `--hunks` sweep whose output is piped still runs, `.teamwork/criteria-progress/repo.log` in the main checkout already holds a `mutant 1 of` line, made by the first sweep, a second sweep leaves only its own stderr progress lines there, a sweep whose data folder is a file prints its progress lines to stderr alone, and a sweep outside a repository ends naming the missing base, with no traceback.
- `progress-broken`: a sweep whose progress file turns into a folder mid-run prints the rest of its progress lines to stderr alone and ends with no traceback.

usage: replay-hunk-mutants.py [--case <name>]..."""
import pathlib
import re
import shutil
import subprocess
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
import replay_probe  # noqa: E402
import usage_parser  # noqa: E402

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "run-criteria.py"
BODY = "## Definition of done\n\n1. [check] **The checker prints ok for the change**: `python3 fixtures/check-tool.py {mode}` prints `ok`; on base nothing.\n"
TOOL = '''import subprocess
import sys


class Pick:
    def __getitem__(self, key):
        return key

    def unused(self, data):
        return data.decode("no-such-codec", "ascii") + data.decode(sys.getdefaultencoding())


head, tail = "named", "none"
out = subprocess.run(["git", "stripspace", "--strip-comments"], stdin=open(sys.argv[1], "rb", encoding=None), capture_output=True).stdout
name = out.decode("latin-1").strip()
with open("out.txt", "w", encoding="utf-8") as file:
    file.write(name)
with open("raw.bin", "wb") as file:
    file.write(name.encode("utf-8"))
print(head if name and not name.startswith("x") else tail)
print(len(Pick()["a":"b", "c"]), len("ascii"), callable(Pick().unused))
print("ok".strip("ascii"))
'''
OLD = 'WORDS = ["a", "b"]\nTEXT = b"a".decode("ascii") and WORDS[0] or WORDS[1]\n'
CHECKER = '''import pathlib
import subprocess
import sys


def run(*argv):
    return subprocess.run([sys.executable, *argv], capture_output=True).stdout.decode("utf-8")


def wrote(name):
    return pathlib.Path("out.txt").read_bytes() == name and pathlib.Path("raw.bin").read_bytes() == name


passed = run("tool.py", "plain.txt").endswith("ok\\n") and run("old.py") == "old\\n"
if sys.argv[1] == "strong":
    passed = passed and wrote(b"plain") and run("tool.py", "name.txt") == "named\\n2 5 True\\nok\\n" and wrote(b"caf\\xc3\\xa9")
    passed = passed and run("tool.py", "empty.txt") == "none\\n2 5 True\\nok\\n" and run("tool.py", "refused.txt") == "none\\n2 5 True\\nok\\n" and wrote(b"xyz")
print("ok" if passed else "no")
'''
LINE = "tool.py:{}: surviving mutant: no criterion fails when the {} becomes {}, so make a criterion fail on it or drop it"
SURVIVORS = {
    LINE.format(14, 'list `["git", "stripspace", "--strip-comments"]`', "`['git', '--strip-comments']`"),
    LINE.format(14, 'list `["git", "stripspace", "--strip-comments"]`', "`['git', 'stripspace']`"),
    LINE.format(14, "number `1`", "`0`"),
    LINE.format(15, 'codec `"latin-1"`', '`"utf-8"`'),
    LINE.format(16, 'codec `"utf-8"`', '`"latin-1"`'),
    LINE.format(19, 'codec `"utf-8"`', '`"latin-1"`'),
    LINE.format(20, 'operands `name and not name.startswith("x")`', "`name`"),
    LINE.format(20, 'operands `name and not name.startswith("x")`', "`not name.startswith('x')`"),
    LINE.format(21, 'tuple `"a":"b", "c"`', "`('c',)`"),
    "tool.py:20: unneeded line: no criterion fails when the line `print(head if name and not name.startswith(\"x\") else tail)` is removed, so drop it or make a criterion need it",
    "tool.py:21: unneeded line: no criterion fails when the line `print(len(Pick()[\"a\":\"b\", \"c\"]), len(\"ascii\"), callable(Pick().unused))` is removed, so drop it or make a criterion need it",
}


def sweep(box, mode, *each):
    """(exit code, the summary's counts of mutants made and unneeded, the lines naming a finding, all it printed) of a `--hunks` sweep whose check runs in MODE, with EACH's flags."""
    done = box.python(SCRIPT, "--hunks", *each, "--ref", "main", replay_probe.write_text(box.work, "body.md", BODY.format(mode=mode)), timeout=900)
    text = done.stdout + done.stderr
    summary = re.search(r"^hunks: 3 reverted against main, 0 conditions made False, (\d+) mutants made, (\d+) unneeded$", text, re.M)
    return done.returncode, summary and [int(count) for count in summary.groups()], {line for line in text.splitlines() if ": surviving mutant" in line or ": unneeded" in line}, text


READER = '''import sys

with open(sys.argv[1], "rb") as file:
    raw = file.read()
text = raw.decode(errors="replace")
short = text.encode("ascii", "ignore").decode()
second = raw.decode("utf-8", "replace")
third = str(raw, "utf-8", "replace")
print(text.encode("ascii", errors="ignore").decode(), short, ascii(text), ascii(second), ascii(third))
handler = "strict"
open(__file__, errors=handler).close()
open(__file__, errors=None).close()
dict(errors=True)
len("strict")
"".count("strict")
'''
OLD_READER = '''import sys

TEXT = b"a".decode(errors="replace")
with open(sys.argv[1], "rb") as file:
    MORE = file.read().decode(
    )
'''
# the handler and what reads it are one hunk, so the sweep mutates it, while the call starts on a line the change keeps
NEW_READER = OLD_READER.replace("    )\n", '        errors="replace",\n    ); print(TEXT, ascii(MORE))\n')
READ = "## Definition of done\n\n1. [check] **The reader prints ok for the change**: `python3 fixtures/check-read.py {mode}` prints `ok`; on base nothing.\n"
READ_CHECKER = '''import subprocess
import sys


def read(script, name):
    return subprocess.run([sys.executable, script, name], capture_output=True).stdout


passed = read("read.py", "plain.txt") == b"plain plain 'plain' 'plain' 'plain'\\n" and read("old.py", "plain.txt") == b"a 'plain'\\n"
if sys.argv[1] == "strong":
    passed = passed and read("read.py", "bytes.txt") == b"ab ab 'a\\\\ufffdb' 'a\\\\ufffdb' 'a\\\\ufffdb'\\n"
    passed = passed and read("old.py", "bytes.txt") == b"a 'a\\\\ufffdb'\\n"
print("ok" if passed else "no")
'''


def error_handler(cases):
    with replay_probe.scratch("hunk-handlers-") as work:
        box = replay_probe.Sandbox(work, commit=False)
        for name, data in {"plain.txt": b"plain", "bytes.txt": b"a\xffb", "old.py": OLD_READER.encode()}.items():
            (box.repository / name).write_bytes(data)
        box.git("add", "-A")
        box.git("commit", "-qm", "base")
        box.git("checkout", "-qb", "change")
        (box.repository / "fixtures").mkdir()
        (box.repository / "old.py").write_text(NEW_READER)
        (box.repository / "read.py").write_text(READER)
        (box.repository / "fixtures" / "check-read.py").write_text(READ_CHECKER)
        box.git("add", "-A")
        box.git("commit", "-qm", "change")
        said = {}
        for mode in ("weak", "strong"):
            done = box.python(SCRIPT, "--hunks", "--each", "--ref", "main", replay_probe.write_text(box.work, "body.md", READ.format(mode=mode)), timeout=900)
            said[mode] = {line for line in (done.stdout + done.stderr).splitlines() if "surviving mutant" in line and "error handler" in line}, done.stdout + done.stderr
        named = [("read.py", 5, "replace"), ("read.py", 6, "ignore"), ("read.py", 7, "replace"), ("read.py", 8, "replace"), ("read.py", 9, "ignore"), ("old.py", 6, "replace")]
        other = {"replace": "ignore", "ignore": "replace"}
        expected = {LINE.replace("tool.py", file).format(line, f'error handler `"{handler}"`', f'`"{other[handler]}"`') for file, line, handler in named}
        cases.step("error-handler", said["weak"][0] == expected and not said["strong"][0], said["weak"][1] + said["strong"][1])


ODD = '''dict(errors="\\0")
dict(errors="\\udcff")
dict(errors="coerce")
dict(encoding="\\0")
dict(encoding="\\udcff")
word = str("strict")
print("strict")
'''
PRINTED = "## Definition of done\n\n1. [check] **The script prints its word for the change**: `python3 odd.py` prints `strict`; on base nothing.\n"


def odd_handler(cases):
    with replay_probe.scratch("hunk-odd-") as work:
        box = replay_probe.Sandbox(work)
        box.git("checkout", "-qb", "change")
        (box.repository / "odd.py").write_text(ODD)
        box.git("add", "-A")
        box.git("commit", "-qm", "change")
        done = box.python(SCRIPT, "--hunks", "--each", "--ref", "main", replay_probe.write_text(box.work, "body.md", PRINTED), timeout=900)
        said = done.stdout + done.stderr
        cases.step("odd-handler", "mutants made" in said and "Traceback" not in said and "error handler" not in said and "the codec" not in said, said)


# each line from the third, but the eighth, gets the two kinds next to each other in YIELD_ORDER, so a swap of any two shows in which one is made;
# the eighth gets only its removal, made after every other kind's mutants, so the findings keep line order only once sorted
PAIRS = '''import os
NAME, FLAG, PATH, COUNT = "a", True, ".", 5
print(sorted(b"ab".decode("latin-1"), key=str))
print(sorted(NAME, key=str), NAME == "a")
print(NAME == "a" or FLAG)
print(FLAG or 2)
if COUNT > 3: print(FLAG)
print(PATH)
if os.path.exists(PATH):
    print(os.path.abspath(str(b"a", errors="replace")))
print((str(b"a", errors="replace"), NAME))
print((NAME, [NAME, FLAG]))
print([NAME, NAME < "b"])
print(NAME < "b")
'''
PAIRED = "## Definition of done\n\n1. [check] **The pairs run**: `python3 pairs.py > /dev/null && echo ok` prints `ok`; on base nothing.\n"
MADE = {2: "number", 8: "line", 3: "codec", 4: "sort", 5: "equality", 6: "operands", 7: "number", 9: "condition", 10: "path call", 11: "error handler", 12: "tuple", 13: "list", 14: "comparison"}


def yield_order(cases):
    with replay_probe.scratch("hunk-order-") as work:
        box = replay_probe.Sandbox(work)
        box.git("checkout", "-qb", "change")
        (box.repository / "pairs.py").write_text(PAIRS)
        box.git("add", "-A")
        box.git("commit", "-qm", "change")
        done = box.python(SCRIPT, "--hunks", "--ref", "main", replay_probe.write_text(box.work, "body.md", PAIRED), timeout=900)
        said = done.stdout + done.stderr
        named = []
        for line, mutant, unneeded in re.findall(r"^pairs.py:(\d+): (?:surviving mutant: no criterion fails when the ([a-z ]+?) `|unneeded (condition|line))", said, re.M):
            named.append((int(line), mutant or unneeded))
        cases.step("yield-order", named == sorted(named) and dict(named) == MADE and len(named) == len(MADE), said)


SPARE = "## Definition of done\n\n1. [check] **The change is there**: `echo ok` prints `ok`; on base nothing.\n"


def spare_file(cases):
    with replay_probe.scratch("hunk-spare-") as work:
        box = replay_probe.Sandbox(work)
        box.git("checkout", "-qb", "change")
        (box.repository / "spare.py").write_text("print('spare')\nprint('more')\n")
        box.git("add", "-A")
        box.git("commit", "-qm", "change")
        done = box.python(SCRIPT, "--hunks", "--ref", "main", replay_probe.write_text(box.work, "body.md", SPARE), timeout=900)
        said = done.stdout + done.stderr
        cases.step("spare-file", re.search(r"^hunks: 1 reverted against main, 0 conditions made False, 0 mutants made, 1 unneeded$", said, re.M) is not None and "spare.py:1: unneeded hunk" in said, said)


SLOW = "import subprocess, sys, time\ntime.sleep(1)\nprint(subprocess.run([sys.executable, 'sum.py'], capture_output=True, text=True).stdout.strip() == '3' and 'ok' or 'no')\n"
SUMMED = "## Definition of done\n\n1. [check] **The sum prints 3 for the change**: `python3 fixtures/check-sum.py` prints `ok`; on base nothing.\n"


def progress_file(cases):
    with replay_probe.scratch("hunk-progress-") as work:
        box = replay_probe.Sandbox(work)
        log = box.repository / ".teamwork" / "criteria-progress" / "repo.log"
        box.git("checkout", "-qb", "change")
        (box.repository / "fixtures").mkdir()
        (box.repository / "sum.py").write_text("print(1 + 2)\n")
        (box.repository / "fixtures" / "check-sum.py").write_text(SLOW)
        box.git("add", "sum.py", "fixtures")
        box.git("commit", "-qm", "change")
        body = replay_probe.write_text(box.work, "body.md", SUMMED)

        def swept(broken=False):
            """(whether the sweep still ran when its progress file first held a mutant line, that file's text then, its stderr's progress lines, all it printed);
            BROKEN puts a folder where the file was at that moment, so each later write of it fails."""
            sweep = replay_probe.Group([sys.executable, str(SCRIPT), "--hunks", "--each", "--ref", "main", "--jobs", "1", "--fresh", body], cwd=box.repository, env=box.environment,
                                       stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            seen, until = "", time.monotonic() + 600
            try:
                while sweep.poll() is None and time.monotonic() < until and "mutant 1 of" not in seen:
                    seen = log.read_text() if log.exists() else ""
                    time.sleep(0.1)
                running = sweep.poll() is None
                if broken:
                    log.unlink()
                    log.mkdir()
                out, err = sweep.communicate(timeout=max(1, until - time.monotonic()))
            finally:
                sweep.kill()
            return running, seen, [line for line in err.splitlines() if line.startswith("run-criteria: ")], f"read mid-run: {seen!r}\n{out}{err}"

        # the first sweep makes the folder; the second empties what the first left, so the file ends holding its lines alone
        running, seen, _, said = swept()
        again, _, lines, said_again = swept()
        kept = log.read_text().splitlines() if log.exists() else []
        # a progress file that turns unwritable mid-run leaves the rest of its progress on stderr alone
        cut, _, after, said_cut = swept(broken=True)
        log.rmdir()
        # a data folder the sweep cannot write in leaves its progress on stderr alone
        shutil.rmtree(log.parent)
        log.parent.write_text("")
        _, _, blocked, said_blocked = swept()
        outside = box.run([sys.executable, SCRIPT, "--hunks", body], cwd=box.work)
        cases.step("progress-broken", cut and "Traceback" not in said_cut and any("mutant 3 of 3 in sum.py" in line for line in after), f"made a folder mid-run: {said_cut}")
        cases.step("progress-file", running and again and "mutant 1 of 3 in sum.py" in seen and lines and kept == lines and blocked and "Traceback" not in said_blocked
                   and outside.returncode == 1 and "Traceback" not in outside.stderr and "name the base with --ref" in outside.stderr,
                   f"{said}\n--\n{said_again}\n-- unwritable: {said_blocked}\n-- outside a repository: {outside.stdout}{outside.stderr}")


def main(args):
    parser = usage_parser.parser(__doc__)
    parser.add_argument("--case", action="append")
    options = parser.parse_args(args)
    cases = replay_probe.Cases(only=options.case or ())
    if cases.wanted("error-handler"):
        error_handler(cases)
    if cases.wanted("odd-handler"):
        odd_handler(cases)
    if cases.wanted("yield-order"):
        yield_order(cases)
    if cases.wanted("spare-file"):
        spare_file(cases)
    if any([cases.wanted(name) for name in ("progress-file", "progress-broken")]):
        progress_file(cases)
    if not any([cases.wanted(name) for name in ("survivors-named", "all-killed", "old-lines-spared", "one-per-line")]):
        return cases.finish()
    with replay_probe.scratch("hunk-mutants-") as work:
        box = replay_probe.Sandbox(work, commit=False)
        for name, data in {"plain.txt": b"plain\n", "name.txt": b"# note\ncaf\xe9\n", "empty.txt": b"", "refused.txt": b"xyz\n", "old.py": OLD.encode()}.items():
            (box.repository / name).write_bytes(data)
        box.git("add", "-A")
        box.git("commit", "-qm", "base")
        box.git("checkout", "-qb", "change")
        (box.repository / "fixtures").mkdir()
        for name, text in {"tool.py": TOOL, "old.py": OLD + 'print("old")\n', "fixtures/check-tool.py": CHECKER}.items():
            (box.repository / name).write_text(text)
        box.git("add", "-A")
        box.git("commit", "-qm", "change")
        code, counts, weak, text = sweep(box, "weak", "--each")
        if cases.wanted("survivors-named"):
            cases.step("survivors-named", (code, counts, weak) == (1, [14, 11], SURVIVORS), text)
        code, counts, strong, text = sweep(box, "strong", "--each")
        if cases.wanted("all-killed"):
            cases.step("all-killed", (code, counts, strong) == (0, [14, 0], set()), text)
        if cases.wanted("old-lines-spared"):
            cases.step("old-lines-spared", not any("old.py" in line or "fixtures/" in line for line in weak | strong) and len(weak | strong) == len(SURVIVORS), sorted(weak | strong))
        if cases.wanted("one-per-line"):
            code, counts, single, text = sweep(box, "weak")
            cases.step("one-per-line", (code, counts, single) == (1, [9, 6], {line for line in SURVIVORS if re.match(r"tool.py:(14: .*number|15|16|19|20: .*`name`|21: .*tuple)", line)}), text)
    return cases.finish()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
