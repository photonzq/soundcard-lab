"""Figure 382 of plan Section 126.6, framework_pulse_noncommensurate: the samples of twelve periods of the engine's
one-frame pulse at 997 Hz (48.144 frames a period), each plotted against the time from its own period's rising edge,
on the continuous band-limited pulse of the Fourier-series model (pulse_noncommensurate.py, Eq. 494); and the two
samples of the second period at 1000 Hz, where an edge falls on a frame, off the curve by a full step. The PNG to
../../figures/, the PDF to ../../research_records/pulse_check/local/ (git-ignored). No arguments.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import pulse_noncommensurate as pn  # noqa: E402  (engine_pulse, fourier_pulse, TWO64, FS)

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "pulse_check" / "local"
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "neutral": "#4D4D4D", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}


def main():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})
    n = np.arange(0, 14 * 49)
    x, period, d, step = pn.engine_pulse(997.0, n)
    f_true = step / pn.TWO64 * pn.FS
    tc = np.linspace(-6, 8, 2801)
    kmax = int(1.0 / (f_true / pn.FS)) + 1
    curve = pn.fourier_pulse(f_true, d, tc, kmax)
    fig = plt.figure(figsize=(4.2 + 1.9, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 1.9])
    nax.axis("off")
    ax.plot(tc, curve, color=COLORS["neutral"], linewidth=1.5, label="Band-limited pulse, Eq. 494")
    first = True
    for p in range(1, 13):
        te = p * period
        sel = (n >= te - 6) & (n <= te + 8)
        ax.plot(n[sel] - te, x[sel], "o", markersize=3.5, color=COLORS["primary"], markerfacecolor="white",
                label="997 Hz, twelve periods' samples" if first else "_nolegend_")
        first = False
    x1, period1, _, _ = pn.engine_pulse(1000.0, np.arange(0, 100))
    m = np.arange(47, 51)
    ax.plot(m - 48, x1[m], "x", markersize=6, markeredgewidth=1.5, color=COLORS["warm_accent"],
            label="1000 Hz, second period")
    ax.set_xlim(-6, 8)
    ax.set_xlabel(r"Time from the period's rising edge, $t - t_e$ (frames)")
    ax.set_ylabel(r"Output (FS), $A$ = 0.5")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("Pulse one frame wide;\nthe 997 Hz samples, each period\nat another offset, fall on one\n"
                 "curve; at 1000 Hz the edge on\nframe 48 puts two samples a\nfull step off it",
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_pulse_noncommensurate.png", dpi=600)
    fig.savefig(LOCAL / "framework_pulse_noncommensurate.pdf")
    plt.close(fig)
    print("wrote framework_pulse_noncommensurate")


if __name__ == "__main__":
    main()
