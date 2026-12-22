"""Figure 394 of plan Section 130.3: the phase the old code asked the all-pass stage to give a lone Match reference in
Gain and phase, -arg H_M (Eq. 505), for the falling and the rising tilt of the gateway's check (calibration_check.cpp,
6g (c)), on 1 to 5 kHz, the curves' band. An all-pass stage with no added delay gives a phase at or below 0 that falls
with frequency (Eq. 508), so the shaded half-plane is out of its reach.

Input: the probe's lines (phase_probe_patch.py prints them from a scratch copy of the check built on the code before the
fix; the gain sections are the same before and after it), "PHASEPROBE|<which>|<f Hz>|<|H_M| dB>|<arg H_M deg>", in
../../research_records/calibration_fixes/local/phase_probe.txt. The PNG to ../../figures/, the PDF beside the input.
No arguments.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "calibration_fixes" / "local"

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E",
    "neutral": "#4D4D4D",
    "warm_accent": "#9E403D",
    "cool_accent": "#477A57",
    "highlight": "#EED671",
    "annotation": "#767676",
    "text": "#272727",
    "axes": "#000000",
    "background": "#FFFFFF",
}
HIGHLIGHT_ALPHA = 0.24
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
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def read_probe(path):
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.strip().split("|")
        if len(parts) != 5 or parts[0] != "PHASEPROBE":
            continue
        out.setdefault(parts[1].strip(), []).append((float(parts[2]), float(parts[4])))
    return {k: np.array(v) for k, v in out.items()}


def main():
    configure_plot_style()
    data = read_probe(LOCAL / "phase_probe.txt")
    falling = data["lone reference, falling tilt:"]
    rising = data["lone reference, rising tilt:"]
    width, height, panel = 4.2, 3.24, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    ax.axhspan(0.0, 20.0, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0,
               label="Out of reach of an all-pass\nstage with no added delay")
    ax.axhline(0.0, color=COLORS["annotation"], linewidth=0.8, zorder=1, label="_nolegend_")
    ax.plot(falling[:, 0], -falling[:, 1], color=COLORS["primary"], linewidth=LINEWIDTH,
            label="Falling tilt (+2 dB at 1 kHz,\n\u22122 dB at 5 kHz)")
    ax.plot(rising[:, 0], -rising[:, 1], color=COLORS["warm_accent"], linewidth=LINEWIDTH, linestyle=(0, (5, 2)),
            label="Rising tilt (\u22122 dB at 1 kHz,\n+2 dB at 5 kHz)")
    ax.set_xscale("log")
    ax.set_xlim(1000.0, 5000.0)
    ax.set_ylim(-20.0, 20.0)
    ticks = [1000, 1500, 2000, 3000, 4000, 5000]
    ax.set_xticks(ticks)
    ax.set_xticklabels([str(t) for t in ticks])
    ax.minorticks_off()
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Old all-pass target, $-\arg H_M$ (deg)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    lines = [
        "Old code, phase error reported:",
        "falling tilt 14.15\u00b0, 0 sections",
        "rising tilt 14.03\u00b0, 2 sections",
        "As built: target 0, no section,",
        "error 0\u00b0 for both",
    ]
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_calfix_lone_ref_target"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


if __name__ == "__main__":
    main()
