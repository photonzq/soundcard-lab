"""Figure 3 of performance_review.md: the frame-rate benchmark on the Linux computer over the wireless network, earlier
and with main e0b8d3f, from perf_linux_again_table.py's table: the engine's share of a core (left) and the page's main
thread (right) against the persistence pictures asked for a second (0: persistence off), 32 traces and off, one marker
per pass rate. The plotting note's style (Arial, the palette, 600 dpi PNG and PDF).
Run:  python fig_perf_linux_again.py <table.md>
"""
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt

FIG = Path(__file__).resolve().parent.parent / "figures"
C = {"primary": "#385C9E", "neutral": "#4D4D4D", "grey": "#6F6F6F", "text": "#272727", "axes": "#000000",
     "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": C["background"], "axes.facecolor": C["background"], "axes.edgecolor": C["axes"],
    "axes.labelcolor": C["text"], "text.color": C["text"], "xtick.color": C["axes"], "ytick.color": C["axes"],
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
    "axes.labelsize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
    "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
    "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
    "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
    "savefig.bbox": "tight"})

rows = []
for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    c = [x.strip() for x in line.strip().strip("|").split("|")]
    if len(c) != 12 or not re.fullmatch(r"\d+", c[0]) or c[1] == "infinite":
        continue
    pair = lambda s: [float(v) for v in s.replace("→", " ").split()]
    rows.append({"fps": int(c[0]), "asked": 0.0 if c[1] == "off" else float(c[2]),
                 "main": pair(c[8]), "engine": pair(c[10])})
fig = plt.figure(figsize=(4.2 * 2, 3.24 + 0.6), constrained_layout=True)
ax1, ax2 = fig.subplots(1, 2)
marks = {30: "o", 60: "s", 120: "^"}
for ax, key, label in ((ax1, "engine", "Engine (% of a core)"), (ax2, "main", "Page's main thread busy (%)")):
    for fps, m in marks.items():
        pts = sorted((r["asked"], r[key]) for r in rows if r["fps"] == fps)
        x = [p[0] for p in pts]
        ax.plot(x, [p[1][0] for p in pts], linestyle=(0, (5, 2)), marker=m, markersize=4, color=C["grey"],
                linewidth=1.5, markerfacecolor="white", label=f"earlier, {fps} passes/s")
        ax.plot(x, [p[1][1] for p in pts], linestyle="-", marker=m, markersize=4, color=C["primary"], linewidth=1.5,
                label=f"main e0b8d3f, {fps} passes/s")
    ax.set_xlabel("Persistence pictures asked (1/s; 0: off)")
    ax.set_ylabel(label)
    ax.set_ylim(bottom=0)
handles, labels = ax1.get_legend_handles_labels()
fig.legend(handles, labels, loc="outside lower center", ncol=3)
stem = FIG / "performance_linux_again"
fig.savefig(stem.with_suffix(".png"), dpi=600)
fig.savefig(stem.with_suffix(".pdf"))
print("saved", stem.name)
