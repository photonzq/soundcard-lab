"""The phase transform (PHAT) of the averaged cross-spectrum with and without the division by the window's circular
correlation c_w(tau), as the engine computes it (engine/src/spectrum.cpp, welch_correlation) and the gateway searches it
(gateway/src/measure.cpp, meas_correlation_peak: the value of largest magnitude within 0.7 of N/4 lags).

Channel a carries a white noise s and its own noise; channel b carries s delayed by tau0 frames (a true delay in the
stream, so that the frames hold it as the inputs would) and its own noise, the own noises of equal power, `snr` being
the power of s over that of each own noise. Each trial averages m frames (50 % overlap) and counts whether the peak's
integer lag is tau0. Also prints the mean value at tau0, the peak's height, for both forms.

Prints the counts out of `trials` for the windows, delays, averages and ratios of the table; with a folder given,
also writes them to phat_numbers.json there (the figure's input). Run with the Anaconda interpreter:
python phat_numbers.py [output folder]
"""
import json
import sys
from pathlib import Path

import numpy as np

WINDOWS = {
    "hann": [0.5, 0.5],
    "hft144d": [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360],
}


def window(name, n):
    x = 2 * np.pi * np.arange(n) / n
    return sum(((-1) ** k) * a * np.cos(k * x) for k, a in enumerate(WINDOWS[name]))


def circ_corr(w):
    c = np.fft.irfft(np.abs(np.fft.rfft(w)) ** 2, len(w))
    return c / c[0]


def phat_rows(name, n, tau0, m, snr, rng):
    w = window(name, n)
    hop = n // 2
    total = (m - 1) * hop + n + abs(tau0)
    s = rng.standard_normal(total + abs(tau0))
    g = np.sqrt(snr)
    a = g * s[abs(tau0): abs(tau0) + total] + rng.standard_normal(total)
    b = g * s[abs(tau0) - tau0: abs(tau0) - tau0 + total] + rng.standard_normal(total)  # b[n] = s[n - tau0]
    gacc = np.zeros(n // 2 + 1, complex)
    for i in range(m):
        sa = a[i * hop: i * hop + n]
        sb = b[i * hop: i * hop + n]
        xa = np.fft.rfft((sa - sa.mean()) * w)
        xb = np.fft.rfft((sb - sb.mean()) * w)
        gacc += np.conj(xa) * xb
    gacc /= m
    mag = np.abs(gacc)
    u = np.where(mag > 1e-12 * mag.max(), gacc / np.where(mag > 0, mag, 1), 0)
    x = np.fft.irfft(u, n)
    lags = np.arange(-(n // 4), n // 4 + 1)
    j = lags % n
    plain = x[j]
    cw = circ_corr(w)[j]
    corrected = plain / np.maximum(cw, 1e-3)
    return lags, plain, corrected


def pick(lags, row, limit):
    keep = np.abs(lags) <= limit
    i = np.argmax(np.abs(row[keep]))
    return lags[keep][i]


def main():
    n = 1024
    limit = 0.7 * n / 4
    trials = 200
    rng = np.random.default_rng(20261219)
    rows = []
    print(f"N = {n}, lags searched within +-{limit:.1f} frames, {trials} trials each; "
          "counts of the right integer lag: divided by c_w / not divided; mean height at tau0 (divided / not)")
    for name in WINDOWS:
        for tau0 in (0, 60, 120, 170):
            for m in (4, 64):
                for snr in (0.05, 0.2):
                    ok_c = ok_p = 0
                    hc = hp = 0.0
                    for _ in range(trials):
                        lags, p, c = phat_rows(name, n, tau0, m, snr, rng)
                        ok_c += pick(lags, c, limit) == tau0
                        ok_p += pick(lags, p, limit) == tau0
                        i0 = np.where(lags == tau0)[0][0]
                        hc += c[i0] / trials
                        hp += p[i0] / trials
                    print(f"  {name:8s} tau0 {tau0:4d} m {m:3d} snr {snr:4.2f}: right {ok_c:3d} / {ok_p:3d}; "
                          f"height {hc:6.3f} / {hp:6.3f}")
                    rows.append({"window": name, "tau0": tau0, "m": m, "snr": snr, "right_divided": int(ok_c),
                                 "right_plain": int(ok_p), "height_divided": hc, "height_plain": hp})
    print()
    print("many averages, no own noise: the height at tau0 (divided / not)")
    for name in WINDOWS:
        for tau0 in (60, 120, 170):
            lags, p, c = phat_rows(name, n, tau0, 400, 1e6, rng)
            i0 = np.where(lags == tau0)[0][0]
            print(f"  {name:8s} tau0 {tau0:4d}: {c[i0]:6.3f} / {p[i0]:6.3f}; c_w(tau0) = "
                  f"{circ_corr(window(name, n))[tau0]:.3f}")
            rows.append({"window": name, "tau0": tau0, "clean": True, "height_divided": float(c[i0]),
                         "height_plain": float(p[i0]), "c_w": float(circ_corr(window(name, n))[tau0])})
    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "phat_numbers.json").write_text(json.dumps({"n": n, "limit": limit, "trials": trials, "rows": rows},
                                                          indent=1))
        print("wrote", out / "phat_numbers.json")


if __name__ == "__main__":
    main()
