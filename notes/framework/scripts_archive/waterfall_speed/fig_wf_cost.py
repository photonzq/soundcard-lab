"""Figure 439 of plan Section 150, framework_wf_cost: the 3D waterfall window's drawing time on the renderer's main
thread, in ms of each second, against the picture's size in device pixels: by Eq. 536 with the coefficients of Table
181's four runs (wf_cost_model.py), a band from the fastest to the slowest run for Table 181's 23.4 slices a second with
a frame for each and for the spectrogram's defaults at 48 kHz, 93.75 slices and 30 frames a second; Table 181's own four
runs as points at its picture; at the defaults, from the parts that wf_shift_bench.py measured at two pictures (Table
356), the code before case F (Eq. 536), as built with F (Eq. 537 with e = 1) and with case A besides (e = 0), as
points; one whole thread as a line. Software drawing, as measured; a browser that draws its canvases on a graphics
processor was not measured. The PNG to ../../figures/, the PDF to ../../research_records/waterfall_speed/local/. No
arguments.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

import wf_cost_model as wm

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_speed" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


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


def main():
    configure_plot_style()
    width, height, panel = 4.0, 3.0, 2.2
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    A = np.logspace(np.log10(3e5), np.log10(1e7), 200)
    styles = [(wm.CASES[0], COLORS["primary"], "Table 181's 23.4 slices/s, Eq. 536"),
              (wm.CASES[1], COLORS["warm_accent"], "Defaults, 93.75 slices/s, Eq. 536")]
    for (_, r, m, f), col, label in styles:
        lo = np.array([wm.span(a, r, f)[0] for a in A])
        hi = np.array([wm.span(a, r, f)[1] for a in A])
        ax.fill_between(A / 1e6, lo, hi, color=col, alpha=0.25, linewidth=0, label=label)
        ax.plot(A / 1e6, lo, color=col, linewidth=1.0)
        ax.plot(A / 1e6, hi, color=col, linewidth=1.0)
    meas = [wm.RATE_CHECK * (s + f) for s, f in zip(wm.T_SLICE, wm.T_FRAME)]
    ax.plot([wm.A0 / 1e6] * len(meas), meas, "o", markersize=4, color=COLORS["primary"], markerfacecolor="white",
            label="Table 181's four runs")
    sizes = sorted(wm.BENCH)
    got = [wm.measured(a, wm.R_DEF, wm.M_DEF, wm.F_DEF) for a in sizes]
    x = np.array(sizes) / 1e6
    ax.plot(x, [g["before"] for g in got], "s", markersize=4, color=COLORS["warm_accent"], markerfacecolor="white",
            label="Defaults, before F (bench)")
    ax.plot(x, [g["F"] for g in got], "s", markersize=4, color=COLORS["warm_accent"],
            label="Defaults, F as built (bench)")
    ax.plot(x, [g["AF"] for g in got], "D", markersize=4, color=COLORS["cool_accent"],
            label="Defaults, F and case A (bench parts)")
    ax.axhline(1000.0, color=COLORS["neutral"], linewidth=1.5, linestyle=(0, (1, 1.5)), label="One whole thread")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(0.3, 10)
    ax.set_ylim(10, 1e4)
    ax.set_xlabel(r"Picture, $A$ (million device pixels)")
    ax.set_ylabel(r"Main thread's drawing time, $C$ (ms/s)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    lines = ["Bands over Table 181's", "four runs; points from", "wf_shift_bench.py's parts",
             "(Table 356), Eq. 537.", "Software drawing."]
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_wf_cost"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


if __name__ == "__main__":
    main()
