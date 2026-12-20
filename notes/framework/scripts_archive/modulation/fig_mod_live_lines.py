"""Figure 307 of framework_plan.md, Section 105: the lines of a frequency modulation played through the Topping E2x2 by
frontend/checks/genmod_live_check.py, against |J_k(2)|: through the digital loop (USB output 3 returned to input 3) by
the row's own sine (case 5) and by another row (case 8), and through the analog loop (output 1 cabled to input 1) by the
own sine, each with a deviation of 200 Hz at 100 Hz on a carrier of 1 kHz at -20 dBFS. The digital lines are taken
over the carrier's level A, the analog ones over the carrier's level after the loop (the gain the check measured in
its first case). Data: research_records/modulation/live_e2x2/local/genmod_live_48k.json (the check's --save, copied by
live_records.py). The PNG goes to figures/, the PDF to the same local folder.

Run:  python fig_mod_live_lines.py"""
import json
import math
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy import special

HERE = Path(__file__).resolve().parent
LOCAL = HERE.parent.parent / "research_records" / "modulation" / "live_e2x2" / "local"
FIG = HERE.parent.parent / "figures" / "framework_mod_live_lines.png"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "grey_accent": "#6F6F6F", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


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
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def fmt_scientific(val, precision=1):
    exponent = int(np.floor(np.log10(abs(val)))) if val != 0 else 0
    return rf"${val / 10 ** exponent:.{precision}f} \times 10^{{{exponent}}}$"


def record(data, name, kind, inp):
    for rec in data["cases"]:
        if rec["case"] == name and rec["kind"] == kind and rec["input"] == inp:
            return rec
    raise KeyError((name, kind, inp))


def main():
    configure_plot_style()
    data = json.loads((LOCAL / "genmod_live_48k.json").read_text(encoding="utf-8"))
    A = 10.0 ** (data["carrier_dbfs"] / 20.0)
    own = record(data, "FM", "digital", 3)["lines"]
    row = record(data, "FM by a row", "digital", 3)["lines"]
    analog = record(data, "FM", "analog", 1)
    f = np.array([p["hz"] for p in own])
    k = np.rint((f - 10 * data["u_hz"]) / data["u_hz"]).astype(int)
    theory = np.abs(special.jv(k, 2.0))
    err_own = max(abs(p["measured_fs"] - p["expected_fs"]) for p in own)
    err_row = max(abs(p["measured_fs"] - p["expected_fs"]) for p in row)
    err_an = max(abs(p["measured_rel"] - p["expected_rel"]) for p in analog["lines"])
    gain_db = 20 * math.log10(analog["gain"])

    width, height, panel = 4.2, 3.24, 2.2
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    floor = -90.0
    ax.vlines(f, floor, 20 * np.log10(theory), color=COLORS["grey_accent"], linewidth=0.8, zorder=1,
              label="_nolegend_")
    ax.plot(f, 20 * np.log10(theory), "o", markersize=9, markerfacecolor="none", markeredgecolor=COLORS["neutral"],
            markeredgewidth=1.0, label=r"Theory, $|J_k(2)|$", zorder=2)
    ax.plot(f, 20 * np.log10(np.array([p["measured_fs"] for p in own]) / A), "o", markersize=3.2,
            color=COLORS["primary"], label="Own sine, digital loop", zorder=4)
    ax.plot(f, 20 * np.log10(np.array([p["measured_fs"] for p in row]) / A), "x", markersize=6,
            markeredgewidth=1.2, color=COLORS["warm_accent"], label="Another row, digital loop", zorder=5)
    ax.plot([p["hz"] for p in analog["lines"]], [20 * math.log10(p["measured_rel"]) for p in analog["lines"]], "s",
            markersize=6.5, markerfacecolor="none", markeredgecolor=COLORS["cool_accent"], markeredgewidth=1.1,
            label="Own sine, analog loop", zorder=3)
    ax.set_xlim(200, 1800)
    ax.set_ylim(floor, 5)
    ax.set_xlabel(r"Frequency, $f_c + k\,f_m$ (Hz)")
    ax.set_ylabel("Line over the carrier's level (dBc)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes = ["Topping E2x2, 48 kHz, exclusive mode",
             "Digital loop: USB output 3 to input 3",
             f"Analog loop: output 1 to input 1, {gain_db:.2f} dB".replace("-", "\u2212"),
             r"Carrier $f_c$ = 1 kHz at $-20$ dBFS",
             r"$\Delta f$ = 200 Hz at $f_m$ = 100 Hz, $\beta = 2$",
             "Largest difference from the theory:",
             f"{fmt_scientific(err_own)} FS, own sine, digital",
             f"{fmt_scientific(err_row)} FS, another row, digital",
             f"{fmt_scientific(err_an)} of the carrier, analog"]
    notes_ax.annotate("\n".join(notes), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)
    FIG.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG, dpi=600)
    fig.savefig(LOCAL / FIG.with_suffix(".pdf").name)
    plt.close(fig)
    print(f"{FIG}; largest differences {err_own:.3e} FS (own sine), {err_row:.3e} FS (another row), "
          f"{err_an:.3e} of the carrier (analog, gain {gain_db:.2f} dB); smallest line "
          f"{20 * math.log10(theory.min()):.1f} dBc")


if __name__ == "__main__":
    main()
