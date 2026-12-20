"""Figures of plan Section 111.15, the curve fit as built:

  356  response E's climb: the evaluations each fit's refinements used, from the reweighted fit and from the largest
       peak (research_records/pz_fit/pzfit_nfev_census.json, written by pzfit_nfev_census.py);
  357  the FRA page's curve-fit dialog with response A's fit, cropped from pzfit_dialog_render.py's end-to-end
       screenshot (the page without engine or gateway; the fit asked for by the page and made by the gateway's code).

PNGs into notes/framework/figures (600 dpi for 356), the PDF of 356 into research_records/pz_fit/local/.

Run:  python fig_pzfit_built.py RENDER_PNG
"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIGURES = FW / "figures"
LOCAL = FW / "research_records" / "pz_fit" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}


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
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def dialog_figure(render_png):
    """The page's plots with the fit dashed over the measurement, and the dialog: the header row and the setup column
    left out (the header says no gateway is reachable, as none ran)."""
    im = Image.open(render_png)
    im.crop((330, 40, 1600, 950)).save(FIGURES / "framework_pzfit_dialog.png")
    print("written framework_pzfit_dialog.png")


def census_figure():
    rec = json.loads((FW / "research_records" / "pz_fit" / "pzfit_nfev_census.json").read_text(encoding="utf-8"))
    steps = rec["steps"]
    x = np.arange(len(steps))
    first = [s["refinements"][0]["evaluations"] for s in steps]
    second = [s["refinements"][1]["evaluations"] if len(s["refinements"]) > 1 else np.nan for s in steps]
    labels = [f"{s['poles']}/{s['zeros']}" for s in steps]
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")
    w = 0.4
    ax.bar(x - w / 2, first, w, color=COLORS["primary"], label="From the reweighted fit")
    ax.bar(x + w / 2, second, w, color=COLORS["warm_accent"], label="From the largest peak")
    ax.axhline(100, color=COLORS["neutral"], linestyle=(0, (5, 2)), linewidth=1.5, label="The limit, 100")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=90)
    ax.set_xlim(-0.7, len(steps) - 0.3)
    ax.set_ylim(0, 115)
    ax.set_xlabel("Fit of the climb, poles / zeros")
    ax.set_ylabel("Evaluations of the refinement")
    n_cap = sum(1 for v in second if v == 100)
    lines = ["Response E: ten modes,", "800 points; Max Order",
             f"{len(steps)} fits to 20 poles, 19 zeros", "",
             f"Second starts at the limit: {n_cap}",
             f"Refinements {rec['seconds']:.1f} s in Python,",
             f"of which second starts {rec['seconds_second_starts']:.1f} s"]
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "framework_pzfit_census.png", dpi=600)
    fig.savefig(LOCAL / "framework_pzfit_census.pdf")
    plt.close(fig)
    print(f"written framework_pzfit_census.png ({n_cap} second starts at the limit)")


def main():
    configure_plot_style()
    if len(sys.argv) > 1:
        dialog_figure(sys.argv[1])
    census_figure()


if __name__ == "__main__":
    main()
