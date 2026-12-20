"""Reference numbers for the engine's checks of the automatic refinement's rule (engine/src/refine.h, checked in
engine/diagnostics/dsp_checks.cpp, check_refine; framework_plan.md, Sections 108 and 108.10).

The rule here is the one decided in plan Section 108.9 and built in refine.h, written again in Python so that the
engine's check compares the C++ code with an independent implementation: the 3563A's test (Eq. 440) with the test for
an extreme between two points (Eq. 443), both past a noise margin of k standard deviations of the two points' scatter
(Eq. 444), the phase test (Eq. 441) and the trend test (Eq. 442) as options, an interval split in proportion to its
change (ceil(change / T) - 1 points, evenly on ln f) or bisected for an extreme, no part of a split interval finer than
1/R of the grid's spacing, and at most a cap of points added, the largest changes first. The responses and the grid are
those of refinement_numbers.py (the FRA page's default grid, 100 Hz to 10 kHz in 20 log-spaced points). Without the
noise margin, the phase test and the cap, the rule is refinement_numbers.py's criterion "bracket" but for the finest
spacing: the model bisected any interval wider than one finest spacing, leaving parts down to half of it, where the
build splits an interval only when its parts stay at or above the finest spacing, as the plan states. The model's own
numbers are printed after the build's for comparison. The finest spacing's default is 1/200 of the grid's (R = 200),
which the user chose after plan Section 108.10's comparison; the first run of this script, for the build, had R = 100.

Prints, for each case: the passes, the points added, the highest and the lowest level measured (dB), and the smallest
spacing on ln f between two points over the finest spacing allowed.

Run:  python refine_check_references.py      (a second)
"""
import math

import numpy as np

import refinement_numbers as rn


def sigma_db(snr_db):
    """A point's scatter in dB from its SNR in dB (plan Eq. 444): (20 / ln 10) / sqrt(2 SNR)."""
    if snr_db is None or not math.isfinite(snr_db):
        return 0.0
    return 20.0 / math.log(10.0) / math.sqrt(2.0 * 10.0 ** (snr_db / 10.0))


def phase_sigma_deg(s_db):
    return s_db * (180.0 / math.pi) / (20.0 / math.log(10.0))


def positions(pts, grid_step, T=2.0, R=200.0, k=3.0, phase=False, P=30.0, trend=False, room=-1):
    """pts: list of (u, level_db, phase_deg, sigma_db) sorted by u. Returns the positions on u to measure next."""
    n = len(pts)
    if n < 2 or room == 0:
        return []
    min_u = grid_step / R
    splits = []

    def margin(a, b):
        return k * math.sqrt(a[3] ** 2 + b[3] ** 2)

    for i in range(n - 1):
        a, b = pts[i], pts[i + 1]
        span = b[0] - a[0]
        fit = math.floor(span / min_u + 1e-9)  # whole finest spacings in the interval
        if fit < 2:
            continue  # any split would leave a part finer than the finest spacing
        levels = math.isfinite(a[1]) and math.isfinite(b[1])
        phases = phase and P > 0 and math.isfinite(a[2]) and math.isfinite(b[2])
        if not levels and not phases:
            continue
        split, weight, bisect = False, 0.0, False
        if levels:
            noise = margin(a, b)
            if trend and i > 0 and math.isfinite(pts[i - 1][1]) and a[0] > pts[i - 1][0]:
                p = pts[i - 1]
                slope = (a[1] - p[1]) / (a[0] - p[0])
                miss = abs(b[1] - (a[1] + slope * span))
                if miss > max(T, noise):
                    split, weight = True, miss
            else:
                change = abs(b[1] - a[1])
                if change > max(T, noise):
                    split, weight = True, change
        if phases:
            turn = abs((b[2] - a[2] + 180.0) % 360.0 - 180.0)
            pnoise = k * math.sqrt(phase_sigma_deg(a[3]) ** 2 + phase_sigma_deg(b[3]) ** 2)
            if turn > max(P, pnoise):
                split, weight = True, max(weight, T * turn / P)
        if not split and levels and 0 < i < n - 2:
            p, q = pts[i - 1], pts[i + 2]
            if math.isfinite(p[1]) and math.isfinite(q[1]):
                into, out = a[1] - p[1], q[1] - b[1]
                if into * out < 0 and abs(into) > max(T / 4, margin(p, a)) and abs(out) > max(T / 4, margin(b, q)):
                    split, weight, bisect = True, T, True
        if not split:
            continue
        m = 1 if bisect else max(1, math.ceil(weight / T) - 1)
        m = min(m, fit - 1)
        splits.append([i, weight, m])
    if room > 0 and sum(s[2] for s in splits) > room:
        splits.sort(key=lambda s: -s[1])  # stable: equal weights keep their order on u
        left, kept = room, []
        for s in splits:
            if left <= 0:
                break
            s[2] = min(s[2], left)
            left -= s[2]
            kept.append(s)
        splits = kept
    out = []
    for i, _, m in splits:
        ua, span = pts[i][0], pts[i + 1][0] - pts[i][0]
        out.extend(ua + span * j / (m + 1) for j in range(1, m + 1))
    return sorted(out)


