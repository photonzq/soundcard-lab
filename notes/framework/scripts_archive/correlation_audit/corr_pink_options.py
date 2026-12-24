"""Plan Section 149.5: how close the correlation page's estimate of the generator's pink noise can come to the noise's
own correlation, option by option, by the engine's definitions (engine/src/correlation.cpp) and the pink noise of
corr_pink_model.py (16 Voss-McCartney rows and a white one, through the stand-in low-pass of Section 149.2).

The options, each as the expectation of the circular estimate (Hann, lags to N/4) over many records, from Eq. 534 with
the mean that is removed:
  1. today: each record's own mean removed, N = 8192;
  2. longer records: each record's own mean removed, N = 65 536 and N = 524 288 (the page's longest);
  3. the mean of the whole run removed instead, K = 32 consecutive records of N = 8192 (a_n and c of Eq. 534 taken over
     the run's K N frames);
  4. no mean removed (right only for a signal without a DC offset);
  5. the noise band-limited at its low end before it is played: a second-order Butterworth high-pass at 20 Hz on the
     pink noise (a setting of the generator's own filter), each record's own mean removed, N = 8192, against that
     band-limited noise's own correlation.
Beside the expectations, the spread from run to run of 40 simulated runs of K = 32 records for options 1, 3 and 4: an
estimate's expectation can be right while each run scatters around it.

Run:  python corr_pink_options.py [--figure]
The figure (Figure 437) goes to notes/framework/figures as a 600 dpi PNG, its PDF to the ignored
research_records/correlation_audit/local/; the printed table is Table 353's source.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import signal

from corr_negative_model import FS
from corr_pink_model import ROWS, filter_taps

K = 32
RUNS = 40
SEED = 1495
LAGS = (1, 64, 512, 2048)
F_HP = 20.0


def hann(n):
    j = np.arange(n)
    return 0.5 * (1.0 - np.cos(2.0 * np.pi * j / n))


def voss_R(max_lag):
    """The pink noise's autocorrelation at lags -max_lag..max_lag (index max_lag is lag 0), through the low-pass."""
    h = filter_taps()
    hh = np.correlate(h, h, mode="full")
    hh /= hh[len(h) - 1]
    half = len(h) - 1
    m = np.arange(-(max_lag + half), max_lag + half + 1)
    R = (m == 0).astype(float)
    for k in range(ROWS):
        R += np.maximum(0.0, 1.0 - np.abs(m) / 2.0 ** (k + 1))
    return signal.fftconvolve(R, hh, mode="valid")


def highpass_R(R, max_lag, f_hp):
    """R (lag 0 at its centre) through a second-order Butterworth high-pass at f_hp: R convolved with the filter's own
    autocorrelation, its impulse response taken over 2^17 frames. Returns lags -max_lag..max_lag."""
    b, a = signal.butter(2, f_hp / (FS / 2.0), btype="highpass")
    imp = np.zeros(1 << 17)
    imp[0] = 1.0
    g = signal.lfilter(b, a, imp)
    gg = signal.fftconvolve(g, g[::-1])  # lags -(len-1)..len-1
    c = len(R) // 2
    out = signal.fftconvolve(R, gg, mode="same")
    i0 = len(out) // 2
    return out[i0 - max_lag:i0 + max_lag + 1] if c >= max_lag else None


def a_terms(R, L, idx, span):
    """a_n = (1/span) sum_{k in the span} R(n - k) for the frames n in idx, the span being frames 0..span-1."""
    cs = np.concatenate(([0.0], np.cumsum(R)))
    return (cs[L + idx + 1] - cs[L + idx - span + 1]) / span


