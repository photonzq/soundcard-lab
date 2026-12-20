"""Figure 358 of plan Section 111.16: the E2x2's analog loop as measured (pzfit_loopback_live.py, put together by
pzfit_loopback_merge.py) with the curve fit over all points (Max Order, floor 1e-3, four zeros fixed at 0 Hz):
(a) the gain against the mid band, (b) the phase, (c) each fit's relative deviation |H_fit / H - 1| at the points
against the points' own noise 10^(-SNR/20) and the floor, with the fit at floor 0 to 50 kHz beside it.

Reads research_records/pz_fit/local/loopback_o1i1_merged.json and the replies merged_m_max_all_fl3_o4_reply.json and
merged_m_max_50k_reply.json beside it; writes notes/framework/figures/framework_pzfit_loopback.png (600 dpi) and the
PDF into research_records/pz_fit/local/.

Run:  python fig_pzfit_loopback.py
"""
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogLocator, NullFormatter

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
FIGURES = FW / "figures"
LOCAL = FW / "research_records" / "pz_fit" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "grey_accent": "#6F6F6F", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
LW = 1.5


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
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def expand(lst):
    out = []
    for re, im in lst:
        out += [complex(re, abs(im)), complex(re, -abs(im))] if im else [complex(re, 0.0)]
    return out


def model(rep, f):
    """Plan Eq. 449: K prod(jf - z) / prod(jf - p) exp(-j 2 pi f T), the roots in Hz."""
    s = 1j * np.asarray(f, float)
    m = rep["gain"] * np.exp(-2j * np.pi * s.imag * rep["delay"])
    for z in expand(rep["zeros"]):
        m = m * (s - z)
    for p in expand(rep["poles"]):
        m = m / (s - p)
    return m


