"""Figures of the meters (framework_plan.md, the meters section).

  framework_meters_engine: the meter bank in the engine, on every frame of every channel (chosen).
  framework_meters_gateway: the same meters computed by the gateway from the input ring (limited).
  framework_meters_trace: the figures of the trace on view, used as a meter (rejected).
  framework_meters_weighting: the A and C weighting filters against the analytic curves of IEC 61672-1, Annex E.

The weighting filters are designed here as the engine designs them (engine/src/meters.cpp, design()): the poles at
20.598997, 107.65265 and 737.86223 Hz by the bilinear transform, the double pole at 12194.217 Hz by the bilinear
transform prewarped to its own frequency, zeros at z = 1 for the zeros at 0 Hz and at z = -1 for those at infinity,
and the gain normalised to 1 at 1 kHz. The script prints the deviations that meters.h states, so that the two can be
compared.

Diagrams with flow_style.py (the layout check must pass); the plot in the style of the other figure scripts: Arial,
8 pt, legend and notes outside the axes, 600 dpi PNG and PDF with editable text.
Run:  python fig_meters.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "ui": ("Gateway and page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=1, legend_ncol=4)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def engine():
    d = Diagram(cols=6, rows=3, verdict="Chosen: the engine meters every frame of every channel and publishes one row "
                                         "per channel at each interval", verdict_kind="good", **GRID)
    d.block("adc", 0, 0, "Inputs", ["ADC channels"], role="hw")
    d.block("sums", 1, 0, "Interval sums", ["sum, squares,", "peak, maximum,", "minimum"], role="native")
    d.block("vals", 2, 0, "Interval values", ["rms, mean,", "ac rms, peak to", "peak, crest"], role="native")
    d.block("row", 4, 0, "Results row", ["one row per", "channel in the", "meters slot"], role="native")
    d.block("gw", 5, 0, "Gateway", ["decodes the rows,", "sends them to", "the page"], role="ui")
    chain(d, ["adc", "sums", "vals", "row", "gw"])
    d.block("wf", 1, 1, "A and C filters", ["biquads by the", "bilinear", "transform"], role="native")
    d.block("tw", 2, 1, "Time weighting", ["Fast and Slow", "mean squares"], role="native")
    d.block("leq", 3, 1, "Leq and maxima", ["sums since the", "reset, largest", "Fast level, holds"], role="native")
    chain(d, ["wf", "tw", "leq"])
    d.link("leq", "row", sa="r", sb="b")
    adc, wf = d.blocks["adc"], d.blocks["wf"]
    d.link("adc", "wf", sa="b", sb="l", via=[(adc.x + adc.w / 2, wf.y + wf.h / 2)])
    d.block("meas", 4, 2, "Readout", ["the gateway's", "spectrum and", "waveform figures"], role="ui")
    d.block("page", 5, 2, "Page panels", ["each one closed,", "set and moved", "on its own"], role="ui")
    d.link("meas", "page")
    d.link("gw", "page", sa="b", sb="t")
    return d


def gateway():
    d = Diagram(cols=4, rows=1, verdict="Limited: frames it misses leave gaps in Leq; only its own pages see "
                                         "the values", verdict_kind="limited",
                **{**GRID, "top_extra": 0.06})
    d.block("adc", 0, 0, "Inputs", ["ADC channels"], role="hw")
    d.block("ring", 1, 0, "Input ring", ["every frame, in", "the engine's", "shared memory"], role="native")
    d.block("gw", 2, 0, "Gateway meters", ["filters and sums", "in Python over", "each block read"], role="ui")
    d.block("page", 3, 0, "Page panels", ["the values of", "each interval"], role="ui")
    chain(d, ["adc", "ring", "gw", "page"])
    return d


def trace():
    d = Diagram(cols=4, rows=1, verdict="Rejected as a meter: only each trace's span is measured, most frames "
                                         "are not", verdict_kind="bad",
                **{**GRID, "top_extra": 0.06})
    d.block("adc", 0, 0, "Inputs", ["ADC channels"], role="hw")
    d.block("scope", 1, 0, "Scope trace", ["a span set for", "viewing, one", "per update"], role="native")
    d.block("fig", 2, 0, "Trace figures", ["rms, peak to", "peak of that", "span"], role="ui")
    d.block("page", 3, 0, "Page readout", ["the values of", "the trace shown"], role="ui")
    chain(d, ["adc", "scope", "fig", "page"])
    return d


# ---- the weighting filters --------------------------------------------------------------------------------------
F1, F2, F3, F4 = 20.598997, 107.65265, 737.86223, 12194.217


def _analytic_raw_db(kind, f):
    f2 = np.asarray(f, dtype=float) ** 2
    if kind == "A":
        r = F4 ** 2 * f2 ** 2 / ((f2 + F1 ** 2) * np.sqrt((f2 + F2 ** 2) * (f2 + F3 ** 2)) * (f2 + F4 ** 2))
    else:
        r = F4 ** 2 * f2 / ((f2 + F1 ** 2) * (f2 + F4 ** 2))
    return 20 * np.log10(r)


def analytic_db(kind, f):
    """The weighting of IEC 61672-1, Annex E, normalised to 0 dB at 1 kHz (the standard's A1000 and C1000)."""
    return _analytic_raw_db(kind, f) - _analytic_raw_db(kind, 1000.0)


def z_pole(fs, f, fw=0.0):
    a = 2 * np.pi * f
    c = 2 * fs if fw <= 0 else 2 * np.pi * fw / np.tan(np.pi * fw / fs)
    return (c - a) / (c + a)


def digital_db(kind, fs, f):
    p1, p4 = z_pole(fs, F1), z_pole(fs, F4, F4)
    if kind == "A":
        zeros, poles = [1, 1, 1, 1, -1, -1], [p1, p1, z_pole(fs, F2), z_pole(fs, F3), p4, p4]
    else:
        zeros, poles = [1, 1, -1, -1], [p1, p1, p4, p4]

    def h(fr):
        z = np.exp(1j * 2 * np.pi * np.asarray(fr, dtype=float) / fs)
        return np.prod([z - q for q in zeros], axis=0) / np.prod([z - p for p in poles], axis=0)

    return 20 * np.log10(np.abs(h(f)) / np.abs(h(1000.0)))


def weighting_figure():
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "axes.edgecolor": COLORS["axes"],
        "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
        "ytick.color": COLORS["axes"], "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": 8.0, "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.bbox": "tight", "savefig.facecolor": "white"})
    w, h, panel = 3.0, 2.6, 1.6
    fig = plt.figure(figsize=(2 * w + panel, h), constrained_layout=True)
    a1, a2, notes = fig.subplots(1, 3, width_ratios=[w, w, panel])
    notes.axis("off")
    f = np.logspace(1, np.log10(20000), 600)
    a1.plot(f, analytic_db("A", f), color=COLORS["primary"], linewidth=1.5, label="A, analytic")
    a1.plot(f, analytic_db("C", f), color=COLORS["warm_accent"], linewidth=1.5, label="C, analytic")
    f48 = f[f < 23900]
    a1.plot(f48, digital_db("A", 48000.0, f48), color=COLORS["primary"], linewidth=1.0, linestyle=(0, (4, 2)),
            label="A, filter at 48 kHz")
    a1.plot(f48, digital_db("C", 48000.0, f48), color=COLORS["warm_accent"], linewidth=1.0, linestyle=(0, (4, 2)),
            label="C, filter at 48 kHz")
    a1.set_xscale("log")
    a1.set_xlim(10, 20000)
    a1.set_ylim(-75, 5)
    a1.set_xlabel("Frequency (Hz)")
    a1.set_ylabel("Gain (dB)")
    a1.set_title("(a) the weightings", loc="left")
    # A and C deviate alike (within 0.01 dB): the deviation comes from the double pole near 12 kHz and the zeros at
    # z = -1, which the two share; one curve per sample rate, the A filter's.
    fh = np.logspace(3, np.log10(20000), 400)
    rates = {44100.0: COLORS["cool_accent"], 48000.0: COLORS["primary"], 96000.0: COLORS["purple_accent"]}
    for fs, col in rates.items():
        a2.plot(fh, digital_db("A", fs, fh) - analytic_db("A", fh), color=col, linewidth=1.5,
                label=f"sampled at {fs / 1000:g} kHz")
    a2.axhline(0, color=COLORS["annotation"], linewidth=0.6)
    a2.set_xscale("log")
    a2.set_xlim(1000, 20000)
    a2.set_ylim(-6, 1.5)
    a2.set_xlabel("Frequency (Hz)")
    a2.set_ylabel("Filter minus analytic (dB)")
    a2.set_title("(b) the filters' deviation", loc="left")
    h1, l1 = a1.get_legend_handles_labels()
    h2, l2 = a2.get_legend_handles_labels()
    leg = notes.legend(h1 + h2, ["(a) " + x for x in l1] + ["(b) " + x for x in l2], loc="upper left",
                       bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(["Both normalised to 0 dB", "at 1 kHz. (b): the A", "filter; the C filter's",
                              "deviation is the same", "within 0.01 dB"]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    fig.savefig(FIG / "framework_meters_weighting.png", dpi=600)
    fig.savefig(FIG / "framework_meters_weighting.pdf")
    plt.close(fig)


def report():
    """The deviations meters.h states, from this script's copy of the design."""
    for fs in (44100.0, 48000.0, 96000.0):
        fb = np.logspace(1, np.log10(12500), 400)
        for kind in ("A", "C"):
            dev = digital_db(kind, fs, fb) - analytic_db(kind, fb)
            at = {fr: float(digital_db(kind, fs, fr) - analytic_db(kind, fr)) for fr in (10000.0, 16000.0, 20000.0)}
            print(f"fs {fs:g}: {kind} worst |deviation| 10 Hz to 12.5 kHz {np.max(np.abs(dev)):.3f} dB; "
                  f"at 10 kHz {at[10000.0]:.2f}, 16 kHz {at[16000.0]:.2f}, 20 kHz {at[20000.0]:.2f} dB")
    for fr in (100.0, 1000.0, 16000.0):
        print(f"analytic at {fr:g} Hz: A {float(analytic_db('A', fr)):.3f} dB, C {float(analytic_db('C', fr)):.3f} dB")


DIAGRAMS = {"framework_meters_engine": engine, "framework_meters_gateway": gateway, "framework_meters_trace": trace}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    weighting_figure()
    print("saved framework_meters_weighting")
    report()
    print("total problems:", total)
