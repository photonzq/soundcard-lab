"""Figure 472 of framework_plan.md, Section 160: the pass-through's latency from input jack to output jack when the
engine runs on the E2x2's ASIO driver, T_pass = D/f_s + T_m (Eq. 556), against the buffer's length, with D from the
driver's two rules in time (Eq. 557; Section 110.16), for the margins of 2 ms (today's default), 0.5 ms (the least the
Generator page offers) and 0 (Section 160.3). The buffer sizes the driver offers, powers of two from 32 frames, are
marked once on the curve without margin, since a size at 48 kHz has the length of the 192 kHz size four times as many
frames long and the rules depend on the length only; the analog loop measured at 256 frames and 192 kHz (Section
110.17) is marked with a star.

The rules and the constants are asio_passthrough/asio_pass_numbers.py's, which cites their sources. The plot follows
the plotting note (Arial, the palette, 1.5 pt curves, a 600 dpi PNG and a PDF).

Run:  python fig_passthrough_asio.py
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FixedFormatter, NullLocator

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "asio_passthrough"))
import asio_pass_numbers as nums  # noqa: E402

OUT = HERE.parent / "figures" / "framework_passthrough_asio"
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "neutral": "#4D4D4D",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
        "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True,
        "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
        "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def d_ms(b_ms):
    """The driver's round trip in ms for a buffer of b_ms (Eq. 557), from the rules in frames at any rate."""
    fs = 192_000
    l_in, l_out = nums.latencies(fs, b_ms * fs / 1000.0)
    return 1000.0 * (l_in + l_out) / fs


def main():
    configure_plot_style()
    fig, ax = plt.subplots(figsize=(4.2, 3.24), constrained_layout=True)
    knee = nums.OUT_KNEE_MS
    for m, color, style, label in ((2.0, COLORS["warm_accent"], (0, (5, 2)), r"$T_m = 2$ ms (the default)"),
                                   (0.5, COLORS["cool_accent"], (0, (5, 2)), r"$T_m = 0.5$ ms (the least offered)"),
                                   (0.0, COLORS["primary"], "-", r"$T_m = 0$ (Section 160.3)")):
        # two pieces, so that the step of the output latency at the knee is drawn as a step
        for lo, hi, lab in ((0.15, knee, label), (knee * (1 + 1e-9), 12.0, None)):
            b = np.geomspace(lo, hi, 200)
            ax.plot(b, [d_ms(x) + m for x in b], color=color, linewidth=1.5, linestyle=style, label=lab)
    # the sizes offered: powers of two from 32 frames; at 48 kHz they fall on the 192 kHz sizes of four times as many
    # frames (the rules depend on the buffer's length in time only), so one set of markers serves both rates
    b = [1000.0 * n / 192_000 for n in (32, 64, 128, 256, 512, 1024, 2048)]
    ax.plot(b, [d_ms(x) for x in b], "s", markersize=3.5, markerfacecolor="white", markeredgecolor=COLORS["neutral"],
            markeredgewidth=0.9, linestyle="none", label="Sizes offered (powers of two)", zorder=4)
    a_ms = 1000.0 * nums.ANALOG_256_192 / 192_000
    ax.plot([1000.0 * 256 / 192_000], [a_ms], "*", markersize=7, color=COLORS["neutral"], zorder=5,
            label="Measured analog loop, 256 frames at 192 kHz")
    ax.set_xscale("log")
    ax.set_xlim(0.15, 12.0)
    ax.set_ylim(0.0, 30.0)
    ticks = [0.2, 0.5, 1, 2, 5, 10]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FixedFormatter(["0.2", "0.5", "1", "2", "5", "10"]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.set_xlabel(r"ASIO buffer, $N/f_s$ (ms)")
    ax.set_ylabel(r"Pass-through latency, $T_\mathrm{pass}$ (ms)")
    ax.legend(loc="upper left", handlelength=2.6)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", OUT.name, "; T_pass at 0.167 ms buffer, T_m = 0:", f"{d_ms(1000 * 32 / 192_000):.3f} ms")


if __name__ == "__main__":
    main()