def run(response, snr_db=None, cap=0, **kw):
    """Passes until no interval qualifies or the cap is reached; returns (passes, added, max dB, min dB, smallest
    spacing over the finest)."""
    f = rn.grid()
    grid_step = math.log(f[1] / f[0])
    s = sigma_db(snr_db)

    def point(u):
        h = complex(response(math.exp(u)))
        return (u, 20.0 * math.log10(abs(h)), math.degrees(math.atan2(h.imag, h.real)), s)

    pts = [point(math.log(x)) for x in f]
    passes = added = 0
    while True:
        room = cap - added if cap > 0 else -1
        new = positions(pts, grid_step, room=room, **kw)
        if not new:
            break
        passes += 1
        added += len(new)
        pts = sorted(pts + [point(u) for u in new])
    us = [p[0] for p in pts]
    smallest = min(b - a for a, b in zip(us, us[1:])) / (grid_step / kw.get("R", 200.0))
    levels = [p[1] for p in pts]
    return passes, added, max(levels), min(levels), smallest


def main():
    cases = [
        ("resonance Q 50 at 1.1 kHz", lambda f: rn.lowpass2(f, 1100.0, 50.0), {}),
        ("notch 40 dB Q 5 at 1 kHz", lambda f: rn.notch(f, 1000.0, 5.0, -40.0), {}),
        ("Butterworth 4th order at 1 kHz", lambda f: rn.butter4(f, 1000.0), {}),
        ("flat", lambda f: rn.flat(f), {}),
        ("flat, 1 ms delay, phase test 30 deg", lambda f: rn.delayed(f, 1e-3), {"phase": True}),
        ("Butterworth at 1 kHz, trend test", lambda f: rn.butter4(f, 1000.0), {"trend": True}),
        ("resonance at 1.1 kHz, every SNR 20 dB", lambda f: rn.lowpass2(f, 1100.0, 50.0), {"snr_db": 20.0}),
        ("resonance at 1.1 kHz, every SNR 40 dB", lambda f: rn.lowpass2(f, 1100.0, 50.0), {"snr_db": 40.0}),
        ("resonance at 1.1 kHz, cap 20", lambda f: rn.lowpass2(f, 1100.0, 50.0), {"cap": 20}),
        ("resonance at 1.1 kHz, finest 1/10", lambda f: rn.lowpass2(f, 1100.0, 50.0), {"R": 10.0}),
    ]
    print(f"{'case':<40} {'passes':>6} {'added':>6} {'max dB':>14} {'min dB':>14} {'spacing/finest':>14}")
    for name, resp, kw in cases:
        p, a, hi, lo, sm = run(resp, **kw)
        print(f"{name:<40} {p:6d} {a:6d} {hi:14.9f} {lo:14.9f} {sm:14.9f}")
    # the same cases through refinement_numbers.py's own loop, criterion "bracket" (no noise, no phase, no cap)
    print()
    print("refinement_numbers.py, criterion bracket:")
    for name, resp in (("resonance Q 50 at 1.1 kHz", lambda f: rn.lowpass2(f, 1100.0, 50.0)),
                       ("notch 40 dB Q 5 at 1 kHz", lambda f: rn.notch(f, 1000.0, 5.0, -40.0)),
                       ("Butterworth 4th order at 1 kHz", lambda f: rn.butter4(f, 1000.0)),
                       ("flat", lambda f: rn.flat(f))):
        xs, g, p, a = rn.refine(resp, criterion="bracket")
        print(f"{name:<40} {p:6d} {a:6d} {max(g.values()):14.9f} {min(g.values()):14.9f}")
    # the scatter (Eq. 444)
    print()
    print(f"sigma at 20 dB SNR {sigma_db(20.0):.12f} dB; its phase {phase_sigma_deg(sigma_db(20.0)):.12f} deg; "
          f"SNR where 3 sqrt(2) sigma = 2 dB: {20.0 * math.log10(3.0 * math.sqrt(2.0) * 20.0 / math.log(10.0) / math.sqrt(2.0) / 2.0):.12f} dB")


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
