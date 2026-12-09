"""Figure of the hardware comparison with HP's dynamic signal analysers (framework_plan.md, Section 25).

  framework_dsa_comparison: (a) distortion and noise below full scale; (b) input noise density at the most sensitive
  setting, for the HP 3562A, the HP 35670A and a current USB audio interface, the Focusrite Scarlett 2i2 4th gen.

Every number is a specification or a measurement read from the documents cited in Section 25 and in
../research_records/hp_dsa_findings.md; the derived ones are computed here as Section 25's Eqs. (47) to (49) do, and
printed, so that the text and the figure can be compared.

Style of the plotting guide: Arial 8 pt, the restrained palette, legend and notes outside the axes, 600 dpi PNG and
PDF with editable text.
Run:  python fig_dsa.py
"""
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "grey_accent": "#6F6F6F", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}


def db(x):
    return 10 * math.log10(x)


# ---- the derived numbers (Section 25, Eqs. 47 to 49) ------------------------------------------------------------
# Eq. (47): noise in a 20 kHz band below full scale from the 35670A's typical per-bin floor (flat top, 64 averages,
# 400 lines; the flat top's noise bandwidth is 0.4775 % of the span at 800 lines, twice that at 400).
B_BIN = 2 * 0.004775 * 51200.0  # Hz
N20_HIGH = -83 - db(B_BIN) + db(20000.0)  # ranges above about -35 dBV
N20_LOW = -70 - db(B_BIN) + db(20000.0)  # the -51 dBV range
# Eq. (48): the Scarlett's line input at minimum gain, +22 dBu full scale, 110.4 dB unweighted dynamic range (20 kHz)
DBU_TO_DBV = 20 * math.log10(0.7745967)  # dBV = dBu - 2.218
FS_LINE_DBV = 22 + DBU_TO_DBV
N_LINE_DBV = FS_LINE_DBV - 110.4
D_LINE = 10 ** ((N_LINE_DBV - db(20000.0)) / 20)  # V/sqrt(Hz)
# Eq. (49): the microphone input's EIN, -127 dBu A-weighted, as a white density over the A-weighting's noise bandwidth
ENBW_A = 12467.0  # Hz (framework_plan.md, Section 21)
D_MIC = 10 ** ((-127 + DBU_TO_DBV - db(ENBW_A)) / 20)
D_3562 = 10 ** (-144 / 20)  # -51 dBV range, 1 to 100 kHz, maximum (brochure p. 17)
D_35670 = 10 ** (-140 / 20)  # -51 dBV range, above 1280 Hz, maximum (service guide p. 1-6)


def report():
    print(f"Eq. 47: flat-top bin bandwidth at 400 lines, 51.2 kHz span = {B_BIN:.1f} Hz "
          f"(10 log = {db(B_BIN):.2f} dB); 10 log 20 000 = {db(20000.0):.2f} dB")
    print(f"        noise in 20 kHz below full scale: {N20_HIGH:.1f} dB (ranges above -35 dBV), "
          f"{N20_LOW:.1f} dB (-51 dBV range)")
    print(f"Eq. 48: +22 dBu = {FS_LINE_DBV:.2f} dBV; noise {N_LINE_DBV:.2f} dBV in 20 kHz = "
          f"{10 ** (N_LINE_DBV / 20) * 1e6:.1f} uV; density {N_LINE_DBV - db(20000.0):.2f} dBV/rtHz = "
          f"{D_LINE * 1e9:.0f} nV/rtHz")
    print(f"Eq. 49: EIN -127 dBu = {-127 + DBU_TO_DBV:.2f} dBV over {ENBW_A:.0f} Hz -> "
          f"{-127 + DBU_TO_DBV - db(ENBW_A):.2f} dBV/rtHz = {D_MIC * 1e9:.2f} nV/rtHz")
    print(f"3562A -144 dBV/rtHz = {D_3562 * 1e9:.1f} nV/rtHz; 35670A -140 dBV/rtHz = {D_35670 * 1e9:.1f} nV/rtHz; "
          f"-51 dBV range noise in 20 kHz from -140 dBV/rtHz: {-140 + db(20000.0):.1f} dBV = "
          f"{10 ** ((-140 + db(20000.0)) / 20) * 1e6:.1f} uV")


