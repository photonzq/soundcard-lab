"""Figure and check runner: data rates of spectrogram rows and colour-graded snapshots sent to a web page.

Rates follow Eqs. (24) and (25) of the note:
    spectrogram rows      R_row  = N_bins * b * f_row
    density snapshots     R_snap = N_x * N_y * b * f_frame * c
with N_bins bins per row, b bytes per value, f_row rows per second (8192-point FFT at 75 % overlap and 192 kHz gives
f_row = 192000 / 2048 = 93.75 per second), N_x x N_y the snapshot size, f_frame the snapshots per second and c the
compressed fraction (c = 149.2 / 512 = 0.291, zlib level 1 on the synthetic 1024 x 512 snapshot of
image_display_benchmark.py; real content compresses differently). The raw two-channel stream (Eq. 16) is shown for
comparison, and the nominal line rates of 100 Mbit/s and 1 Gbit/s Ethernet are marked.

Writes figures/image_data_rates.png (600 dpi) and .pdf.
Run:  python fig_image_data_rates.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter  # noqa: E402

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
    "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "image_data_rates"

F_ROW = 192_000 / 2048
C_ZLIB = 149.2 / 512


def mbit(bytes_per_s):
    return bytes_per_s * 8 / 1e6


ROWS = [
    ("Spectrogram rows, 4097 bins, 32-bit float", mbit(4097 * 4 * F_ROW), COLORS["primary"]),
    ("Spectrogram rows, 4097 bins, 8-bit", mbit(4097 * 1 * F_ROW), COLORS["primary"]),
    ("Spectrogram rows, 1600 screen columns, 8-bit", mbit(1600 * 1 * F_ROW), COLORS["primary"]),
    ("Density snapshot 1600 x 512, 8-bit, 30 per s", mbit(1600 * 512 * 30), COLORS["warm_accent"]),
    ("Density snapshot 1600 x 512, 8-bit, 10 per s", mbit(1600 * 512 * 10), COLORS["warm_accent"]),
    ("The same compressed (zlib), 30 per s", mbit(1600 * 512 * 30 * C_ZLIB), COLORS["warm_accent"]),
    ("The same compressed (zlib), 10 per s", mbit(1600 * 512 * 10 * C_ZLIB), COLORS["warm_accent"]),
    ("Raw stream, 2 channels, 192 kHz, 32-bit", mbit(2 * 192_000 * 4), COLORS["neutral"]),
]


def checks():
    ok = True
    for name, value, ref, tol in (
            ("row rate f_row (1/s)", F_ROW, 93.75, 1e-9),
            ("8-bit full rows (Mbit/s)", ROWS[1][1], 4097 * 93.75 * 8 / 1e6, 1e-9),
            ("raw stream (Mbit/s), Eq. 16", ROWS[-1][1], 12.288, 1e-9),
            ("density 10 per s (Mbit/s)", ROWS[4][1], 65.536, 1e-9)):
        good = abs(value - ref) <= tol
        ok &= good
        print(f"  {'ok  ' if good else 'FAIL'} {name}: value {value:.6g}, reference {ref:.6g}, tolerance {tol:g}")
    return ok


def main():
    ok = checks()
    for name, v, _ in ROWS:
        print(f"   {name:<48s} {v:9.2f} Mbit/s")
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })
    fig = plt.figure(figsize=(6.2, 3.0), constrained_layout=True)
    ax, notes_ax = fig.subplots(2, 1, height_ratios=[2.7, 0.3])
    notes_ax.axis("off")
    y = np.arange(len(ROWS))[::-1]
    for yi, (name, v, c) in zip(y, ROWS):
        ax.barh(yi, v, height=0.55, color=c, alpha=0.8, linewidth=0)
    ax.axvline(100, color=COLORS["annotation"], linestyle=(0, (5, 2)), linewidth=1.5,
               label="100 Mbit/s Ethernet, nominal")
    ax.axvline(1000, color=COLORS["annotation"], linestyle=":", linewidth=1.5, label="1 Gbit/s Ethernet, nominal")
    ax.set_xscale("log")
    ax.set_xlim(0.5, 3000)
    ax.xaxis.set_major_locator(FixedLocator([1, 10, 100, 1000]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in ROWS])
    ax.set_ylim(-0.6, len(ROWS) - 0.4)
    ax.set_xlabel("Data rate (Mbit/s)")
    notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                    borderaxespad=0.0, borderpad=0.0, ncol=2)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", OUT.with_suffix(".png"), "| checks", "passed" if ok else "FAILED")


if __name__ == "__main__":
    main()
