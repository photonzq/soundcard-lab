"""Figure of ../lockin_performance.md, Section 4: the E2x2's three inputs at their highest gain.
  lockin_maxgain_response_noise: (a) the response relative to 1 kHz, from the moving maximum of a 5 mVpp tone swept
      by hand under the spectrum's peak hold; (b) the noise of the shorted input referred to the connector, each bin's
      density divided by the response there and scaled by the volts per full-scale unit that the tone gives. Both from
      1 kHz to 90 kHz. The method, the window and the crop are lockin_inst_and_maxgain.py's, whose functions this
      script imports; the spectra are kept outside the repository.
The PNG goes into ../figures/, the PDF into the git-ignored ../framework/research_records/lockin_benchmarks/local/
(only the PNG the note embeds is kept in git). Style: the plotting guide's (Arial 8 pt, its palette, 600 dpi).
Run:  python fig_lockin_maxgain.py <line sweep> <line shorted> <mic sweep> <mic shorted> <inst sweep> <inst shorted>
"""
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FixedLocator, LogFormatterMathtext, NullFormatter  # noqa: E402

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lockin_dynamic_range import load  # noqa: E402
from lockin_inst_and_maxgain import A_PEAK, envelope  # noqa: E402

FIG = HERE.parent / "figures"
LOCAL = HERE.parent / "framework" / "research_records" / "lockin_benchmarks" / "local"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}


def configure():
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


def curves(sweep, shorted, col):
    f, lvl, info = load(sweep, col)
    _, short, _ = load(shorted, col)
    enbw, df = info["enbw_bins"], info["sample_rate"] / info["nfft"]
    env, crop = envelope(f, lvl)
    i1k = int(np.argmin(np.abs(f - 1000.0)))
    rel = env - env[i1k]
    k = A_PEAK / 10 ** (env / 20)  # V per full-scale unit at each bin
    d = short - 10 * np.log10(enbw * df)  # each bin's density, dBFS/sqrt(Hz)
    en = k / math.sqrt(2) * 10 ** (d / 20)  # V/sqrt(Hz)
    return f[crop], rel[crop], en[crop]


def main():
    if len(sys.argv) != 7:
        sys.exit(__doc__)
    configure()
    sets = [("Line input", sys.argv[1], sys.argv[2], "ch2", COLORS["primary"]),
            ("Microphone input", sys.argv[3], sys.argv[4], "ch1", COLORS["warm_accent"]),
            ("INST mode", sys.argv[5], sys.argv[6], "ch2", COLORS["cool_accent"])]
    fig = plt.figure(figsize=(7.0, 3.35), constrained_layout=True)
    axes_row, notes_row = fig.subfigures(2, 1, height_ratios=[2.6, 0.55])
    ax1, ax2 = axes_row.subplots(1, 2)
    for name, sw, sh, col, color in sets:
        f, rel, en = curves(sw, sh, col)
        ax1.semilogx(f / 1000, rel, color=color, linewidth=1.5, label=name)
        ax2.loglog(f / 1000, en * 1e9, color=color, linewidth=0.6, label=name)
    ticks = [1, 2, 5, 10, 20, 50, 90]
    for ax in (ax1, ax2):
        ax.set_xlim(1, 90)
        ax.xaxis.set_major_locator(FixedLocator(ticks))
        ax.xaxis.set_major_formatter(matplotlib.ticker.FixedFormatter([str(t) for t in ticks]))
        ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_xlabel(r"Frequency, $f$ (kHz)")
    ax1.set_ylim(-24, 2)
    ax1.set_ylabel("Response re 1 kHz (dB)")
    ax1.text(0.03, 0.05, "(a)", transform=ax1.transAxes)
    ax2.set_ylim(1, 100)
    ax2.yaxis.set_major_formatter(LogFormatterMathtext())
    ax2.set_ylabel(r"Input-referred noise, $e_n$ (nV/$\sqrt{\mathrm{Hz}}$)")
    ax2.text(0.03, 0.05, "(b)", transform=ax2.transAxes)
    nax = notes_row.subplots(1, 1)
    nax.axis("off")
    leg = nax.legend(*ax1.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=3,
                     borderaxespad=0.0)
    nax.annotate("Highest gain. (a) 5 mVpp tone swept by hand, moving maximum over $\\pm$1.2 kHz. "
                 "(b) Inputs shorted; volts from the tone.", xy=(0.0, 0.0), xycoords=leg, xytext=(0, -6),
                 textcoords="offset points", ha="left", va="top")
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "lockin_maxgain_response_noise.png", dpi=600)
    fig.savefig(LOCAL / "lockin_maxgain_response_noise.pdf")
    plt.close(fig)
    print(f"lockin_maxgain_response_noise: PNG in {FIG}, PDF in {LOCAL}")


if __name__ == "__main__":
    main()
