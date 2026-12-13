"""Figures of the plan's section on the lock-in history kept on disk (framework_plan.md, Section 54).

Flow diagrams with flow_style.py (the layout check must pass; no numbers in the diagrams):
  framework_lkh_disk: the frames written in blocks to segment files in the data folder, Save CSV streamed from them in
    two passes, the memory ring kept for snapshots and as the fallback (chosen).
  framework_lkh_memory: the memory ring stretched to the whole length (rejected).
Plot (the plotting guide's style):
  framework_lkh_storage: the bytes a history of length T takes at 100 Sa/s: the memory ring (72 bytes a frame,
    Eq. 222), the files on disk with one and with eight demodulators (Eq. 223), and the CSV of one demodulator, its
    row length measured by formatting values as the gateway does (repr of the float32 value as a double, Eq. 224).

Run:  python fig_lockin_history.py
"""
import sys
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
flow_style.LINES["data"] = ("Frames",) + flow_style.LINES["data"][1:]
flow_style.LINES["optional"] = ("Only when the files cannot be written",) + flow_style.LINES["optional"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def disk():
    d = Diagram(cols=5, rows=2, verdict="Chosen: blocks written to segment files, Save CSV streamed from them",
                verdict_kind="good", **GRID)
    d.block("st", 0, 0, "Lock-in stream", ["outputs by", "capture index"], role="eng")
    d.block("rd", 1, 0, "Reader", ["every batch", "the engine", "published"], role="gw")
    d.block("blk", 2, 0, "Block", ["gathered,", "written when", "it spans enough"], role="gw")
    d.block("seg", 3, 0, "Segment files", ["the old ones", "deleted whole"], role="disk")
    d.block("csv", 4, 0, "Save CSV", ["header, then", "rows, streamed"], role="page")
    d.block("ring", 1, 1, "Memory ring", ["the last", "ten minutes"], role="gw")
    d.block("snap", 0, 1, "Snapshot", ["the ring's", "frames"], role="page")
    d.link("st", "rd")
    d.link("rd", "blk")
    d.link("blk", "seg")
    d.link("seg", "csv")
    d.link("rd", "ring", sa="b", sb="t")
    d.link("ring", "snap", sa="l", sb="r")
    d.link("ring", "csv", sa="r", sb="b", kind="optional")
    return d


def memory():
    d = Diagram(cols=4, rows=1, verdict="Rejected: the memory ring stretched to the whole length",
                verdict_kind="bad", **dict(GRID, legend_rows=2, legend_ncol=3))
    d.block("st", 0, 0, "Lock-in stream", ["outputs by", "capture index"], role="eng")
    d.block("rd", 1, 0, "Reader", ["every batch"], role="gw")
    d.block("ring", 2, 0, "Memory ring", ["every channel", "of the whole", "length"], role="gw")
    d.block("csv", 3, 0, "Save CSV", ["built whole", "in memory"], role="page")
    d.link("st", "rd")
    d.link("rd", "ring")
    d.link("ring", "csv")
    return d


DIAGRAMS = {"framework_lkh_disk": disk, "framework_lkh_memory": memory}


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


def csv_row_bytes(rate=100.0, hours=10.0, n=200000, seed=1, shortest=True):
    """The mean length of a CSV row of one demodulator, formatted as the gateway formats it: the time as repr of
    index / rate, X and Y in the shortest digits of their 32-bit value (repr_float32, as reference_lockin_float32.py
    lays them out), or with shortest=False as repr of the value widened to a double (as before plan Section 54.7),
    commas and a newline. The values are a lock-in output of about 1 mFS with noise; the times those of the last part
    of a history of `hours`."""
    from reference_lockin_float32 import repr32  # beside this script
    rng = np.random.default_rng(seed)
    x = (1e-3 + 1e-5 * rng.standard_normal(n)).astype(np.float32)
    y = (1e-5 * rng.standard_normal(n)).astype(np.float32)
    k0 = int(hours * 3600 * rate) - n
    fmt = repr32 if shortest else (lambda v: repr(float(v)))
    total = 0
    for i in range(n):
        total += len(repr((k0 + i) / rate)) + 1 + len(fmt(x[i])) + 1 + len(fmt(y[i])) + 1
    return total / n


def storage():
    rate = 100.0
    row = csv_row_bytes(rate)
    print(f"CSV row of one demodulator: {row:.1f} bytes on average "
          f"(full digits of the doubles, as before: {csv_row_bytes(rate, shortest=False):.1f})")
    hours = np.logspace(-2, 3, 200)
    frames = hours * 3600 * rate
    memory_b = frames * 72.0                      # Eq. (222): 16 float32 values and an int64 index
    blocks = np.maximum(1.0, hours * 3600 / 10)   # blocks of 10 s
    disk1 = frames * 8.0 + 48.0 * blocks          # Eq. (223), one demodulator
    disk8 = frames * 64.0 + 48.0 * blocks         # eight
    csv1 = frames * row                           # Eq. (224)
    for h in (10.0, 1000.0):
        f = h * 3600 * rate
        b = max(1.0, h * 3600 / 10)
        print(f"T = {h:g} h: memory {f * 72 / 1e9:.3f} GB, disk one demodulator {(f * 8 + 48 * b) / 1e9:.4f} GB, "
              f"eight {(f * 64 + 48 * b) / 1e9:.3f} GB, CSV one demodulator {f * row / 1e9:.3f} GB")
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")
    ax.loglog(hours, memory_b, color=COLORS["primary"], linewidth=LW, label="Memory ring, any demodulators")
    ax.loglog(hours, disk8, color=COLORS["warm_accent"], linewidth=LW, label="Files, eight demodulators")
    ax.loglog(hours, disk1, color=COLORS["cool_accent"], linewidth=LW, label="Files, one demodulator")
    ax.loglog(hours, csv1, color=COLORS["neutral"], linewidth=LW, linestyle=(0, (5, 2)), label="CSV, one demodulator")
    ax.set_xlim(1e-2, 1e3)
    ax.set_xlabel("Length kept, $T$ (h)")
    ax.set_ylabel("Size (bytes)")
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    lines = ["Output rate 100 Sa/s", "Memory: 72 bytes a frame", "Files: 8 bytes a frame for each",
             "demodulator, 48 bytes a block", f"CSV: {row:.0f} bytes a row", "At 1000 h: memory 26 GB,",
             "files 2.9 GB to 23 GB"]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    fig.savefig(FIG / "framework_lkh_storage.png", dpi=600)
    fig.savefig(FIG / "framework_lkh_storage.pdf")
    plt.close(fig)
    print("saved framework_lkh_storage")


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total layout problems:", total)
    configure_plot_style()
    storage()
