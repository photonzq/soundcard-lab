"""framework_plan.md, Section 95.9: how exactly the Calibration page's Read gives a tone's level, against a required
relative precision of 1e-5, and what a flat-top window read at its peak bin would give instead.

The Read (gateway/src/calibration.cpp, do_read) takes 1 s blocks of the input and calls sweep_measure_point
(gateway/src/sweep_calc.cpp): the block, its mean removed, times the periodic 7-term Blackman-Harris window
(sweep_window, coefficients kBh7), a one-sided power spectrum p[k] = 2 |X[k]|^2 / S1^2 (halved at DC and Nyquist,
sweep_power_spectrum), and meas_spectrum (gateway/src/measure.cpp): the largest bin k1 in f_cal 2^(-1/12) .. f_cal 2^(1/12)
and the tone's power P1 = sum of p[k1 - 7 .. k1 + 7] / ENBW, ENBW = n S2 / S1^2 (kSweepLobe = 7). This script repeats
those steps in NumPy and compares:

  A. the Read: the 7-term Blackman-Harris window, the 15 bins of its main lobe summed;
  B. the same window, the peak bin alone;
  C. HFT144D, the engine's flat top (engine/src/spectrum.cpp, gateway/src/processing.cpp, kHFT144D), the peak bin alone;
  D. HFT144D, the 15 bins of its main lobe summed;
  E. Hann, the 5 bins of its main lobe summed.

Part 1: the relative error of the amplitude, sqrt(P1 / (A^2 / 2)) - 1, for a noiseless tone at f = f0 + delta bins,
delta from 0 to 1 in steps of 0.01, eight phases each, f0 = 1000 Hz and 250 Hz, 1 s at 48 kHz.
Part 2: white noise. (a) The noise alone in the 15 summed bins against 15 S df (S the one-sided density).
(b) The scatter of A's amplitude for a tone with noise against Eq. (382), sigma_x^2 = 2 sigma^2 sum w^4 / (A^2 S2^2).
Part 3: the numbers of Table 227 and Eqs. (383) to (386): the noise bandwidths, the lowest tone level for 1e-5 from
the Scarlett 2i2's measured density (plan Section 25, Eq. 48: 110.4 dB below full scale over 20 Hz to 20 kHz).

Every check prints value, reference, error and tolerance. Writes the printed output to
../../research_records/cal_read_window/cal_read_window_output.txt, Figure 266 to ../../figures/framework_cal_read_window.png
(600 dpi) and its PDF to ../../research_records/cal_read_window/local/ (git-ignored). Follows the plotting guide
(Arial 8 pt, its palette, box on, ticks in, mathtext for symbols).
Run:  python cal_read_window.py   (a few seconds: about 3700 FFTs of 48 000 points)
"""
import io
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import LogFormatterMathtext

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
REC = HERE.parent.parent / "research_records" / "cal_read_window"
LOCAL = REC / "local"

FS = 48000.0  # Hz; the Read's block is 1 s (calibration.js sends seconds 1)
N = 48000
DF = FS / N
# gateway/src/sweep_calc.cpp, kBh7 (A. Kapitanov's 7-term Blackman-Harris, the source named there)
BH7 = [0.27105140069342, 0.43329793923448, 0.21812299954311, 0.06592544638803, 0.01081174209837, 0.00077658482522,
       0.00001388721735]
# gateway/src/processing.cpp, kHFT144D (Heinzel, Rudiger and Schilling 2002, plan Section 84)
HFT144D = [1.0, 1.96760033, 1.57983607, 0.81123644, 0.22583558, 0.02773848, 0.00090360]
HANN = [0.5, 0.5]
REQUIRED = 1e-5  # the user's required relative precision of the level
L_D = -110.4 - 10.0 * np.log10(19980.0)  # dBFS/sqrt(Hz): plan Section 25, Eq. 48 [S2], as Section 99 takes it

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "annotation": "#767676", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF", "highlight": "#EED671"}

