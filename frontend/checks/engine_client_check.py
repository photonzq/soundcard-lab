"""Checks of the client package's engine discovery that need no engine (scm_client/engine.py): process_running for this
process, a child process before and after it ends, process number 0 (which an engine writes into its directory when it
stops) and a number no process has; and, when no engine runs, Engine.connect raising EngineGone. Each check prints its
value, reference, error and tolerance.

    python frontend/checks/engine_client_check.py"""
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scm_client.engine import Engine, EngineGone, process_running  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance=0):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {reference}, error {err}, tolerance {tolerance}")


def main():
    print("process_running")
    check("this process runs (1 = yes)", 1 if process_running(os.getpid()) else 0, 1)
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    check("a child process runs (1 = yes)", 1 if process_running(child.pid) else 0, 1)
    child.kill()
    child.wait(10)
    check("the child ended and reaped: it runs (0 = no)", 1 if process_running(child.pid) else 0, 0)
    check("process number 0, written by an engine that stopped (0 = no)", 1 if process_running(0) else 0, 0)
    # Windows' numbers are multiples of 4; Linux's lie at most at pid_max, 2^22 at most
    check("a number no process has, 4194307 (0 = no)", 1 if process_running(4194307) else 0, 0)
    print("Engine.connect")
    try:
        e = Engine("engine-client-check").connect()
        e.close()
        print("  (an engine runs here: the refusal of a stopped engine is not checked)")
    except EngineGone as why:
        check(f"no engine running: EngineGone ({why}) (1 = raised)", 1, 1)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
