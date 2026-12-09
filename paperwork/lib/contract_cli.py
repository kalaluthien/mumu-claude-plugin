"""The command line both skills' contract checkers share: the calls that read the same for either kind of contract, and the check of one."""
import sys

from contract_copies import copies
from contract_parts import checked, load, split_to

USAGE = """

Either skill's checker also takes:
usage: check-contract.py check CONTRACT.json [--root DIR]   print each break as `where: rule: message`, then `ok`, or the break count
                                                            on stderr; with --root, each source path must name a file inside DIR
usage: check-contract.py check CONTRACT.json --part PART    the same for the part PART alone, `top` or `levels/<id>`, reading of the
                                                            other parts only what its rules compare; --part may come once per part
usage: check-contract.py split CONTRACT.json FOLDER         write the contract's parts as files under FOLDER, `top.json` and
                                                            `levels/<id>.json`, and print each path
usage: check-contract.py tags                               print each tag with its meaning and the items it calls for
usage: check-contract.py rules                              print each rule and what it asks
usage: check-contract.py fixtures                           check every contract of fixtures/, a whole one or a copy `contract-copies.json`
                                                            holds as changes to one, with the skill's folder as its root: one named for a
                                                            rule, or opening with its name and `-`, must break that rule alone, any other
                                                            must pass; each rule needs a contract of its own name; prints `ok <name>` or
                                                            `refused <name>: <rules>` per contract, `FAIL <reason>` per miss, then PASS
                                                            or FAIL

CONTRACT.json may be a folder of part files that `split` wrote."""


def tags(catalogue, kinds):
    """Print each tag of the KINDS in CATALOGUE with its meaning and items."""
    def said(item):
        return f"{item['name']}: {item['form']}, such as {item['example']}"
    for kind in kinds:
        for tag, entry in catalogue[kind].items():
            print(f"{kind} {tag}: {entry['meaning']}")
            for item in entry["items"]:
                print(f"    {item['name']} ({item['label']}{', key' if item.get('key') else ''}): {item['form']}, such as {item['example']}")
        print(f"every {kind}: " + "; ".join(said(item) for item in catalogue["common"][kind]))


def fixtures(skill, rules, breaks):
    """Check every contract of SKILL's fixtures against the RULE its name claims; the exit status."""
    failed = 0
    held = dict(copies(skill / "fixtures"))
    for name, contract in held.items():
        broken = {rule for _, rule, _ in breaks(contract, skill)}
        wanted = {rule for rule in rules if name == rule or name.startswith(rule + "-")}
        print(f"refused {name}: {', '.join(sorted(broken))}" if broken else f"ok {name}")
        if broken != wanted:
            failed += 1
            print(f"FAIL {name}: broke {', '.join(sorted(broken)) or 'nothing'}, expected {', '.join(sorted(wanted)) or 'nothing'}")
    missing = sorted(set(rules) - set(held))
    for rule in missing:
        print(f"FAIL no fixture breaks {rule}")
    print("FAIL" if failed or missing else "PASS")
    return 1 if failed or missing else 0


def shared(args, usage, skill, catalogue, kinds, rules, breaks, layout):
    """The exit status of a call either checker answers alike, or None for any other call."""
    if {"-h", "--help"} & set(args):
        print(usage + USAGE)
    elif args == ["tags"]:
        tags(catalogue, kinds)
    elif args == ["rules"]:
        for rule, asks in rules.items():
            print(f"{rule}: {asks}")
    elif args == ["fixtures"]:
        return fixtures(skill, rules, breaks)
    elif len(args) == 3 and args[0] == "split" and not any(arg.startswith("-") for arg in args[1:]):
        try:
            print("\n".join(str(path) for path in split_to(args[1], args[2], layout)))
        except (OSError, ValueError, RecursionError) as error:
            print(f"{args[1]}: {error}", file=sys.stderr)
            return 1
    else:
        return None
    return 0


def options(args, names):
    """ARGS without its trailing `--option value` pairs of NAMES, and those pairs in the order written; no args left when one is
    written wrong."""
    found = []
    while len(args) >= 4 and args[-2] in names and not args[-1].startswith("-"):
        found.insert(0, (args[-2], args[-1]))
        args = args[:-2]
    return args, found


def judged(path, chosen, layout, breaks, root):
    """The contract at PATH when it, or its parts CHOSEN, breaks no rule; else None, what it breaks printed."""
    try:
        contract = load(path, layout)
        found = checked(contract, chosen, layout, lambda shown: breaks(shown, root)) if chosen else breaks(contract, root)
    except (OSError, ValueError, RecursionError) as error:  # a contract nested past Python's depth is refused, not a traceback
        print(f"{path}: {error}", file=sys.stderr)
        return None
    for where, rule, message in found:
        print(f"{where}: {rule}: {message}")
    if found:
        print(f"{len(found)} breaks; `check-contract.py rules` says what each rule asks", file=sys.stderr)
        return None
    return contract
