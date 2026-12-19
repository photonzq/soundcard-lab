"""Figure 14 of the frame-drops note (e2x2_frame_drops.md, Section 10.4): the playback's path from the program to the
E2x2's converters under either system, as four boxes from left to right, with the mechanisms of the note's Table 24
under the layer where each acts and the mark each leaves in the slip test. A diagram, not data; drawn with the
plotting note's style (Arial, the palette), 600 dpi PNG and a PDF. The first draft's labels overflowed their boxes;
this version has shorter labels, wider boxes and no numbers in the boxes. After Section 11 the host controller's box
also holds the late restart that keeps every sample, the FIFO's box no longer names Linux, and the footer says which
two mechanisms the Linux slips fit.

Outputs: ../../figures/framework_e2x2_drop_layers.png, which the note embeds, and the PDF in
../../research_records/e2x2_link/slip_test/local/figures/, which .gitignore keeps out of the repository.

    python fig_drop_layers.py"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "e2x2_link" / "slip_test" / "local" / "figures"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "annotation": "#767676", "text": "#272727", "background": "#FFFFFF"}

# the layers, left to right: title and what the layer does
LAYERS = [
    ("Audio stack", "Program, Windows'\naudio engine or ALSA,\ndriver's buffers"),
    ("Driver's queue", "Transfers queued\nahead of the bus"),
    ("Host controller", "One packet each way\nper microframe,\non the bus's clock"),
    ("E2x2's FIFO", "Plays once it holds\nthe prefill, silence\nwhen it runs dry"),
]
# the mechanisms of Table 24: the layer where each acts, its label, its mark in the slip test, and a color
MECHANISMS = [
    (0, "Frames dropped or\nadded in the chain", "Step of a few frames,\nno zeros\n(Windows, $-2$)",
     COLORS["purple_accent"]),
    (1, "Software falls\nbehind the queue", "Gap of whole\ntransfers, 1 ms\nor more", COLORS["neutral"]),
    (2, "Controller restarts late\nor misses service", "Step of $+k$ packets,\nsamples kept, or\nmissing packets",
     COLORS["cool_accent"]),
    (3, "FIFO runs dry,\npackets on time", "Step of $+n$ packets,\nsamples kept; the\nFIFO keeps the silence",
     COLORS["warm_accent"]),
]
FOOTER = ["Top: the layers of the playback's path. Middle: what can go wrong in each (Table 24). Bottom: its mark in the "
          "slip test.",
          "The Linux slips fit the controller's late restart, or the FIFO running dry if it is far larger than the "
          "reference's (Section 11)."]


def style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "text.color": COLORS["text"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "text.usetex": False, "mathtext.fontset": "cm", "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight"})


def box(ax, x, y, w, h, edge, lw=1.0):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.06", linewidth=lw,
                                edgecolor=edge, facecolor="white"))


def main():
    style()
    fig, ax = plt.subplots(figsize=(7.0, 3.0))
    ax.set_xlim(0, 10.0)
    ax.set_ylim(0, 4.4)
    ax.axis("off")

    w, gap = 2.2, 0.33
    xs = [0.1 + i * (w + gap) for i in range(len(LAYERS))]
    # top row: the layers, joined by arrows in the playback's direction
    for i, (x, (title, body)) in enumerate(zip(xs, LAYERS)):
        box(ax, x, 2.75, w, 1.3, COLORS["primary"])
        ax.text(x + w / 2, 3.93, title, ha="center", va="top", fontweight="bold")
        ax.text(x + w / 2, 3.6, body, ha="center", va="top", linespacing=1.35)
        if i < len(LAYERS) - 1:
            ax.add_patch(FancyArrowPatch((x + w + 0.02, 3.4), (xs[i + 1] - 0.02, 3.4), arrowstyle="-|>",
                                         mutation_scale=8, linewidth=1.0, color=COLORS["primary"]))
    ax.text(xs[0], 4.12, "Playback samples", ha="left", va="bottom", color=COLORS["annotation"])
    ax.text(xs[-1] + w, 4.12, "to the converters", ha="right", va="bottom", color=COLORS["annotation"])

    # middle row: the mechanism acting at each layer; bottom row: its mark in the slip test
    for layer, label, mark, color in MECHANISMS:
        x = xs[layer]
        ax.add_patch(FancyArrowPatch((x + w / 2, 2.3), (x + w / 2, 2.73), arrowstyle="-|>", mutation_scale=8,
                                     linewidth=1.0, color=color))
        box(ax, x, 1.55, w, 0.75, color, lw=1.2)
        ax.text(x + w / 2, 1.925, label, ha="center", va="center", color=color, linespacing=1.35)
        ax.text(x + w / 2, 1.38, mark, ha="center", va="top", linespacing=1.35)
    ax.text(xs[0], -0.25, "\n".join(FOOTER), ha="left", va="bottom", color=COLORS["annotation"], linespacing=1.5)

    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_e2x2_drop_layers.png", dpi=600)
    fig.savefig(LOCAL / "framework_e2x2_drop_layers.pdf")
    plt.close(fig)
    print("wrote", FIG / "framework_e2x2_drop_layers.png", "and", LOCAL / "framework_e2x2_drop_layers.pdf")


if __name__ == "__main__":
    main()
