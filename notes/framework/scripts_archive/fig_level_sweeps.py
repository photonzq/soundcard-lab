"""Figures and numbers of the level sweeps of more quantities (framework_plan.md, the section on level sweeps of more
quantities).

  framework_levels_curves: one modelled device, y = g x - c x^3 with white noise at its output, swept in level:
      (a) the received level of the fundamental against the generator's level, with the straight line of the small-
      signal gain and the 1 dB compression point; (b) THD+N, the third harmonic and the twin-tone third-order IMD
      against the generator's level (for the twin tone, the peak of the two tones together). Each level is measured on
      0.5 s at 48 kHz by the program's own functions: levelsweep.measure_point for the single tone and
      measure.intermod for the twin tone, both on the 7-term Blackman-Harris spectrum of levelsweep.power_spectrum.
  framework_levels_gateway: the gateway steps the level, waits a set settling time and measures each block (chosen).
  framework_levels_schedule: the engine plays a schedule of levels, the gateway measures each block as it arrives
      (open).
  framework_levels_lockin: the lock-in's demodulators read the fundamental and harmonics at each level (limited).
  framework_levels_page: the page steps the generator and reads the meters (rejected).

The numbers of the section's equations are printed: the compression point and the intercept point of the model, the
dynamic range of a noise floor, the power into a load and the time of a sweep for each design.

Diagrams with flow_style.py (the layout check must pass); the plot in the style of the other figure scripts: Arial,
8 pt, legend outside the axes, 600 dpi PNG and PDF with editable text.
Run:  python fig_level_sweeps.py
"""
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
sys.path.insert(0, str(HERE.parents[2] / "frontend"))
from scm_client import levelsweep as LS  # noqa: E402
from scm_client import measure  # noqa: E402

import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

# ---- the modelled device --------------------------------------------------------------------------------------------
FS = 48000
DWELL = 0.5
G, C = 0.5, 0.2          # y = G x - C x^3
SIGMA = 3e-6             # white noise at the device's output, FS rms
F0 = 1000.0              # the single tone
F1, F2 = 13000.0, 14000.0  # the twin tone (CCIF for systems limited to 15 kHz)
BAND = (20.0, 20000.0)
LEVELS = np.arange(-60.0, 0.0 + 1e-9, 2.0)
RNG = np.random.default_rng(1)


def device(x):
    return G * x - C * x ** 3 + SIGMA * RNG.standard_normal(len(x))


def single(level_dbfs):
    n = np.arange(int(DWELL * FS))
    a = 10.0 ** (level_dbfs / 20.0)
    y = device(a * np.sin(2 * np.pi * F0 * n / FS))
    return LS.measure_point(y, FS, F0, *BAND)


def twin(level_dbfs):
    """Two tones of equal amplitude whose peaks add to the generator's level."""
    n = np.arange(int(DWELL * FS))
    a = 0.5 * 10.0 ** (level_dbfs / 20.0)
    x = a * (np.sin(2 * np.pi * F1 * n / FS) + np.sin(2 * np.pi * F2 * n / FS))
    p, enbw = LS.power_spectrum(device(x))
    return measure.intermod(p, FS, len(n), enbw, LS.LOBE, *BAND)


def numbers():
    a1 = math.sqrt(4 * G / (3 * C) * (1 - 10 ** (-1 / 20)))
    a_ip3 = math.sqrt(4 * G / (3 * C))
    print(f"Eq. (101): A_1dB = sqrt(4 g / 3 c (1 - 10^-0.05)) = {a1:.4f} FS = {20 * math.log10(a1):.2f} dBFS; "
          f"received {G * a1 - 0.75 * C * a1 ** 3:.4f} FS = {20 * math.log10(G * a1 - 0.75 * C * a1 ** 3):.2f} dBFS")
    print(f"Eq. (103): a_IP3 = sqrt(4 g / 3 c) = {a_ip3:.4f} FS per tone = {20 * math.log10(a_ip3):.2f} dBFS; "
          f"A_1dB / a_IP3 = {20 * math.log10(a1 / a_ip3):.2f} dB")
    small = -40.0
    a = 10 ** (small / 20)
    hd3 = (C * a * a / 4) / (G - 0.75 * C * a * a)
    imd3 = (0.75 * C * a * a) / (G - 2.25 * C * a * a)
    print(f"Eq. (102) at a = {a:g} FS per tone: IMD3 / HD3 = {20 * math.log10(imd3 / hd3):.3f} dB (3x is 9.542 dB)")
    pn = SIGMA ** 2 * (BAND[1] - BAND[0]) / (FS / 2)
    for g in (1.0, G):
        print(f"Eq. (104): g = {g}: P_N = {pn:.4e} FS^2, DR = 10 log10(g^2 / 2 P_N) = "
              f"{10 * math.log10(g * g / (2 * pn)):.2f} dB")
    for k, r in ((1.0, 8.0), (1.0, 4.0), (2.0, 8.0)):
        print(f"Eq. (105): K_out = {k} V/FS into {r} ohm: 0 dBFS gives {k * k / (2 * r) * 1e3:.2f} mW")
    n, lat, tr, tdev, tcmd = 31, 0.150, 0.010, 0.020, 0.040
    for dw in (0.5, 0.1):
        now = n * (tcmd + 0.300 + dw)
        gw = n * (tcmd + lat + tr + tdev + dw)
        sched = lat + n * (tr + tdev + dw)
        print(f"Eq. (106), N = {n}, dwell {dw} s: settle 300 ms as now {now:.1f} s; gateway with Delta {gw:.1f} s; "
              f"schedule {sched:.1f} s")
    return a1


