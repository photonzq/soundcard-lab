"""Plan Section 153.5, Figure 445: the main page's scope at its plot area's top left corner with low-power drawing on, at
2 device pixels to a CSS pixel, (a) drawn as low-power drawing drew before, on one canvas at one pixel per CSS pixel
scaled up by the browser, and (b) in tiles, the margins at the screen's density: the screenshots that
frontend/checks/plot_tiles_render_check.py writes (scope_corner_no_tiles.png and scope_corner_tiles.png, 120 by 60 CSS
pixels at 4 screen pixels to a CSS pixel), laid side by side.

Run:  python fig_plot_tiles.py SHOTS_DIR
The PNG (600 dpi) goes to notes/framework/figures, the PDF to the ignored research_records/layer_tiling/local/.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.image import imread  # noqa: E402

COLORS = {"neutral": "#4D4D4D", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
    "axes.edgecolor": COLORS["axes"], "text.color": COLORS["text"],
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
    "axes.titlesize": 8.0, "axes.linewidth": 0.8, "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.facecolor": "white", "savefig.bbox": "tight",
})


def main():
    shots = Path(sys.argv[1])
    fig = plt.figure(figsize=(6.0, 1.7), constrained_layout=True)
    axes = fig.subplots(1, 2)
    for ax, name, text in ((axes[0], "scope_corner_no_tiles.png", "(a) low-power drawing before: one canvas at 1"),
                           (axes[1], "scope_corner_tiles.png", "(b) in tiles: the margins at 2")):
        ax.imshow(imread(shots / name), interpolation="nearest")
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_color(COLORS["neutral"])
            s.set_linewidth(0.6)
        ax.set_title(text, loc="left")
    root = Path(__file__).resolve().parents[2]
    out = root / "figures" / "framework_plot_tiles_corner.png"
    local = root / "research_records" / "layer_tiling" / "local"
    local.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=600)
    fig.savefig(local / "framework_plot_tiles_corner.pdf")
    plt.close(fig)
    print("figure:", out.name)


if __name__ == "__main__":
    main()
