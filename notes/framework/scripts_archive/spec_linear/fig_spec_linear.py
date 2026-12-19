"""Figures of plan Section 96 (a linear level axis for the main page's spectrum and spectrogram).
  framework_spec_linear_compare: one made-up spectrum (a tone with two sidebands, two harmonics and a white floor,
      analysed as the main page does: Hann window, 8192 points at 48 kHz, dBFS per bin) drawn three ways, on the dB
      axis the page has, as amplitude over Top's and as power over Top's, so that the depth each axis shows can be seen.
  framework_spec_linear_page: the design where the page converts the levels it already has as it draws (good).
  framework_spec_linear_gateway: the design where the gateway sends amplitudes in a second kind of frame (limited).
Plot style from the plotting guide; diagrams with flow_style.py (the layout check must pass), no numbers in them.
Run:  python fig_spec_linear.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py lives in scripts_archive
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

FIG = HERE.parent.parent / "figures"
FONT_SIZE = 8.0

# The made-up signal (dBFS: the peak amplitude over full scale, a full-scale sine at 0 dBFS, as the page reads tones).
RATE = 48000.0
N = 8192
TONES = [  # (frequency in Hz, level in dBFS)
    (1000.0, -6.0),    # the tone
    (900.0, -32.0),    # its two sidebands, 100 Hz away
    (1100.0, -32.0),
    (2000.0, -70.0),   # second harmonic
    (3000.0, -90.0),   # third harmonic
]
NOISE_RMS = 2.0e-6     # FS rms of the white noise: a floor near -147 dBFS per bin (median) with this window and length
TOP_DB = 0.0           # Top of the scale, dBFS


def spectrum_db():
    """The levels per bin in dBFS as the page's power view gives them: a sine of peak a reads 20 log10 a at its bin."""
    rng = np.random.default_rng(7)
    t = np.arange(N) / RATE
    x = sum(10 ** (L / 20) * np.sin(2 * np.pi * f * t) for f, L in TONES) + NOISE_RMS * rng.standard_normal(N)
    w = np.hanning(N)
    X = np.fft.rfft(x * w)
    amp = 2 * np.abs(X) / w.sum()  # peak amplitude of a sine centred on a bin
    f = np.arange(X.size) * RATE / N
    return f, 20 * np.log10(np.maximum(amp, 1e-12))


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


def compare(stem):
    configure_plot_style()
    f, L = spectrum_db()
    keep = f <= 3500
    f, L = f[keep] / 1000, L[keep]
    a = 10 ** ((L - TOP_DB) / 20)   # amplitude over Top's
    p = a ** 2                      # power over Top's
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.3), constrained_layout=True)
    panels = [
        (axes[0], L, (-160, 0), "Level, $L$ (dBFS per bin)", "dB axis, as now"),
        (axes[1], a, (0, 1), r"Amplitude over Top's, $A/A_\mathrm{top}$", "Linear amplitude"),
        (axes[2], p, (0, 1), r"Power over Top's, $P/P_\mathrm{top}$", "Linear power"),
    ]
    for ax, y, lim, label, title in panels:
        ax.plot(f, y, color=COLORS["primary"], linewidth=1.0)
        ax.set_xlim(0, 3.5)
        ax.set_ylim(*lim)
        ax.set_xlabel("Frequency, $f$ (kHz)")
        ax.set_ylabel(label)
        ax.set_title(title)
    axes[0].set_yticks(np.arange(-160, 1, 40))
    fig.savefig(FIG / (stem + ".png"), dpi=600)
    fig.savefig(FIG / (stem + ".pdf"))
    plt.close(fig)
    return []


flow_style.ROLES.clear()
flow_style.ROLES.update({
    "eng": ("Engine", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Main page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "disk": ("Files in the data folder", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Levels in dB",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Amplitudes",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def page():
    d = Diagram(cols=5, rows=2, verdict="Good: one conversion where the page draws; the frames, the measurements "
                "and Save CSV stay as they are", verdict_kind="good", **GRID)
    d.block("eng", 0, 0, "Engine", ["spectrum and", "spectrogram", "rows in dBFS"], role="eng")
    d.block("gw", 1, 0, "Gateway", ["frames as", "now, in dBFS"], role="gw")
    d.block("units", 2, 0, "Units", ["the channel's", "offset added"], role="page")
    d.block("axis", 3, 0, "Level axis", ["dB, or the", "amplitude", "of each level"], role="page")
    d.block("plot", 4, 0, "Plots", ["trace, colours,", "cursor", "readouts"], role="page")
    d.block("csv", 1, 1, "Save CSV", ["levels in dB", "as now"], role="disk")
    d.block("meas", 2, 1, "Measurements", ["peaks and", "readings in dB"], role="page")
    d.link("eng", "gw", sa="r", sb="l")
    d.link("gw", "units", sa="r", sb="l")
    d.link("units", "axis", sa="r", sb="l")
    d.link("axis", "plot", sa="r", sb="l", kind="control")
    d.link("gw", "csv", sa="b", sb="t")
    d.link("units", "meas", sa="b", sb="t")
    return d


def gateway():
    d = Diagram(cols=5, rows=2, verdict="Limited: a second kind of frame that every reader of the frames must "
                "tell apart", verdict_kind="limited", **GRID)
    d.block("eng", 0, 0, "Engine", ["spectrum and", "spectrogram", "rows in dBFS"], role="eng")
    d.block("gw", 1, 0, "Gateway", ["converts to", "amplitudes for", "this page"], role="limit")
    d.block("frame", 2, 0, "Frames", ["a second", "kind, flagged"], role="limit")
    d.block("page", 3, 0, "Main page", ["draws what", "it gets"], role="page")
    d.block("plot", 4, 0, "Plots", ["trace, colours,", "cursor", "readouts"], role="page")
    d.block("csv", 1, 1, "Save CSV", ["levels or", "amplitudes"], role="disk")
    d.block("other", 2, 1, "Other readers", ["the 3D window,", "programs over", "the REST routes"], role="limit")
    d.link("eng", "gw", sa="r", sb="l")
    d.link("gw", "frame", sa="r", sb="l", kind="control")
    d.link("frame", "page", sa="r", sb="l", kind="control")
    d.link("page", "plot", sa="r", sb="l", kind="control")
    d.link("gw", "csv", sa="b", sb="t", kind="control")
    d.link("frame", "other", sa="b", sb="t", kind="control")
    return d


FIGURES = {"framework_spec_linear_compare": compare}
DIAGRAMS = {"framework_spec_linear_page": page, "framework_spec_linear_gateway": gateway}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES) + list(DIAGRAMS)
    total = 0
    for name in names:
        if name in FIGURES:
            problems = FIGURES[name](name)
        else:
            problems = DIAGRAMS[name]().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    raise SystemExit(1 if total else 0)