def curves_figure(a1):
    flow_style.configure()
    rows = []
    for lv in LEVELS:
        m, t = single(lv), twin(lv)
        hd3 = next((h["dbc"] for h in m["harmonics"] if h["n"] == 3), None) if m else None
        d3 = 20 * math.log10(t["d3_pct"] / 100.0) if t and t.get("d3_pct") else None  # CCIF d3 (measure.intermod)
        rows.append((lv, m["level_dbfs"] if m else None, m["thdn_db"] if m else None, hd3, d3))
        if lv in (-60.0, -40.0, -20.0, 0.0):
            print(f"  {lv:6.1f} dBFS: received {rows[-1][1]}, THD+N {rows[-1][2]}, HD3 {rows[-1][3]}, IMD d3 {d3}")
    lv = np.array([r[0] for r in rows])
    rec = np.array([np.nan if r[1] is None else r[1] for r in rows])
    thdn = np.array([np.nan if r[2] is None else r[2] for r in rows])
    hd3 = np.array([np.nan if r[3] is None else r[3] for r in rows])
    d3 = np.array([np.nan if r[4] is None else r[4] for r in rows])

    fig = plt.figure(figsize=(7.0, 2.9), constrained_layout=True)
    ax1, ax2, notes = fig.subplots(1, 3, width_ratios=[3.0, 3.0, 1.9])
    notes.axis("off")
    ax1.plot(lv, 20 * np.log10(G) + lv, color=COLORS["neutral"], lw=1.0, ls=(0, (5, 2)),
             label="Small-signal gain, extended")
    ax1.plot(lv, rec, "o-", ms=2.5, color=COLORS["primary"], lw=1.5, label="Received fundamental")
    l1 = 20 * math.log10(a1)
    ax1.axvline(l1, color=COLORS["annotation"], lw=1.0, ls=(0, (1.5, 1.5)), label="1 dB compression, Eq. (101)")
    ax1.set_xlabel("Generator level (dBFS peak)")
    ax1.set_ylabel("Received level (dBFS)")
    ax1.set_xlim(-60, 0)
    ax1.text(0.03, 0.95, "(a)", transform=ax1.transAxes, va="top")
    ax2.plot(lv, thdn, "D-", ms=2.5, color=COLORS["purple_accent"], lw=1.5, label="THD+N, single tone")
    ax2.plot(lv, hd3, "s-", ms=2.5, color=COLORS["warm_accent"], lw=1.5, label="Third harmonic")
    ax2.plot(lv, d3, "^-", ms=2.5, color=COLORS["cool_accent"], lw=1.5, label="Twin-tone IMD $d_3$")
    ax2.set_xlabel("Generator level (dBFS peak)")
    ax2.set_ylabel("Relative to the fundamental (dB)")
    ax2.set_xlim(-60, 0)
    ax2.text(0.03, 0.95, "(b)", transform=ax2.transAxes, va="top")
    h1, l1s = ax1.get_legend_handles_labels()
    h2, l2s = ax2.get_legend_handles_labels()
    leg = notes.legend(h1 + h2, l1s + l2s, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    notes.annotate("\n".join([r"Device: $y = 0.5\,x - 0.2\,x^3$", r"noise $3 \times 10^{-6}$ FS rms",
                              "0.5 s per level at 48 kHz", "single tone 1 kHz;", "twin tone 13 and 14 kHz"]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"framework_levels_curves.{ext}", dpi=600)
    plt.close(fig)


# ---- the designs ----------------------------------------------------------------------------------------------------
flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface and device", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine as built", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "new": ("New or changed", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "ui": ("Gateway and page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Levels or settings",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.30, gap_y=0.46, legend_rows=2, legend_ncol=3)


def gateway():
    d = Diagram(cols=6, rows=2, verdict="Chosen: the gateway steps the level, waits a set settling time, "
                                         "and measures each block", verdict_kind="good", **GRID)
    d.block("page", 0, 0, "Level sweep", ["quantities, axis,", "stop rules"], role="ui")
    d.block("gw", 1, 0, "Gateway", ["one level at a", "time; a set", "settling time"], role="new")
    d.block("gen", 2, 0, "Generator", ["tone or", "twin tone"], role="native")
    d.block("dut", 3, 0, "Device", ["under test"], role="hw")
    d.block("ring", 4, 0, "Input ring", ["raw or", "filtered"], role="native")
    d.block("meas", 4, 1, "Measurement", ["spectrum, THD+N,", "harmonics, IMD,", "level"], role="new")
    d.link("page", "gw", kind="control")
    d.link("gw", "gen", kind="control")
    d.link("gen", "dut")
    d.link("dut", "ring")
    d.link("ring", "meas", sa="b", sb="t")
    d.link("meas", "gw", sa="l", sb="b", via=[(d.blocks["gw"].x + d.blocks["gw"].w / 2,
                                                d.blocks["meas"].y + d.blocks["meas"].h / 2)])
    d.block("res", 5, 0, "Results", ["curves, readings,", "CSV"], role="ui")
    d.link("ring", "res", kind="optional")
    return d


def schedule():
    d = Diagram(cols=6, rows=2, verdict="Open: one latency per sweep instead of per level, for a level per step "
                                         "in the engine", verdict_kind="open", **GRID)
    d.block("page", 0, 0, "Level sweep", ["quantities, axis,", "stop rules"], role="ui")
    d.block("gw", 1, 0, "Gateway", ["sends the", "schedule once"], role="ui")
    d.block("gen", 2, 0, "Generator", ["steps with a", "level each"], role="new")
    d.block("dut", 3, 0, "Device", ["under test"], role="hw")
    d.block("ring", 4, 0, "Input ring", ["ten seconds"], role="native")
    d.block("meas", 4, 1, "Measurement", ["each block as", "it arrives"], role="new")
    d.link("page", "gw", kind="control")
    d.link("gw", "gen", kind="control")
    d.link("gen", "dut")
    d.link("dut", "ring")
    d.link("ring", "meas", sa="b", sb="t")
    d.block("stop", 2, 1, "Stop rules", ["a cut of the", "schedule"], role="new")
    d.link("meas", "stop", sa="l", sb="r", kind="control")
    d.link("stop", "gen", sa="t", sb="b", kind="control")
    return d


def lockin():
    d = Diagram(cols=5, rows=2, verdict="Limited: fast, with the phase, but no noise and so no THD+N",
                verdict_kind="limited", **GRID)
    d.block("gw", 0, 0, "Gateway", ["steps the", "level"], role="ui")
    d.block("gen", 1, 0, "Generator", ["the tone"], role="native")
    d.block("dut", 2, 0, "Device", ["under test"], role="hw")
    d.block("li", 3, 0, "Lock-in", ["demodulators at", "f, 2f, 3f"], role="native")
    d.block("res", 4, 0, "Results", ["level, phase,", "harmonics"], role="ui")
    d.link("gw", "gen", kind="control")
    d.link("gen", "dut")
    d.link("dut", "li")
    d.link("li", "res")
    d.block("no", 3, 1, "Not measured", ["noise, so no", "THD+N; no IMD"], role="new")
    d.link("li", "no", sa="b", sb="t", kind="optional")
    return d


def page():
    d = Diagram(cols=5, rows=1, verdict="Rejected: the page's timing and the meters' averaging blur each level",
                verdict_kind="bad", **{**GRID, "top_extra": 0.06})
    d.block("page", 0, 0, "Page", ["steps the", "generator"], role="ui")
    d.block("gw", 1, 0, "Gateway", ["passes the", "commands"], role="ui")
    d.block("gen", 2, 0, "Generator", ["the tone"], role="native")
    d.block("dut", 3, 0, "Device", ["under test"], role="hw")
    d.block("met", 4, 0, "Meters", ["read when the", "page polls"], role="native")
    for a, b in (("page", "gw"), ("gw", "gen")):
        d.link(a, b, kind="control")
    d.link("gen", "dut")
    d.link("dut", "met")
    return d


DIAGRAMS = {"framework_levels_gateway": gateway, "framework_levels_schedule": schedule,
            "framework_levels_lockin": lockin, "framework_levels_page": page}

if __name__ == "__main__":
    a1_ = numbers()
    curves_figure(a1_)
    print("saved framework_levels_curves")
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total problems:", total)
