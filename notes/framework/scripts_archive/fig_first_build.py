"""Figures of the first build's tests on the built-in microphone, from ../research_records/first_build/.

  framework_position_residuals: the device-position residual of every packet the engine wrote in exclusive
      event-driven mode, r = p_k - (p_{k-1} + N_{k-1}), against time, with the packets dropped as repeats marked,
      and the same residual in exclusive timer-driven mode for comparison.
  framework_first_spectra: the averaged power spectral density of channel 0 in the four modes.

Style from python_plotting_guide_to_AI.md (Arial, 8 pt, notes and legend outside the axes, 600 dpi PNG and PDF).
Run:  python fig_first_build.py
"""
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "research_records" / "first_build"
FIG = HERE.parent / "figures"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}


def configure():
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


def figure_with_notes(panel=1.9, axes_size=(4.2, 3.24)):
    w, h = axes_size
    fig = plt.figure(figsize=(w + panel, h), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[w, panel])
    notes.axis("off")
    return fig, ax, notes


def add_notes(ax, notes, lines):
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)


def save(fig, name):
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(FIG / f"{name}.pdf")
    plt.close(fig)


def blocks(run):
    b = np.loadtxt(DATA / run / "blocks.csv", delimiter=",", skiprows=1, dtype=np.int64, ndmin=2)
    s = json.loads((DATA / run / "summary.json").read_text(encoding="utf-8"))
    return b, s


def position_residuals():
    fig, ax, notes = figure_with_notes()
    b, s = blocks("excl_event")
    t0 = b[0, 2]
    written = b[b[:, 3] > 0]
    rep = b[(b[:, 4] & 128) > 0]
    r = written[1:, 1] - (written[:-1, 1] + written[:-1, 3])
    t = (written[1:, 2] - t0) * 1e-7
    keep = np.abs(r) < 100  # the stale first packet (a step back of about 260 frames) is listed in the notes
    ax.plot(t[keep], r[keep], "o", markersize=2.0, color=COLORS["primary"], markeredgewidth=0,
            label="Exclusive, event-driven:\nwritten packets")
    ax.plot((rep[:, 2] - t0) * 1e-7, np.full(len(rep), 45.0), "|", markersize=4, color=COLORS["warm_accent"],
            label="Exclusive, event-driven:\npackets dropped as repeats")
    bt, _ = blocks("excl_timer")
    wt = bt[bt[:, 3] > 0]
    rt = wt[1:, 1] - (wt[:-1, 1] + wt[:-1, 3])
    ax.plot((wt[1:, 2] - wt[0, 2]) * 1e-7, rt, "-", linewidth=1.5, color=COLORS["cool_accent"],
            label="Exclusive, timer-driven")
    tol = s["position_tolerance_ms"] * 1e-3 * s["sample_rate"]
    ax.axhline(tol, color=COLORS["annotation"], linestyle=(0, (5, 2)), linewidth=1.0, label="Position tolerance")
    ax.axhline(-tol, color=COLORS["annotation"], linestyle=(0, (5, 2)), linewidth=1.0)
    ax.set_xlabel(r"Time from the first packet, $t$ (s)")
    ax.set_ylabel(r"Position residual, $r$ (frames)")
    ax.set_ylim(-60, 60)
    ax.set_xlim(0, 10)
    first = -int(r[~keep][0]) if np.any(~keep) else 0
    add_notes(ax, notes, [
        "Built-in microphone, 48 kHz,",
        "packets of 480 frames (10 ms)",
        f"Event-driven: {len(written)} written,",
        f"{len(rep)} dropped as repeats,",
        f"{s['position_corrections']} positions corrected",
        f"(largest {s['largest_correction']} frames);",
        f"second packet {first} frames back",
        "(stale first packet, new session)",
        "Timer-driven: residual 0 for every packet",
        "Repeats marked at $r = 45$",
    ])
    save(fig, "framework_position_residuals")


def spectra():
    fig, ax, notes = figure_with_notes()
    runs = [("excl_event", "Exclusive, event-driven", COLORS["primary"], "-"),
            ("excl_timer", "Exclusive, timer-driven", COLORS["cool_accent"], (0, (5, 2))),
            ("shared_event", "Shared, event-driven", COLORS["warm_accent"], "-"),
            ("shared_timer", "Shared, timer-driven", COLORS["purple_accent"], (0, (5, 2)))]
    for run, label, color, ls in runs:
        d = np.loadtxt(DATA / run / "spectrum.csv", delimiter=",", skiprows=1)
        f, psd = d[:, 0], d[:, 1]
        sel = f >= 20
        ax.semilogx(f[sel], 10 * np.log10(psd[sel]), color=color, linestyle=ls, linewidth=1.0, label=label)
    s = json.loads((DATA / "excl_event" / "summary.json").read_text(encoding="utf-8"))
    ax.set_xlim(20, 22000)
    ax.set_ylim(-150, -70)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Power spectral density (dB re $\mathrm{FS}^2$/Hz)")
    add_notes(ax, notes, [
        "Built-in microphone, room sound,",
        "channel 0, 10 s per mode",
        f"Hann window, $N = {s['nfft']}$,",
        f"50 % overlap, {s['segments']} segments",
        "Exclusive: int24-in-32 codes;",
        "shared: float32 mix format",
    ])
    save(fig, "framework_first_spectra")


if __name__ == "__main__":
    configure()
    position_residuals()
    spectra()
    print("saved framework_position_residuals and framework_first_spectra")
