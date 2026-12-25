"""Figure 440 of plan Section 150.7, framework_wf_resolution: how the 3D waterfall window looks at a pixel ratio of 2
with its picture at full resolution, with the Display dialog's low-power drawing (every canvas at one pixel per CSS
pixel) and with the picture alone at one pixel per CSS pixel (the frame scaling it up), from the screenshots of
wf_resolution_bench.py (the render check's made-up rows, a window of 1400 by 900 CSS pixels): for each, the same
two regions at the screen's own pixels, the peak at 1.6 kHz and the newest slice's time label, each region placed on
its own peak or label, since the geometry's whole-pixel steps differ between the cases. Reads the screenshots from
../../research_records/waterfall_speed/local/; the PNG to ../../figures/, the PDF beside the screenshots. No
arguments.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_speed" / "local"

FONT_SIZE = 8.0
COLORS = {"text": "#272727", "axes": "#000000", "background": "#FFFFFF", "neutral": "#4D4D4D"}

# (screenshot, row label, the peak region's and the label region's left and top corners in device pixels); the regions
# are 300 by 230 and 240 by 110 device pixels, each placed from what was found in its screenshot: the topmost pixel of
# the channel's line between x 1250 and 1700, y 150 and 500 (the peak's top at 1496, 240 at full resolution and at
# 1472, 299 in the other two), 200 to its left and 40 above it; and the label's text, 150 left of its first column
# (1988) and 45 above its top row (916, 976 and 974)
ROWS = [("wf_res_dpr2_q1.png", "Full resolution (now)", (1296, 200), (1838, 871)),
        ("wf_res_dpr2-lowpower_q1.png", "Low-power drawing:\nthe whole canvas at\none pixel per CSS pixel",
         (1272, 259), (1838, 931)),
        ("wf_res_dpr2_q0.5.png", "The picture alone at\none pixel per CSS pixel", (1272, 259), (1838, 929))]
PEAK, LABEL = (300, 230), (240, 110)


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "text.color": COLORS["text"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.titlesize": FONT_SIZE, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight",
    })


def crop(path, corner, size):
    im = Image.open(LOCAL / path).convert("RGB")
    x, y = corner
    return np.asarray(im.crop((x, y, x + size[0], y + size[1])))


def main():
    configure_plot_style()
    fig, axes = plt.subplots(len(ROWS), 2, figsize=(5.6, 5.2), gridspec_kw={"width_ratios": [PEAK[0], LABEL[0]]},
                             constrained_layout=True)
    for r, (name, label, peak, lab) in enumerate(ROWS):
        for c, (corner, size) in enumerate(((peak, PEAK), (lab, LABEL))):
            ax = axes[r, c]
            ax.imshow(crop(name, corner, size), interpolation="nearest")
            ax.set_xticks([])
            ax.set_yticks([])
            for s in ax.spines.values():
                s.set_color(COLORS["neutral"])
                s.set_linewidth(0.6)
        axes[r, 0].set_ylabel(label, rotation=0, ha="right", va="center", labelpad=8)
    axes[0, 0].set_title("The slices near the 1.6 kHz peak")
    axes[0, 1].set_title("The newest slice's time label")
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_wf_resolution"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


if __name__ == "__main__":
    main()
