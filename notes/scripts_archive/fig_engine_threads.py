"""Figure: the threads of the native engine and the hand-over between each pair.

Capture thread -> processing thread through a wait-free single-producer single-consumer ring buffer; processing
thread -> results store by publishing a finished snapshot with an atomic index (a triple buffer); results store ->
server tasks by shared read access; server tasks -> processing thread through a second ring buffer of command records.
Labels name the kind of hand-over; Table 21 of the note gives the C-style C++ and the Rust form of each.

Writes figures/engine_threads.png (600 dpi) and .pdf with flow_style.py; the layout check must pass.
Run:  python fig_engine_threads.py
"""

from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "engine_threads"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "native": ("Thread or task of the engine", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "store": ("Shared data owned by the engine", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Commands",) + flow_style.LINES["control"][1:]


def build():
    d = Diagram(cols=4, rows=1, verdict="Suggested: one wait-free hand-over between each pair of threads; no lock and no "
                                         "allocation in the capture thread", verdict_kind="good",
                bottom_extra=0.55, legend_rows=2, legend_ncol=2, **flow_style.PRESETS["labelled"])
    d.block("cap", 0, 0, "Capture thread", ["high priority;", "never locks or", "allocates"], role="native")
    d.block("proc", 1, 0, "Processing", ["owns its state;", "channels in", "parallel"], role="native")
    d.block("res", 2, 0, "Results store", ["snapshots for", "the clients"], role="store")
    d.block("srv", 3, 0, "Server tasks", ["WebSocket and", "local socket,", "asynchronous"], role="native")
    d.link("cap", "proc", label="wait-free\nring buffer")
    d.link("proc", "res", label="atomic swap\nof a snapshot")
    d.link("res", "srv", label="shared read\naccess")
    srv, proc = d.blocks["srv"], d.blocks["proc"]
    y_low = proc.y - 0.30
    d.link("srv", "proc", sa="b", sb="b", kind="control", label="commands through a second ring buffer",
           via=[(srv.x + srv.w / 2, y_low), (proc.x + proc.w / 2, y_low)], label_side="below")
    return d


if __name__ == "__main__":
    problems = build().save(OUT)
    print("saved", OUT.with_suffix(".png"), "problems:", len(problems))