def main():
    configure_plot_style()
    merged = json.loads((LOCAL / "loopback_o1i1_merged.json").read_text(encoding="utf-8"))
    fit = json.loads((LOCAL / "merged_m_max_all_fl3_o4_reply.json").read_text(encoding="utf-8"))
    fit0 = json.loads((LOCAL / "merged_m_max_50k_reply.json").read_text(encoding="utf-8"))
    rows = merged["rows"]
    f = np.array(rows[0], float)
    h = 10 ** (np.array(rows[1], float) / 20) * np.exp(1j * np.radians(np.array(rows[2], float)))
    snr = np.array(rows[10], float)
    second = (f < 2.0 * (1 - 1e-6)) | (f >= 60000.0)
    mid = (f > 300) & (f < 3000)
    g0 = float(np.median(20 * np.log10(np.abs(h[mid]))))
    gain = 20 * np.log10(np.abs(h)) - g0
    phase = np.degrees(np.unwrap(np.angle(h)))
    phase -= 360.0 * np.round(phase[np.argmin(np.abs(f - 1000.0))] / 360.0)
    fd = np.logspace(np.log10(0.2), np.log10(95900.0), 3000)
    md = model(fit, fd)
    gd = 20 * np.log10(np.abs(md)) - g0
    pd = np.degrees(np.unwrap(np.angle(md)))
    k = np.argmin(np.abs(fd - 1000.0))
    pd -= 360.0 * np.round((pd[k] - np.interp(1000.0, f, phase)) / 360.0)
    dev = 20 * np.log10(np.abs(model(fit, f) / h - 1))
    in0 = f <= fit0["f_hi"] * (1 + 1e-6)
    dev0 = 20 * np.log10(np.abs(model(fit0, f[in0]) / h[in0] - 1))
    hp = sorted(-p[0] for p in fit["poles"] if p[1] == 0 and p[0] < 0 and -p[0] < 100)

    fig = plt.figure(figsize=(4.2 + 2.3, 5.6), constrained_layout=True)
    gs = fig.add_gridspec(3, 2, width_ratios=[4.2, 2.3], height_ratios=[1.0, 1.0, 1.0])
    ax1 = fig.add_subplot(gs[0, 0])
    ax2 = fig.add_subplot(gs[1, 0], sharex=ax1)
    ax3 = fig.add_subplot(gs[2, 0], sharex=ax1)
    notes = fig.add_subplot(gs[:, 1])
    notes.axis("off")
    mk = dict(linestyle="none", markersize=3.2, markeredgewidth=0.8)
    for ax, y, yd in ((ax1, gain, gd), (ax2, phase, pd)):
        ax.plot(fd, yd, color=COLORS["warm_accent"], linewidth=LW, label="Fit over all points, floor $10^{-3}$",
                zorder=2)
        ax.plot(f[~second], y[~second], "o", color=COLORS["primary"], markerfacecolor="none",
                label="Measured, first session", zorder=3, **mk)
        ax.plot(f[second], y[second], "s", color=COLORS["cool_accent"], markerfacecolor="none",
                label="Measured, second session (re-referenced)", zorder=3, **mk)
    ax1.axhline(-3.0, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)), zorder=1)
    for x, label, ha in ((4.499, "4.50 Hz", "left"), (89275.0, "89.3 kHz", "right")):
        ax1.annotate(label, xy=(x, -3.0), xytext=(x * (1.6 if ha == "left" else 1 / 1.6), -12.0), ha=ha,
                     va="center", color=COLORS["text"],
                     arrowprops=dict(arrowstyle="-", color=COLORS["annotation"], linewidth=0.8))
    for p in hp:
        ax1.plot([p, p], [-39.0, -36.0], color=COLORS["neutral"], linewidth=1.0)
    ax1.set_ylim(-40.0, 4.0)
    ax1.set_ylabel("Gain against mid band (dB)")
    ax1.text(0.02, 0.88, "(a)", transform=ax1.transAxes)
    ax2.set_ylabel("Phase (deg)")
    ax2.set_ylim(-300.0, 300.0)
    ax2.set_yticks([-270, -180, -90, 0, 90, 180, 270])
    ax2.text(0.02, 0.06, "(b)", transform=ax2.transAxes)
    ax3.plot(f, -snr, "x", color=COLORS["grey_accent"], markersize=3.0, markeredgewidth=0.8, linestyle="none",
             label="Each point's noise, $10^{-\\mathrm{SNR}/20}$", zorder=2)
    ax3.axhline(-60.0, color=COLORS["neutral"], linewidth=1.0, linestyle=(0, (5, 2)), label="Floor $10^{-3}$",
                zorder=1)
    ax3.plot(f, dev, "o", color=COLORS["warm_accent"], markersize=3.0, linestyle="none",
             label="Deviation, fit over all points, floor $10^{-3}$", zorder=3)
    ax3.plot(f[in0], dev0, "^", color=COLORS["primary"], markersize=3.0, markerfacecolor="none",
             markeredgewidth=0.8, linestyle="none", label="Deviation, fit to 50 kHz, floor 0", zorder=3)
    ax3.set_ylabel("Relative deviation (dB)")
    ax3.set_ylim(-125.0, -25.0)
    ax3.text(0.02, 0.06, "(c)", transform=ax3.transAxes)
    ax3.set_xscale("log")
    ax3.set_xlim(0.2, 1.3e5)
    ax3.xaxis.set_major_locator(LogLocator(base=10, numticks=12))
    ax3.xaxis.set_minor_locator(LogLocator(base=10, subs=np.arange(2, 10), numticks=12))
    ax3.xaxis.set_minor_formatter(NullFormatter())
    ax3.set_xlabel("Frequency, $f$ (Hz)")
    for ax in (ax1, ax2):
        plt.setp(ax.get_xticklabels(), visible=False)
    handles, labels = [], []
    for ax in (ax1, ax3):
        hh, ll = ax.get_legend_handles_labels()
        for a, b in zip(hh, ll):
            if b not in labels:
                handles.append(a)
                labels.append(b)
    leg = notes.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    lines = ["Mid-band gain " + f"{g0:.2f}".replace("-", "\u2212") + " dB",
             f"Fit over all {fit['points']} points: {fit['free_poles']} poles,",
             f"{fit['free_zeros']} zeros free, four zeros fixed at 0 Hz,",
             f"$\\chi^2_\\nu = {fit['chi2_nu']:.2f}$",
             "High-pass poles (ticks in (a)):",
             ", ".join(f"{p:.3f}" for p in hp) + " Hz",
             f"Fit to 50 kHz, floor 0: {fit0['free_poles']} poles,",
             f"{fit0['free_zeros']} zeros, $\\chi^2_\\nu = {fit0['chi2_nu']:.2f}$"]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    FIGURES.mkdir(exist_ok=True)
    fig.savefig(FIGURES / "framework_pzfit_loopback.png", dpi=600)
    fig.savefig(LOCAL / "framework_pzfit_loopback.pdf")
    plt.close(fig)
    print(f"written framework_pzfit_loopback.png; high-pass poles {hp}; deviation of the fit at most "
          f"{np.max(dev):.1f} dB; of the floor-0 fit at most {np.max(dev0):.1f} dB")


if __name__ == "__main__":
    main()
