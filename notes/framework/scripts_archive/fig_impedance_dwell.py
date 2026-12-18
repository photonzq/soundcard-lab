"""Numbers and figure of impedance_plan.md, Section 9.7: the Impedance page's default sweep under the dwell worked out
for each point (framework_plan.md, Section 90, Eq. 335) and under the rule before (Eq. 337).

The default sweep (frontend/web/impedance.html, gateway/src/impedance.cpp: Start 20 Hz, Stop 20 kHz, 31 log-spaced
points, Settle 70 ms, Minimum dwell 240 ms) is a two-channel stepped sine with U1 as the reference input and
normalization off, so no 1 kHz point is added, and it plays its own pilot. Prints each point's dwell, the run's time
before and now (framework_plan.md Eqs. 336 and 337), and each point's noise bandwidth B_k = 1.5 / T_k (impedance_plan.md
Eq. 19 with the point's own dwell) and noise ratio rho_k = e_n sqrt(B_k) / |U1| (Eq. 21: e_n = 208 nV/sqrt(Hz), the
Scarlett 2i2's line input [S1, S2], |U1| = 1 V rms). Draws Figure 15: rho_k against frequency, before and now.

The engine's constants (engine/src/fra_run.cpp, prepare_steps): the pilot 0.35 s and 0.10 s of silence after it, the
5 ms ramp, the 20 ms gap, 16 periods, frames at 48 kHz rounded to the nearest (std::llround).
Writes ../figures/impedance_dwell.png (600 dpi) and the PDF into ../research_records/fra_dwell/local/ (git-ignored).
Follows the plotting guide (Arial 8 pt, its palette, box on, ticks in, mathtext for symbols).
Run:  python fig_impedance_dwell.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
LOCAL = HERE.parent / "research_records" / "fra_dwell" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}

PILOT_S, SILENCE_S, RAMP_S, GAP_S, PERIODS, FS = 0.35, 0.10, 0.005, 0.020, 16, 48000.0  # fra_run.cpp, prepare_steps
E_N = 208e-9   # V/sqrt(Hz), impedance_plan.md Eq. 20 (Scarlett 2i2 line input, [S1, p. 43] and [S2])
U1 = 1.0       # V rms, the drive of impedance_plan.md Eq. 21
ENBW = 1.5     # a Hann window's equivalent noise bandwidth in bins, impedance_plan.md Eq. 19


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


def frames_s(seconds):
    return round(seconds * FS) / FS  # std::llround of a positive value: halves away from zero; none occur here


def main():
    low, high, points, settle, t_min = 20.0, 20000.0, 31, 0.070, 0.240
    f = [low * (high / low) ** (k / (points - 1)) for k in range(points)]
    f[-1] = high
    prelude, overhead = PILOT_S + SILENCE_S, settle + RAMP_S + GAP_S
    t_before = frames_s(max(t_min, PERIODS / min(f)))
    t_now = [frames_s(max(t_min, PERIODS / fk)) for fk in f]
    run_before = prelude + points * (overhead + t_before)
    run_now = prelude + points * overhead + sum(t_now)
    b_before, b_now = ENBW / t_before, [ENBW / t for t in t_now]
    rho = lambda b: E_N * np.sqrt(b) / U1
    print(f"Impedance default sweep: {points} points from {low:g} Hz to {high:g} Hz, Settle {settle * 1e3:g} ms, "
          f"Minimum dwell {t_min * 1e3:g} ms; prelude {prelude:g} s, {overhead * 1e3:g} ms per step besides the dwell")
    print(f"  before: every point {t_before:g} s; run {prelude:g} + {points} x ({overhead:g} + {t_before:g}) = "
          f"{run_before:.2f} s; B = {ENBW:g} / {t_before:g} = {b_before:.4g} Hz; rho = {rho(b_before):.3g}")
    print(f"  now: sum of dwells {sum(t_now):.4f} s; run {prelude:g} + {points} x {overhead:g} + {sum(t_now):.4f} = "
          f"{run_now:.2f} s")
    longer = [(fk, t) for fk, t in zip(f, t_now) if t > t_min]
    print(f"  points above the minimum (f < {PERIODS / t_min:.2f} Hz): {len(longer)}; at the minimum: "
          f"{points - len(longer)}")
    for fk, t in zip(f, t_now):
        print(f"    {fk:9.3f} Hz  T {t * 1e3:7.2f} ms  B {ENBW / t:6.4f} Hz  rho {rho(ENBW / t):.3g}  "
              f"SNR {10 * np.log10(t / t_before):+.2f} dB against before")

    configure_plot_style()
    fig, ax = plt.subplots(figsize=(4.2, 3.0), constrained_layout=True)
    fa = np.array(f)
    ax.plot(fa, np.full(points, rho(b_before)), linestyle=(0, (5, 2)), linewidth=1.5, color=COLORS["neutral"],
            marker="o", markersize=3, label=r"Before: $T_k = 0.8$ s at every point")
    ax.plot(fa, rho(np.array(b_now)), linewidth=1.5, color=COLORS["primary"], marker="o", markersize=3,
            label=r"Now: $T_k = \max(0.24\ \mathrm{s},\ 16/f_k)$")
    ax.set_xscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel(r"Frequency of the point, $f_k$ (Hz)")
    ax.set_ylabel(r"Noise ratio, $\rho_k$ ($10^{-7}$)")
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v / 1e-7:g}"))
    ax.set_ylim(0, 6.5e-7)
    ax.legend(loc="lower right")  # below the lines, in the empty space
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "impedance_dwell.png", dpi=600)
    fig.savefig(LOCAL / "impedance_dwell.pdf")
    plt.close(fig)
    print(f"wrote {FIG / 'impedance_dwell.png'}")


if __name__ == "__main__":
    main()
