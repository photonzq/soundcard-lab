"""The numbers of framework_plan.md, Section 103, recomputed: the page's default sweep (2 s from 100 Hz to 10 kHz;
Section 46) and its rate constant L (Eq. 164), the time it plays 1 kHz and the times it plays 2 to 5 kHz (Eq. 414),
the leads L ln k (Eq. 416) and the smallest gap, the linear sweep's leads (Eq. 417), the small-distortion 2nd harmonic
of the prototype's polynomial against its exact level (Eqs. 412 and 413), and the identity of Eq. (418) on the sampled
sweep. Prints each value with its reference, the error and the tolerance; no asserts.

Run:  python causality_numbers.py
"""
import numpy as np

F1, F2, T_PLAYED = 100.0, 10_000.0, 2.0     # the page's default sweep (framework_plan.md, Section 46)
FS = 48_000                                  # the rate of the identity's check (any rate would do)
A = 0.5                                      # the prototype's amplitude (Section 46, "The method checked")
POLY = {1: 1.0, 2: 0.02, 3: 0.04, 4: 0.01, 5: 0.02}   # the prototype's polynomial (Section 46)


def row(name, value, reference, tolerance):
    err = value - reference
    print(f"{'ok  ' if abs(err) <= tolerance else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, "
          f"error {err:.3g}, tolerance {tolerance:g}")


def main():
    n = max(1.0, round(F1 * T_PLAYED / np.log(F2 / F1)))
    L = n / F1
    row("cycles n = round(f1 T / ln(f2/f1))", n, 43, 0)
    row("L (s)", L, 0.43, 1e-12)
    t1k = L * np.log(1000 / F1)
    row("the sweep plays 1 kHz at L ln 10 (s)", t1k, 0.990, 0.0005)
    for k, ref_t, ref_lead in [(2, 1.288, 298), (3, 1.463, 472), (4, 1.586, 596), (5, 1.682, 692)]:
        row(f"the sweep plays {k} kHz at (s)", L * np.log(k * 1000 / F1), ref_t, 0.0005)
        row(f"lead L ln {k} (ms)", 1000 * L * np.log(k), ref_lead, 0.5)
    row("gap L ln(5/4) between the 5th and the 4th (ms)", 1000 * L * np.log(5 / 4), 96, 0.5)
    # a short sweep over a wide band (Section 103.3): 0.5 s from 20 Hz to 20 kHz
    n_short = max(1.0, round(20 * 0.5 / np.log(1000)))
    row("short sweep: cycles n", n_short, 1, 0)
    row("short sweep: H2's lead L ln 2 (ms)", 1000 * n_short / 20 * np.log(2), 35, 0.5)
    row("short sweep: H2's response to the default gate's start, -5 ms (ms)", 1000 * n_short / 20 * np.log(2) - 5,
        30, 0.5)
    beta = (F2 - F1) / T_PLAYED
    row("linear sweep's rate beta (Hz/s)", beta, 4950, 0)
    row("linear sweep, 2nd harmonic's lead at 100 Hz (ms)", 1000 * 100 / beta, 20, 0.5)
    row("linear sweep, 2nd harmonic's lead at 5 kHz (s)", 5000 / beta, 1.01, 0.005)
    # the exact harmonics of P(A cos theta) from a transform of one period, against Eq. (413)'s small-signal 2nd
    theta = 2 * np.pi * np.arange(4096) / 4096
    y = sum(a * (A * np.cos(theta)) ** m for m, a in POLY.items())
    c = 2 * np.abs(np.fft.rfft(y)) / len(theta)
    row("exact HD2 of the prototype (dBc)", 20 * np.log10(c[2] / c[1]), -45.07, 0.005)
    row("Eq. (413) HD2 = a2 A / 2", POLY[2] * A / 2, 0.0050, 1e-12)
    row("Eq. (413) HD2 (dB)", 20 * np.log10(POLY[2] * A / 2), -46.0, 0.05)
    row("exact c2 = a2 A^2/2 + a4 A^4/2", c[2], POLY[2] * A ** 2 / 2 + POLY[4] * A ** 4 / 2, 1e-12)
    # Eq. (418): cos k phi(t) = cos phi(t + L ln k) on the sampled sweep, phi from Eq. (164)
    t = np.arange(int(0.5 * FS)) / FS
    phi = lambda tt: 2 * np.pi * F1 * L * (np.exp(tt / L) - 1)   # noqa: E731
    for k in range(2, 6):
        worst = np.max(np.abs(np.cos(k * phi(t)) - np.cos(phi(t + L * np.log(k)))))
        row(f"Eq. (418) for k = {k}: largest difference over 0.5 s", worst, 0.0, 1e-6)


if __name__ == "__main__":
    main()
