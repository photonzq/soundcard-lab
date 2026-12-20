"""Figures 344 to 346 of the plan (framework_plan.md, Section 110): flow diagrams of the proposed ASIO stream, drawn
with the plotting note's style (Arial, the palette), 600 dpi PNG and a PDF, each with a verdict badge and no numbers.

- Figure 344, framework_asio_structure: the control thread, the driver, the callback feeding the ingest and taking
  the output's render, and the engine's main thread.
- Figure 345, framework_asio_lifecycle: the stream's states and the way back on a stop, a reset request or a change.
- Figure 346, framework_asio_settings: the Settings dialog's flow with ASIO.

Outputs: the PNGs in ../../figures/, which the plan embeds, and the PDFs in
../../research_records/asio_plan/local/figures/, which .gitignore keeps out of the repository (the folder is
created on first use).

    python fig_asio_plan.py"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "asio_plan" / "local" / "figures"

FONT_SIZE = 8.0
C = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm": "#9E403D", "cool": "#477A57", "purple": "#6B5B95",
     "teal": "#3F7F82", "annotation": "#767676", "text": "#272727", "highlight": "#EED671", "bg": "#FFFFFF"}


def style():
    plt.rcParams.update({
        "figure.facecolor": C["bg"], "text.color": C["text"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "text.usetex": False, "mathtext.fontset": "cm", "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight"})


def box(ax, x, y, w, h, title, body, color, title_color=None, lw=1.1):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.0,rounding_size=0.06", linewidth=lw,
                                edgecolor=color, facecolor="white"))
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


def save(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)
    print("wrote", FIG / f"{name}.png")


def structure():
    fig, ax = plt.subplots(figsize=(7.0, 4.0))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0, 5.7)
    ax.axis("off")
    # top row: main thread, control thread, driver; gaps of 1.35 for the labels
    box(ax, 0.1, 3.5, 2.5, 1.5, "Main thread", "Gateway's commands,\nlive processing,\nthe driver's requests",
        C["neutral"])
    box(ax, 3.95, 3.5, 2.6, 1.5, "Control thread", "One COM apartment,\na message loop,\na hidden window", C["primary"],
        C["primary"])
    box(ax, 8.5, 3.5, 2.6, 1.5, "ASIO driver", "The device's driver,\nloaded from\nthe registry", C["purple"], C["purple"])
    # bottom row: ingest and output render on the left, the callback in the middle
    box(ax, 3.95, 0.45, 2.6, 2.15, "Callback per half", "Input half to floats,\ninterleaved, to the\ningest; the output's\n"
        "render to the\noutput half", C["warm"], C["warm"])
    box(ax, 0.1, 1.55, 2.5, 1.05, "Ingest", "Capture ring, fast\ndemodulators", C["cool"], C["cool"])
    box(ax, 0.1, 0.1, 2.5, 1.05, "Output render", "Generator, controller,\npass-through", C["cool"], C["cool"])
    arrow(ax, (2.62, 4.55), (3.93, 4.55), C["neutral"], "open,\nreopen", (3.28, 4.6))
    arrow(ax, (6.57, 4.55), (8.48, 4.55), C["primary"], "load, start, stop,\nsettings window", (7.52, 4.6))
    arrow(ax, (8.48, 3.75), (6.57, 3.75), C["purple"], "reset\nrequest", (7.52, 3.2))
    arrow(ax, (9.8, 3.48), (6.57, 1.75), C["purple"], "a callback\nevery half", (8.75, 2.15), ha="left")
    arrow(ax, (3.93, 2.1), (2.62, 2.1), C["warm"], "input", (3.28, 2.15))
    arrow(ax, (2.62, 0.62), (3.93, 0.95), C["warm"], "output", (3.28, 0.3))
    badge(ax, 11.1, 5.65, "Proposed")
    save(fig, "framework_asio_structure")


def lifecycle():
    fig, ax = plt.subplots(figsize=(7.0, 2.6))
    ax.set_xlim(0, 11.2)
    ax.set_ylim(0.6, 4.4)
    ax.axis("off")
    names = [("Listed", "Driver names\nfrom the registry"), ("Loaded", "Channels, rates\nand sizes read"),
             ("Prepared", "Buffers of one of\nthe driver's sizes"), ("Running", "A callback\nevery half")]
    xs = [0.1, 3.1, 6.1, 9.1]
    w, h, y = 2.0, 1.25, 1.55
    for (t, b), x in zip(names, xs):
        box(ax, x, y, w, h, t, b, C["primary"] if t != "Running" else C["warm"],
            C["primary"] if t != "Running" else C["warm"])
    fwd = ["load", "create", "start"]
    back = ["close", "dispose", "stop"]
    for i in range(3):
        x0, x1 = xs[i] + w, xs[i + 1]
        arrow(ax, (x0 + 0.02, y + h - 0.35), (x1 - 0.02, y + h - 0.35), C["primary"], fwd[i], (x0 + (x1 - x0) / 2,
              y + h - 0.3))
        arrow(ax, (x1 - 0.02, y + 0.3), (x0 + 0.02, y + 0.3), C["neutral"], back[i], (x0 + (x1 - x0) / 2, y - 0.35))
    arrow(ax, (xs[3] + w / 2, y + h + 0.02), (xs[1] + w / 2, y + h + 0.02), C["purple"],
          "reset request, or a new rate or buffer size: stop, dispose, close, then load again", (5.95, y + h + 0.75),
          rad=0.25)
    badge(ax, 11.1, 4.35, "Proposed")
    save(fig, "framework_asio_lifecycle")


def settings():
    fig, ax = plt.subplots(figsize=(7.0, 3.6))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.1)
    ax.axis("off")
    box(ax, 0.1, 3.55, 2.3, 1.25, "Driver list", "Windows audio,\nor ASIO", C["primary"], C["primary"])
    box(ax, 2.9, 3.55, 2.3, 1.25, "ASIO driver", "One list for both\ndirections", C["primary"], C["primary"])
    box(ax, 5.7, 3.55, 2.3, 1.25, "Driver loaded", "Channels, rates,\nsizes, latencies", C["purple"], C["purple"])
    box(ax, 5.7, 1.45, 2.3, 1.35, "One size only", "Shown read-only;\nthe driver's settings\nwindow changes it",
        C["warm"], C["warm"])
    box(ax, 2.9, 1.45, 2.3, 1.35, "Rate and buffer", "The rates it accepts,\nthe sizes it offers",
        C["primary"], C["primary"])
    box(ax, 0.1, 1.45, 2.3, 1.35, "Open", "Both directions on\none driver", C["cool"], C["cool"])
    box(ax, 0.1, 0.05, 2.3, 0.95, "Status", "Driver, buffer,\nlatencies", C["neutral"])
    arrow(ax, (2.42, 4.15), (2.88, 4.15), C["primary"])
    arrow(ax, (5.22, 4.15), (5.68, 4.15), C["primary"])
    arrow(ax, (6.85, 3.53), (6.85, 2.82), C["warm"], "one size", (6.95, 3.05), ha="left")
    arrow(ax, (5.68, 3.75), (5.22, 2.6), C["primary"], "otherwise", (5.0, 3.15), ha="right")
    arrow(ax, (8.02, 2.1), (8.02, 3.53), C["purple"], "reset request:\nloaded again", (8.6, 2.55), ha="left", rad=0.6)
    arrow(ax, (2.88, 2.1), (2.42, 2.1), C["cool"])
    arrow(ax, (5.68, 1.8), (5.22, 1.8), C["warm"], "size as set", (5.45, 1.25))
    arrow(ax, (1.25, 1.43), (1.25, 1.02), C["neutral"])
    badge(ax, 9.9, 5.05, "Proposed; the buffer control is decision D6")
    save(fig, "framework_asio_settings")


def main():
    style()
    structure()
    lifecycle()
    settings()


if __name__ == "__main__":
    main()
