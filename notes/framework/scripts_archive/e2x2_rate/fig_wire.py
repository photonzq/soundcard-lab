"""Figure 171 of the plan (framework_plan.md, Section 69.5): a slip seen on the USB wire. Top, channel 3 of the playback
packets the host submitted to the E2x2 around the slip's time; bottom, channel 3 of the capture packets the device
returned (its digital loop of output 3), with the 48 zero frames. Each trace is drawn against its own frame count, in
milliseconds: the playback from its first frame submitted at or after the packet time of the returned zeros, the capture
from the first zero. Data: usb_2.pcap.window.npz written by pcap_slip2.py from the usbmon capture of opening 2. The plot
follows the plotting note (Arial, the palette, notes outside the axes, 600 dpi PNG and PDF).

    python fig_wire.py <usb_2.pcap.window.npz>"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "highlight": "#EED671", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}
HIGHLIGHT_ALPHA = 0.24
LW = 1.5
RATE = 192000.0


def configure_plot_style():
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
    configure_plot_style()
    z = np.load(sys.argv[1])
    t_slip = float(z["t_slip"])
    o, ot = z["out_samples"][:, 1], z["out_t"]
    i, it = z["in_samples"][:, 1], z["in_t"]
    zero = np.abs(i) == 0
    k = 0
    while k < len(i):  # the first run of 8 or more zeros
        if zero[k] and np.all(zero[k:k + 8]):
            break
        k += 1
    n_run = int(np.argmin(zero[k:])) if not np.all(zero[k:]) else len(i) - k
    o0 = int(np.flatnonzero(ot >= t_slip - 1e-9)[0])
    xo = (np.arange(len(o)) - o0) / RATE * 1e3
    xi = (np.arange(len(i)) - k) / RATE * 1e3
    fig = plt.figure(figsize=(4.2 + 2.0, 2 * 1.75), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[4.2, 2.0])
    a1, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    nax = fig.add_subplot(gs[:, 1])
    nax.axis("off")
    h1, = a1.plot(xo, o, color=COLORS["warm_accent"], lw=LW, label="Sent by the host: playback, channel 3")
    a2.axvspan(0.0, n_run / RATE * 1e3, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    h2, = a2.plot(xi, i, color=COLORS["primary"], lw=LW, label="Returned by the device: capture, channel 3")
    for ax, lab in ((a1, "Frames from the packet at the slip (ms)"), (a2, "Frames from the first zero (ms)")):
        ax.set_xlim(-2.0, 2.0)
        ax.set_ylim(-0.36, 0.36)
        ax.set_xlabel(lab)
        ax.set_ylabel("Sample (FS)")
    span = plt.Rectangle((0, 0), 1, 1, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0)
    leg = nax.legend([h1, h2, span], [h1.get_label(), h2.get_label(), f"The {n_run} zero frames"],
                     loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    nax.annotate("\n".join(["usbmon capture of USB bus 3,",
                            "Topping E2x2 at 192 kHz;",
                            "the host's playback ran on",
                            "without a gap or a zero run"]),
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_e2x2_wire.png", dpi=600)
    fig.savefig(FIG / "framework_e2x2_wire.pdf")
    plt.close(fig)
    print(f"wrote figures/framework_e2x2_wire.png and .pdf (zero run {n_run} frames)")


if __name__ == "__main__":
    main()
