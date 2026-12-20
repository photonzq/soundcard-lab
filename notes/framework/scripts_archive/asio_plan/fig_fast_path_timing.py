"""Figure 347 of the plan (framework_plan.md, Section 110.10): the timing of the feedback loop in the ASIO stream with
the fast path in the callback (a) and in a thread fed by the callback (b), for input and output latencies of one half
each and no delay in the converters, so that D = 2N. Time runs in halves from the callback t_k in which the
controller acts; symbols only, no numbers; the plotting note's style (Arial, the palette), a 600 dpi PNG and a PDF.

Outputs: ../../figures/framework_asio_fast_path_timing.png, which the plan embeds, and the PDF in
../../research_records/asio_plan/local/figures/, which .gitignore keeps out of the repository.

    python fig_fast_path_timing.py"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "asio_plan" / "local" / "figures"
NAME = "framework_asio_fast_path_timing"

FONT_SIZE = 8.0
C = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm": "#9E403D", "cool": "#477A57", "purple": "#6B5B95",
     "annotation": "#767676", "text": "#272727", "highlight": "#EED671", "axes": "#000000", "lane": "#D9D9D9",
     "bg": "#FFFFFF"}

Y_CB, Y_WK, Y_OUT, Y_IN = 2.50, 1.80, 1.10, 0.45  # lane centres
Y_AX = -0.16  # the time axis
CB_W, CB_H = 0.42, 0.40  # a callback's box (its length is not to scale)
BAR_H = 0.30
X_MIN, X_MAX = -1.30, 3.80
N_HALVES = 4  # callbacks k to k+3


def style():
    plt.rcParams.update({
        "figure.facecolor": C["bg"], "text.color": C["text"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "text.usetex": False, "mathtext.fontset": "cm", "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight"})


def arrow(ax, p, q, color, style="-|>", ls="-", rad=0.0, lw=1.0):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=8, linewidth=lw, color=color,
                                 linestyle=ls, connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))


def span(ax, x0, x1, y, label, color, below=False):
    """A double-headed arrow from x0 to x1 at height y, its label centred above it (or below it)."""
    arrow(ax, (x0, y), (x1, y), color, style="<|-|>", lw=0.9)
    if below:
        ax.text((x0 + x1) / 2, y - 0.05, label, ha="center", va="top", color=color)
    else:
        ax.text((x0 + x1) / 2, y + 0.04, label, ha="center", va="bottom", color=color)


def callback(ax, i, text, color=None):
    edge = color or C["neutral"]
    if color:
        ax.add_patch(FancyBboxPatch((i, Y_CB - CB_H / 2), CB_W, CB_H, boxstyle="round,pad=0.0,rounding_size=0.03",
                                    linewidth=0, facecolor=color, alpha=0.20))
    ax.add_patch(FancyBboxPatch((i, Y_CB - CB_H / 2), CB_W, CB_H, boxstyle="round,pad=0.0,rounding_size=0.03",
                                linewidth=1.3 if color else 0.8, edgecolor=edge, facecolor="none"))
    ax.text(i + CB_W / 2, Y_CB, text, ha="center", va="center", color=color or C["neutral"], linespacing=1.15)


def lanes(ax):
    for y, name in ((Y_CB, "Callbacks"), (Y_WK, "Worker"), (Y_OUT, "Output jack"), (Y_IN, "Input jack")):
        ax.text(X_MIN + 0.03, y, name, ha="left", va="center", color=C["text"])
        ax.plot([-0.30, N_HALVES - 0.25], [y, y], color=C["lane"], linewidth=0.6, zorder=0)
    ax.plot([-0.30, N_HALVES - 0.25], [Y_AX, Y_AX], color=C["axes"], linewidth=0.8)
    for i in range(N_HALVES):
        ax.plot([i, i], [Y_AX, Y_AX + 0.07], color=C["axes"], linewidth=0.8)
        ax.text(i, Y_AX - 0.06, "$t_k$" if i == 0 else f"$t_{{k+{i}}}$", ha="center", va="top")


def bar(ax, x0, y, text, color):
    ax.add_patch(Rectangle((x0, y - BAR_H / 2), 1.0, BAR_H, linewidth=0, facecolor=color, alpha=0.16))
    ax.add_patch(Rectangle((x0, y - BAR_H / 2), 1.0, BAR_H, linewidth=1.0, edgecolor=color, facecolor="none"))
    ax.text(x0 + 0.5, y, text, ha="center", va="center", color=C["text"])


def badge(ax, x, y, text):
    ax.text(x, y, text, ha="right", va="top", fontweight="bold", color=C["text"],
            bbox=dict(boxstyle="round,pad=0.3", facecolor=C["highlight"], edgecolor="none", alpha=0.6))


def loop_parts(ax, i_act, color_act):
    """From the callback that acts (at t_{k+i_act}) to the callback that sees the change, two halves later."""
    o = i_act + 1  # the output half starts to sound L_out = one half after the switch
    bar(ax, o, Y_OUT, "output half $k$" if i_act == 0 else "output half $k{+}1$", C["warm"])
    bar(ax, o, Y_IN, "input half $k{+}2$" if i_act == 0 else "input half $k{+}3$", C["cool"])
    ax.plot([i_act, i_act], [Y_CB - CB_H / 2, Y_OUT + 0.27], color=color_act, linewidth=0.8, linestyle=(0, (2, 2)))
    span(ax, i_act, o, Y_OUT + 0.27, "$L_\\mathrm{out}$", C["warm"])
    arrow(ax, (o + 0.5, Y_OUT - BAR_H / 2), (o + 0.5, Y_IN + BAR_H / 2), C["neutral"])
    ax.text(o + 0.44, (Y_OUT + Y_IN) / 2, "through the device", ha="right", va="center", color=C["neutral"])
    span(ax, o, o + 1, Y_IN - 0.25, "$L_\\mathrm{in}$", C["cool"], below=True)
    arrow(ax, (o + 1.0, Y_IN), (o + 1.0 + CB_W / 2, Y_CB - CB_H / 2), C["cool"], rad=0.35)


def panel_a(ax):
    ax.text(X_MIN + 0.03, 3.22, "(a) The fast path in the callback", ha="left", va="top", fontweight="bold")
    badge(ax, X_MAX - 0.02, 3.24, "Suggested")
    lanes(ax)
    callback(ax, 0, "$k$: acts", C["warm"])
    callback(ax, 1, "$k{+}1$")
    callback(ax, 2, "$k{+}2$: sees", C["cool"])
    callback(ax, 3, "$k{+}3$")
    ax.text(0.05, Y_WK, "none", ha="left", va="center", color=C["annotation"], style="italic")
    loop_parts(ax, 0, C["warm"])
    span(ax, 0.0, 2.0, -0.72, "loop: $D = L_\\mathrm{in} + L_\\mathrm{out}$", C["text"], below=True)


def panel_b(ax):
    ax.text(X_MIN + 0.03, 3.22, "(b) A thread fed by the callback", ha="left", va="top", fontweight="bold")
    badge(ax, X_MAX - 0.02, 3.24, "Fallback")
    lanes(ax)
    callback(ax, 0, "$k$: feeds", C["purple"])
    callback(ax, 1, "$k{+}1$: acts", C["warm"])
    callback(ax, 2, "$k{+}2$")
    callback(ax, 3, "$k{+}3$: sees", C["cool"])
    # the worker, woken by callback k, done before callback k+1
    ax.add_patch(FancyBboxPatch((0.47, Y_WK - 0.16), 0.48, 0.32, boxstyle="round,pad=0.0,rounding_size=0.03",
                                linewidth=1.1, edgecolor=C["purple"], facecolor="white"))
    ax.text(0.71, Y_WK, "fast path", ha="center", va="center", color=C["purple"])
    arrow(ax, (CB_W * 0.75, Y_CB - CB_H / 2), (0.55, Y_WK + 0.16), C["purple"])
    arrow(ax, (0.87, Y_WK + 0.16), (1.0 + CB_W * 0.25, Y_CB - CB_H / 2), C["purple"])
    arrow(ax, (0.95, Y_WK), (2.0, Y_CB - 0.08), C["annotation"], ls=(0, (3, 2)), rad=-0.15)
    ax.text(1.50, Y_WK - 0.04, "if late: half $k{+}2$", ha="left", va="center", color=C["annotation"])
    loop_parts(ax, 1, C["warm"])
    span(ax, 0.0, 3.0, -0.72, "loop: $D + N$, or $D + 2N$ when the worker is late", C["text"], below=True)


def main():
    style()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.0, 5.8))
    for ax in (ax1, ax2):
        ax.set_xlim(X_MIN, X_MAX)
        ax.set_ylim(-1.12, 3.30)
        ax.axis("off")
    panel_a(ax1)
    panel_b(ax2)
    fig.subplots_adjust(hspace=0.06, left=0.01, right=0.99, top=0.99, bottom=0.01)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{NAME}.png", dpi=600)
    fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(fig)
    print("wrote", FIG / f"{NAME}.png")


if __name__ == "__main__":
    main()
