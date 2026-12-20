"""Figure 16 of the frame-drops note (e2x2_frame_drops.md, Section 12; framework_plan.md, Section 110.18): the share of
the slip test's openings on the E2x2 at 192 kHz that had slipped by each time after the streams started, each
opening's first event read as fig_slip_playback_first.py reads it (that script's reading, style, palette and scientific
number format are imported), for the openings through ASIO under Windows, the openings of 500 s under Linux without
the playback-first flag and with it, and the openings of 100 s under Windows through WASAPI's shared mode over the
100 s they recorded. The numbers in the side panel come from slip_asio_compare.py's JSON. The plot follows the plotting
note (Arial, the palette, legend and notes outside the axes, 600 dpi PNG and PDF).

    python fig_slip_asio.py ASIO_RESULTS BASE500_RESULTS FLAG_RESULTS WINDOWS_RESULTS[,...] COMPARE_JSON"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

from fig_slip_playback_first import COLORS, FIG, TICKS, configure_plot_style, first_events, fmt_sci  # noqa: E402

T_END = 500.0      # the span the openings of 500 s recorded after the streams started (s)
WINDOWS_S = 100.0  # the span the Windows openings through WASAPI recorded (the note's Section 6.1)


def main():
    configure_plot_style()
    asio, b500, flag = (first_events(p) for p in sys.argv[1:4])
    windows = [f for p in sys.argv[4].split(",") for f in first_events(p)]
    res = json.loads(Path(sys.argv[5]).read_text(encoding="utf-8"))
    fig = plt.figure(figsize=(4.2 + 2.4, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.4])
    notes.axis("off")
    curves = [(b500, T_END, COLORS["primary"], "-", f"Linux, without the flag ({len(b500)})"),
              (flag, T_END, COLORS["cool_accent"], (0, (5, 2)), f"Linux, playback first ({len(flag)})"),
              (windows, WINDOWS_S, COLORS["neutral"], (0, (5, 2)), f"Windows, WASAPI shared, openings\nof 100 s "
                                                                    f"({len(windows)})"),
              (asio, T_END, COLORS["warm_accent"], "-", f"Windows, ASIO, 256 frames ({len(asio)})")]
    for firsts, t_end, color, style, label in curves:
        t = np.geomspace(0.5, t_end, 2000)
        f = np.array([x for x in firsts if x is not None and x <= t_end])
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
    a, b, w = runs["ASIO"], runs["BASE500"], runs["WINDOWS"]
    rate = tests["rate_vs_BASE500"]
    vs_b = tests["fisher_vs_BASE500"]
    vs_w = tests["fisher_first_100s_vs_WINDOWS"]
    text = "\n".join([
        f"ASIO: {a['slipped']} of {a['openings']} slipped",
        f"(95 % interval {100 * a['ci95'][0]:.0f} to {100 * a['ci95'][1]:.0f} %)",
        f"Against {b['slipped']} of {b['openings']} under Linux without the flag:",
        "Fisher's exact test, $p$ = " + fmt_sci(vs_b["p_one_sided_less"]),
        f"Events in {a['recorded_s']:.0f} s: {a['events']}, against {rate['expected_asio']:.2f}",
        "at that run's rate, $p$ = " + fmt_sci(rate["p"]) + " (Eq. 17)",
        f"First 100 s, against {w['slipped']} of {w['openings']} through WASAPI:",
        "Fisher's exact test, $p$ = " + (fmt_sci(vs_w["p_two_sided"]) if vs_w["p_two_sided"] < 0.1
                                         else f"{vs_w['p_two_sided']:.2f}")])
    notes.annotate(text, xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left",
                   va="top", linespacing=1.5)
    FIG.mkdir(exist_ok=True)
    for ext, kw in ((".png", {"dpi": 600}), (".pdf", {})):
        fig.savefig(FIG / f"framework_e2x2_slip_asio{ext}", **kw)
    plt.close(fig)
    print("wrote", FIG / "framework_e2x2_slip_asio.png")


if __name__ == "__main__":
    main()
