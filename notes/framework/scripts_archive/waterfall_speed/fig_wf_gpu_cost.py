"""Figure 469 of plan Section 157, framework_wf_gpu_cost: the processor time of Edge's processes while the 3D waterfall
window draws a stream at the spectrogram's defaults, for three windows, with the drawing and the compositing on the
processor and with the graphics processor allowed, as stacked bars by process (the renderers, the GPU process, the
others), from wf_gpu_cost.py's JSON (Table 376). The PNG to ../../figures/, the PDF and the JSON read from
../../research_records/waterfall_speed/local/. No arguments.
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_speed" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
LABELS = {"1400x900@1": "1400 by 900,\nratio 1", "1400x900@2": "1400 by 900,\nratio 2",
          "2560x1350@1": "2560 by 1350,\nratio 1"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": False, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure_plot_style()
    data = json.loads((LOCAL / "wf_gpu_cost.json").read_text())
    cases = [c["case"] for c in data["processor"]["cases"]]
    width, height, panel = 4.0, 2.8, 1.9
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    x = np.arange(len(cases))
    bw = 0.36
    parts = [("renderer", "The renderers (the page)", COLORS["primary"]),
             ("gpu", "The GPU process", COLORS["warm_accent"]),
             ("other", "Edge's other processes", COLORS["annotation"])]
    for k, (mode, hatch) in enumerate((("processor", None), ("gpu", "//"))):
        med = [c["median"] for c in data[mode]["cases"]]
        bottom = np.zeros(len(cases))
        for key, label, col in parts:
            vals = np.array([m[key] for m in med])
            ax.bar(x + (k - 0.5) * bw, vals, bw * 0.92, bottom=bottom, color=col,
                   alpha=1.0 if mode == "processor" else 0.55, edgecolor=col, linewidth=0.6,
                   label=label if mode == "processor" else "_nolegend_")
            bottom += vals
        for xi, tot in zip(x, bottom):
            ax.text(xi + (k - 0.5) * bw, tot + 2, f"{tot:.0f}", ha="center", va="bottom")
    ax.set_xticks(x)
    ax.set_xticklabels([LABELS.get(c, c) for c in cases])
    ax.set_ylim(0, 115)
    ax.set_ylabel("Processor time (% of one core)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    lines = ["Left of each pair: drawing", "and compositing on the", "processor; right, paler:",
             "the graphics processor", "allowed. Headless Edge,", "93.75 slices and about 31",
             "frames a second; medians", "of three rounds of 10 s."]
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    name = "framework_wf_gpu_cost"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


if __name__ == "__main__":
    main()
