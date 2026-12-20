"""Figure 324 of plan Section 106.9: the spread (standard deviation) of an octave level of the test noise measured over
10 s, for random noise and for the periodic table of 65536 frames at 48 kHz (Eq. 439; the numbers of
sti_testnoise_numbers.py). The octaves are the base-10 octaves of IEC 61260-1, bandwidth B = f_m (10^0.15 - 10^-0.15).
Random noise: 10 log10(e) / sqrt(B T_m). Periodic: 10 log10(e) sqrt(T_p / B) / T_m, T_p the part of T_m beyond the
whole periods. The PNG to ../../figures/framework_sti_noise_spread.png, the PDF to the git-ignored
../../research_records/sti_check/local/.
Run:  python fig_sti_noise_spread.py
"""
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "sti_check" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}

FS = 48000.0      # Hz
N = 65536         # frames, the period
TM = 10.0         # s, the Levels dialog's default measuring time (state_defaults.inc, sti.measure_s)
NAMES = ["125", "250", "500", "1k", "2k", "4k", "8k"]


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
        "font.size": FONT_SIZE, "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE,
        "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE,
        "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure_plot_style()
    fm = np.array([1000.0 * 10 ** (0.3 * m) for m in range(-3, 4)])
    b = fm * (10 ** 0.15 - 10 ** -0.15)
    db = 10 * math.log10(math.e)
    tp = TM - math.floor(TM / (N / FS)) * (N / FS)
    random_db = db / np.sqrt(b * TM)
    periodic_db = db * np.sqrt(tp / b) / TM
    for name, r, p in zip(NAMES, random_db, periodic_db):
        print(f"{name:>4} Hz: random {r:.4f} dB, periodic {p:.4f} dB")

    fig, ax = plt.subplots(figsize=(4.2, 3.24), constrained_layout=True)
    x = np.arange(7)
    ax.plot(x, random_db, "o-", color=COLORS["primary"], linewidth=1.5, markersize=4, label="Random noise")
    ax.plot(x, periodic_db, "s-", color=COLORS["warm_accent"], linewidth=1.5, markersize=4,
            label="Periodic table, 7 periods and 0.44 s")
    ax.set_yscale("log")
    ax.set_xticks(x, NAMES)
    ax.set_xlabel("Octave midband (Hz)")
    ax.set_ylabel(r"Spread of the octave level over 10 s (dB)")
    ax.set_ylim(2e-3, 0.3)
    ax.legend(loc="upper right")
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_sti_noise_spread.png", dpi=600)
    fig.savefig(LOCAL / "framework_sti_noise_spread.pdf")
    plt.close(fig)
    print("wrote framework_sti_noise_spread")


if __name__ == "__main__":
    main()
