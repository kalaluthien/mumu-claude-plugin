#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Plant a throwaway repository whose documents link to headings, and print `ok <case>` or `FAIL <case>` per case, then `PASS` as the last line when
all hold, else `FAIL`.

usage: replay-markdown-anchors.py

`.github/check-repository.py --skip-fixtures` on the planted repository must print a `link` line for each link to a missing heading and none for a
link to a heading that is there, to another site, to a placeholder or into a file that is not Markdown, and one for a missing file. Standard library only, Python 3.14."""

import pathlib
import subprocess
import sys
import tempfile

CHECK = pathlib.Path(__file__).resolve().parents[1] / "check-repository.py"
TARGET = """# Top

## Install

## The `kick-off` skill: [start](other.md), run!

## Twice

## Twice ##

## 설치

   ### Indented and deep

## A
## A
## A-1

## <kbd>Esc</kbd> _key_ AT&amp;T `<task>` snake_case_name

## An ![image](x.png) here

## B
## B-1
## B

## __Strong__ word

## See <https://a.b/c> now

## a \\* b \\<c\\> d

## Line<br/>break <span title="x">end</span>

## x \\<br> y

## <my-tag2>in</my-tag2> out

## i <x and <b>bold</b>

## a_b_ c

## _x_y z

## _ q_ r

## _s _ t

> ## Quoted

<a id="by-hand"></a>

    ## Four spaces

####### Seven

#nospace

## 
## 

```
## Fenced
```
"""
THERE = ("#top", "#install", "#the-kick-off-skill-start-run", "#twice", "#twice-1", "#indented-and-deep",
         "#a", "#a-1", "#a-1-1", "#esc-key-att-task-snake_case_name", "#an--here",
         "#b", "#b-1", "#b-2", "#strong-word", "#see-httpsabc-now", "#a--b-c-d", "#linebreak-end", "#x-br-y", "#in-out", "#i-x-and-bold", "#a_b_-c", "#_x_y-z", "#_-q_-r", "#_s-_-t", "#L3", "#L3-L5")
MISSING = ("#installation", "#twice-2", "#fenced", "#-1", "#see--now",
           "#quoted", "#by-hand", "#four-spaces", "#seven", "#nospace", "#L3x")
# links no heading is looked up for, or one only a decoded path and a UTF-8 read find
PASSED = ("target.md?plain=1#install", "tar%67et.md#%EC%84%A4%EC%B9%98", "https://example.com/page#gone", "{file}.md#gone", "script.py#section")


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as work:
        root = pathlib.Path(work)
        (root / "target.md").write_bytes(TARGET.encode() + b"\xff\n")
        (root / "sub").mkdir()
        (root / "sub" / "deep.md").write_text("[up](../target.md#install)\n[root](/target.md#install)\n[gone](/target.md#lost)\n")
        (root / "script.py").write_text("")
        (root / "x.png").write_text("")
        links = [f"target.md{anchor}" for anchor in THERE + MISSING] + [*PASSED, "absent.md"]
        (root / "other.md").write_text("".join(f"[x]({link})\n" for link in links) + "[own](#own)\n[gone](#gone)\n\n## Own\n")
        subprocess.run(["git", "init", "-q", work], check=True)
        subprocess.run(["git", "-C", work, "add", "-A"], check=True)
        result = subprocess.run([sys.executable, str(CHECK), "--skip-fixtures", work], capture_output=True, text=True)
    named = sorted(line.split()[2] for line in result.stdout.splitlines() if line.startswith("link "))
    wanted = sorted([f"target.md{anchor}" for anchor in MISSING] + ["#gone", "absent.md", "/target.md#lost"])
    holds = named == wanted
    print("ok missing-anchor" if holds else f"FAIL missing-anchor: wanted {wanted}, got {named}\n{result.stdout}{result.stderr}")
    print("PASS" if holds else "FAIL")
    return 0 if holds else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
