"""Figure 428 of plan Section 145: the autocorrelation of one input and the correlation of a pair, each by the two
estimators the section compares, on a made-up pair of inputs, computed in numpy with the engine's definitions:

  - circular and windowed, as the main page's correlation now (Eq. 190 with Hann transforms, normalised by the mean
    windowed segment energies and divided by Hann's circular autocorrelation clamped at 1e-3, `welch_correlation` in
    engine/src/spectrum.cpp; lags -N/4..N/4, the page's search within 0.7 N/4);
  - linear, zero-padded, unwindowed and unbiased (Eq. 527): each record padded to 2N, the products averaged, the inverse
    transform divided by N - |tau| and by the square root of the two zero-lag values; lags -(N-1)..N-1.

The pair: input a holds low-passed noise (first-order recursion, pole 0.9, unit variance) and a sine of 250 Hz and
amplitude 1; input b holds input a 480 frames (10 ms) later plus white noise of input a's power. 48 kHz, N = 4096,
40 records at 50 % overlap. Prints the peaks the caption quotes. PNG to ../../figures/ at 600 dpi, PDF to
../../research_records/correlation_page/local/.

Run:  python fig_correlation_estimators.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIGURES = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "correlation_page" / "local"
NAME = "framework_corr_page_estimators"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "highlight": "#EED671",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
HIGHLIGHT_ALPHA = 0.24
LW = 1.5

FS, N, M, D, F_SINE = 48000.0, 4096, 40, 480, 250.0


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def make_pair(rng):
    hop = N // 2
    length = hop * (M + 1) + D
    white = rng.standard_normal(length + 2000)
    lp = np.empty_like(white)
    acc = 0.0
    for i, v in enumerate(white):  # first-order recursion, pole 0.9
        acc = 0.9 * acc + v
        lp[i] = acc
    lp = lp[2000:] / np.std(lp[2000:])
    t = np.arange(length) / FS
    a = lp + np.sin(2 * np.pi * F_SINE * t)
    b = np.empty_like(a)
    b[D:] = a[:-D]
    b[:D] = 0.0
    b = b + np.std(a) * rng.standard_normal(length)
    return a[D:], b[D:]  # both full from here: b holds a delayed by D frames


def records(x):
    hop = N // 2
    return np.stack([x[j * hop:j * hop + N] for j in range(M)])


def circular(a, b):
    """The engine's plain correlation: Hann transforms, G averaged, lags -N/4..N/4 (Eq. 190)."""
    n = np.arange(N)
    w = 0.5 - 0.5 * np.cos(2 * np.pi * n / N)  # the engine's periodic Hann
    ra, rb = records(a) * w, records(b) * w
    xa, xb = np.fft.rfft(ra, axis=1), np.fft.rfft(rb, axis=1)
    g = np.mean(np.conj(xa) * xb, axis=0)
    pa, pb = np.mean(np.sum(ra * ra, axis=1)), np.mean(np.sum(rb * rb, axis=1))
    corr = np.fft.irfft(g, N)  # sum_n wa[n] wb[n + tau], circular
    cw = np.array([np.sum(w * np.roll(w, -t)) for t in range(N)]) / np.sum(w * w)
    rho = corr / np.maximum(cw, 1e-3) / np.sqrt(pa * pb)
    lags = np.arange(-N // 4, N // 4 + 1)
    return lags, rho[lags % N]


def linear(a, b):
    """Eq. 527: unwindowed records zero-padded to 2N, unbiased, lags -(N-1)..N-1."""
    ra, rb = records(a), records(b)
    xa, xb = np.fft.rfft(ra, 2 * N, axis=1), np.fft.rfft(rb, 2 * N, axis=1)
    r_ab = np.fft.irfft(np.mean(np.conj(xa) * xb, axis=0), 2 * N)
    r_aa0 = np.mean(np.sum(ra * ra, axis=1)) / N
    r_bb0 = np.mean(np.sum(rb * rb, axis=1)) / N
    lags = np.arange(-(N - 1), N)
    r = r_ab[lags % (2 * N)] / (N - np.abs(lags))
    return lags, r / np.sqrt(r_aa0 * r_bb0)


def main():
    rng = np.random.default_rng(145)
    a, b = make_pair(rng)
    limit_ms = 1e3 * 0.7 * N / 4 / FS
    quarter_ms = 1e3 * (N / 4) / FS
    lc, auto_c = circular(a, a)
    ll, auto_l = linear(a, a)
    _, cross_c = circular(a, b)
    _, cross_l = linear(a, b)
    # the values the caption quotes
    in_lim = np.abs(lc) <= 0.7 * N / 4
    ic = np.argmax(np.where(in_lim, cross_c, -np.inf))
    il = np.argmax(cross_l)
    print(f"cross-correlation peak: circular at {lc[ic]} frames ({1e3 * lc[ic] / FS:.2f} ms), {cross_c[ic]:.3f}; "
          f"linear at {ll[il]} frames, {cross_l[il]:.3f}; expected 480 frames, 1/sqrt(2) = {1 / np.sqrt(2):.3f}")
    period = int(round(FS / F_SINE))
    for name, lags, r in (("circular", lc, auto_c), ("linear", ll, auto_l)):
        at = {t: r[np.searchsorted(lags, t)] for t in (0, period, 2 * period)}
        print(f"autocorrelation, {name}: rho(0) = {at[0]:.3f}, rho({period}) = {at[period]:.3f}, "
              f"rho({2 * period}) = {at[2 * period]:.3f}; expected at the sine's period (0.9^192 + 1/2) / (3/2) = "
              f"{(0.9 ** period + 0.5) / 1.5:.3f}")
    far = (np.abs(ll) > 3000)
    print(f"linear estimate beyond 3000 frames: rms {np.sqrt(np.mean((cross_l[far]) ** 2)):.3f} (the sine's "
          f"oscillation and the noise); within 0..500 frames the noise-only error is smaller")

    configure_plot_style()
    fig = plt.figure(figsize=(7.0, 2.95), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, height_ratios=[2.35, 0.38])
    ax1, ax2 = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1])
    notes = fig.add_subplot(grid[1, :])
    notes.axis("off")
    ms = lambda lags: 1e3 * lags / FS  # noqa: E731
    span = 40.0
    for ax in (ax1, ax2):
        ax.axvspan(limit_ms, quarter_ms, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0,
                   label="_nolegend_", zorder=0)
        ax.axvspan(-quarter_ms, -limit_ms, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0,
                   label="_nolegend_", zorder=0)
    ax1.plot(ms(ll), auto_l, color=COLORS["neutral"], linewidth=LW, linestyle=(0, (5, 2)),
             label="Linear, zero-padded, unbiased (Eq. 527)")
    ax1.plot(ms(lc), auto_c, color=COLORS["primary"], linewidth=LW, label="Circular, Hann, as now (Eq. 190)")
    ax1.set_xlim(0, span)
    ax1.set_xlabel(r"Lag, $\tau$ (ms)")
    ax1.set_ylabel(r"Autocorrelation of input $a$, $\rho_{aa}$")
    ax2.plot(ms(ll), cross_l, color=COLORS["neutral"], linewidth=LW, linestyle=(0, (5, 2)))
    ax2.plot(ms(lc), cross_c, color=COLORS["primary"], linewidth=LW)
    ax2.set_xlim(-span, span)
    ax2.set_xlabel(r"Lag, $\tau$ (ms)")
    ax2.set_ylabel(r"Correlation of $b$ with $a$, $\rho_{ab}$")
    for ax in (ax1, ax2):
        ax.set_ylim(-0.6, 1.05)
    handles, labels = ax1.get_legend_handles_labels()
    leg = notes.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0, ncol=1)
    notes.annotate("Shaded: the circular form's lags beyond 0.7 N/4, which the page does not search.\n"
                   r"$N = 4096$ at 48 kHz, 40 records at 50 % overlap; $b$ is $a$ 10 ms later plus noise.",
                   xy=(1.0, 1.0), xycoords=leg, xytext=(14, 0), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    FIGURES.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / f"{NAME}.png", dpi=600)
    fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(fig)
    print(f"written {NAME}.png")


if __name__ == "__main__":
    main()
