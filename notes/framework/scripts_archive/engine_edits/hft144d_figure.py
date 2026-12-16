"""Figure 214 of framework_plan.md, Section 84: HFT144D's amplitude response from its coefficients (the engine's,
equal to G. Heinzel et al. 2002, Eq. 178), at N = 8192, with the points the engine's own spectrum gave in
dsp_checks' check_hft144d_response and Heinzel's printed values: (a) the response to 40 bins, with the highest sidelobe
printed in [H] (-144.1 dB, p. 47) and the first zero at 7 bins; (b) the amplitude error within half a bin, with [H]'s
e_max (+0.0021 dB, Eq. 181). The project's plotting style (Arial 8 pt, the restrained palette, a 600 dpi PNG and a PDF). Arguments: the repository
root and the text the check printed (its lines from "HFT144D in the engine's spectrum").

    python hft144d_figure.py <repository root> <check output>"""
import re
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(sys.argv[1]).resolve()
CHECK = Path(sys.argv[2]).read_text(encoding="utf-8")
OUT = ROOT / "notes" / "framework" / "figures" / "framework_hft144d_check"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"], "axes.edgecolor": COLORS["axes"],
    "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
    "ytick.color": COLORS["axes"], "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
    "font.size": FONT_SIZE, "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
    "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "axes.spines.top": True,
    "axes.spines.right": True, "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
    "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
    "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
    "savefig.bbox": "tight"})

# [H] Eq. (178), equal to engine/src/spectrum.cpp's hft144d[7] (hft144d_verify.py)
a = np.array([1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360])
s = np.array([(-1) ** k for k in range(len(a))], dtype=float)
N = 8192


def response_db(f):
    """20 log10 |W(f) / W(0)| of the periodic window of N samples, f in bins, from Dirichlet kernels."""
    f = np.asarray(f, dtype=float)
    out = np.zeros(f.shape, dtype=complex)
    for k in range(len(a)):
        for g in (f - k, f + k):
            num, den = np.sin(np.pi * g), np.sin(np.pi * g / N)
            d = np.where(np.abs(den) < 1e-300, N, num / np.where(np.abs(den) < 1e-300, 1, den))
            out += s[k] * a[k] / 2 * d * np.exp(-1j * np.pi * g * (N - 1) / N)
    return 20 * np.log10(np.abs(out) / (a[0] * N))


def checked(pattern):
    """The value the engine's check printed on the line matching `pattern`."""
    m = re.search(re.escape(pattern) + r".*?value ([-+0-9.e]+)", CHECK)
    return float(m.group(1))


engine = [(0.0, checked("on a bin's centre")), (0.3203, checked("0.3203 bins off")), (0.5, checked("half a bin off")),
          (2.234906, checked("2.234906 bins off")), (7.07328, checked("7.07328 bins off"))]

fig = plt.figure(figsize=(7.0, 3.2), constrained_layout=True)
grid = fig.add_gridspec(2, 2, height_ratios=[2.6, 0.45])
ax1, ax2 = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[0, 1])
legend_ax = fig.add_subplot(grid[1, :])
legend_ax.axis("off")

f1 = np.linspace(0, 40, 400001)
ax1.plot(f1, np.maximum(response_db(f1), -200), color=COLORS["primary"], linewidth=1.5,
         label="Response from the coefficients, $N = 8192$")
ax1.axhline(-144.1, color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)),
            label="Heinzel et al.: highest sidelobe $-144.1$ dB, $e_\\mathrm{max} = +0.0021$ dB")
ax1.plot([p[0] for p in engine], [p[1] for p in engine], "o", markersize=4, color=COLORS["cool_accent"],
         label="Engine's spectrum, a float32 tone (dsp_checks)")
ax1.annotate("first zero, 7.00 bins", xy=(7.0, -170), xytext=(14, -95), color=COLORS["annotation"],
             arrowprops=dict(arrowstyle="-", color=COLORS["annotation"], linewidth=0.8))
ax1.set_xlim(0, 40)
ax1.set_ylim(-200, 10)
ax1.set_xlabel("Offset from the tone, $f$ (bins)")
ax1.set_ylabel(r"$20\,\log_{10}\,|W(f)\,/\,W(0)|$ (dB)")
ax1.text(0.97, 0.97, "(a)", transform=ax1.transAxes, va="top", ha="right")

f2 = np.linspace(0, 0.5, 5001)
ax2.plot(f2, 1e3 * response_db(f2), color=COLORS["primary"], linewidth=1.5)
ax2.axhline(1e3 * 0.0021, color=COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)))
ax2.plot([p[0] for p in engine[:3]], [1e3 * p[1] for p in engine[:3]], "o", markersize=4, color=COLORS["cool_accent"])
ax2.axhline(0.0, color=COLORS["annotation"], linewidth=0.8)
ax2.set_xlim(0, 0.5)
ax2.set_ylim(-2.6, 2.6)
ax2.set_xlabel("Offset from the tone, $f$ (bins)")
ax2.set_ylabel(r"Amplitude error ($10^{-3}$ dB)")
ax2.text(0.02, 0.97, "(b)", transform=ax2.transAxes, va="top")

legend_ax.legend(*ax1.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                 ncol=2)
fig.savefig(OUT.with_suffix(".png"), dpi=600)
fig.savefig(OUT.with_suffix(".pdf"))
print(f"wrote {OUT.with_suffix('.png')} and .pdf; engine points {engine}")
