"""Figure 397 of plan Section 132.4, framework_overlap_limit_flow: the spectrum's highest overlap as built, a flow
diagram with flow_style.py (the layout check must pass; no numbers but the limit itself in the diagram). The pages offer
the overlaps up to the limit; the gateway refuses a message above it with the reason, a preset's section loads without
it with a note; the engine refuses it from any client; the analysis then keeps a hop of at least 1/32 of the length.
The PNG to ../../figures/, the PDF to ../../research_records/analysis_load/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "analysis_load" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "user": ("Client", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "gw": ("Gateway", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "eng": ("Engine", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "no": ("Refused, with the reason", FCOL["warm_accent"], _tint(FCOL["warm_accent"], 0.88), "-"),
    })
    flow_style.LINES["data"] = ("Spectrum settings",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Above the limit",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=3, verdict="Built: no overlap above 96.875 % reaches the analysis, and each refusal says why",
                verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.80, gap_x=0.40, gap_y=0.40,
                legend_rows=3, top_extra=0.06)
    d.block("page", 0, 0, "Page", ["offers overlaps", "up to the limit"], role="user")
    d.block("api", 0, 1, "Program", ["a message through", "the REST interface"], role="user")
    d.block("preset", 0, 2, "Preset", ["its spectrum", "section"], role="user")
    d.block("gw", 1, 1, "Gateway", ["the spectrum", "message"], role="gw")
    d.block("eng", 2, 1, "Engine", ["code 33, from", "any client"], role="eng")
    d.block("ana", 3, 1, "Analysis", ["a hop of at least", "1/32 of the length"], role="eng")
    d.block("gwno", 1, 0, "Message refused", ["nothing changes"], role="no")
    d.block("prno", 1, 2, "A preset's overlap", ["left out with a note,", "the rest set"], role="no")
    d.block("engno", 2, 0, "Command refused", ["overlap out", "of range"], role="no")
    d.link("page", "gw", sa="r", sb="l", fb=0.8)
    d.link("api", "gw", sa="r", sb="l")
    d.link("preset", "gw", sa="r", sb="l", fb=0.2)
    d.link("gw", "eng", sa="r", sb="l")
    d.link("eng", "ana", sa="r", sb="l")
    d.link("gw", "gwno", sa="t", sb="b", kind="control")
    d.link("gw", "prno", sa="b", sb="t", kind="control")  # the gateway loads the preset
    d.link("eng", "engno", sa="t", sb="b", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_overlap_limit_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
