"""Plan Section 162.6, Figure 480 and the numbers of Table 384: the main page's spectrogram before and after the 16-bit
levels, from the four runs of sgram16_bench.py (before and after, then after and before again; JSON in the ignored
research_records/waterfall_webgl/local/): the time a row takes on the page (sgAddRows: the row kept, its largest level,
and its reduction and texture upload with WebGL or its colouring with the 2D canvas), for each window and drawing, as
the mean of the two runs with each run as a dot. Also prints, for Table 384, the mean and the two runs of the row's
time, of the draw after a change of the colour map, and of the stream's processor time (median of three rounds; the
rounds' range), and the bytes a row of the messages.

Sources: sgram16_bench.py (this folder), which runs webgl2d_prototype/sgram_gl_bench.py (plan Section 156.9) on an
export of main 7caca43a (before, 32-bit floats) and of the 16-bit commit (after, 16-bit codes with flag bit 21).

Run:  python fig_sgram16_bench.py
The PNG (600 dpi) goes to notes/framework/figures, the PDF to the ignored research_records/waterfall_webgl/local/.
"""
import json
import statistics
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "grey_accent": "#6F6F6F", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}
plt.rcParams.update({
    "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
    "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
    "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0, "axes.labelsize": 8.0,
    "xtick.labelsize": 8.0, "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8,
    "axes.spines.top": True, "axes.spines.right": True, "xtick.top": False, "ytick.right": True,
    "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
    "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
})

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parents[1]
LOCAL = FRAMEWORK / "research_records" / "waterfall_webgl" / "local"
OUT = FRAMEWORK / "figures" / "framework_sgram16_bench.png"
RUNS = {"before": ["sgram16_before.json", "sgram16_before2.json"], "after": ["sgram16_after.json", "sgram16_after2.json"]}
LABELS = {"1400x900@1": "1400 × 900\nratio 1", "1400x900@2": "1400 × 900\nratio 2", "2560x1350@1": "2560 × 1350\nratio 1"}


def load():
    """{(which, choice, case): [case dict of each run]} and the bytes a row of each form."""
    out, bytes_row = {}, {}
    for which, names in RUNS.items():
        for n in names:
            for c in json.loads((LOCAL / n).read_text())["cases"]:
                out.setdefault((which, c["choice"], c["case"]), []).append(c)
                bytes_row[which] = c["bytes_a_row"]
    return out, bytes_row


def main():
    data, bytes_row = load()
    cases = list(LABELS)
    print(f"bytes a row: before {bytes_row['before']:.1f}, after {bytes_row['after']:.1f}, "
          f"ratio {bytes_row['after'] / bytes_row['before']:.3f}")
    for choice in ("2d", "webgl"):
        for case in cases:
            line = [f"{choice:5s} {case:12s}"]
            for which in ("before", "after"):
                runs = data[(which, choice, case)]
                row = [r["parts"]["row_us"] for r in runs]
                cm = [r["parts"]["cmap_ms"] for r in runs]
                st = [r["stream"]["all"] for r in runs]
                rr = [x["renderer"] + x["gpu"] + x["other"] for r in runs for x in r["stream_rounds"]]
                line.append(f"{which}: row {statistics.mean(row):5.1f} us ({', '.join(f'{v:.1f}' for v in row)}), "
                            f"colour map {statistics.mean(cm):5.1f} ms ({', '.join(f'{v:.1f}' for v in cm)}), "
                            f"stream {statistics.mean(st):4.1f} % ({', '.join(f'{v:.1f}' for v in st)}; "
                            f"rounds {min(rr):.1f} to {max(rr):.1f})")
            print("  ".join(line))

    fig, ax = plt.subplots(figsize=(4.2 + 1.8, 3.0), constrained_layout=True)
    groups = [(c, ch) for ch in ("2d", "webgl") for c in cases]
    width = 0.36
    for g, (case, choice) in enumerate(groups):
        for k, (which, colour) in enumerate((("before", COLORS["grey_accent"]), ("after", COLORS["primary"]))):
            vals = [r["parts"]["row_us"] for r in data[(which, choice, case)]]
            x = g + (k - 0.5) * width
            ax.bar(x, statistics.mean(vals), width * 0.92, color=colour, alpha=0.85,
                   label=("before: 32-bit floats" if which == "before" else "after: 16-bit codes") if g == 0 else
                   "_nolegend_")
            ax.plot([x] * len(vals), vals, "o", markersize=2.5, color=COLORS["neutral"],
                    label="each run" if g == 0 and k == 0 else "_nolegend_")
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([f"{'2D' if ch == '2d' else 'WebGL'}\n{LABELS[c]}" for c, ch in groups], rotation=0)
    ax.set_ylabel(r"Time a row takes on the page ($\mu$s)")
    ax.set_xlim(-0.6, len(groups) - 0.4)
    ax.legend(loc="upper left", bbox_to_anchor=(1.01, 1.0), borderaxespad=0.0)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=600)
    fig.savefig(LOCAL / "framework_sgram16_bench.pdf")
    plt.close(fig)
    print("wrote", OUT.name)


if __name__ == "__main__":
    main()
