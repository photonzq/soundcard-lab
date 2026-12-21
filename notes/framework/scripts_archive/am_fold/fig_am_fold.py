"""Figures 387 and 388 of plan Section 129.
  Figure 387, framework_am_fold_lines: the lines of am_fold_probe.cpp's output for a 997 Hz square at 48 kHz modulated
    100 % by a sine of 5003 Hz, re the fundamental: the product's own lines (k 997, |k 997 +- f_m| below fs/2) and the
    lines folded back.
  Figure 388, framework_am_fold_flow: the proposed design as a flow diagram (flow_style.py; the layout check must pass;
    no numbers in the diagram): the modulator's top line set by the gateway, the wave played from its harmonics below
    the band less that line, then the product.
The PNGs to ../../figures/, the PDFs to ../../research_records/am_fold/local/ (git-ignored).
Usage: python fig_am_fold.py <folder of the probe's .f32 files>
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402
import am_fold_lines as al  # noqa: E402  (own_lines, F0)

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "am_fold" / "local"
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "annotation": "#767676", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}


def lines_plot(folder):
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
        "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})
    fm = 5003
    x = np.fromfile(Path(folder) / f"am_{fm}.f32", dtype=np.float32).astype(np.float64)
    amp = 2 * np.abs(np.fft.rfft(x)) / len(x)
    db = 20 * np.log10(np.maximum(amp / amp[al.F0], 1e-30))
    own = sorted(al.own_lines(fm))
    folded = [f for f in range(1, len(amp)) if f not in set(own) and db[f] > -160]
    fig = plt.figure(figsize=(4.2 + 1.8, 3.24), constrained_layout=True)
    ax, nax = fig.subplots(1, 2, width_ratios=[4.2, 1.8])
    nax.axis("off")
    own_f = [f for f in own if db[f] > -200]
    ax.vlines(np.array(own_f) / 1000, -200, db[own_f], color=COLORS["primary"], linewidth=1.0,
              label="The product's own lines")
    ax.vlines(np.array(folded) / 1000, -200, db[folded], color=COLORS["warm_accent"], linewidth=1.5,
              label="Lines folded back")
    ax.axvline(20, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)), label="20 kHz")
    ax.set_xlim(0, 24)
    ax.set_ylim(-200, 10)
    ax.set_xlabel("Frequency (kHz)")
    ax.set_ylabel("Level re the fundamental (dB)")
    leg = nax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                     borderaxespad=0.0, borderpad=0.0)
    nax.annotate("997 Hz square, 48 kHz,\nAM 100 % by a sine\nof 5003 Hz, as the\nengine plays it", xy=(0.0, 0.0),
                 xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top", linespacing=1.5)
    fig.savefig(FIG / "framework_am_fold_lines.png", dpi=600)
    fig.savefig(LOCAL / "framework_am_fold_lines.pdf")
    plt.close(fig)
    print("wrote framework_am_fold_lines")


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "user": ("Set by the user", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "gw": ("Gateway", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "eng": ("Engine step", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "out": ("Output", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Samples or lines",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Setting",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=5, rows=2, verdict="Proposed: an amplitude-modulated wave plays from its harmonics, leaving room "
                "for the sidebands", verdict_kind="open", legend_ncol=2, cell_w=1.08, cell_h=0.86, gap_x=0.34,
                gap_y=0.46, legend_rows=3, top_extra=0.06)
    d.block("set", 0, 0, "AM setting", ["modulator's shape,", "frequency, depth"], role="user")
    d.block("gw", 1, 0, "Gateway", ["the modulator's", "top line"], role="gw")
    d.block("harm", 2, 0, "Wave", ["its harmonics", "below the band", "less that line"], role="eng")
    d.block("prod", 3, 0, "Product", ["times the", "modulating factor"], role="eng")
    d.block("out", 4, 0, "Output", ["no line", "folds back"], role="out")
    d.block("warn", 1, 1, "Warning", ["a modulator whose", "band is unknown"], role="gw")
    d.link("set", "gw", sa="r", sb="l", kind="control")
    d.link("gw", "harm", sa="r", sb="l", kind="control")
    d.link("harm", "prod", sa="r", sb="l")
    d.link("prod", "out", sa="r", sb="l")
    d.link("gw", "warn", sa="b", sb="t", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    lines_plot(sys.argv[1])
    name = "framework_am_fold_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
