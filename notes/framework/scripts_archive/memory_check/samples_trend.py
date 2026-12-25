"""Trends in the memory sampler's record (linux_mem_sampler.sh): for each quantity of the engine and the gateway, its
first and last value, its smallest and largest, the times it changed, and the slope of a least-squares line over the
samples after the first `--skip` minutes (the start-up), in units per hour; with a coarse table every `--every` samples.

  python samples_trend.py <samples.txt> [--skip 10] [--every 15]
"""
import argparse
import re
from datetime import datetime

import numpy as np

KEYS = ["anon_kB", "priv_dirty_kB", "shmem_kB", "rss_kB", "data_kB", "threads", "fds", "maps", "shm_maps",
        "shm_deleted", "cpu_ticks"]


def parse(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        if "stopped" in line or not line.strip():
            continue
        t = datetime.fromisoformat(line.split()[0])
        row = {"t": t}
        for proc, body in re.findall(r" (engine|gateway)((?: \w+=\S+)+?)(?= engine| gateway| tcp_|$)", line):
            for k, v in re.findall(r"(\w+)=(\S+)", body):
                row[f"{proc}.{k}"] = float(v)
        for k, v in re.findall(r"(tcp_\w+|shm_files|shm_kB)=(\S+)", line.split(" gateway ")[-1]):
            row[k] = float(v)
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path")
    ap.add_argument("--skip", type=float, default=10.0)
    ap.add_argument("--every", type=int, default=15)
    a = ap.parse_args()
    rows = parse(a.path)
    t0 = rows[0]["t"]
    hours = np.array([(r["t"] - t0).total_seconds() / 3600 for r in rows])
    print(f"{len(rows)} samples from {rows[0]['t']} to {rows[-1]['t']} ({hours[-1]:.2f} h)")
    names = [f"{p}.{k}" for p in ("engine", "gateway") for k in KEYS] + ["tcp_established", "tcp_close_wait",
                                                                          "shm_files", "shm_kB"]
    fit = hours >= a.skip / 60
    print(f"{'quantity':26s} {'first':>10s} {'last':>10s} {'min':>10s} {'max':>10s} {'changes':>7s} "
          f"{'slope/h':>10s}")
    for n in names:
        y = np.array([r.get(n, np.nan) for r in rows])
        if np.all(np.isnan(y)):
            continue
        ch = int(np.sum(np.diff(y) != 0))
        slope = np.polyfit(hours[fit], y[fit], 1)[0] if fit.sum() > 2 else float("nan")
        print(f"{n:26s} {y[0]:10.0f} {y[-1]:10.0f} {np.nanmin(y):10.0f} {np.nanmax(y):10.0f} {ch:7d} {slope:10.1f}")
    print()
    cols = ["gateway.anon_kB", "gateway.priv_dirty_kB", "gateway.shmem_kB", "gateway.threads", "gateway.fds",
            "gateway.maps", "engine.anon_kB", "engine.shmem_kB", "tcp_established", "tcp_close_wait"]
    print("time      " + " ".join(f"{c.split('.')[-1][:12]:>12s}" for c in cols))
    for i in list(range(0, len(rows), a.every)) + [len(rows) - 1]:
        r = rows[i]
        print(r["t"].strftime("%H:%M:%S") + "  " + " ".join(f"{r.get(c, float('nan')):12.0f}" for c in cols))


if __name__ == "__main__":
    main()
