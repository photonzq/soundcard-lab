"""The numbers and the figure of rew_findings.md, Section D.5 (how REW's clock adjustment can work): what a ratio
1 + eps between the capture's and the replay's sample clocks does to an exponential (log) sweep after deconvolution,
and what each estimator sees.

For the sweep x(t) = sin(2 pi f1 L (exp(t/L) - 1)), 0 <= t <= T, L = T / ln(f2/f1), the frequency f is played at
tau(f) = L ln(f/f1). A capture clock faster by eps stretches the recording by 1 + eps on the program's nominal time axis,
and the deconvolution then puts frequency f at the extra delay
    dt(f) = (1 + eps)(tau(f) + L ln(1 + eps)) - tau(f)  ~=  eps (tau(f) + L)        (first order in eps)
a delay common to all frequencies, eps L, plus one that grows with log frequency, eps tau(f).

Printed, each with the formula's inputs: L, tau(1 kHz), tau(10 kHz), dt at both and their difference for 100 ppm; the
exact against the first-order dt; the phase that difference makes at 10 kHz; the bias a first-order high-pass in a
loopback puts on a two-frequency estimate; the apparent clock error of one lost buffer between two timing markers.
Figure: dt(f) for 20 and 100 ppm with the two frequencies of the loopback rule marked.

Writes ../figures/rew_clock_drift.png (600 dpi); the PDF goes to the folder given as the first argument (default: this
script's folder's parent's parent's local/, not kept in git). Follows the plotting guide (Arial 8 pt, its palette,
box on, ticks in, mathtext, notes to the right of the box).
Run:  python fig_rew_clock_drift.py [pdf_folder]
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
PDF_DIR = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parent.parent / "local"

# The illustration's sweep: REW's default length 256k ("The default is 256k", makingmeasurements.html) at 48 kHz, and
# 20 Hz to 20 kHz (an illustrative span; REW's start and end are user settings).
FS = 48000.0
N_SWEEP = 256 * 1024
F1, F2 = 20.0, 20000.0
T = N_SWEEP / FS
L = T / np.log(F2 / F1)

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


def tau(f):
    return L * np.log(f / F1)


def dt_exact(f, eps):
    return (1 + eps) * (tau(f) + L * np.log1p(eps)) - tau(f)


def dt_first(f, eps):
    return eps * (tau(f) + L)


def main():
    eps = 100e-6
    print(f"sweep: {N_SWEEP} samples at {FS:g} Hz = T = {T:.4f} s, {F1:g} Hz to {F2:g} Hz; L = T/ln(f2/f1) = {L:.4f} s")
    for f in (1000.0, 10000.0):
        print(f"  tau({f:g} Hz) = L ln(f/f1) = {tau(f):.4f} s; dt at 100 ppm = eps (tau + L) = {dt_first(f, eps) * 1e6:.1f} us"
              f" (exact {dt_exact(f, eps) * 1e6:.1f} us)")
    d = dt_first(10000.0, eps) - dt_first(1000.0, eps)
    print(f"  dt(10 kHz) - dt(1 kHz) = eps L ln 10 = {d * 1e6:.1f} us = {d * FS:.2f} samples at 48 kHz; "
          f"phase at 10 kHz 2 pi f x that = {2 * np.pi * 1e4 * d:.2f} rad")
    print(f"  across the whole sweep eps T = {eps * T * 1e6:.0f} us = {eps * T * FS:.1f} samples")
    # A first-order high-pass at fc in the loopback adds the group delay fc / (2 pi (f^2 + fc^2)); the estimate
    # eps = (delay(f_b) - delay(f_a)) / (tau(f_b) - tau(f_a)) then carries its difference as a bias.
    for fc in (10.0, 100.0):
        g = lambda f: fc / (2 * np.pi * (f * f + fc * fc))
        bias = (g(10000.0) - g(1000.0)) / (tau(10000.0) - tau(1000.0))
        print(f"  high-pass at {fc:g} Hz: group delay {g(1000.0) * 1e6:.2f} us at 1 kHz, {g(10000.0) * 1e6:.3f} us at 10 kHz;"
              f" bias of the two-frequency estimate {bias * 1e6:+.2f} ppm")
    # One lost buffer of B frames between two markers T_sep apart reads as an apparent clock error B / (T_sep fs).
    for b, tsep in ((512, 7.0), (256, 7.0), (2048, 7.0)):
        print(f"  a lost buffer of {b} frames between markers {tsep:g} s apart at 48 kHz: {b / (tsep * FS) * 1e6:.0f} ppm")
    # The acoustic markers: a repeatability of 0.1 ppm over a separation of about 7 s means each marker located to
    print(f"  0.1 ppm over 7 s between markers: {0.1e-6 * 7.0 / np.sqrt(2) * 1e6:.2f} us per marker "
          f"({0.1e-6 * 7.0 / np.sqrt(2) * FS:.3f} samples at 48 kHz)")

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
    f = np.logspace(np.log10(F1), np.log10(F2), 400)
    fig = plt.figure(figsize=(4.2 + 2.0, 3.0), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")
    ax.plot(f, dt_first(f, 100e-6) * 1e6, color=COLORS["primary"], linewidth=1.5, label=r"$\varepsilon = 100$ ppm")
    ax.plot(f, dt_first(f, 20e-6) * 1e6, color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)),
            label=r"$\varepsilon = 20$ ppm")
    for fm in (1000.0, 10000.0):
        ax.plot([fm], [dt_first(fm, 100e-6) * 1e6], "o", markersize=4, color=COLORS["neutral"])
    ax.plot([], [], "o", markersize=4, color=COLORS["neutral"], label="1 kHz and 10 kHz")
    ax.set_xscale("log")
    ax.set_xlim(F1, F2)
    ax.set_ylim(0, 650)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Extra delay after deconvolution, $\Delta t$ ($\mu$s)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join([r"$\Delta t \approx \varepsilon\,(\tau(f) + L)$",
                              r"$\tau(f) = L \ln(f/f_1)$",
                              r"$L = T/\ln(f_2/f_1) = 0.791$ s",
                              "256k sweep at 48 kHz,", "20 Hz to 20 kHz"]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "rew_clock_drift.png", dpi=600)
    fig.savefig(PDF_DIR / "rew_clock_drift.pdf")
    plt.close(fig)


if __name__ == "__main__":
    main()
