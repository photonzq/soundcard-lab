"""Plan Figures 342 and 343 (framework_plan.md, Section 108.10). Figure 343: the FRA's automatic refinement in the engine's check
(engine/diagnostics/dsp_checks.cpp, check_fra_refinement), a resonant device in the simulated loop, a digital biquad
low-pass at 1.1 kHz, Q 5, times 0.5, measured from 300 Hz to 3 kHz in 6 points with the decided settings: the device's
response, the grid's points and the points the four passes added, as refine_as_built_numbers.py places them (the check
replays the engine's passes exactly this way). Figure 342: the error of the highest point measured on the resonance of
Q = 50 against where its peak lies in the grid's interval from 885.9 to 1128.8 Hz (64 positions, as Table 255), for the
rule as built with the finest spacing 1/100 and 1/200 and for the design's model (refine_as_built_numbers.py). The PNGs
go to the plan's figures, the PDFs to research_records/auto_refinement/local/ (not in the repository).

Run:  python fig_refine_built.py      (about ten seconds)
"""
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, NullFormatter, ScalarFormatter

import refine_as_built_numbers as built
import refinement_numbers as rn

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "auto_refinement" / "local"

COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "grey_accent": "#6F6F6F",
          "text": "#272727", "axes": "#000000"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "axes.edgecolor": COLORS["axes"],
        "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
        "legend.fontsize": 8.0, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight",
    })


def fra_check_figure():
    grid, levels, passes, device = built.biquad_case()
    added = [(f, g) for p in passes for f, g in p]
    f = np.exp(np.linspace(math.log(250.0), math.log(3500.0), 3000))
    width, height, panel = 4.2, 3.24, 1.9
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[width, panel])
    notes.axis("off")
    ax.plot(f, 20.0 * np.log10(np.abs(device(f))), color=COLORS["neutral"], linewidth=1.5, label="Device's response")
    ax.plot(grid, levels, "o", markersize=3.8, color=COLORS["primary"], label="Grid, 6 points")
    ax.plot([a for a, _ in added], [g for _, g in added], "s", markersize=2.8, markerfacecolor="none",
            markeredgewidth=0.9, color=COLORS["warm_accent"], label=f"Added, {len(added)} points")
    ax.set_xscale("log")
    ax.set_xlim(250.0, 3500.0)
    ax.set_ylim(-26.0, 11.0)
    ax.xaxis.set_major_locator(FixedLocator([300, 500, 1000, 2000, 3000]))
    fmt = ScalarFormatter()
    fmt.set_scientific(False)
    ax.xaxis.set_major_formatter(fmt)
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Magnitude, $|H|$ (dB)")
    counts = ", ".join(str(len(p)) for p in passes)
    peak_f = max(np.geomspace(300.0, 3000.0, 200001), key=lambda x: abs(device(x)))
    peak = 20.0 * math.log10(abs(device(peak_f)))
    highest = max(levels + [g for _, g in added])
    lines = [r"Biquad low-pass, 1.1 kHz, $Q = 5$, $\times 0.5$",
             r"$T = 2$ dB, finest 1/200, $k = 3$",
             f"{len(passes)} passes adding {counts}",
             f"Peak {peak:.3f} dB at {peak_f:.0f} Hz",
             f"Highest point {highest:.3f} dB",
             f"Grid alone {max(levels):.3f} dB"]
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    save(fig, "framework_refine_built")


def error_figure():
    true = 20.0 * math.log10(50.0 / math.sqrt(1.0 - 1.0 / (4.0 * 50.0 * 50.0)))
    pos = rn.positions()
    rules = [("As built, finest 1/100", lambda r: built.refine_built(r, R=100.0), COLORS["primary"], "-", "o"),
             ("As built, finest 1/200", lambda r: built.refine_built(r, R=200.0), COLORS["warm_accent"], (0, (5, 2)),
              "s"),
             ("Design's model, finest 1/100", lambda r: rn.refine(r, criterion="bracket"), COLORS["grey_accent"], ":",
              "^")]
    width, height, panel = 4.2, 3.24, 1.9
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[width, panel])
    notes.axis("off")
    worst = []
    for label, fn, color, ls, marker in rules:
        err = []
        for f0 in pos:
            xs, g, _, _ = fn(lambda f, c=f0: rn.lowpass2(f, c, 50.0))
            err.append(true - max(g[x] for x in xs))
        worst.append((label, max(err), float(np.median(err))))
        ax.plot(pos, err, linestyle=ls, linewidth=1.5, color=color, marker=marker, markersize=2.4,
                markerfacecolor="none", markeredgewidth=0.8, label=label)
    ax.set_xscale("log")
    ax.set_xlim(pos[0] / 1.005, pos[-1] * 1.005)
    ax.xaxis.set_major_locator(FixedLocator([900, 950, 1000, 1050, 1100]))
    fmt = ScalarFormatter()
    fmt.set_scientific(False)
    ax.xaxis.set_major_formatter(fmt)
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_ylim(0.0, None)
    ax.set_xlabel(r"Resonance's centre, $f_0$ (Hz)")
    ax.set_ylabel("Peak less the highest point (dB)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    short = ["1/100", "1/200", "Model"]
    text = [rf"Low-pass, $Q = 50$, peak {true:.2f} dB", "Grid 100 Hz to 10 kHz, 20 points", r"$T = 2$ dB, no noise",
            "Worst and median error (dB):"]
    text += [f"{s}: {w:.3f} and {m:.3f}" for s, (_, w, m) in zip(short, worst)]
    notes.annotate("\n".join(text), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    save(fig, "framework_refine_spacing")


def save(fig, name):
    out = FIG / f"{name}.png"
    fig.savefig(out, dpi=600)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)
    print("wrote", out)


def main():
    configure_plot_style()
    fra_check_figure()
    error_figure()


if __name__ == "__main__":
    main()
