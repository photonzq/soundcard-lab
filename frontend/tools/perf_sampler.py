"""The engine's and the gateway's CPU and memory over a window, on the machine they run on: the profiler
(perf_profile.py) runs this there for each window it measures, through the command given as its --remote-cmd, which
reads the script from its standard input; it can also be run by hand.

    python frontend/tools/perf_sampler.py [SECONDS]        (default 15)

Prints one JSON line: for "engine" and "gateway" (the first process of each name found), the CPU used over the window
in percent of one core (user and system time), the resident memory in MB and the threads; the machine's load averages
where the system has them, and its logical CPU count. Needs psutil.
"""
import json
import sys
import time

import psutil

NAMES = ("engine", "gateway", "engine.exe", "gateway.exe")


def sample(seconds):
    procs = {}
    for p in psutil.process_iter(["name"]):
        name = p.info["name"] or ""
        if name in NAMES:
            procs.setdefault(name.removesuffix(".exe"), p)
    t0 = time.monotonic()
    c0 = {}
    for k, p in procs.items():
        try:
            c0[k] = sum(p.cpu_times()[:2])
        except psutil.Error:
            pass
    time.sleep(seconds)
    dt = time.monotonic() - t0
    out = {}
    for k, p in procs.items():
        try:
            out[k] = {"cpu_pct": 100.0 * (sum(p.cpu_times()[:2]) - c0.get(k, 0.0)) / dt,
                      "rss_mb": p.memory_info().rss / 1e6, "threads": p.num_threads()}
        except psutil.Error:
            out[k] = None
    out["load"] = list(psutil.getloadavg()) if hasattr(psutil, "getloadavg") else None
    out["cpus"] = psutil.cpu_count()
    return out


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "-"]
    print(json.dumps(sample(float(args[0]) if args else float(globals().get("SECONDS", 15.0)))))
