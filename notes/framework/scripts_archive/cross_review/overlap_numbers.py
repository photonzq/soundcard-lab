"""The averaged cross-spectrum of two independent noises, and how far it falls below one channel's own floor, with
overlapping frames (framework_plan.md, the section on the review of the cross-spectrum).

For frames j hops apart the products conj(X_a) X_b of two independent white noises, and the powers |X|^2 of one, are
correlated by rho_j = (L(j D) / L(0))^2, L being the window's linear autocorrelation, L(s) = sum_n w[n] w[n + s] over
the n where both lie in the frame, and D the hop. A mean of frames with weights v_i (summing to 1) then has the
normalised variance q = sum_i sum_k v_i v_k rho(|t_i - t_k|), and is worth M_eff = 1/q independent frames; for m
frames of equal weight on the hop grid, M_eff = m / (1 + 2 sum_{j>=1} (1 - j/m) rho_j). The noise the channels do
not share falls to 1/sqrt(M_eff) of one channel's floor, 5 log10 M_eff dB below it.

Prints: rho_j for the windows and overlaps the page offers; M_eff and 5 log10 M_eff for 100 frames of equal weight,
beside a Monte Carlo of independent Gaussian noise averaged as the engine averages (the windows' coefficients as
engine/src/spectrum.cpp gives them); and the exponential average's steady state. With a folder given, also writes
the values to overlap_numbers.json there (the figure's input). Run with the Anaconda interpreter:
python overlap_numbers.py [output folder]
"""
import json
import sys
from pathlib import Path

import numpy as np

WINDOWS = {  # a_k of w = a0 - a1 cos x + a2 cos 2x - ..., x = 2 pi n / N (engine/src/spectrum.cpp, window_fill_d)
    "rectangular": [1.0],
    "hann": [0.5, 0.5],
    "blackman-harris": [0.35875, 0.48829, 0.14128, 0.01168],
    "hft144d": [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360],
}
OVERLAPS = [0.0, 0.5, 0.75, 0.875, 0.9375, 0.96875]


def window(name, n):
    x = 2 * np.pi * np.arange(n) / n
    return sum(((-1) ** k) * a * np.cos(k * x) for k, a in enumerate(WINDOWS[name]))


def hop_of(n, overlap):  # welch_hop_from_overlap
    return int(min(max(round(n * (1 - overlap)), 1), n))


def rho(w, hop):
    n = len(w)
    l0 = np.dot(w, w)
    out = []
    j = 1
    while j * hop < n:
        s = j * hop
        out.append((np.dot(w[: n - s], w[s:]) / l0) ** 2)
        j += 1
    return np.array(out)


def m_eff_linear(m, r):
    j = np.arange(1, len(r) + 1)
    keep = j < m
    return m / (1 + 2 * np.sum((1 - j[keep] / m) * r[keep]))


def m_eff_exponential_steady(nconst, r):
    a = 1.0 / nconst
    j = np.arange(1, len(r) + 1)
    sum_w2 = a / (2 - a)
    return 1.0 / (sum_w2 * (1 + 2 * np.sum(r * (1 - a) ** j)))


def monte_carlo(name, n, overlap, frames, trials, rng):
    """Independent white noise on two channels, the cross-spectrum averaged over `frames` frames as the engine does
    (mean removed, window, conj(X_a) X_b); the ratio of the mean |G_ab|^2 to the mean P_a P_b over the bins between
    DC and Nyquist, as 1/M_eff."""
    w = window(name, n)
    hop = hop_of(n, overlap)
    total = (frames - 1) * hop + n
    ratios = []
    for _ in range(trials):
        a = rng.standard_normal(total)
        b = rng.standard_normal(total)
        g = np.zeros(n // 2 + 1, complex)
        pa = np.zeros(n // 2 + 1)
        pb = np.zeros(n // 2 + 1)
        for i in range(frames):
            sa = a[i * hop: i * hop + n]
            sb = b[i * hop: i * hop + n]
            xa = np.fft.rfft((sa - sa.mean()) * w)
            xb = np.fft.rfft((sb - sb.mean()) * w)
            g += np.conj(xa) * xb
            pa += np.abs(xa) ** 2
            pb += np.abs(xb) ** 2
        g /= frames
        pa /= frames
        pb /= frames
        k = slice(8, n // 2 - 8)  # away from DC (mean removed) and Nyquist
        ratios.append(np.mean(np.abs(g[k]) ** 2) / np.mean(pa[k] * pb[k]))
    return 1.0 / np.mean(ratios)


def main():
    n = 4096
    print("rho_j = (L(j hop)/L(0))^2, N = 4096")
    for name in WINDOWS:
        w = window(name, n)
        for ov in OVERLAPS[1:]:
            r = rho(w, hop_of(n, ov))
            print(f"  {name:16s} {ov * 100:7.3f} %: rho_1 = {r[0]:.4f}, sum rho_j = {r.sum():.4f}, lags {len(r)}")
    print()
    print("100 frames of equal weight: M_eff (5 log10 M_eff dB) from the formula, and from a Monte Carlo")
    rng = np.random.default_rng(20261219)
    table = []
    for name in WINDOWS:
        w = window(name, n)
        for ov in OVERLAPS:
            r = rho(w, hop_of(n, ov))
            me = m_eff_linear(100, r)
            mc = monte_carlo(name, 1024, ov, 100, 6, rng)
            table.append({"window": name, "overlap": ov, "formula": me, "monte_carlo": mc})
            print(f"  {name:16s} {ov * 100:7.3f} %: formula M_eff {me:7.2f} ({5 * np.log10(me):5.2f} dB); "
                  f"Monte Carlo (N = 1024) {mc:7.2f} ({5 * np.log10(mc):5.2f} dB)")
    print()
    print("exponential average, time constant 100 frames, settled: 1/sum(v^2) = 199 counted independent")
    for name in WINDOWS:
        w = window(name, n)
        for ov in (0.5, 0.96875):
            r = rho(w, hop_of(n, ov))
            me = m_eff_exponential_steady(100, r)
            print(f"  {name:16s} {ov * 100:7.3f} %: M_eff {me:7.2f} ({5 * np.log10(me):5.2f} dB, against "
                  f"{5 * np.log10(199):5.2f} dB counted independent)")


    if len(sys.argv) > 1:
        out = Path(sys.argv[1])
        out.mkdir(parents=True, exist_ok=True)
        (out / "overlap_numbers.json").write_text(json.dumps(table, indent=1))
        print("wrote", out / "overlap_numbers.json")


if __name__ == "__main__":
    main()
