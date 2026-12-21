"""Figure 366 of plan Section 115: the phase of response A of Section 111.3 (gateway/checks/data/pzfit_reference.json)
as the 1k Norm switch showed it before, divided by its value at 1 kHz, and as it shows it now, as measured. A's delay
of 0.25 ms (Table 290) is taken out, so that the phase stays within a few hundred degrees. The value at 1 kHz is
interpolated against log f between A's two points either side, as fra_math.js's responseAt does it; the phase is
unwrapped from A's first point, as the page unwraps it.

The PNG (600 dpi) into notes/framework/figures, the PDF into the ignored research_records/fra_norm/local/.

Run:  python fig_fra_norm_gain_only.py
"""
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
REPO = FW.parents[1]
FIGURES = FW / "figures"
LOCAL = FW / "research_records" / "fra_norm" / "local"
DELAY_S = 0.25e-3  # A's delay (Table 290)

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "annotation": "#767676",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
LINEWIDTH = 1.5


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


def at_1k(f, v):
    """The value at 1 kHz, linear against log f between the points either side (responseAt)."""
    k = int(np.searchsorted(f, 1000.0))
    t = math.log(1000.0 / f[k - 1]) / math.log(f[k] / f[k - 1])
    return v[k - 1] + t * (v[k] - v[k - 1])


def main():
    configure_plot_style()
    ref = json.loads((REPO / "gateway" / "checks" / "data" / "pzfit_reference.json").read_text(encoding="utf-8"))
    c = ref["cases"]["A"]
    f = np.array(c["f"], dtype=float)
    h = (np.array(c["re"]) + 1j * np.array(c["im"])) * np.exp(2j * np.pi * f * DELAY_S)  # the delay taken out
    gain = 20 * np.log10(np.abs(h))
    phase = np.degrees(np.unwrap(np.angle(h)))  # from the first point, as the page unwraps it
    g1k, p1k = at_1k(f, gain), at_1k(f, phase)
    before, now = phase - p1k, phase

    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes_ax.axis("off")
    ax.semilogx(f, now, color=COLORS["primary"], linewidth=LINEWIDTH, label="Now: as measured")
    ax.semilogx(f, before, color=COLORS["warm_accent"], linewidth=LINEWIDTH, linestyle=(0, (5, 2)),
                label=r"Before: less $\varphi(1\,\mathrm{kHz})$")
    ax.axvline(1000.0, color=COLORS["annotation"], linewidth=0.8, label="_nolegend_", zorder=0)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Phase shown with 1k Norm on, $\varphi$ (deg)")
    ax.set_xlim(f[0], f[-1])
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    lines = [
        "Response A, its 0.25 ms delay",
        "taken out",
        rf"$\varphi(1\,\mathrm{{kHz}}) = {p1k:.2f}^\circ$",
        rf"Gain divided by $|H(1\,\mathrm{{kHz}})|$,",
        rf"${g1k:.2f}$ dB, before and now",
        "Grey line: 1 kHz",
    ]
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIGURES.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "framework_fra_norm_gain_only.png", dpi=600)
    fig.savefig(LOCAL / "framework_fra_norm_gain_only.pdf")
    plt.close(fig)
    print(f"Figure 366: A without its delay, gain at 1 kHz {g1k:.4f} dB, phase at 1 kHz {p1k:.4f} deg; "
          f"phase from {now.min():.1f} to {now.max():.1f} deg now, {before.min():.1f} to {before.max():.1f} before")


if __name__ == "__main__":
    main()
