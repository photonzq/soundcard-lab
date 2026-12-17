"""Figure 6 of the frame-drops note (e2x2_frame_drops.md, Section 6; plan Section 72 and Figure 174 before the
move): the slip test's openings of the E2x2 under Windows (shared
mode, the cabled analog loop) against those under Linux (exclusive mode, the note's Section 5.4). Top, one row per Windows
opening, grouped by the setting of the vendor's control panel in the order run: the span recorded, a marker at each
lasting step of a whole number of frames, and a mark at each opening that followed a fresh plug-in of the E2x2 (the
first of each run, and every opening of the runs listed after --replugged). Bottom,
the share of the openings that had stepped by each time, Windows against Linux. Steps are found again from each
opening's events as slip_windows_compare.py does; lines of a results file that record a failed start are left out. The
plot follows the plotting note (Arial, the palette, legend and notes outside the axes, 600 dpi PNG and PDF).

    python fig_slip_windows.py --linux FILE [FILE ...] --windows NAME=FILE[,FILE] [NAME=FILE[,FILE] ...]
        [--replugged FILE ...]"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedFormatter, FixedLocator, NullLocator

sys.path.insert(0, str(Path(__file__).resolve().parent))
from slip_windows_compare import PACKET_FRAMES, rows, steps  # noqa: E402  (the same step rule as the table)

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF", "grey": "#6F6F6F"}
LW = 1.5
TICKS = [0.5, 1, 2, 5, 10, 20, 50, 100]
T_MIN, T_MAX = 0.4, 115.0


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


def log_time_axis(ax):
    ax.set_xscale("log")
    ax.set_xlim(T_MIN, T_MAX)
    ax.xaxis.set_major_locator(FixedLocator(TICKS))
    ax.xaxis.set_major_formatter(FixedFormatter([f"{t:g}" for t in TICKS]))
    ax.xaxis.set_minor_locator(NullLocator())


def share_stepped(records):
    firsts = sorted(min(x["t_s"] for x in s) for s in (steps(r) for r in records) if s)
    xs, ys = [min(r["recorded_from_s"] for r in records)], [0.0]
    for i, t in enumerate(firsts, 1):
        xs.append(t)
        ys.append(100.0 * i / len(records))
    xs.append(max(r["recorded_from_s"] + r["recorded_s"] for r in records))
    ys.append(ys[-1])
    return xs, ys


def main():
    configure_plot_style()
    argv = sys.argv[1:]
    flags = [i for i, a in enumerate(argv) if a.startswith("--")] + [len(argv)]

    def after(flag):
        if flag not in argv:
            return []
        i = argv.index(flag)
        return argv[i + 1:min(k for k in flags if k > i)]

    linux = [r for f in after("--linux") for r in rows(f) if "failed" not in r]
    replugged = {Path(f).resolve() for f in after("--replugged")}
    groups = []
    for spec in after("--windows"):
        name, paths = spec.split("=", 1)
        recs = []
        for path in paths.split(","):
            for r in rows(path):
                if "failed" not in r:
                    r["_replugged"] = Path(path).resolve() in replugged or r.get("opening") == 1
                    recs.append(r)
        groups.append((name, recs))
    windows = [r for _, g in groups for r in g]

    w, h1, h2, panel = 4.2, 3.6, 1.9, 2.2
    fig = plt.figure(figsize=(w + panel, h1 + h2), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[w, panel], height_ratios=[h1, h2])
    a1 = fig.add_subplot(gs[0, 0])
    a2 = fig.add_subplot(gs[1, 0], sharex=a1)
    nax = fig.add_subplot(gs[:, 1])
    nax.axis("off")

    row, centres, names, n_steps = 0, [], [], 0
    for gi, (name, recs) in enumerate(groups):
        first_row = row + 1
        for r in recs:
            row += 1
            t0 = r["recorded_from_s"]
            a1.plot([t0, t0 + r["recorded_s"]], [row, row], color=COLORS["grey"], lw=0.8, alpha=0.5, zorder=1)
            if r["_replugged"]:
                a1.plot([T_MIN * 1.04], [row], ls="none", marker=">", ms=3.5, color=COLORS["neutral"], zorder=3,
                        clip_on=False)
            for x in steps(r):
                big = abs(x["frames"]) >= PACKET_FRAMES
                a1.plot([x["t_s"]], [row], ls="none", marker="o" if big else "^", ms=4.5,
                        color=COLORS["warm_accent"], zorder=4)
                n_steps += 1
        centres.append((first_row + row) / 2)
        names.append(name)
        if gi < len(groups) - 1:
            a1.axhline(row + 0.5, color=COLORS["annotation"], lw=0.8, ls=(0, (5, 2)), zorder=0)
    a1.set_ylim(row + 0.8, 0.2)
    a1.set_yticks(centres)
    a1.set_yticklabels(names)
    a1.tick_params(axis="y", length=0)
    a1.tick_params(labelbottom=False)
    log_time_axis(a1)

    xs, ys = share_stepped(linux)
    a2.step(xs, ys, where="post", color=COLORS["primary"], lw=LW)
    xs, ys = share_stepped(windows)
    a2.step(xs, ys, where="post", color=COLORS["warm_accent"], lw=LW, ls=(0, (5, 2)))
    a2.set_ylim(0, 105)
    a2.set_yticks([0, 25, 50, 75, 100])
    a2.set_xlabel("Time after the streams started (s)")
    a2.set_ylabel("Openings stepped (%)")
    log_time_axis(a2)

    handles = [Line2D([], [], ls="none", marker="o", ms=4.5, color=COLORS["warm_accent"]),
               Line2D([], [], ls="none", marker="^", ms=4.5, color=COLORS["warm_accent"]),
               Line2D([], [], color=COLORS["grey"], lw=0.8, alpha=0.5),
               Line2D([], [], ls="none", marker=">", ms=3.5, color=COLORS["neutral"]),
               Line2D([], [], color=COLORS["primary"], lw=LW),
               Line2D([], [], color=COLORS["warm_accent"], lw=LW, ls=(0, (5, 2)))]
    labels = [f"Windows, a step of {PACKET_FRAMES} frames or more",
              f"Windows, a step of fewer frames",
              "Span recorded",
              "Opening after a fresh plug-in",
              f"Linux, {len(linux)} openings, stepped by $t$",
              f"Windows, {len(windows)} openings, stepped by $t$"]
    leg = nax.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                     borderpad=0.0)
    nax.annotate("\n".join(["Topping E2x2 at 192 kHz; 1 kHz at",
                            "$-10$ dBFS; openings of 100 s from",
                            "about 0.5 s. Windows: shared",
                            "mode, output 1 to inputs 1 and 2,",
                            "rows grouped by the settings of",
                            "the vendor's control panel.",
                            "Linux: exclusive mode, inputs",
                            "1 to 3 (Figure 5)."]),
                 xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                 linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_e2x2_slip_windows.png", dpi=600)
    fig.savefig(FIG / "framework_e2x2_slip_windows.pdf")
    plt.close(fig)
    print(f"wrote figures/framework_e2x2_slip_windows.png and .pdf ({len(windows)} Windows openings, {n_steps} steps; "
          f"{len(linux)} Linux openings)")


if __name__ == "__main__":
    main()
