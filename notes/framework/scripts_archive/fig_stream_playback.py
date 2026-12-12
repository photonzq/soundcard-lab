"""Figures of the plan's file playback (framework_plan.md, Section 48.2).
  framework_stream_ring: the gateway's feeder thread reads the files, picks their channels and resamples them into a
      playback ring in shared memory, which the render thread plays one frame per output frame, each channel on its
      own outputs (chosen).
  framework_stream_table: the whole file decoded into a table in memory and played natively (limited: a few seconds
      at most, no pause, no seek, the length of a file bound by memory).
  framework_stream_engine: a reader thread in the engine decodes and resamples the file itself (rejected: file formats
      and resampling inside the real-time program, no uploads through the gateway, no stream from other clients).
  framework_stream_minimarathon: the 10-minute playback's record (stream_live_check.py --pure --report): the frames
      read ahead in the ring against time, and the engine's and gateway's processor use.
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The plot follows the plotting
note (Arial, the palette, 600 dpi PNG and PDF).
Run:  python fig_stream_playback.py [minimarathon.json [label]]   (without a record only the diagrams are drawn)
"""
import json
import sys
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "file": ("Files on disk", COLORS["neutral"], _tint(COLORS["neutral"], 0.90), "-"),
    "gw": ("Gateway", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "eng": ("Engine", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "new": ("New for file playback", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Frames",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def ring():
    d = Diagram(cols=5, rows=1, verdict="Chosen: the gateway reads ahead into a ring the render thread plays",
                verdict_kind="good", **GRID)
    d.block("files", 0, 0, "Files", ["WAV, RF64 or", "recordings,", "one or several"], role="file")
    d.block("feed", 1, 0, "Feeder thread", ["reads, picks", "channels,", "resamples"], role="gw")
    d.block("ring", 2, 0, "Playback ring", ["shared memory,", "written ahead,", "pause and seek"], role="new")
    d.block("render", 3, 0, "Render thread", ["a frame per", "output frame,", "ramps"], role="eng")
    d.block("out", 4, 0, "Outputs", ["each channel", "its outputs", "and gain"], role="eng")
    d.link("files", "feed")
    d.link("feed", "ring")
    d.link("ring", "render")
    d.link("render", "out")
    return d


def table():
    d = Diagram(cols=5, rows=1, verdict="Limited: the whole file in memory, a few seconds, no pause or seek",
                verdict_kind="limited", **GRID)
    d.block("files", 0, 0, "File", ["read whole"], role="file")
    d.block("dec", 1, 0, "Gateway", ["decodes and", "resamples", "all of it"], role="gw")
    d.block("tab", 2, 0, "Table", ["in memory,", "length bound", "by memory"], role="new")
    d.block("render", 3, 0, "Render thread", ["plays the", "table natively"], role="eng")
    d.block("out", 4, 0, "Output", ["one channel", "per source"], role="eng")
    d.link("files", "dec")
    d.link("dec", "tab")
    d.link("tab", "render")
    d.link("render", "out")
    return d


def engine():
    d = Diagram(cols=5, rows=1, verdict="Rejected: file formats and resampling in the real-time program",
                verdict_kind="bad", **GRID)
    d.block("files", 0, 0, "File", ["a path the", "engine opens"], role="file")
    d.block("read", 1, 0, "Engine reader", ["decodes and", "resamples in", "the engine"], role="new")
    d.block("ring", 2, 0, "Private ring", ["no uploads,", "no other", "clients"], role="eng")
    d.block("render", 3, 0, "Render thread", ["a frame per", "output frame"], role="eng")
    d.block("out", 4, 0, "Outputs", ["each channel", "its outputs"], role="eng")
    d.link("files", "read")
    d.link("read", "ring")
    d.link("ring", "render")
    d.link("render", "out")
    return d


DIAGRAMS = {"framework_stream_ring": ring, "framework_stream_table": table, "framework_stream_engine": engine}


def minimarathon_figure(report: Path, label: str):
    """The record of stream_live_check.py --pure: read-ahead and processor use against time (one panel each, sharing
    the time axis), the run's figures in a panel below."""
    import matplotlib.pyplot as plt

    c = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "neutral": "#4D4D4D",
         "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
    plt.rcParams.update({
        "figure.facecolor": c["background"], "axes.facecolor": c["background"], "axes.edgecolor": c["axes"],
        "axes.labelcolor": c["text"], "text.color": c["text"], "xtick.color": c["axes"], "ytick.color": c["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.labelsize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
        "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True, "xtick.direction": "in",
        "ytick.direction": "in", "legend.frameon": False, "axes.grid": False, "text.usetex": False,
        "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight"})
    r = json.loads(report.read_text(encoding="utf-8"))
    rows = [s for s in r["seconds"] if s.get("position_s") is not None]
    t = [s["position_s"] / 60.0 for s in rows]
    fill = [s.get("fill_s") or 0.0 for s in rows]
    dur = r["frames"] / r["fs"]  # the steady state, outside the prefill and the final drain
    steady = [s.get("fill_s") or 0.0 for s in rows if 3.0 <= s["position_s"] <= dur - 7.0]
    fig = plt.figure(figsize=(4.2, 3.24 + 1.1), constrained_layout=True)
    ax1, ax2, notes = fig.subplots(3, 1, height_ratios=[1.62, 1.62, 1.1], sharex=False)
    ax1.plot(t, fill, color=c["primary"], linewidth=1.5, label="Read ahead in the ring")
    ax1.set_ylabel(r"Read ahead (s)")
    ax1.set_ylim(0, max(fill) * 1.15 if fill else 1)
    ax1.set_xlim(0, r["minutes"])
    ax1.tick_params(labelbottom=False)
    for key, col, name in (("engine_cpu", c["primary"], "Engine"), ("gateway_cpu", c["warm_accent"], "Gateway")):
        vals = [s.get(key) for s in rows]
        if any(v is not None for v in vals):
            ax2.plot(t, [v if v is not None else float("nan") for v in vals], color=col, linewidth=1.5, label=name)
    ax2.set_xlim(0, r["minutes"])
    ax2.set_xlabel(r"Position in the file (min)")
    ax2.set_ylabel(r"Processor (% of a core)")
    ax2.set_ylim(bottom=0)
    notes.axis("off")
    under = max((s.get("underruns") or 0) for s in r["seconds"])
    starved = max((s.get("starved_frames") or 0) for s in r["seconds"])
    lines = [
        f"{label}: {r['minutes']:g} min, two tones at {r['level_dbfs']:g} dBFS peak, {r['fs']} Hz".replace("-", "\u2212"),
        f"Frames compared {r['compared']:,}; differing {r['mismatched']}; missed by the reader {r['missed']}",
        f"Underruns {under}; frames played as gaps {starved}; ended by itself: {'yes' if r['ended'] else 'no'}",
        f"Read ahead from 3 s to 7 s before the end: least {min(steady):.2f} s, mean {sum(steady) / len(steady):.2f} s"
        if steady else "",
    ]
    leg = notes.legend(*ax2.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=2,
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(x for x in lines if x), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -6),
                   textcoords="offset points", ha="left", va="top", linespacing=1.5)
    stem = FIG / "framework_stream_minimarathon"
    fig.savefig(stem.with_suffix(".png"), dpi=600)
    fig.savefig(stem.with_suffix(".pdf"))
    plt.close(fig)
    print("saved framework_stream_minimarathon")


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p_ in problems:
            print("  ", p_)
    if len(sys.argv) > 1:
        minimarathon_figure(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "Windows")
    raise SystemExit(1 if total else 0)
