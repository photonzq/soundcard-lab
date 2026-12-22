"""Figure 410 of plan Section 139, framework_savg_readings_flow: the scope's triggered average from the input to the
readout's waveform readings, a flow diagram with flow_style.py (the layout check must pass; no numbers in the
diagram). Each record is resampled to its trigger's fraction of a frame and added into the average; the engine
publishes the average for the plot, reduced to pairs when long, and the full-rate average beside it less often; the
gateway takes both and the readout measures the full-rate one, once while it stays. The PNG to ../../figures/, the
PDF to ../../research_records/scope_average_cost/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "scope_average_cost" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "cap": ("Capture", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "eng": ("Engine's processing thread", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "gw": ("Gateway", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
    })
    flow_style.LINES["data"] = ("Frames or results",) + flow_style.LINES["data"][1:]
    flow_style.LINES["optional"] = ("For the plot only",) + flow_style.LINES["optional"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="The readings come from the full-rate average, at the cost of a trace",
                verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("ring", 0, 0, "Capture ring", ["input frames"], role="cap")
    d.block("record", 1, 0, "Each record", ["resampled to", "its trigger's", "fraction of a frame"], role="eng")
    d.block("avg", 2, 0, "Average", ["linear or", "exponential"], role="eng")
    d.block("plot", 3, 0, "Scope slot", ["the average,", "as pairs if long"], role="eng")
    d.block("full", 2, 1, "Full-rate slot", ["the average", "as it is"], role="eng")
    d.block("copy", 1, 1, "Gateway's copy", ["taken with the", "scope's result"], role="gw")
    d.block("read", 0, 1, "Waveform readings", ["measured; once", "while it stays"], role="gw")
    d.link("ring", "record", sa="r", sb="l")
    d.link("record", "avg", sa="r", sb="l")
    d.link("avg", "plot", sa="r", sb="l", kind="optional")
    d.link("avg", "full", sa="b", sb="t")
    d.link("full", "copy", sa="l", sb="r")
    d.link("copy", "read", sa="l", sb="r")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_savg_readings_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
