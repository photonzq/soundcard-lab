"""A short disturbance of a lock-in record as recorded, without any bridging (gain_stability.md): the level of each input
relative to its median before the disturbance (ppm) and the phase of each input (urad), over a window around a chosen
time, on one time axis. The notes give the clock time (from the record's time_zero when it has one), each input's
largest level and phase excursion, and the area of each level excursion, the integral of the relative level over the
window. The lock-in's filter keeps that area (its DC gain is 1), so a full gap of the signal lasting d seconds would give
an area of -d; the notes give d = -area as that comparison. The plots follow the plotting note (Arial, the palette,
legend and notes outside the axes, 600 dpi PNG and PDF).

Run:  python lockin_event_zoom.py CSV CENTRE [HALF_WIDTH] [--labels "A|B"] [--fig-dir DIR] [--name NAME]
      CENTRE and HALF_WIDTH (default 6) in seconds of the record from its first frame; the median before the
      disturbance is taken from CENTRE - HALF_WIDTH to CENTRE - 2 s. Figure: framework_lockin_event_<name>."""
import datetime as dt
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import lockin_gain_stability as lgs  # noqa: E402  (the loader and the plotting style)


def main():
    args = sys.argv[1:]
    labels, fig_dir, name = ["Input 1", "Input 2"], lgs.FIG, "event"
    for flag in ("--labels", "--fig-dir", "--name"):
        if flag in args:
            k = args.index(flag)
            val = args[k + 1]
            del args[k:k + 2]
            if flag == "--labels":
                labels = val.split("|")
            elif flag == "--fig-dir":
                fig_dir = Path(val)
            else:
                name = val
    csv, centre = Path(args[0]), float(args[1])
    half = float(args[2]) if len(args) > 2 else 6.0
    info, a = lgs.load(csv)
    t, x1, y1, x2, y2 = a.T
    rec = t - t[0]
    w = (rec >= centre - half) & (rec <= centre + half)
    pre = (rec >= centre - half) & (rec <= centre - 2.0)
    R = {1: np.hypot(x1, y1), 2: np.hypot(x2, y2)}
    TH = {1: np.arctan2(y1, x1), 2: np.arctan2(y2, x2)}
    lev = {c: (R[c] / np.median(R[c][pre]) - 1.0) * 1e6 for c in (1, 2)}  # ppm
    ph = {c: (TH[c] - np.median(TH[c][pre])) * 1e6 for c in (1, 2)}  # urad from the median before
    when = ""
    if info.get("time_zero"):
        when = (dt.datetime.fromisoformat(info["time_zero"]) + dt.timedelta(seconds=float(t[0] + centre))).strftime(
            "%Y-%m-%d %H:%M:%S")
    lgs.configure_plot_style()
    C = lgs.COLORS
    col = {1: C["primary"], 2: C["warm_accent"]}
    sty = {1: "-", 2: (0, (5, 2))}
    w_ax, h_ax, panel = 4.2, 1.9, 2.3
    fig = plt.figure(figsize=(w_ax + panel, 2 * h_ax), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[w_ax, panel])
    a1, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0])
    nax = fig.add_subplot(gs[:, 1])
    nax.axis("off")
    tt = rec[w] - centre
    for c in (1, 2):
        a1.plot(tt, lev[c][w], color=col[c], lw=1.5, ls=sty[c], label=labels[c - 1])
        a2.plot(tt, ph[c][w], color=col[c], lw=1.5, ls=sty[c], label=labels[c - 1])
    a1.set_ylabel("Level (ppm)")
    a2.set_ylabel(r"Phase ($\mu$rad)")
    a2.set_xlabel(f"Time from {centre:g} s of the record (s)")
    a1.tick_params(labelbottom=False)
    a1.set_xlim(-half, half)
    a2.set_xlim(-half, half)
    lines = ["As recorded, no bridging;", f"{csv.name}"]
    if when:
        lines.append(f"{centre:g} s of the record = {when}")
    lines.append("Median before the event taken")
    lines.append(f"from {-half:g} to -2 s")
    for c in (1, 2):
        k = int(np.argmax(np.abs(lev[c][w])))
        kp = int(np.argmax(np.abs(ph[c][w])))
        area = float(np.sum(lev[c][w]) * lgs.TAU0) * 1e-6  # relative level times seconds
        lines.append(f"{labels[c - 1]}: level {lev[c][w][k]:+.0f} ppm,")
        lines.append(f"  phase {ph[c][w][kp]:+.0f} $\\mu$rad, area {area * 1e6:+.0f} ppm s")
        lines.append(f"  (a full gap of {-area * 1e3:.2f} ms)")
        print(f"{labels[c - 1]}: level peak {lev[c][w][k]:+.1f} ppm at {tt[k]:+.1f} s, phase peak {ph[c][w][kp]:+.1f} urad "
              f"at {tt[kp]:+.1f} s, area {area * 1e6:+.1f} ppm s = a full gap of {-area * 1e3:.3f} ms; level after "
              f"(+2 s to the end) {np.median(lev[c][w][tt > 2.0]):+.2f} ppm, phase after {np.median(ph[c][w][tt > 2.0]):+.2f} urad")
    leg = nax.legend(*a1.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                     borderpad=0.0)
    nax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                 ha="left", va="top", linespacing=1.5)
    fig_dir.mkdir(parents=True, exist_ok=True)
    stem = f"framework_lockin_event_{name}"
    fig.savefig(fig_dir / f"{stem}.png", dpi=600)
    fig.savefig(fig_dir / f"{stem}.pdf")
    plt.close(fig)
    print(f"  wrote {fig_dir / stem}.png and .pdf")
    return 0


if __name__ == "__main__":
    sys.exit(main())
