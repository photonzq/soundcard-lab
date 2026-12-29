"""Figure 518 of framework_plan.md, Section 177: the programs' icons as packaging/make_icons.py draws them, one row per
program and one column per size, each size shown pixel for pixel (nearest neighbour, no smoothing) at one common
display size, so that the small sizes show their pixels. Follows the plotting note (Arial, 8 pt, the palette, a 600 dpi
PNG and a PDF; only the PNG goes into git).
Run:  python fig_app_icons.py
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIG = HERE.parent / "figures"
sys.path.insert(0, str(ROOT / "packaging"))
import make_icons as icons  # noqa: E402

COLORS = {"text": "#272727", "annotation": "#767676", "background": "#FFFFFF"}
FONT_SIZE = 8.0
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
    "font.size": FONT_SIZE, "text.color": COLORS["text"], "figure.facecolor": COLORS["background"],
    "text.usetex": False, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
})

ROWS = [("soundcardlab.exe", "the launcher", None), ("engine.exe", "", "E"), ("gateway.exe", "", "G"),
        ("recorder.exe", "", "R")]
SIZES = [16, 24, 32, 48, 256]


def main():
    paths = icons.read_drawables()
    letters = icons.read_letters(icons.LETTERS)
    fig, axes = plt.subplots(len(ROWS), len(SIZES), figsize=(6.5, 5.0),
                             gridspec_kw=dict(left=0.20, right=0.99, top=0.94, bottom=0.01, wspace=0.12, hspace=0.12))
    for r, (name, role, letter) in enumerate(ROWS):
        for c, n in enumerate(SIZES):
            ax = axes[r, c]
            im = np.asarray(icons.render(paths, n, letter, letters))
            ax.imshow(im, interpolation="nearest", extent=(0, 1, 0, 1))
            ax.set_xlim(-0.02, 1.02)
            ax.set_ylim(-0.02, 1.02)
            ax.axis("off")
            if r == 0:
                ax.set_title(f"{n} px", fontsize=FONT_SIZE, pad=4)
        label = name + (f"\n({role})" if role else f"\nbadge {letter}")
        axes[r, 0].text(-0.12, 0.5, label, transform=axes[r, 0].transAxes, ha="right", va="center",
                        linespacing=1.5)
    FIG.mkdir(exist_ok=True)
    fig.savefig(FIG / "framework_app_icons.png", dpi=600)
    fig.savefig(FIG / "framework_app_icons.pdf")
    plt.close(fig)
    print("  figures/framework_app_icons.png and .pdf")


if __name__ == "__main__":
    main()
