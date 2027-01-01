"""Figure of the plan's section on choosing the best audio interface by default (framework_plan.md, Section 185.5):
where the main page's measurement band starts, against the rate the input runs at, for three transform lengths of the
spectrum with its default window (Eq. 587).

  f_first = max(h + 1, ceil(f_lo / df)) df,   df = f_s / N

The rule is the one the gateway and the check library apply (notes/framework/interfaces.md, Section 18, "Spectrum":
"The first bin for spectrum measurements is max(h+1, ceil(f_lo / df))"). h = 7 bins is the half width of the main
lobe of HFT144D, the default window since plan Section 63 (the same paragraph of interfaces.md lists h for each
window: "5, 6 and 7 HFT90D, HFT116D and HFT144D"). f_lo = 20 Hz is the band's default lower edge
(gateway/src/main_page.cpp, jnum(mc, "f_lo", 20.0) and jnum(c, "f_lo", 20.0)). N = 8192 is the default spectrum's
length (plan Section 60.1: "the default spectrum, HFT144D ... with 8192 points at 48 kHz"); 32 768 and 131 072 are
longer lengths for comparison. The rates are the eight the device list's probe tries (engine/src/device_list.h,
kDeviceRates). Nothing here is measured: the figure evaluates the rule.
The PNG goes into figures/, the PDF into the git-ignored research_records/best_interface/local/.
Run:  python fig_best_rate_band.py
"""
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, NullFormatter, NullLocator  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "best_interface" / "local"
NAME = "framework_best_rate_band"

FONT_SIZE = 8.0
COLORS = {  # the plotting guide's palette
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}
LINEWIDTH = 1.5

RATES = [44100, 48000, 88200, 96000, 176400, 192000, 352800, 384000]  # device_list.h, kDeviceRates
H_HFT144D = 7   # bins, the main lobe's half width of HFT144D (interfaces.md, Section 18)
F_LO = 20.0     # Hz, the band's default lower edge (main_page.cpp)
LENGTHS = [(8192, "8192 points, the default", COLORS["warm_accent"], "-"),
           (32768, "32 768 points", COLORS["primary"], "-"),
           (131072, "131 072 points", COLORS["cool_accent"], "-")]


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


def first_frequency(fs, n, h=H_HFT144D, f_lo=F_LO):
    """Eq. 587: the band's first bin, max(h + 1, ceil(f_lo / df)), times df = fs / n, in Hz."""
    df = fs / n
    return max(h + 1, math.ceil(f_lo / df)) * df


def main():
    configure()
    width, height, panel = 4.2, 3.24, 1.9
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    khz = [r / 1000.0 for r in RATES]
    for n, label, color, style in LENGTHS:
        f = [first_frequency(r, n) for r in RATES]
        ax.plot(khz, f, style, color=color, linewidth=LINEWIDTH, marker="o", markersize=3, label=label)
    ax.axhline(F_LO, color=COLORS["neutral"], linewidth=LINEWIDTH, linestyle=(0, (5, 2)),
               label="20 Hz, the band's default lower edge")
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.xaxis.set_major_locator(FixedLocator([48, 96, 192, 384]))
    ax.xaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.yaxis.set_major_locator(FixedLocator([10, 20, 50, 100, 200, 500]))
    ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.set_xlim(40, 420)
    ax.set_ylim(10, 600)
    ax.set_xlabel(r"Rate the input runs at, $f_s$ (kHz)")
    ax.set_ylabel(r"Measurement band's first frequency, $f_\mathrm{first}$ (Hz)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["Window HFT144D, the default:", r"main lobe $h = 7$ bins each side",
             r"$f_\mathrm{first} = \max(h+1,\ \lceil f_\mathrm{lo}/\Delta f\rceil)\,\Delta f$",
             r"$\Delta f = f_s / N$ (Eq. 587)",
             "Markers: the eight rates",
             "the device list's probe tries"]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{NAME}.png", dpi=600)
    fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(fig)
    for n, label, _, _ in LENGTHS:
        row = ", ".join(f"{r / 1000:g} kHz {first_frequency(r, n):.2f} Hz" for r in RATES)
        print(f"N = {n}: {row}")


if __name__ == "__main__":
    main()
