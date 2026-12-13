"""Figure 169 of the plan (framework_plan.md, Section 69): the two-packet slip caught on the E2x2 at 192 kHz. Top, the
samples of input 3 (the device's digital loop of output 3) around the run of 48 exact zeros; bottom, the phase of each
whole cycle of the 1 kHz tone on inputs 1, 2 and 3 from 2 s before to 2 s after it, which steps by -pi/2 rad (48
frames) and stays there. Data: slip_window.npz written by slip_extract.py from the probe recording. The plot follows the
plotting note (Arial, the palette, notes outside the axes, 600 dpi PNG and PDF).

    python fig_slip.py <slip_window.npz>"""
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
HIGHLIGHT_ALPHA = 0.24
LW = 1.5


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


def main():
    configure_plot_style()
    z = np.load(sys.argv[1])
    rate, run0, runn = float(z["rate"]), int(z["run_start"]), int(z["run_len"])
    s = z["samples"]
    t_ms = (np.arange(len(s)) + int(z["samples_first"]) - run0) / rate * 1e3
    ph = z["phases"]
    tc = (np.arange(ph.shape[1]) * int(z["cycle_frames"]) + int(z["cycle_first"]) - run0) / rate
    fig = plt.figure(figsize=(4.2 + 2.0, 2 * 1.9), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[4.2, 2.0])
    a1, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    nax = fig.add_subplot(gs[:, 1])
    nax.axis("off")
    gap = (0.0, runn / rate * 1e3)
    a1.axvspan(*gap, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    h3, = a1.plot(t_ms, s[:, 1], color=COLORS["primary"], lw=LW, label="Input 3, the digital loop")
    a1.set_xlim(-2.0, 2.0)
    a1.set_xlabel("Time from the start of the zeros (ms)")
    a1.set_ylabel("Sample (FS)")
    a2.axvspan(0.0, runn / rate, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    p3, = a2.plot(tc, ph[2], color=COLORS["primary"], lw=LW, label="Input 3, the digital loop")
    p1, = a2.plot(tc, ph[0], color=COLORS["warm_accent"], lw=LW, ls=(0, (5, 2)), label="Input 1, the analog loop")
    a2.axhline(-math.pi / 2, color=COLORS["annotation"], lw=0.8, ls=":", zorder=0)
    a2.set_xlim(tc[0], tc[-1])
    a2.set_ylim(-1.9, 0.3)
    a2.set_xlabel("Time from the start of the zeros (s)")
    a2.set_ylabel("Phase of each cycle (rad)")
    span = plt.Rectangle((0, 0), 1, 1, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0)
    ref, = a2.plot([], [], color=COLORS["annotation"], lw=0.8, ls=":")
    leg = nax.legend([h3, p1, span, ref], [h3.get_label(), p1.get_label(), f"The {runn} zero frames",
                                           r"$-\pi/2$ rad, a delay of 48 frames"],
                     loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    nax.annotate("\n".join(["Topping E2x2 at 192 kHz, exclusive;",
                            "1 kHz at $-10$ dBFS on outputs 1 and 3;",
                            "two USB packets of zeros, 23.3 s",
                            "after the capture started; the",
                            "output ring held a whole sine"]),
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_e2x2_slip.png", dpi=600)
    fig.savefig(FIG / "framework_e2x2_slip.pdf")
    plt.close(fig)
    print("wrote figures/framework_e2x2_slip.png and .pdf")


if __name__ == "__main__":
    main()
