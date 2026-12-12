"""Figures of the section on radio reception below about 100 kHz, an idea kept for later (framework_plan.md).
  framework_radio_direct: direct sampling, the route that fits the program as built: an antenna and its protection
      and preselector outside the program, the interface's input and converter, then the input filter and the readers
      the program already has; the zoom spectrum and a log of band power over hours are not built.
  framework_radio_downconvert: downconversion, for stations above the converter's passband: a quadrature mixer and a
      local oscillator outside the program put the station into the audio band on two inputs; a complex spectrum from
      the two channels is not built.
The numbers of the section's equations are printed: the lowest sample rate for each station by Eq. (120), the
intermediate frequency of a downconverter by Eq. (121), the antenna capacitance that keeps a station above the input's
corner by Eq. (122), and the clock stability of a long coherent reception by Eq. (123), checked against the values
its source states.
Diagrams with flow_style.py (the layout check must pass).
Run:  python fig_radio_routes.py
"""
import math
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "ant": ("Antenna and front end, outside the program", COLORS["brown_accent"],
            _tint(COLORS["brown_accent"], 0.86), "-"),
    "hw": ("Audio interface", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Built in the program", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "new": ("Not built", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Signal or samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Local oscillator",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.30, gap_y=0.46, legend_rows=2, legend_ncol=2)


def chain(d, keys, **kw):
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, **kw)


def direct():
    d = Diagram(cols=6, rows=2, verdict="Direct sampling, the route that fits: the program as built behind an "
                                         "antenna's front end", verdict_kind="open", **GRID)
    d.block("ant", 0, 0, "Antenna", ["wire, loop", "or whip"], role="ant")
    d.block("pre", 1, 0, "Protection", ["diodes and an", "LC preselector"], role="ant")
    d.block("in", 2, 0, "Interface input", ["line or", "instrument", "input"], role="hw")
    d.block("adc", 3, 0, "Converter", ["decimation", "filter, fixed", "in the chip"], role="hw")
    d.block("flt", 4, 0, "Input filter", ["high-pass", "against hum,", "software"], role="native")
    d.block("spec", 5, 0, "Readers", ["spectrum,", "spectrogram,", "recorder"], role="native")
    chain(d, ["ant", "pre", "in", "adc", "flt", "spec"], kind="data")
    d.block("lock", 3, 1, "Lock-in", ["a carrier's", "amplitude and", "phase"], role="native")
    d.block("zoom", 4, 1, "Zoom spectrum", ["one station", "at fine", "resolution"], role="new")
    d.block("log", 5, 1, "Band power log", ["hours on disk,", "for the", "ionosphere"], role="new")
    d.link("adc", "lock", sa="b", sb="t", kind="data")
    d.link("flt", "zoom", sa="b", sb="t", kind="data")
    d.link("spec", "log", sa="b", sb="t", kind="data")
    return d


def downconvert():
    d = Diagram(cols=6, rows=2, verdict="Downconversion, for stations above the converter's band: a mixer outside "
                                         "and a complex spectrum not built", verdict_kind="limited", **GRID)
    d.block("ant", 0, 0, "Antenna", ["wire, loop", "or whip"], role="ant")
    d.block("mix", 1, 0, "Quadrature mixer", ["I and Q", "in the audio", "band"], role="ant")
    d.block("in", 2, 0, "Two inputs", ["I on one", "channel, Q on", "the other"], role="hw")
    d.block("adc", 3, 0, "Converter", ["decimation", "filter, fixed", "in the chip"], role="hw")
    d.block("cpx", 4, 0, "I/Q spectrum", ["complex, both", "sides of the", "oscillator"], role="new")
    d.block("spec", 5, 0, "Readers", ["spectrum,", "spectrogram,", "recorder"], role="native")
    chain(d, ["ant", "mix", "in", "adc", "cpx", "spec"], kind="data")
    d.block("lo", 1, 1, "Local oscillator", ["crystal near", "the station,", "divided"], role="ant")
    d.link("lo", "mix", sa="t", sb="b", kind="control")
    return d


DIAGRAMS = {
    "framework_radio_direct": direct,
    "framework_radio_downconvert": downconvert,
}


def numbers():
    alpha = 0.47  # CS5381 decimation filter, within 0.1 dB up to 0.47 fs at 48 kHz [S4, p. 7]
    print("Eq. (120): f_max = alpha fs, alpha =", alpha)
    for fs in (44_100, 48_000, 96_000, 192_000):
        print(f"  fs = {fs / 1000:6.1f} kHz: f_max = {alpha * fs / 1000:6.2f} kHz")
    print("Lowest sample rate fs_min = f / alpha:")
    for name, f in (("SAQ", 17_200), ("NPM", 21_400), ("NAA", 24_000), ("NLK", 24_800), ("NML", 25_200), ("MSF and WWVB", 60_000),
                    ("DCF77", 77_500)):
        need = f / alpha
        rate = next(r for r in (44_100, 48_000, 96_000, 192_000) if r >= need)
        print(f"  {name:13s} {f / 1000:5.1f} kHz: fs_min = {need / 1000:6.1f} kHz, lowest common rate {rate / 1000:.1f} kHz")
    f_rf, f_lo = 137.781e3, 10e6 / 64
    print(f"Eq. (121): f_IF = f_RF - f_LO = {f_rf / 1e3:.3f} - {f_lo / 1e3:.3f} = {(f_rf - f_lo) / 1e3:.3f} kHz")
    f_st = 24e3
    for name, r_in in (("line input", 60e3), ("instrument input", 1e6)):  # Table 46, [S1, p. 43]
        c_min = 1.0 / (2.0 * math.pi * r_in * f_st)
        print(f"Eq. (122): corner at {f_st / 1e3:.0f} kHz on the {name} ({r_in / 1e3:.0f} kOhm) for "
              f"C_a = 1 / (2 pi R_in f) = {c_min * 1e12:.1f} pF")
    dphi, T, f0 = 15.0, 24_320.0, 8822.0
    df = dphi / (360.0 * T)
    print(f"Eq. (123): df = dphi / (360 T) = {dphi} / (360 x {T:.0f}) = {df * 1e6:.3f} uHz; "
          f"df / f0 = {df / f0:.3e} (source: 1.7 uHz, 194e-12)")


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    numbers()
    print("total problems:", total)