def expected_circular(R, L, n, lags, mean):
    """The circular estimate's expectation at the given lags, records of n frames. mean: 'record', 'none' or
    ('run', K): the mean over K consecutive records removed, averaged over the K records."""
    w = hann(n)
    i = np.arange(n)
    if mean == "none":
        blocks = [(np.zeros(n), 0.0, 0)]
    elif mean == "record":
        a = a_terms(R, L, i, n)
        blocks = [(a, a.mean(), 0)]
    else:
        k = mean[1]
        span = k * n
        allidx = np.arange(span)
        a_all = a_terms(R, L, allidx, span)
        c = a_all.mean()
        blocks = [(a_all[r * n:(r + 1) * n], c, r * n) for r in range(k)]
    out = []
    den = sum(np.sum(w * w * (R[L] - 2.0 * a + c)) for a, c, _ in blocks)
    for lag in lags:
        m = i + lag
        mm = np.where(m >= n, m - n, m)
        d = mm - i
        ww = w * w[mm]
        num = sum(np.sum(ww * (R[L + d] - a - a[mm] + c)) for a, c, _ in blocks)
        out.append(num / den / (np.sum(ww) / np.sum(w * w)))
    return np.array(out)


def voss(n_frames, rng):
    start = int(rng.integers(0, 2 ** 20))
    idx = np.arange(start, start + n_frames, dtype=np.int64)
    x = rng.uniform(-np.sqrt(3.0), np.sqrt(3.0), n_frames)
    for k in range(ROWS):
        blk = (idx + 2 ** k) >> (k + 1)
        vals = rng.uniform(-np.sqrt(3.0), np.sqrt(3.0), int(blk[-1] - blk[0] + 1))
        x += vals[blk - blk[0]]
    return x


