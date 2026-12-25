"""Figure 11 of performance_review.md ("The program's memory over a 2.6-hour run, under heaptrack"): over the run's wall
clock, the gateway's heap from heaptrack's trace (in each 10-second window the range from its smallest to its largest
value, and its last value), and the heap that each program holds resident (RssAnon, sampled once a minute by
linux_mem_sampler.sh), with the minutes in which pages were connected to the gateway shaded.

Inputs, kept in ../research_records/memory_check/local/ (git-ignored): the sampler's record and the heap series
written from heaptrack's massif export (heap_over_time.py names the steps). The PNG (600 dpi) goes to ../figures/, the PDF
with editable text to the local folder.

  python fig_memory_run.py <samples.txt> <heap_over_time.txt> --start 16:00:22
"""
import argparse
import re
from datetime import datetime, timedelta
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
FIG = HERE.parents[1] / "figures"
LOCAL = HERE.parents[1] / "research_records" / "memory_check" / "local"

# the palette and style the notes' other figures use
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "highlight": "#EED671",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF", "neutral": "#4D4D4D"}
HIGHLIGHT_ALPHA = 0.24
FONT_SIZE = 8.0


def style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})


def samples(path):
    out = []
    for line in open(path, encoding="utf-8"):
        if "stopped" in line or not line.strip():
            continue
        t = datetime.fromisoformat(line.split()[0])
        eng = re.search(r" engine anon_kB=(\d+)", line)
        gw = re.search(r" gateway anon_kB=(\d+)", line)
        tcp = re.search(r"tcp_established=(\d+)", line)
        out.append((t, int(eng.group(1)) / 1024, int(gw.group(1)) / 1024, int(tcp.group(1))))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("samples")
    ap.add_argument("heap")
    ap.add_argument("--start", required=True, help="the gateway's start, HH:MM:SS on the run's day")
    a = ap.parse_args()
    style()
    rows = samples(a.samples)
    day = rows[0][0].date()
    t0 = datetime.combine(day, datetime.strptime(a.start, "%H:%M:%S").time())
    d = np.loadtxt(a.heap)
    ts, heap = d[:, 0], d[:, 1] / 2**20
    win = 10.0
    k = np.floor(ts / win).astype(int)
    starts = np.unique(k)
    hmin = np.array([heap[k == i].min() for i in starts])
    hmax = np.array([heap[k == i].max() for i in starts])
    hlast = np.array([heap[k == i][-1] for i in starts])
    tw = [t0 + timedelta(seconds=float(i * win)) for i in starts]

    fig = plt.figure(figsize=(6.5, 3.3), constrained_layout=True)
    ax, nax = fig.subplots(2, 1, height_ratios=[2.6, 0.7])
    nax.axis("off")
    # minutes with pages connected: from each sample with connections to the next sample
    for (t, _, _, n), nxt in zip(rows, rows[1:] + [rows[-1]]):
        if n > 0:
            ax.axvspan(t, nxt[0], color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, zorder=0)
    ax.fill_between(tw, hmin, hmax, color=COLORS["primary"], alpha=0.25, linewidth=0, zorder=1)
    ax.plot(tw, hlast, color=COLORS["primary"], linewidth=1.5, zorder=3)
    ts_s = [r[0] for r in rows]
    ax.plot(ts_s, [r[2] for r in rows], color=COLORS["warm_accent"], linewidth=1.5, drawstyle="steps-post", zorder=2)
    ax.plot(ts_s, [r[1] for r in rows], color=COLORS["cool_accent"], linewidth=1.5, drawstyle="steps-post", zorder=2)
    ax.set_xlabel("Time of day, 25 December 2026 (EST)")
    ax.set_ylabel("Memory (MiB)")
    ax.set_ylim(0, 70)
    ax.set_xlim(t0, ts_s[-1] + timedelta(minutes=1))
    ax.xaxis.set_major_locator(mdates.MinuteLocator(byminute=[0, 30]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    handles = [
        Line2D([0], [0], color=COLORS["primary"], linewidth=1.5, label="Gateway's heap (heaptrack), last of each 10 s"),
        Patch(facecolor=COLORS["primary"], alpha=0.25, linewidth=0, label="Its range within each 10 s"),
        Line2D([0], [0], color=COLORS["warm_accent"], linewidth=1.5,
               label="Gateway's resident heap (RssAnon), each minute"),
        Line2D([0], [0], color=COLORS["cool_accent"], linewidth=1.5,
               label="Engine's resident heap (RssAnon), each minute"),
        Patch(facecolor=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, label="Pages connected"),
    ]
    nax.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=2, borderaxespad=0.0)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "performance_memory_run.png", dpi=600)
    fig.savefig(LOCAL / "performance_memory_run.pdf")
    plt.close(fig)
    print("saved performance_memory_run")


if __name__ == "__main__":
    main()
