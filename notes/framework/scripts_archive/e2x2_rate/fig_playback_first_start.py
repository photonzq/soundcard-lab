"""Figure 191 of the plan (framework_plan.md, Section 75.14): the first milliseconds of the E2x2's two streams under
Linux at 192 kHz, with the playback-first flag cleared and set, drawn from the kernel's rules rather than from a
recording. Each box is one packet, one microframe of 125 us; shading alternates by transfer of 8 packets.

- Capture: the endpoint 0x81 starts at time 0 with its 12 transfers (sound/usb/endpoint.c, snd_usb_endpoint_start,
  the loop from line 1602 [U20]); the first transfer completes after 8 microframes.
- Playback with the flag cleared: no transfer goes out at the start (endpoint.c, lines 1596 to 1600); the first is
  queued when the first capture transfer completes (snd_usb_handle_sync_urb, line 1749 on, and
  snd_usb_queue_pending_output_urbs, line 466 on), and the host controller starts a transfer on an empty ring at the
  current microframe plus its scheduling threshold plus XHCI_CFC_DELAY, 10 microframes, rounded up to a 1 ms frame
  (drivers/usb/host/xhci-ring.c, lines 4314 to 4321; xhci.h, line 1695 [U18]). Queued at microframe 8, it starts at
  24 for a threshold of up to 6 microframes (8 + 6 + 10 = 24) and at 32 for a larger one; the figure draws 24.
- Playback with the flag set: all 12 transfers are submitted at the playback's prepare, just before the capture's
  (sound/usb/pcm.c, lines 711 to 714 and start_endpoints, lines 291 and 300 [U25]), so both start on the same frame;
  their 96 packets carry the nominal 24 frames (endpoint.c, lines 222 to 233 and synced_next_packet_size).

The plot follows the plotting note (Arial, the palette, legend and notes outside the axes, 600 dpi PNG and PDF).

    python fig_playback_first_start.py"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "annotation": "#767676",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}

PACKETS_PER_TRANSFER = 8  # sound/usb/endpoint.c, lines 1196 to 1202: 1 ms transfers at high speed [U20]
X_END = 44  # microframes drawn after the capture's first packet
FIRST_PLAYBACK_NO_FLAG = 24  # 8 (first capture transfer done) + threshold <= 6 + 10, rounded up to a frame (above)
ROWS = [  # (label, first microframe, colour)
    ("Capture,\nboth cases", 0, COLORS["primary"]),
    ("Playback,\nflag cleared", FIRST_PLAYBACK_NO_FLAG, COLORS["warm_accent"]),
    ("Playback,\nflag set", 0, COLORS["cool_accent"]),
]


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
    fig = plt.figure(figsize=(4.2 + 2.3, 2.6), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.3])
    notes.axis("off")
    n_rows = len(ROWS)
    for row, (label, first, color) in enumerate(ROWS):
        y = n_rows - 1 - row
        for k in range(first, X_END):
            shade = 1.0 if ((k - first) // PACKETS_PER_TRANSFER) % 2 == 0 else 0.55
            ax.broken_barh([(k + 0.08, 0.84)], (y - 0.3, 0.6), facecolors=color, alpha=shade, linewidth=0)
    capture_y, cleared_y = n_rows - 1, n_rows - 2
    ax.annotate("", xy=(FIRST_PLAYBACK_NO_FLAG, cleared_y + 0.34), xytext=(PACKETS_PER_TRANSFER, capture_y - 0.34),
                arrowprops=dict(arrowstyle="->", color=COLORS["annotation"], linewidth=0.9))
    ax.set_yticks(range(n_rows))
    ax.set_yticklabels([r[0] for r in ROWS][::-1])
    ax.set_ylim(-0.6, n_rows - 0.4)
    ax.set_xlim(-1, X_END)
    ax.set_xticks(range(0, X_END + 1, PACKETS_PER_TRANSFER))
    ax.set_xticklabels([f"{k // PACKETS_PER_TRANSFER}" for k in range(0, X_END + 1, PACKETS_PER_TRANSFER)])
    ax.set_xlabel("Time after the capture's first packet (ms)")
    handles = [Patch(facecolor=COLORS["text"], alpha=1.0, label="One packet, 125 µs;\nshading changes every\ntransfer of 8 packets")]
    leg = notes.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0,
                       handlelength=1.0)
    text = "\n".join([
        "Flag cleared: the first playback",
        "transfer is queued when the first",
        "capture transfer completes (arrow)",
        "and starts on the next 1 ms frame",
        "at least 10 microframes plus the",
        "controller's threshold later.",
        "Flag set: 12 playback transfers of",
        "nominal 24-frame packets start",
        "with the capture.",
    ])
    notes.annotate(text, xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left",
                   va="top", linespacing=1.5)
    FIG.mkdir(exist_ok=True)
    for ext, kw in ((".png", {"dpi": 600}), (".pdf", {})):
        fig.savefig(FIG / f"framework_e2x2_playback_first_start{ext}", **kw)
    plt.close(fig)
    print("wrote", FIG / "framework_e2x2_playback_first_start.png")


if __name__ == "__main__":
    main()
