"""Check of the command-line options' crash cases (engine/apps/engine_main.cpp, gateway/src/main.cpp,
launcher/launcher.cpp): a value that would crash a program, hit undefined behaviour or leave it stuck is refused at
once, with exit code 2 and a line naming the option; a value that breaks nothing is taken as before, odd or not (the
user's rule: only the crash cases are refused there). Each run stops at the options: a refused value ends it; a taken
value is followed by an option that ends it (--no-capture --no-render for the engine, an unknown option for the
gateway, --version for the launcher), so that no device is opened and no engine or gateway starts. Each check prints
its value, the reference, the error and the tolerance.

    python frontend/checks/options_check.py --engine <engine.exe> --gateway <gateway.exe> [--launcher <soundcardlab.exe>]"""
import argparse
import os
import subprocess
import sys
import tempfile

FAILED = []


def check(name, value, reference, tolerance=0):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value}, reference {reference}, error {err}, tolerance {tolerance}")


def run(program, args):
    env = dict(os.environ)
    env.pop("SCM_ENGINE_ARGS", None)  # the engine appends these to its command line
    r = subprocess.run([program] + args, capture_output=True, text=True, timeout=20, env=env)
    return r.returncode, r.stdout + r.stderr


def refused(program, args, words):
    code, out = run(program, args)
    check(f"{' '.join(args)}: refused, exit code 2", code, 2)
    check(f"{' '.join(args)}: the line names it ({words!r}; 1 = yes)", float(words in out), 1.0)


def taken(program, args, stop, bad_words):
    code, out = run(program, args + stop)
    check(f"{' '.join(args)}: taken, no refusal line ({bad_words!r}; 1 = absent)", float(bad_words not in out), 1.0)
    return code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", required=True)
    ap.add_argument("--gateway", required=True)
    ap.add_argument("--launcher")
    a = ap.parse_args()

    print("engine: values that break it are refused")
    for opt, value in [("--ring-seconds", "1e20"), ("--ring-seconds", "-5"), ("--ring-seconds", "nan"),
                       ("--ring-seconds", "inf"), ("--buffer-ms", "-1"), ("--buffer-ms", "1e10"),
                       ("--queue-ms", "-1"), ("--queue-ms", "nan"), ("--ramp-ms", "-1"), ("--ramp-ms", "6e6"),
                       ("--poll-ms", "-1"), ("--poll-ms", "3e9"), ("--pilot-search-s", "-1"),
                       ("--pilot-search-s", "nan"), ("--pilot-search-s", "2e6")]:
        refused(a.engine, [opt, value], f"{opt} {value}: the value must be a finite number")
    code, _ = run(a.engine, ["--rt-priority", "1e30"])
    check("--rt-priority 1e30: refused, exit code 2", code, 2)

    print("engine: values that break nothing are taken as before")
    stop = ["--no-capture", "--no-render"]  # both: the options end in the usage, no device opened
    for opt, value in [("--ring-seconds", "10"), ("--ring-seconds", "0"), ("--ring-seconds", "abc"),
                       ("--buffer-ms", "0"), ("--queue-ms", "0"), ("--ramp-ms", "5e6"), ("--poll-ms", "2"),
                       ("--limit-dbfs", "6"), ("--limit-dbfs", "nan"), ("--pilot-search-s", "2"),
                       ("--pilot-search-s", "0.2")]:
        taken(a.engine, [opt, value], stop, "must be a finite number")

    print("engine: the instance (framework_plan.md, Section 148)")
    refused(a.engine, ["--instance", "0"], "--instance 0: the value must be a finite number from 1 to 100")
    refused(a.engine, ["--instance", "101"], "--instance 101: the value must be a finite number from 1 to 100")
    refused(a.engine, ["--instance", "2.5"], "--instance 2.5: the instance must be a whole number")
    taken(a.engine, ["--instance", "3"], stop, "--instance 3:")

    print("gateway")
    refused(a.gateway, ["--fps", "inf"], "--fps inf: the passes per second must be finite")
    for opt in ("--port-tries", "--instance"):  # 1 to 100 (Section 148)
        refused(a.gateway, [opt, "0"], f"{opt} 0: a whole number from 1 to 100")
        refused(a.gateway, [opt, "101"], f"{opt} 101: a whole number from 1 to 100")
        refused(a.gateway, [opt, "1.5"], f"{opt} 1.5: a whole number from 1 to 100")
        taken(a.gateway, [opt, "16"], ["--no-such-option"], "a whole number")
    taken(a.gateway, ["--fps", "30"], ["--no-such-option"], "must be finite")
    taken(a.gateway, ["--fps", "0"], ["--no-such-option"], "must be finite")  # 0 takes the default 30
    code, out = run(a.gateway, ["--port", "99999999999", "--no-such-option"])
    check("--port 99999999999: no crash, the options end in the usage (exit code 2)", code, 2)
    # the data folder (framework_plan.md, Section 185.18): a full path, so that a relative one cannot land in
    # whichever folder the gateway happens to start in
    refused(a.gateway, ["--data-dir", "relative-folder"], "--data-dir relative-folder: the data folder must be a full path")
    taken(a.gateway, ["--data-dir", os.path.abspath(tempfile.gettempdir())], ["--no-such-option"], "must be a full path")

    if a.launcher:
        print("launcher")
        refused(a.launcher, ["--port", "99999999999"], "the port must be from 1 to 65535")
        refused(a.launcher, ["--port", "-1"], "the port must be from 1 to 65535")
        code, out = run(a.launcher, ["--port", "8765", "--version"])
        check("--port 8765 --version: taken, exit code 0", code, 0)
        refused(a.launcher, ["--port-tries", "0"], "--port-tries takes a whole number from 1 to 100")
        refused(a.launcher, ["--port-tries", "101"], "--port-tries takes a whole number from 1 to 100")
        code, out = run(a.launcher, ["--port-tries", "4", "--version"])
        check("--port-tries 4 --version: taken, exit code 0", code, 0)

    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