out = io.StringIO()


def say(s=""):
    print(s)
    out.write(s + "\n")


def check(name, value, reference, tol, relative=False):
    err = value - reference
    e = abs(err / reference) if relative else abs(err)
    ok = e <= tol
    say(f"  {'pass' if ok else 'FAIL'}  {name}: value {value:.6g}, reference {reference:.6g}, "
        f"error {err:+.3g}{' (' + format(e, '.3g') + ' relative)' if relative else ''}, tolerance {tol:.3g}")
    return ok


def window(a, n=N):
    x = 2.0 * np.pi * np.arange(n) / n  # periodic, as sweep_window and the engine's windows
    return sum(((-1) ** k) * a[k] * np.cos(k * x) for k in range(len(a)))


WINDOWS = {"bh7": window(BH7), "hft144d": window(HFT144D), "hann": window(HANN)}


def spectrum(x, w):
    """sweep_power_spectrum: mean removed, windowed, p = 2|X|^2/S1^2, halved at DC and Nyquist; ENBW in bins."""
    s1, s2 = w.sum(), (w * w).sum()
    X = np.fft.rfft((x - x.mean()) * w)
    p = 2.0 * (X.real ** 2 + X.imag ** 2) / (s1 * s1)
    p[0] *= 0.5
    if N % 2 == 0:
        p[-1] *= 0.5
    return p, N * s2 / (s1 * s1)


def readings(x, f_cal):
    """The five readings' powers (FS^2, a sine of peak A reads A^2/2)."""
    k_lo = int(np.ceil(f_cal * 2 ** (-1 / 12) / DF))
    k_hi = int(np.floor(f_cal * 2 ** (1 / 12) / DF))
    r = {}
    for name in ("bh7", "hft144d", "hann"):
        p, enbw = spectrum(x, WINDOWS[name])
        k1 = k_lo + int(np.argmax(p[k_lo:k_hi + 1]))
        h = 2 if name == "hann" else 7  # the main lobe's half width in bins: the number of terms
        r[name + "_sum"] = p[k1 - h:k1 + h + 1].sum() / enbw
        r[name + "_peak"] = p[k1]
    return r


KEYS = [("bh7_sum", "A. The Read: 7-term Blackman-Harris, 15 bins summed"),
        ("bh7_peak", "B. 7-term Blackman-Harris, peak bin"),
        ("hft144d_peak", "C. HFT144D (flat top), peak bin"),
        ("hft144d_sum", "D. HFT144D, 15 bins summed"),
        ("hann_sum", "E. Hann, 5 bins summed")]


def part1():
    say("Part 1. A noiseless tone, amplitude A = 0.5 FS, 1 s at 48 kHz: relative error of the amplitude, "
        "sqrt(P/(A^2/2)) - 1")
    A = 0.5
    t = np.arange(N) / FS
    deltas = np.round(np.arange(0.0, 1.0001, 0.01), 2)
    phases = (np.arange(8) + 0.37) * 2 * np.pi / 8
    curves = {}
    for f0 in (1000.0, 250.0):
        worst = {k: np.zeros(len(deltas)) for k, _ in KEYS}
        for i, d in enumerate(deltas):
            for ph in phases:
                r = readings(A * np.cos(2 * np.pi * (f0 + d * DF) * t + ph), f0)
                for k, _ in KEYS:
                    e = abs(np.sqrt(r[k] / (A * A / 2)) - 1.0)
                    worst[k][i] = max(worst[k][i], e)
        say(f"  f0 = {f0:g} Hz, delta 0 to 1 bin in 0.01, 8 phases each: the largest |error| over the grid, "
            f"in parts and in dB")
        for k, label in KEYS:
            m = worst[k].max()
            say(f"    {label:55s} {m:.3e}  ({20 * np.log10(1 + m):.2e} dB)")
        curves[f0] = (deltas, worst)
    deltas, worst = curves[1000.0]
    ok = check("A, the Read, largest |error| at 1000 Hz, against the requirement", worst["bh7_sum"].max(), 0.0,
               REQUIRED / 1000)
    ok &= check("A, the Read, largest |error| at 250 Hz", curves[250.0][1]["bh7_sum"].max(), 0.0, REQUIRED / 1000)
    say(f"  {'pass' if worst['hft144d_peak'].max() > REQUIRED else 'FAIL'}  C, the flat top's peak bin, exceeds the "
        f"requirement: value {worst['hft144d_peak'].max():.3e}, reference {REQUIRED:.0e} (expected above it)")
    # Heinzel's 'emax' of HFT144D is 0.0021 dB (plan Section 84 reproduced his table): the peak bin's worst error
    ok &= check("C, the flat top's largest error in dB, against Heinzel's emax 0.0021 dB",
                -20 * np.log10(1 - worst["hft144d_peak"].max()), 0.0021, 0.0001)
    return curves, ok


