"""Checks of the numbers in the plan's Section 176 (an external-excitation mode for H1 and H2), each printed as value,
reference, error and tolerance; no asserts.

1. The worked numbers of 176.2 and 176.4 (dB values, the delay's bias, the bins in a band, the table's windows).
2. A small Monte Carlo of Eq. 575's right side: H1 averaged over N records with noise at the output only,
   Y_i = H X_i + N_i, H = 1. The SNR of the estimate, |H|^2 / E|H1 - H|^2, against N gamma^2 / (1 - gamma^2) for
   records of equal energy (|X_i| = 1, random phase) and against (N - 1) gamma^2 / (1 - gamma^2) for complex Gaussian
   records, gamma^2 = 1 / (1 + G_NN / G_xx).
3. The coherence's mean for unrelated signals, E[gamma_hat^2] = 1 / N.
Run:  python check_section176_numbers.py
"""
import math

import numpy as np

rows = []


def check(name, value, reference, tol):
    err = value - reference
    rows.append((name, value, reference, err, tol, abs(err) <= tol))


# 1. Worked numbers
check("N/(N-1) at N = 4, dB", 10 * math.log10(4 / 3), 1.25, 0.005)
check("N/(N-1) at N = 100, dB", 10 * math.log10(100 / 99), 0.04, 0.005)
check("1/(N-1) at N = 4, dB", 10 * math.log10(1 / 3), -4.8, 0.05)
check("1/(N-1) at N = 100, dB", 10 * math.log10(1 / 99), -20.0, 0.05)
snr = 10 * 0.99 / 0.01
check("SNR, coherence 0.99 over 10 records", snr, 990.0, 1e-9)
check("SNR in dB", 10 * math.log10(snr), 30.0, 0.05)
check("8.686 = 20 / ln 10", 20 / math.log(10), 8.686, 0.0005)
check("sigma_G = 8.686 / sqrt(2 SNR), dB", 20 / math.log(10) / math.sqrt(2 * snr), 0.20, 0.005)
check("(1 - tau/T)^2, 10 ms in 0.1 s", (1 - 0.010 / 0.100) ** 2, 0.81, 1e-12)
bins = (20000 - 20) / (48000 / 8192)
check("bins from 20 Hz to 20 kHz, nfft 8192, 48 kHz", bins, 3410, 0.5)
check("windows of 128 columns", math.ceil(round(bins) / 128), 27, 0)

# 2. Monte Carlo of Eq. 575's right side
rng = np.random.default_rng(176)
trials, n_rec, g_nn = 200_000, 10, 0.1  # G_xx = 1, so gamma^2 = 1 / 1.1
gamma2 = 1 / (1 + g_nn)
expect_equal = n_rec * gamma2 / (1 - gamma2)
expect_gauss = (n_rec - 1) * gamma2 / (1 - gamma2)


def cn(shape, power):
    return np.sqrt(power / 2) * (rng.standard_normal(shape) + 1j * rng.standard_normal(shape))


noise = cn((trials, n_rec), g_nn)
x_equal = np.exp(1j * rng.uniform(0, 2 * np.pi, (trials, n_rec)))
x_gauss = cn((trials, n_rec), 1.0)
for label, x, expect in (("equal energy", x_equal, expect_equal), ("Gaussian", x_gauss, expect_gauss)):
    y = x + noise
    h1 = np.sum(np.conj(x) * y, axis=1) / np.sum(np.abs(x) ** 2, axis=1)
    snr_mc = 1 / np.mean(np.abs(h1 - 1) ** 2)
    check(f"SNR of H1, {label} records, ratio to Eq. 575", snr_mc / expect, 1.0, 0.02)

# 3. The coherence of unrelated signals
for n in (4, 10, 100):
    a = cn((20_000, n), 1.0)
    b = cn((20_000, n), 1.0)
    coh = np.abs(np.sum(np.conj(a) * b, axis=1)) ** 2 / (np.sum(np.abs(a) ** 2, axis=1) * np.sum(np.abs(b) ** 2, axis=1))
    check(f"mean coherence of unrelated signals, N = {n}, times N", np.mean(coh) * n, 1.0, 0.03)

width = max(len(r[0]) for r in rows)
print(f"{'check':<{width}}  {'value':>12}  {'reference':>12}  {'error':>10}  {'tol':>8}  ok")
for name, value, reference, err, tol, ok in rows:
    print(f"{name:<{width}}  {value:12.6g}  {reference:12.6g}  {err:10.3g}  {tol:8.3g}  {'yes' if ok else 'NO'}")
print(f"{sum(r[5] for r in rows)} of {len(rows)} within tolerance")
