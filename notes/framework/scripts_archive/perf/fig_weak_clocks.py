"""Figure of the performance review's section on weak computers: the main page on the Linux mini PC with every processor's
clock capped at 4000, 2000, 1200 and 800 MHz (perf_matrix.py --clocks, 30 passes, persistence off, the browser drawing
its canvases on the processor): the renderer's main thread and the whole browser in percent of one core, before the
changes, after them, and after them with the plots' redraws capped at 15 a second. From the three summary.json files
perf_matrix.py wrote. In the style of the plotting guide.

    python fig_weak_clocks.py <before summary.json> <after summary.json> <after, cap 15, summary.json> <figures folder>"""
import json
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "highlight": "#EED671"}
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": FONT_SIZE,
    "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
    "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.direction": "in", "ytick.direction": "in",
    "xtick.top": True, "ytick.right": True, "legend.frameon": False, "pdf.fonttype": 42, "ps.fonttype": 42,
    "axes.edgecolor": COLORS["axes"], "text.color": COLORS["text"], "axes.labelcolor": COLORS["text"],
    "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "savefig.bbox": "tight",
})


def series(path):
    rows = [r for r in json.loads(pathlib.Path(path).read_text(encoding="utf-8")) if "error" not in r]
    rows.sort(key=lambda r: -float(r["clock"]))
    return ([float(r["clock"]) for r in rows], [r["main_busy_pct"] for r in rows],
            [r["browser_cpu_pct"] for r in rows])


cases = [("Before the changes", COLORS["warm_accent"], "-", series(sys.argv[1])),
         ("After, plots as the data come", COLORS["primary"], "-", series(sys.argv[2])),
         ("After, at most 15 redraws a second", COLORS["cool_accent"], "--", series(sys.argv[3]))]
out = pathlib.Path(sys.argv[4])

fig = plt.figure(figsize=(7.4, 2.9), constrained_layout=True)
ax1, ax2, notes = fig.subplots(1, 3, width_ratios=[3.0, 3.0, 2.0])
for name, colour, style, (mhz, main, browser) in cases:
    ax1.plot(mhz, main, style, color=colour, linewidth=1.5, marker="o", markersize=3, label=name)
    ax2.plot(mhz, browser, style, color=colour, linewidth=1.5, marker="o", markersize=3, label="_nolegend_")
for ax, label in ((ax1, "Renderer main thread busy (%)"), (ax2, "Browser, all processes (% of one core)")):
    ax.set_xlabel("Processor clock (MHz)")
    ax.set_ylabel(label)
    ax.set_xlim(4200, 600)  # slower to the right
    ax.set_ylim(bottom=0)
    ax.set_xticks([4000, 2000, 1200, 800])
ax1.axhline(100, color=COLORS["annotation"], linewidth=0.8)
ax1.set_ylim(0, 105)  # one core's time in view
notes.axis("off")
handles, labels = ax1.get_legend_handles_labels()
notes.legend(handles, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0)
notes.text(0.0, 0.52, "Main page, 30 passes a second,\npersistence off; headless Chrome\ndrawing on the processor.\n"
           "Grey line: one core's time,\nwhere the main thread is full.", transform=notes.transAxes, ha="left", va="top", linespacing=1.5)
for ext in ("png", "pdf"):
    fig.savefig(out / f"performance_weak_clocks.{ext}", dpi=600)
print("written", out / "performance_weak_clocks.png")
