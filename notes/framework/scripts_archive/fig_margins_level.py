"""Figure of loop margins and distortion against level (framework_plan.md, Section 28).

  framework_margins_level: (a) magnitude and phase of an integrator with a pure delay (fc = 1 kHz, tau = 125 us) at the
  frequency-response page's points, 26 a decade, with the phase margin at the 0 dB crossing and the gain margin where
  the phase reaches -180 degrees (Eqs. 67 and 68); (b) THD+N and THD against the generator's level for a device
  y = g x - c x^3 with white noise at its input, each level measured by the gateway's own code
  (frontend/scm_client/sweeper.py, then levelsweep.py) on a 0.5 s block at 48 kHz, beside THD from Eq. (72) and the noise's share.

Style of the plotting guide: Arial 8 pt, the restrained palette, 1.5 pt curves, legend below the axes, 600 dpi PNG and
PDF with editable text.
Run:  python fig_margins_level.py
"""
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
sys.path.insert(0, str(HERE.parents[2] / "frontend"))
from scm_client import sweeper as LS  # noqa: E402

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "grey_accent": "#6F6F6F", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}

plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
    "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
    "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE, "axes.labelsize": FONT_SIZE,
    "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
    "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
    "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
    "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
    "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})

# ---- (a) the loop --------------------------------------------------------------------------------------------------
FC, TAU = 1000.0, 125e-6
f = 100.0 * 200.0 ** (np.arange(60) / 59)  # the page check's points, 100 Hz to 20 kHz
fd = np.logspace(2, math.log10(2e4), 800)
mag = lambda x: 20 * np.log10(FC / x)  # noqa: E731
pha = lambda x: -90 - 360 * x * TAU  # noqa: E731
F180 = 1 / (4 * TAU)  # 2 kHz
GM = -mag(F180)  # 6.02 dB
PM = 180 + pha(FC)  # 45 degrees

# ---- (b) distortion against level ----------------------------------------------------------------------------------
G, C, SIGMA, FS, N, F0 = 1.0, 0.05, 3e-6, 48000.0, 24000, 1000.0
levels = np.arange(-80.0, 0.1, 2.0)
rng = np.random.default_rng(11)
t = np.arange(N) / FS
thdn, thd = [], []
for lv in levels:
    a = 10 ** (lv / 20)
    x = a * np.sin(2 * math.pi * F0 * t) + SIGMA * rng.standard_normal(N)
    y = G * x - C * x ** 3
    m = LS.measure_point(y, FS, F0, 20.0, 20000.0)
    thdn.append(m["thdn_db"] if m else np.nan)
    thd.append(m["thd_db"] if m else np.nan)
ld = np.linspace(-80, 0, 400)
ad = 10 ** (ld / 20)
thd_eq = 20 * np.log10((C * ad ** 2 / 4) / (G - 3 * C * ad ** 2 / 4))  # Eq. (72)
noise_share = 10 * np.log10(SIGMA ** 2 * (20000.0 - 20.0) / (FS / 2) / (ad ** 2 / 2))  # noise over the fundamental

fig = plt.figure(figsize=(7.0, 3.3), constrained_layout=True)
gs = fig.add_gridspec(2, 2, width_ratios=[1.0, 1.0])
ax_m = fig.add_subplot(gs[0, 0])
ax_p = fig.add_subplot(gs[1, 0], sharex=ax_m)
ax_d = fig.add_subplot(gs[:, 1])

ax_m.semilogx(fd, mag(fd), color=COLORS["primary"], linewidth=1.5)
ax_m.semilogx(f, mag(f), "o", color=COLORS["primary"], markersize=2.2)
ax_m.axhline(0, color=COLORS["neutral"], linewidth=1.0, linestyle=(0, (5, 2)))
ax_m.axvline(FC, color=COLORS["annotation"], linewidth=0.8, linestyle=":")
ax_m.axvline(F180, color=COLORS["annotation"], linewidth=0.8, linestyle=":")
ax_m.plot([F180, F180], [0, mag(F180)], color=COLORS["warm_accent"], linewidth=2.0, solid_capstyle="butt")
ax_m.text(F180 / 1.25, -18, f"gain margin {GM:.1f} dB", color=COLORS["warm_accent"], va="center", ha="right")
ax_m.set_ylabel(r"$|H|$ (dB)")
ax_m.set_ylim(-30, 25)
ax_m.tick_params(labelbottom=False)
ax_m.text(0.02, 0.06, "(a)", transform=ax_m.transAxes)

