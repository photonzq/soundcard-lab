"""Figures for Sections 20 and 21 of framework_plan.md: the feature matrix of the established programs against this
program, the proposed tracks of work, one flow diagram for every distortion-measurement design that the plan
considers (chosen, limited and rejected), and the analysis floor of the FFT estimator against the tone's distance from
a bin centre.

The feature marks follow the research records of the survey (../../research_records/va_findings.md,
arta_findings.md, daqarta_findings.md, rew_findings.md); the comment beside each row names the record sections. The
status of this program follows the engine and front-end code as committed up to a394ddd and Section 19 of the plan.
The leakage curves come from ../research_records/distortion_floor_curves.csv, written by distortion_floor.py.

Diagrams use flow_style.py with the roles of fig_framework.py; the layout check must pass for every diagram. The
images carry no equation, figure or section numbers.

Writes ../figures/framework_<name>.png (600 dpi) and .pdf.   Run:  python fig_parity_distortion.py
"""

import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
REC = HERE.parent / "research_records"
FONT_SIZE = 8.0

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "python": ("Python", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "ui": ("Web page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "dut": ("Device under test", COLORS["neutral"], "#FFFFFF", "--"),
    "ext": ("Instrument outside the program", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "limit": ("Step that limits the design", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "common": ("Common base", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "analyser": ("Analyser track", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "mca": ("MCA track", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["info"] = ("Order of work",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.16, gap_y=0.42, legend_rows=2, legend_ncol=3)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


# ---------------------------------------------------------------------------------------------------------------
# Feature matrix
# ---------------------------------------------------------------------------------------------------------------
from parity_data import AREAS, PROGRAM_GROUPS, PROGRAMS  # noqa: E402


def _mark_program(ax, x, y, code):
    c = COLORS["primary"]
    if code == "Y":
        ax.plot(x, y, "o", ms=5.0, mfc=c, mec=c, mew=0.9)
    elif code == "P":
        ax.plot(x, y, "o", ms=5.5, fillstyle="left", mfc=c, mfcalt="white", mec=c, mew=0.9)
    elif code == "N":
        ax.plot([x - 0.12, x + 0.12], [y, y], color=COLORS["grey_accent"], lw=0.9)
    else:
        raise ValueError(code)


def _mark_ours(ax, x, y, code):
    c = COLORS["cool_accent"]
    if code == "B":
        ax.plot(x, y, "s", ms=5.5, mfc=c, mec=c, mew=0.9)
    elif code == "E":
        ax.plot(x, y, "s", ms=5.5, fillstyle="left", mfc=c, mfcalt="white", mec=c, mew=0.9)
    elif code == "T":
        ax.plot(x, y, "s", ms=5.5, mfc="white", mec=c, mew=0.9)
    else:
        raise ValueError(code)


def parity_matrix():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
        "font.size": FONT_SIZE, "text.color": COLORS["text"], "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "mathtext.fontset": "cm", "text.usetex": False,
    })
    n_rows = sum(1 + len(items) for _, items in AREAS)
    row_h = 0.135
    fig = plt.figure(figsize=(7.2, row_h * n_rows + 0.4))
    ax = fig.add_axes([0, 0, 1, 1])
    # x positions: program columns in groups, then this program
    xs, x = [], 0.0
    group_spans = []
    for title, progs in PROGRAM_GROUPS:
        x0 = x
        for _ in progs:
            xs.append(x)
            x += 1.0
        group_spans.append((title, x0, x - 1.0))
        x += 0.5
    x_ours = x + 0.3
    y = 0.0
    for area, items in AREAS:
        ax.text(-10.2, y, area, ha="left", va="center", fontweight="bold")
        y -= 1.0
        for name, marks, ours in items:
            marks = marks.split()
            assert len(marks) == len(PROGRAMS), name
            ax.text(-10.0, y, name, ha="left", va="center")
            ax.plot([-10.0, x_ours + 0.5], [y, y], color="#E6E6E6", lw=0.5, zorder=0)
            for xi, m in zip(xs, marks):
                _mark_program(ax, xi, y, m)
            _mark_ours(ax, x_ours, y, ours)
            y -= 1.0
    for xi, label in zip(xs + [x_ours], PROGRAMS + ["This program"]):
        ax.text(xi, 1.0, label, rotation=60, ha="left", va="bottom", rotation_mode="anchor")
    for title, x0, x1 in group_spans[1:]:
        ax.plot([x0 - 0.75, x0 - 0.75], [0.6, y + 0.5], color=COLORS["annotation"], lw=0.6, linestyle=(0, (2, 2)))
    ax.plot([x_ours - 0.65, x_ours - 0.65], [0.6, y + 0.5], color=COLORS["annotation"], lw=0.9)
    ax.set_xlim(-10.3, x_ours + 0.6)
    ax.set_ylim(y - 0.6, 7.6)
    ax.axis("off")
    handles = [
        Line2D([0], [0], marker="o", ls="", ms=5.0, mfc=COLORS["primary"], mec=COLORS["primary"], label="Yes"),
        Line2D([0], [0], marker="o", ls="", ms=5.0, fillstyle="left", mfc=COLORS["primary"], mfcalt="white",
               mec=COLORS["primary"], label="Partly, indirectly or in a paid tier"),
        Line2D([0], [0], color=COLORS["grey_accent"], lw=0.9, label="No, or not in the documentation read"),
        Line2D([0], [0], marker="s", ls="", ms=5.0, mfc=COLORS["cool_accent"], mec=COLORS["cool_accent"],
               label="Built and offered"),
        Line2D([0], [0], marker="s", ls="", ms=5.0, fillstyle="left", mfc=COLORS["cool_accent"], mfcalt="white",
               mec=COLORS["cool_accent"], label="In the engine, not offered yet"),
        Line2D([0], [0], marker="s", ls="", ms=5.0, mfc="white", mec=COLORS["cool_accent"], label="To build"),
    ]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 0.0), ncol=3, frameon=False,
              handlelength=1.6, columnspacing=1.2)
    out = FIG / "framework_feature_parity"
    fig.savefig(out.with_suffix(".png"), dpi=600, bbox_inches="tight", pad_inches=0.05)
    fig.savefig(out.with_suffix(".pdf"), bbox_inches="tight", pad_inches=0.05)
    plt.close(fig)
    counts = {}
    for _, items in AREAS:
        for _, _, st in items:
            counts[st] = counts.get(st, 0) + 1
    print("saved", out.with_suffix(".png").name, "rows:", sum(counts.values()), "status counts:", counts)


# ---------------------------------------------------------------------------------------------------------------
# Tracks of work
# ---------------------------------------------------------------------------------------------------------------
def tracks():
    d = Diagram(cols=6, rows=3, verdict="Proposed order: a common base, then the analyser and the MCA as two "
                                         "tracks; the order within each track is the user's choice",
                verdict_kind="open", **GRID)
    d.block("c1", 0, 0, "Recorder", ["files, block log,", "replay"], role="common")
    d.block("c2", 1, 0, "Commands", ["streams, devices,", "recording,", "every source"], role="common")
    d.block("c3", 2, 0, "Robustness", ["watchdog, stall", "test, reopen"], role="common")
    d.block("c4", 3, 0, "USB interface", ["gapless run,", "cable loopback"], role="common")
    chain(d, ["c1", "c2", "c3", "c4"], kind="info")
    d.block("a1", 1, 1, "Foundations", ["calibration in", "volts, results,", "export"], role="analyser")
    d.block("a2", 2, 1, "Meters", ["voltmeter,", "counter, bands,", "level meter"], role="analyser")
    d.block("a3", 3, 1, "Distortion, noise", ["THD, THD+N,", "IMD, dynamic", "range"], role="analyser")
    d.block("a4", 4, 1, "Responses", ["sweeps, two", "channels, steps,", "decay views"], role="analyser")
    d.block("a5", 5, 1, "Impedance", ["and loudspeaker", "parameters, room", "acoustics"],
            role="analyser")
    chain(d, ["a1", "a2", "a3", "a4", "a5"], kind="info")
    d.link("c2", "a1", sa="b", sb="t", kind="info")
    d.block("m1", 1, 2, "Pulser source", ["tail pulses,", "known heights", "and rates"], role="mca")
    d.block("m2", 2, 2, "MCA in Python", ["shaping, pile-up,", "live time, on", "recordings"], role="mca")
    d.block("m3", 3, 2, "MCA view", ["histogram,", "regions, pulse", "viewer"], role="mca")
    d.block("m4", 4, 2, "Bench tests", ["detector,", "gain drift,", "linearity"], role="mca")
    d.block("m5", 5, 2, "Native port", ["settled parts", "into the engine"], role="mca")
    chain(d, ["m1", "m2", "m3", "m4", "m5"], kind="info")
    d.link("a1", "m1", sa="b", sb="t", kind="info")
    return d


# ---------------------------------------------------------------------------------------------------------------
# Distortion-measurement designs
# ---------------------------------------------------------------------------------------------------------------
DGRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.20, gap_y=0.42, legend_rows=2, legend_ncol=3)


def d_bin_locked():
    d = Diagram(cols=6, rows=1, verdict="Chosen for the program's own stimuli: tones on bin centres, no window, "
                                         "the floor is the converters'", verdict_kind="good", **DGRID)
    d.block("gen", 0, 0, "Generator", ["tones on the", "bin centres of", "the record"],
            role="native")
    d.block("dac", 1, 0, "Output", ["DAC of the", "interface"], role="hw")
    d.block("dut", 2, 0, "Device", ["under test,", "or a cable"], role="dut")
    d.block("adc", 3, 0, "Input", ["ADC, the same", "clock as the DAC"], role="hw")
    d.block("fft", 4, 0, "FFT, no window", ["whole periods", "after settling,", "known indices"], role="native")
    d.block("res", 5, 0, "Figures", ["THD, THD+N,", "IMD, harmonic", "levels"], role="native")
    chain(d, ["gen", "dac", "dut", "adc", "fft", "res"])
    return d


def d_windowed():
    d = Diagram(cols=5, rows=1, verdict="Limited: for a tone on another clock; a 7-term window and a wide "
                                         "excluded band reach below the converters", verdict_kind="limited", **DGRID)
    d.block("src", 0, 0, "Source", ["an external", "generator or a", "second interface"], role="ext")
    d.block("dut", 1, 0, "Device", ["under test"], role="dut")
    d.block("adc", 2, 0, "Input", ["ADC on its", "own clock"], role="hw")
    d.block("fft", 3, 0, "Windowed FFT", ["7-term window;", "main lobe", "excluded"], role="limit")
    d.block("res", 4, 0, "Figures", ["THD, THD+N,", "harmonic levels"], role="native")
    chain(d, ["src", "dut", "adc", "fft", "res"])
    return d


def d_sine_fit():
    d = Diagram(cols=5, rows=1, verdict="Limited: THD+N and SINAD without a window, for any tone; the harmonics "
                                         "still need an FFT of the residual", verdict_kind="limited", **DGRID)
    d.block("adc", 0, 0, "Input", ["ADC"], role="hw")
    d.block("fit", 1, 0, "Sine fit", ["least squares:", "amplitude, phase,", "offset, frequency"], role="limit")
    d.block("resid", 2, 0, "Residual", ["record minus", "the fitted sine"], role="native")
    d.block("band", 3, 0, "Band limit", ["measurement", "band filter"], role="native")
    d.block("res", 4, 0, "Figures", ["THD+N,", "SINAD, ENOB"], role="native")
    chain(d, ["adc", "fit", "resid", "band", "res"])
    return d


def d_notch():
    d = Diagram(cols=5, rows=1, verdict="Rejected: after the ADC a notch filter adds settling and error but no "
                                         "dynamic range", verdict_kind="bad", **DGRID)
    d.block("adc", 0, 0, "Input", ["ADC"], role="hw")
    d.block("notch", 1, 0, "Notch filter", ["software IIR", "at the tone,", "tuned to it"], role="limit")
    d.block("band", 2, 0, "Band limit", ["measurement", "band filter"], role="native")
    d.block("rms", 3, 0, "RMS", ["of the residual,", "after settling"], role="native")
    d.block("res", 4, 0, "Figures", ["THD+N"], role="native")
    chain(d, ["adc", "notch", "band", "rms", "res"])
    return d


def d_sweep():
    d = Diagram(cols=6, rows=1, verdict="Chosen for distortion against frequency in one run: harmonic responses "
                                         "from a synchronised sweep", verdict_kind="good", **DGRID)
    d.block("gen", 0, 0, "Generator", ["synchronised", "exponential", "sweep"], role="native")
    d.block("dac", 1, 0, "Output", ["DAC"], role="hw")
    d.block("dut", 2, 0, "Device", ["under test"], role="dut")
    d.block("adc", 3, 0, "Input", ["ADC"], role="hw")
    d.block("dec", 4, 0, "Deconvolution", ["harmonic impulse", "responses, each", "at its own delay"],
            role="native")
    d.block("res", 5, 0, "Figures", ["harmonics and", "THD against", "frequency"], role="native")
    chain(d, ["gen", "dac", "dut", "adc", "dec", "res"])
    return d


def d_stepped():
    d = Diagram(cols=6, rows=1, verdict="Chosen for the most accurate distortion against frequency and level: "
                                         "stepped tones on bin centres", verdict_kind="good", **DGRID)
    d.block("gen", 0, 0, "Generator", ["stepped tones,", "each on a bin;", "or stepped level"], role="native")
    d.block("dac", 1, 0, "Output", ["DAC"], role="hw")
    d.block("dut", 2, 0, "Device", ["under test"], role="dut")
    d.block("adc", 3, 0, "Input", ["ADC"], role="hw")
    d.block("fft", 4, 0, "FFT per step", ["one window per", "step, after", "settling"], role="native")
    d.block("res", 5, 0, "Figures", ["harmonics, THD,", "THD+N per step"], role="native")
    chain(d, ["gen", "dac", "dut", "adc", "fft", "res"])
    return d


def d_loopback_beside():
    d = Diagram(cols=5, rows=2, verdict="Chosen: the interface's own loopback is measured and shown beside the "
                                         "device's result", verdict_kind="good", **DGRID)
    d.block("gen", 0, 0, "Generator", ["the same", "stimulus twice"], role="native")
    d.block("dut", 1, 0, "Device", ["under test"], role="dut")
    d.block("adc", 2, 0, "Input", ["ADC"], role="hw")
    d.block("an", 3, 0, "Analysis", ["the same", "estimator"], role="native")
    d.block("plot", 4, 0, "Display", ["device and", "loopback curves", "side by side"], role="ui")
    chain(d, ["gen", "dut", "adc", "an", "plot"])
    d.block("cab", 1, 1, "Cable", ["loopback of", "the interface"], role="hw")
    d.block("adc2", 2, 1, "Input", ["ADC"], role="hw")
    d.block("an2", 3, 1, "Analysis", ["the same", "estimator"], role="native")
    d.link("gen", "cab", sa="b", sb="l")
    chain(d, ["cab", "adc2", "an2"])
    d.link("an2", "plot", sa="r", sb="b")
    return d


def d_loopback_subtract():
    d = Diagram(cols=5, rows=2, verdict="Rejected: subtracting the loopback spectrum; the two distortions add "
                                         "with their phases, not as powers", verdict_kind="bad", **DGRID)
    d.block("gen", 0, 0, "Generator", ["the same", "stimulus twice"], role="native")
    d.block("dut", 1, 0, "Device", ["under test"], role="dut")
    d.block("adc", 2, 0, "Input", ["ADC"], role="hw")
    d.block("an", 3, 0, "Spectrum", ["harmonic", "powers"], role="native")
    d.block("sub", 4, 0, "Subtraction", ["device minus", "loopback powers"], role="limit")
    chain(d, ["gen", "dut", "adc", "an", "sub"])
    d.block("cab", 1, 1, "Cable", ["loopback of", "the interface"], role="hw")
    d.block("adc2", 2, 1, "Input", ["ADC"], role="hw")
    d.block("an2", 3, 1, "Spectrum", ["harmonic", "powers"], role="native")
    d.link("gen", "cab", sa="b", sb="l")
    chain(d, ["cab", "adc2", "an2"])
    d.link("an2", "sub", sa="r", sb="b")
    return d


# ---------------------------------------------------------------------------------------------------------------
# Analysis floor of the FFT estimator
# ---------------------------------------------------------------------------------------------------------------
def leakage_floor():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
        "font.size": FONT_SIZE, "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.color": COLORS["text"],
        "axes.labelcolor": COLORS["text"], "mathtext.fontset": "cm", "text.usetex": False,
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight",
    })
    with open(REC / "distortion_floor_curves.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.reader(f))
    names = rows[0][1:]
    data = [[float(v) for v in r] for r in rows[1:]]
    offsets = [r[0] for r in data]
    styles = {
        "Rectangular": (COLORS["neutral"], "-"),
        "Hann": (COLORS["primary"], "-"),
        "Blackman-Harris, 4 terms": (COLORS["warm_accent"], "-"),
        "Flat top (SciPy)": (COLORS["purple_accent"], "-"),
        "Blackman-Harris, 7 terms": (COLORS["cool_accent"], "-"),
    }
    width, height, panel = 4.2, 3.24, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    keep = [i for i, d in enumerate(offsets) if d > 0]
    for j, name in enumerate(names):
        color, ls = styles[name]
        ax.plot([offsets[i] for i in keep], [data[i][j + 1] for i in keep], color=color, linestyle=ls,
                linewidth=1.5, label=name)
    ax.axhline(-98.09, color=COLORS["annotation"], linestyle=(0, (5, 2)), linewidth=1.5,
               label="Ideal 16-bit converter, full-scale sine")
    ax.axhline(-146.26, color=COLORS["grey_accent"], linestyle=(0, (1.5, 1.5)), linewidth=1.5,
               label="Ideal 24-bit converter, full-scale sine")
    delta = 1000.0 * 100e-6 / (48000.0 / 65536)
    ax.axvline(delta, color=COLORS["highlight"], linewidth=4, alpha=0.6, zorder=0,
               label="Offset of 100 ppm at 1 kHz")
    ax.set_xlim(0, 0.5)
    ax.set_ylim(-200, 0)
    ax.set_xlabel("Distance of the tone from a bin centre (bins)")
    ax.set_ylabel("THD+N floor of the estimator (dB)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes_ax.annotate("\n".join([
        "Pure tone near 1 kHz,",
        r"$f_s$ = 48 kHz, $N$ = 65 536,",
        "band 20 Hz to 20 kHz,",
        "main lobe excluded:",
        r"$\pm$1, 2, 4, 5 and 7 bins",
        "On a bin centre every",
        "window lies below $-$250 dB",
    ]), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
        linespacing=1.5)
    out = FIG / "framework_leakage_floor"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", out.with_suffix(".png").name)


