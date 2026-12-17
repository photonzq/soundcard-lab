"""Figure 231 and Table 211 of framework_plan.md, Section 89.3: the pilot's acceptance q >= 6 / sqrt(N) against the
former fixed q >= 0.02, with the largest correlation that unrelated noise reaches over the search's lags, against the
pilot's length T at 48 kHz and 192 kHz; and the table's numbers (printed).

The correlation of a pilot of N samples with unrelated white noise has a standard deviation of 1 / sqrt(N) at each lag
(Eq. 328); its largest magnitude over L lags is about sqrt(2 ln L) / sqrt(N) (Eq. 329). The search is taken as 0.6 s of
lags, the streams' buffering (about 0.1 s, assumed) plus the 0.5 s the engine adds. With a per-sample signal-to-noise
ratio b at the input, q = sqrt(b / (1 + b)) (Eq. 331), which reaches 6 / sqrt(N) at b = 36 / (N - 36) (Eq. 332).

The PNG goes to notes/framework/figures/ (the plan embeds it); the PDF, which the plotting guide also asks for, goes to
the git-ignored notes/framework/research_records/fra_align/local/.

Run:  python fig_align_threshold.py
"""
from math import erfc, log, log10, sqrt
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

FRAMEWORK = Path(__file__).resolve().parents[2]
PNG = FRAMEWORK / "figures" / "framework_fra_align_threshold.png"
PDF = FRAMEWORK / "research_records" / "fra_align" / "local" / "framework_fra_align_threshold.pdf"

K = 6.0              # the user's choice: kFraPilotSigmas (engine/src/fra_run.h)
FORMER = 0.02        # the former fixed limit (run_steps before Section 89)
SEARCH_S = 0.6       # lags searched, s (assumed: buffering about 0.1 s plus the engine's 0.5 s)
RATES = (48000, 192000)
LENGTHS = (0.35, 1.0, 3.0, 10.0)

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF", "annotation": "#767676"}


def tail(k):
    """P(Z > k) for a standard Gaussian Z."""
    return 0.5 * erfc(k / sqrt(2.0))


def table():
    print("| f_s | T (s) | N | 1/sqrt(N) | 6/sqrt(N) | 0.02 in sigmas | largest noise q | lags above 0.02 "
          "| false alarm at 6 sigma | b reached (dB) |")
    for fs in RATES:
        lags = SEARCH_S * fs
        for t in LENGTHS:
            n = t * fs
            sigma = 1.0 / sqrt(n)
            peak = sqrt(2.0 * log(lags)) * sigma
            above = lags * 2.0 * tail(FORMER / sigma)
            alarm = lags * 2.0 * tail(K)
            b = K * K / (n - K * K)
            print(f"| {fs / 1000:g} kHz | {t:g} | {n:.0f} | {sigma:.5f} | {K * sigma:.4f} | {FORMER / sigma:.2f} | "
                  f"{peak:.4f} | {above:.3g} | {alarm:.2e} | {10 * log10(b):.1f} |")
    print(f"sqrt(2 ln L): L = {SEARCH_S * 48000:.0f}: {sqrt(2 * log(SEARCH_S * 48000)):.3f}; "
          f"L = {SEARCH_S * 192000:.0f}: {sqrt(2 * log(SEARCH_S * 192000)):.3f}; 2 Q(6) = {2 * tail(K):.3e}")


def figure():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})
    width, height, panel = 4.2, 3.24, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[width, panel])
    notes.axis("off")
    t = np.logspace(-1, 1, 200)
    for fs, color in zip(RATES, (COLORS["primary"], COLORS["warm_accent"])):
        n = t * fs
        ax.plot(t, K / np.sqrt(n), color=color, linewidth=1.5, label=rf"$6/\sqrt{{N}}$, {fs // 1000} kHz")
        ax.plot(t, np.sqrt(2.0 * np.log(SEARCH_S * fs)) / np.sqrt(n), color=color, linewidth=1.5,
                linestyle=(0, (5, 2)), label=f"largest noise peak, {fs // 1000} kHz")
    ax.axhline(FORMER, color=COLORS["neutral"], linewidth=1.5, linestyle=":", label="former limit 0.02")
    for x in (0.35, 1.0):
        ax.axvline(x, color=COLORS["annotation"], linewidth=0.6, zorder=0)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.1, 10)
    ax.set_ylim(1e-3, 1e-1)
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel(r"Pilot length, $T$ (s)")
    ax.set_ylabel(r"Correlation at the peak, $q$")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join([
        r"$N = T f_s$ samples",
        r"noise peak: $\sqrt{2\ln L}\,/\sqrt{N}$,",
        r"$L = 0.6\ \mathrm{s} \times f_s$ lags",
        "grey lines: 0.35 s (a run's own",
        "pilot) and 1 s (Align time default)",
    ]), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
        linespacing=1.5)
    PNG.parent.mkdir(parents=True, exist_ok=True)
    PDF.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(PNG, dpi=600)
    fig.savefig(PDF)
    plt.close(fig)
    print(PNG)


if __name__ == "__main__":
    table()
    figure()
