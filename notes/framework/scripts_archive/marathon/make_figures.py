"""The figures of framework_plan.md, Section 41.5, from the three-hour run's numbers (data/analysis.npz, written by
marathon.py analyse on the Linux test machine): the tone's block-to-block phase departures, the programs' memory and
the input's packet times against the card's clock. Writes notes/framework/figures/framework_marathon_*.{png,pdf}.

    python make_figures.py"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
LW = 1.5
HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "figures"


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


def create_figure_with_notes(panel_size=1.9, axes_size=(4.2, 3.24)):
    w, h = axes_size
    fig = plt.figure(figsize=(w + panel_size, h), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[w, panel_size])
    notes_ax.axis("off")
    return fig, ax, notes_ax


def add_notes(ax, notes_ax, lines=()):
    style = dict(ha="left", va="top", linespacing=1.5)
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    if lines:
        notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10),
                          textcoords="offset points", **style)


def export(fig, stem):
    fig.savefig(OUT / f"{stem}.png", dpi=600)
    fig.savefig(OUT / f"{stem}.pdf")
    plt.close(fig)


def main():
    configure_plot_style()
    d = np.load(HERE / "data" / "analysis.npz")

    # 1. The tone's phase: each block-to-block difference's departure from the median, against the thresholds
    dev = d["tone_dev"]
    t = (np.arange(len(dev)) + 1) / 3600.0  # the later block's start, hours
    floor = 1e-16
    fig, ax, nax = create_figure_with_notes()
    ax.plot(t, np.maximum(dev, floor), ".", markersize=1.0, color=COLORS["primary"],
            label="Departure of each second's\nphase difference")
    ax.axhline(2 * np.pi * 997 / 48000, color=COLORS["warm_accent"], linewidth=LW, linestyle=(0, (5, 2)),
               label="One frame lost or repeated (Eq. 133)")
    ax.axhline(0.01, color=COLORS["neutral"], linewidth=LW, linestyle=(0, (5, 2)), label="Pass threshold")
    ax.set_yscale("log")
    ax.set_ylim(1e-17, 1.0)
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(0, 3)
    ax.set_xlabel(r"Time into the recording, $t$ (h)")
    ax.set_ylabel(r"Phase departure, $|\Delta\hat\varphi_m - \mathrm{median}|$ (rad)")
    zeros = int(np.count_nonzero(dev == 0))
    add_notes(ax, nax, ["Output 1: 997 Hz at $-60$ dBFS,", "10 800 blocks of 1 s",
                        f"Largest departure {dev.max():.1e}".replace("e-", r" $\times 10^{-").replace(
                            "e+", r" $\times 10^{") + "}$ rad",
                        f"{zeros} differences exactly 0,", r"drawn at $10^{-16}$"])
    export(fig, "framework_marathon_phase")

    # 2. Memory: the change of each program's resident memory from its value at the tenth minute
    el = d["watch_elapsed"] / 3600.0
    fig, ax, nax = create_figure_with_notes()
    notes = []
    for name, color in (("engine", COLORS["primary"]), ("gateway", COLORS["warm_accent"]),
                        ("recorder", COLORS["cool_accent"])):
        rss = d[f"{name}_rss"]
        ok = ~np.isnan(rss)
        ref = rss[ok & (d["watch_elapsed"] >= 600)][0]
        ax.plot(el[ok], rss[ok] - ref, color=color, linewidth=LW, label=f"The {name}")
        notes.append(f"{name.capitalize()}: {ref:.1f} MB at 10 min")
    ax.axvline(600 / 3600.0, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)))
    ax.set_xlim(0, 3.05)
    ax.set_ylim(-1.0, 1.0)
    ax.set_xlabel(r"Time into the recording, $t$ (h)")
    ax.set_ylabel("Resident memory less its value at 10 min (MB)")
    add_notes(ax, nax, notes + ["Pass: growth below 5 MB", "Sampled every 30 s;", "the start-up's rise in the first",
                                "two minutes lies below the axis"])
    export(fig, "framework_marathon_memory")

    # 3. The input's packets against the card's clock: arrival time less the straight line through them
    ct = d["clock_t"] / 3600.0
    res = d["clock_resid"] * 1e3
    fig, ax, nax = create_figure_with_notes()
    ax.plot(ct, res, ".", markersize=1.0, color=COLORS["primary"], label="Packet arrival less the line")
    ax.axhline(0.0, color=COLORS["neutral"], linewidth=0.8, linestyle=(0, (5, 2)))
    ax.set_xlim(0, 3)
    ax.set_xlabel(r"Time into the recording, $t$ (h)")
    ax.set_ylabel("Arrival time less the straight line (ms)")
    add_notes(ax, nax, [f"Card's rate {float(d['clock_ppm']):+.2f} ppm", "against the machine's clock",
                        f"rms {res.std():.2f} ms, largest {np.abs(res).max():.2f} ms",
                        "Kinks 2048 s apart: the time",
                        "service steering the machine's", "clock at each of its polls",
                        "Every 257th packet drawn"])
    export(fig, "framework_marathon_clock")
    print("written to", OUT)


if __name__ == "__main__":
    main()
