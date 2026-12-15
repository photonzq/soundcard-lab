"""Figures of the plan's section on the Meters trend's log kept by the gateway (framework_plan.md, Section 55).

Flow diagrams with flow_style.py (the layout check must pass; no numbers in the diagrams):
  framework_mlog_disk: the pages name their trend traces, the gateway takes each trace's value from the meters and
    readout messages it sends, gathers the records and writes them to segment files; Save CSV streams them (chosen).
  framework_mlog_page: the trend's values held in the browser tab and written there as one file (rejected, as before).
Plot (the plotting guide's style):
  framework_mlog_storage: the bytes a log of length T takes for two traces at the default interval of 100 ms: the
    files (24 bytes a record, Eq. 237) and the CSV (Eq. 238), its row length measured by formatting rows as the
    gateway does (the time in UTC, the seconds, the trace's title, the value as JavaScript writes it, the unit).

Run:  python fig_meters_log.py
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0
LW = 1.5

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "eng": ("Engine", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "gw": ("Gateway memory", COLORS["neutral"], "#FFFFFF", "-"),
    "disk": ("Data folder", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "page": ("Page or download", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Values",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("The traces chosen",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def disk():
    d = Diagram(cols=5, rows=2, verdict="Chosen: the gateway logs the pages' trend traces to files",
                verdict_kind="good", **GRID)
    d.block("mt", 0, 0, "Messages", ["meters and", "readout, as", "the pages get"], role="eng")
    d.block("val", 1, 0, "Trace values", ["by the page's", "rules"], role="gw")
    d.block("rec", 2, 0, "Records", ["gathered,", "written every", "few seconds"], role="gw")
    d.block("seg", 3, 0, "Segment files", ["the old ones", "deleted whole"], role="disk")
    d.block("csv", 4, 0, "Save CSV", ["converted as", "the page shows,", "streamed"], role="page")
    d.block("pg", 1, 1, "Meters pages", ["their trend", "traces"], role="page")
    d.block("plot", 0, 1, "Trend plot", ["its own hour", "in the tab"], role="page")
    d.link("mt", "val")
    d.link("val", "rec")
    d.link("rec", "seg")
    d.link("seg", "csv")
    d.link("pg", "val", sa="t", sb="b", kind="control")
    d.link("mt", "plot", sa="b", sb="t")
    return d


def page():
    d = Diagram(cols=4, rows=1, verdict="Rejected: the trend's values kept in the browser tab",
                verdict_kind="bad", **dict(GRID, legend_rows=2, legend_ncol=3))
    d.block("mt", 0, 0, "Messages", ["meters and", "readout, as", "the pages get"], role="eng")
    d.block("tab", 1, 0, "Browser tab", ["lost on reload", "or close"], role="page")
    d.block("mem", 2, 0, "Arrays", ["every value", "of the length"], role="page")
    d.block("csv", 3, 0, "Save CSV", ["built whole", "in the tab"], role="page")
    d.link("mt", "tab")
    d.link("tab", "mem")
    d.link("mem", "csv")
    return d


DIAGRAMS = {"framework_mlog_disk": disk, "framework_mlog_page": page}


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


def csv_row_bytes(n=100000, seed=2):
    """The mean length of a row of the log's CSV in full-scale units: the time (ISO 8601 with milliseconds), the
    seconds from the first value with three decimals, the trace's title quoted, the value (an RMS level in dBFS near
    -20 dB with noise, as JavaScript writes a double: repr gives the same digits for these magnitudes), the unit and
    CR LF; two traces alternate (the RMS level and the A-weighted Fast level of channel 1), over the last part of 10 h."""
    rng = np.random.default_rng(seed)
    t0 = datetime(2026, 12, 13, tzinfo=timezone.utc).timestamp()
    titles = ['"Channel 1: RMS"', '"Channel 1: sound level, A weighting, Fast time weighting"']
    total = 0
    for i in range(n):
        t = t0 + 36000 - n * 0.05 + 0.05 * i
        iso = datetime.fromtimestamp(np.floor(t * 1000) / 1000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
        v = -20.0 + 0.01 * rng.standard_normal()
        row = f"{iso},{36000 - n * 0.05 + 0.05 * i:.3f},{titles[i % 2]},{repr(v)},dBFS\r\n"
        total += len(row)
    return total / n


def storage():
    row = csv_row_bytes()
    print(f"CSV row: {row:.1f} bytes on average")
    hours = np.logspace(-2, 3, 200)
    values = hours * 3600 / 0.1 * 2       # two traces, a value each per 100 ms interval
    disk_b = values * 24.0                 # Eq. (237)
    csv_b = values * row                   # Eq. (238)
    for h in (1.0, 10.0, 1000.0):
        v = h * 3600 / 0.1 * 2
        print(f"T = {h:g} h: {v:.3g} values, files {v * 24 / 1e9:.4f} GB, CSV {v * row / 1e9:.3f} GB")
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")
    ax.loglog(hours, disk_b, color=COLORS["cool_accent"], linewidth=LW, label="Files")
    ax.loglog(hours, csv_b, color=COLORS["neutral"], linewidth=LW, linestyle=(0, (5, 2)), label="CSV")
    ax.axvspan(1e-2, 1.0, color=COLORS["highlight"], alpha=0.24, linewidth=0, label="_nolegend_", zorder=0)
    ax.set_xlim(1e-2, 1e3)
    ax.set_xlabel("Length kept, $T$ (h)")
    ax.set_ylabel("Size (bytes)")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    lines = ["Two traces, a value each", "every 100 ms", "Files: 24 bytes a value",
             f"CSV: {row:.0f} bytes a row", "Shaded: the hour the page", "kept before", "At 1000 h: files 1.7 GB,",
             f"CSV {7.2e7 * row / 1e9:.1f} GB"]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    fig.savefig(FIG / "framework_mlog_storage.png", dpi=600)
    fig.savefig(FIG / "framework_mlog_storage.pdf")
    plt.close(fig)
    print("saved framework_mlog_storage")


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total layout problems:", total)
    configure_plot_style()
    storage()