def _imd_spectrum(fs, n, tones, a2=1e-3, a3=1e-3, os=4):
    """Amplitude spectrum (dB re the largest tone) of the tones through y = x + a2 x^2 + a3 x^3.
    The nonlinearity acts on a signal oversampled os times, and only the bins below the original half sample rate are
    kept, as an analog device followed by the converter's filter would give; products above it do not fold back.
    tones: list of (bin, amplitude) or ('square', bin, amplitude, corner_hz) for a band-limited square wave."""
    import numpy as np
    k = np.arange(n * os)
    x = np.zeros(n * os)
    for t in tones:
        if t[0] == "square":
            _, kb, amp, fc = t
            h = 1
            while h * kb < n // 2:
                f = h * kb * fs / n
                g = 1 / (1 + 1j * f / fc)                      # single-pole low-pass
                x += amp * 4 / (np.pi * h) * abs(g) * np.sin(2 * np.pi * h * kb * k / (n * os) + np.angle(g))
                h += 2
        else:
            kb, amp = t
            x += amp * np.cos(2 * np.pi * kb * k / (n * os))
    y = x + a2 * x ** 2 + a3 * x ** 3
    Y = np.abs(np.fft.rfft(y))[: n // 2 + 1] * 2 / (n * os)
    ref = max(Y[t[1]] if t[0] == "square" else Y[t[0]] for t in tones)
    return 20 * np.log10(np.maximum(Y / ref, 1e-12))


def imd_spectra():
    import numpy as np
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
        "font.size": FONT_SIZE, "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.color": COLORS["text"],
        "axes.labelcolor": COLORS["text"], "mathtext.fontset": "cm", "text.usetex": False,
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight",
    })
    panels = []
    # (a) SMPTE: 60 Hz + 7 kHz, 4:1, at 48 kHz, N = 65536; window around the upper tone
    fs, n = 48_000.0, 65_536
    df = fs / n
    k1, k2 = round(60 / df), round(7000 / df)
    spec = _imd_spectrum(fs, n, [(k1, 0.8), (k2, 0.2)])
    prods = [k2 - 2 * k1, k2 - k1, k2 + k1, k2 + 2 * k1]
    panels.append(("(a) SMPTE: 60 Hz and 7 kHz, 4:1", fs, n, spec, [k2], prods, (6.80, 7.20),
                   "the 60 Hz tone lies off the left edge"))
    # (b) CCIF twin tone: 19 + 20 kHz, 1:1
    k1, k2 = round(19_000 / df), round(20_000 / df)
    spec = _imd_spectrum(fs, n, [(k1, 0.45), (k2, 0.45)])
    prods = [k2 - k1, 2 * k1 - k2, 2 * k2 - k1]
    panels.append(("(b) CCIF twin tone: 19 and 20 kHz, 1:1", fs, n, spec, [k1, k2], prods, (0.0, 24.0), ""))
    # (c) DIM 30: 3.15 kHz square through a 30 kHz single pole, plus a 15 kHz sine at a quarter of its amplitude
    fs, n = 96_000.0, 131_072
    df = fs / n
    kq, ks = round(3150 / df), round(15_000 / df)
    spec = _imd_spectrum(fs, n, [("square", kq, 0.6, 30_000.0), (ks, 0.15)])
    prods = [5 * kq - ks, ks - 4 * kq, 6 * kq - ks, ks - 3 * kq, 7 * kq - ks, ks - 2 * kq, 8 * kq - ks, ks - kq,
             9 * kq - ks]
    panels.append(("(c) DIM 30: 3.15 kHz square and 15 kHz sine, 4:1", fs, n, spec, [kq, ks], prods, (0.0, 20.0),
                   ""))

    fig = plt.figure(figsize=(6.6, 5.9), constrained_layout=True)
    axes = fig.subplots(4, 1, height_ratios=[1, 1, 1, 0.12])
    for ax, (title, fs, n, spec, tones, prods, (x0, x1), note) in zip(axes[:3], panels):
        df = fs / n
        f_khz = np.arange(len(spec)) * df / 1000
        sel = (f_khz >= x0) & (f_khz <= x1) & (spec > -140)
        ax.vlines(f_khz[sel], -140, spec[sel], color=COLORS["grey_accent"], linewidth=0.8)
        ax.plot([k * df / 1000 for k in tones], [spec[k] for k in tones], "o", ms=4, color=COLORS["primary"],
                label="Test tone")
        ax.plot([k * df / 1000 for k in prods], [spec[k] for k in prods], "v", ms=4, color=COLORS["warm_accent"],
                label="Product the method reads")
        ax.set_xlim(x0, x1)
        ax.set_ylim(-140, 10)
        ax.set_ylabel("Level (dB)")
        ax.set_title(title + (f"; {note}" if note else ""), loc="left")
    axes[2].set_xlabel("Frequency (kHz)")
    axes[3].axis("off")
    other = Line2D([0], [0], color=COLORS["grey_accent"], linewidth=0.8, label="Other components")
    h, l = axes[0].get_legend_handles_labels()
    axes[3].legend(h + [other], l + ["Other components"], loc="upper left", ncol=3, borderaxespad=0.0)
    out = FIG / "framework_imd_methods"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", out.with_suffix(".png").name)
    return panels


DIAGRAMS = {
    "framework_tracks": tracks,
    "framework_distortion_bin_locked": d_bin_locked,
    "framework_distortion_windowed": d_windowed,
    "framework_distortion_sine_fit": d_sine_fit,
    "framework_distortion_notch": d_notch,
    "framework_distortion_sweep": d_sweep,
    "framework_distortion_stepped": d_stepped,
    "framework_distortion_loopback_beside": d_loopback_beside,
    "framework_distortion_loopback_subtract": d_loopback_subtract,
}

if __name__ == "__main__":
    parity_matrix()
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name + ".png", "problems:", len(problems))
    print("total diagram problems:", total)
    leakage_floor()
    imd_spectra()
