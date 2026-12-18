"""The error, in cents, of the spectrum's fundamental frequency as the gateway estimates it (gateway/src/measure.cpp,
meas_spectrum: the power-weighted centre of the largest line's main lobe, bins k1 - h .. k1 + h), for a clean tone
swept across one FFT bin, at E2 (82.407 Hz) and A4 (440 Hz), with the page's defaults: 48 kHz, 8192 points, the
HFT144D window (engine/src/spectrum.cpp, coefficients of Heinzel et al. 2002, Section D.3.5, p. 47) and its lobe half
width h = 7 bins (gateway/src/processing.cpp, kLobeHalfWidth). Also Hann (h = 2) for comparison. One frame, no noise,
no averaging: the estimator's own bias. Then the same tone with a second harmonic at -6 dB and a third at -10 dB
(amplitudes 0.5 and 0.316 of the fundamental's, phases fixed) at A1, E2 and A2, with HFT144D at 8192 and 32768
points: the harmonics' lobes reach into the fundamental's 2h + 1 bins at low notes. Prints the largest error in bins
and in cents for each case.

    python centroid_cents_error.py
"""
import math

import numpy as np

FS, N = 48000.0, 8192
WINDOWS = {  # cosine-sum coefficients a_k of w[n] = sum_k (-1)^k a_k cos(2 pi k n / N), and the lobe half width h
    "hft144d": ([1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360], 7),
    "hann": ([0.5, 0.5], 2),
}


def window(a):
    n = np.arange(N)
    return sum(((-1) ** k) * c * np.cos(2 * np.pi * k * n / N) for k, c in enumerate(a))


def centroid_hz(f, w, h, phase, harmonics=(), n=None):
    n = n or N
    t = np.arange(n) / FS
    x = np.cos(2 * np.pi * f * t + phase)
    for order, amp in harmonics:
        x = x + amp * np.cos(2 * np.pi * order * f * t + 0.3 * order)
    p = np.abs(np.fft.rfft(x * w)) ** 2
    df = FS / n
    lo = int(20.0 / df) + 1  # the measurement band's lowest bin, 20 Hz, as the default band
    k1 = lo + int(np.argmax(p[lo:]))
    a, b = max(0, k1 - h), min(len(p), k1 + h + 1)
    k = np.arange(a, b)
    return float(np.sum(k * p[a:b]) / np.sum(p[a:b])) * df


def main():
    df = FS / N
    print(f"bin width {df:.4f} Hz")
    for name, (coef, h) in WINDOWS.items():
        w = window(coef)
        for note, f0 in (("E2", 82.40689), ("A4", 440.0)):
            worst_bins = 0.0
            for frac in np.linspace(-0.5, 0.5, 41):
                for phase in (0.0, 0.7, 1.9):
                    f = (round(f0 / df) + frac) * df
                    err = centroid_hz(f, w, h, phase) - f
                    worst_bins = max(worst_bins, abs(err) / df)
            worst_cents = worst_bins * df * 1200 / (f0 * math.log(2))
            print(f"{name:8s} {note} ({f0:.3f} Hz): largest error {worst_bins:.2e} bin = {worst_cents:.3f} cent")
    print("with a second harmonic at -6 dB and a third at -10 dB, hft144d")
    coef, h = WINDOWS["hft144d"]
    for n in (8192, 32768):
        w = np.array([sum(((-1) ** k) * c * math.cos(2 * math.pi * k * i / n) for k, c in enumerate(coef))
                      for i in range(n)]) if n != N else window(coef)
        dfn = FS / n
        for note, f0 in (("A1", 55.0), ("E2", 82.40689), ("A2", 110.0)):
            worst = 0.0
            for frac in np.linspace(-0.5, 0.5, 21):
                f = (round(f0 / dfn) + frac) * dfn
                err = centroid_hz(f, w, h, 0.4, ((2, 0.5), (3, 0.316)), n) - f
                worst = max(worst, abs(err))
            print(f"  {n:6d} points, {note} ({f0:.3f} Hz): largest error {worst / dfn:.2e} bin = "
                  f"{worst * 1200 / (f0 * math.log(2)):.3f} cent")


if __name__ == "__main__":
    main()
