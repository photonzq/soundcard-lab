"""Figure 368 of plan Section 117: what deleting one row of a table does to the band's gain, on the live fit of the
E2x2's analog loop with 14 pole rows and 13 zero rows (Section 111.16, "Max Order to 50 kHz, floor 0", its request and
reply in research_records/pz_fit/local/): the change |20 log10 |H_new / H|| over the fit's region, for
  - the pole at -258.9 kHz (5.3 times the region's top) as the dialog deletes it now, its gain not corrected, and with
    the band's level kept (pzfit_delete_audit.py's level factor);
  - the high-pass pole at -1.669 Hz, inside the band, with the level kept;
  - the pole at -59.54 Hz alone, one member of a doublet, with the level kept, and the doublet (with the zero at
    -59.50 Hz) deleted together, its gain not corrected.
The PNG (600 dpi) into notes/framework/figures, the PDF into the ignored research_records/pz_fit/local/.

Run:  python fig_pzfit_delete.py
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIGURES = FW / "figures"
LOCAL = FW / "research_records" / "pz_fit" / "local"
import sys  # noqa: E402
sys.path.insert(0, str(HERE))
from pzfit_delete_audit import level_factor, synth, without  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "annotation": "#767676", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}
LINEWIDTH = 1.5
FLOOR_DB = 1e-4  # the axis's bottom: a change below it is drawn there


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


def row_of(rows, value):
    return min(range(len(rows)), key=lambda i: abs(complex(*rows[i]) - value))


def main():
    configure_plot_style()
    q = json.loads((LOCAL / "merged_m_max_50k_request.json").read_text(encoding="utf-8"))
    a = json.loads((LOCAL / "merged_m_max_50k_reply.json").read_text(encoding="utf-8"))
    t = {"gain": a["gain"], "delay": a["delay"], "poles": a["poles"], "zeros": a["zeros"],
         "pole_fixed": a["pole_fixed"], "zero_fixed": a["zero_fixed"]}
    f_all = np.asarray(q["f"], dtype=float)
    f = np.geomspace(a["f_lo"] if a["f_lo"] else f_all[f_all > 0].min(), a["f_hi"], 600)
    h0 = synth(t, f)
    far = row_of(t["poles"], complex(-2.589e5, 0))
    hp = row_of(t["poles"], complex(-1.669, 0))
    dp = row_of(t["poles"], complex(-59.543, 0))
    dz = row_of(t["zeros"], complex(-59.495, 0))

    def gain_change(tt, keep_level):
        h = synth(tt, f)
        if keep_level:
            h = h * level_factor(h, h0)
        return np.maximum(np.abs(20 * np.log10(np.abs(h / h0))), FLOOR_DB)

    curves = [
        (gain_change(without(t, "poles", far), False), COLORS["warm_accent"], (0, (5, 2)),
         "Pole at $-258.9$ kHz, as the dialog deletes it"),
        (gain_change(without(t, "poles", far), True), COLORS["warm_accent"], "-",
         "The same, the band's level kept"),
        (gain_change(without(t, "poles", hp), True), COLORS["primary"], "-",
         "High-pass pole at $-1.669$ Hz, level kept"),
        (gain_change(without(t, "poles", dp), True), COLORS["purple_accent"], "-",
         "Doublet's pole at $-59.54$ Hz alone, level kept"),
        (gain_change(without(without(t, "poles", dp), "zeros", dz), False), COLORS["cool_accent"], "-",
         "The doublet's pole and zero together"),
    ]
    fig = plt.figure(figsize=(4.2 + 2.3, 3.24), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.3])
    notes_ax.axis("off")
    for v, colour, style, label in curves:
        ax.loglog(f, v, color=colour, linestyle=style, linewidth=LINEWIDTH, label=label)
    ax.set_xlim(f[0], f[-1])
    ax.set_ylim(FLOOR_DB, 1e3)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Change of the gain, $|\Delta L|$ (dB)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["Live fit of the E2x2 loop,", "14 pole rows and 13 zero rows,", "region 0.5 Hz to 48.5 kHz",
             r"A change below $10^{-4}$ dB is", "drawn at the axis's bottom"]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIGURES.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURES / "framework_pzfit_delete.png", dpi=600)
    fig.savefig(LOCAL / "framework_pzfit_delete.pdf")
    plt.close(fig)
    for v, _, _, label in curves:
        print(f"{label}: {v.min():.3g} to {v.max():.3g} dB")


if __name__ == "__main__":
    main()
