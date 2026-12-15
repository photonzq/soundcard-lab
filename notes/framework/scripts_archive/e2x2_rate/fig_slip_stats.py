"""Figure 172 of the plan (framework_plan.md, Section 70.4): the slips of 23 openings of the E2x2 at 192 kHz, 17 with
the external power connected and 6 without it. Top, one row per opening: the span it was recorded (grey) and a marker at
each slip, on a logarithmic time axis from the start of the streams. Bottom, the share of the openings that had slipped
by each time (the first slip of each opening), for each condition and pooled. Data: the two results files of
loopback_slip_test.py in research_records/e2x2_link/slip_test/. The plot follows the plotting note (Arial, the palette,
legend and notes outside the axes, 600 dpi PNG and PDF).

    python fig_slip_stats.py <results with external power> <results without external power>"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedFormatter, FixedLocator, NullLocator

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF", "grey": "#6F6F6F"}
LW = 1.5
TICKS = [0.5, 1, 2, 5, 10, 20, 50, 100]
T_MIN, T_MAX = 0.45, 115.0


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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def load(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def log_time_axis(ax):
    ax.set_xscale("log")
    ax.set_xlim(T_MIN, T_MAX)
    ax.xaxis.set_major_locator(FixedLocator(TICKS))
    ax.xaxis.set_major_formatter(FixedFormatter([f"{t:g}" for t in TICKS]))
    ax.xaxis.set_minor_locator(NullLocator())


def share_slipped(records):
    """Times of the first slips and, after each, the share of the openings that had slipped, from the start of the
    earliest recording to the end of the latest."""
    firsts = sorted(min(s["t_s"] for s in r["slips"]) for r in records if r["slips"])
    xs, ys = [min(r["recorded_from_s"] for r in records)], [0.0]
    for i, t in enumerate(firsts, 1):
        xs.append(t)
        ys.append(100.0 * i / len(records))
    xs.append(max(r["recorded_from_s"] + r["recorded_s"] for r in records))
    ys.append(ys[-1])
    return xs, ys


def main():
    configure_plot_style()
    groups = [("External power connected", load(sys.argv[1]), COLORS["primary"], "o"),
              ("External power not connected", load(sys.argv[2]), COLORS["warm_accent"], "s")]
    w, h1, h2, panel = 4.2, 2.6, 1.9, 2.1
    fig = plt.figure(figsize=(w + panel, h1 + h2), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[w, panel], height_ratios=[h1, h2])
    a1 = fig.add_subplot(gs[0, 0])
    a2 = fig.add_subplot(gs[1, 0], sharex=a1)
    nax = fig.add_subplot(gs[:, 1])
    nax.axis("off")

    row, n_open, n_slip = 0, 0, 0
    for name, recs, color, marker in groups:
        for r in recs:
            row += 1
            t0 = r["recorded_from_s"]
            a1.plot([t0, t0 + r["recorded_s"]], [row, row], color=COLORS["grey"], lw=0.8, alpha=0.5, zorder=1)
            ts = [s["t_s"] for s in r["slips"]]
            a1.plot(ts, [row] * len(ts), ls="none", marker=marker, ms=4.0, mfc=color, mec=color, zorder=3)
            n_slip += len(ts)
        n_open += len(recs)
    split = len(groups[0][1]) + 0.5
    a1.axhline(split, color=COLORS["annotation"], lw=0.8, ls=(0, (5, 2)), zorder=0)
    a1.set_ylim(row + 0.8, 0.2)
    a1.set_yticks([1, 5, 10, 15, 20, row])
    a1.set_ylabel("Opening, in the order run")
    a1.tick_params(labelbottom=False)
    log_time_axis(a1)

    pooled = groups[0][1] + groups[1][1]
    for (name, recs, color, _), ls in zip(groups, [(0, (5, 2)), (0, (5, 2))]):
        xs, ys = share_slipped(recs)
        a2.step(xs, ys, where="post", color=color, lw=LW, ls=ls)
    xs, ys = share_slipped(pooled)
    a2.step(xs, ys, where="post", color=COLORS["neutral"], lw=LW)
    a2.set_ylim(0, 105)
    a2.set_yticks([0, 25, 50, 75, 100])
    a2.set_xlabel("Time after the streams started (s)")
    a2.set_ylabel("Openings slipped (%)")
    log_time_axis(a2)

    handles = [Line2D([], [], ls="none", marker=m, ms=4.0, mfc=c, mec=c) for _, _, c, m in groups]
    labels = [f"{name}, a slip" for name, _, _, _ in groups]
    handles += [Line2D([], [], color=COLORS["grey"], lw=0.8, alpha=0.5)]
    labels += ["Span recorded"]
    handles += [Line2D([], [], color=c, lw=LW, ls=(0, (5, 2))) for _, _, c, _ in groups]
    labels += [f"{name}, slipped by $t$" for name, _, _, _ in groups]
    handles += [Line2D([], [], color=COLORS["neutral"], lw=LW)]
    labels += ["Both conditions, slipped by $t$"]
    leg = nax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                     borderpad=0.0)
    nax.annotate("\n".join(["Topping E2x2 at 192 kHz, exclusive,",
                            "on Linux; 1 kHz at $-10$ dBFS on",
                            "outputs 1 and 3, inputs 1 to 3",
                            f"recorded; {n_open} openings of 100 s",
                            f"from about 0.56 s; {n_slip} slips, each",
                            "on all three inputs and with a",
                            "zero run on the digital loop"]),
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_e2x2_slip_stats.png", dpi=600)
    fig.savefig(FIG / "framework_e2x2_slip_stats.pdf")
    plt.close(fig)
    print(f"wrote figures/framework_e2x2_slip_stats.png and .pdf ({n_open} openings, {n_slip} slips)")


if __name__ == "__main__":
    main()
