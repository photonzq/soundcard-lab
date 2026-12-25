"""Plan Section 152, Figure 443: the main page's scope at its plot area's top left corner, at 2 device pixels to a CSS
pixel, after 150 draws with the same axes, (a) before the fix and (b) after it: the screenshots that
frontend/checks/kept_margins_render_check.py writes (scope_corner_at_2.png, 32 x 24 CSS px at 6 screen pixels to a CSS
pixel) from a run on each version, laid side by side.

Run:  python fig_kept_margins.py BEFORE_DIR AFTER_DIR
The PNG (600 dpi) goes to notes/framework/figures, the PDF to the ignored research_records/kept_margins/local/.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.image import imread  # noqa: E402

COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
    "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
    "axes.titlesize": 8.0, "axes.linewidth": 0.8, "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.facecolor": "white", "savefig.bbox": "tight",
})


def main():
    before, after = Path(sys.argv[1]), Path(sys.argv[2])
    fig = plt.figure(figsize=(5.0, 2.0), constrained_layout=True)
    axes = fig.subplots(1, 2)
    for ax, folder, text in ((axes[0], before, "(a) before the fix"), (axes[1], after, "(b) after the fix")):
        img = imread(folder / "scope_corner_at_2.png")
        ax.imshow(img, interpolation="nearest")
        ax.set_xticks([])
        ax.set_yticks([])
        for s in ax.spines.values():
            s.set_color(COLORS["neutral"])
            s.set_linewidth(0.6)
        ax.set_title(text, loc="left")
    root = Path(__file__).resolve().parents[2]
    out = root / "figures" / "framework_kept_margins_corner.png"
    local = root / "research_records" / "kept_margins" / "local"
    local.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=600)
    fig.savefig(local / "framework_kept_margins_corner.pdf")
    plt.close(fig)
    print("figure:", out.name)


if __name__ == "__main__":
    main()
