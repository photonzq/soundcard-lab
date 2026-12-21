"""Figures 377 and 378 of plan Section 123.
  Figure 377, framework_multitone_presets_tones: each preset's tones against frequency, each at its level relative to
    the combined peak (Table 307), for a combined peak of 0 dBFS; the ten signals built, DIN at 70 Hz and CCIF at
    13 kHz added at the user's choice.
  Figure 378, framework_multitone_presets_flow: the design as built, a flow diagram with flow_style.py (the layout check must
    pass; no numbers in the diagram): the Signal list of the multitone dialog fills the tones and their levels, the
    gateway hands each tone its amplitude to the engine's periodic table, and the main page measures the result.
The PNGs to ../../figures/, the PDFs to ../../research_records/multitone_presets/local/ (git-ignored).
Run:  python fig_multitone_presets.py
"""
import math
import sys
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "multitone_presets" / "local"

PRESETS = [("SMPTE", [60, 7000], [4, 1]), ("DIN", [250, 8000], [4, 1]), ("DIN, 70 Hz", [70, 7000], [4, 1]),
           ("CCIF", [19000, 20000], [1, 1]), ("CCIF, 13 kHz", [13000, 14000], [1, 1]),
           ("AES17 MD", [41, 7993], [4, 1]), ("AES17 DFD", [18000, 20000], [1, 1]),
           ("Borberly", [9000, 19030, 20000], [1, 1, 1]), ("Cordell", [9000, 10050, 20000], [1, 1, 1]),
           ("Klingelnberg", [10504, 19027, 19997], [1, 1, 1])]


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "user": ("Set by the user", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "page": ("Page", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "eng": ("Gateway or engine step", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "meas": ("Measured", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Tones, levels or samples",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Setting or decision",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=5, rows=2, verdict="Built: a list of standard signals fills the multitone's tones and their "
                "levels", verdict_kind="good", legend_ncol=2, cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("sig", 0, 0, "Signal list", ["dual or triple", "tone, or Custom"], role="user")
    d.block("dlg", 1, 0, "Multitone dialog", ["tones and each", "tone's level", "filled in"], role="page")
    d.block("gw", 2, 0, "Gateway", ["each tone with", "its own level"], role="eng")
    d.block("eng", 3, 0, "Periodic table", ["tones on the", "period's bins"], role="eng")
    d.block("main", 4, 0, "Main page", ["intermodulation", "or TD+N"], role="meas")
    d.block("lvl", 1, 1, "Level", ["the peak of", "the tones' sum"], role="user")
    d.link("sig", "dlg", sa="r", sb="l")
    d.link("dlg", "gw", sa="r", sb="l")
    d.link("gw", "eng", sa="r", sb="l")
    d.link("eng", "main", sa="r", sb="l")
    d.link("lvl", "dlg", sa="t", sb="b", kind="control")
    return d


COL = {"primary": "#385C9E", "warm": "#9E403D", "cool": "#477A57", "text": "#272727", "axes": "#000000"}


def tones_plot():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.labelsize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
        "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True, "xtick.direction": "in",
        "ytick.direction": "in", "legend.frameon": False, "axes.grid": False, "text.usetex": False,
        "mathtext.fontset": "cm", "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.bbox": "tight",
        "axes.edgecolor": COL["axes"], "text.color": COL["text"], "axes.labelcolor": COL["text"],
    })
    fig, ax = plt.subplots(figsize=(6.4, 4.3), constrained_layout=True)
    for i, (name, f, r) in enumerate(PRESETS):
        y0 = len(PRESETS) - 1 - i
        a = [x / sum(r) for x in r]
        colour = COL["primary"] if len(f) == 2 and r[0] != r[1] else COL["warm"] if len(f) == 2 else COL["cool"]
        for fk, ak in zip(f, a):
            h = 0.8 * (1 + 20 * math.log10(ak) / 20)  # stem height: 0 dB re the peak -> 0.8, -20 dB -> 0
            ax.plot([fk, fk], [y0, y0 + max(h, 0.02)], color=colour, linewidth=1.5)
            ax.plot(fk, y0 + max(h, 0.02), "o", color=colour, markersize=3)
        levels = ", ".join(f"{20 * math.log10(x):.2f}" for x in a)
        ax.text(1.02, (y0 + 0.4 + 0.3) / (len(PRESETS) - 0.05 + 0.3), levels + " dB", transform=ax.transAxes,
                fontsize=8, va="center", color=COL["text"])
    ax.set_xscale("log")
    ax.set_xlim(25, 30000)
    ax.set_yticks(range(len(PRESETS)), [p[0] for p in reversed(PRESETS)])
    ax.set_ylim(-0.3, len(PRESETS) - 0.05)
    ax.set_xlabel("Frequency (Hz)")
    ax.text(1.02, 1.0, "Each tone (dB re\nthe combined peak)", transform=ax.transAxes, fontsize=8, va="bottom",
            color=COL["text"])
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_multitone_presets_tones.png", dpi=600)
    fig.savefig(LOCAL / "framework_multitone_presets_tones.pdf")
    plt.close(fig)
    print("wrote framework_multitone_presets_tones")


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_multitone_presets_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)
    tones_plot()


if __name__ == "__main__":
    main()
