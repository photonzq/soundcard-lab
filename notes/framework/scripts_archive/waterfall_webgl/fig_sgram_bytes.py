"""Plan Section 156.6, Figure 468: the bytes a second that the main page's spectrogram rows take on the link, by
Eq. (555), against the spectrogram's transform length N: at 48 kHz for the four overlaps of the spectrogram's settings
and at 192 kHz for the default overlap; the measured rate at the defaults; and, as lines, maia-sdr's waterfall at its
default spectrum rate and the two link rates of the slow-link test. The gateway averages consecutive transforms (their
power) into one row when they come faster than 100 a second, so that short transforms cost little; above that the
bytes do not depend on N.

Sources of the numbers:
- Eq. (555): B = (4 (N/2 + 1) + 1) R + 57 m, R = S / ceil(S / 100) rows a second, S = fs / hop transforms a second,
  hop = round(N (1 - o)) (gateway/src/processing.cpp, sgram_setup: hop and average; processing.h,
  kSgramMaxRowsPerS = 100); 4 bytes a level, one flag byte a row, 56 header bytes and on average about 1 of padding a
  message (frontend/web/app.js, sgAddRows: the header's 56 bytes, the flags, the levels from 56 + nrows padded to 4);
  m = min(30, R) messages a second (the gateway's 30 passes, a message only when rows were made; performance_review.md,
  "The gateway runs at 21 passes a second on Windows instead of 30", Linux 33.4 ms).
- N from 16 to 1048576 (frontend/web/index.html, sg-nfft), default 2048; the overlaps 0, 50, 75 (default) and 87.5 %
  (index.html, sg-overlap; processing.cpp, kSgramOverlaps).
- Measured: 386 kB/s at 48 kHz, N = 2048, 75 % (performance_review.md, the main page's own traffic at the default
  settings).
- maia-sdr: 4096 float32 values a line, no header (maia-httpd/src/spectrometer.rs, buffer_u64fp_to_f32;
  maia-wasm/src/websocket.rs), 20 lines a second by default (maia-wasm/src/ui/preferences.rs,
  spectrometer_output_sampling_frequency: 20.0): 327 680 B/s.
- Links: 2 and 0.5 Mbit/s, the slow-link test's reading rates (performance_review.md, "How late the spectrogram's rows
  come").

Run:  python fig_sgram_bytes.py
The PNG (600 dpi) goes to notes/framework/figures, the PDF to the ignored research_records/waterfall_webgl/local/.
"""
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedFormatter, FixedLocator, LogFormatterMathtext, NullFormatter  # noqa: E402

COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
    "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
    "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"],
    "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
    "axes.labelsize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0,
    "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
    "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
    "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42,
    "savefig.facecolor": "white", "savefig.bbox": "tight",
})
DASHED = (0, (5, 2))

MAX_ROWS = 100      # processing.h, kSgramMaxRowsPerS
PASSES = 30         # the gateway's passes a second
HEADER = 57         # 56 header bytes and on average about 1 of padding a message (sgAddRows)
MEASURED = 386e3    # B/s at 48 kHz, N = 2048, 75 % (performance_review.md)
MAIA = 4096 * 4 * 20.0            # B/s, maia-sdr's default
LINKS = ((2e6 / 8, "link of 2 Mbit/s"), (0.5e6 / 8, "link of 0.5 Mbit/s"))
NS = [2 ** k for k in range(4, 21)]


def rows_per_s(fs, n, overlap):
    hop = round(n * (1.0 - overlap))  # round half even, as round_half_even; never a half here
    s = fs / hop
    return s / max(1, math.ceil(s / MAX_ROWS))


def rate(fs, n, overlap, level_bytes=4):
    """Eq. (555): bytes a second of the spectrogram's rows."""
    r = rows_per_s(fs, n, overlap)
    return (level_bytes * (n // 2 + 1) + 1) * r + HEADER * min(PASSES, r)


def main():
    width, height, panel = 4.2, 3.24, 2.3
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[width, panel])
    notes.axis("off")
    for overlap, color, label in ((0.875, COLORS["purple_accent"], "48 kHz, overlap 87.5 %"),
                                  (0.75, COLORS["primary"], "48 kHz, overlap 75 % (default)"),
                                  (0.5, COLORS["cool_accent"], "48 kHz, overlap 50 %"),
                                  (0.0, COLORS["brown_accent"], "48 kHz, no overlap")):
        ax.plot(NS, [rate(48e3, n, overlap) / 1e3 for n in NS], color=color, linewidth=1.5, label=label)
    ax.plot(NS, [rate(192e3, n, 0.75) / 1e3 for n in NS], color=COLORS["primary"], linewidth=1.5,
            linestyle=DASHED, label="192 kHz, overlap 75 %")
    ax.plot([2048], [MEASURED / 1e3], "o", markersize=4, markerfacecolor="none", markeredgewidth=1.0,
            color=COLORS["neutral"], label="measured at the defaults")
    ax.axhline(MAIA / 1e3, color=COLORS["warm_accent"], linewidth=1.5, linestyle=DASHED,
               label="maia-sdr, 20 lines/s of 4096")
    for (bps, label), style in zip(LINKS, ((0, (1, 1.5)), (0, (3, 1.5, 1, 1.5)))):
        ax.axhline(bps / 1e3, color=COLORS["grey_accent"], linewidth=1.5, linestyle=style, label=label)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ax.set_xlim(16, 2 ** 20)
    ax.set_ylim(1, 4e3)
    ticks = [16, 256, 2048, 2 ** 16, 2 ** 20]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_major_formatter(FixedFormatter(["16", "256", "2048", "65 536", "1 048 576"]))
    ax.xaxis.set_minor_locator(FixedLocator(NS))
    ax.xaxis.set_minor_formatter(NullFormatter())
    plt.setp(ax.get_xticklabels()[-1], horizontalalignment="right")
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel(r"Transform length, $N$ (points)")
    ax.set_ylabel(r"Spectrogram rows on the link, $B$ (kB/s)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(["Eq. (555). Left of each corner the",
                              "gateway averages transforms into",
                              "at most 100 rows a second, and the",
                              "lines coincide; right of it",
                              r"$B \approx 2 f_\mathrm{s} / (1 - o)$ for every $N$.",
                              "16-bit levels (case T1) would",
                              "halve each line."]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    root = Path(__file__).resolve().parents[2]
    out = root / "figures" / "framework_sgram_link_bytes.png"
    local = root / "research_records" / "waterfall_webgl" / "local"
    local.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=600)
    fig.savefig(local / "framework_sgram_link_bytes.pdf")
    plt.close(fig)
    for fs, o in ((48e3, 0.0), (48e3, 0.5), (48e3, 0.75), (48e3, 0.875), (192e3, 0.75)):
        vals = ", ".join(f"{n}: {rate(fs, n, o) / 1e3:.1f}" for n in (16, 256, 1024, 2048, 4096, 65536, 2 ** 20))
        print(f"fs {fs / 1e3:.0f} kHz, overlap {o}: kB/s at N {vals}")
    print(f"defaults: rows {rows_per_s(48e3, 2048, 0.75):.2f}/s, 16-bit {rate(48e3, 2048, 0.75, 2) / 1e3:.1f} kB/s;"
          f" maia {MAIA / 1e3:.1f} kB/s")
    print("figure:", out.name)


if __name__ == "__main__":
    main()
