"""Figure 385 of plan Section 127, framework_blep_compare: the magnitude responses of the two band-limiting filters at
44.1 kHz against frequency to 60 kHz: the engine's kernel (generator.cpp; pulse_noncommensurate.kernel_response at
f / fs) and the elliptic BLEP's filter (11th-order elliptic, 0.1 dB, 97.5 dB, edge 20 kHz, as compare_elliptic_blep.py
builds it from design/design.py), with fs/2 and fs - 20 kHz marked: a harmonic between them folds into 20 kHz to fs/2,
one above fs - 20 kHz into the audio band. The PNG to ../../figures/, the PDF to
../../research_records/pulse_check/local/ (git-ignored). No arguments.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import compare_elliptic_blep as ce  # noqa: E402  (ellip_h, ours_g)

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "pulse_check" / "local"
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "annotation": "#767676", "highlight": "#EED671",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
FS = 44100.0


def main():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})
    f = np.linspace(10, 60000, 1500)
    ours = 20 * np.log10(np.maximum(ce.ours_g(f, FS), 1e-30))
    ell = 20 * np.log10(np.abs(ce.ellip_h(f)))
    fig = plt.figure(figsize=(4.2 + 1.9, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 1.9])
    nax.axis("off")
    ax.axvspan(FS / 2000, (FS - 20000) / 1000, color=COLORS["highlight"], alpha=0.24, linewidth=0, zorder=0,
               label="Folds into 20 kHz to $f_s/2$")
    ax.plot(f / 1000, ours, color=COLORS["primary"], linewidth=1.5, label="Engine: windowed sinc")
    ax.plot(f / 1000, ell, color=COLORS["warm_accent"], linewidth=1.5, label="Elliptic BLEP's filter")
    ax.axvline(FS / 2000, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)), label="$f_s/2$ = 22.05 kHz")
    ax.set_xlim(0, 60)
    ax.set_ylim(-200, 10)
    ax.set_xlabel("Frequency (kHz)")
    ax.set_ylabel("Magnitude (dB)")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("$f_s$ = 44.1 kHz; a harmonic\nabove $f_s$ - 20 kHz = 24.1 kHz\nfolds into the audio band",
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_blep_compare.png", dpi=600)
    fig.savefig(LOCAL / "framework_blep_compare.pdf")
    plt.close(fig)
    print("wrote framework_blep_compare")


if __name__ == "__main__":
    main()
