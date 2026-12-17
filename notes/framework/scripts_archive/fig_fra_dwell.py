"""Figure and numbers of the plan's section on the dwell worked out for each point (framework_plan.md, Section 90).

Prints the worked examples of the section: an FRA stepped sine from 1 Hz to 10 kHz with 20 points, normalized at 1 kHz
(21 steps), its run time with one dwell for the whole run (the rule before, Eq. 337) and with a dwell per point (Eq. 335
and Eq. 336); and a Sweeps run of frequency from 20 Hz to 20 kHz at 3 points per decade, its time by Eq. 106 before and
Eq. 339 now. Draws Figure 234: each step's dwell against its frequency for the FRA example, before and now.

The engine's constants used (engine/src/fra_run.cpp, prepare_steps): the pilot 0.35 s and 0.10 s of silence after it
(the prelude), the 5 ms ramp, the 20 ms gap, 16 periods, the 1 kHz anchor (kAnchorHz). The sweeper's 40 ms of command
per step is the plan's Eq. 106. The page's own settings: Settle 70 ms, Minimum dwell 240 ms (frontend/web/fra.html);
the Sweeps page's Settle 300 ms and Dwell 500 ms (frontend/web/sweeps.html).

Writes ../figures/framework_fra_dwell.png (600 dpi) for the plan, and the PDF into
../research_records/fra_dwell/local/ (git-ignored). Follows the plotting guide (Arial 8 pt, its palette, box on, ticks
in, mathtext for symbols).
Run:  python fig_fra_dwell.py
"""
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
LOCAL = HERE.parent / "research_records" / "fra_dwell" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "annotation": "#767676",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}

# the engine's constants (engine/src/fra_run.cpp, prepare_steps)
PILOT_S, SILENCE_S, RAMP_S, GAP_S, PERIODS, ANCHOR_HZ = 0.35, 0.10, 0.005, 0.020, 16, 1000.0
SWEEP_COMMAND_S = 0.040  # framework_plan.md, Eq. 106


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


def fra_frequencies(low, high, points, normalize=True):
    """The engine's steps: `points` log-spaced from low to high, both ends included, and 1 kHz inserted in order when
    the run is normalized and 1 kHz lies in the range and is not already a point (prepare_steps)."""
    f = [low * (high / low) ** (k / (points - 1)) for k in range(points)]
    f[-1] = high
    if normalize and low <= ANCHOR_HZ <= high and ANCHOR_HZ not in f:
        f.append(ANCHOR_HZ)
        f.sort()
    return f


def main():
    # ---- the FRA example ----
    f = fra_frequencies(1.0, 10000.0, 20)
    n = len(f)
    settle, t_min = 0.070, 0.240
    prelude = PILOT_S + SILENCE_S
    overhead = settle + RAMP_S + GAP_S
    dwell_before = max(t_min, PERIODS / min(f))                      # Eq. 337's one dwell
    dwell_now = [max(t_min, PERIODS / fk) for fk in f]              # Eq. 335
    run_before = prelude + n * (overhead + dwell_before)            # Eq. 337
    run_now = prelude + sum(overhead + d for d in dwell_now)        # Eq. 336
    print(f"FRA: {n} steps from {f[0]:g} Hz to {f[-1]:g} Hz (1 kHz inserted)")
    print(f"  per step: settle {settle * 1e3:g} ms + ramp {RAMP_S * 1e3:g} ms + gap {GAP_S * 1e3:g} ms = "
          f"{overhead * 1e3:g} ms; prelude {prelude:g} s")
    print(f"  before: dwell {dwell_before:g} s at every step; run {prelude:g} + {n} x ({overhead:g} + "
          f"{dwell_before:g}) = {run_before:.1f} s")
    print(f"  now: dwells from {min(dwell_now) * 1e3:.0f} ms to {max(dwell_now):g} s; sum of dwells "
          f"{sum(dwell_now):.2f} s; run {prelude:g} + {n} x {overhead:g} + {sum(dwell_now):.2f} = {run_now:.1f} s")
    above = [fk for fk in f if PERIODS / fk <= t_min]
    print(f"  steps at the minimum dwell (f >= {PERIODS / t_min:.1f} Hz): {len(above)} of {n}")
    for fk, d in zip(f, dwell_now):
        print(f"    {fk:10.3f} Hz  {d * 1e3:9.1f} ms")
    print(f"  a run starting at or above 16 / T_min = {PERIODS / t_min:.1f} Hz is unchanged")

    # ---- the Sweeps example ----
    lo, hi, ppd = 20.0, 20000.0, 3
    nf = max(2, math.ceil(ppd * math.log10(hi / lo)) + 1)
    sf = [lo * (hi / lo) ** (k / (nf - 1)) for k in range(nf)]
    s_settle, s_dwell = 0.300, 0.500
    s_before = nf * (s_settle + s_dwell + SWEEP_COMMAND_S)                                   # Eq. 106
    s_dwells = [max(s_dwell, PERIODS / fk) for fk in sf]                                    # Eq. 338
    s_now = sum(s_settle + d + SWEEP_COMMAND_S for d in s_dwells)                            # Eq. 339
    print(f"Sweeps: {nf} frequencies from {lo:g} to {hi:g} Hz, one level")
    print(f"  before: {nf} x ({s_settle:g} + {s_dwell:g} + {SWEEP_COMMAND_S:g}) = {s_before:.2f} s")
    print(f"  now: dwells {', '.join(f'{d * 1e3:.0f}' for d in s_dwells)} ms; sum {s_now:.2f} s")
    print(f"  the 20 Hz point before held {s_dwell * lo:g} periods; now {s_dwells[0] * lo:g}")
    for f_start in (10.0, 5.0):
        print(f"  a tone at {f_start:g} Hz with Dwell 500 ms: before {s_dwell * f_start:g} periods "
              f"({'refused' if s_dwell * f_start < 4 else 'measured'}); now {max(s_dwell, PERIODS / f_start):g} s")

    # ---- Figure 234 ----
    configure_plot_style()
    fig, ax = plt.subplots(figsize=(4.2, 3.0), constrained_layout=True)
    fa = np.array(f)
    ax.plot(fa, np.full(n, dwell_before), linestyle=(0, (5, 2)), linewidth=1.5, color=COLORS["neutral"],
            marker="o", markersize=3, label="Before: one dwell for the run, Eq. (337)")
    ax.plot(fa, np.array(dwell_now), linewidth=1.5, color=COLORS["primary"], marker="o", markersize=3,
            label="Now: a dwell for each point, Eq. (335)")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel(r"Frequency of the step, $f_k$ (Hz)")
    ax.set_ylabel(r"Dwell, $T_k$ (s)")
    ax.set_ylim(0.1, 40)
    ax.legend(loc="center right")  # in the empty space between the two lines
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_fra_dwell.png", dpi=600)
    fig.savefig(LOCAL / "framework_fra_dwell.pdf")
    plt.close(fig)
    print(f"wrote {FIG / 'framework_fra_dwell.png'}")


if __name__ == "__main__":
    main()
