"""Estimates for a sound-card MCA: peak-height error from the sampling phase, and the pile-up fraction.

Part A. A pulse of height h sampled with period T has its peak at a random phase phi (uniform in [-1/2, 1/2) of a
sample) relative to the nearest sample. For a Gaussian peak p(t) = h exp(-t^2 / (2 sigma_t^2)) with width
sigma = sigma_t / T in samples, the largest sample is h exp(-phi^2 / (2 sigma^2)), so its relative error is
    eps(phi) = 1 - exp(-phi^2 / (2 sigma^2))  ~  phi^2 / (2 sigma^2).
Closed forms (small-error limit):  max = 1/(8 sigma^2),  mean = 1/(24 sigma^2),  std = 1/(sqrt(180) * 2 sigma^2).
The checks compare these with a direct average over phi, and show what three-point interpolation leaves:
a parabola through the three largest samples, and a parabola through their logarithms (exact for a Gaussian).
The same is done for a CR-RC^4 (semi-Gaussian) pulse, which is not symmetric, so that the log-parabola is not exact.

Part B. Pile-up: with Poisson arrivals at rate n and a pulse that must be free of other pulses for a time tau_w on
each side, the clean fraction is exp(-2 n tau_w).

Each check prints the value, the reference, the error and the tolerance, one check at a time (no assert suite).
Run:  python mca_pulse_estimates.py
"""

import math

import numpy as np

PHI = (np.arange(200001) / 200000.0) - 0.5  # sampling phase grid, uniform weights


def check(name, value, reference, tol):
    err = abs(value - reference)
    status = "ok" if err <= tol else "FAIL"
    print(f"{status:4s} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, tolerance {tol:.3g}")


def gaussian(t, sigma):
    return np.exp(-t ** 2 / (2 * sigma ** 2))


def crrc4(t, tau):
    """CR-RC^4 pulse x^4 exp(-x), x = t/tau for t >= 0, normalised to peak 1 at t = 4 tau."""
    x = np.clip(t / tau, 0.0, None)
    return np.where(t > 0, (x / 4.0) ** 4 * np.exp(4.0 - x), 0.0)


def three_point_estimates(shape, t_peak, phi):
    """Largest sample, linear parabola and log parabola for samples at t_peak + phi + k, k = -1, 0, 1."""
    t0 = t_peak + phi  # sample 0 lies phi samples after the peak
    ym, y0, yp = shape(t0 - 1.0), shape(t0), shape(t0 + 1.0)
    # parabola through (−1, ym), (0, y0), (1, yp)
    a = 0.5 * (ym + yp) - y0
    b = 0.5 * (yp - ym)
    x_v = -b / (2 * a)
    lin = y0 - b * b / (4 * a)
    # parabola through the logarithms
    lm, l0, lp = np.log(ym), np.log(y0), np.log(yp)
    a2 = 0.5 * (lm + lp) - l0
    b2 = 0.5 * (lp - lm)
    logp = np.exp(l0 - b2 * b2 / (4 * a2))
    largest = np.maximum(np.maximum(ym, y0), yp)
    return largest, lin, logp, x_v


def part_a():
    print("Part A: peak-height error of a sampled pulse (heights relative to the true peak 1)")
    for sigma in (1.0, 1.5, 2.0, 3.0, 4.0):
        g = lambda t: gaussian(t, sigma)  # noqa: E731
        largest, lin, logp, _ = three_point_estimates(g, 0.0, PHI)
        eps = 1.0 - largest
        check(f"Gaussian sigma={sigma}: max error of largest sample vs 1-exp(-1/(8 sigma^2))",
              eps.max(), 1 - math.exp(-1 / (8 * sigma ** 2)), 1e-6)
        check(f"Gaussian sigma={sigma}: mean error vs 1/(24 sigma^2)", eps.mean(), 1 / (24 * sigma ** 2),
              0.06 / (24 * sigma ** 2))
        check(f"Gaussian sigma={sigma}: std of error vs 1/(sqrt(180) 2 sigma^2)", eps.std(),
              1 / (math.sqrt(180) * 2 * sigma ** 2), 0.08 / (math.sqrt(180) * 2 * sigma ** 2))
        print(f"      parabola through 3 samples: worst error {np.abs(1 - lin).max():.3g}; "
              f"through their logarithms: worst error {np.abs(1 - logp).max():.3g}")
    print("CR-RC^4 pulse (peak at 4 tau; full width at half maximum 4.76 tau, printed below), tau in samples")
    for tau in (1.0, 2.0, 3.0):
        f = lambda t: crrc4(t, tau)  # noqa: E731
        # true peak of the sampled set: search the largest sample around the peak for each phase
        largest, lin, logp, _ = three_point_estimates(f, 4.0 * tau, PHI)
        tt = np.linspace(0, 20 * tau, 200001)
        fwhm = np.ptp(tt[crrc4(tt, tau) >= 0.5])
        print(f"      tau={tau}: FWHM {fwhm:.2f} samples; largest sample worst error {np.abs(1 - largest).max():.3g}, "
              f"mean {np.mean(1 - largest):.3g}, std {np.std(1 - largest):.3g}; parabola worst "
              f"{np.abs(1 - lin).max():.3g}; log parabola worst {np.abs(1 - logp).max():.3g}")


def part_b():
    print("Part B: fraction of pulses free of pile-up, exp(-2 n tau_w)")
    for tau_us in (20.0, 50.0, 100.0):
        row = []
        for n in (100.0, 1000.0, 3000.0, 10000.0):
            row.append(f"n={n:>6.0f}/s: {math.exp(-2 * n * tau_us * 1e-6):.3f}")
        print(f"      tau_w={tau_us:5.0f} us  " + "   ".join(row))
    check("clean fraction at 1000/s and 50 us vs exp(-0.1)", math.exp(-2 * 1000 * 50e-6), 0.904837, 1e-6)


if __name__ == "__main__":
    part_a()
    part_b()
