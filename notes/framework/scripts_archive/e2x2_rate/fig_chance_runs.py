"""Table 139 and Figure 172 of the plan (framework_plan.md, Section 71.4): how often an idle input gives a run of exact
zeros by chance, for a 16-bit and a 24-bit converter. Model: white, zero-mean Gaussian noise of standard deviation
sigma_a ahead of a rounding converter of step q (a sample is coded 0 when the noise lies within q/2 of zero), Eq. (256);
a run of L or more zeros starts after a non-zero sample at the rate fs (1 - p0) p0^L, Eq. (257) with L = 11 for the
check's "more than 10". A measured noise level N (dB below a full-scale sine, over the stream's whole band, unweighted,
the quantisation included) gives sigma/q by Eq. (258) and the analog part by Eq. (259). Prints the rows of Table 139
and draws Figure 172. The plot follows the plotting note (Arial, the palette, the legend outside the axes, 600 dpi PNG
and PDF). No argument.

Sources of the numbers:
- the step q = 2 V_FS / 2^B and the rounding noise q^2/12: plan Eq. (20), Section 21 (W. Kester, [A2], pp. 5-6);
- 110.4 dB: the Scarlett 2i2 4th Gen's noise, measured in loopback at 192 kHz, unweighted, 20 Hz to 20 kHz: plan
  Section 25, Table 46, row "Noise from 20 Hz to 20 kHz below full scale", and Eq. (48); reference [S2] (AV Watch,
  24 March 2025);
- the sample rates 48 and 192 kHz and the run lengths 11 and 48 are the check's (engine/src/ingest.h, kZeroRunFlag)
  and the cases of plan Table 137.

    python fig_chance_runs.py"""
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FuncFormatter, LogFormatterMathtext, LogLocator, NullFormatter

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
LW = 1.5
HOURS_A_YEAR = 365.25 * 24.0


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


def p_zero(xa):
    """Eq. (256): the probability that a sample is coded 0, the analog noise xa = sigma_a / q in steps."""
    return math.erf(0.5 / (math.sqrt(2.0) * xa))


def runs_per_hour(xa, fs, length):
    """Eq. (257) with the run's length L: runs of L or more zeros starting after a non-zero sample, per hour."""
    p0 = p_zero(xa)
    return 3600.0 * fs * (1.0 - p0) * p0 ** length


def steps(bits, n_db):
    """Eq. (258): the noise in steps, sigma/q, of a B-bit converter whose noise lies N dB below a full-scale sine."""
    return 2.0 ** bits / (2.0 * math.sqrt(2.0)) * 10.0 ** (-n_db / 20.0)


def analog_steps(x):
    """Eq. (259): the analog part of the noise in steps, the rounding's q^2/12 taken out."""
    return math.sqrt(x * x - 1.0 / 12.0)


def sci(v):
    """A rate as LaTeX scientific notation, or a plain number from 0.1 to 9999."""
    if 0.1 <= v < 1e4:
        return f"{v:.2g}" if v < 10 else f"{v:.0f}"
    e = int(math.floor(math.log10(v)))
    return f"${v / 10 ** e:.1f} \\times 10^{{{e}}}$"


ROWS = [  # converter, rate (Hz), N (dB), note
    (16, 48000.0, 81.0, ""), (16, 48000.0, 84.0, ""), (16, 48000.0, 87.0, ""), (16, 48000.0, 90.0, ""),
    (16, 48000.0, 92.0, ""),
    (24, 192000.0, 110.4, " (the Scarlett 2i2 4th Gen, measured [S2])"), (24, 192000.0, 120.0, ""),
    (24, 192000.0, 125.0, ""), (24, 192000.0, 130.0, ""),
]


