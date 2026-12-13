"""Figure 5 of the performance review's section on slow links: how late the spectrogram's rows reached a page that read
at 2 and at 0.5 Mbit/s (slow_link_lag.py's printed lines: for each window of about 5 s, the smallest and the largest
lag), against the time since the slow reading began: without a limit (the gateway as it was, dashed) and with the
time series' age limit of 2 s and a page's socket holding at most 131072 bytes unsent (solid). In the style of the
plotting guide.

    python fig_slow_link_lag.py <none, 2 Mbit/s> <none, 0.5 Mbit/s> <limits, 2 Mbit/s> <limits, 0.5 Mbit/s> <figures>"""
import pathlib
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000"}
plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": FONT_SIZE,
    "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
    "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.direction": "in", "ytick.direction": "in",
    "xtick.top": True, "ytick.right": True, "legend.frameon": False, "pdf.fonttype": 42, "ps.fonttype": 42,
    "axes.edgecolor": COLORS["axes"], "text.color": COLORS["text"], "axes.labelcolor": COLORS["text"],
    "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "savefig.bbox": "tight",
})
LINE = re.compile(r"t =\s*([\d.]+) s: rows' lag\s*([-\d.]+) to\s*([-\d.]+) s")


def windows(path):
    t, lo, hi = [], [], []
    for m in LINE.finditer(pathlib.Path(path).read_text(encoding="utf-8")):
        t.append(float(m.group(1)))
        lo.append(float(m.group(2)))
        hi.append(float(m.group(3)))
    return t, lo, hi


cases = [("2 Mbit/s, no limit", COLORS["primary"], (0, (5, 2)), windows(sys.argv[1])),
         ("0.5 Mbit/s, no limit", COLORS["warm_accent"], (0, (5, 2)), windows(sys.argv[2])),
         ("2 Mbit/s, age limit and cap", COLORS["primary"], "-", windows(sys.argv[3])),
         ("0.5 Mbit/s, age limit and cap", COLORS["warm_accent"], "-", windows(sys.argv[4]))]
out = pathlib.Path(sys.argv[5])
fig = plt.figure(figsize=(4.2 + 1.9, 3.24), constrained_layout=True)
ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 1.9])
notes.axis("off")
for label, colour, style, (t, lo, hi) in cases:
    ax.fill_between(t, lo, hi, color=colour, alpha=0.24, linewidth=0, label="_nolegend_")
    ax.plot(t, hi, color=colour, linestyle=style, linewidth=1.5, marker="o", markersize=3, label=label)
ax.set_xlabel("Time reading slowly, $t$ (s)")
ax.set_ylabel("Lag of the spectrogram's rows (s)")
ax.set_xlim(0, 60)
ax.set_ylim(0, 50)
leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                   borderpad=0.0)
notes.annotate("Main page's views (scope, spectrum,\nspectrogram), 64 kB receive buffer;\n"
               "line: largest lag in each window of\nabout 5 s, band: from the smallest;\n"
               "limits: --series-age 2,\n--tcp-unsent 131072",
               xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
               linespacing=1.5)
for ext in ("png", "pdf"):
    fig.savefig(out / f"performance_slow_link_lag.{ext}", dpi=600 if ext == "png" else None)
print("written", out / "performance_slow_link_lag.png")
