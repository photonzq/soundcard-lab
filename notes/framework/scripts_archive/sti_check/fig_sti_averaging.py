"""Figures 379 and 380 of plan Section 125, from the numbers sti_averaging_time.py writes (--json).
  Figure 379, framework_sti_level_spread: each octave level's standard deviation against the averaging time for a
    stationary noise (Eq. 489), with the Monte Carlo of the meter in three octaves.
  Figure 380, framework_sti_index_spread: the bound on the STI's standard deviation (Eq. 491) against the averaging
    time, for the speech-with-noise 1, 3 and 10 dB above the noise in every octave.
The PNGs to ../../figures/, the PDFs to ../../research_records/sti_averaging/local/ (git-ignored).
Run:  python fig_sti_averaging.py <numbers.json>
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.ticker import LogFormatterMathtext, NullFormatter

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "sti_averaging" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
CYCLE = [COLORS[k] for k in ("primary", "warm_accent", "cool_accent", "purple_accent", "teal_accent", "brown_accent",
                             "grey_accent")]


def style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def with_notes(panel=1.5, axes_size=(4.2, 3.24)):
    w, h = axes_size
    fig = plt.figure(figsize=(w + panel, h), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[w, panel])
    nax.axis("off")
    return fig, ax, nax


def log_axes(ax):
    for axis in (ax.xaxis, ax.yaxis):
        axis.set_major_formatter(LogFormatterMathtext())
        axis.set_minor_formatter(NullFormatter())


def save(fig, name):
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)
    print("wrote", name)


def main():
    d = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    style()
    T = d["T"]
    fig, ax, nax = with_notes()
    for k, name in enumerate(d["bands"]):
        label = name.replace("k", " kHz") if "k" in name else name + " Hz"  # 1k -> 1 kHz
        ax.plot(T, d["sigma_L"][k], color=CYCLE[k], linewidth=1.5, label=f"{label}, Eq. 489")
    for i, m in enumerate(d["mc"]):
        ax.errorbar(m["T"], m["sigma"], yerr=m["pm"], fmt="o", markersize=3.5, color=CYCLE[m["band"]],
                    markerfacecolor="white", capsize=2, linewidth=1.0,
                    label="Simulated meter" if i == 0 else "_nolegend_")
    ax.set_xscale("log")
    ax.set_yscale("log")
    log_axes(ax)
    ax.set_xlabel(r"Averaging time, $T$ (s)")
    ax.set_ylabel(r"Level's standard deviation, $\sigma_L$ (dB)")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("Stationary Gaussian noise;\n60 runs a point, error bar\nthe standard error of $\\sigma_L$",
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    save(fig, "framework_sti_level_spread")

    fig, ax, nax = with_notes(panel=1.6)
    for i, r in enumerate(d["sti"]):
        ax.plot(T, [c["sigma_STI"] for c in r["cols"]], color=CYCLE[i], linewidth=1.5,
                label=f"$D$ = {r['D']:g} dB")
    ax.set_xscale("log")
    ax.set_yscale("log")
    log_axes(ax)
    ax.set_xlabel(r"Averaging time, $T$ (s)")
    ax.set_ylabel(r"Bound on the STI's standard deviation")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("$D$: speech with noise above\nthe noise, every octave;\nboth levels measured over $T$",
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    save(fig, "framework_sti_index_spread")


if __name__ == "__main__":
    main()
