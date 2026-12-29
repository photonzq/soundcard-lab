"""Numbers of Chapter 23's comparison of the two-input estimates H1 and H2 with the ratio of the two inputs' mean
demodulated amplitudes, H_r = sum(Y_m) / sum(X_m), for the program's own sine, which is the same in every segment.

Model (the chapter's, with Herlufsen's letters): X_m = U + M_m on the reference, Y_m = H U + N_m on the response,
m = 1 .. M segments, the noises circular complex Gaussian, independent between segments and of each other, with the
per-segment signal-to-noise ratios S_x = |U|^2 / E|M_m|^2 and S_y = |H U|^2 / E|N_m|^2.

1. The gain errors in dB that the chapter's table gives: H1 low by 20 log10(1 + 1/S_x), H2 high by
   20 log10(1 + 1/S_y) (the limits of many segments, Herlufsen's Eqs. (4.26) and (4.27)), and H_r low by
   -20 log10(1 - exp(-M S_x)), for M = 4.
2. The step of the derivation: the mean over the circle |z| = r of 1 / (mu + z) is 1 / mu for r < |mu| and 0 for
   r > |mu| (residue theorem), checked with the trapezoidal rule, which converges geometrically for a smooth periodic
   function.
3. A small Monte Carlo with a fixed seed: the mean of H_r against H (1 - exp(-M S_x)); the mean of H1 against
   H / (1 + 1/S_x) with few and with many segments; and, at high SNR, that the three estimates scatter alike, with
   the relative standard deviation sqrt((1/S_x + 1/S_y) / M), while their differences are of second order.

Prints each value with its reference, error and tolerance (plain checks). Run: python ch23_ratio_numbers.py
"""
import math

import numpy as np

results = []


def check(name, value, reference, tolerance):
    error = value - reference
    ok = abs(error) <= tolerance
    results.append(ok)
    print(f"{'ok  ' if ok else 'FAIL'} {name}: {value:.6g} (reference {reference:.6g}, error {error:.3g}, "
          f"tolerance {tolerance:.3g})")


M = 4  # the segments of a point (the chapter's M_gamma)

# 1. The table; H_r's bias with log1p, which keeps the tiny values: 20 log10(1 - e) = (20 / ln 10) log1p(-e)
print("S (dB) | H1 (dB) | H2 (dB) | H_r (dB), M = 4")
for s_db in (0, 3, 6, 10, 20, 40):
    s = 10 ** (s_db / 10)
    g1 = -20 * math.log10(1 + 1 / s)
    g2 = 20 * math.log10(1 + 1 / s)
    gr = 20 / math.log(10) * math.log1p(-math.exp(-M * s))
    print(f"{s_db:6d} | {g1:+.5f} | {g2:+.5f} | {gr:+.3g}")
check("H_r at S_x = 6 dB, M = 4 (dB)", 20 / math.log(10) * math.log1p(-math.exp(-4 * 10 ** 0.6)), -1.05e-6, 5e-9)
check("H_r at S_x = 10 dB, M = 4 (dB)", 20 / math.log(10) * math.log1p(-math.exp(-40)), -3.69e-17, 5e-19)
check("H1 at S_x = 40 dB (dB)", -20 * math.log10(1.0001), -8.686e-4, 5e-7)
check("H1 at S_x = 60 dB (dB), a clean loop", -20 * math.log10(1 + 1e-6), -8.686e-6, 5e-9)
# the first-order scatter of the gain in dB: (20 / ln 10) sqrt((1/S_x + 1/S_y) / (2 M))
check("first-order scatter of the gain, S_x = S_y = 20 dB, M = 4 (dB)",
      20 / math.log(10) * math.sqrt((1 / 100 + 1 / 100) / (2 * M)), 0.4343, 5e-5)