ax_p.semilogx(fd, pha(fd), color=COLORS["primary"], linewidth=1.5)
ax_p.semilogx(f, pha(f), "o", color=COLORS["primary"], markersize=2.2)
ax_p.axhline(-180, color=COLORS["neutral"], linewidth=1.0, linestyle=(0, (5, 2)))
ax_p.axvline(FC, color=COLORS["annotation"], linewidth=0.8, linestyle=":")
ax_p.axvline(F180, color=COLORS["annotation"], linewidth=0.8, linestyle=":")
ax_p.plot([FC, FC], [-180, pha(FC)], color=COLORS["warm_accent"], linewidth=2.0, solid_capstyle="butt")
ax_p.text(FC / 1.12, -235, f"phase margin {PM:.0f}°", color=COLORS["warm_accent"], va="center", ha="right")
ax_p.set_ylim(-400, -60)
ax_p.set_xlim(100, 2e4)
ax_p.set_xlabel("Frequency (Hz)")
ax_p.set_ylabel(r"$\angle H$ (°)")

ax_d.plot(ld, noise_share, color=COLORS["grey_accent"], linewidth=1.5, linestyle=(0, (5, 2)),
          label="Noise share")
ax_d.plot(ld, thd_eq, color=COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)), label="THD, Eq. (72)")
ax_d.plot(levels, thdn, "o-", color=COLORS["primary"], linewidth=1.5, markersize=2.5, label="THD+N, measured")
ax_d.plot(levels, thd, "s", color=COLORS["warm_accent"], markersize=2.5, label="THD, measured")
ax_d.set_xlim(-80, 0)
ax_d.set_ylim(-120, -20)
ax_d.set_xlabel("Generator level (dBFS)")
ax_d.set_ylabel("Relative to the fundamental (dB)")
ax_d.text(0.02, 0.03, "(b)", transform=ax_d.transAxes)
fig.legend(loc="outside lower center", ncol=4, handlelength=2.4)

FIG.mkdir(exist_ok=True)
fig.savefig(FIG / "framework_margins_level.png", dpi=600)
fig.savefig(FIG / "framework_margins_level.pdf")
print(f"margins: phase {PM:.2f} deg at {FC:.0f} Hz, gain {GM:.4f} dB at {F180:.0f} Hz")
i_min = int(np.nanargmin(thdn))
low = levels <= -40
off = np.array(thd)[low] - np.array(thdn)[low]
n_bins = round(20000.0 / (FS / N)) - math.ceil(20.0 / (FS / N)) + 1  # the band's bins, 20 Hz to 20 kHz
print(f"THD - THD+N at -80 to -40 dBFS (noise-limited): mean {off.mean():.2f} dB, standard deviation of the mean "
      f"{off.std(ddof=1) / math.sqrt(len(off)):.2f} dB; Eq. (74): 10 log10(9 x 15 / {n_bins}) = "
      f"{10 * math.log10(9 * 15 / n_bins):.2f} dB")
print(f"least THD+N measured: {thdn[i_min]:.2f} dB at {levels[i_min]:.0f} dBFS")
for lv in (-80.0, -60.0, -40.0, -20.0, 0.0):
    k = int(np.argmin(abs(levels - lv)))
    a = 10 ** (lv / 20)
    print(f"  {lv:5.0f} dBFS: THD+N {thdn[k]:8.2f} dB, THD {thd[k]:8.2f} dB, Eq. (72) "
          f"{20 * math.log10((C * a * a / 4) / (G - 3 * C * a * a / 4)):8.2f} dB, noise share "
          f"{10 * math.log10(SIGMA ** 2 * (20000.0 - 20.0) / (FS / 2) / (a * a / 2)):8.2f} dB")