def table():
    print("| Converter and rate | Noise below a full-scale sine, $N$ | $\\sigma/q$ (Eq. 258) | $\\sigma_a/q$ (Eq. 259) "
          "| $p_0$ (Eq. 256) | Runs of more than 10 zeros an hour (Eq. 257) | Runs of 48 zeros or more an hour |")
    print("|---|---|---|---|---|---|---|")
    for bits, fs, n_db, note in ROWS:
        x = steps(bits, n_db)
        xa = analog_steps(x)
        print(f"| {bits}-bit, {fs / 1000:.0f} kHz | {n_db:g} dB{note} | {x:.3g} | {xa:.3g} | {p_zero(xa):.3g} | "
              f"{sci(runs_per_hour(xa, fs, 11))} | {sci(runs_per_hour(xa, fs, 48))} |")
    print()
    for bits in (16, 24):
        n_floor = 10 * math.log10(1.5 * 2 ** (2 * bits))
        print(f"quantisation alone, {bits}-bit: N = {n_floor:.2f} dB, sigma/q = {steps(bits, n_floor):.4f} "
              f"(1/sqrt(12) = {1 / math.sqrt(12):.4f})")
    # the analog noise at which each curve crosses once a year
    for fs, length in ((48000.0, 11), (192000.0, 11), (48000.0, 48)):
        lo, hi = 0.3, 100.0
        for _ in range(200):
            mid = math.sqrt(lo * hi)
            if runs_per_hour(mid, fs, length) > 1.0 / HOURS_A_YEAR:
                lo = mid
            else:
                hi = mid
        print(f"once a year at {fs / 1000:.0f} kHz, runs of {length} or more: sigma_a/q = {lo:.3f}, "
              f"16-bit N = {20 * math.log10(2 ** 16 / (2 * math.sqrt(2)) / math.sqrt(lo * lo + 1 / 12)):.1f} dB, "
              f"24-bit N = {20 * math.log10(2 ** 24 / (2 * math.sqrt(2)) / math.sqrt(lo * lo + 1 / 12)):.1f} dB")
    p_peak = 11.0 / 12.0
    print(f"largest rate (p0 = 11/12): {48000 * (1 - p_peak) * p_peak ** 11:.0f} per second at 48 kHz")
    # the substitutions quoted in the text
    x = steps(16, 90.0)
    xa = analog_steps(x)
    p0 = p_zero(xa)
    print(f"16-bit, 90 dB: 2^16/(2 sqrt 2) = {2 ** 16 / (2 * math.sqrt(2)):.0f}, sigma/q = {x:.3f}, x^2 = {x * x:.3f}, "
          f"sigma_a/q = {xa:.3f}, erf argument {0.5 / (math.sqrt(2) * xa):.3f}, p0 = {p0:.3f}, "
          f"rate {48000 * (1 - p0) * p0 ** 11:.1f} per s")
    x = steps(24, 110.4)
    xa = analog_steps(x)
    p0 = p_zero(xa)
    print(f"24-bit, 110.4 dB: 2^24/(2 sqrt 2) = {2 ** 24 / (2 * math.sqrt(2)):.0f}, sigma/q = {x:.2f}, "
          f"erf argument {0.5 / (math.sqrt(2) * xa):.4f}, p0 = {p0:.4f}, rate {192000 * (1 - p0) * p0 ** 11:.2e} per s")
    # Eq. (260): an offset d of two steps at sigma_a = q
    d, xa = 2.0, 1.0
    p0d = 0.5 * (math.erf((0.5 - d) / (math.sqrt(2) * xa)) + math.erf((0.5 + d) / (math.sqrt(2) * xa)))
    p00 = p_zero(xa)
    print(f"offset 2 steps at sigma_a = q: erf({(0.5 - d) / math.sqrt(2):.3f}) = {math.erf((0.5 - d) / math.sqrt(2)):.3f}, "
          f"erf({(0.5 + d) / math.sqrt(2):.3f}) = {math.erf((0.5 + d) / math.sqrt(2)):.3f}, p0 = {p0d:.4f} "
          f"against {p00:.3f}; rate ratio {((1 - p0d) * p0d ** 11) / ((1 - p00) * p00 ** 11):.2e}")
    # a zero code from 0 to q instead of -q/2 to q/2, at sigma_a = q
    p0z = 0.5 * math.erf(1.0 / (math.sqrt(2) * xa))
    print(f"zero code 0..q at sigma_a = q: p0 = {p0z:.3f} against {p00:.3f}; rate ratio "
          f"{((1 - p0z) * p0z ** 11) / ((1 - p00) * p00 ** 11):.3f}")
    # a 1 kHz tone at -10 dBFS at 48 kHz: its change per sample at a zero crossing, in 16-bit steps
    slope = 2 * math.pi * 1000 * 10 ** (-10 / 20) / 48000
    print(f"tone slope: {slope:.4f} of full scale per sample = {slope / 2 ** -15:.0f} steps of 16 bits")


def figure():
    configure_plot_style()
    width, height, panel = 4.2, 3.24, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    xa = np.logspace(math.log10(0.5), math.log10(30.0), 600)
    curves = [(48000.0, 11, COLORS["primary"], "-", "48 kHz, more than 10 zeros"),
              (192000.0, 11, COLORS["warm_accent"], "-", "192 kHz, more than 10 zeros"),
              (48000.0, 48, COLORS["primary"], (0, (5, 2)), "48 kHz, 48 zeros or more")]
    for fs, length, color, style, label in curves:
        ax.plot(xa, [runs_per_hour(v, fs, length) for v in xa], color=color, linestyle=style, linewidth=LW,
                label=label)
    ax.axhline(1.0 / HOURS_A_YEAR, color=COLORS["neutral"], linestyle=(0, (1, 2)), linewidth=LW,
               label="Once a year")
    marks = [(16, 90.0, 48000.0, COLORS["primary"], "o", "16-bit, $N$ = 90 dB"),
             (16, 84.0, 48000.0, COLORS["primary"], "s", "16-bit, $N$ = 84 dB"),
             (24, 120.0, 192000.0, COLORS["warm_accent"], "^", "24-bit, $N$ = 120 dB"),
             (24, 110.4, 192000.0, COLORS["warm_accent"], "D", "24-bit, $N$ = 110.4 dB\n(Scarlett 2i2, measured)")]
    for bits, n_db, fs, color, marker, label in marks:
        v = analog_steps(steps(bits, n_db))
        ax.plot([v], [runs_per_hour(v, fs, 11)], linestyle="none", marker=marker, markersize=5,
                markerfacecolor="white", markeredgecolor=color, markeredgewidth=1.2, label=label)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.5, 30.0)
    ax.xaxis.set_major_locator(FixedLocator([0.5, 1.0, 2.0, 5.0, 10.0, 20.0]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_ylim(1e-12, 1e8)
    ax.yaxis.set_major_locator(LogLocator(base=10.0, numticks=12))
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_minor_locator(LogLocator(base=10.0, subs=(), numticks=12))
    ax.set_xlabel(r"Analog noise ahead of the rounding, $\sigma_a/q$ (steps)")
    ax.set_ylabel("Chance runs of zeros on an idle input (per hour)")
    notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                    borderaxespad=0.0, borderpad=0.0)
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / "framework_chance_runs.png", dpi=600)
    fig.savefig(FIG / "framework_chance_runs.pdf")
    plt.close(fig)
    print("wrote figures/framework_chance_runs.png and .pdf")


if __name__ == "__main__":
    table()
    figure()
