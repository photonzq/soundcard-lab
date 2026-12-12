"""Figures of the plan's section on the FRA's signal-to-noise ratio (framework_plan.md, Section 43), one flow diagram per
design:
  framework_snr_stepped: the stepped sine, the scatter of the window's segments (chosen).
  framework_snr_periodic: the periodic excitations, the alternating sum of the periods (chosen).
  framework_snr_sweep: the sweeps, the noise after the impulse from a longer record (chosen).
  framework_snr_sweep_tail: the sweeps, the same frames without the longer record (rejected).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_fra_snr.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "gen": ("Generator and output", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "cap": ("Capture", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "run": ("The run's processing", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "gw": ("Gateway", COLORS["neutral"], "#FFFFFF", "-"),
    "out": ("Result", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Signal",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Noise estimate",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def stepped():
    d = Diagram(cols=5, rows=2, verdict="Chosen: the scatter of the response between segments of the window",
                verdict_kind="good", **GRID)
    d.block("cap", 0, 0, "Window", ["one step's", "measuring", "window"], role="cap")
    d.block("fit", 1, 0, "Whole fit", ["Hann weights,", "exact phase"], role="run")
    d.block("pt", 2, 0, "Point", ["gain and", "phase"], role="out")
    d.block("seg", 1, 1, "Segments", ["the same fit", "on each part"], role="run")
    d.block("sc", 2, 1, "Scatter", ["mean and", "variance of", "the ratios"], role="run")
    d.block("snr", 3, 1, "SNR row", ["unbiased", "estimate"], role="out")
    d.link("cap", "fit")
    d.link("fit", "pt")
    d.link("cap", "seg", sa="b", sb="l")
    d.link("seg", "sc", kind="control")
    d.link("sc", "snr", kind="control")
    return d


def periodic():
    d = Diagram(cols=5, rows=2, verdict="Chosen: the periods with alternating signs hold the noise alone",
                verdict_kind="good", **GRID)
    d.block("cap", 0, 0, "Periods", ["read one", "at a time"], role="cap")
    d.block("mean", 1, 0, "Mean", ["frame by", "frame"], role="run")
    d.block("div", 2, 0, "Division", ["on the period's", "bins"], role="run")
    d.block("imp", 3, 0, "Impulse", ["one period", "long"], role="out")
    d.block("alt", 1, 1, "Alternating sum", ["signs plus and", "minus, pairs", "cancel"], role="run")
    d.block("ndiv", 2, 1, "Noise division", ["first order,", "both inputs"], role="run")
    d.block("nimp", 3, 1, "Noise impulse", ["second channel,", "same frames"], role="out")
    d.block("gate", 4, 1, "Gate", ["same gate,", "band average"], role="gw")
    d.link("cap", "mean")
    d.link("mean", "div")
    d.link("div", "imp")
    d.link("cap", "alt", sa="b", sb="l", kind="control")
    d.link("alt", "ndiv", kind="control")
    d.link("ndiv", "nimp", kind="control")
    d.link("nimp", "gate", kind="control")
    d.link("imp", "gate", sa="r", sb="t")
    return d


def sweep():
    d = Diagram(cols=5, rows=2, verdict="Chosen: a longer record, the noise read right after the impulse",
                verdict_kind="good", **GRID)
    d.block("gen", 0, 0, "Sweep", ["then the tail,", "then silence"], role="gen")
    d.block("cap", 1, 0, "Record", ["longer by the", "impulse's", "length"], role="cap")
    d.block("div", 2, 0, "Division", ["of the whole", "record"], role="run")
    d.block("imp", 3, 0, "Impulse", ["the frames", "kept"], role="out")
    d.block("nimp", 3, 1, "Noise impulse", ["the frames", "right after"], role="out")
    d.block("gate", 4, 1, "Gate", ["same gate,", "band average"], role="gw")
    d.link("gen", "cap")
    d.link("cap", "div")
    d.link("div", "imp")
    d.link("div", "nimp", sa="b", sb="l", kind="control")
    d.link("nimp", "gate", kind="control")
    d.link("imp", "gate", sa="r", sb="t")
    return d


def sweep_tail():
    d = Diagram(cols=5, rows=1, verdict="Rejected: the same frames without the longer record lack the late frequencies",
                verdict_kind="bad", **dict(GRID, legend_rows=2, legend_ncol=3))
    d.block("gen", 0, 0, "Sweep", ["then the", "tail"], role="gen")
    d.block("cap", 1, 0, "Record", ["as before"], role="cap")
    d.block("div", 2, 0, "Division", ["of the", "record"], role="run")
    d.block("nimp", 3, 0, "Noise impulse", ["the frames", "after the", "impulse"], role="out")
    d.block("gate", 4, 0, "Gate", ["the band's top", "looks clean"], role="gw")
    d.link("gen", "cap")
    d.link("cap", "div")
    d.link("div", "nimp", kind="control")
    d.link("nimp", "gate", kind="control")
    return d


DIAGRAMS = {"framework_snr_stepped": stepped, "framework_snr_periodic": periodic, "framework_snr_sweep": sweep,
            "framework_snr_sweep_tail": sweep_tail}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
    print("total layout problems:", total)
