"""Figures of the impedance-analyser plan (impedance_plan.md).

  impedance_fixtures: the three fixtures drawn as circuits (series reference with two inputs to ground, differential
      inputs across the device and the reference, and a current-to-voltage converter).
  impedance_series_ref: flow of the fixture with a series reference resistor and two inputs to ground (chosen).
  impedance_differential: flow of the fixture read by two differential inputs (an option for balanced inputs).
  impedance_tia: flow of the fixture with a current-to-voltage converter on a small board (an option for high
      impedances).
  impedance_single: flow of a measurement with one input and the generator as the reference (rejected).
  impedance_software: flow of the app: the frequency response or the lock-in gives the ratio of the two inputs, the
      gateway turns it into the impedance and corrects it with the stored compensation (chosen).
  impedance_error: the relative error of |Z| from the inputs' noise and from a drift of the channels' gain ratio,
      against |Z|/R, for the series and the differential fixture (Eqs. of the plan's error section).

Diagrams with flow_style.py (the layout check must pass); the circuits with schemdraw; the plot in the style of the
other figure scripts: Arial, 8 pt, legend and notes outside the axes, 600 dpi PNG and PDF with editable text.
Run:  python fig_impedance.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import schemdraw  # noqa: E402
import schemdraw.elements as elm  # noqa: E402
from matplotlib.ticker import LogFormatterMathtext  # noqa: E402

import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "fixture": ("Fixture and device", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "native": ("Engine (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "ui": ("Gateway and page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Signal, samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["info"] = ("Reference, settings or stored data",) + flow_style.LINES["control"][1:]
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.02, cell_h=0.86, gap_x=0.30, gap_y=0.42, legend_rows=2, legend_ncol=3)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


# ---- flow diagrams, one per design ---------------------------------------------------------------------------------

def series_ref():
    d = Diagram(cols=6, rows=2, verdict="Chosen: any card with two inputs; R and Z in either order, the order chosen "
                                         "by |Z| against R", verdict_kind="good", **GRID)
    d.block("out", 0, 0, "Output", ["drives the", "fixture"], role="hw")
    d.block("r", 1, 0, "First part", ["R, or the device", "for a large |Z|"], role="fixture")
    d.block("z", 2, 0, "Second part", ["the other one,", "to ground"], role="fixture")
    d.block("in", 3, 0, "Two inputs", ["U1 at the output,", "U2 across the", "second part"], role="hw")
    d.block("fra", 4, 0, "Ratio", ["H = U2 / U1 from", "the response or", "the lock-in"], role="native")
    d.block("z2", 5, 0, "Impedance", ["R H / (1 - H)", "or R (1 - H) / H,", "then corrected"], role="ui")
    chain(d, ["out", "r", "z"])
    d.link("z", "in")
    chain(d, ["in", "fra", "z2"])
    d.block("cal", 5, 1, "Compensation", ["open, short and", "load, stored per", "frequency"], role="ui")
    d.link("cal", "z2", sa="t", sb="b", kind="info")
    return d


def differential():
    d = Diagram(cols=6, rows=2, verdict="Option for balanced inputs: no subtraction, but the inputs' common-mode "
                                         "rejection sets a floor", verdict_kind="limited", **GRID)
    d.block("out", 0, 0, "Output", ["drives the", "fixture"], role="hw")
    d.block("z", 1, 0, "Device Z", ["high side"], role="fixture")
    d.block("r", 2, 0, "Reference R", ["to ground"], role="fixture")
    d.block("in", 3, 0, "Two balanced", ["inputs: across Z", "and across R"], role="hw")
    d.block("fra", 4, 0, "Ratio", ["$V_Z$ over $V_R$"], role="native")
    d.block("z2", 5, 0, "Impedance", [r"$R\,V_Z / V_R$,", "then corrected"], role="ui")
    chain(d, ["out", "z", "r"])
    d.link("r", "in")
    chain(d, ["in", "fra", "z2"])
    d.block("cm", 3, 1, "Common mode", ["$V_R$ on the", "Z input, times", "1 / CMRR"], role="hw")
    d.link("cm", "in", sa="t", sb="b", kind="optional")
    d.block("cal", 5, 1, "Compensation", ["open, short", "and load"], role="ui")
    d.link("cal", "z2", sa="t", sb="b", kind="info")
    return d


def tia():
    d = Diagram(cols=6, rows=2, verdict="Option on a small board: the device's low side at a virtual ground, "
                                         "ranges by switching Rf", verdict_kind="limited", **GRID)
    d.block("out", 0, 0, "Output", ["drives the", "device"], role="hw")
    d.block("z", 1, 0, "Device Z", ["to the virtual", "ground"], role="fixture")
    d.block("tia", 2, 0, "Current to", ["voltage: op amp", "with Rf, switched"], role="fixture")
    d.block("in", 3, 0, "Two inputs", ["U1 at the output,", "U2 = -I Rf"], role="hw")
    d.block("fra", 4, 0, "Ratio", ["U2 over U1"], role="native")
    d.block("z2", 5, 0, "Impedance", ["-Rf U1 / U2,", "then corrected"], role="ui")
    chain(d, ["out", "z", "tia", "in", "fra", "z2"])
    d.block("cal", 5, 1, "Compensation", ["per range of Rf"], role="ui")
    d.link("cal", "z2", sa="t", sb="b", kind="info")
    o, i = d.blocks["out"], d.blocks["in"]
    y_low = o.y - 0.20
    d.link("out", "in", sa="b", sb="b", fa=0.5, fb=0.25, via=[(o.x + o.w / 2, y_low), (i.x + 0.25 * i.w, y_low)],
           label="U1, the drive itself", label_at=1)
    return d


def single():
    d = Diagram(cols=5, rows=1, verdict="Rejected: the drive is not measured, so the output's gain and impedance "
                                         "enter the result", verdict_kind="bad", **{**GRID, "bottom_extra": 0.42})
    d.block("gen", 0, 0, "Generated", ["sine, the", "reference"], role="native")
    d.block("out", 1, 0, "Output", ["gain and", "impedance", "not known"], role="hw")
    d.block("r", 2, 0, "Reference R", ["and device Z", "in series"], role="fixture")
    d.block("in", 3, 0, "One input", ["U2 across Z"], role="hw")
    d.block("z2", 4, 0, "Impedance", ["from U2 and", "the generated", "sine only"], role="ui")
    chain(d, ["gen", "out", "r", "in", "z2"])
    g, z = d.blocks["gen"], d.blocks["z2"]
    y_low = g.y - 0.20
    d.link("gen", "z2", sa="b", sb="b", via=[(g.x + g.w / 2, y_low), (z.x + z.w / 2, y_low)], kind="info",
           label="the generated waveform as the reference", label_at=1)
    return d


def software():
    d = Diagram(cols=6, rows=3, verdict="Chosen: the engine's frequency response and lock-in give the ratio; the "
                                         "gateway makes the impedance", verdict_kind="good", **GRID)
    d.block("in", 0, 0, "Two inputs", ["the fixture's", "U1 and U2"], role="hw")
    d.block("fra", 1, 0, "Stepped sine", ["two channels:", "H1 and", "coherence"], role="native")
    d.block("li", 1, 1, "Lock-in", ["two demodulators", "on one tone,", "one a ratio"], role="native")
    d.block("bb", 1, 2, "Broadband", ["sweep or noise", "with the input", "as reference"], role="native")
    d.block("zm", 2, 1, "Raw impedance", ["from the ratio", "and the fixture's", "formula"], role="ui")
    d.block("osl", 3, 1, "Correction", ["open, short and", "load standards,", "per frequency"], role="ui")
    d.block("rep", 4, 1, "Representations", ["|Z| and phase,", "R and X, L or C,", "D and Q"], role="ui")
    d.block("page", 5, 1, "Page", ["sweep plots,", "live readout,", "flags"], role="ui")
    d.block("store", 3, 2, "Stored", ["compensation", "with its fixture", "and settings"], role="ui")
    d.block("exp", 5, 2, "Files", ["ZMA, CSV,", "snapshots"], role="ui")
    d.link("in", "fra")
    i, li, bb = d.blocks["in"], d.blocks["li"], d.blocks["bb"]
    x_mid = i.x + i.w + 0.15
    d.link("in", "li", sa="b", sb="l", fa=0.30, via=[(i.x + 0.30 * i.w, li.y + li.h / 2)])
    d.link("in", "bb", sa="b", sb="l", fa=0.70, via=[(i.x + 0.70 * i.w, bb.y + bb.h / 2)], kind="optional")
    d.link("fra", "zm", sa="r", sb="t", fb=0.5)
    d.link("li", "zm")
    d.link("bb", "zm", sa="r", sb="b", fb=0.5, kind="optional")
    chain(d, ["zm", "osl", "rep", "page"])
    d.link("store", "osl", sa="t", sb="b", kind="info")
    d.link("rep", "exp", sa="b", sb="l", fa=0.5, kind="data")
    del x_mid
    return d


# ---- the four fixtures as circuits --------------------------------------------------------------------------------

def fixtures():
    """The four fixtures in one schemdraw drawing, so that they share one scale. Each input is an open terminal
    named after the voltage it reads."""
    schemdraw.config(fontsize=8, font="Arial", lw=1.0, unit=2.0)
    dw = schemdraw.Drawing(show=False)

    def title(x, text):
        dw.add(elm.Label().at((x, 5.2)).label(text, halign="left", valign="bottom"))

    def terminal(at, text, up=0.9):
        dw.add(elm.Line().at(at).up(up))
        dw.add(elm.Dot(open=True).label(text, loc="top"))

    # the titles first, all on one line (a label takes the direction of the element drawn before it)
    for x, text in ((-0.6, "(a) Reference first"), (6.4, "(b) Device first"),
                    (13.4, "(c) Balanced inputs across Z and R"), (19.4, "(d) Current to voltage")):
        title(x, text)

    # (b) the device first and R to ground (a shunt), U1 and U2 to ground
    x0 = 7.0
    src = dw.add(elm.SourceSin().at((x0, 0)).up())
    dw.add(elm.Line().at(src.end).up(1.0))
    dw.add(elm.Line().right(1.0))
    m1 = dw.add(elm.Dot())
    dw.add(elm.Resistor().right().label("Z"))
    m2 = dw.add(elm.Dot())
    dw.add(elm.Line().right(1.0))
    dw.add(elm.Resistor().down(3.0).label("R"))
    dw.add(elm.Ground())
    dw.add(elm.Ground().at(src.start))
    terminal(m1.center, "U1: input 1")
    terminal(m2.center, "U2: input 2")

    # (a) series reference resistor, U1 and U2 to ground
    src = dw.add(elm.SourceSin().at((0, 0)).up())
    dw.add(elm.Line().at(src.end).up(1.0))
    dw.add(elm.Line().right(1.0))
    n1 = dw.add(elm.Dot())
    dw.add(elm.Resistor().right().label("R"))
    n2 = dw.add(elm.Dot())
    dw.add(elm.Line().right(1.0))
    dw.add(elm.Resistor().down(3.0).label("Z"))
    dw.add(elm.Ground())
    dw.add(elm.Ground().at(src.start))
    terminal(n1.center, "U1: input 1")
    terminal(n2.center, "U2: input 2")

    # (c) device on the high side, reference to ground, each read by a balanced input
    x0 = 14.0
    src = dw.add(elm.SourceSin().at((x0, 0)).up())
    dw.add(elm.Ground().at(src.start))
    dw.add(elm.Line().at(src.end).up(2.0))
    dw.add(elm.Line().right(1.5))
    dw.add(elm.Dot())
    dw.add(elm.Resistor().down().label("Z", loc="bottom"))
    dw.add(elm.Dot())
    dw.add(elm.Resistor().down().label("R", loc="bottom"))
    dw.add(elm.Ground())
    dw.add(elm.Gap().at((x0 + 2.4, 4.0)).down().label(("+", "$V_Z$", "-"), loc="bottom"))
    dw.add(elm.Gap().at((x0 + 2.4, 2.0)).down().label(("+", "$V_R$", "-"), loc="bottom"))
    dw.add(elm.Label().at((x0 + 3.1, 3.0)).label("input 1", halign="left"))
    dw.add(elm.Label().at((x0 + 3.1, 1.0)).label("input 2", halign="left"))

    # (d) device into the virtual ground of a current-to-voltage converter
    x0 = 20.0
    src = dw.add(elm.SourceSin().at((x0, 0)).up())
    dw.add(elm.Ground().at(src.start))
    dw.add(elm.Line().at(src.end).up(0.5))
    dw.add(elm.Line().right(0.8))
    u1 = dw.add(elm.Dot())
    dw.add(elm.Resistor().right().label("Z"))
    nm = dw.add(elm.Dot())
    dw.add(elm.Line().right(0.5))
    op = dw.add(elm.Opamp(leads=True).anchor("in1"))
    dw.add(elm.Line().at(op.in2).down(0.4))
    dw.add(elm.Ground())
    dw.add(elm.Line().at(op.out).right(0.5))
    u2 = dw.add(elm.Dot())
    dw.add(elm.Line().at(nm.center).up(1.6))
    dw.add(elm.Resistor().right().tox(u2.center[0]).label("Rf"))
    dw.add(elm.Line().down().toy(u2.center[1]))
    terminal(u1.center, "U1: input 1", up=0.9)
    dw.add(elm.Line().at(u2.center).right(0.6))
    dw.add(elm.Dot(open=True).label("U2: input 2", loc="right"))

    dw.save(str((FIG / "impedance_fixtures").with_suffix(".png")), dpi=600)
    dw.save(str((FIG / "impedance_fixtures").with_suffix(".pdf")))


# ---- the two modes in detail, with their parasitic elements ----------------------------------------------------------

GREY = "#6F6F6F"


def fixtures_detail():
    """Series mode (low impedances) and shunt mode (high impedances), each with the elements the calibration solves
    for drawn in grey: the output's resistance, input 2's impedance with its cable, the stray across the clips and the
    lead in series with the device. Both input probes sense at the clips."""
    schemdraw.config(fontsize=8, font="Arial", lw=1.0, unit=2.0)
    dw = schemdraw.Drawing(show=False)

    def title(x, text):
        dw.add(elm.Label().at((x, 6.4)).label(text, halign="left", valign="bottom"))

    def probe(at, text, up=1.0):
        dw.add(elm.Line().at(at).up(up))
        dw.add(elm.Dot(open=True).label(text, loc="top"))

    for x, text in ((-0.6, "(a) Series mode, for low impedances"), (10.4, "(b) Shunt mode, for high impedances")):
        title(x, text)

    # (a) output, R, then the device to ground; input 2 at the high clip
    src = dw.add(elm.SourceSin().at((0, 0)).up())
    dw.add(elm.Ground().at(src.start))
    dw.add(elm.Line().at(src.end).up(1.0))
    dw.add(elm.Resistor().right(2.0).color(GREY).label("$R_\\mathrm{out}$", color=GREY))
    a = dw.add(elm.Dot())
    dw.add(elm.Resistor().right().label("$R$"))
    b = dw.add(elm.Dot())
    dw.add(elm.Line().right(2.2))
    cp = dw.add(elm.Dot(open=True).label("clip +", loc="top"))
    dw.add(elm.RBox().down(2.4).label("$Z$", loc="bottom"))
    cm = dw.add(elm.Dot(open=True).label("clip -", loc="left"))
    dw.add(elm.Resistor().down(1.2).color(GREY).label("$Z_L$", loc="bottom", color=GREY))
    dw.add(elm.Ground())
    # the stray across the clips, dashed
    dw.add(elm.Line().at(cp.center).right(1.4).color(GREY).linestyle("--"))
    dw.add(elm.Capacitor().down(2.4).color(GREY).linestyle("--").label("$C_p$", loc="bottom", color=GREY))
    dw.add(elm.Line().left(1.4).color(GREY).linestyle("--"))
    # input 2 with its cable, from the high clip's node to ground
    dw.add(elm.Line().at(b.center).down(0.6).color(GREY))
    dw.add(elm.RBox().down(2.4).color(GREY).label("$Z_\\mathrm{in2}$", loc="top", color=GREY))
    dw.add(elm.Ground())
    probe(a.center, "input 1: $U_1$")
    probe(b.center, "input 2: $U_2$")

    # (b) output, then the device, then R to ground; input 1 at the high clip, input 2 at the low clip
    x0 = 11.0
    src = dw.add(elm.SourceSin().at((x0, 0)).up())
    dw.add(elm.Ground().at(src.start))
    dw.add(elm.Line().at(src.end).up(1.0))
    dw.add(elm.Resistor().right(2.0).color(GREY).label("$R_\\mathrm{out}$", color=GREY))
    a = dw.add(elm.Dot())
    dw.add(elm.Line().right(0.6))
    cp = dw.add(elm.Dot(open=True).label("clip +", loc="bottom"))
    dw.add(elm.RBox().right(2.4).label("$Z$", loc="bottom"))
    cm = dw.add(elm.Dot(open=True).label("clip -", loc="bottom"))
    dw.add(elm.Resistor().right(1.4).color(GREY).label("$Z_L$", color=GREY))
    b = dw.add(elm.Dot())
    dw.add(elm.Resistor().down(3.0).label("$R$"))
    dw.add(elm.Ground())
    # the stray across the clips, above the device, dashed
    dw.add(elm.Line().at(cp.center).up(1.3).color(GREY).linestyle("--"))
    dw.add(elm.Capacitor().right(2.4).color(GREY).linestyle("--").label("$C_p$", color=GREY))
    dw.add(elm.Line().down(1.3).color(GREY).linestyle("--"))
    # input 2 with its cable, beside R
    dw.add(elm.Line().at(b.center).right(1.6).color(GREY))
    dw.add(elm.RBox().down(3.0).color(GREY).label("$Z_\\mathrm{in2}$", loc="bottom", color=GREY))
    dw.add(elm.Ground())
    probe(a.center, "input 1: $U_1$", up=1.9)
    probe(b.center, "input 2: $U_2$", up=1.9)

    dw.save(str((FIG / "impedance_modes").with_suffix(".png")), dpi=600)
    dw.save(str((FIG / "impedance_modes").with_suffix(".pdf")))


# ---- the calibration designs as flow diagrams --------------------------------------------------------------------------

def cal_sequence():
    d = Diagram(cols=6, rows=2, verdict="Chosen: thru, then open, short and load; each step yields one parameter, "
                                         "and together they correct exactly", verdict_kind="good", **GRID)
    d.block("thru", 0, 0, "Thru", ["both probes on", "one node:", "gain ratio g"], role="fixture")
    d.block("open", 1, 0, "Open", ["clips open:", "the shunt", "admittance"], role="fixture")
    d.block("short", 2, 0, "Short", ["clips shorted:", "the series", "lead $Z_L$"], role="fixture")
    d.block("load", 3, 0, "Load", ["$R_\\mathrm{std}$ at the", "clips: the", "reference $R'$"], role="fixture")
    d.block("dev", 4, 0, "Device", ["H, then Z", "by the mode's", "formula"], role="ui")
    d.block("page", 5, 0, "Result", ["Z per", "frequency,", "with flags"], role="ui")
    chain(d, ["thru", "open", "short", "load", "dev", "page"])
    d.block("store", 2, 1, "Stored", ["with interface,", "inputs, rate,", "mode, R, leads"], role="ui")
    d.link("store", "dev", sa="r", sb="b", kind="info")
    return d


def cal_limp():
    d = Diagram(cols=5, rows=1, verdict="Limited: LIMP's one open step corrects the gain ratio and input 2's impedance, "
                                         "not the leads or the strays", verdict_kind="limited", **GRID)
    d.block("rin", 0, 0, "Entered", ["R in parallel", "with the input's", "resistance"], role="ui")
    d.block("open", 1, 0, "Open", ["device removed:", "$g\\,Z_\\mathrm{in}/(R + Z_\\mathrm{in})$", "in one factor"], role="fixture")
    d.block("dev", 2, 0, "Device", ["U2 over U1,", "divided by the", "open's ratio"], role="ui")
    d.block("z", 3, 0, "Impedance", ["exact without", "leads or strays"], role="ui")
    d.block("cable", 4, 0, "Cable", ["R and L entered", "by hand and", "subtracted"], role="ui")
    chain(d, ["rin", "open", "dev", "z"])
    d.link("cable", "z", sa="l", sb="r", kind="info")
    return d


def cal_none():
    d = Diagram(cols=4, rows=1, verdict="Rejected: no calibration; the channels' mismatch alone gives errors of per cents "
                                         "away from |Z| = R", verdict_kind="bad", **GRID)
    d.block("r", 0, 0, "Nominal R", ["from the", "resistor's label"], role="ui")
    d.block("h", 1, 0, "Raw ratio", ["U2 over U1,", "channels taken", "as equal"], role="native")
    d.block("z", 2, 0, "Impedance", ["by the mode's", "formula only"], role="ui")
    d.block("err", 3, 0, "Errors kept", ["mismatch, input", "loading, leads,", "strays, crosstalk"], role="ui")
    chain(d, ["r", "h", "z", "err"])
    return d


# ---- error of |Z| against |Z|/R --------------------------------------------------------------------------------------

def rel_noise_ref_first(x, rho):
    """Noise, reference first: sigma_Z/|Z| = rho sqrt(1 + (x/(1+x))^2) (1+x)^2 / x for a real Z = x R."""
    return rho * np.sqrt(1 + (x / (1 + x)) ** 2) * (1 + x) ** 2 / x


def rel_noise_device_first(x, rho):
    """Noise, device first: sigma_Z/|Z| = rho sqrt(1 + (1/(1+x))^2) (1+x)^2 / x."""
    return rho * np.sqrt(1 + (1 / (1 + x)) ** 2) * (1 + x) ** 2 / x


def rel_noise_diff(x, rho):
    """Noise, balanced inputs: sigma_Z/|Z| = rho (1 + x) sqrt(1 + x^2) / x."""
    return rho * (1 + x) * np.sqrt(1 + x ** 2) / x


def error_plot():
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "axes.edgecolor": COLORS["axes"],
        "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"], "xtick.color": COLORS["axes"],
        "ytick.color": COLORS["axes"], "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"],
        "font.size": 8.0, "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0,
        "ytick.labelsize": 8.0, "legend.fontsize": 8.0, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
    })
    # inputs (the plan's error section): line-input noise density at the lowest gain, the default dwell's equivalent
    # bandwidth, a drive of 1 V rms, and a drift of the channels' gain ratio of 1e-4 after the compensation (a case)
    e_n, b_eq, u1, drift = 208e-9, 6.25, 1.0, 1e-4
    rho = e_n * np.sqrt(b_eq) / u1
    x = np.logspace(-4, 4, 400)
    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")
    ax.loglog(x, rel_noise_ref_first(x, rho), color=COLORS["primary"], lw=1.5, label="Noise, reference first")
    ax.loglog(x, rel_noise_device_first(x, rho), color=COLORS["warm_accent"], lw=1.5, label="Noise, device first")
    ax.loglog(x, drift * (1 + x), color=COLORS["primary"], lw=1.5, ls=(0, (5, 2)), label="Drift, reference first")
    ax.loglog(x, drift * (1 + 1 / x), color=COLORS["warm_accent"], lw=1.5, ls=(0, (5, 2)),
              label="Drift, device first")
    ax.loglog(x, drift * np.ones_like(x), color=COLORS["cool_accent"], lw=1.5, ls=(0, (5, 2)),
              label="Drift, balanced inputs")
    ax.set_xlabel(r"Impedance over reference, $|Z|/R$")
    ax.set_ylabel(r"Relative error of $|Z|$")
    ax.set_xlim(1e-4, 1e4)
    ax.set_ylim(1e-7, 1e0)
    ax.xaxis.set_major_formatter(LogFormatterMathtext())
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    lines = [r"Real $Z$; drive $|U_1| = 1$ V rms",
             r"Input noise 208 nV/$\sqrt{\mathrm{Hz}}$",
             "Dwell 240 ms: 6.25 Hz",
             r"$\rho = 5.2 \times 10^{-7}$",
             r"Drift of the gain ratio",
             r"$\delta = 10^{-4}$ after the",
             "compensation: a case,",
             "not measured"]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    fig.savefig((FIG / "impedance_error").with_suffix(".png"), dpi=600)
    fig.savefig((FIG / "impedance_error").with_suffix(".pdf"))
    plt.close(fig)
    return rho


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    for name, build in [("impedance_series_ref", series_ref), ("impedance_differential", differential),
                        ("impedance_tia", tia), ("impedance_single", single), ("impedance_software", software),
                        ("impedance_cal_sequence", cal_sequence), ("impedance_cal_limp", cal_limp),
                        ("impedance_cal_none", cal_none)]:
        print(name)
        build().save(FIG / name)
    fixtures()
    fixtures_detail()
    rho = error_plot()
    for x in (1e-3, 1e-2, 1.0, 1e2, 1e3):
        print(f"x = {x:g}: reference first {rel_noise_ref_first(x, rho):.3g}, device first "
              f"{rel_noise_device_first(x, rho):.3g}, balanced {rel_noise_diff(x, rho):.3g}")
    print(f"rho = {rho:.3g}")
