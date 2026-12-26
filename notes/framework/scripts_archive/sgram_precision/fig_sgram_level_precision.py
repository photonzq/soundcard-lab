"""Plan Section 162, Figure 479: the largest rounding error of a spectrogram level stored in each encoding, against the
level, with the colour steps that the error must stay under to change no colour. Also prints the numbers of Table 383
and of the text (Eqs. 558 to 560), so that each is computed once, here.

Sources of the numbers:
- The levels: 10 log10(max(p, 0.5e-30) / 0.5) dBFS, a float, from -300 dBFS (the floor) to about +3 dBFS
  (gateway/src/processing.cpp, sgram_segment_done).
- float32 and float16 (IEEE 754 binary32 and binary16, 23 and 10 fraction bits): the largest rounding error of a
  normal value L is half its unit in the last place, 2^(floor(log2 |L|) - 24) and 2^(floor(log2 |L|) - 11) (Eq. 559);
  checked against numpy's rounding on a grid of levels below. float16 is the texture maia-sdr draws its waterfall from
  (maia-wasm/src/waterfall.rs, texture_subimage::<R16f>; render/engine/texture.rs, R16f).
- int16 in hundredths of a dB: OpenWebRX's scaling before its ADPCM (csdr src/lib/adpcm.cpp, encodeSample:
  (short) (input * 100)); a step q = 0.01 dB, largest error q / 2 when rounded; -300 to +3 dBFS are -30000 to 300.
- 8 bits, 1 dB a step: KiwiSDR's waterfall bytes (rx/rx_waterfall.cpp, compute_frame: 0 to -200 dB as 255 to 55),
  here rounded, so q / 2 = 0.5 dB (KiwiSDR truncates, up to 1 dB).
- The colour steps (Eq. 560): 256 colours over Top - Bottom (frontend/web/app.js, sgPaintRow: k = 255 / (top -
  bottom)); the spans 20 dB (Top -60, Bottom -80, the narrowest the lists allow) and 140 dB (Top 0, Bottom -140, the
  defaults) (frontend/web/index.html, sg-top and sg-bottom); on the linear scale the index is 255 A / A_top (plan
  Eq. 365), so one step at the top is 20 / (255 ln 10) dB.
- The bytes (Eq. 558, Eq. 555 with b bytes a level): R = S / ceil(S / 100), S = fs / hop, hop = round(N (1 - o)),
  m = min(30, R), 56 header bytes and about 1 of padding a message (scripts_archive/waterfall_webgl/fig_sgram_bytes.py);
  the ring's 64 MiB and 4096 rows (frontend/web/app.js, SGRAM_MAX_BYTES, SGRAM_MAX_ROWS, sgReset); the slow-link
  test's 2 and 0.5 Mbit/s (performance_review.md).
- ADPCM, 4 bits a level plus 10 padding levels a row: OpenWebRX (htdocs/openwebrx.js, COMPRESS_FFT_PAD_N = 10).

Run:  python fig_sgram_level_precision.py
The PNG (600 dpi) goes to notes/framework/figures, the PDF to the ignored research_records/waterfall_webgl/local/.
"""
import math
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import LogFormatterMathtext  # noqa: E402

COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
    "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
    "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
    "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8,
    "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
    "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
    "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
})

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parents[1]
OUT = FRAMEWORK / "figures" / "framework_sgram_level_precision.png"
LOCAL = FRAMEWORK / "research_records" / "waterfall_webgl" / "local"


def float_err(level, fraction_bits):
    """Largest rounding error (dB) of a normal float of `fraction_bits` holding `level` (Eq. 559)."""
    return 2.0 ** (math.floor(math.log2(abs(level))) - fraction_bits - 1)


def check_float16():
    """Eq. 559 against numpy's float16 rounding, octave by octave from 1 to 300 dB: (octave, bound, largest seen)."""
    rows = []
    for e in range(0, 9):
        lo, hi = 2.0 ** e, min(2.0 ** (e + 1), 300.0)
        x = -np.linspace(lo, hi, 200001, endpoint=False)
        seen = float(np.max(np.abs(x.astype(np.float16).astype(np.float64) - x)))
        rows.append((lo, float_err(-lo, 10), seen))
    return rows


