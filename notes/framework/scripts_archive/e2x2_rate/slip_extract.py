"""The two-packet slip caught by e2x2_chop_probe.py (framework_plan.md, Section 69): finds the first run of at least 40
exact zeros on input 3 (the E2x2's digital loop) of a probe recording, and saves for the figure the samples of inputs 1
and 3 from 5 ms before to 5 ms after it, and the phase of each whole cycle of the tone on inputs 1, 2 and 3 from 2 s
before to 2 s after it (radians, unwrapped, relative to the median before the run). Writes slip_window.npz in the
recording's folder.

    python slip_extract.py <the probe's output folder> [--freq 1000]"""
import argparse
import json
from pathlib import Path

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--freq", type=float, default=1000.0)
    args = ap.parse_args()
    d = Path(args.folder)
    rep = json.loads((d / "report.json").read_text())
    rate = rep["rate"]
    x = np.load(d / "capture_in123.npy")
    zero = np.abs(x[:, 2]) < 1e-9
    run_start, run_len, i = None, 0, 0
    while i < len(zero):
        if zero[i]:
            j = i
            while j < len(zero) and zero[j]:
                j += 1
            if j - i >= 40:
                run_start, run_len = i, j - i
                break
            i = j
        i += 1
    if run_start is None:
        raise SystemExit("no run of 40 or more zeros on input 3")
    w = int(0.005 * rate)
    a, b = max(0, run_start - w), min(len(x), run_start + run_len + w)
    per = int(round(rate / args.freq))
    c0 = max(0, (run_start - 2 * rate) // per)
    c1 = min(len(x) // per, (run_start + 2 * rate) // per)
    k = np.arange(c0 * per, c1 * per)
    ref = np.exp(-2j * np.pi * args.freq * k / rate)
    phases = []
    for ch in range(3):
        z = (x[c0 * per:c1 * per, ch].astype(np.float64) * ref).reshape(-1, per).mean(axis=1)
        ph = np.unwrap(np.angle(z))
        before = (np.arange(c0, c1) * per) < run_start - per
        ph = ph - np.median(ph[before])
        phases.append(ph)
    np.savez(d / "slip_window.npz", rate=rate, freq=args.freq, run_start=run_start, run_len=run_len,
             first_index=rep["capture_first_index"], samples_first=a, samples=x[a:b, [0, 2]],
             cycle_first=c0 * per, cycle_frames=per, phases=np.array(phases))
    print(f"zero run of {run_len} frames at frame {run_start} of the recording "
          f"({run_start / rate:.4f} s; {(rep['capture_first_index'] + run_start) / rate:.3f} s after the capture started)")
    for ch, ph in enumerate(phases):
        after = (np.arange(c0, c1) * per) > run_start + run_len + per
        print(f"  input {ch + 1}: phase after the run {np.median(ph[after]):+.4f} rad "
              f"({np.median(ph[after]) * rate / (2 * np.pi * args.freq):+.2f} frames)")


if __name__ == "__main__":
    main()
