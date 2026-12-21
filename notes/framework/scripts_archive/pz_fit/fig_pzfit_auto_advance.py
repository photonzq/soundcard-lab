"""Figure 370 of plan Section 118: the E2x2's analog loop measured from 1 Hz to 95 kHz
(research_records/pz_fit/local/example_loop_1hz_95khz_stepped.json) from 5 to 85 kHz, its gain relative to 1 kHz
(interpolated in log f) and its phase as aligned, against one pole whose gain at the point nearest 42 kHz equals the
measured droop (Eq. 474): in the left half-plane, where it lags, and mirrored into the right, where it leads.
The 95 kHz point (on the converters' edge, -12.7 dB) lies outside the axes.
The PNG (600 dpi) into notes/framework/figures, the PDF into the ignored research_records/pz_fit/local/.

Run:  python fig_pzfit_auto_advance.py
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIGURES = FW / "figures"
LOCAL = FW / "research_records" / "pz_fit" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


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
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure_plot_style()
    result = json.loads((LOCAL / "example_loop_1hz_95khz_stepped.json").read_text(encoding="utf-8"))
    rows = result["rows"]
    f = np.asarray(rows[0], dtype=float)
    gain_db = np.asarray(rows[1], dtype=float)
    phase = np.asarray(rows[2], dtype=float)
    rel = gain_db - np.interp(np.log(1000.0), np.log(f), gain_db)

    # Eq. 474: one pole at -a or +a has the gain 1/sqrt(1 + (f/a)^2); a from the droop at the point nearest 42 kHz
    i = int(np.argmin(np.abs(f - 42e3)))
    a = f[i] / np.sqrt(10 ** (-rel[i] / 10) - 1)
    sel = (f >= 5e3) & (f <= 86e3)
    ff = np.linspace(0, 86e3, 400)
    pole_db = -10 * np.log10(1 + (ff / a) ** 2)
    pole_deg = np.degrees(np.arctan(ff / a))

    fig = plt.figure(figsize=(4.2 + 2.2, 3.6), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, width_ratios=[4.2, 2.2])
    ax_g = fig.add_subplot(grid[0, 0])
    ax_p = fig.add_subplot(grid[1, 0], sharex=ax_g)
    notes_ax = fig.add_subplot(grid[:, 1])
    notes_ax.axis("off")

    ax_g.plot(ff / 1e3, pole_db, color=COLORS["neutral"], linewidth=1.5, label=f"One pole, $a$ = {a / 1e3:.1f} kHz")
    ax_g.plot(f[sel] / 1e3, rel[sel], "o", color=COLORS["primary"], markersize=3, label="Measured")
    ax_g.set_ylabel("Gain re 1 kHz (dB)")
    ax_g.tick_params(labelbottom=False)
    ax_p.plot(ff / 1e3, -pole_deg, color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)),
              label="Pole at $-a$, stable: lag")
    ax_p.plot(ff / 1e3, pole_deg, color=COLORS["cool_accent"], linewidth=1.5, linestyle="-.",
              label="Pole at $+a$, mirrored: lead")
    ax_p.plot(f[sel] / 1e3, phase[sel], "o", color=COLORS["primary"], markersize=3, label="Measured")
    ax_p.axhline(0, color=COLORS["annotation"], linewidth=0.6)
    ax_p.set_xlim(0, 86)
    ax_p.set_xlabel(r"Frequency, $f$ (kHz)")
    ax_p.set_ylabel(r"Phase, $\varphi$ ($^\circ$)")

    handles = ax_g.get_legend_handles_labels()[0][1:] + ax_g.get_legend_handles_labels()[0][:1]
    labels = ax_g.get_legend_handles_labels()[1][1:] + ax_g.get_legend_handles_labels()[1][:1]
    h_p, l_p = ax_p.get_legend_handles_labels()
    leg = notes_ax.legend(handles + h_p[:2], [labels[0], labels[1] + ": its gain"] + l_p[:2], loc="upper left",
                          bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    notes = [f"$a$ from the droop at {f[i] / 1e3:.1f} kHz,",
             f"{rel[i]:.3f} dB; there the pole's".replace("-", "\u2212"),
             rf"phase is $\mp${np.degrees(np.arctan(f[i] / a)):.1f}$^\circ$, the point's",
             rf"{phase[i]:+.1f}$^\circ$"]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "framework_pzfit_auto_advance.png", dpi=600)
    fig.savefig(LOCAL / "framework_pzfit_auto_advance.pdf")
    plt.close(fig)
    print(f"Figure 370: a = {a:.1f} Hz from {f[i]:.1f} Hz, {rel[i]:.4f} dB; the pole's phase there "
          f"{np.degrees(np.arctan(f[i] / a)):.3f} deg, the point's {phase[i]:.3f} deg; {int(sel.sum())} points shown")


if __name__ == "__main__":
    main()
