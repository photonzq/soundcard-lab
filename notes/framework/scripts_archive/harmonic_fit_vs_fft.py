"""Numbers and Figure 213 of framework_plan.md, Section 82.8: the meters' harmonic fit (engine/src/harmonics.h) against
FFT estimates of the same harmonics, on one block of a tone at 997 Hz sampled at 48 kHz: 4800 frames (0.1 s, the
meters' default interval) and 65 536 frames (2^16, 1.37 s, a usual FFT length); neither holds a whole number of the
tone's periods. Every estimator is linear, Z_h = sum_t q[t] x[t] with complex weights q, giving harmonic h's complex
rms amplitude:
  - the fit with whole periods: least squares of a constant and cos, sin of k phi, k = 1 to 10, over the largest whole
    number of periods (harmonics.h, HARM_PERIODS), Z_h = (S_h + i C_h)/sqrt 2;
  - the fit with Hann weights over the whole block (HARM_HANN);
  - one FFT of the whole block with a window (BH4, HFT248D), read at the bin nearest h kappa; and Phonalyser's two-bin
    level (FftAnalyzer.detectHarmonics; Eq. 310), for the levels only;
  - Phonalyser's coherent average (Section 82.1): frames of 1/8 of the block at 75 % overlap with BH4, each read at the
    bin nearest h kappa_f and turned back by h times the fundamental's advance, then averaged.
It prints (1) each estimator's noise bandwidth in bins of the block, exactly from its weights, N sum |q|^2 / 2 (Eq. 307
with Var Z = sigma^2 sum |q|^2 for white noise of variance sigma^2), with a Monte Carlo check of two of them; (2) the
level errors of harmonics 1 to 5 and of THD for a noise-free tone with harmonics at -80 to -100 dBc; (3) the leakage
into harmonic 2's estimate of a line the fit does not model, at offsets of 1.5, 5.5 and 20.5 bins, rms over the line's
phase, and the fundamental's own leakage into it; and draws Figure 213, that leakage against the offset (4800 frames).
Usage: python harmonic_fit_vs_fft.py  (writes ../figures/framework_fit_vs_fft.png and .pdf; about a minute)
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

FIGURES = Path(__file__).resolve().parent.parent / "figures"
FS, F0, K = 48000.0, 997.0, 10
BH4 = [0.35875, 0.48829, 0.14128, 0.01168]
HFT248D = [1.0, -1.985844164102, 1.791176438506, -1.282075284005, 0.667777530266, -0.240160796576, 0.056656381764,
           -0.008134974479, 0.000624544650, -0.000019808998, 0.000000132974]


def bh4(n):  # symmetric, as Phonalyser's buildWindow
    t = 2.0 * np.pi * np.arange(n) / (n - 1)
    return sum(((-1.0) ** k) * a * np.cos(k * t) for k, a in enumerate(BH4))


def hft248d(n):  # periodic, signs in the coefficients, peak 1
    t = 2.0 * np.pi * np.arange(n) / n
    w = sum(a * np.cos(k * t) for k, a in enumerate(HFT248D))
    return w / w.max()


def q_fit(n_block, h, hann):
    """The fit's weights for Z_h: weighted least squares of [1, cos k phi, sin k phi], k = 1..K (harmonics.h)."""
    if hann:
        n = n_block
        w = 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n) / n)
    else:
        m = int(np.floor(n_block * F0 / FS))  # whole periods in the block
        n = int(round(m * FS / F0))
        w = np.ones(n)
    phi = 2.0 * np.pi * F0 * np.arange(n) / FS
    cols = [np.ones(n)]
    for k in range(1, K + 1):
        cols += [np.cos(k * phi), np.sin(k * phi)]
    b = np.stack(cols, axis=1)
    gram = b.T @ (w[:, None] * b)  # symmetric, so rows 2h-1 and 2h of its inverse are solve(gram, e).T
    pick = np.linalg.solve(gram, np.eye(2 * K + 1)[:, [2 * h - 1, 2 * h]])
    rows = pick.T @ (b * w[:, None]).T  # the estimators of C_h and S_h, each a row of weights on the frames
    q = np.zeros(n_block, complex)
    q[:n] = (rows[1] + 1j * rows[0]) / np.sqrt(2.0)
    return q


