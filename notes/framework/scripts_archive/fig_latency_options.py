"""Figure 10 of the framework plan: capture latency L_c = T_p + T_w (Eq. 11, largest value) and slack for the ways
of capturing in Table 22, on a logarithmic axis.

Values: device period T_p 10 ms (default) or 2 ms (minimum) of the built-in microphone; wait T_w = 0 in event-driven
mode (scheduling only) and up to the poll interval in timer-driven mode; slack about one period in event-driven
exclusive mode, the buffer length minus one period in shared event-driven mode (buffer of 1056 frames = 22 ms), and
the buffer length minus the poll interval in timer-driven mode (buffer 200 ms).
Style: Arial, 8 pt, notes outside the axes, 600 dpi PNG and PDF.  Run:  python fig_latency_options.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "cool_accent": "#477A57", "annotation": "#767676", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}

# (label, T_p ms, T_w max ms, slack ms)
OPTIONS = [
    ("Exclusive, event-driven,\ndefault period", 10.0, 0.0, 10.0),
    ("Exclusive, event-driven,\nminimum period", 2.0, 0.0, 2.0),
    ("Exclusive, timer-driven,\ndefault period, 2-ms poll", 10.0, 2.0, 200.0 - 2.0),
    ("Exclusive, timer-driven,\nminimum period, 1-ms poll\n(not tried)", 2.0, 1.0, 200.0 - 1.0),
    ("Shared, event-driven", 10.0, 0.0, 22.0 - 10.0),
    ("Shared, timer-driven,\n2-ms poll", 10.0, 2.0, 200.0 - 2.0),
]


def configure():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure()
    w, h, panel = 4.2, 3.24, 1.9
    fig = plt.figure(figsize=(w + panel, h), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[w, panel])
    notes.axis("off")
    y = np.arange(len(OPTIONS))[::-1]
    latency = np.array([o[1] + o[2] for o in OPTIONS])
    slack = np.array([o[3] for o in OPTIONS])
    ax.barh(y + 0.18, latency, height=0.34, color=COLORS["primary"], label="Capture latency $L_c$ (largest)")
    ax.barh(y - 0.18, slack, height=0.34, color=COLORS["cool_accent"], label="Slack before frames are lost")
    ax.set_xscale("log")
    ax.set_xlim(1, 1000)
    ax.set_yticks(y)
    ax.set_yticklabels([o[0] for o in OPTIONS])
    ax.set_xlabel("Time (ms)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join([
        "Built-in microphone, 48 kHz:",
        "device period 10 ms by default,",
        "2 ms at the minimum;",
        "long buffers 200 ms",
        "$L_c = T_p + T_w$ (Eq. 11)",
    ]), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
        linespacing=1.5)
    fig.savefig(FIG / "framework_latency_options.png", dpi=600)
    fig.savefig(FIG / "framework_latency_options.pdf")
    plt.close(fig)
    print("saved framework_latency_options")


if __name__ == "__main__":
    main()
