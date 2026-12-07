"""Two figures for the sound-card MCA section, both from soundcard_mca_budget.py.

converter_noise_share: the converter's share of a line's width (FWHM over the positive full scale, ppm) against the
  trapezoid's rise time, for the two interfaces with their measured noise shapes at 192 kHz, without and with a
  40 kHz software low-pass before the trapezoid; dashed horizontal lines give detector line widths in the same unit
  when the highest energy of interest sits at half of the positive full scale.
mca_throughput: accepted against input count rate for three sound-card shapings (Eq. 11) and for Amptek's PX5 at
  peaking times of 25.6 and 0.8 us, whose pile-up rejection covers 1.05 peaking times on each side (PX5 data sheet,
  p. 2), so its accepted rate is n exp(-2.1 n T_P).

Writes figures/converter_noise_share.png/.pdf and figures/mca_throughput.png/.pdf.  Run:  python fig_mca_noise_and_rate.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

import soundcard_mca_budget as b  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
FONT_SIZE = 8.0
C = {"primary": "#385C9E", "warm": "#9E403D", "cool": "#477A57", "purple": "#6B5B95", "teal": "#3F7F82",
     "brown": "#7D5C46", "grey": "#6F6F6F", "annot": "#767676", "text": "#272727", "axes": "#000000"}


def style():
    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white", "axes.edgecolor": C["axes"],
        "axes.labelcolor": C["text"], "text.color": C["text"], "xtick.color": C["axes"], "ytick.color": C["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
        "font.size": FONT_SIZE, "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": True,
        "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
        "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def plain(v, _):
    return f"{v:g}"


def noise_share():
    f = np.linspace(1.0, b.FS / 2, 200_000)
    rises = np.geomspace(5e-6, 100e-6, 80)
    tau_f, tau_d = 40e-6, 100e-6
    fig = plt.figure(figsize=(4.2 + 2.2, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.2])
    notes.axis("off")
    for (name, p), col in zip(b.INTERFACES.items(), (C["primary"], C["warm"])):
        s_w = b.white_density(p["dr_unweighted"])
        dens = b.shaped_density(f, s_w, p["rise_db"], p["f_knee"], p["f_top"])
        pz = 1 + 1 / (2 * np.pi * np.maximum(f, 100.0) * tau_d) ** 2
        raw, lp = [], []
        for tr in rises:
            h2 = b.trapezoid_h2(f, tr, tau_f)
            raw.append(np.sqrt(np.trapezoid(dens * h2 * pz, f)))
            lp.append(np.sqrt(np.trapezoid(dens * h2 * pz * b.software_lowpass_h2(f, 40e3), f)))
        ax.plot(rises * 1e6, b.FWHM_PER_SIGMA * np.array(raw) * 1e6, color=col, lw=1.5,
                label=f"{name}, measured noise")
        ax.plot(rises * 1e6, b.FWHM_PER_SIGMA * np.array(lp) * 1e6, color=col, lw=1.5, linestyle=(0, (5, 2)),
                label=f"{name}, 40 kHz software low-pass")
    refs = (("HPGe, 1.8 keV at 1332 keV; 3 MeV at half scale", 1.8 / 6000, C["cool"]),
            ("SDD, 125 eV at 5.9 keV; 40 keV at half scale", 0.125 / 80, C["purple"]),
            ("NaI(Tl), 46 keV at 662 keV; 3 MeV at half scale", 46.0 / 6000, C["brown"]))
    for label, val, col in refs:
        ax.axhline(val * 1e6, color=col, lw=1.0, linestyle=(0, (1.5, 1.5)), label=label)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(5, 100)
    ax.set_ylim(1, 2e4)
    ax.xaxis.set_major_formatter(FuncFormatter(plain))
    ax.yaxis.set_major_formatter(FuncFormatter(plain))
    ax.set_xlabel("Trapezoid rise time (µs)")
    ax.set_ylabel("Line width, FWHM (ppm of positive full scale)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0, 1), borderaxespad=0,
                       borderpad=0)
    notes.annotate("Flat top 40 µs; pole-zero for a\n100 µs high-pass; 192 kHz.\nDotted: detector line widths.",
                   xy=(0, 0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    out = FIG / "converter_noise_share"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", out.with_suffix(".png"))


def throughput():
    n = np.geomspace(100, 1e6, 400)
    fig = plt.figure(figsize=(4.2 + 2.2, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.2])
    notes.axis("off")
    for (tr, tf), col in zip(((10e-6, 20e-6), (20e-6, 40e-6), (50e-6, 40e-6)), (C["primary"], C["warm"], C["cool"])):
        ts = b.span(tr, tf)
        ax.plot(n, n * np.exp(-n * ts), color=col, lw=1.5,
                label=f"Sound card, rise {tr*1e6:.0f} µs, flat {tf*1e6:.0f} µs")
    for tp, col in ((25.6e-6, C["purple"]), (0.8e-6, C["grey"])):
        ax.plot(n, n * np.exp(-2.1 * n * tp), color=col, lw=1.5, linestyle=(0, (5, 2)),
                label=f"PX5, peaking time {tp*1e6:g} µs")
    ax.plot(n, n, color=C["annot"], lw=0.8, linestyle=":", label="No losses")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(100, 1e6)
    ax.set_ylim(100, 3e5)
    ax.set_xlabel("Input count rate (counts/s)")
    ax.set_ylabel("Accepted count rate (counts/s)")
    notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0, 1), borderaxespad=0,
                 borderpad=0)
    out = FIG / "mca_throughput"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", out.with_suffix(".png"))


if __name__ == "__main__":
    style()
    noise_share()
    throughput()
