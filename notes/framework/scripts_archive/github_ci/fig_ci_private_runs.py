"""Figure of the plan's subsection on what GitHub Free allows on a private repository (framework_plan.md, Section
184.8): how many runs of the Packages workflow the month's included compute pays for, against the minutes of its
Windows job, for three cases of its Linux and Android jobs' minutes (Eq. 586).

  N = A / (r_W t_W + r_L t_L + r_L t_A)

A = 12 USD, the included compute a month of GitHub Free (GitHub Docs, "GitHub Actions billing",
https://docs.github.com/en/billing/concepts/product-billing/github-actions, the plans' table, read 1 January 2027);
r_W = 0.010 USD a minute (Windows 2-core x64) and r_L = 0.006 USD a minute (Linux 2-core x64), GitHub Docs, "Actions
runner pricing", https://docs.github.com/en/billing/reference/actions-runner-pricing, read the same day. The Android
job runs on Linux, so it takes r_L. The cases of (t_L, t_A), in minutes, are the estimate of Section 184.8, scaled from
the build times measured on the Linux test computer and the laptop: fast (5, 6), middle (6, 7), slow (7, 9); the shaded
band is the Windows job's estimated 10 to 15 minutes. None of these times has been measured on a runner.
The PNG goes into figures/, the PDF into the git-ignored research_records/github_ci/local/.
Run:  python fig_ci_private_runs.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "github_ci" / "local"
NAME = "framework_ci_private_runs"

FONT_SIZE = 8.0
COLORS = {  # the plotting guide's palette
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}
HIGHLIGHT_ALPHA = 0.24
LINEWIDTH = 1.5

A = 12.0    # USD a month, GitHub Free's included compute (see the docstring)
R_W = 0.010  # USD a minute, Windows 2-core x64
R_L = 0.006  # USD a minute, Linux 2-core x64 (the Linux and the Android job)
CASES = [("fast", 5, 6, COLORS["cool_accent"], (0, (5, 2))),
         ("middle", 6, 7, COLORS["primary"], "-"),
         ("slow", 7, 9, COLORS["warm_accent"], (0, (5, 2)))]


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


def runs(t_w, t_l, t_a):
    return A / (R_W * t_w + R_L * t_l + R_L * t_a)


def main():
    configure()
    width, height, panel = 4.2, 3.24, 2.1
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    t_w = np.linspace(5, 40, 351)
    ax.axvspan(10, 15, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, label="_nolegend_", zorder=0)
    for name, t_l, t_a, color, style in CASES:
        ax.plot(t_w, runs(t_w, t_l, t_a), color=color, linewidth=LINEWIDTH, linestyle=style,
                label=rf"{name}: $t_\mathrm{{L}}$ = {t_l} min, $t_\mathrm{{A}}$ = {t_a} min")
    ax.plot([12], [runs(12, 6, 7)], marker="o", markersize=4, color=COLORS["primary"], linestyle="none",
            label=rf"the middle estimate, $t_\mathrm{{W}}$ = 12 min: $N$ = {runs(12, 6, 7):.1f}")
    ax.set_xlim(5, 40)
    ax.set_ylim(0, 120)
    ax.set_xlabel(r"Windows job, $t_\mathrm{W}$ (min)")
    ax.set_ylabel(r"Package runs a month, $N$")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0, handlelength=2.6)
    notes = ["12 USD of included compute a month",
             "Windows 0.010, Linux 0.006 USD a minute",
             "Shaded: the Windows job's estimate",
             "Times scaled from the local builds,",
             "none measured on a runner yet",
             "GitHub's terms as read on 1 January 2027"]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{NAME}.png", dpi=600)
    fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(fig)
    for name, t_l, t_a, _, _ in CASES:
        print(f"{name}: N at t_W = 10, 12, 15 min: "
              + ", ".join(f"{runs(t, t_l, t_a):.1f}" for t in (10, 12, 15)))
    print(NAME)


if __name__ == "__main__":
    main()
