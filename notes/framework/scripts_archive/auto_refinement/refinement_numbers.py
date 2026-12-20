"""Numbers for the plan's section on automatic refinement of a stepped sine (framework_plan.md, Section 108): the HP
3563A's auto resolution (its operating manual, 03563-90000, p. 5-29, Figure 5-12) run on known responses. The grid is the
FRA page's default, 100 Hz to 10 kHz in 20 log-spaced points (neighbours 100^(1/19) = 1.274 apart). Each feature (a
resonance, a notch, a corner) is placed at 64 frequencies spread evenly on a log axis across one interval of the grid,
from 885.9 Hz to 1128.8 Hz, because whether a narrow feature is caught depends on where it falls between the grid's
points; the tables give the mean of the points added and the median and the largest error of the feature's extreme over
the 64 positions. Prints:

1. The 3563A's magnitude test (split an interval whose ends differ by more than T = 2 dB, never below a hundredth of the
   grid's log spacing, passes repeated until nothing qualifies), the points inserted in proportion to the change
   (ceil(change / T) - 1, evenly on a log axis) or by bisection (one per interval and pass), on: a second-order low-pass
   resonance of Q = 10 and of Q = 50, a notch of 40 dB depth with a pole Q of 5, a fourth-order Butterworth low-pass
   (80 dB per decade), and a flat response. Per response and insertion: mean points added, largest number of passes,
   median and largest error of the extreme (true peak less the highest point measured; lowest point less the true notch
   depth), mean time of settle and dwell (70 ms plus the longer of 240 ms and 16 periods, plan Eq. 335; ramps and gaps
   left out).
2. The threshold's cases, 1, 2, 3 and 6 dB, on the resonance of Q = 50, in proportion to the change.
3. Four tests, in proportion to the change, T = 2 dB: the magnitude test alone (the 3563A's); magnitude or phase (the
   phase, wrapped to the nearest turn, changed by more than 30 degrees); trend (the far end differs by more than T from
   the value the previous interval's slope in dB per log f predicts; the first interval by the magnitude test); and
   magnitude or bracket (the interval's outer neighbours slope towards it from both sides by more than T / 4 each, so
   that an extreme lies inside it, split once). Also the flat response delayed by 1 ms, whose phase turns by 360 degrees
   per kHz.
4. The noise margin: a point's SNR as the FRA estimates it (plan Section 45.2, Eq. 157) is |H|^2 / v with v the variance
   of the mean H, so the magnitude's in-phase scatter has the variance v / 2 and its standard deviation in dB is
   (20 / ln 10) / sqrt(2 SNR) = 6.142 / sqrt(SNR); the difference of two such points scatters by sqrt(2) times that;
   the chance that noise alone makes two equal points differ by more than 2 dB is 2 (1 - Phi(2 / sigma_diff)); the
   phase scatters by 1 / sqrt(2 SNR) rad. Printed for SNRs of 10 to 60 dB, with the SNR at which three standard
   deviations of the difference fit below 2 dB.

Run:  python refinement_numbers.py      (about ten seconds)
"""
import math

import numpy as np

LO, HI, N = 100.0, 10000.0, 20
POSITIONS = 64


def hr(title):
    print()
    print("=" * 100)
    print(title)
    print("=" * 100)


def lowpass2(f, f0, q):
    s = 1j * np.asarray(f, dtype=float) / f0
    return 1.0 / (1.0 + s / q + s * s)


def notch(f, f0, q, depth_db):
    s = 1j * np.asarray(f, dtype=float) / f0
    zeta_p = 1.0 / (2.0 * q)
    zeta_z = zeta_p * 10.0 ** (depth_db / 20.0)
    return (1.0 + 2.0 * zeta_z * s + s * s) / (1.0 + 2.0 * zeta_p * s + s * s)


def butter4(f, f0):
    s = 1j * np.asarray(f, dtype=float) / f0
    h = 1.0
    for q in (0.54119610, 1.30656296):  # the two sections of a 4th-order Butterworth low-pass
        h = h / (1.0 + s / q + s * s)
    return h


def flat(f):
    return np.ones_like(np.asarray(f, dtype=float), dtype=complex)


def delayed(f, tau):
    return np.exp(-2j * np.pi * np.asarray(f, dtype=float) * tau)


