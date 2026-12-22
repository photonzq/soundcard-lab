"""Figure 418 of plan Section 143: what an automatic source level does, on a made-up device whose response has a peak
of +20 dB at 200 Hz and a dip of -40 dB at 3 kHz on a flat 0 dB (two peaking biquads, Eq. 524's analog prototype). At a
constant drive of -20 dBFS the response input reads the response shifted by -20 dB: 0 dBFS, full scale, at the peak and
-60 dBFS in the dip. With the automatic level holding the response input at -30 dBFS (the target, a band of +-1 dB),
the drive follows the response's mirror image, Eq. 523, down to -50 dBFS at the peak, and is held at its ceiling of
-6 dBFS in the dip, where the response input then reads -46 dBFS, 14 dB above the constant drive's. The levels are
those a linear device and one correction give; the device is made up, not measured. Prints the levels it quotes.

The plotting follows python_plotting_guide_to_AI.md. PNG to ../../figures/framework_auto_level_example.png (600 dpi);
PDF to ../../research_records/hp_autolevel/local/.

Run:  python fig_auto_level_example.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
FIGURES = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "hp_autolevel" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
HIGHLIGHT_ALPHA = 0.24
COLOR_CYCLE = [COLORS[k] for k in ("primary", "warm_accent", "cool_accent", "purple_accent", "teal_accent")]
LW = 1.5
DASH = (0, (5, 2))


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.prop_cycle": plt.cycler(color=COLOR_CYCLE), "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})


def peaking_db(f, f0, gain_db, q):
    """|H| in dB of the analog peaking prototype H(s) = (s^2 + s (A/Q) w0 + w0^2) / (s^2 + s w0/(A Q) + w0^2),
    A = 10^(G/40): G dB at f0, 0 dB far from it (Eq. 524)."""
    a = 10.0 ** (gain_db / 40.0)
    s = 1j * f / f0  # frequencies in units of f0
    h = (s * s + s * a / q + 1.0) / (s * s + s / (a * q) + 1.0)
    return 20.0 * np.log10(np.abs(h))


def main():
    configure_plot_style()
    f = np.logspace(np.log10(20.0), np.log10(20000.0), 2000)
    g = peaking_db(f, 200.0, 20.0, 4.0) + peaking_db(f, 3000.0, -40.0, 3.0)  # the made-up device, dB
    drive_const = np.full_like(f, -20.0)
    resp_const = drive_const + g
    target, tol, ceiling = -30.0, 1.0, -6.0
    drive_auto = np.minimum(target - g, ceiling)  # Eq. 523 after one correction, for a linear device
    resp_auto = drive_auto + g
    i_peak, i_dip = int(np.argmax(g)), int(np.argmin(g))
    print(f"peak {g[i_peak]:+.2f} dB at {f[i_peak]:.0f} Hz, dip {g[i_dip]:+.2f} dB at {f[i_dip]:.0f} Hz")
    print(f"constant: response {resp_const[i_peak]:+.2f} dBFS at the peak, {resp_const[i_dip]:+.2f} in the dip")
    print(f"auto: drive {drive_auto[i_peak]:+.2f} dBFS at the peak, {drive_auto[i_dip]:+.2f} in the dip; response "
          f"{resp_auto[i_dip]:+.2f} dBFS in the dip, {resp_auto[i_dip] - resp_const[i_dip]:+.2f} dB above constant")
    held = drive_auto >= ceiling - 1e-9
    edges = f[np.flatnonzero(np.diff(held.astype(int)))]
    print(f"the ceiling holds from {edges[0]:.0f} Hz to {edges[1]:.0f} Hz")

    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes_ax.axis("off")
    ax.axhspan(target - tol, target + tol, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0,
               label="_nolegend_", zorder=0)
    ax.axvspan(edges[0], edges[1], color=COLORS["grey_accent"], alpha=0.10, linewidth=0, label="_nolegend_",
               zorder=0)
    ax.plot(f, resp_const, color=COLORS["neutral"], lw=LW, label="Response input, constant drive")
    ax.plot(f, drive_const, color=COLORS["neutral"], lw=LW, ls=DASH, label="Drive, constant")
    ax.plot(f, resp_auto, color=COLORS["primary"], lw=LW, label="Response input, automatic level")
    ax.plot(f, drive_auto, color=COLORS["warm_accent"], lw=LW, ls=DASH, label="Drive, automatic level")
    ax.axhline(0.0, color=COLORS["annotation"], lw=0.8, ls=":", label="_nolegend_")
    ax.set_xscale("log")
    ax.set_xlim(20.0, 20000.0)
    ax.set_ylim(-70.0, 5.0)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Level (dBFS)")
    ax.text(25.0, 1.5, "full scale", color=COLORS["annotation"], va="bottom", ha="left")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["Made-up device: +20 dB at 200 Hz,", "$-$40 dB at 3 kHz, 0 dB elsewhere", "",
             "Automatic level: target $-$30 dBFS", "at the response input, $\\pm$1 dB", "(yellow band); drive ceiling",
             "$-$6 dBFS, reached in the grey band", "", "Constant drive: $-$20 dBFS"]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIGURES.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "framework_auto_level_example.png", dpi=600)
    fig.savefig(LOCAL / "framework_auto_level_example.pdf")
    plt.close(fig)
    print("written framework_auto_level_example.png")


if __name__ == "__main__":
    main()
