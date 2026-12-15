"""Figure 176 of the plan (framework_plan.md, Section 74): the slip test's openings of 500 s on the E2x2 at 192 kHz under
Linux. Top, one row per opening in the order run: the slips (events merged across inputs, as slip_lattice.py merges
them) against the time after the streams started, with the lattice t0 + k T of slip_lattice.py's least-squares fit
drawn as thin dashed lines. Bottom left, the events after 10 s folded on the lattice: their residual in fractions of
the period, against the count that times at random would put in each bin. Bottom right, the fit's numbers. Data: the
results file in research_records/e2x2_link/slip_test/linux_500s/ and the lattice of lattice.json beside it. The plot
follows the plotting note (Arial, the palette, notes outside the axes, 600 dpi PNG and PDF).

    python fig_slip_lattice.py RESULTS LATTICE_JSON"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "highlight": "#EED671", "annotation": "#767676", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF", "grey": "#6F6F6F"}
HIGHLIGHT_ALPHA = 0.24
T_MIN = 10.0  # the events after this time are the ones fitted (slip_lattice.py's default --tmin)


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


def events(path):
    rows = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if "failed" in r:
            continue
        period = r["rate"] // r["freq"]
        ev = []
        for s in sorted(r.get("slips", []), key=lambda s: s["t_s"]):
            if ev and abs(s["t_s"] - ev[-1][0]) < 0.1 and (s["frames"] - ev[-1][1]) % period == 0:
                continue
            ev.append([s["t_s"], s["frames"]])
        rows.append((r["recorded_from_s"], r["recorded_from_s"] + r["recorded_s"], ev, period))
    return rows


def main():
    configure_plot_style()
    rows = events(sys.argv[1])
    lat = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["lattice"]
    t0, T = lat["t0"], lat["T"]
    fig = plt.figure(figsize=(7.0, 5.0), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[3.0, 1.6], width_ratios=[3.6, 3.4])
    ax = fig.add_subplot(gs[0, :])
    axh = fig.add_subplot(gs[1, 0])
    notes = fig.add_subplot(gs[1, 1])
    notes.axis("off")
    t_end = max(b for _, b, _, _ in rows)
    for k in range(0, int((t_end - t0) / T) + 1):
        ax.axvline(t0 + k * T, color=COLORS["annotation"], linewidth=0.5, alpha=0.45, linestyle=(0, (5, 2)),
                   zorder=0)
    ax.axvspan(0, T_MIN, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    kinds = {"two": (COLORS["primary"], "o"), "three": (COLORS["warm_accent"], "s"),
             "four": (COLORS["purple_accent"], "D")}
    late = []
    for i, (a, b, ev, period) in enumerate(rows, start=1):
        if b - a < 499.0:  # a row is drawn only for an opening recorded for less than the whole 500 s
            ax.plot([a, b], [i, i], color=COLORS["grey"], linewidth=0.5, alpha=0.5, zorder=1)
        for t, fr in ev:
            n = abs(fr)
            kind = "four" if abs(n - period / 2) <= 2 else ("three" if n > 60 else "two")
            c, m = kinds[kind]
            ax.plot(t, i, m, color=c, markersize=3.2, markeredgewidth=0, zorder=3)
            if t > T_MIN:
                late.append(t)
    ax.set_xlim(0, 505)
    ax.set_ylim(len(rows) + 1, 0)
    ax.set_xlabel(r"Time after the streams started, $t$ (s)")
    ax.set_ylabel("Opening, in the order run")
    handles = [Line2D([], [], marker="o", color=kinds["two"][0], linestyle="none", markersize=3.2,
                      label="Slip of about two packets (46 to 50 frames)"),
               Line2D([], [], marker="s", color=kinds["three"][0], linestyle="none", markersize=3.2,
                      label="Slip of about three packets (71 or 72 frames)"),
               Line2D([], [], marker="D", color=kinds["four"][0], linestyle="none", markersize=3.2,
                      label=r"Slip of 96 frames ($\pm$, half the tone's period)"),
               Line2D([], [], color=COLORS["annotation"], linewidth=0.5, alpha=0.45, linestyle=(0, (5, 2)),
                      label=r"Lattice $t_0 + k\,T$")]
    late = np.array(late)
    ph = ((late - t0) / T + 0.5) % 1.0 - 0.5
    bins = np.linspace(-0.5, 0.5, 21)
    axh.hist(ph, bins=bins, color=COLORS["primary"], edgecolor=COLORS["background"], linewidth=0.5,
             label=f"Events after {T_MIN:g} s")
    axh.axhline(len(late) / (len(bins) - 1), color=COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)),
                label="Times at random, per bin")
    axh.set_xlim(-0.5, 0.5)
    axh.set_xlabel(r"Residual from the nearest lattice point, $(t - t_0)/T - k$")
    axh.set_ylabel("Events per bin")
    axh.yaxis.set_major_locator(MaxNLocator(integer=True))
    handles += [axh.patches[0], axh.lines[0]]
    leg = notes.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    text = "\n".join([
        rf"$t_0 = {t0:.2f} \pm {lat['se_t0']:.2f}$ s, $T = {T:.3f} \pm {lat['se_T']:.3f}$ s",
        rf"$N = {lat['events']}$ events after {T_MIN:g} s, rms residual {lat['rms']:.2f} s",
        rf"Rayleigh $R = {lat['R']:.3f}$; random sets: 99th percentile {lat['mc_p99']:.3f}",
        "Shaded: the first 10 s, not fitted"])
    notes.annotate(text, xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left",
                   va="top", linespacing=1.5)
    FIG.mkdir(exist_ok=True)
    for ext, kw in ((".png", {"dpi": 600}), (".pdf", {})):
        fig.savefig(FIG / f"framework_e2x2_slip_lattice{ext}", **kw)
    plt.close(fig)
    print("wrote", FIG / "framework_e2x2_slip_lattice.png")


if __name__ == "__main__":
    main()
