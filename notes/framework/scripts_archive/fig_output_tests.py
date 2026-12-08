"""Figures of the output tests on the built-in loudspeakers and microphone, from ../research_records/output_tests/.

  framework_output_queue: the output queue requested (target, or the buffer in event-driven exclusive mode) and the
      queue measured to the frame playing (output index minus play position at each write, median), per configuration.
  framework_correlation_shapes: the correlation between output and input around its peak, for the first and the last
      noise burst of (a) a run without a stall and (b) a run with the render thread held for 400 ms in between.
  framework_stale_buffers: in the run with 26 stale whole-buffer packets, against the clock of the time stamps:
      the device position with the stale frames taken out, which stays on the clock, and the index the first form
      of the time rule wrote (a new session at each stale buffer), which falls behind by the frames lost.

Style from python_plotting_guide_to_AI.md (Arial, 8 pt, legend and notes outside the axes, 600 dpi PNG and PDF).
Run:  python fig_output_tests.py
"""
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "research_records" / "output_tests"
FIG = HERE.parent / "figures"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "neutral": "#4D4D4D",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
          "highlight": "#EED671"}
HIGHLIGHT_ALPHA = 0.24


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


def add_notes(ax, notes, lines, markerscale=1.0):
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0, markerscale=markerscale)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(FIG / f"{name}.pdf")
    plt.close(fig)


def output_queue():
    runs = {r["run"]: r for r in json.loads((DATA / "runs.json").read_text(encoding="utf-8"))}
    rows = [("excl_timer_q100", "Exclusive, timer-driven,\n100-ms queue", 100.0),
            ("excl_timer_q50", "Exclusive, timer-driven,\n50-ms queue", 50.0),
            ("excl_timer_q20", "Exclusive, timer-driven,\n20-ms queue", 20.0),
            ("excl_timer_2ms_q20", "Exclusive, timer-driven,\n2-ms period, 20-ms queue", 20.0),
            ("excl_event", "Exclusive, event-driven,\n10-ms buffer", 10.0),
            ("shared_timer", "Shared, timer-driven,\n100-ms queue", 100.0)]
    w, h, panel = 4.2, 3.24, 1.9
    fig = plt.figure(figsize=(w + panel, h), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[w, panel])
    notes.axis("off")
    y = np.arange(len(rows))[::-1]
    target = np.array([r[2] for r in rows])
    measured = np.array([runs[r[0]]["queue_median_ms"] for r in rows])
    ax.barh(y + 0.18, target, height=0.34, color=COLORS["primary"], label="Requested")
    ax.barh(y - 0.18, measured, height=0.34, color=COLORS["warm_accent"], label="Measured to the frame playing")
    ax.set_yticks(y)
    ax.set_yticklabels([r[1] for r in rows])
    ax.set_xlabel("Output queue (ms)")
    ax.set_xlim(0, 220)
    add_notes(ax, notes, [
        "Built-in loudspeakers, 48 kHz",
        "Measured: output index minus",
        "play position at each write,",
        "median over the run",
        "Exclusive mode: the driver holds",
        "about 40 to 100 ms of its own",
    ])
    save(fig, "framework_output_queue")