def part2(rng):
    say()
    say("Part 2. White noise in the Read (A)")
    sigma = 1e-3  # FS rms per sample
    S = 2 * sigma ** 2 / FS  # one-sided density, FS^2/Hz
    w = WINDOWS["bh7"]
    s1, s2, s4 = w.sum(), (w * w).sum(), (w ** 4).sum()
    enbw = N * s2 / s1 ** 2
    b_bias = 15 * DF
    b_scatter = N * s4 / s2 ** 2 * DF
    # (a) the noise alone in 15 bins around bin 1000
    m = 400
    vals = []
    for _ in range(m):
        p, _e = spectrum(rng.normal(0.0, sigma, N), w)
        vals.append(p[1000 - 7:1000 + 8].sum() / enbw)
    vals = np.array(vals)
    say(f"  (a) {m} blocks of noise alone, sigma = {sigma:g} FS: the 15 bins summed over ENBW, against 15 S df")
    ok = check("noise power in the Read's 15 bins (FS^2)", vals.mean(), S * b_bias,
               4 * vals.std() / np.sqrt(m) / (S * b_bias), relative=True)
    # (b) a tone with noise: the amplitude's scatter
    A, f = 0.5, 1000.3
    t = np.arange(N) / FS
    m = 1000
    e = []
    for _ in range(m):
        x = A * np.cos(2 * np.pi * f * t + rng.uniform(0, 2 * np.pi)) + rng.normal(0.0, sigma, N)
        e.append(np.sqrt(readings_bh7(x, 1000.0) / (A * A / 2)) - 1.0)
    e = np.array(e)
    pred = np.sqrt(2 * sigma ** 2 * s4 / (A ** 2 * s2 ** 2))
    say(f"  (b) {m} blocks, A = {A} FS at {f} Hz, sigma = {sigma:g} FS: the amplitude's relative scatter")
    ok &= check("scatter of the Read's amplitude, against Eq. (382)", e.std(ddof=1), pred, 3 / np.sqrt(2 * (m - 1)),
                relative=True)
    r_s = S * b_scatter / (A * A / 2)
    ok &= check("the same, against sqrt(r_s / 2) with B_s of Eq. (383)", e.std(ddof=1), np.sqrt(r_s / 2),
                3 / np.sqrt(2 * (m - 1)), relative=True)
    say(f"      mean error {e.mean():+.2e} (standard error {e.std(ddof=1) / np.sqrt(m):.1e}); the predicted bias "
        f"{(S * b_bias / (A * A / 2)) / 2 - r_s / 4:+.2e} is below what {m} blocks resolve")
    return ok, enbw, b_bias, b_scatter


def readings_bh7(x, f_cal):
    return readings(x, f_cal)["bh7_sum"]


