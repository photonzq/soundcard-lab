"""Figure 153 of the plan (Section 47): one room's scatter of EDT, T20 and T30 against the band's bandwidth-time product
B T, with k / sqrt(B T) (Eq. 227), and the bias of T30's mean, over ISO 3382's range on the curve itself and over the
fixed window, with Jensen's term (sd / T)^2 (Eq. 228) and the fits c / (B T) (Eq. 229). Data: room_stats_data.py
(1000 rooms, room_acoustics_stats.cpp). Output: ../figures/framework_room_stats.png and .pdf."""

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.container import ErrorbarContainer
from matplotlib.ticker import LogFormatterMathtext

from room_stats_data import BANDS, FIXED_BIAS, FIXED_SE, SD, T, T30_BIAS, T30_SE, band_width, constant, inverse_bt_fit

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E",
    "neutral": "#4D4D4D",
    "warm_accent": "#9E403D",
    "cool_accent": "#477A57",
    "annotation": "#767676",
    "text": "#272727",
    "axes": "#000000",
    "background": "#FFFFFF",
}


def configure_plot_style() -> None:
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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main() -> None:
    configure_plot_style()
    bt = np.array([band_width(i) * T for i in range(len(BANDS))])
    line_bt = np.logspace(np.log10(25.0), np.log10(3.0e4), 200)
    fig = plt.figure(figsize=(6.2, 5.0), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, width_ratios=[3.9, 2.3])
    ax_sd = fig.add_subplot(grid[0, 0])
    ax_bias = fig.add_subplot(grid[1, 0])
    notes_sd = fig.add_subplot(grid[0, 1])
    notes_bias = fig.add_subplot(grid[1, 1])
    for a in (notes_sd, notes_bias):
        a.axis("off")

    # one room's scatter
    series = [("EDT", COLORS["warm_accent"], "s"), ("T20", COLORS["cool_accent"], "^"), ("T30", COLORS["primary"], "o")]
    label_tex = {"EDT": r"$\mathrm{EDT}$", "T20": r"$T_{20}$", "T30": r"$T_{30}$"}
    for name, color, marker in series:
        k = constant(name)
        ax_sd.plot(bt, 100 * np.array(SD[name]), marker, color=color, markersize=4, linestyle="none",
                   label=label_tex[name] + ", one room")
        ax_sd.plot(line_bt, 100 * k / np.sqrt(line_bt), linestyle=(0, (5, 2)), linewidth=1.5, color=color,
                   label=rf"${k:.2f}\,/\sqrt{{BT}}$")
    ax_sd.set_xscale("log")
    ax_sd.set_yscale("log")
    ax_sd.xaxis.set_major_formatter(LogFormatterMathtext())
    ax_sd.set_xlabel(r"Bandwidth times reverberation time, $BT$")
    ax_sd.set_ylabel(r"Standard deviation of one room, $\sigma/T$ (%)")
    ax_sd.set_ylim(0.2, 50)
    ax_sd.set_yticks([0.3, 1, 3, 10, 30])
    ax_sd.set_yticklabels(["0.3", "1", "3", "10", "30"])
    ax_sd.text(0.03, 0.05, "(a)", transform=ax_sd.transAxes)

    # the bias of T30's mean
    c_iso = inverse_bt_fit(T30_BIAS, T30_SE)
    c_fix = inverse_bt_fit(FIXED_BIAS, FIXED_SE)
    k30 = constant("T30")
    ax_bias.errorbar(bt, 100 * np.array(T30_BIAS), yerr=100 * np.array(T30_SE), fmt="o", color=COLORS["primary"],
                     markersize=4, capsize=2, elinewidth=1.0, label=r"$T_{30}$, ISO range on the curve")
    ax_bias.errorbar(bt * 1.08, 100 * np.array(FIXED_BIAS), yerr=100 * np.array(FIXED_SE), fmt="o",
                     color=COLORS["warm_accent"], markerfacecolor="white", markersize=4, capsize=2, elinewidth=1.0,
                     label=r"$T_{30}$, fixed window")
    ax_bias.plot(line_bt, 100 * c_iso / line_bt, linestyle=(0, (5, 2)), linewidth=1.5, color=COLORS["primary"],
                 label=rf"${c_iso:.2f}\,/\,(BT)$")
    ax_bias.plot(line_bt, 100 * c_fix / line_bt, linestyle=(0, (5, 2)), linewidth=1.5, color=COLORS["warm_accent"],
                 label=rf"${c_fix:.2f}\,/\,(BT)$")
    ax_bias.plot(line_bt, 100 * k30 ** 2 / line_bt, linestyle="-", linewidth=1.5, color=COLORS["neutral"],
                 label=rf"Jensen, $(\sigma/T)^2 = {k30 ** 2:.2f}\,/\,(BT)$")
    ax_bias.axhline(0.0, color=COLORS["annotation"], linewidth=0.8, zorder=0)
    ax_bias.set_xscale("log")
    ax_bias.xaxis.set_major_formatter(LogFormatterMathtext())
    ax_bias.set_xlim(ax_sd.get_xlim())
    ax_bias.set_ylim(-0.4, 3.2)
    ax_bias.set_xlabel(r"Bandwidth times reverberation time, $BT$")
    ax_bias.set_ylabel(r"Bias of the mean of $T_{30}$ (%)")
    ax_bias.text(0.03, 0.05, "(b)", transform=ax_bias.transAxes)

    for ax, notes in ((ax_sd, notes_sd), (ax_bias, notes_bias)):
        handles, labels = ax.get_legend_handles_labels()
        order = sorted(range(len(handles)), key=lambda i: not isinstance(handles[i], ErrorbarContainer))  # points first
        notes.legend([handles[i] for i in order], [labels[i] for i in order], loc="upper left",
                     bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    notes_sd.annotate("1000 rooms, $T = 0.8$ s\npoints: broadband and\noctaves 63 Hz to 8 kHz",
                      xy=(0.0, 0.0), xycoords=notes_sd.get_legend(), xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    notes_bias.annotate("error bars: one standard\nerror of the mean\nfixed window drawn\n8 % to the right",
                        xy=(0.0, 0.0), xycoords=notes_bias.get_legend(), xytext=(0, -10), textcoords="offset points",
                        ha="left", va="top", linespacing=1.5)

    out = Path(__file__).resolve().parent.parent / "figures" / "framework_room_stats"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print(f"wrote {out.name}.png and .pdf")


if __name__ == "__main__":
    main()
