"""Analysis of e2x2_chop_probe.py's recording: each channel demodulated over whole cycles of the tone (192 frames at
192 kHz and 1 kHz), then the cycles whose amplitude falls below half the channel's median or whose phase moves by more
than 0.05 rad from the previous cycle, grouped into events with their time, length, depth and phase jump; a lasting
phase step is also reported as the alignment's change in frames. The engine's flagged blocks are placed on the same
time line (frames from the recording's first frame).

    python e2x2_chop_analyse.py <the probe's output folder> [--freq 1000]"""
import argparse
import json
import math
from pathlib import Path

import numpy as np


def demod(x, rate, f):
    """Complex amplitude per whole cycle: mean of x * exp(-j 2 pi f n / rate) * 2 over each cycle."""
    per = int(round(rate / f))
    n = (len(x) // per) * per
    k = np.arange(n)
    z = (x[:n].astype(np.float64) * np.exp(-2j * np.pi * f * k / rate)).reshape(-1, per).mean(axis=1) * 2
    return z, per


def events(z, per, rate, name):
    a = np.abs(z)
    med = float(np.median(a))
    ph = np.unwrap(np.angle(z))
    dph = np.diff(ph, prepend=ph[0])
    bad = (a < 0.5 * med) | (np.abs(dph) > 0.05)
    idx = np.flatnonzero(bad)
    groups = []
    for i in idx:
        if groups and i - groups[-1][-1] <= 2:
            groups[-1].append(i)
        else:
            groups.append([i])
    out = []
    for g in groups:
        i0, i1 = g[0], g[-1]
        before = float(np.median(ph[max(0, i0 - 50):max(1, i0 - 2)])) if i0 > 3 else float(ph[0])
        after = float(np.median(ph[i1 + 3:i1 + 53])) if i1 + 53 < len(ph) else float(ph[-1])
        out.append({"t_s": float(i0 * per / rate), "cycles": int(i1 - i0 + 1), "min_amp_rel": float(a[i0:i1 + 1].min() / med),
                    "phase_step_rad": after - before})
    print(f"{name}: median amplitude {med:.5f} FS ({20 * math.log10(med):.2f} dBFS peak), {len(a)} cycles, "
          f"cycles below half {int(np.sum(a < 0.5 * med))}, cycles with a phase move > 0.05 rad "
          f"{int(np.sum(np.abs(dph) > 0.05))}, events {len(out)}")
    return out, med


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--freq", type=float, default=1000.0)
    args = ap.parse_args()
    d = Path(args.folder)
    rep = json.loads((d / "report.json").read_text())
    rate = rep["rate"]
    cin = np.load(d / "capture_in123.npy")
    rout = np.load(d / "render_out13.npy")
    allev = {}
    for name, x in (("output ring, output 1", rout[:, 0]), ("output ring, output 3", rout[:, 1]),
                    ("input 1 (analog loop)", cin[:, 0]), ("input 2 (analog loop)", cin[:, 1]),
                    ("input 3 (digital loop)", cin[:, 2])):
        z, per = demod(x, rate, args.freq)
        ev, med = events(z, per, rate, name)
        allev[name] = ev
        for e in ev[:15]:
            step_frames = e["phase_step_rad"] * rate / (2 * math.pi * args.freq)
            print(f"    at {e['t_s']:8.3f} s: {e['cycles']} cycles, amplitude down to {e['min_amp_rel']:.3f} of the "
                  f"median, lasting phase step {e['phase_step_rad']:+.4f} rad = {step_frames:+.2f} frames")
        if len(ev) > 15:
            print(f"    ... {len(ev) - 15} more")
    # zero runs in the raw samples (a block of silence inside the sine)
    for name, x in (("input 1", cin[:, 0]), ("input 3", cin[:, 2]), ("output 1", rout[:, 0])):
        zero = np.abs(x) < 1e-9
        edges = np.flatnonzero(np.diff(zero.astype(np.int8)))
        runs = []
        start = 0 if zero[0] else None
        for i in edges:
            if zero[i + 1]:
                start = i + 1
            elif start is not None:
                runs.append((start, i + 1 - start))
                start = None
        long_runs = [(s, n) for s, n in runs if n >= 8]
        print(f"{name}: runs of 8 or more exact zeros: {len(long_runs)}" +
              (": " + ", ".join(f"{n} frames at {s / rate:.4f} s" for s, n in long_runs[:10]) if long_runs else ""))
    for name in ("capture", "render"):
        fb = rep["flagged_blocks"][name]
        first = rep["capture_first_index"] if name == "capture" else rep["render_first_index"]
        print(f"flagged {name} blocks: {len(fb)}" + "".join(
            f"\n    flags {b['flags']:#x} at {(b['first_index'] - first) / rate:8.3f} s, {b['frames']} frames"
            for b in fb[:15]))
    (d / "events.json").write_text(json.dumps(allev, indent=1))


if __name__ == "__main__":
    main()
