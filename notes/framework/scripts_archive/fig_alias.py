"""Figure of the aliasing analysis (framework_plan.md, Section 26).

  framework_alias: (a) the lock-in's filters at the limit of its rate rule (40 dB down at half the output rate), with
  the frequencies that land on 0 Hz after decimation; (b) what a zoom spectrum needs (flat to 0.4 f_out, 100 dB down
  from 0.6 f_out) against four first-order sections made flat to 0.4 f_out and a 67-tap Kaiser-window FIR at 2 f_out.

Frequencies are in units of the output rate f_out. Style of the plotting guide: Arial 8 pt, the restrained palette,
legend and notes below the axes for this flat figure, 600 dpi PNG and PDF with editable text.
Run:  python fig_alias.py
"""
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.signal import firwin, freqz, kaiserord

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "grey_accent": "#6F6F6F", "highlight": "#EED671", "annotation": "#767676",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
D = 480  # 48 kHz to 100 Hz; the curves depend on D only through the averaging's exact zeros


def rc(f, n):
    """n first-order sections at the rule's limit, |H| at f (in units of f_out)."""
    u_half = math.sqrt(100 ** (2 / n) - 1)  # 40 dB down at f_out / 2
    return (1 + (2 * u_half * f) ** 2) ** (-n / 2)


def mean_T(f, t_fout):
    """A mean over T = t_fout / f_out seconds, |H| at f."""
    x = np.pi * f * t_fout
    return np.abs(np.sinc(f * t_fout)) if np.ndim(x) else abs(np.sinc(f * t_fout))


def box(f):
    """The average of the D values before each output, |H| at f."""
    return np.abs(np.sin(np.pi * f) / (D * np.sin(np.pi * f / D)))


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-12))


def figure():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": True,
        "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
        "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})
    w, h, panel = 3.2, 2.6, 1.0
    fig = plt.figure(figsize=(2 * w, h + panel), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[h, panel])
    a1, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    notes = fig.add_subplot(gs[1, :])
    notes.axis("off")

    # (a) the lock-in
    f = np.logspace(np.log10(0.05), np.log10(4.0), 4000)
    a1.plot(f, db(rc(f, 1)), color=COLORS["primary"], lw=1.5, label="one section")
    a1.plot(f, db(rc(f, 4)), color=COLORS["warm_accent"], lw=1.5, label="four sections")
    a1.plot(f, db(mean_T(f, 2.5)), color=COLORS["cool_accent"], lw=1.5, label=r"mean over $T = 2.5/f_\mathrm{out}$")
    a1.plot(f, db(rc(f, 1) * box(f)), color=COLORS["primary"], lw=1.5, ls=(0, (5, 2)),
            label="one section, $K = 1$")
    a1.plot(f, db(rc(f, 1) * box(f) ** 2), color=COLORS["purple_accent"], lw=1.5, ls=(0, (5, 2)),
            label="one section, $K = 2$")
    for k in (1, 2, 3):
        a1.axvline(k, color=COLORS["annotation"], lw=0.8, ls=(0, (1.5, 1.5)), zorder=0)
    a1.plot([0.5], [-40], "o", ms=4, color=COLORS["neutral"], label="the rule: 40 dB down at $f_\\mathrm{out}/2$")
    a1.set_xscale("log")
    a1.set_xlim(0.05, 4)
    a1.set_ylim(-120, 5)
    a1.set_xlabel(r"Offset from the reference, $g/f_\mathrm{out}$")
    a1.set_ylabel(r"$|H|$ (dB)")
    a1.set_title("(a) the lock-in", loc="left")

    # (b) a zoom spectrum
    ntaps, beta = kaiserord(100.0, 0.2)
    ntaps |= 1
    taps = firwin(ntaps, 0.5, window=("kaiser", beta))
    fg, resp = freqz(taps, worN=8192, fs=2.0)
    a2.axvspan(0, 0.4, color=COLORS["highlight"], alpha=0.24, lw=0, zorder=0)
    a2.fill_between([0.6, 1.0], [-100, -100], [5, 5], color=COLORS["grey_accent"], alpha=0.15, lw=0, zorder=0)
    fc = 0.4 / math.sqrt(10 ** (0.1 / 40) - 1)  # corner that keeps four sections within 0.1 dB to 0.4 f_out
    fb = np.linspace(0, 1, 2000)
    a2.plot(fb, db((1 + (fb / fc) ** 2) ** -2), color=COLORS["warm_accent"], lw=1.5,
            label="four sections, flat to $0.4\\,f_\\mathrm{out}$")
    a2.plot(fg, db(np.abs(resp)), color=COLORS["purple_accent"], lw=1.5, label=f"FIR, {ntaps} taps at $2f_\\mathrm{{out}}$")
    a2.set_xlim(0, 1)
    a2.set_ylim(-140, 5)
    a2.set_xlabel(r"Offset from the centre, $g/f_\mathrm{out}$")
    a2.set_ylabel(r"$|H|$ (dB)")
    a2.set_title("(b) a zoom spectrum", loc="left")

    h1, l1 = a1.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    leg = notes.legend(h1 + h2, ["(a) " + x for x in l1] + ["(b) " + x for x in l2], loc="upper left",
                       bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0, ncol=2)
    notes.annotate("\n".join([
        "(a) Dotted: offsets that land",
        "on 0 Hz after decimation. $K$:",
        "means over the $D$ frames",
        "before each output.",
        "(b) Yellow: the half-span shown;",
        "grey: must lie below $-100$ dB.",
    ]), xy=(1.0, 1.0), xycoords=leg, xytext=(14, 0), textcoords="offset points", ha="left", va="top",
        linespacing=1.5)
    fig.savefig(FIG / "framework_alias.png", dpi=600)
    fig.savefig(FIG / "framework_alias.pdf")
    plt.close(fig)
    print("saved framework_alias; FIR taps", ntaps, "; four-section corner", round(fc, 3), "f_out")


if __name__ == "__main__":
    figure()
