"""The gateway's heap over a heaptrack run, from the massif export of its trace: on the Linux test computer,
`heaptrack_print -M massif.out --massif-threshold 100 gateway.zst`, then the snapshots' time (s) and mem_heap_B pairs
written as two columns (`grep -E "^(time|mem_heap_B)=" massif.out | paste - - | awk -F"[=\\t]" '{print $2, $4}'`).
Prints, for each window of `--window` seconds, the heap's last, largest and smallest value, with the wall-clock time of
the window's start when `--start HH:MM:SS` gives the gateway's start.

  python heap_over_time.py <heap_over_time.txt> [--window 300] [--start 16:00:22]
"""
import argparse
from datetime import datetime, timedelta

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--window", type=float, default=300.0)
    ap.add_argument("--start", default=None)
    a = ap.parse_args()
    d = np.loadtxt(a.path)
    t, h = d[:, 0], d[:, 1] / 2**20
    t0 = datetime.strptime(a.start, "%H:%M:%S") if a.start else None
    print(f"{len(t)} snapshots over {t[-1]:.0f} s; heap smallest {h.min():.2f} MiB, largest {h.max():.2f} MiB, "
          f"last {h[-1]:.2f} MiB")
    edges = np.arange(0.0, t[-1] + a.window, a.window)
    k = np.digitize(t, edges)
    print("window from     last MiB   largest   smallest")
    for i in range(1, len(edges)):
        m = k == i
        if not m.any():
            continue
        label = (t0 + timedelta(seconds=edges[i - 1])).strftime("%H:%M") if t0 else f"{edges[i - 1]:7.0f} s"
        print(f"{label:12s} {h[m][-1]:11.2f} {h[m].max():9.2f} {h[m].min():10.2f}")


if __name__ == "__main__":
    main()
