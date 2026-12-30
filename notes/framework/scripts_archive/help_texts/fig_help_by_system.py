"""Figure 523 of plan Section 179, framework_help_by_system: the console programs' options whose help differs by system
(Table 411), as a matrix of the options against Windows, Linux and Android, each cell coloured by what the help of that
system's build does with the option: lists it in that system's terms, lists it only in builds with ASIO, leaves it out
because it does nothing there, or has no such program. The PNG to ../../figures/, the PDF to
../../research_records/help_texts/local/.

The cells are those of Table 411, read from the help texts in engine/apps/engine_main.cpp, gateway/src/main.cpp,
gateway/recorder/recorder_main.cpp and launcher/launcher.cpp at commit 08f5fc59.

    python fig_help_by_system.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "help_texts" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "light_blue": "#C4CEDD", "highlight": "#EED671", "neutral_light": "#D9D9D9",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
# The kinds of cell: 0 listed in the system's own terms, 1 listed only in builds with ASIO, 2 left out: the option
# does nothing there, 3 no such program on that system
KINDS = [("Listed, in the system's own terms", COLORS["light_blue"]),
         ("Listed only in builds with ASIO", COLORS["highlight"]),
         ("Left out: it does nothing there", COLORS["background"]),
         ("No such program there", COLORS["neutral_light"])]
SYSTEMS = ["Windows", "Linux", "Android"]
# (the program and its options, the kind of cell on Windows, Linux and Android), in Table 411's order
ROWS = [
    ("engine --capture-device, --render-device", (0, 0, 0)),
    ("engine --capture-shared, --render-shared", (0, 0, 0)),
    ("engine --rate", (0, 0, 0)),
    ("engine --duplex", (0, 0, 2)),
    ("engine --asio, --asio-size", (1, 2, 2)),
    ("engine --buffer-ms", (0, 0, 0)),
    ("engine --processing", (0, 2, 0)),
    ("engine --rt-priority", (2, 0, 0)),
    ("engine and gateway --fftw-wisdom", (0, 0, 2)),
    ("engine and gateway --instance", (0, 0, 0)),
    ("gateway --no-mdns, --mdns-name", (0, 0, 0)),
    ("launcher: stopping, --shared, --no-browser, --engine-arg", (0, 0, 3)),
    ("recorder --dir, the status folder", (0, 0, 0)),
]


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "legend.frameon": False, "axes.grid": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure_plot_style()
    width, height, panel = 2.4, 2.9, 1.9
    fig = plt.figure(figsize=(width + 2.6 + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width + 2.6, panel])
    notes_ax.axis("off")
    cells = [list(kinds) for _, kinds in ROWS]
    cmap = ListedColormap([c for _, c in KINDS])
    ax.imshow(cells, cmap=cmap, vmin=-0.5, vmax=len(KINDS) - 0.5, aspect="auto", interpolation="nearest")
    ax.set_xticks(range(len(SYSTEMS)))
    ax.set_xticklabels(SYSTEMS)
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(ROWS)))
    ax.set_yticklabels([name for name, _ in ROWS])
    ax.tick_params(length=0)
    # the cells' borders, so that a white cell shows as a cell
    ax.set_xticks([x - 0.5 for x in range(1, len(SYSTEMS))], minor=True)
    ax.set_yticks([y - 0.5 for y in range(1, len(ROWS))], minor=True)
    ax.grid(which="minor", color=COLORS["annotation"], linewidth=0.5)
    ax.tick_params(which="minor", length=0)
    handles = [Patch(facecolor=c, edgecolor=COLORS["annotation"], linewidth=0.5, label=label) for label, c in KINDS]
    notes_ax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_help_by_system.png", dpi=600)
    fig.savefig(LOCAL / "framework_help_by_system.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
