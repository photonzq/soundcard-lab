"""Figure 235 of framework_plan.md, Section 91: the noise of the main page's correlation against lag, as the engine
computes it (engine/src/spectrum.cpp, welch_correlation: the plain form divided by the window's circular correlation
c_w, clipped at 0.001), over its noise at lag 0, for a record of N = 8192 frames and four of the engine's windows:
Hann, the 7-term Blackman-Harris (Albrecht's 7-term window lies on it), HFT90D and HFT144D (the spectrum's default).
G_e(tau) = sqrt(sum_n w[n]^2 w[(n+tau) mod N]^2) / (sum w^2 max(c_w(tau), 0.001)) over sqrt(sum w^4) / sum w^2, for two
unrelated white signals (scripts_archive/corr_lag_limit/corr_edge_numbers.py gives the table). The limit, 0.7 of the
N/4 lags each side, is marked.

Writes ../figures/framework_corr_edges.png (600 dpi) and the PDF into ../research_records/corr_lag_limit/local/
(git-ignored). Follows the plotting guide (Arial 8 pt, its palette, box on, ticks in, mathtext for symbols).
Run:  python fig_corr_edges.py
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
LOCAL = HERE.parent / "research_records" / "corr_lag_limit" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF", "highlight": "#EED671"}

N = 8192
WINDOWS = [  # engine/src/spectrum.cpp, window_fill_d; label, coefficients, colour
    ("Hann", [0.5, 0.5], COLORS["primary"]),
    ("Blackman-Harris, 7 terms", [0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
                                  0.01081174209837, 0.00077658482522, 0.00001388721735], COLORS["cool_accent"]),
    ("HFT90D", [1.0, 1.942604, 1.340318, 0.440811, 0.043097], COLORS["purple_accent"]),
    ("HFT144D (default)", [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360],
     COLORS["warm_accent"]),
]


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


def window(a):
    x = 2.0 * np.pi * np.arange(N) / N
    return sum(((-1) ** k) * a[k] * np.cos(k * x) for k in range(len(a)))


def noise_growth(w, taus):
    s2 = np.sum(w * w)
    noise0 = np.sqrt(np.sum(w ** 4)) / s2
    out = []
    for tau in taus:
        ws = np.roll(w, -tau)
        cw = np.sum(w * ws) / s2
        out.append(np.sqrt(np.sum(w ** 2 * ws ** 2)) / s2 / max(cw, 1e-3) / noise0)
    return np.array(out)


def main():
    configure_plot_style()
    taus = np.arange(0, N // 4 + 1, 8)
    f = taus / (N / 4)
    fig, ax = plt.subplots(figsize=(4.2, 3.0), constrained_layout=True)
    ax.axvspan(0.7, 1.0, color=COLORS["highlight"], alpha=0.24, linewidth=0, label="_nolegend_", zorder=0)
    for label, a, colour in WINDOWS:
        g = noise_growth(window(a), taus)
        print(f"{label}: G_e at 0.7 = {np.interp(0.7, f, g):.2f}, at 1.0 = {g[-1]:.1f}, largest {g.max():.0f} "
              f"at {f[np.argmax(g)]:.3f}")
        ax.plot(f, g, linewidth=1.5, color=colour, label=label)
    ax.axvline(0.7, linestyle=(0, (5, 2)), linewidth=1.5, color=COLORS["neutral"], label="_nolegend_")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlim(0.0, 1.0)
    ax.set_ylim(0.8, 400)
    ax.set_xlabel(r"Lag, $|\tau|$ (fraction of $N/4$)")
    ax.set_ylabel(r"Noise over its value at lag 0, $G_e$")
    ax.text(0.69, 250, "limit, 0.7", ha="right", va="center", color=COLORS["text"])
    ax.legend(loc="upper left")  # the empty corner above the curves
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_corr_edges.png", dpi=600)
    fig.savefig(LOCAL / "framework_corr_edges.pdf")
    plt.close(fig)
    print(f"wrote {FIG / 'framework_corr_edges.png'}")


if __name__ == "__main__":
    main()
