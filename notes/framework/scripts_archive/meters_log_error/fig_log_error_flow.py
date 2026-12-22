"""Figure 405 of plan Section 136, framework_log_error_flow: the Meters log at a write error as the code stands, a flow
diagram with flow_style.py (the layout check must pass; no numbers in the diagram). The segments written before the
error stay on disk, but the export is refused, the page's Save CSV writes its own hour, and logging comes back only
with Clear or another data folder, both of which delete the segments. The PNG to ../../figures/, the PDF to
../../research_records/meters_log_error/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "meters_log_error" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "gw": ("Gateway", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "disk": ("On disk", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "page": ("Meters page", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "gap": ("Gap found", FCOL["warm_accent"], _tint(FCOL["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("Values",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Request or action",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="After a write error the history on disk can be neither saved nor kept going",
                verdict_kind="limited", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("log", 0, 0, "Meters log", ["values gathered,", "written in", "batches"], role="gw")
    d.block("segs", 1, 0, "Segments", ["written before", "the error, intact"], role="disk")
    d.block("error", 2, 0, "Write error", ["every later value", "dropped"], role="gw")
    d.block("export", 3, 0, "Export refused", ["the gateway's CSV", "gives nothing"], role="gap")
    d.block("clear", 1, 1, "Clear, new folder", ["the only way back;", "both delete the", "segments"], role="gap")
    d.block("page", 3, 1, "Save CSV", ["the page's own", "last hour only"], role="page")
    d.link("log", "segs", sa="r", sb="l")
    d.link("segs", "error", sa="r", sb="l")
    d.link("error", "export", sa="r", sb="l", kind="control")
    d.link("export", "page", sa="b", sb="t", kind="control")
    d.link("segs", "clear", sa="b", sb="t", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_log_error_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
