"""Figure 13 of the frame-drops note (e2x2_frame_drops.md, Section 10.1): for each sampling rate the E2x2 offers, how
late a playback packet may come before the device's FIFO runs dry, and how long the silence lasts that an underflow
then inserts, by XMOS's reference firmware (lib_xua v3.5.1), whose prefill is sized from the highest rate. The numbers
come from prefill_by_rate.py beside this script (Table 23 of the note); nothing is measured. The plot follows the
plotting note (Arial, the palette, legend and notes outside the axes, 600 dpi PNG and PDF).

Outputs: the PNG the note embeds, ../../figures/framework_e2x2_prefill_by_rate.png, and the PDF in
../../research_records/e2x2_link/slip_test/local/figures/, which .gitignore keeps out of the repository.

    python fig_prefill_by_rate.py"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from prefill_by_rate import MICROFRAME_US, RATES, packets_to_prefill, prefill_bytes

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "e2x2_link" / "slip_test" / "local" / "figures"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}  # the plotting note's palette


def style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def main():
    style()
    n = np.array([packets_to_prefill(fs) for fs in RATES])
    margin_us = (n - 1) * MICROFRAME_US
    silence_us = n * MICROFRAME_US
    x = np.arange(len(RATES))
    w = 0.36

    fig = plt.figure(figsize=(4.2 + 2.2, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.2])
    notes.axis("off")
    ax.bar(x - w / 2, margin_us, w, color=COLORS["primary"], label="Lateness a packet may have")
    ax.bar(x + w / 2, silence_us, w, color=COLORS["warm_accent"], label="Silence an underflow inserts")
    for xi, k in zip(x, n):
        ax.annotate(f"{k}", (xi + w / 2, k * MICROFRAME_US), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom")
    ax.set_xticks(x, [f"{fs / 1000:g}" for fs in RATES])
    ax.set_xlabel("Sampling rate (kHz)")
    ax.set_ylabel("Time (µs)")
    ax.set_ylim(0, 700)

    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    p = prefill_bytes()
    notes.annotate("\n".join([
        "XMOS's reference firmware,",
        "lib_xua v3.5.1, inferred for",
        "the E2x2; not measured.",
        f"Prefill {p} bytes at every rate,",
        "from the highest rate, 192 kHz,",
        "6 channels of 4 bytes.",
        "One packet per 125 µs; the",
        "number over each red bar is",
        "the packets the FIFO must",
        "hold before it plays again."]),
        xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
        linespacing=1.5)

    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_e2x2_prefill_by_rate.png", dpi=600)
    fig.savefig(LOCAL / "framework_e2x2_prefill_by_rate.pdf")
    plt.close(fig)
    print("wrote", FIG / "framework_e2x2_prefill_by_rate.png", "and", LOCAL / "framework_e2x2_prefill_by_rate.pdf")


if __name__ == "__main__":
    main()
