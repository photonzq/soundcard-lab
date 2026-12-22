"""Figure 395 of plan Section 131, framework_log_readout_flow: the Meters trend's log's readout as built, a flow diagram
with flow_style.py (the layout check must pass; no numbers in the diagram). The engine's newest results go to the pages'
copies only while a page is open and plots run; the log reads them into copies of its own whenever the pages' copies
were not taken in the gateway's pass (no page, or Hold plots), and takes the pages' readout when they were. The PNG to
../../figures/, the PDF to ../../research_records/meters_log_fresh/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "meters_log_fresh" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "eng": ("Engine", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "gw": ("Gateway step", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "out": ("Result", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Results or readings",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Used when the pages' copies were taken",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2, verdict="Built: the log records the engine's newest results, with or without a page and "
                "under Hold plots", verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.86, gap_x=0.40,
                gap_y=0.50, legend_rows=3, top_extra=0.06)
    d.block("eng", 0, 0, "Engine", ["newest scope", "and spectrum"], role="eng", rowspan=2)
    d.block("pcopy", 1, 0, "Pages' copies", ["taken while a page", "is open and plots run"], role="gw")
    d.block("pread", 2, 0, "Pages' readout", ["held with", "Hold plots"], role="gw")
    d.block("pages", 3, 0, "Pages", ["readings", "shown"], role="out")
    d.block("lcopy", 1, 1, "Log's copies", ["read when the pages'", "were not taken"], role="gw")
    d.block("lread", 2, 1, "Log's readout", ["its own kept", "measurements"], role="gw")
    d.block("log", 3, 1, "Meters log", ["rows for", "Save CSV"], role="out")
    # the engine spans both rows: each link leaves it at its row's centre (side fractions run from the bottom)
    top = 1.0 - (0.86 / 2) / (2 * 0.86 + 0.50)
    d.link("eng", "pcopy", sa="r", sb="l", fa=top)
    d.link("pcopy", "pread", sa="r", sb="l")
    d.link("pread", "pages", sa="r", sb="l")
    d.link("eng", "lcopy", sa="r", sb="l", fa=1.0 - top)
    d.link("lcopy", "lread", sa="r", sb="l")
    d.link("lread", "log", sa="r", sb="l")
    d.link("pread", "log", sa="b", sb="t", kind="control", fa=0.75, fb=0.25)
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_log_readout_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
