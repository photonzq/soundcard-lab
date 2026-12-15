"""Table 4 and Figure 3 of hp_dsa_comparison.md (Section 8): the SR785's Kaiser window beside the program's windows.
The Kaiser window as the SR785's manual defines it (SR785 Operating Manual, Revision 1.6, September 2023, p. 2-14):
w_i = I0(pi alpha sqrt(1 - ((i - N/2)/(N/2))^2)) / I0(pi alpha), alpha = 0.1 R / pi, R = 120, so beta = pi alpha = 12;
also beta = 9 as a second case. The cosine sums with the coefficients and sources of engine/src/spectrum.cpp: the
4-term Blackman-Harris, the 7-term Blackman-Harris and Heinzel's HFT144D, periodic, w_i = sum_k (-1)^k a_k cos(2 pi k i/N).
Printed per window, at N = 4096: the noise bandwidth N sum w^2 / (sum w)^2 in bins, the first zero and the highest
sidelobe from the transform zero-padded 64 times, the highest sidelobe beyond 8 bins from the tone (the far
sidelobes), the scalloping loss at half a bin, and the sidelobe envelopes of the Kaiser window of beta = 12 and the 4-term
Blackman-Harris from 4 to 60 bins, with the stretches where the Kaiser's is lower. Figure 3: the responses in dB
against frequency in bins. Style of the plotting guide (python_plotting_guide_to_AI.md).
Run:  python fig_window_kaiser.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "sr785_kaiser_window"
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "grey_accent": "#6F6F6F", "text": "#272727", "axes": "#000000"}
N, PAD = 4096, 64
i = np.arange(N)


def kaiser(beta):
    return np.i0(beta * np.sqrt(np.clip(1 - ((i - N / 2) / (N / 2)) ** 2, 0, None))) / np.i0(beta)


def cosine_sum(a):
    z = 2 * np.pi * i / N
    return sum(((-1) ** k) * ak * np.cos(k * z) for k, ak in enumerate(a))


WINDOWS = [
    ("Kaiser, beta = 12 (the SR785's)", kaiser(12.0), COLORS["warm_accent"], "-"),
    ("Kaiser, beta = 9", kaiser(9.0), COLORS["grey_accent"], (0, (5, 2))),
    ("Blackman-Harris, 4 terms", cosine_sum([0.35875, 0.48829, 0.14128, 0.01168]), COLORS["primary"], (0, (5, 2))),
    ("Blackman-Harris, 7 terms", cosine_sum([0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803,
                                             0.01081174209837, 0.00077658482522, 0.00001388721735]),
     COLORS["cool_accent"], "-"),
    ("HFT144D", cosine_sum([1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360]),
     COLORS["neutral"], "-"),
]

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
    "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
    "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "axes.linewidth": 0.8,
    "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
    "legend.frameon": False, "savefig.bbox": "tight", "savefig.facecolor": "white", "pdf.fonttype": 42,
    "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True})
fig, (ax, leg) = plt.subplots(1, 2, figsize=(4.2 + 2.0, 3.24), gridspec_kw={"width_ratios": [4.2, 2.0]},
                              constrained_layout=True)
print("window | noise bandwidth (bins) | first zero (bins) | highest sidelobe (dB) | highest beyond 8 bins (dB) | "
      "scalloping at 0.5 bin (dB)")
envelope = {}
for name, w, color, ls in WINDOWS:
    enbw = N * np.sum(w * w) / np.sum(w) ** 2
    mag = np.abs(np.fft.fft(w, N * PAD))[: N * PAD // 2]
    mag /= mag[0]
    db = 20 * np.log10(np.maximum(mag, 1e-20))
    k = np.arange(len(mag)) / PAD
    d = np.diff(mag)
    first = next(j for j in range(1, len(d)) if d[j - 1] < 0 and d[j] >= 0)
    side = db[first:first + 60 * PAD].max()
    far = db[8 * PAD:60 * PAD].max()
    print(f"{name} | {enbw:.3f} | {k[first]:.2f} | {side:.1f} | {far:.1f} | {db[PAD // 2]:.2f}")
    # the sidelobes' envelope: the largest value in each bin-wide stretch, from 4 to 60 bins
    envelope[name] = np.array([db[j * PAD:(j + 1) * PAD].max() for j in range(4, 60)])
    sel = k <= 12
    label = name.replace("beta", r"$\beta$")
    ax.plot(k[sel], db[sel], color=color, lw=1.5, ls=ls, label=label)
ka, bh = envelope["Kaiser, beta = 12 (the SR785's)"], envelope["Blackman-Harris, 4 terms"]
print("sidelobe envelope (the largest value in the bin-wide stretch from j to j + 1 bins), Kaiser beta = 12 against "
      "the 4-term Blackman-Harris:")
for j in (4, 5, 6, 7, 8, 10, 12, 14, 16, 20, 30, 40, 59):
    print(f"  {j:2d} bins: {ka[j - 4]:7.1f} against {bh[j - 4]:7.1f} dB")
lower = ka < bh - 0.5
runs, j = [], 0
while j < len(lower):
    if lower[j]:
        j0 = j
        while j < len(lower) and lower[j]:
            j += 1
        runs.append((4 + j0, 4 + j))
    j += 1
print("the Kaiser's envelope lies more than 0.5 dB below the Blackman-Harris's from " +
      ", ".join(f"{a} to {b} bins" for a, b in runs))
ax.set_xlim(0, 12)
ax.set_ylim(-200, 5)
ax.set_xlabel("Frequency from the tone (bins)")
ax.set_ylabel("Window response (dB)")
leg.axis("off")
h, labels = ax.get_legend_handles_labels()
lg = leg.legend(h, labels, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
leg.annotate("\n".join([f"N = {N}, periodic windows", "zero-padded 64 times"]), xy=(0.0, 0.0), xycoords=lg,
             xytext=(0, -10), textcoords="offset points", ha="left", va="top", linespacing=1.5)
OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT.with_suffix(".png"), dpi=600)
fig.savefig(OUT.with_suffix(".pdf"))
print("wrote", OUT.name)