def db(h):
    return 20.0 * np.log10(np.abs(h))


def point_time(f, settle=0.070, min_dwell=0.240):
    return settle + max(min_dwell, 16.0 / f)


def grid(lo=LO, hi=HI, n=N):
    f = list(lo * (hi / lo) ** (np.arange(n) / (n - 1)))
    f[-1] = hi
    return f


def refine(response, threshold_db=2.0, r_finest=100.0, proportional=True, criterion="magnitude", phase_deg=30.0,
           lo=LO, hi=HI, n=N):
    """The passes of the rule. criterion: "magnitude" (the 3563A's), "phase" (magnitude or phase), "trend" (against
    the previous interval's slope), "bracket" (magnitude, or an extreme between the outer neighbours). Returns
    (sorted frequencies, levels by frequency, passes, points added)."""
    f = grid(lo, hi, n)
    g = {x: float(db(response(x))) for x in f}
    ph = {x: float(np.degrees(np.angle(response(x)))) for x in f}
    min_log = math.log(f[1] / f[0]) / r_finest
    passes = added = 0
    while True:
        xs = sorted(g)
        new = []
        for i in range(len(xs) - 1):
            a, b = xs[i], xs[i + 1]
            change = abs(g[b] - g[a])
            span = math.log(b / a)
            if span <= min_log * 1.000001:
                continue
            split = change > threshold_db
            weight = change
            if criterion == "phase":
                dphi = abs((ph[b] - ph[a] + 180.0) % 360.0 - 180.0)
                if dphi > phase_deg:
                    split = True
                    weight = max(change, threshold_db * dphi / phase_deg)
            elif criterion == "trend":
                if i > 0:
                    p = xs[i - 1]
                    miss = abs(g[b] - (g[a] + (g[a] - g[p]) / math.log(a / p) * span))
                    split = miss > threshold_db
                    weight = miss
            elif criterion == "bracket" and not split and 0 < i < len(xs) - 2:
                p, q = xs[i - 1], xs[i + 2]
                into, out = g[a] - g[p], g[q] - g[b]
                if into * out < 0 and min(abs(into), abs(out)) > threshold_db / 4:
                    split = True
                    weight = threshold_db  # one point: bisection of the bracketing interval
            if not split:
                continue
            m = max(1, math.ceil(weight / threshold_db) - 1) if proportional else 1
            m = min(m, max(1, int(span / min_log) - 1))  # no sub-interval finer than the finest spacing
            new.extend(a * math.exp(span * j / (m + 1)) for j in range(1, m + 1))
        if not new:
            break
        passes += 1
        for x in new:
            g[x] = float(db(response(x)))
            ph[x] = float(np.degrees(np.angle(response(x))))
        added += len(new)
    return sorted(g), g, passes, added


def positions():
    f = grid()
    a, b = f[9], f[10]  # 885.9 Hz and 1128.8 Hz, the interval holding 1 kHz
    return list(a * (b / a) ** ((np.arange(POSITIONS) + 0.5) / POSITIONS))


def families():
    """(name, response for a centre f0, kind of extreme, its true value in dB or None)."""
    def peak(q):
        return 20.0 * math.log10(q / math.sqrt(1.0 - 1.0 / (4.0 * q * q)))
    return [
        ("Resonance, Q = 10", lambda f0: (lambda f: lowpass2(f, f0, 10.0)), "max", peak(10.0)),
        ("Resonance, Q = 50", lambda f0: (lambda f: lowpass2(f, f0, 50.0)), "max", peak(50.0)),
        ("Notch, 40 dB, Q = 5", lambda f0: (lambda f: notch(f, f0, 5.0, -40.0)), "min", -40.0),
        ("Butterworth, 4th order", lambda f0: (lambda f: butter4(f, f0)), "none", None),
        ("Flat", lambda f0: (lambda f: flat(f)), "none", None),
    ]


def statistics(make, kind, true, **kw):
    added, passes, errs, times = [], [], [], []
    for f0 in positions():
        xs, g, p, a = refine(make(f0), **kw)
        added.append(a)
        passes.append(p)
        times.append(sum(point_time(x) for x in xs))
        vals = [g[x] for x in xs]
        if kind == "max":
            errs.append(true - max(vals))
        elif kind == "min":
            errs.append(min(vals) - true)
    med = float(np.median(errs)) if errs else float("nan")
    worst = float(max(errs)) if errs else float("nan")
    return float(np.mean(added)), int(max(passes)), med, worst, float(np.mean(times))


