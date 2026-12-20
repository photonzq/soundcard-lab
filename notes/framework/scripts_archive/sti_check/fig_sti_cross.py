"""Figures 337 and 338 and the numbers of Table 262 of plan Section 106.11, the STI cross-check against MATLAB.

Figure 337: the program's STI less MATLAB's for the 48 synthetic cases (8 responses x 6 level cases), as built and
with sti_pad_trial.py's 0.3 s of zeros before the start, both against MATLAB with a 0.3 s lead.
Figure 338: the 500 Hz octave of the echo response r5 filtered backward by the program's 8th-order band-pass, its
energy against time from the start, as built (from the start only) and with zeros before the start; 1 ms means.
Table 262: per response, the largest |STI difference| over the six level cases, as built and with the zeros, and
MATLAB's STI of the response alone with the 20 ms lead of the first run and with 0.3 s.
Argument: the folder holding the cases and the result files (matlab_results.csv, matlab_results_lead20ms.csv,
program_results.csv, program_padded.csv). The PNGs to ../../figures/, the PDFs to the git-ignored
../../research_records/sti_check/local/.
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy import signal

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "sti_check" / "local"
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "neutral": "#4D4D4D", "annotation": "#767676",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
RESP = ["r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8"]
LEVELS = ["L0", "L1", "L2", "L3", "L4", "L5"]


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
        "font.size": FONT_SIZE, "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE,
        "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE,
        "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def sti_of(path):
    return {line.split(",")[0]: float(line.split(",")[1]) for line in path.read_text().splitlines()}


def save(fig, name):
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    print("wrote", name)


def main():
    d = Path(sys.argv[1])
    configure_plot_style()
    mat, mat20 = sti_of(d / "matlab_results.csv"), sti_of(d / "matlab_results_lead20ms.csv")
    built, padded = sti_of(d / "program_results.csv"), sti_of(d / "program_padded.csv")

    print("Table 262: response, max |d| as built, max |d| with zeros, MATLAB L0 with 20 ms, with 0.3 s")
    for r in RESP:
        db = max(abs(built[f"{r}_{lv}"] - mat[f"{r}_{lv}"]) for lv in LEVELS)
        dp = max(abs(padded[f"{r}_{lv}"] - mat[f"{r}_{lv}"]) for lv in LEVELS)
        print(f"  {r}: {db:.4f} {dp:.4f}  {mat20[r + '_L0']:.4f} {mat[r + '_L0']:.4f}")
    allp = max(abs(padded[c] - mat[c]) for c in mat)
    print(f"  all 48 with zeros: {allp:.4f}")

    # Figure 337
    fig, ax = plt.subplots(figsize=(5.6, 3.0), constrained_layout=True)
    x = np.arange(len(RESP) * len(LEVELS))
    cases = [f"{r}_{lv}" for r in RESP for lv in LEVELS]
    ax.axhline(0.0, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)), zorder=0)
    ax.plot(x, [built[c] - mat[c] for c in cases], "o", color=COLORS["primary"], markersize=3.5,
            label="As built, cut at the start")
    ax.plot(x, [padded[c] - mat[c] for c in cases], "s", color=COLORS["warm_accent"], markersize=3.5,
            label="With 0.3 s of zeros before the start")
    for g in range(1, len(RESP)):
        ax.axvline(g * len(LEVELS) - 0.5, color=COLORS["annotation"], linewidth=0.5, linestyle=":", zorder=0)
    ax.set_xticks([g * len(LEVELS) + 2.5 for g in range(len(RESP))], RESP)
    ax.set_xlim(-0.8, len(x) - 0.2)
    ax.set_xlabel("Response, each with its six level cases L0 to L5")
    ax.set_ylabel("Program's STI less MATLAB's")
    ax.legend(loc="lower left")
    save(fig, "framework_sti_cross_diff")

    # Figure 338
    fs = 48000
    h = np.fromfile(d / "r5.f32", "<f4").astype(float)
    peak = int(np.argmax(np.abs(h)))
    start = peak
    for f in range(max(0, peak - int(0.1 * fs)), peak + 1):
        if abs(h[f]) >= 0.1 * abs(h[peak]):
            start = f
            break
    xr = h[start:]
    fm = 1000 * 10 ** (0.3 * -1)
    sos = signal.butter(8, [fm * 10 ** -0.15, fm * 10 ** 0.15], "bandpass", fs=fs, output="sos")
    pad = int(0.3 * fs)
    cut = signal.sosfilt(sos, xr[::-1])[::-1] ** 2
    zp = signal.sosfilt(sos, np.concatenate([np.zeros(pad), xr])[::-1])[::-1] ** 2
    w = int(0.001 * fs)

    def mean_db(e, t0):
        n = e.size // w
        m = e[: n * w].reshape(n, w).mean(axis=1)
        t = t0 + (np.arange(n) + 0.5) * w / fs
        return 1000 * t, 10 * np.log10(np.maximum(m, 1e-30))

    ref = zp.max()
    tz, ez = mean_db(zp / ref, -pad / fs)
    tc, ec = mean_db(cut / ref, 0.0)
    fig, ax = plt.subplots(figsize=(4.2, 3.24), constrained_layout=True)
    ax.plot(tz, ez, color=COLORS["warm_accent"], linewidth=1.5, label="With zeros before the start")
    ax.plot(tc, ec, color=COLORS["primary"], linewidth=1.5, linestyle=(0, (5, 2)), label="As built, from the start")
    ax.axvline(0.0, color=COLORS["neutral"], linewidth=0.8)
    ax.text(1.5, -2.0, "start", ha="left", va="top", color=COLORS["neutral"])
    ax.set_xlim(-60, 250)
    ax.set_ylim(-60, 5)
    ax.set_xlabel("Time from the start (ms)")
    ax.set_ylabel("500 Hz octave's energy, 1 ms means (dB)")
    ax.legend(loc="upper right")
    save(fig, "framework_sti_cross_cut")


if __name__ == "__main__":
    main()
