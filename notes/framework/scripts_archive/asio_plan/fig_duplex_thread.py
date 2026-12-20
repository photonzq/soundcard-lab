"""Figure 348 of the plan (framework_plan.md, Section 110.11): option B of decision D9, a duplex thread in the engine's
own streams. One thread serves the capture and the render endpoint of one device under WASAPI's exclusive event-driven
mode or ALSA's linked streams: it waits for the input period, ingests it with the fast demodulators, and renders the
next output period with the controller. The driver keeps its own buffering below each endpoint and sets the phase
between their periods. A flow diagram with a verdict badge and no numbers, in the plotting note's style (Arial, the
palette), a 600 dpi PNG and a PDF.

Outputs: ../../figures/framework_duplex_thread.png, which the plan embeds, and the PDF in
../../research_records/asio_plan/local/figures/, which .gitignore keeps out of the repository.

    python fig_duplex_thread.py"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "asio_plan" / "local" / "figures"
NAME = "framework_duplex_thread"

FONT_SIZE = 8.0
C = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm": "#9E403D", "cool": "#477A57", "purple": "#6B5B95",
     "teal": "#3F7F82", "annotation": "#767676", "text": "#272727", "highlight": "#EED671", "bg": "#FFFFFF"}


def style():
    plt.rcParams.update({
        "figure.facecolor": C["bg"], "text.color": C["text"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "text.usetex": False, "mathtext.fontset": "cm", "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight"})


def box(ax, x, y, w, h, title, body, color, title_color=None, lw=1.1, dashed=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.06", linewidth=lw,
                                edgecolor=color, facecolor="white", linestyle=(0, (4, 2)) if dashed else "-"))
    ax.text(x + w / 2, y + h - 0.12, title, ha="center", va="top", fontweight="bold", color=title_color or C["text"])
    if body:
        ax.text(x + w / 2, y + h - 0.42, body, ha="center", va="top", linespacing=1.35)


def arrow(ax, p, q, color, label=None, lpos=None, rad=0.0, ha="center", style="-|>"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=9, linewidth=1.0, color=color,
                                 connectionstyle=f"arc3,rad={rad}"))
    if label:
        x, y = lpos if lpos else ((p[0] + q[0]) / 2, (p[1] + q[1]) / 2 + 0.08)
        ax.text(x, y, label, ha=ha, va="bottom", color=color, linespacing=1.3)


def badge(ax, x, y, text):
    ax.text(x, y, text, ha="right", va="top", fontweight="bold", color=C["text"],
            bbox=dict(boxstyle="round,pad=0.3", facecolor=C["highlight"], edgecolor="none", alpha=0.6))


def main():
    style()
    fig, ax = plt.subplots(figsize=(7.0, 4.1))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 6.0)
    ax.axis("off")
    badge(ax, 11.15, 5.95, "Open: option B of D9")
    # the device: two endpoints with the driver's buffering, dashed (the program does not reach it)
    box(ax, 0.1, 3.55, 2.45, 1.75, "Capture endpoint", "The driver's buffering;\nan event, or a period\nready to read",
        C["cool"], C["cool"], dashed=True)
    box(ax, 0.1, 0.45, 2.45, 1.75, "Render endpoint", "The driver's buffering;\nan event, or room\nfor a period",
        C["warm"], C["warm"], dashed=True)
    ax.text(1.325, 2.88, "Phase between the two\nperiods: the driver's,\nset at each start", ha="center", va="center",
            color=C["annotation"], linespacing=1.3)
    # the duplex thread
    box(ax, 4.15, 0.45, 3.4, 4.85, "Duplex thread", "", C["primary"], C["primary"], lw=1.4)
    box(ax, 4.45, 3.25, 2.8, 1.35, "Input period", "Ingest, then the fast\ndemodulators", C["neutral"])
    box(ax, 4.45, 0.75, 2.8, 1.35, "Output period", "The controller, then\nthe generator's render", C["neutral"])
    arrow(ax, (5.85, 3.25), (5.85, 2.10), C["primary"], "newest value,\nno hand-off", lpos=(5.97, 2.42), ha="left")
    # waits and data
    arrow(ax, (2.55, 4.45), (4.45, 4.0), C["cool"], "waits for it,\nreads it", lpos=(3.5, 4.52))
    arrow(ax, (4.45, 1.45), (2.55, 1.3), C["warm"], "writes the next\nperiod", lpos=(3.5, 1.52))
    # the main thread and the start
    box(ax, 8.6, 3.55, 2.5, 1.75, "Main thread", "Opens both endpoints;\nALSA starts them\ntogether when linked",
        C["neutral"])
    arrow(ax, (8.6, 4.4), (7.55, 4.4), C["neutral"], "starts", lpos=(8.07, 4.48))
    box(ax, 8.6, 0.45, 2.5, 1.75, "Rings", "Input and output\nrings, block records,\nevents, as today",
        C["teal"], C["teal"])
    arrow(ax, (7.55, 1.3), (8.6, 1.3), C["teal"], "records", lpos=(8.07, 1.38))
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{NAME}.png", dpi=600)
    fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(fig)
    print("wrote", FIG / f"{NAME}.png")


if __name__ == "__main__":
    main()