def figure():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": False,
        "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
        "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})
    w, h, panel = 3.0, 2.7, 0.8
    fig = plt.figure(figsize=(2 * w, h + panel), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, height_ratios=[h, panel])
    a1, a2 = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[0, 1])
    notes = fig.add_subplot(gs[1, :])
    notes.axis("off")

    # (a) dB below full scale
    names = ["HP 3562A", "HP 35670A", "Scarlett 2i2\nline input"]
    dist = [80, 80, 100]  # spurious-free (HP, specification); THD+N (Scarlett, maker)
    noise = [None, -N20_HIGH, 110.4]  # 20 kHz band; 3562A not specified on its upper ranges
    x = range(len(names))
    bw = 0.36
    for i in x:
        a1.bar(i - bw / 2, dist[i], bw, color=COLORS["primary"], label="Distortion and spurs" if i == 0 else None)
        a1.text(i - bw / 2, dist[i] + 2, f"{dist[i]:.0f}", ha="center", va="bottom")
        if noise[i] is None:
            a1.text(i + bw / 2, 4, "not\nspecified", ha="center", va="bottom", rotation=90, color=COLORS["annotation"])
        else:
            a1.bar(i + bw / 2, noise[i], bw, color=COLORS["warm_accent"],
                   label="Noise in a 20 kHz band" if i == 1 else None)
            a1.text(i + bw / 2, noise[i] + 2, f"{noise[i]:.0f}", ha="center", va="bottom")
    a1.set_xticks(list(x))
    a1.set_xticklabels(names)
    a1.set_ylim(0, 130)
    a1.set_ylabel("Below full scale (dB)")
    a1.set_title("(a) distortion and noise", loc="left")

    # (b) input noise density at the most sensitive setting
    names_b = ["3562A\n$-51$ dBV", "35670A\n$-51$ dBV", "2i2 line\nmin. gain", "2i2 mic\nEIN"]
    dens = [D_3562 * 1e9, D_35670 * 1e9, D_LINE * 1e9, D_MIC * 1e9]
    cols = [COLORS["neutral"], COLORS["neutral"], COLORS["cool_accent"], COLORS["cool_accent"]]
    for i, (d, c) in enumerate(zip(dens, cols)):
        a2.bar(i, d, 0.55, color=c)
        a2.text(i, d * 1.25, f"{d:.0f}" if d >= 10 else f"{d:.1f}", ha="center", va="bottom")
    a2.set_yscale("log")
    a2.yaxis.set_major_formatter(LogFormatterMathtext())
    a2.set_ylim(1, 2000)
    a2.set_xticks(range(len(names_b)))
    a2.set_xticklabels(names_b)
    a2.set_ylabel(r"Input noise density (nV/$\sqrt{\mathrm{Hz}}$)")
    a2.set_title("(b) input noise", loc="left")

    leg = notes.legend(*a1.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0, ncol=1)
    notes.annotate("\n".join([
        "(a) HP: spurious-free range (specification); 35670A noise from its typical",
        "floor, Eq. (47). Scarlett: THD+N at $-1$ dBFS (maker); noise from the dynamic",
        "range measured in loopback, unweighted, 20 kHz.",
        "(b) HP: maximum specified density. Scarlett: line input, Eq. (48); microphone",
        "EIN of $-127$ dBu A-weighted taken as white noise, Eq. (49).",
    ]), xy=(1.0, 1.0), xycoords=leg, xytext=(14, 0), textcoords="offset points", ha="left", va="top", linespacing=1.5)
    fig.savefig(FIG / "framework_dsa_comparison.png", dpi=600)
    fig.savefig(FIG / "framework_dsa_comparison.pdf")
    plt.close(fig)


if __name__ == "__main__":
    report()
    figure()
    print("saved framework_dsa_comparison")