def q_fft(n, h, window, neighbour=False):
    """One FFT of the whole block at the bin nearest h kappa (or its neighbour on the side of h kappa)."""
    kappa = F0 * n / FS
    kh = int(round(h * kappa))
    if neighbour:
        kh += 1 if h * kappa - kh >= 0 else -1
    return np.sqrt(2.0) * window * np.exp(-2j * np.pi * kh * np.arange(n) / n) / np.sum(window)


def q_coherent(n, h, parts=8, overlap=0.75):
    """Phonalyser's coherent average of overlapping BH4 frames, laid out as weights on the block."""
    nf = n // parts
    hop = int(round(nf * (1.0 - overlap)))
    frames = (n - nf) // hop + 1
    w = bh4(nf)
    kappa = F0 * nf / FS
    kh = int(round(h * kappa))
    q = np.zeros(n, complex)
    base = w * np.exp(-2j * np.pi * kh * np.arange(nf) / nf)
    for m in range(frames):
        q[m * hop: m * hop + nf] += base * np.exp(-2j * np.pi * h * kappa * m * hop / nf)
    return np.sqrt(2.0) * q / (frames * np.sum(w))


NAMES = ["Fit, whole periods", "Fit, Hann", "FFT, BH4, nearest bin", "FFT, HFT248D, nearest bin",
         "Coherent average, BH4, 8 frames, 75 %"]


def weights(n, h):
    return {NAMES[0]: q_fit(n, h, False), NAMES[1]: q_fit(n, h, True), NAMES[2]: q_fft(n, h, bh4(n)),
            NAMES[3]: q_fft(n, h, hft248d(n)), NAMES[4]: q_coherent(n, h)}


def rms_response(q, f):
    """|Z| for a line of rms amplitude 1 at f, rms over its phase (cos and sin, each of rms 1/sqrt 2)."""
    t = np.arange(len(q))
    zc, zs = q @ np.cos(2.0 * np.pi * f * t / FS), q @ np.sin(2.0 * np.pi * f * t / FS)
    return np.sqrt((abs(zc) ** 2 + abs(zs) ** 2) / 2.0 / 0.5)


