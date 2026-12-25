"""Figure 441 of plan Section 151, framework_text_layer_cost: the processor time of Edge's processes for the synthetic
streaming plot of text_layer_cost.py at a device pixel ratio of 2, drawing and compositing on the processor, per case:
stacked bars of the renderers, the GPU process (where Edge composites with --disable-gpu) and the other processes, in
percent of one core, the medians of two rounds read from its JSON output. The PNG to ../../figures/, the PDF to
../../research_records/lowpower_text/local/. No arguments.
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "lowpower_text" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
LABELS = {"full": "Full resolution, text in the canvas",
          "low": "Low-power drawing, text in the canvas",
          "layer": "Low-power, a full-size text layer",
          "layer-read": "The same, a readout redrawn on it",
          "strips": "Low-power, text in margin strips",
          "strips-read": "The same, a readout in the canvas"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": False,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure_plot_style()
    rows = json.loads((LOCAL / "text_layer_cost.json").read_text())
    cases = list(LABELS)
    fig = plt.figure(figsize=(6.2, 2.6), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes_ax.axis("off")
    y = np.arange(len(cases))[::-1]
    left = np.zeros(len(cases))
    for key, col, name in (("renderer", COLORS["primary"], "Renderers"), ("gpu", COLORS["warm_accent"], "GPU process"),
                           ("other", COLORS["annotation"], "Other processes")):
        v = np.array([rows[c][key] for c in cases])
        ax.barh(y, v, left=left, color=col, height=0.62, label=name)
        left += v
    for yi, total in zip(y, left):
        ax.text(total + 2, yi, f"{total:.1f}", va="center", ha="left")
    ax.set_yticks(y)
    ax.set_yticklabels([LABELS[c] for c in cases])
    ax.set_xlim(0, 170)
    ax.set_xlabel("Processor time (% of one core)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    lines = ["Pixel ratio 2, drawing and", "compositing on the processor;", "30 frames a second; medians",
             "of two rounds."]
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_text_layer_cost"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


if __name__ == "__main__":
    main()
