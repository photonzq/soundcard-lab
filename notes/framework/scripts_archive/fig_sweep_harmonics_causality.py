"""Figure 287 of framework_plan.md, Section 102: the page's default synchronised sweep and its harmonics in the
time-frequency plane, to show why each harmonic's response lands L ln k ahead of the linear response without the
device answering before its input.

The sweep's frequency is f(t) = f1 exp(t/L) (Eq. 164); the device's k-th harmonic, made at the time t, has the
frequency k f(t), and the sweep itself plays that frequency only at t + L ln k (Eq. 409). The dots mark what the
device sends out at the moment the sweep plays 1 kHz; each arrow runs from a harmonic's dot to the time the sweep
plays the same frequency, the delay L ln k by which the deconvolution files that harmonic ahead (Eq. 410).

Constants:
  F1, F2, T_PLAYED  the FRA page's default sweep, 2 s from 100 Hz to 10 kHz (framework_plan.md, Section 46, the
                    paragraph after Figure 128).
  L                 the rate constant, round(f1 T / ln(f2/f1)) / f1 = 43/100 s (Eq. 164; gateway/src/sweep_harmonics.cpp,
                    sweep_rate_constant).
  F_MARK            1 kHz, the moment chosen for the dots: any frequency of the band would do, the arrows' lengths
                    being the same at every one (Eq. 409).
  K                 the 2nd to the 5th harmonic, those the gateway reads (Eq. 167's K for this band).
The plot follows the plotting note (Arial, the palette, 1.5 pt curves, a 600 dpi PNG and a PDF).

Run:  python fig_sweep_harmonics_causality.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, NullFormatter, NullLocator

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "framework_sweepharm_timefreq"

COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "purple_accent": "#6B5B95",
          "teal_accent": "#3F7F82", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
HARMONIC_COLORS = [COLORS["warm_accent"], COLORS["cool_accent"], COLORS["purple_accent"], COLORS["teal_accent"]]

F1, F2, T_PLAYED = 100.0, 10_000.0, 2.0
L = max(1.0, round(F1 * T_PLAYED / np.log(F2 / F1))) / F1
F_MARK = 1000.0
K = 5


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


def main():
    configure_plot_style()
    t_end = L * np.log(F2 / F1)                    # the sweep's length from f1 to f2, 1.980 s
    t = np.linspace(0.0, t_end, 2000)
    f = F1 * np.exp(t / L)                          # Eq. (164): the sweep's frequency
    t_mark = L * np.log(F_MARK / F1)                # when the sweep plays 1 kHz, 0.990 s

    fig, ax = plt.subplots(figsize=(4.2, 3.24), constrained_layout=True)
    ax.plot(t, f / 1e3, color=COLORS["primary"], linewidth=1.5, label=r"Sweep, $f(t)=f_1e^{t/L}$")
    for k, color in zip(range(2, K + 1), HARMONIC_COLORS):
        ax.plot(t, k * f / 1e3, color=color, linewidth=1.5, linestyle=(0, (5, 2)), label=rf"Harmonic $k={k}$, ${k}f(t)$")
    ax.axvline(t_mark, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (1, 2)), zorder=0)
    ax.text(t_mark, 10.6, "the sweep\nplays 1 kHz", ha="center", va="bottom", color=COLORS["text"])
    ax.plot([t_mark], [F_MARK / 1e3], "o", markersize=4, color=COLORS["primary"], zorder=4)
    leads = []
    for k, color in zip(range(2, K + 1), HARMONIC_COLORS):
        lead = L * np.log(k)                        # Eq. (409): the sweep reaches k f only L ln k later
        leads.append(lead)
        nu = k * F_MARK / 1e3
        ax.plot([t_mark], [nu], "o", markersize=4, color=color, zorder=4)
        ax.annotate("", xy=(t_mark + lead, nu), xytext=(t_mark, nu),
                    arrowprops=dict(arrowstyle="->", color=COLORS["annotation"], linewidth=0.8,
                                    shrinkA=3, shrinkB=0), zorder=3)
        # under the arrow's head, right of it: the sweep's line rises from the head, so the space below it is free
        ax.text(t_mark + lead + 0.03, nu * 0.97, f"{lead * 1e3:.0f} ms", ha="left", va="top", color=COLORS["text"])
    ax.set_yscale("log")
    ax.set_xlim(0.0, 2.05)
    ax.set_ylim(F1 / 1e3, F2 / 1e3)
    ticks = [0.1, 0.2, 0.5, 1, 2, 5, 10]
    ax.yaxis.set_major_locator(FixedLocator(ticks))
    ax.yaxis.set_major_formatter(plt.FixedFormatter(["0.1", "0.2", "0.5", "1", "2", "5", "10"]))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel(r"Time from the sweep's start, $t$ (s)")
    ax.set_ylabel(r"Frequency, $\nu$ (kHz)")
    ax.legend(loc="lower right", handlelength=2.6)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print(f"L = {L:.3f} s, sweep length {t_end:.3f} s, sweep at 1 kHz at {t_mark:.3f} s")
    print("leads L ln k (ms):", ", ".join(f"k={k}: {x * 1e3:.1f}" for k, x in zip(range(2, K + 1), leads)))
    print("saved", OUT.name)


if __name__ == "__main__":
    main()
