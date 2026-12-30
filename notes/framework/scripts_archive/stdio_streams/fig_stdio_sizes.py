"""Figure 521 of plan Section 178.8, framework_stdio_sizes: how much smaller each program and archive became when the
gateway's file and string streams were written with stdio, on Windows, Linux and Android, as horizontal bars in kB
(Table 409). The PNG to ../../figures/, the PDF to ../../research_records/package_size/local/.

The sizes, MB = 10^6 bytes, are those that package_file_sizes.py and stdio_sizes_nuc.sh printed:
  - Windows: soundcardlab-2005-a259d160-windows-x64.zip (main) against soundcardlab-2006-a17a1aaa-windows-x64.zip
    (branch stdio-streams);
  - Linux: the packages of the same two commits (2005+a259d160, 2006+a17a1aaa), stripped by CPack;
  - Android: the libraries that build_android.sh made of the same two commits, stripped (llvm-strip --strip-all).

    python fig_stdio_sizes.py
"""
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "package_size" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
# (label, before in bytes, after in bytes, colour by system)
ROWS = [
    ("Linux: gateway", 9.715e6, 9.260e6, COLORS["primary"]),
    ("Linux: package (.tar.gz)", 7.456e6, 7.293e6, COLORS["primary"]),
    ("Windows: gateway.exe", 7.209e6, 7.136e6, COLORS["warm_accent"]),
    ("Windows: package (zip)", 6.424e6, 6.389e6, COLORS["warm_accent"]),
    ("Android: libgateway.so", 9258408, 9256096, COLORS["cool_accent"]),
    ("Android: librecorder.so", 1703728, 1703728, COLORS["cool_accent"]),
    ("Recorder, Windows and Linux", 0.0, 0.0, COLORS["annotation"]),
]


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
    fig, ax = plt.subplots(figsize=(4.8, 2.0), constrained_layout=True)
    rows = list(reversed(ROWS))  # the first row on top
    for i, (label, before, after, col) in enumerate(rows):
        saved = (before - after) / 1e3
        ax.barh(i, saved, color=col, height=0.6)
        # whole kB where the sizes are known to 1 kB (MB to three decimals), one decimal where they are bytes
        text = "0 (unchanged)" if not saved else f"{saved:.1f} kB" if saved < 10 else f"{saved:.0f} kB"
        ax.text(saved + 6, i, text, va="center", ha="left")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_xlim(0, 560)
    ax.set_xlabel("Smaller by (kB), the streams written with stdio")
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_stdio_sizes"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    for label, before, after, _ in ROWS:
        print(f"{label:30s} {(before - after) / 1e3:8.1f} kB")
    print("wrote", name)


if __name__ == "__main__":
    main()
