"""Figure 404 of plan Section 135.3, framework_trace_csv_fix_flow: the trace CSVs as built, a flow diagram with
flow_style.py (the layout check must pass; no numbers in the diagram). The gateway's pass takes the engine's results
into the pages' copies while plots run and a page is open; with plots running and no page open, a request for a trace
CSV reads the engine's newest into the Meters log's copies itself; under Hold plots the pages' held copies stay in
force. The PNG to ../../figures/, the PDF to ../../research_records/trace_csv/local/. No arguments.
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
    })
    flow_style.LINES["data"] = ("Results",) + flow_style.LINES["data"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Built: with no page open, the trace CSVs read the engine's newest results",
                verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=2, top_extra=0.06)
    d.block("engine", 0, 0, "Engine's results", ["scope, its average,", "spectrum"], role="eng", rowspan=2)
    d.block("pass", 1, 0, "Gateway's pass", ["takes them while", "plots run and a", "page is open"], role="gw")
    d.block("request", 1, 1, "A CSV request", ["no page open:", "reads the newest", "itself"], role="gw")
    d.block("copies", 2, 0, "Pages' copies", ["what the pages", "show; held under", "Hold plots"], role="gw")
    d.block("logcopies", 2, 1, "Log's copies", ["the Meters log", "reads them too"], role="gw")
    d.block("routes", 3, 0, "Trace CSVs", ["scope, spectrum,", "correlation,", "measurements"], role="gw",
            rowspan=2)
    # the two blocks that span both rows meet each row's block at that block's own height: straight lines
    ex, rx = d.blocks["engine"].side("r", 0.5)[0], d.blocks["routes"].side("l", 0.5)[0]
    d.link((ex, d.blocks["pass"].side("l", 0.5)[1]), "pass", sb="l")
    d.link((ex, d.blocks["request"].side("l", 0.5)[1]), "request", sb="l")
    d.link("pass", "copies", sa="r", sb="l")
    d.link("request", "logcopies", sa="r", sb="l")
    d.link("copies", (rx, d.blocks["copies"].side("r", 0.5)[1]), sa="r")
    d.link("logcopies", (rx, d.blocks["logcopies"].side("r", 0.5)[1]), sa="r")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_trace_csv_fix_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
