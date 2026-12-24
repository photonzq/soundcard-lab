"""Plan Section 149: the correlation of one noise on two inputs, computed with the engine's own definitions
(engine/src/correlation.cpp), to show where its values go negative and by how much.

The estimators, as the engine computes them for an entry whose two signals are the same noise:
  - circular: each record of N frames with its mean removed, under the periodic Hann window w_j = (1 - cos 2 pi j/N)/2
    (engine/src/spectrum.cpp, window_fill_d), transformed; conj(X_a) X_b averaged over the records; transformed back;
    divided by the square root of the two signals' mean record energies (sum of (x w)^2) and by the window's own
    circular autocorrelation over its value at lag 0 (wcorr, floored at 1e-3);
  - linear: the record as it is, padded with N zeros; the sum at lag tau divided by its N - |tau| products and by the
    lag-0 values' sums over N (plan Eq. 527);
  - the phase transform (phat): the averaged conj(X_a) X_b over its magnitude, each bin below 1e-12 of the largest set
    to 0, transformed back and not divided.

The cases, each the same samples on both signals:
  A. white Gaussian noise, as the generator's white noise read digitally;
  B. that noise through a linear-phase low-pass at 0.454 fs (255 taps, Kaiser, beta 8), a stand-in for the converters'
     anti-alias filters of an analogue loop, not a measured converter;
  C. case B with each input's own noise added, independent, 100 dB below the noise's rms (a stand-in for the
     converters' own noise, which rules the bins above the low-pass's cut-off), under the plain form and under the
     phase transform.
Case B's exact expectation is the filter's own normalised autocorrelation, (h * h)(tau) / (h * h)(0); case A's is 0 at
every lag but 0. The records are independent (no overlap), so that the scatter can be set beside 1/sqrt(K (N - |tau|)).

Run:  python corr_negative_model.py [--figure]
The figure (Figure 435) goes to notes/framework/figures as a 600 dpi PNG, its PDF to the ignored
research_records/correlation_audit/local/; the printed table is Table 351's source.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import signal

FS = 48000.0
N = 8192
K = 32
SEED = 149


def records(x):
    return x[: K * N].reshape(K, N)


def circular(xa, xb, phat=False):
    j = np.arange(N)
    w = 0.5 * (1.0 - np.cos(2.0 * np.pi * j / N))  # periodic Hann
    W = np.fft.rfft(w)
    wcorr = np.fft.irfft(np.abs(W) ** 2, N)
    wcorr /= wcorr[0]
    acc = np.zeros(N // 2 + 1, complex)
    ea = eb = 0.0
    for ra, rb in zip(records(xa), records(xb)):
        va = (ra - ra.mean()) * w
        vb = (rb - rb.mean()) * w
        acc += np.conj(np.fft.rfft(va)) * np.fft.rfft(vb)
        ea += np.sum(va * va)
        eb += np.sum(vb * vb)
    acc /= K
    ea /= K
    eb /= K
    if phat:
        m = np.abs(acc)
        keep = m > 1e-12 * m.max()
        s = np.where(keep, acc / np.where(keep, m, 1.0), 0.0)
        return np.fft.irfft(s, N)  # not divided
    r = np.fft.irfft(acc, N) / np.sqrt(ea * eb)
    return r / np.maximum(wcorr, 1e-3)


def linear(xa, xb):
    M = 2 * N
    acc = np.zeros(M // 2 + 1, complex)
    ea = eb = 0.0
    for ra, rb in zip(records(xa), records(xb)):
        va = ra - ra.mean()
        vb = rb - rb.mean()
        acc += np.conj(np.fft.rfft(va, M)) * np.fft.rfft(vb, M)
        ea += np.sum(va * va)
        eb += np.sum(vb * vb)
    acc /= K
    ea /= K
    eb /= K
    r = np.fft.irfft(acc, M)
    lag = np.arange(M)
    lag = np.where(lag < N, lag, lag - M)
    count = N - np.abs(lag)
    out = np.zeros(M)
    ok = count > 0
    out[ok] = r[ok] * N / (count[ok] * np.sqrt(ea * eb))
    return out  # index j: lag j for j < N, lag j - M above


def at(r, lag):
    return r[lag % len(r)]


def main():
    rng = np.random.default_rng(SEED)
    white = rng.standard_normal(K * N + 4096)
    h = signal.firwin(255, 0.454 * 2.0, window=("kaiser", 8.0))
    low = signal.lfilter(h, 1.0, white)[254:254 + K * N]  # past the filter's start
    white = white[: K * N]
    floor = 1e-5 * low.std()  # -100 dB
    la = low + floor * rng.standard_normal(K * N)
    lb = low + floor * rng.standard_normal(K * N)
    hh = np.correlate(h, h, mode="full")
    hh = hh[len(h) - 1:] / hh[len(h) - 1]  # (h * h)(tau) / (h * h)(0), tau >= 0

    cases = {
        "A white, circular": circular(white, white),
        "A white, linear": linear(white, white),
        "B low-passed, circular": circular(low, low),
        "B low-passed, linear": linear(low, low),
        "C with own noise, circular": circular(la, lb),
        "C with own noise, phase transform": circular(la, lb, phat=True),
    }
    print(f"N = {N}, K = {K} independent records, fs = {FS:.0f} Hz; case B's low-pass: 255 taps, cut-off 0.454 fs")
    print("lag   " + "".join(f"{name[:24]:>26}" for name in cases) + f"{'B exact (h*h)':>16}")
    for lag in range(0, 9):
        row = "".join(f"{at(r, lag):26.4f}" for r in cases.values())
        print(f"{lag:3d}   {row}{hh[lag]:16.4f}")
    # the scatter where the expectation is 0 (case A) or nearly 0 (case B far out)
    lags = np.arange(64, 1024)
    for name, r in cases.items():
        if "phase" in name:
            continue
        v = np.array([at(r, int(t)) for t in lags])
        print(f"{name:32s}: lags 64 to 1023 frames: mean {v.mean():+.5f}, rms {v.std():.5f}, "
              f"share negative {np.mean(v < 0):.2f}, most negative {v.min():+.4f}")
    print(f"linear prediction 1/sqrt(K (N - |tau|)) at tau = 512: {1.0 / np.sqrt(K * (N - 512)):.5f}")
    # case B's least value near the peak, and case C's peak
    b = cases["B low-passed, circular"]
    print(f"case B circular, lags 1 to 20: least {min(at(b, t) for t in range(1, 21)):+.4f}; "
          f"exact least {hh[1:21].min():+.4f}")
    c = cases["C with own noise, phase transform"]
    print(f"case C phase transform: lag 0 {at(c, 0):.4f}; lags 1 to 20: least {min(at(c, t) for t in range(1, 21)):+.4f}")

    if "--figure" in sys.argv[1:]:
        figure(cases, hh)


def figure(cases, hh):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
              "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
        "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True,
        "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
        "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })
    lags = np.arange(-10, 11)
    exact = np.array([hh[abs(t)] for t in lags])
    fig = plt.figure(figsize=(7.0, 3.1), constrained_layout=True)
    axes = fig.subplots(1, 2)
    ax = axes[0]
    ax.axhline(0.0, color=COLORS["neutral"], linewidth=0.6)
    ax.plot(lags, exact, color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)),
            label="B exact: filter's own autocorrelation")
    ax.plot(lags, [at(cases["B low-passed, circular"], int(t)) for t in lags], "o", markersize=3.5,
            color=COLORS["warm_accent"], label="B low-passed noise, circular estimator")
    ax.plot(lags, [at(cases["A white, circular"], int(t)) for t in lags], "s", markersize=3.0,
            color=COLORS["primary"], label="A white noise, circular estimator")
    ax.set_xlabel(r"Lag, $\tau$ (frames at 48 kHz)")
    ax.set_ylabel(r"Correlation coefficient, $\rho(\tau)$")
    ax.set_ylim(-0.15, 0.2)
    ax.text(0.02, 0.97, "(a) the plain form; the peak of 1 at lag 0 is cut off", transform=ax.transAxes,
            va="top", ha="left")
    ax = axes[1]
    ax.axhline(0.0, color=COLORS["neutral"], linewidth=0.6)
    ax.plot(lags, [at(cases["C with own noise, phase transform"], int(t)) for t in lags], "^", markersize=3.5,
            color=COLORS["cool_accent"], label="C with each input's own noise, phase transform")
    ax.plot(lags, [at(cases["B low-passed, circular"], int(t)) for t in lags], "o", markersize=3.5,
            color=COLORS["warm_accent"])
    ax.set_xlabel(r"Lag, $\tau$ (frames at 48 kHz)")
    ax.set_ylabel(r"Correlation, $\rho(\tau)$")
    ax.set_ylim(-0.15, 1.05)
    ax.text(0.02, 0.97, "(b) the whole peak", transform=ax.transAxes, va="top", ha="left")
    handles, labels = [], []
    for a in axes:
        hs, ls = a.get_legend_handles_labels()
        handles += hs
        labels += ls
    fig.legend(handles, labels, loc="outside lower center", ncol=2)
    root = Path(__file__).resolve().parents[2]
    out = root / "figures" / "framework_corr_negative_lags.png"
    local = root / "research_records" / "correlation_audit" / "local"
    local.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=600)
    fig.savefig(local / "framework_corr_negative_lags.pdf")
    plt.close(fig)
    print("figure:", out.name)


if __name__ == "__main__":
    main()