def run_circular(x, n, mean):
    """One run of the circular estimate (lags 0..n/4) with the given mean removed: 'record', 'run' or 'none'."""
    w = hann(n)
    recs = x[: K * n].reshape(K, n)
    mu = x[: K * n].mean()
    acc = np.zeros(n // 2 + 1)
    e = 0.0
    for r in recs:
        v = r - (r.mean() if mean == "record" else mu if mean == "run" else 0.0)
        X = np.fft.rfft(v * w)
        acc += np.abs(X) ** 2
        e += np.sum((v * w) ** 2)
    r = np.fft.irfft(acc, n)[: n // 4 + 1] / e
    wc = np.fft.irfft(np.abs(np.fft.rfft(w)) ** 2, n)
    return r / (wc[: n // 4 + 1] / wc[0])


def main():
    n0 = 8192
    big = 524288
    L = big + 8
    R = voss_R(L)
    true = R[L + np.array(LAGS)] / R[L]
    rows = []
    rows.append(("1 each record's mean, N = 8192 (today)", expected_circular(R, L, n0, LAGS, "record")))
    rows.append(("2 each record's mean, N = 65 536", expected_circular(R, L, 65536, LAGS, "record")))
    rows.append(("2 each record's mean, N = 524 288", expected_circular(R, L, big, LAGS, "record")))
    Lr = K * n0 + 8
    rows.append(("3 the run's mean, K = 32, N = 8192", expected_circular(R[L - Lr:L + Lr + 1], Lr, n0, LAGS,
                                                                       ("run", K))))
    rows.append(("4 no mean, N = 8192", expected_circular(R, L, n0, LAGS, "none")))

    Lh = 2 * n0
    Rh = highpass_R(R, Lh, F_HP)
    true_h = Rh[Lh + np.array(LAGS)] / Rh[Lh]
    est_h = expected_circular(Rh, Lh, n0, LAGS, "record")

    print(f"the generator's pink noise through the stand-in low-pass; circular estimator; fs = {FS:.0f} Hz")
    print(f"{'':44s}" + "".join(f"{'lag ' + str(t):>12s}" for t in LAGS))
    print(f"{'the noise own correlation':44s}" + "".join(f"{v:12.4f}" for v in true))
    for name, v in rows:
        print(f"{name:44s}" + "".join(f"{x:12.4f}" for x in v))
    print(f"{'5 high-passed at 20 Hz: its own correlation':44s}" + "".join(f"{v:12.4f}" for v in true_h))
    print(f"{'5 high-passed at 20 Hz: N = 8192, record mean':44s}" + "".join(f"{v:12.4f}" for v in est_h))

    # the spread from run to run
    rng = np.random.default_rng(SEED)
    h = filter_taps()
    res = {m: [] for m in ("record", "run", "none")}
    for _ in range(RUNS):
        x = signal.lfilter(h, 1.0, voss(K * n0 + 300, rng))[254:254 + K * n0]
        for m in res:
            res[m].append(run_circular(x, n0, m)[list(LAGS)])
    print(f"{RUNS} runs of {K} records, N = {n0}: mean and standard deviation over the runs")
    for m, v in res.items():
        v = np.array(v)
        print(f"  {m:7s}" + "".join(f"  {a:+.4f} +- {s:.4f}" for a, s in zip(v.mean(0), v.std(0, ddof=1))))

    # the record length's cost: the time a record takes and the lags it shows
    for n in (8192, 65536, big):
        print(f"N = {n:6d}: one record {n / FS:6.2f} s, 32 records {32 * n / FS:7.1f} s, circular lags to "
              f"{n / 4 / FS * 1e3:7.1f} ms")

    if "--figure" in sys.argv[1:]:
        figure(R, L, Rh, Lh)


def figure(R, L, Rh, Lh):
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
    n0 = 8192
    lags = np.unique(np.concatenate((np.arange(0, 64), np.geomspace(64, n0 // 4, 60).astype(int))))
    ms = lags / FS * 1e3
    fig = plt.figure(figsize=(7.0, 3.1), constrained_layout=True)
    axes = fig.subplots(1, 2)
    ax = axes[0]
    ax.axhline(0.0, color=COLORS["neutral"], linewidth=0.6)
    ax.plot(ms, R[L + lags] / R[L], color=COLORS["neutral"], linewidth=1.2, linestyle=(0, (5, 2)),
            label="the noise's own correlation")
    ax.plot(ms, expected_circular(R, L, n0, lags, "record"), color=COLORS["warm_accent"], linewidth=1.5,
            label="each record's mean, N = 8192 (today)")
    ax.plot(ms, expected_circular(R, L, 65536, lags, "record"), color=COLORS["primary"], linewidth=1.5,
            label="each record's mean, N = 65 536")
    Lr = K * n0 + 8
    ax.plot(ms, expected_circular(R[L - Lr:L + Lr + 1], Lr, n0, lags, ("run", K)), color=COLORS["cool_accent"],
            linewidth=1.5, linestyle=(0, (1, 1.5)), label="the run's mean, 32 records of 8192")
    ax.set_xlabel(r"Lag, $\tau$ (ms)")
    ax.set_ylabel(r"Correlation coefficient, $\rho(\tau)$")
    ax.set_xlim(0, n0 / 4 / FS * 1e3)
    ax.set_ylim(-0.1, 1.05)
    ax.text(0.97, 0.97, "(a) the pink noise", transform=ax.transAxes, va="top", ha="right")
    ax.legend(loc="center right")
    ax = axes[1]
    ax.axhline(0.0, color=COLORS["neutral"], linewidth=0.6)
    ax.plot(ms, Rh[Lh + lags] / Rh[Lh], color=COLORS["neutral"], linewidth=1.2, linestyle=(0, (5, 2)),
            label="its own correlation")
    est = expected_circular(Rh, Lh, n0, lags, "record")
    ax.plot(ms[::3], est[::3], "o", markersize=3.0, color=COLORS["warm_accent"],
            label="each record's mean, N = 8192 (today)")
    ax.set_xlabel(r"Lag, $\tau$ (ms)")
    ax.set_ylabel(r"Correlation coefficient, $\rho(\tau)$")
    ax.set_xlim(0, n0 / 4 / FS * 1e3)
    ax.set_ylim(-0.1, 1.05)
    ax.text(0.97, 0.97, "(b) the pink noise high-passed at 20 Hz", transform=ax.transAxes, va="top", ha="right")
    ax.legend(loc="center right")
    root = Path(__file__).resolve().parents[2]
    out = root / "figures" / "framework_corr_pink_options.png"
    local = root / "research_records" / "correlation_audit" / "local"
    local.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=600)
    fig.savefig(local / "framework_corr_pink_options.pdf")
    plt.close(fig)
    print("figure:", out.name)


if __name__ == "__main__":
    main()