def correlation_shapes():
    w, h, panel = 3.0, 2.6, 1.9
    fig = plt.figure(figsize=(2 * w + panel, h), constrained_layout=True)
    a1, a2, notes = fig.subplots(1, 3, width_ratios=[w, w, panel])
    notes.axis("off")
    for ax, run, span, title in ((a1, "excl_timer_q20", (-40, 40), "(a) no stall"),
                                 (a2, "excl_timer_stall", (-40, 300), "(b) render thread held 400 ms")):
        c = np.loadtxt(DATA / run / "correlation.csv", delimiter=",", skiprows=1)
        off, first, last = c[:, 0], c[:, 1], c[:, 2]
        peak = off[np.argmax(np.abs(first))]
        x = off - peak
        sel = (x >= span[0]) & (x <= span[1])
        ax.plot(x[sel], first[sel], color=COLORS["primary"], linewidth=1.5, label="First noise burst")
        ax.plot(x[sel], last[sel], color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)),
                label="Last noise burst, 9.2 s later")
        ax.set_xlim(*span)
        ax.set_xlabel("Offset from the first burst's peak (frames)")
        ax.set_title(title, loc="left")
    a1.set_ylabel("Normalised correlation")
    s = json.loads((DATA / "excl_timer_stall" / "summary.json").read_text(encoding="utf-8"))
    add_notes(a1, notes, [
        "Loudspeakers to microphone",
        "through the room, 48 kHz",
        "(a) several near-equal peaks, at",
        "the same offsets in both curves",
        f"(b) the last curve moves by",
        f"{s['shape_change_frames']:.0f} frames after the stall",
    ])
    save(fig, "framework_correlation_shapes")


def against_clock(run):
    """Per packet written: the time from the first packet, and two quantities minus the frames the time stamps' clock
    allows since then: the index the ingest wrote (first_index), and the device position with the stale packets'
    frames taken out. A stale packet is a block record with flag 256 and frames 0; its frames are the position step to
    the next packet."""
    with open(DATA / run / "blocks_input.csv", newline="", encoding="utf-8") as f:
        rows = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(f)]
    fs = json.loads((DATA / run / "summary.json").read_text(encoding="utf-8"))["sample_rate"]
    t, index, position, stale, events = [], [], [], 0, 0
    first = None
    for i, r in enumerate(rows):
        if r["flags"] & 256:
            nxt = next(x for x in rows[i + 1:] if x["frames"] > 0 and x["qpc_100ns"] > 0)
            stale += nxt["device_position"] - r["device_position"]
            events += 1
            continue
        if r["frames"] == 0 or r["qpc_100ns"] == 0:
            continue
        if first is None:
            first = r
        elapsed = (r["qpc_100ns"] - first["qpc_100ns"]) * 1e-7
        t.append(elapsed)
        index.append(r["first_index"] - first["first_index"] - elapsed * fs)
        position.append(r["device_position"] - stale - first["device_position"] - elapsed * fs)
    return np.array(t), np.array(index), np.array(position), events


def stale_buffers():
    w, h, panel = 4.2, 3.24, 2.2
    fig = plt.figure(figsize=(w + panel, h), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[w, panel])
    notes.axis("off")
    run = "excl_timer_q20_rule1_a"
    t, index, position, n = against_clock(run)
    change = {r["run"]: r["offset_change_frames"] for r in json.loads((DATA / "runs.json").read_text(encoding="utf-8"))}
    ax.plot(t, position, "o", markersize=1.4, markeredgewidth=0, color=COLORS["primary"],
            label="Device position, stale\nframes taken out")
    ax.plot(t, index, "o", markersize=1.4, markeredgewidth=0, color=COLORS["warm_accent"],
            label="Index written with a new\nsession at each stale buffer")
    # The noise bursts of the programme as they reach the microphone (programme time plus about 0.2 s).
    for a, b in ((0.2, 2.2), (10.3, 12.3)):
        ax.axvspan(a, b, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, label="_nolegend_", zorder=0)
    ax.set_xlabel("Time from the first packet (s)")
    ax.set_ylabel("Minus the time stamps' clock (frames)")
    add_notes(ax, notes, [
        "Built-in microphone, exclusive,",
        f"timer-driven, 48 kHz; {n} stale",
        "buffers in this run",
        "One point per packet; the spread",
        "is the jitter of the time stamps",
        "Shaded: the noise bursts",
        f"Offset change between them:",
        f"{change[run]:.0f} frames",
    ], markerscale=4.0)
    save(fig, "framework_stale_buffers")

if __name__ == "__main__":
    configure()
    output_queue()
    correlation_shapes()
    stale_buffers()
    print("saved framework_output_queue, framework_correlation_shapes and framework_stale_buffers")
