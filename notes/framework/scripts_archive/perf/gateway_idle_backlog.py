"""Measures the gateway's CPU with no page connected, before and after its spectrogram backlog fills: the rows are taken
away only while a page is open and Run is on, so with no page they pile up to kSgramPendingMax (2000) rows, about 21 s
at the default settings (93.75 rows/s), after which each new row erases the oldest from the front of a std::vector and
moves the whole backlog (processing.cpp; the performance review's item 3). Starts the engine (no output stream) and the
gateway here, samples the gateway's CPU over 5-20 s and over 35-50 s after it started, prints both, and stops them.
Run from the repository root:

    python notes/framework/scripts_archive/perf/gateway_idle_backlog.py [--port 8798]
"""
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "frontend" / "checks"))
import page_render_check as prc  # noqa: E402
from page_render_check import Engine, EngineGone, L, gateway_command, programs  # noqa: E402


def cpu_over(p, t_from, t_to, t0):
    while time.monotonic() - t0 < t_from:
        time.sleep(0.1)
    c0, a = sum(p.cpu_times()[:2]), time.monotonic()
    while time.monotonic() - t0 < t_to:
        time.sleep(0.1)
    return 100.0 * (sum(p.cpu_times()[:2]) - c0) / (time.monotonic() - a)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8798)
    args = ap.parse_args()
    logs = Path(tempfile.mkdtemp(prefix="scm-backlog-"))
    eng = subprocess.Popen([str(prc.engine_bin() / programs.ENGINE), "--capture-shared", "--no-render"],
                           stdout=open(logs / "engine.txt", "w"), stderr=subprocess.STDOUT)
    gw = None
    try:
        t0 = time.monotonic()
        while True:
            try:
                Engine("backlog-probe").connect().close()
                break
            except EngineGone:
                if eng.poll() is not None or time.monotonic() - t0 > 10:
                    raise RuntimeError("the engine did not start")
                time.sleep(0.2)
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=open(logs / "gateway.txt", "w"),
                              stderr=subprocess.STDOUT)
        p = psutil.Process(gw.pid)
        t0 = time.monotonic()
        before = cpu_over(p, 5, 20, t0)
        after = cpu_over(p, 35, 50, t0)
        print(f"gateway CPU with no page: {before:.1f} % of a core over 5-20 s (backlog filling), "
              f"{after:.1f} % over 35-50 s (backlog full, each row moves it); RSS {p.memory_info().rss / 1e6:.1f} MB")
    finally:
        if gw is not None:
            gw.terminate()
            gw.wait(5)
        try:
            e = Engine("backlog-stop").connect()
            e.command(L.CMD_SHUTDOWN)
            e.close()
            eng.wait(10)
        except Exception:
            eng.terminate()
    return 0


if __name__ == "__main__":
    sys.exit(main())
