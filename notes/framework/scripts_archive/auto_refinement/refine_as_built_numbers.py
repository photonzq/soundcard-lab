"""Numbers for plan Section 108.10, the automatic refinement as built. Prints:

1. The decided rule as built (engine/src/refine.h, written again in refine_check_references.positions): the 3563A's
   test with the test for an extreme, T = 2 dB, the finest spacing 1/100 or 1/200 of the grid's, no noise, intervals split in
   proportion to their change, no part of a split interval finer than the finest spacing. On the FRA page's default
   grid (100 Hz to 10 kHz, 20 points) with each feature at 64 positions across 885.9 to 1128.8 Hz
   (refinement_numbers.positions): per response the mean points added, the largest number of passes, the median and
   the largest error of the extreme, and the mean time of settle and dwell; beside it the rule as built with the finest
   spacing 1/200 (R = 200), and the design's model (refinement_numbers.refine, criterion "bracket"), which bisected an
   interval just wider than one finest spacing.
2. The FRA's check in the simulated loop (engine/diagnostics/dsp_checks.cpp, check_fra_refinement): a digital biquad
   low-pass at 1.1 kHz, Q 5, times 0.5, at 48 kHz, measured from 300 Hz to 3 kHz in 6 points. Each pass's
   frequencies and levels as the engine's worker places them: the rule on the table's single-precision levels and
   phases (the check replays the engine exactly this way).

Run:  python refine_as_built_numbers.py      (about twenty seconds)
"""
import math

import numpy as np

import refine_check_references as rc
import refinement_numbers as rn


def refine_built(response, **kw):
    """The passes of the rule as built on the default grid: (sorted frequencies, levels by frequency, passes,
    points added), as refinement_numbers.refine returns them."""
    f = rn.grid()
    grid_step = math.log(f[1] / f[0])

    def point(x):
        h = complex(response(x))
        return (math.log(x), 20.0 * math.log10(abs(h)), math.degrees(math.atan2(h.imag, h.real)), 0.0)

    pts = [point(x) for x in f]
    passes = added = 0
    while True:
        new = rc.positions(sorted(pts), grid_step, **kw)
        if not new:
            break
        passes += 1
        added += len(new)
        pts += [point(math.exp(u)) for u in new]
    pts.sort()
    xs = [math.exp(p[0]) for p in pts]
    return xs, {x: p[1] for x, p in zip(xs, pts)}, passes, added


def statistics(make, kind, true, refine):
    added, passes, errs, times = [], [], [], []
    for f0 in rn.positions():
        xs, g, p, a = refine(make(f0))
        added.append(a)
        passes.append(p)
        times.append(sum(rn.point_time(x) for x in xs))
        vals = [g[x] for x in xs]
        if kind == "max":
            errs.append(true - max(vals))
        elif kind == "min":
            errs.append(min(vals) - true)
    med = float(np.median(errs)) if errs else float("nan")
    worst = float(max(errs)) if errs else float("nan")
    return float(np.mean(added)), int(max(passes)), med, worst, float(np.mean(times))


def biquad_case():
    fs, f0, q = 48000.0, 1100.0, 5.0
    w0 = 2.0 * math.pi * f0 / fs
    alpha, cw = math.sin(w0) / (2.0 * q), math.cos(w0)
    a0 = 1.0 + alpha
    b = [(1.0 - cw) / 2.0 / a0, (1.0 - cw) / a0, (1.0 - cw) / 2.0 / a0]
    a = [1.0, -2.0 * cw / a0, (1.0 - alpha) / a0]

    def device(f):
        z1 = np.exp(-2j * np.pi * f / fs)
        return 0.5 * (b[0] + b[1] * z1 + b[2] * z1 * z1) / (a[0] + a[1] * z1 + a[2] * z1 * z1)

    lo, hi, n = 300.0, 3000.0, 6
    grid = [lo * (hi / lo) ** (k / (n - 1)) for k in range(n)]
    grid[-1] = hi
    grid_step = math.log(hi / lo) / (n - 1)
    snr_sigma = rc.sigma_db(200.0)  # a noiseless point's SNR as the engine stores it (200 dB)

    def column(f):
        h = complex(device(f))
        return (math.log(f), float(np.float32(20.0 * math.log10(abs(h)))),
                float(np.float32(math.degrees(math.atan2(h.imag, h.real)))), snr_sigma)

    cols = [column(f) for f in grid]
    passes = []
    while True:
        new = rc.positions(sorted(cols), grid_step)
        if not new:
            break
        freqs = [math.exp(u) for u in new]
        passes.append([(f, column(f)[1]) for f in freqs])
        cols += [column(f) for f in freqs]
    return grid, [column(f)[1] for f in grid], passes, device


def main():
    print("1. The decided rule as built (finest 1/100, and 1/200) against the design's model, T = 2 dB, 64 positions")
    print(f"{'response':<24} {'rule':<9} {'mean added':>10} {'max passes':>10} {'median err dB':>13} "
          f"{'worst err dB':>12} {'mean time s':>11}")
    for name, make, kind, true in rn.families():
        for label, fn in (("R = 100", lambda r: refine_built(r, R=100.0)), ("R = 200", lambda r: refine_built(r, R=200.0)),
                          ("model", lambda r: rn.refine(r, criterion="bracket"))):
            ma, mp, med, worst, mt = statistics(make, kind, true, fn)
            print(f"{name:<24} {label:<9} {ma:10.1f} {mp:10d} {med:13.3f} {worst:12.3f} {mt:11.2f}")
    print()
    print("2. The FRA's check in the simulated loop: biquad low-pass 1.1 kHz, Q 5, x 0.5, 300 Hz to 3 kHz, 6 points, "
          "the decided settings (finest 1/200)")
    grid, levels, passes, device = biquad_case()
    print("grid:", ", ".join(f"{f:.1f} Hz {g:.3f} dB" for f, g in zip(grid, levels)))
    total = 0
    for k, p in enumerate(passes, 1):
        total += len(p)
        print(f"pass {k}: {len(p)} points: " + ", ".join(f"{f:.1f}" for f, _ in p))
    print(f"{len(passes)} passes, {total} points added")
    peak_f = max((float(f) for f in np.geomspace(300, 3000, 200001)), key=lambda f: abs(device(f)))
    peak = 20.0 * math.log10(abs(device(peak_f)))
    measured = max([g for g in levels] + [g for p in passes for _, g in p])
    print(f"device peak {peak:.4f} dB at {peak_f:.2f} Hz; highest point measured {measured:.4f} dB; "
          f"error {peak - measured:.4f} dB")


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
