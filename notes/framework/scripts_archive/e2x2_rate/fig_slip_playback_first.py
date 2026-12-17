"""Figure 9 of the frame-drops note (e2x2_frame_drops.md, Section 8.11; plan Section 75.11 and Figure 185
before the move): the share of the slip test's openings on the E2x2 at
192 kHz under Linux that had slipped by each time after the streams started (each opening's first event; steps on
different inputs within 0.1 s whose sizes agree modulo the tone's period are one event, as in slip_lattice.py), for the
openings of 500 s and of 1200 s without the playback-first flag (the latter over their first 500 s) and for the
openings with it; with --control, also the control run of the note's Section 8.12 (the same evening, the flag cleared), and with
--sequenced, the sequenced start's run of the note's Section 8.13 (the night after, the flag cleared, the engine starting the
capture first). The numbers in the side panel come from slip_playback_first.py's analysis.json and, with
--control-json and --sequenced-json, from slip_control_compare.py's and slip_sequenced_compare.py's. The plot follows
the plotting note (Arial, the palette, legend and notes outside the axes, 600 dpi PNG and PDF).

    python fig_slip_playback_first.py FLAG_RESULTS BASE500_RESULTS BASE1200_RESULTS ANALYSIS_JSON
        [--control CONTROL_RESULTS --control-json CONTROL_ANALYSIS_JSON]
        [--sequenced SEQUENCED_RESULTS --sequenced-json SEQUENCED_ANALYSIS_JSON]"""
import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}
MERGE_S = 0.1  # steps on different inputs within this many seconds are one event (the note's Section 5.1)
T_END = 500.0  # the span every opening of every run recorded after the streams started (s)
TICKS = [0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500]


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


def first_events(path):
    """Each opening's first event time after the streams started, or None; and the number of openings."""
    out = []
    for ln in Path(path).read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        r = json.loads(ln)
        if "failed" in r:
            continue
        period = r["rate"] // r["freq"]
        ev = []
        for s in sorted(r.get("slips", []), key=lambda s: s["t_s"]):
            if ev and abs(s["t_s"] - ev[-1][0]) < MERGE_S and (s["frames"] - ev[-1][1]) % period == 0:
                continue
            ev.append([s["t_s"], s["frames"]])
        out.append(ev[0][0] if ev else None)
    return out


def fmt_sci(val, precision=1):
    """A number as a times ten to the b in mathtext (the plotting note's fmt_scientific)."""
    exponent = int(np.floor(np.log10(abs(val)))) if val != 0 else 0
    coeff = val / (10 ** exponent)
    return rf"${coeff:.{precision}f} \times 10^{{{exponent}}}$"


def main():
    configure_plot_style()
    flag, b500, b1200 = (first_events(p) for p in sys.argv[1:4])
    res = json.loads(Path(sys.argv[4]).read_text(encoding="utf-8"))
    control = first_events(sys.argv[sys.argv.index("--control") + 1]) if "--control" in sys.argv else None
    cres = (json.loads(Path(sys.argv[sys.argv.index("--control-json") + 1]).read_text(encoding="utf-8"))
            if "--control-json" in sys.argv else None)
    sequenced = first_events(sys.argv[sys.argv.index("--sequenced") + 1]) if "--sequenced" in sys.argv else None
    sres = (json.loads(Path(sys.argv[sys.argv.index("--sequenced-json") + 1]).read_text(encoding="utf-8"))
            if "--sequenced-json" in sys.argv else None)
    fig = plt.figure(figsize=(4.2 + 2.3, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.3])
    notes.axis("off")
    t = np.geomspace(0.5, T_END, 2000)
    curves = [(b500, COLORS["primary"], "-", f"Without the flag, openings of 500 s ({len(b500)})"),
              (b1200, COLORS["neutral"], (0, (5, 2)), f"Without the flag, openings of 1200 s ({len(b1200)}),\n"
                                                      "their first 500 s")]
    if control is not None:  # the control of the note's Section 8.12: the same evening, the flag cleared
        curves.append((control, COLORS["warm_accent"], "-", f"Control, the same evening without\nthe flag "
                                                            f"({len(control)})"))
    if sequenced is not None:  # the note's Section 8.13: the night after, the flag cleared, the capture started first
        curves.append((sequenced, COLORS["purple_accent"], "-", f"Capture started first, the night after,\n"
                                                                f"without the flag ({len(sequenced)})"))
    curves.append((flag, COLORS["cool_accent"], "-", f"Playback first ({len(flag)})"))
    for firsts, color, style, label in curves:
        f = np.array([x for x in firsts if x is not None and x <= T_END])
        share = np.array([(f <= x).sum() for x in t]) / len(firsts) * 100
        ax.step(t, share, where="post", color=color, linestyle=style, linewidth=1.5, label=label)
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(TICKS))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xlim(0.5, T_END)
    ax.set_ylim(-3, 100)
    ax.set_xlabel(r"Time after the streams started, $t$ (s)")
    ax.set_ylabel("Openings that had slipped by $t$ (%)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    runs, tests = res["runs"], res["tests"]
    fl = runs["FLAG"]
    rate = tests["rate_vs_BASE500"]
    text = "\n".join([
        f"Playback first: {fl['slipped']} of {fl['openings']} slipped",
        f"(95 % interval 0 to {100 * fl['ci95'][1]:.0f} %)",
        f"Against {tests['fisher_slipped_vs_both']['table'][1][0]} of "
        f"{sum(tests['fisher_slipped_vs_both']['table'][1])} without the flag:",
        "Fisher's exact test, $p$ = " + fmt_sci(tests["fisher_slipped_vs_both"]["p_one_sided"]),
        f"Events in {fl['recorded_s']:.0f} s: {fl['events']}, against {rate['expected_flag']:.2f}",
        "at the 500 s run's rate, $p$ = " + fmt_sci(rate["p"]) + " (Eq. 17)"] + ([
        f"Control: {cres['runs']['CONTROL']['slipped']} of {cres['runs']['CONTROL']['openings']} slipped; "
        "against the flag,",
        "Fisher's exact test, $p$ = " + fmt_sci(cres["tests"]["flag_vs_control_openings"])] if cres else []) + ([
        f"Capture first: {sres['runs']['SEQUENCED']['slipped']} of {sres['runs']['SEQUENCED']['openings']} slipped; "
        "against the flag,",
        "Fisher's exact test, $p$ = " + fmt_sci(sres["tests"]["sequenced_vs_flag_openings"]["one_sided"])]
        if sres else []))
    notes.annotate(text, xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left",
                   va="top", linespacing=1.5)
    FIG.mkdir(exist_ok=True)
    for ext, kw in ((".png", {"dpi": 600}), (".pdf", {})):
        fig.savefig(FIG / f"framework_e2x2_playback_first{ext}", **kw)
    plt.close(fig)
    print("wrote", FIG / "framework_e2x2_playback_first.png")


if __name__ == "__main__":
    main()
