"""Figures and numbers of one distortion measurement shared by the sweeps of level and of frequency (framework_plan.md,
the section on one distortion measurement for both sweeps).

  framework_dist_gateway: one measurement in the gateway, used by one runner that steps level, frequency or both; the
      engine's frequency-response run keeps the response only (limited).
  framework_dist_method: split by method: the harmonics by one demodulator in the engine, shared by the stepped sine
      and the sweeps through a command and one more results slot; THD+N, the noise and IMD by the gateway's spectrum
      (proposed).
  framework_dist_engine: one measurement in the engine, shared by the stepped sine and an engine-run schedule of levels
      (limited).
  framework_dist_split: as now, the stepped sine's harmonics in the engine and the level sweep's in the gateway, two
      definitions (rejected).

The numbers of the section's equations are printed: the noise floor of one harmonic read as a lobe sum or coherently,
the share of a square wave's THD above the fifth harmonic, and the time of a sweep of distortion against frequency
stepped by the engine or by the gateway.

Diagrams with flow_style.py (the layout check must pass).
Run:  python fig_shared_distortion.py
"""
import math
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("Audio interface and device", COLORS["neutral"], "#FFFFFF", "-"),
    "native": ("Engine as built", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "new": ("New or changed", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "ui": ("Gateway and pages", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Steps or settings",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.30, gap_y=0.46, legend_rows=2, legend_ncol=3)


def gateway():
    d = Diagram(cols=5, rows=2, verdict="Limited: one measurement in the gateway, the demodulation written twice "
                                         "and the phase not known", verdict_kind="limited", **GRID)
    d.block("sweep", 0, 0, "Sweep page", ["steps level,", "frequency or", "both"], role="new")
    d.block("run", 1, 0, "Gateway runner", ["one runner,", "a set settling", "time"], role="new")
    d.block("gen", 2, 0, "Generator", ["tone or", "two tones"], role="native")
    d.block("dut", 3, 0, "Device", ["under test"], role="hw")
    d.block("ring", 4, 0, "Input ring", ["raw or", "filtered"], role="native")
    d.block("meas", 4, 1, "Distortion", ["harmonics by", "demodulation,", "THD+N, IMD"], role="new")
    d.link("sweep", "run", kind="control")
    d.link("run", "gen", kind="control")
    d.link("gen", "dut")
    d.link("dut", "ring")
    d.link("ring", "meas", sa="b", sb="t")
    d.block("main", 3, 1, "Main page", ["the same", "measurement"], role="ui")
    d.link("main", "meas", kind="optional")
    d.block("fra", 0, 1, "Response run", ["stepped sine:", "the response", "only"], role="new")
    return d


def engine():
    d = Diagram(cols=5, rows=2, verdict="Limited: fast and shared in the engine, but the level sweep runs in the "
                                         "gateway", verdict_kind="limited", **GRID)
    d.block("page", 0, 0, "Pages", ["response and", "sweep pages"], role="ui")
    d.block("gw", 1, 0, "Gateway", ["sends a", "schedule"], role="ui")
    d.block("sched", 2, 0, "Engine run", ["steps of", "frequency and", "level"], role="new")
    d.block("dut", 3, 0, "Device", ["under test"], role="hw")
    d.block("dist", 4, 0, "Distortion", ["in the engine,", "per step"], role="new")
    d.link("page", "gw", kind="control")
    d.link("gw", "sched", kind="control")
    d.link("sched", "dut")
    d.link("dut", "dist")
    d.block("dup", 1, 1, "Main page", ["its own", "definitions in", "the gateway"], role="ui")
    d.link("dist", "dup", sa="b", sb="r", kind="optional",
           via=[(d.blocks["dist"].x + d.blocks["dist"].w / 2, d.blocks["dup"].y + d.blocks["dup"].h / 2)])
    return d


def split():
    d = Diagram(cols=5, rows=2, verdict="Rejected: two definitions, so the curves of the two sweeps disagree",
                verdict_kind="bad", **GRID)
    d.block("fra", 0, 0, "Response run", ["stepped sine"], role="native")
    d.block("eng", 1, 0, "Engine", ["harmonics 2 to 5,", "coherent,", "no noise"], role="native")
    d.block("frap", 2, 0, "Response page", ["distortion", "against", "frequency"], role="ui")
    d.link("fra", "eng")
    d.link("eng", "frap")
    d.block("lvl", 0, 1, "Level sweep", ["the gateway", "steps the level"], role="ui")
    d.block("gwm", 1, 1, "Gateway", ["harmonics 2 to 10", "as lobes,", "THD+N"], role="ui")
    d.block("lvlp", 2, 1, "Sweep page", ["distortion", "against level"], role="ui")
    d.link("lvl", "gwm")
    d.link("gwm", "lvlp")
    d.block("gap", 4, 0, "Disagree", ["THD to 5 or 10;", "noise in lobes", "or not"], role="new", rowspan=2)
    d.link("frap", "gap", kind="optional")
    d.link("lvlp", "gap", sa="r", sb="l", fb=0.25, kind="optional")
    return d


def by_method():
    d = Diagram(cols=5, rows=2, verdict="Proposed: harmonics by the engine's demodulator, noise and IMD by the "
                                         "gateway's spectrum", verdict_kind="good", **GRID)
    d.block("sweep", 0, 0, "Sweep runner", ["steps level or", "frequency; asks", "for each block"], role="ui")
    d.block("gen", 1, 0, "Generator", ["the tone's", "exact phase"], role="native")
    d.block("dut", 2, 0, "Device", ["under test"], role="hw")
    d.block("ring", 3, 0, "Input ring", ["raw or", "filtered"], role="native")
    d.block("hd", 4, 0, "Harmonic", ["demodulator:", "fundamental and", "harmonics"], role="new")
    d.link("sweep", "gen", kind="control")
    d.link("gen", "dut")
    d.link("dut", "ring")
    d.link("ring", "hd")
    d.block("spec", 3, 1, "Spectrum", ["in the gateway:", "THD+N, noise,", "IMD"], role="ui")
    d.link("ring", "spec", sa="b", sb="t")
    d.block("res", 4, 1, "New result", ["one more slot", "in the results", "directory"], role="new")
    d.link("hd", "res", sa="b", sb="t")
    d.block("fra", 0, 1, "Response run", ["the stepped sine", "calls the same", "function"], role="native")
    return d


DIAGRAMS = {"framework_dist_gateway": gateway, "framework_dist_engine": engine, "framework_dist_split": split,
            "framework_dist_method": by_method}


def numbers():
    h, enbw_hann, enbw_rect = 7, 1.5, 1.0
    print(f"Eq. (113): lobe sum of 2h + 1 = {2 * h + 1} bins against the coherent Hann estimate ({enbw_hann} bins): "
          f"{10 * math.log10((2 * h + 1) / enbw_hann):.2f} dB; against a rectangular window over whole periods "
          f"({enbw_rect} bin): {10 * math.log10((2 * h + 1) / enbw_rect):.2f} dB")
    to5 = sum(1.0 / k ** 2 for k in (3, 5))
    to10 = sum(1.0 / k ** 2 for k in (3, 5, 7, 9))
    print(f"Square wave, harmonics 1/k: THD to the 5th {10 * math.log10(to5):.3f} dB, to the 10th "
          f"{10 * math.log10(to10):.3f} dB, difference {10 * math.log10(to5 / to10):.2f} dB; harmonics 7 and 9 hold "
          f"{100 * (to10 - to5) / to10:.1f} % of the THD power")
    n, lat = 30, 0.15
    eng = lat + n * (0.070 + 0.240)
    for ts, td in ((0.300, 0.500), (0.300, 0.240), (0.200, 0.240)):
        print(f"Eq. (114): N = {n}: engine stepped sine (settle 70 ms, dwell 240 ms) {eng:.2f} s; gateway, settle "
              f"{ts * 1e3:.0f} ms, dwell {td * 1e3:.0f} ms: {n * (0.040 + ts + td):.1f} s")


if __name__ == "__main__":
    numbers()
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total problems:", total)
