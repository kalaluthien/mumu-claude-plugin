#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.14"
# ///
"""Replay the calls logged by the hc 0.1.23 probes in `fake-hc/probes/` against the fake `fake-hc/hc`, in the order the probes ran, one fake state for all,
and print `fail <log> <call>: <what differs>` for each answer, its stdout and stderr together as a probe logged them, that differs from the logged one in its exit code, its kind (JSON or text, and an error's
`kind`), its JSON fields (`foreground` aside, which hc adds only once it has seen a terminal's program) or the value of a field the session port reads,
then a summary line and `PASS` or `FAIL`, exiting 1 on any failure.

usage: replay-fake-hc.py

A call of a verb the fake does not take (`--version`, `exec`, `interrupt`, `schema`, `server`) is counted as skipped; a terminal a log uses before any
logged `run` names it, since the probe started it off the log, is first started in the fake as a shell; a wait on `--output` ends on text a
probe printed off the log, so its `reason` is not compared. No probe logged a name over 32 characters or an error's `hint`, so the fake's name limit and its
hints are not replayed."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
FAKE = HERE / "fake-hc" / "hc"
LOGS = [HERE / "fake-hc" / "probes" / f"probe-{name}.log" for name in ("shell", "more", "claude", "claude-2", "claude-3", "claude-4")]
VERBS = {"ls", "get", "run", "send", "keys", "wait", "read", "label", "kill", "rm"}
TARGETED = VERBS - {"ls", "run"}
# the fields the session port reads, whose values must match too
READ = ("address", "name", "state", "labels", "removed", "started", "reason", "turn", "signal", "exit_code")
# a wait on `--output` ends on text printed during it, which a probe printed off the log, so its reason is not compared
OUTPUT_READ = tuple(key for key in READ if key != "reason")


def calls(log):
    """(command words after `hc`, output, exit code) per logged call that ends in an `[exit <n>]` line."""
    sections = log.read_text().split("\n### `hc ")[1:]
    for section in sections:
        command, _, body = section.partition("`")
        lines = body.split("```")[1].strip("\n").splitlines() if body.count("```") >= 2 else []
        if lines and lines[-1].startswith("[exit "):
            yield command.split(), "\n".join(lines[:-1]), int(lines[-1][6:-1])


def as_json(text):
    try:
        return json.loads(text)
    except ValueError:
        return None


def status(value):
    return value.get("state") if isinstance(value, dict) else value


def differences(logged, answer, read=READ):
    """What differs between the logged output and the fake's, each as a short phrase, comparing the values of the fields READ names."""
    want, got = as_json(logged), as_json(answer)
    if want is None or got is None:
        return [] if (want is None) == (got is None) else [f"kind {'text' if want is None else 'JSON'} logged, {'text' if got is None else 'JSON'} answered"]
    if "error" in want or "error" in got:
        return [] if (want.get("error") or {}).get("kind") == (got.get("error") or {}).get("kind") else \
            [f"error {(want.get('error') or {}).get('kind')} logged, {(got.get('error') or {}).get('kind')} answered"]
    found = []
    if set(want) - {"foreground"} != set(got) - {"foreground"}:
        found.append(f"fields {sorted(set(want) ^ set(got) - {'foreground'})} differ")
    found += [f"{key} {want[key]!r} logged, {got.get(key)!r} answered" for key in read if key in want and want[key] != got.get(key)]
    if "status" in want and status(want["status"]) != status(got.get("status")):
        found.append(f"status {status(want['status'])!r} logged, {status(got.get('status'))!r} answered")
    if "terminals" in want and [row.get("name") for row in want["terminals"]] != [row.get("name") for row in got.get("terminals", [])]:
        found.append("listed terminals differ")
    return found


def main(args):
    if {"-h", "--help"} & set(args):
        print(__doc__)
        return 0
    if args:
        print(__doc__, file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory() as folder:
        env = {**os.environ, "TEAMWORK_FAKE_HC_STATE": f"{folder}/state.json", "TEAMWORK_FAKE_HC_REFUSED": f"{folder}/refused"}
        hc = lambda words: subprocess.run([sys.executable, FAKE, *words], capture_output=True, text=True, env=env, cwd=folder)
        known, replayed, skipped, failures = set(), 0, 0, []
        for log in LOGS:
            for words, logged, code in calls(log):
                if words[0] not in VERBS:
                    skipped += 1
                    continue
                target = words[1] if words[0] in TARGETED else None
                if target and target not in known and as_json(logged) and (as_json(logged).get("error") or {}).get("kind") != "not_found":
                    hc(["run", "--bg", "--no-parent", "--name", target, "sh"])
                if words[0] == "run" and "--name" in words:
                    known.add(words[words.index("--name") + 1])
                known.add(target)
                done = hc(words)
                replayed += 1
                found = ([f"exit {code} logged, {done.returncode} answered"] if done.returncode != code else []) + differences(logged, (done.stdout + done.stderr).strip(), OUTPUT_READ if "--output" in words else READ)
                failures += [f"fail {log.name} hc {' '.join(words)[:80]}: {'; '.join(found)}"] if found else []
        refused = pathlib.Path(folder, "refused")
        failures += [f"fail refused: {line}" for line in (refused.read_text().splitlines() if refused.exists() else [])]
    print(*failures, sep="\n") if failures else None
    print(f"{replayed} calls replayed, {skipped} skipped, {len(failures)} failed")
    ok = not failures and replayed
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
