"""Figure of the plan's Section 44.3 (framework_plan.md): the signal-to-noise ratio that a sampling clock's rms
jitter allows for a full-scale sine, SNR = -20 log10(2 pi f sigma) (the plan's Eq. on jitter), against the sine's
frequency over the audio band, for rms jitter of 1 ns, 100 ps, 10 ps and 1 ps; with the ideal 16-bit and 24-bit
quantisation limits, 6.02 N + 1.76 dB, as references. Matplotlib style of python_plotting_guide_to_AI.md.
Run:  python fig_clock_jitter.py   (writes figures/framework_clock_jitter.png and .pdf)
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FuncFormatter

HERE = Path(__file__).resolve().parent
FIGURES = HERE.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "grey_accent": "#6F6F6F", "annotation": "#767676",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def hz_label(f, _pos=None):
    return f"{f / 1000:g} k" if f >= 1000 else f"{f:g}"


def main():
    configure_plot_style()
    f = np.logspace(np.log10(20.0), np.log10(20000.0), 400)
    width, height, panel = 4.2, 3.24, 1.9
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[width, panel])
    notes.axis("off")
    jitters = [(1e-9, "1 ns", COLORS["warm_accent"]), (100e-12, "100 ps", COLORS["primary"]),
               (10e-12, "10 ps", COLORS["cool_accent"]), (1e-12, "1 ps", COLORS["purple_accent"])]
    for sigma, label, colour in jitters:
        ax.plot(f, -20.0 * np.log10(2.0 * np.pi * f * sigma), color=colour, linewidth=1.5,
                label=rf"$\sigma_t$ = {label}")
    for bits, style in ((16, (0, (5, 2))), (24, ":")):
        level = 6.02 * bits + 1.76
        ax.axhline(level, color=COLORS["neutral"], linewidth=1.5, linestyle=style,
                   label=f"ideal {bits}-bit quantisation, {level:.0f} dB")
    ax.set_xscale("log")
    ax.set_xlim(20.0, 20000.0)
    ax.set_ylim(60.0, 180.0)
    ax.xaxis.set_major_locator(FixedLocator([20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000]))
    ax.xaxis.set_minor_locator(FixedLocator([]))
    ax.xaxis.set_major_formatter(FuncFormatter(hz_label))
    ax.set_xlabel(r"Frequency of the sine, $f$ (Hz)")
    ax.set_ylabel(r"SNR allowed by the clock's jitter (dB)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join([r"$\mathrm{SNR} = -20\,\log_{10}(2\pi f \sigma_t)$",
                              "a full-scale sine, random jitter",
                              "of rms value $\\sigma_t$ at the",
                              "converter's sampling instant"]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    FIGURES.mkdir(exist_ok=True)
    fig.savefig(FIGURES / "framework_clock_jitter.png", dpi=600)
    fig.savefig(FIGURES / "framework_clock_jitter.pdf")
    plt.close(fig)
    print("saved framework_clock_jitter")


if __name__ == "__main__":
    main()
