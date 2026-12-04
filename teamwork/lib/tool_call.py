"""Runs an outside tool with a time limit, so a hung one ends the script that asked it."""
import math
import os
import pathlib
import subprocess


ceiling = None  # seconds no call outlasts, set by a caller whose host kills it sooner than the tool's own limit


class NoAnswer(RuntimeError):
    """A call stopped at its limit, which may have done part of what it was asked."""


def run(argv, extra=0, **options):
    """subprocess.run of ARGV, stopped at its tool's limit plus EXTRA seconds, the wait the call itself asks of the tool, by a NoAnswer naming the call and the limit."""
    tool = pathlib.Path(str(argv[0])).name
    # kept TEAMWORK_TOOL_TIMEOUT as a seam: a replay waits a second for a stand-in that never answers
    given = os.environ.get("TEAMWORK_TOOL_TIMEOUT")
    try:
        # git and gh move whole repositories over the network
        seconds = float(given or (300 if tool in ("git", "gh") else 20)) + extra
        if not math.isfinite(seconds):
            raise ValueError(given)
    except ValueError as e:  # a RuntimeError, so a reader of the tool's output does not take it for no output
        raise RuntimeError(f"TEAMWORK_TOOL_TIMEOUT {given!r}: not a number of seconds") from e
    seconds = min(seconds, ceiling or seconds)
    if options.pop("capture_output", False):
        options["stdout"] = options["stderr"] = subprocess.PIPE
    sent, check = options.pop("input", None), options.pop("check", False)
    if sent is not None:
        options["stdin"] = subprocess.PIPE
    with subprocess.Popen(argv, **options) as process:
        try:
            out, err = process.communicate(sent, timeout=seconds)
        except subprocess.TimeoutExpired as e:
            stop(process)
            raise NoAnswer(f"{' '.join(str(word) for word in argv[:3])}: no answer within {seconds:g}s; check the state it acts on before you retry") from e
    done = subprocess.CompletedProcess(argv, process.returncode, out, err)
    if check:
        done.check_returncode()
    return done


def stop(process):
    """Ends PROCESS by SIGTERM first, on which git removes its lock files, and by SIGKILL when it stays."""
    process.terminate()
    try:
        process.wait(5)
    except subprocess.TimeoutExpired:
        process.kill()