check("H1 at S_x = 0 dB (dB)", -20 * math.log10(2), -6.0206, 5e-5)
check("H_r at S_x = 0 dB, M = 4 (dB)", 20 * math.log10(1 - math.exp(-4)), -0.1606, 5e-5)
check("H1 at S_x = 10 dB (dB)", -20 * math.log10(1.1), -0.8279, 5e-5)
check("H1 at S_x = 20 dB (dB)", -20 * math.log10(1.01), -0.0864, 5e-5)
check("H_r at S_x = 3 dB, M = 4 (dB)", 20 * math.log10(1 - math.exp(-4 * 10 ** 0.3)), -0.0030, 5e-5)

# 2. The mean over the circle
mu = 0.8 + 0.6j
theta = np.linspace(0, 2 * np.pi, 4096, endpoint=False)
for r, want in ((0.5, 1 / mu), (2.0, 0.0)):
    mean = np.mean(1 / (mu + r * np.exp(1j * theta)))
    check(f"mean of 1/(mu + z) on |z| = {r} |mu|, real part", mean.real, complex(want).real, 1e-12)
    check(f"mean of 1/(mu + z) on |z| = {r} |mu|, imaginary part", mean.imag, complex(want).imag, 1e-12)

# 3. Monte Carlo
rng = np.random.default_rng(20261229)
H = 0.3 * np.exp(0.7j)
U = 1.0


def draws(trials, segments, s_x, s_y):
    def cn(var, shape):
        return np.sqrt(var / 2) * (rng.standard_normal(shape) + 1j * rng.standard_normal(shape))
    x = U + cn(abs(U) ** 2 / s_x, (trials, segments))
    y = H * U + cn(abs(H * U) ** 2 / s_y, (trials, segments))
    h1 = np.sum(np.conj(x) * y, axis=1) / np.sum(np.abs(x) ** 2, axis=1)
    h2 = np.sum(np.abs(y) ** 2, axis=1) / np.sum(x * np.conj(y), axis=1)
    hr = np.sum(y, axis=1) / np.sum(x, axis=1)
    return h1, h2, hr


for s_db in (0, 3):
    s = 10 ** (s_db / 10)
    _, _, hr = draws(400000, M, s, 1e9)
    value = np.mean(hr / H)
    check(f"mean of H_r / H, S_x = {s_db} dB, M = 4, real part", value.real, 1 - math.exp(-M * s), 0.004)
    check(f"mean of H_r / H, S_x = {s_db} dB, M = 4, imaginary part", value.imag, 0.0, 0.004)

for segments, trials in ((4, 200000), (64, 20000)):
    h1, _, _ = draws(trials, segments, 1.0, 1e9)
    value = np.mean(h1 / H).real
    # with few segments the mean of H1 departs from the ratio of the expected sums, 1/2, but stays far from 1
    tolerance = 0.06 if segments == 4 else 0.01
    check(f"mean of H1 / H, S_x = 0 dB, {segments} segments (bias stays)", value, 0.5, tolerance)

h1, h2, hr = draws(200000, M, 100.0, 100.0)
spread = np.std(hr / H - 1)
check("relative scatter of H_r, S_x = S_y = 20 dB, M = 4", spread, math.sqrt((1 / 100 + 1 / 100) / M), 0.002)
check("relative scatter of H1, S_x = S_y = 20 dB, M = 4", np.std(h1 / H - 1), math.sqrt((1 / 100 + 1 / 100) / M),
      0.003)
check("relative scatter of H2, S_x = S_y = 20 dB, M = 4", np.std(h2 / H - 1), math.sqrt((1 / 100 + 1 / 100) / M),
      0.003)
check("scatter of (H1 - H_r) / H against that of H_r (second order: well below 1)",
      np.std((h1 - hr) / H) / spread, 0.0, 0.2)
check("scatter of the gain of H_r in dB, S_x = S_y = 20 dB, M = 4",
      np.std(20 * np.log10(np.abs(hr / H))), 20 / math.log(10) * math.sqrt((1 / 100 + 1 / 100) / (2 * M)), 0.01)

print(f"{len(results)} checks, {results.count(False)} failed")
