"""Figure and numbers for ../frontend_tests.md: the gain from the output to the input measured by the engine's stepped-sine
loopback probe on the built-in loudspeakers and microphones, in three runs: exclusive timer-driven mode
(output_tests/excl_timer_q20), shared mode earlier the same day (output_tests/shared_timer), and shared mode during
the front end's tests (frontend_tests/probe_shared_default_processing). All three used Windows' default processing on
a shared input, because the builds predate raw mode (interfaces.md, Section 17).

Writes ../figures/frontend_probe_gain.png (600 dpi) and .pdf, and prints the gains per step and their differences.
Run:  python fig_frontend_tests.py
"""
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
REC = HERE.parent / "research_records"
FIG = HERE.parent / "figures"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}

RUNS = [
    ("Exclusive mode", REC / "output_tests" / "excl_timer_q20" / "response.csv", COLORS["primary"], "-"),
    ("Shared mode, earlier", REC / "output_tests" / "shared_timer" / "response.csv", COLORS["cool_accent"],
     (0, (5, 2))),
    ("Shared mode, during these tests", REC / "frontend_tests" / "probe_shared_default_processing" / "response.csv",
     COLORS["warm_accent"], "-"),
]


def load(path):
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    return [float(r["frequency_hz"]) for r in rows], [float(r["gain_db"]) for r in rows]


def main():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE, "axes.linewidth": 0.8,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "mathtext.fontset": "cm", "text.usetex": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
    })
    data = {name: load(path) for name, path, _, _ in RUNS}
    freqs = data[RUNS[0][0]][0]
    print(f"{'f (Hz)':>9} " + " ".join(f"{name[:22]:>24}" for name, *_ in RUNS) + "   shared now - exclusive")
    for i, f in enumerate(freqs):
        g = [data[name][1][i] for name, *_ in RUNS]
        print(f"{f:9.1f} " + " ".join(f"{v:24.2f}" for v in g) + f"   {g[2] - g[0]:8.2f}")
    mid = [i for i, f in enumerate(freqs) if 150 <= f <= 9000]
    for name, *_ in RUNS:
        vals = [data[name][1][i] for i in mid]
        print(f"{name}: {min(vals):.1f} to {max(vals):.1f} dB between 150 Hz and 9 kHz")
    diff = [data[RUNS[2][0]][1][i] - data[RUNS[0][0]][1][i] for i in mid]
    print(f"shared now minus exclusive, 150 Hz to 9 kHz: {min(diff):.1f} to {max(diff):.1f} dB")

    fig, (ax, notes_ax) = plt.subplots(2, 1, figsize=(4.2, 3.24 + 0.7), height_ratios=[3.24, 0.7],
                                       constrained_layout=True)
    notes_ax.axis("off")
    for name, _, color, ls in RUNS:
        f, g = data[name]
        ax.semilogx(f, g, color=color, linestyle=ls, linewidth=1.5, marker="o", markersize=2.5, label=name)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Gain from output to input, $|H|$ (dB)")
    ax.set_xlim(90, 18000)
    ax.set_ylim(-85, 0)
    notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                    ncol=1)
    out = FIG / "frontend_probe_gain"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print(f"wrote {out.name}.png and .pdf")


if __name__ == "__main__":
    main()