def main():
    t_grid = sum(point_time(x) for x in grid())
    hr("1. The 3563A's magnitude test, T = 2 dB, finest 1/100, the feature at 64 positions across 885.9 to 1128.8 Hz")
    print(f"grid: 100 Hz to 10 kHz, 20 points, ratio {(HI / LO) ** (1 / (N - 1)):.4f}; grid alone {t_grid:.2f} s")
    print(f"{'response':<24} {'insertion':<14} {'mean added':>10} {'max passes':>10} {'median err dB':>13} "
          f"{'worst err dB':>12} {'mean time s':>11}")
    for name, make, kind, true in families():
        for prop in (True, False):
            ma, mp, med, worst, mt = statistics(make, kind, true, proportional=prop)
            print(f"{name:<24} {'proportional' if prop else 'bisection':<14} {ma:10.1f} {mp:10d} {med:13.3f} "
                  f"{worst:12.3f} {mt:11.2f}")

    hr("2. The threshold's cases on the resonance of Q = 50, magnitude test, in proportion to the change")
    name, make, kind, true = families()[1]
    print(f"{'T dB':>5} {'mean added':>10} {'max passes':>10} {'median err dB':>13} {'worst err dB':>12} "
          f"{'mean time s':>11}")
    for T in (1.0, 2.0, 3.0, 6.0):
        ma, mp, med, worst, mt = statistics(make, kind, true, threshold_db=T)
        print(f"{T:5.1f} {ma:10.1f} {mp:10d} {med:13.3f} {worst:12.3f} {mt:11.2f}")

    hr("3. Four tests, in proportion to the change, T = 2 dB, phase 30 degrees, bracket margin T/4")
    print(f"{'response':<24} {'test':<10} {'mean added':>10} {'max passes':>10} {'median err dB':>13} "
          f"{'worst err dB':>12} {'mean time s':>11}")
    fams = families() + [("Flat, 1 ms delay", lambda f0: (lambda f: delayed(f, 1e-3)), "none", None)]
    for name, make, kind, true in fams:
        for crit in ("magnitude", "phase", "trend", "bracket"):
            ma, mp, med, worst, mt = statistics(make, kind, true, criterion=crit)
            print(f"{name:<24} {crit:<10} {ma:10.1f} {mp:10d} {med:13.3f} {worst:12.3f} {mt:11.2f}")

    hr("4. The noise margin: the scatter of a point's magnitude and phase from its SNR (plan Eq. 157)")
    print("sigma_dB = 6.142 / sqrt(SNR), sigma_diff = sqrt(2) sigma_dB, sigma_phase = 1 / sqrt(2 SNR) rad;")
    print("P(noise alone > 2 dB) = 2 (1 - Phi(2 / sigma_diff)) for two equal points")
    print(f"{'SNR dB':>7} {'sigma dB':>9} {'sigma diff dB':>14} {'3 sigma diff':>13} {'P > 2 dB':>10} "
          f"{'sigma deg':>10}")
    for snr_db in (10, 20, 22.3, 30, 40, 60):
        snr = 10 ** (snr_db / 10)
        s = 20.0 / math.log(10.0) / math.sqrt(2.0 * snr)
        sd = math.sqrt(2.0) * s
        p = 2.0 * (1.0 - 0.5 * (1.0 + math.erf(2.0 / sd / math.sqrt(2.0))))
        print(f"{snr_db:7.1f} {s:9.4f} {sd:14.4f} {3 * sd:13.4f} {p:10.2e} "
              f"{math.degrees(1 / math.sqrt(2 * snr)):10.3f}")
    snr_needed = (3.0 * math.sqrt(2.0) * 20.0 / math.log(10.0) / math.sqrt(2.0) / 2.0) ** 2
    print(f"3 sigma of the difference below 2 dB needs SNR > {snr_needed:.1f} = {10 * math.log10(snr_needed):.2f} dB")


if __name__ == "__main__":
    main()
