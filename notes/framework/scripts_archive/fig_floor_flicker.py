"""Figures 160 and 161 of framework_plan.md, Section 63, from research_records/floor_flicker (written by
floor_flicker/archive_records.py from engine/diagnostics/floor_flicker_tool's output):

  framework_floor_flicker_spectra  three successive FFT frames of a -20 dBFS 1 kHz tone through SciPy's flat top, and
                                   one through HFT144D, without averaging;
  framework_floor_flicker_frames   the mean level from 10 to 12 kHz in every frame of a 997 Hz tone, for SciPy's flat
                                   top with the edge-step model of each frame, the 4-term Blackman-Harris window and
                                   HFT144D.
"""
import csv
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
RECORDS = HERE.parent / "research_records" / "floor_flicker"
FIGURES = HERE.parent / "figures"

FONT_SIZE = 8.0
COLORS = {
    "primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
    "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
    "highlight": "#EED671", "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF",
}
HIGHLIGHT_ALPHA = 0.24
LINEWIDTH = 1.5
FS = 48000


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def create_figure_with_notes(panel_size=1.9, axes_size=(4.2, 3.24)):
    width, height = axes_size
    fig = plt.figure(figsize=(width + panel_size, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel_size])
    notes_ax.axis("off")
    return fig, ax, notes_ax


def add_notes(ax, notes_ax, lines):
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                      ha="left", va="top", linespacing=1.5)


def export(fig, stem):
    fig.savefig(FIGURES / f"{stem}.png", dpi=600)
    fig.savefig(FIGURES / f"{stem}.pdf")
    plt.close(fig)


def spectra_figure():
    rows = {}
    with open(RECORDS / "spectra_1000_figure.csv", newline="") as f:
        for r in csv.DictReader(f):
            rows.setdefault((r["window"], int(r["frame"])), []).append((float(r["freq_hz"]), float(r["level_db"])))
    fig, ax, notes_ax = create_figure_with_notes()
    ax.axvspan(10000, 12000, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0, label="_nolegend_",
               zorder=0)
    styles = [(("flattop", 20), COLORS["warm_accent"], "SciPy flat top, frame 20"),
              (("flattop", 21), COLORS["brown_accent"], "SciPy flat top, frame 21"),
              (("flattop", 22), COLORS["purple_accent"], "SciPy flat top, frame 22"),
              (("hft144d", 20), COLORS["primary"], "HFT144D, frame 20")]
    # From 50 Hz: below 41 Hz (7 bins) both windows' main lobes at 0 Hz carry the plain mean each frame loses
    # (detrend_mean), which has nothing to do with the tone's leakage.
    for key, color, label in styles:
        f, lv = np.array(rows[key]).T
        keep = f >= 50.0
        ax.plot(f[keep], lv[keep], color=color, linewidth=LINEWIDTH, label=label)
    ax.set_xscale("log")
    ax.set_xlim(50, 24000)
    ax.set_ylim(-220, -10)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Level per bin, $L$ (dBFS)")
    add_notes(ax, notes_ax, [r"Tone 1000 Hz, $-20$ dBFS", r"$f_s$ = 48 kHz, $N$ = 8192",
                             "hop 4096, no averaging", "frames 20 to 22 start at", "0.853, 0.939 and 1.024 s",
                             "shaded: the band of Figure 161"])
    export(fig, "framework_floor_flicker_spectra")


def frames_figure():
    data = {}
    with open(RECORDS / "frames_997.csv", newline="") as f:
        for r in csv.DictReader(f):
            if int(r["band"]) == 2:  # 10 to 12 kHz
                data.setdefault(r["window"], []).append((int(r["first_index"]) / FS, float(r["level_db"]),
                                                         float(r["model_db"])))
    fig, ax, notes_ax = create_figure_with_notes()
    t, lv, model = np.array(data["flattop"]).T
    ax.plot(t, lv, color=COLORS["warm_accent"], linewidth=LINEWIDTH, label="SciPy flat top")
    ax.plot(t, model, linestyle="none", marker="o", markersize=3, markerfacecolor="none",
            markeredgecolor=COLORS["neutral"], markeredgewidth=0.8, label="Edge-step model, Eq. (240)")
    t, lv, _ = np.array(data["blackman-harris-4"]).T
    ax.plot(t, lv, color=COLORS["brown_accent"], linewidth=LINEWIDTH, label="Blackman-Harris, 4 terms")
    t, lv, _ = np.array(data["hft144d"]).T
    ax.plot(t, lv, color=COLORS["primary"], linewidth=LINEWIDTH, label="HFT144D")
    ax.set_xlim(0, 12)
    ax.set_ylim(-210, -140)
    ax.set_xlabel(r"Start of the FFT frame, $t$ (s)")
    ax.set_ylabel(r"Mean level 10 to 12 kHz, $L$ (dBFS)")
    add_notes(ax, notes_ax, [r"Tone 997 Hz, $-20$ dBFS", r"$f_s$ = 48 kHz, $N$ = 8192",
                             "hop 4096, no averaging", "139 frames in 12 s"])
    export(fig, "framework_floor_flicker_frames")


if __name__ == "__main__":
    configure_plot_style()
    spectra_figure()
    frames_figure()
    print("written: framework_floor_flicker_spectra, framework_floor_flicker_frames (.png, .pdf)")
