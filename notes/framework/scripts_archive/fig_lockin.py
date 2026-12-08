"""Figures of the lock-in design (framework_plan.md, the lock-in section).

  framework_lockin_bank: the demodulator bank, with its input choices and reference sources (chosen).
  framework_lockin_pll: the phase-locked loop that follows an external reference (chosen).
  framework_lockin_direct: multiplying by the recorded reference waveform and its 90-degree copy (rejected).
  framework_lockin_filters: the step response and the attenuation of the 2f component for one to four poles.

Diagrams with flow_style.py (the layout check must pass); the plot in the style of the other figure scripts: Arial,
8 pt, legend and notes outside the axes, 600 dpi PNG and PDF with editable text.
Run:  python fig_lockin.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy import special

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
flow_style.LINES["info"] = ("Reference phase or settings",) + flow_style.LINES["control"][1:]
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=2, legend_ncol=3)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def bank():
    d = Diagram(cols=6, rows=3, verdict="Chosen: one bank of demodulators; each takes one input or a difference and a "
                                         "reference from the generator, an oscillator or a PLL", verdict_kind="good",
                **GRID)
    d.block("adc", 0, 0, "Inputs", ["ADC channels"], role="hw")
    d.block("inp", 1, 0, "Input", ["one channel,", "or one minus", "another"], role="native")
    d.block("mix", 2, 0, "Mixer", ["times the", "reference", "phasor"], role="native")
    d.block("lp", 3, 0, "Low-pass", ["poles and time", "constant, or", "whole periods"], role="native")
    d.block("dec", 4, 0, "Decimate", ["output rate;", "X, Y, R,", "phase"], role="native")
    d.block("res", 5, 0, "Results", ["lock-in stream,", "snapshot"], role="native")
    chain(d, ["adc", "inp", "mix", "lp", "dec", "res"])
    d.block("osc", 1, 1, "Oscillator", ["fixed frequency,", "64-bit phase"], role="native")
    d.block("ref", 2, 1, "Reference", ["harmonic,", "phase offset"], role="native")
    d.block("pll", 3, 1, "PLL", ["locked to a", "reference input"], role="native")
    d.block("ratio", 4, 1, "Ratio", ["to a second", "demodulator"], role="native")
    d.block("page", 5, 2, "Page", ["through the", "gateway"], role="ui")
    d.block("gen", 2, 2, "Generator tone", ["phase at the", "input index", "minus the offset"], role="native")
    d.link("osc", "ref", kind="info")
    d.link("pll", "ref", sa="l", sb="r", kind="info")
    d.link("gen", "ref", sa="t", sb="b", kind="info")
    d.link("ref", "mix", sa="t", sb="b", kind="info")
    d.link("dec", "ratio", sa="b", sb="t", kind="optional")
    d.link("ratio", "res", sa="r", sb="b", fb=0.3, kind="optional")
    d.link("res", "page", sa="b", sb="t", fa=0.7, fb=0.7)
    adc, pll = d.blocks["adc"], d.blocks["pll"]
    y_mid = pll.y - 0.20
    d.link("adc", "pll", sa="b", sb="b", via=[(adc.x + adc.w / 2, y_mid), (pll.x + pll.w / 2, y_mid)],
           label="reference input", label_at=1)
    return d


def pll():
    d = Diagram(cols=5, rows=2, verdict="Chosen for an external reference: the oscillator follows the input, so its "
                                         "phase and harmonics are clean", verdict_kind="good", **GRID)
    d.block("in", 0, 0, "Reference input", ["a channel", "carrying the", "reference"], role="hw")
    d.block("pd", 1, 0, "Phase detector", ["times the", "oscillator phasor,", "filtered, angle"], role="native")
    d.block("lf", 2, 0, "Loop filter", ["proportional", "plus integral"], role="native")
    d.block("osc", 3, 0, "Oscillator", ["64-bit phase,", "frequency set", "by the loop"], role="native")
    d.block("dem", 4, 0, "Demodulators", ["phase times", "the harmonic"], role="native")
    chain(d, ["in", "pd", "lf", "osc"])
    d.link("osc", "dem", kind="info")
    osc, pd = d.blocks["osc"], d.blocks["pd"]
    y_low = osc.y - 0.20
    d.link("osc", "pd", sa="b", sb="b", fa=0.3, fb=0.3, kind="info",
           via=[(osc.x + 0.3 * osc.w, y_low), (pd.x + 0.3 * pd.w, y_low)], label="phase", label_at=1)
    d.block("lock", 1, 1, "Lock detector", ["amplitude and", "phase error"], role="native", dy=-0.10)
    d.block("start", 3, 1, "First frequency", ["from the input's", "zero crossings"], role="native", dy=-0.10)
    d.link("pd", "lock", sa="b", sb="t", fa=0.7, kind="info")
    d.link("start", "osc", sa="t", sb="b", fb=0.7, kind="info")
    return d


def direct():
    d = Diagram(cols=4, rows=2, verdict="Rejected: harmonics of the reference leak in; the copy needs a long filter",
                verdict_kind="bad", **{**GRID, "top_extra": 0.32})
    d.block("in", 0, 0, "Reference input", ["the recorded", "waveform"], role="hw")
    d.block("hil", 1, 0, "Hilbert filter", ["90-degree copy;", "long FIR,", "its delay"], role="native")
    d.block("mix", 2, 0, "Mixer", ["signal times", "the reference", "and its copy"], role="native")
    d.block("lp", 3, 0, "Low-pass", ["X and Y"], role="native")
    chain(d, ["in", "hil", "mix", "lp"])
    d.block("sig", 2, 1, "Signal input", ["the channel", "measured"], role="hw")
    d.link("sig", "mix", sa="t", sb="b")
    i, m = d.blocks["in"], d.blocks["mix"]
    y_top = i.y + i.h + 0.16
    d.link("in", "mix", sa="t", sb="t", via=[(i.x + i.w / 2, y_top), (m.x + m.w / 2, y_top)],
           label="the waveform itself", label_at=1)
    return d


def filters():
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "axes.edgecolor": COLORS["axes"],
        "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
        "ytick.color": COLORS["axes"], "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": 8.0, "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.bbox": "tight", "savefig.facecolor": "white"})
    cols = [COLORS["primary"], COLORS["warm_accent"], COLORS["cool_accent"], COLORS["purple_accent"]]
    w, h, panel = 3.0, 2.6, 1.8
    fig = plt.figure(figsize=(2 * w + panel, h), constrained_layout=True)
    a1, a2, notes = fig.subplots(1, 3, width_ratios=[w, w, panel])
    notes.axis("off")
    x = np.linspace(0, 16, 800)
    ft = np.logspace(-1, 3, 400)  # 2 f tau
    for n, c in zip(range(1, 5), cols):
        a1.plot(x, special.gammainc(n, x), color=c, linewidth=1.5, label=f"{n} pole{'s' if n > 1 else ''}")
        a2.plot(ft, -10 * n * np.log10(1 + (2 * np.pi * ft) ** 2), color=c, linewidth=1.5)
    a1.axhline(0.99, color=COLORS["annotation"], linewidth=0.8, linestyle=(0, (5, 2)))
    a1.set_xlabel(r"Time after a step, $t/\tau$")
    a1.set_ylabel("Fraction of the step")
    a1.set_xlim(0, 16)
    a1.set_ylim(0, 1.05)
    a1.set_title("(a) step response", loc="left")
    a2.set_xscale("log")
    a2.set_xlabel(r"$2 f_r \tau$")
    a2.set_ylabel(r"Attenuation of the $2f_r$ term (dB)")
    a2.set_xlim(0.1, 1000)
    a2.set_ylim(-200, 5)
    a2.set_title(r"(b) the $2f_r$ term", loc="left")
    leg = notes.legend(*a1.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    notes.annotate("\n".join(["Cascaded first-order sections", r"of time constant $\tau$",
                              "(a) dashed: 99 % of the step", r"(b) $f_r$: reference frequency"]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    fig.savefig(FIG / "framework_lockin_filters.png", dpi=600)
    fig.savefig(FIG / "framework_lockin_filters.pdf")
    plt.close(fig)


DIAGRAMS = {"framework_lockin_bank": bank, "framework_lockin_pll": pll, "framework_lockin_direct": direct}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    filters()
    print("saved framework_lockin_filters")
    print("total problems:", total)
