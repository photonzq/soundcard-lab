"""Figure 381 of plan Section 126, framework_pulse_shapes: the engine's band-limited pulse above its baseline for widths
of 0.5, 1, 2 and 10 frames, H(t) - H(t - w) with the edge kernel of engine/src/generator.cpp (pulse_edges.py), as a
share of the step 2A between the pulse's levels, against time in frames from the rising edge. The PNG to
../../figures/, the PDF to ../../research_records/pulse_check/local/ (git-ignored). No arguments.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "pulse_check" / "local"
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "purple_accent": "#6B5B95",
          "neutral": "#4D4D4D", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}

KFC, BETA, KZ, O = 0.45, 14.5, 48, 512


def step_table():
    t = np.arange(-KZ * O, KZ * O + 1) / O
    h = 2 * KFC * np.sinc(2 * KFC * t) * np.i0(BETA * np.sqrt(np.clip(1 - (t / KZ) ** 2, 0, None))) / np.i0(BETA)
    h /= np.trapezoid(h, t)
    H = np.concatenate([[0.0], np.cumsum((h[1:] + h[:-1]) / 2) / O])
    return t, H


def H_at(t, tt, HH):
    return np.interp(t, tt, HH, left=0.0, right=1.0)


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
    tt, HH = step_table()
    t = np.linspace(-8, 18, 5201)
    fig = plt.figure(figsize=(4.2 + 1.6, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 1.6])
    nax.axis("off")
    for w, c in zip((0.5, 1.0, 2.0, 10.0), ("primary", "warm_accent", "cool_accent", "purple_accent")):
        ax.plot(t, H_at(t, tt, HH) - H_at(t - w, tt, HH), color=COLORS[c], linewidth=1.5,
                label=f"$w$ = {w:g} frame" + ("" if w == 1 else "s"))
    n = np.arange(-8, 19)
    ax.plot(n, H_at(n, tt, HH) - H_at(n - 1.0, tt, HH), "o", markersize=3, color=COLORS["warm_accent"],
            markerfacecolor="white", label="$w$ = 1 frame, the samples")
    ax.axhline(1.0, color=COLORS["neutral"], linewidth=0.8, linestyle=(0, (5, 2)), label="Step between the levels")
    ax.set_xlim(-8, 18)
    ax.set_xlabel(r"Time from the rising edge, $t$ (frames)")
    ax.set_ylabel(r"Pulse above its baseline ($2A$ = 1)")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("Edge kernel: windowed sinc,\ncutoff 0.45 $f_s$, Kaiser\n$\\beta$ = 14.5, 48 frames each side",
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_pulse_shapes.png", dpi=600)
    fig.savefig(LOCAL / "framework_pulse_shapes.pdf")
    plt.close(fig)
    print("wrote framework_pulse_shapes")


if __name__ == "__main__":
    main()
