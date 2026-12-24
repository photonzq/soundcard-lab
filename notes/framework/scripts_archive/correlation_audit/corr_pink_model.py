"""Plan Section 149.4: the correlation of the generator's pink noise on two inputs, by the engine's definitions
(engine/src/correlation.cpp), where each record's own mean is removed before the window. Pink noise holds most of its
power at low frequencies, so its correlation stays positive over many frames; the record's mean removal and window
then take part of it away and the estimate goes negative at larger lags, a broad region rather than the alternating
ringing of Section 149.2.

The noise: the generator's pink noise (engine/src/generator.h, gen_add_pink; generator.cpp, the Voss-McCartney comment
at line 674): 16 rows and a white one, each uniform with rms 1, row k holding a value that changes when
floor((n + 2^k) / 2^(k + 1)) does, i.e. held for 2^(k + 1) frames. Averaged over where a record starts, row k's
autocorrelation is the triangle max(0, 1 - |m| / 2^(k + 1)), so the noise's is
    R(m) = delta(m) + sum_{k=0}^{15} max(0, 1 - |m| / 2^(k + 1)),
here passed through the stand-in low-pass of Section 149.2 (255 taps, 0.454 fs, Kaiser beta 8; R convolved with the
filter's own autocorrelation). No interface's coupling high-pass is modelled.

Two results for each estimator:
  - exact: the expectation of the estimate over many records, from R alone. With y_n = x_n - xbar, xbar the record's
    mean, E[y_n y_m] = R(m - n) - a_n - a_m + c, a_n = (1/N) sum_k R(n - k), c = (1/N) sum_n a_n (Eq. 534); the
    circular estimate's expectation is sum_n w_n w_m E[y_n y_m] over sum_n w_n^2 E[y_n^2], m = n + j modulo N, divided
    by the window's circular autocorrelation; the linear one's is sum_{n < N - tau} E[y_n y_{n + tau}] / (N - tau)
    over sum_n E[y_n^2] / N (ratios of expectations, exact as K grows);
  - one run: K = 32 consecutive records, not overlapping, of the simulated generator from a random start, by the
    functions of corr_negative_model.py.

Run:  python corr_pink_model.py [--figure] [--scaling]
--scaling adds the expected estimates' negative region for records of 2048, 8192 and 32768 frames.
The figure (Figure 436) goes to notes/framework/figures as a 600 dpi PNG, its PDF to the ignored
research_records/correlation_audit/local/; the printed table is Table 352's source.
"""
import sys
from pathlib import Path

import numpy as np
from scipy import signal

from corr_negative_model import FS, K, N, at, circular, linear

ROWS = 16
SEED = 1494


def filter_taps():
    return signal.firwin(255, 0.454 * 2.0, window=("kaiser", 8.0))


def pink_R(max_lag):
    """The generator's pink noise's autocorrelation at lags -max_lag..max_lag (index max_lag is lag 0), averaged over
    where a record starts, through the stand-in low-pass."""
    h = filter_taps()
    hh = np.correlate(h, h, mode="full")
    hh /= hh[len(h) - 1]
    half = len(h) - 1
    m = np.arange(-(max_lag + half), max_lag + half + 1)
    R = (m == 0).astype(float)
    for k in range(ROWS):
        R += np.maximum(0.0, 1.0 - np.abs(m) / 2.0 ** (k + 1))
    Rf = np.convolve(R, hh, mode="valid")  # lags -max_lag..max_lag
    return Rf


def a_terms(R, L):
    """a_n = (1/N) sum_{k=0}^{N-1} R(n - k) for n = 0..N-1, and c; R indexed with lag 0 at L."""
    cs = np.concatenate(([0.0], np.cumsum(R)))
    n = np.arange(N)
    # lags n - k for k = 0..N-1 run from n - N + 1 to n: indices L + n - N + 1 .. L + n
    a = (cs[L + n + 1] - cs[L + n - N + 1]) / N
    return a, a.mean()


