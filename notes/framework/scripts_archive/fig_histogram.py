"""Figures of the plan's section on the histogram of the samples (framework_plan.md, Section 41).
  framework_histogram_gateway: the gateway reads every sample of the input from the ring, sorts it into its bins and
      adds it to the moments in blocks of 0.1 s, keeps them until cleared or over the last seconds, and sends the
      counts and the statistics to the Meters page four times a second (chosen).
  framework_histogram_traces: the page sorts the samples of the scope traces it receives (limited: it sees only the
      frames of the traces, a part of the signal that depends on the span and the trigger).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_histogram.py
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "cap": ("Capture and ring", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "new": ("The histogram's processing", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def gateway():
    d = Diagram(cols=5, rows=2, verdict="Chosen: the gateway reads every sample from the ring", verdict_kind="good",
                **GRID)
    d.block("ring", 0, 0, "Input ring", ["every sample,", "filtered when", "a filter is on"], role="cap")
    d.block("read", 1, 0, "Reader", ["the gateway's", "own, while the", "panel is open"], role="new")
    d.block("bins", 2, 0, "Bins, moments", ["in blocks", "of a tenth", "of a second"], role="new")
    d.block("sum", 3, 0, "Sum", ["until cleared,", "or the last", "seconds"], role="new")
    d.block("page", 4, 0, "Meters page", ["counts, density", "or cumulative,", "statistics"], role="page")
    d.block("set", 3, 1, "Settings", ["range, bins,", "span of time"], role="page")
    d.link("ring", "read")
    d.link("read", "bins")
    d.link("bins", "sum")
    d.link("sum", "page")
    d.link("set", "bins", sa="l", sb="b", kind="control")
    return d


def traces():
    d = Diagram(cols=5, rows=1, verdict="Limited: the page sees only the frames of the traces it receives",
                verdict_kind="bad", **GRID)
    d.block("ring", 0, 0, "Input ring", ["every sample"], role="cap")
    d.block("scope", 1, 0, "Scope", ["a trace per", "trigger, at most", "a pass"], role="cap")
    d.block("page", 2, 0, "Page", ["the frames of", "the traces only"], role="page")
    d.block("bins", 3, 0, "Bins", ["a part of the", "signal, set by", "span and trigger"], role="new")
    d.block("show", 4, 0, "Histogram", ["skewed to what", "the trigger", "selects"], role="page")
    d.link("ring", "scope")
    d.link("scope", "page")
    d.link("page", "bins")
    d.link("bins", "show")
    return d


DIAGRAMS = {"framework_histogram_gateway": gateway, "framework_histogram_traces": traces}

if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p in problems:
            print("  ", p)
    raise SystemExit(1 if total else 0)
