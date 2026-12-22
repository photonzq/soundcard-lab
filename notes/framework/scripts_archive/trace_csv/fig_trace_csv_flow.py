"""Figure 403 of plan Section 135, framework_trace_csv_flow: the trace CSVs as the code stands, a flow diagram with
flow_style.py (the layout check must pass; no numbers in the diagram). The gateway takes the engine's newest results
into the pages' copies only in a pass with plots running and a page open; the four trace CSVs read those copies, so a
program with no page open gets what the last page left. The Meters log reads the newest into copies of its own
(Section 131). The PNG to ../../figures/, the PDF to ../../research_records/trace_csv/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "trace_csv" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "eng": ("Engine", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "gw": ("Gateway", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "gap": ("Gap found", FCOL["warm_accent"], _tint(FCOL["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("Results",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Request or condition",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="With no page open, the trace CSVs serve the copies the last page left",
                verdict_kind="limited", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("engine", 0, 0, "Engine's results", ["scope, its average,", "spectrum"], role="eng")
    d.block("pass", 1, 0, "Gateway's pass", ["takes them while", "plots run and a", "page is open"], role="gw")
    d.block("copies", 2, 0, "Pages' copies", ["what the pages", "show; held under", "Hold plots"], role="gw")
    d.block("routes", 3, 0, "Trace CSVs", ["scope, spectrum,", "correlation,", "measurements"], role="gw")
    d.block("logcopies", 0, 1, "Log's copies", ["the newest, read", "when the pass", "takes nothing"], role="gw")
    d.block("log", 1, 1, "Meters log", ["its readings"], role="gw")
    d.block("program", 3, 1, "A program", ["no page open:", "gets what the last", "page left"], role="gap")
    d.link("engine", "pass", sa="r", sb="l")
    d.link("pass", "copies", sa="r", sb="l")
    d.link("copies", "routes", sa="r", sb="l")
    d.link("engine", "logcopies", sa="b", sb="t")
    d.link("logcopies", "log", sa="r", sb="l")
    d.link("program", "routes", sa="t", sb="b", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_trace_csv_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
