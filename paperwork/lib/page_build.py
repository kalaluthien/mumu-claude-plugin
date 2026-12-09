"""The command line both skills' page builders share: read the contract, check the parts that changed, keep the rest of an earlier page,
write the page."""
import pathlib
import subprocess
import sys

from contract_parts import code_digest, keys, load, split
from contract_tags import catalogue
from page_parts import assembled, earlier, page, refusal, report
from tex_mathml import drawn, named

LIB = pathlib.Path(__file__).resolve().parent
USAGE = """

The page holds its style, code and data inline and asks the network for nothing; the contract is its page data. CONTRACT.json may be a
folder of part files that `check-contract.py split` wrote. A contract the checker refuses builds no page: its breaks are printed and the
exit status is 1. So is it, with the cause printed and nothing written, when PAGE exists and is no page built so, or its folder
is missing.

The page keeps each part's key, made of the part, what its check reads of the other parts and the code that checks and builds it; over
an earlier page, a part whose key is unchanged keeps its pieces from it, and only the other parts are checked and built again. It prints
the parts checked and built, the parts kept, then the page's path."""


def breaks(checker, source, names):
    """What CHECKER prints of the parts NAMES of SOURCE, or of all of it when NAMES is empty, when it finds a break, else ""."""
    done = subprocess.run([sys.executable, str(checker), "check", str(source), *[word for name in names for word in ("--part", name)]],
                          capture_output=True, text=True)
    return done.stdout + done.stderr if done.returncode else ""


def build(args, usage, script, layout, markup, data=lambda contract: contract, make=lambda parts, name: {}, keep=lambda parts, name, shown: {},
          extra=lambda pieces: {}):
    """Run the builder SCRIPT on ARGS and return the exit status. DATA is the page data a contract gives. Beside its formulas, a part's
    pieces are MAKE(parts, name) when built and KEEP(parts, name, the earlier page's blocks) when kept; EXTRA(pieces) is each further
    data block they give."""
    if {"-h", "--help"} & set(args):
        print(usage + USAGE)
        return 0
    if not 1 <= len(args) <= 2 or any(arg.startswith("-") for arg in args):
        print(usage + USAGE, file=sys.stderr)
        return 2
    here, source = script.parent, pathlib.Path(args[0])
    assets, checker = here.parent / "assets", here / "check-contract.py"
    beside = source.absolute()  # a folder named by `..` is the one the OS opens; a link elsewhere stays as named
    target = pathlib.Path(args[1]) if len(args) == 2 else (beside.resolve() if beside.name == ".." else beside).with_name("page.html")
    kept = refusal(target)
    if kept:
        print(kept, file=sys.stderr)
        return 1
    try:
        contract = load(source, layout)
        parts = split(contract, layout)
    except (OSError, ValueError, RecursionError):
        print(breaks(checker, source, []), end="", file=sys.stderr)
        return 1
    code = [checker, script, assets / "tags.json", *LIB.glob("*.py"), LIB / "tags.json"]
    keyed = keys(parts, layout, code_digest(code))
    shown = earlier(target)
    changed = [name for name, key in keyed.items() if shown.get("parts", {}).get(name) != key]
    found = breaks(checker, source, changed) if changed else ""
    if found:
        print(found, end="", file=sys.stderr)
        return 1
    drawn_before = shown.get("formulas") if isinstance(shown.get("formulas"), dict) else {}
    pieces, made = assembled(keyed, shown, lambda name: {"formulas": drawn(parts[name]), **make(parts, name)},
                             lambda name: {"formulas": {key: drawn_before[key] for key in named(parts[name]) if key in drawn_before},
                                           **keep(parts, name, shown)})
    formulas = {key: drawing for piece in pieces.values() for key, drawing in piece["formulas"].items()}
    blocks = {"data": data(contract), "tags": catalogue(assets / "tags.json"), "formulas": formulas, **extra(pieces), "parts": keyed}
    target.write_text(page(assets, contract["title"], markup, blocks))
    print(report(keyed, made))
    print(target)
    return 0