def part3(enbw, b_bias, b_scatter):
    say()
    say("Part 3. Table 227 and Eqs. (383) to (386)")
    for name, h in (("bh7", 7), ("hft144d", 7), ("hann", 2)):
        w = WINDOWS[name]
        s1, s2, s4 = w.sum(), (w * w).sum(), (w ** 4).sum()
        say(f"  {name:8s} ENBW {N * s2 / s1 ** 2:.4f} bins; ENBW of w^2 (the scatter's bandwidth) "
            f"{N * s4 / s2 ** 2:.4f} bins; summed bins {2 * h + 1}")
    say(f"  the Read at 1 s: B_bias = {b_bias:.0f} Hz, B_s = {b_scatter:.4f} Hz, df = {DF:g} Hz")
    say(f"  measured density (Scarlett 2i2, Eq. 48): L_d = {L_D:.2f} dBFS/sqrt(Hz)")
    for n_avg in (1, 10):
        need_s = L_D + 10 * np.log10(b_scatter) - 10 * np.log10(2 * n_avg * REQUIRED ** 2)
        say(f"  N = {n_avg:2d}: scatter sqrt(r_s / (2 N)) <= 1e-5 needs the tone at or above {need_s:.1f} dBFS")
    need_b = L_D + 10 * np.log10(b_bias) - 10 * np.log10(2 * REQUIRED)
    say(f"  bias r_15 / 2 <= 1e-5 needs the tone at or above {need_b:.1f} dBFS")
    for lt in (-6.0, -20.0):
        r_s = 10 ** ((L_D - lt) / 10) * b_scatter
        say(f"  a tone at {lt:g} dBFS: r_s = {r_s:.2e}, scatter of one 1 s reading {np.sqrt(r_s / 2):.2e}")
    d = np.sqrt(2 * REQUIRED)
    say(f"  a DMM's true rms over the fundamental alone, sqrt(1 + d^2) - 1 <= 1e-5: d <= {d:.3e} "
        f"({20 * np.log10(d):.1f} dB)")


def figure(curves):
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
    deltas, worst = curves[1000.0]
    fig = plt.figure(figsize=(4.2 + 2.0, 3.0), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")
    floor = 1e-16  # an error of exactly zero is drawn at this floor
    styles = [("bh7_sum", "The Read: 15 bins summed,\n7-term Blackman\u2013Harris", COLORS["primary"], "-"),
              ("bh7_peak", "Peak bin, 7-term\nBlackman\u2013Harris", COLORS["neutral"], (0, (5, 2))),
              ("hft144d_peak", "Peak bin, HFT144D flat top", COLORS["warm_accent"], "-")]
    for k, label, c, ls in styles:
        ax.plot(deltas, np.maximum(worst[k], floor), color=c, linestyle=ls, linewidth=1.5, label=label)
    ax.axhline(REQUIRED, color=COLORS["cool_accent"], linestyle=(0, (5, 2)), linewidth=1.5,
               label=r"Required, $10^{-5}$")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_ylim(1e-16, 1)
    ax.set_xlim(0, 1)
    ax.set_xlabel(r"Tone between bins, $\delta$ (bins)")
    ax.set_ylabel(r"Largest amplitude error, $|\hat{x}/x - 1|$")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("1 kHz tone, 1 s at 48 kHz,\nlargest error of 8 phases\nat each $\\delta$; no noise",
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / "framework_cal_read_window.png", dpi=600)
    fig.savefig(LOCAL / "framework_cal_read_window.pdf")
    plt.close(fig)


def main():
    rng = np.random.default_rng(20261219)
    curves, ok1 = part1()
    ok2, enbw, b_bias, b_scatter = part2(rng)
    part3(enbw, b_bias, b_scatter)
    figure(curves)
    say()
    say("All checks pass." if (ok1 and ok2) else "SOME CHECKS FAIL.")
    REC.mkdir(parents=True, exist_ok=True)
    (REC / "cal_read_window_output.txt").write_text(out.getvalue(), encoding="utf-8")
    return 0 if (ok1 and ok2) else 1


if __name__ == "__main__":
    sys.exit(main())