def link_bytes(b, fs, n, o, pad=0.0):
    """Eq. 558: bytes a second for b bytes a level (pad levels a row more), and the rows a second."""
    hop = round(n * (1 - o))
    s = fs / hop
    r = s / math.ceil(s / 100)
    m = min(30.0, r)
    return (b * (n / 2 + 1 + pad) + 1) * r + 57 * m, r


def history(b, fs, n, o, want_s):
    """Eq. 558's T: the seconds the ring keeps, from the History asked, the 4096 rows and the 64 MiB."""
    _, r = link_bytes(b, fs, n, o)
    cap = max(16, min(4096, math.ceil(want_s * r), math.floor(64 * 1024 * 1024 / (b * (n // 2 + 1)))))
    return cap / r, cap


def main():
    print("Eq. 559 against numpy float16 (octave from, bound dB, largest seen dB):")
    for lo, bound, seen in check_float16():
        print(f"  {lo:6.0f}  {bound:.6f}  {seen:.6f}  {'ok' if seen <= bound * (1 + 1e-9) else 'EXCEEDS'}")
    step20, step140, steplin = 20 / 255, 140 / 255, 20 / (255 * math.log(10))
    print(f"Eq. 560: colour step 20 dB span {step20:.4f} dB, 140 dB span {step140:.4f} dB, linear top {steplin:.4f} dB")
    for name, fs, n, o in (("defaults 48 kHz, N 2048, 75 %", 48000, 2048, 0.75),
                           ("192 kHz, N 16384, 87.5 %", 192000, 16384, 0.875)):
        print(f"Eq. 558, {name}:")
        for label, b, pad in (("float32", 4, 0), ("int16", 2, 0), ("8 bits", 1, 0), ("ADPCM 4 bits", 0.5, 10)):
            bb, r = link_bytes(b, fs, n, o, pad)
            print(f"  {label:13s} {bb:12.0f} B/s = {bb * 8 / 1e6:6.2f} Mbit/s (R = {r:.2f} rows/s)")
    for fs, n, o in ((192000, 16384, 0.875), (192000, 65536, 0.875), (96000, 65536, 0.875), (48000, 2048, 0.75)):
        for b in (4, 2):
            t, cap = history(b, fs, n, o, 60)
            print(f"history at 60 s asked, fs {fs}, N {n}, o {o}, {b} B a level: {cap} rows, {t:.1f} s")
    for f_cols, cap in ((1600, 938), (3840, 4096)):
        mib = f_cols * cap / 2**20
        print(f"texture {f_cols} x {cap}: R32F {4 * mib:.1f} MiB, R16F {2 * mib:.1f} MiB")

    levels = -np.concatenate([np.geomspace(0.01, 300, 4000)])
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes_ax.axis("off")
    e32 = [float_err(v, 23) for v in levels]
    e16 = [float_err(v, 10) for v in levels]
    ax.step(levels, e32, where="post", color=COLORS["grey_accent"], linewidth=1.5, label="float32 (now)")
    ax.step(levels, e16, where="post", color=COLORS["primary"], linewidth=1.5, label="float16 (maia-sdr's texture)")
    ax.plot([-300, 3], [0.005, 0.005], color=COLORS["cool_accent"], linewidth=1.5,
            label="int16, 0.01 dB steps (OpenWebRX)")
    ax.plot([-300, 3], [0.5, 0.5], color=COLORS["warm_accent"], linewidth=1.5, label="8 bits, 1 dB steps (KiwiSDR)")
    for i, (y, text) in enumerate(((step140, "140 dB span (default)"), (step20, "20 dB span"),
                                   (steplin, "linear scale, its top"))):
        ax.plot([-300, 3], [y, y], color=COLORS["annotation"], linewidth=1.0, linestyle=(0, (5, 2)),
                label="one colour step" if i == 0 else "_nolegend_")
        # at the right end, above its line, where the error curves lie below the lines
        ax.text(-4, y * 1.15, text, color=COLORS["annotation"], va="bottom", ha="right")
    ax.set_xlim(-300, 3)
    ax.set_yscale("log")
    ax.set_ylim(1e-7, 2)
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel(r"Level, $L$ (dBFS)")
    ax.set_ylabel(r"Largest rounding error, $|e|$ (dB)")
    notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                    borderpad=0.0)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=600)
    fig.savefig(LOCAL / "framework_sgram_level_precision.pdf")
    plt.close(fig)
    print("wrote", OUT.name)


if __name__ == "__main__":
    main()