rng = np.random.default_rng(20261217)
curves, offsets = {}, np.geomspace(0.3, 45.0, 260)
for n in (4800, 65536):
    kappa = F0 * n / FS
    print(f"\n==== block of {n} frames ({n / FS:.4f} s), kappa = {kappa:.3f} bins ====")
    q2 = weights(n, 2)

    print("(1) noise bandwidth of harmonic 2's estimate, bins of the block: N sum|q|^2 / 2")
    for name in NAMES:
        print(f"   {name:40s} {n * np.sum(abs(q2[name]) ** 2) / 2.0:7.4f}")
    for name in (NAMES[0], NAMES[2]):  # Monte Carlo check of the normalisation, white noise of variance 1
        trials = 300 if n <= 4800 else 60
        zs = np.array([q2[name] @ rng.normal(0.0, 1.0, n) for _ in range(trials)])
        print(f"   check, {name}: {n * np.mean(abs(zs) ** 2) / 2.0:7.4f} from {trials} blocks of white noise")

    amps = {1: 1.0, 2: 1e-4, 3: 3e-5, 4: 1e-5, 5: 1e-5}
    phases = {1: 0.3, 2: 1.1, 3: -0.7, 4: 2.0, 5: -2.4}
    t = np.arange(n)
    x = sum(a * np.sqrt(2.0) * np.sin(k * 2.0 * np.pi * F0 * t / FS + phases[k]) for k, a in amps.items())
    thd_true = np.sqrt(sum(a ** 2 for k, a in amps.items() if k > 1)) / amps[1]
    print("(2) level errors (dB) of harmonics 1 to 5 and of THD from harmonics 2 to 5; offsets h kappa - round(h kappa): "
          + ", ".join(f"{h * kappa - round(h * kappa):+.2f}" for h in amps))
    allw = {h: weights(n, h) for h in amps}
    for name in NAMES + ["FFT, BH4, two-bin (Phonalyser)"]:
        lv = {}
        for h in amps:
            if name.endswith("(Phonalyser)"):
                off = abs(h * kappa - round(h * kappa))
                z0 = q_fft(n, h, bh4(n)) @ x
                z1 = q_fft(n, h, bh4(n), neighbour=True) @ x
                lv[h] = np.sqrt((1.0 - off) * abs(z0) ** 2 + off * abs(z1) ** 2)
            else:
                lv[h] = abs(allw[h][name] @ x)
        errs = [20.0 * np.log10(lv[h] / amps[h]) for h in amps]
        thd = np.sqrt(sum(lv[h] ** 2 for h in amps if h > 1)) / lv[1]
        print(f"   {name:40s} " + " ".join(f"{e:+7.3f}" for e in errs) + f"   THD {20 * np.log10(thd / thd_true):+7.3f}")

    print("(3) leakage into harmonic 2 (dB re the line) of a line 1.5, 5.5 and 20.5 bins above 2 f, and the fundamental's")
    for name in NAMES:
        cells = [20.0 * np.log10(rms_response(q2[name], 2.0 * F0 + d * FS / n)) for d in (1.5, 5.5, 20.5)]
        fund = rms_response(q2[name], F0)
        print(f"   {name:40s} " + " ".join(f"{c:8.1f}" for c in cells) + f"   fundamental {20 * np.log10(fund + 1e-300):8.1f}")

    if n == 4800:
        for name in (NAMES[0], NAMES[1], NAMES[2], NAMES[4]):
            curves[name] = np.array([20.0 * np.log10(rms_response(q2[name], 2.0 * F0 + d * FS / n) + 1e-300)
                                     for d in offsets])

# ---- Figure 213 ----------------------------------------------------------------------------------------------------
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "purple_accent": "#6B5B95",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"], "axes.edgecolor": COLORS["axes"],
    "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
    "ytick.color": COLORS["axes"], "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
    "font.size": 8.0, "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
    "legend.fontsize": 8.0, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
    "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False,
    "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})
fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
notes_ax.axis("off")
styles = [(NAMES[0], COLORS["primary"], "Fit, whole periods\n(the meters' default)"),
          (NAMES[1], COLORS["cool_accent"], "Fit, Hann"),
          (NAMES[2], COLORS["warm_accent"], "One FFT, BH4"),
          (NAMES[4], COLORS["purple_accent"], "Coherent average,\nBH4, 8 frames, 75 %")]
for name, colour, label in styles:
    ax.plot(offsets, np.maximum(curves[name], -200.0), color=colour, linewidth=1.5, label=label)
ax.set_xscale("log")
ax.set_xlim(offsets[0], offsets[-1])
ax.set_ylim(-200.0, 5.0)
ax.set_xlabel("Offset of the line from $2f$ (bins of the 0.1 s block)")
ax.set_ylabel("Leakage into the 2nd harmonic's estimate (dB)")
leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                      borderaxespad=0.0, borderpad=0.0, labelspacing=0.9)
notes_ax.annotate("997 Hz at 48 kHz, 4800 frames;\nrms over the line's phase;\nbelow −200 dB drawn at −200",
                  xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                  linespacing=1.5)
FIGURES.mkdir(parents=True, exist_ok=True)
stem = FIGURES / "framework_fit_vs_fft"
fig.savefig(stem.with_suffix(".png"), dpi=600)
fig.savefig(stem.with_suffix(".pdf"))
plt.close(fig)
print(f"\nFigure written: {stem.name}.png and .pdf")