def exact_linear(R, L):
    a, c = a_terms(R, L)
    ca = np.concatenate(([0.0], np.cumsum(a)))
    den = (N * R[L] - N * c) / N
    out = np.zeros(N)
    for t in range(N):
        cnt = N - t
        s = cnt * (R[L + t] + c) - (ca[cnt] - ca[0]) - (ca[N] - ca[t])
        out[t] = s / cnt / den
    return out


def exact_circular(R, L):
    a, c = a_terms(R, L)
    j = np.arange(N)
    w = 0.5 * (1.0 - np.cos(2.0 * np.pi * j / N))
    n = np.arange(N)
    den = np.sum(w * w * (R[L] - 2.0 * a + c))
    out = np.zeros(N // 4 + 1)
    for lag in range(N // 4 + 1):
        m = n + lag
        wrap = m >= N
        mm = np.where(wrap, m - N, m)
        d = mm - n  # the actual index difference, lag or lag - N
        e = R[L + d] - a - a[mm] + c
        ww = w * w[mm]
        out[lag] = np.sum(ww * e) / den / (np.sum(ww) / np.sum(w * w))
    return out


def voss(n_frames, rng):
    start = int(rng.integers(0, 2 ** 20))
    idx = np.arange(start, start + n_frames, dtype=np.int64)
    x = rng.uniform(-np.sqrt(3.0), np.sqrt(3.0), n_frames)  # the white row
    for k in range(ROWS):
        blk = (idx + 2 ** k) >> (k + 1)
        vals = rng.uniform(-np.sqrt(3.0), np.sqrt(3.0), int(blk[-1] - blk[0] + 1))
        x += vals[blk - blk[0]]
    return x


def main():
    L = N + 8
    R = pink_R(L)
    lin = exact_linear(R, L)
    cir = exact_circular(R, L)
    rho_true = R[L:] / R[L]

    rng = np.random.default_rng(SEED)
    x = signal.lfilter(filter_taps(), 1.0, voss(K * N + 300, rng))[254:254 + K * N]
    run_c = circular(x, x)
    run_l = linear(x, x)

    print(f"N = {N}, K = {K}, fs = {FS:.0f} Hz; the generator's pink noise (16 Voss-McCartney rows and a white one) "
          f"through the stand-in low-pass")
    print(f"{'lag':>6} {'noise itself':>13} {'circ exact':>11} {'circ run':>9} {'lin exact':>10} {'lin run':>9}")
    for t in (0, 1, 2, 4, 16, 64, 128, 256, 512, 768, 1024, 1536, 2048, 3072, 4096, 6144, 8000):
        c_ex = f"{cir[t]:11.4f}" if t <= N // 4 else f"{'':>11}"
        c_run = f"{at(run_c, t):9.4f}" if t <= N // 4 else f"{'':>9}"
        print(f"{t:6d} {rho_true[t]:13.4f} {c_ex} {c_run} {lin[t]:10.4f} {at(run_l, t):9.4f}")
    zc = int(np.argmax(cir < 0))
    zl = int(np.argmax(lin < 0))
    print(f"circular exact: first negative at lag {zc} ({1e3 * zc / FS:.1f} ms); least {cir.min():+.4f} at lag "
          f"{int(cir.argmin())} ({1e3 * cir.argmin() / FS:.1f} ms)")
    print(f"linear exact: first negative at lag {zl} ({1e3 * zl / FS:.1f} ms); least {lin[:N - 1].min():+.4f} at lag "
          f"{int(lin[:N - 1].argmin())} ({1e3 * lin[:N - 1].argmin() / FS:.1f} ms)")
    print(f"the noise itself: least over lags up to N: {rho_true[:N].min():+.4f}")
    rc = np.array([at(run_c, t) for t in range(N // 4 + 1)])
    print(f"circular run: share negative over lags 0..N/4: {np.mean(rc < 0):.2f}; least {rc.min():+.4f}")
    print("expected estimates below the noise's own at every lag from 1: circular "
          f"{bool(np.all(cir[1:] < rho_true[1:N // 4 + 1]))}, linear {bool(np.all(lin[1:] < rho_true[1:N]))}")
    # Eq. 533 on one record: the raw sums of the mean-removed record over all its lags add to 0
    y = x[:N] - x[:N].mean()
    raw = np.correlate(y, y, mode="full")
    print(f"one record: sum of the raw sums over all lags / the lag-0 sum = {raw.sum() / raw[N - 1]:.2e}")

    if "--scaling" in sys.argv[1:]:
        scaling()

    if "--figure" in sys.argv[1:]:
        figure(rho_true, cir, lin, run_c, run_l)


def scaling():
    """The expected estimates' negative region for three record lengths: where it starts and how deep it is, as a
    fraction of the record. Sets this module's N for each and puts it back."""
    global N
    keep = N
    print("record length: circular first negative / N, value at N/4; linear first negative / N, least, its lag / N")
    for n in (2048, 8192, 32768):
        N = n
        L = n + 8
        R = pink_R(L)
        cir = exact_circular(R, L)
        lin = exact_linear(R, L)[: n - 1]
        zc = int(np.argmax(cir < 0))
        zl = int(np.argmax(lin < 0))
        print(f"N = {n:5d}: {zc / n:.3f}, {cir[-1]:+.4f}; {zl / n:.3f}, {lin.min():+.4f}, {lin.argmin() / n:.3f}")
    N = keep


def figure(rho_true, cir, lin, run_c, run_l):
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
    ms = 1e3 / FS
    fig = plt.figure(figsize=(7.0, 3.1), constrained_layout=True)
    axes = fig.subplots(1, 2)
    t4 = np.arange(N // 4 + 1)
    ax = axes[0]
    ax.axhline(0.0, color=COLORS["neutral"], linewidth=0.6)
    ax.plot(t4 * ms, rho_true[:N // 4 + 1], color=COLORS["neutral"], linewidth=1.2, linestyle=(0, (5, 2)),
            label="the noise's own correlation")
    ax.plot(t4 * ms, [at(run_c, int(t)) for t in t4], color=COLORS["primary"], linewidth=0.6, alpha=0.8,
            label="one run, 32 records")
    ax.plot(t4 * ms, cir, color=COLORS["warm_accent"], linewidth=1.5, label="expected estimate")
    ax.set_xlabel(r"Lag, $\tau$ (ms)")
    ax.set_ylabel(r"Correlation coefficient, $\rho(\tau)$")
    ax.set_xlim(0, N / 4 * ms)
    ax.set_ylim(-0.2, 1.05)
    ax.text(0.97, 0.97, "(a) circular, lags to $N/4$", transform=ax.transAxes, va="top", ha="right")
    ax = axes[1]
    tl = np.arange(N - 1)
    ax.axhline(0.0, color=COLORS["neutral"], linewidth=0.6)
    ax.plot(tl * ms, rho_true[:N - 1], color=COLORS["neutral"], linewidth=1.2, linestyle=(0, (5, 2)))
    ax.plot(tl * ms, [at(run_l, int(t)) for t in tl], color=COLORS["primary"], linewidth=0.6, alpha=0.8)
    ax.plot(tl * ms, lin[:N - 1], color=COLORS["warm_accent"], linewidth=1.5)
    ax.set_xlabel(r"Lag, $\tau$ (ms)")
    ax.set_ylabel(r"Correlation coefficient, $\rho(\tau)$")
    ax.set_xlim(0, N * ms)
    ax.set_ylim(-0.2, 1.05)
    ax.text(0.97, 0.97, "(b) linear, lags to $N-1$", transform=ax.transAxes, va="top", ha="right")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=3)
    root = Path(__file__).resolve().parents[2]
    out = root / "figures" / "framework_corr_pink_lags.png"
    local = root / "research_records" / "correlation_audit" / "local"
    local.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=600)
    fig.savefig(local / "framework_corr_pink_lags.pdf")
    plt.close(fig)
    print("figure:", out.name)


if __name__ == "__main__":
    main()
