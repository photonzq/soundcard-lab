"""Figures 363 and 364 of plan Section 113 (planned): the two places an export of the curve fit and its measurement
can be made, as flow diagrams (flow_style.py, its layout check passing; no numbers in them; PNG to ../../figures/ at
600 dpi, PDF to research_records/pz_fit/local/):

  363  framework_pzfit_export_page     the page writes the file from what it holds and the browser saves it (suggested)
  364  framework_pzfit_export_gateway  the gateway writes the file into the recordings folder (limited)

Run:  python fig_pzfit_export.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIGURES = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "pz_fit" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("FRA page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "table": ("Tables and measurement", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "file": ("The file and its tools", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "gw": ("Gateway", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "check": ("Checks", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Numbers or a file",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Order or test",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


def page_export():
    d = Diagram(cols=5, rows=2, verdict="Suggested: the page writes the file from what it holds, and the browser saves "
                "it on the device the user is at", verdict_kind="good", **GRID)
    d.block("meas", 0, 0, "Measurement", ["as the fit took", "it, with each", "point's SNR"], role="table")
    d.block("table", 0, 1, "Table shown", ["the fit or a", "free table: gain,", "delay, roots"], role="table")
    d.block("conv", 1, 0, "To rad/s", ["roots times", "two pi, pairs", "listed twice"], role="page")
    d.block("write", 2, 0, "Writer", ["MATLAB script,", "Python script", "or MAT-file"], role="page")
    d.block("save", 3, 0, "Download", ["saved by the", "browser, as", "Save does"], role="page")
    d.block("tools", 4, 0, "MATLAB, Python", ["the model and", "the data built", "or loaded"], role="file")
    d.block("checks", 2, 1, "Checks", ["Node: written", "and read back;", "headless Edge"], role="check")
    d.link("meas", "conv", sa="r", sb="l")
    d.link("table", "conv", sa="r", sb="b")
    d.link("conv", "write", sa="r", sb="l")
    d.link("write", "save", sa="r", sb="l")
    d.link("save", "tools", sa="r", sb="l")
    d.link("checks", "write", sa="t", sb="b", kind="control", label="tests")
    return d


def gateway_export():
    d = Diagram(cols=5, rows=2, verdict="Limited: a message and C++ for each format, and the file on the computer that "
                "runs the gateway", verdict_kind="limited", **GRID)
    d.block("page", 0, 0, "FRA page", ["the table and", "the measurement", "sent"], role="page")
    d.block("msg", 1, 0, "Message", ["a new request", "and its reply"], role="gw")
    d.block("write", 2, 0, "Gateway writer", ["one writer in", "C++ for each", "format"], role="gw")
    d.block("folder", 3, 0, "Recordings", ["the folder on", "the computer that", "runs the gateway"], role="limit")
    d.block("files", 4, 0, "Files page", ["lists it to", "download"], role="page")
    d.block("mat73", 2, 1, "MAT 7.3", ["through HDF5:", "SciPy's loader", "cannot read it"], role="limit")
    d.link("page", "msg", sa="r", sb="l")
    d.link("msg", "write", sa="r", sb="l")
    d.link("write", "folder", sa="r", sb="l")
    d.link("folder", "files", sa="r", sb="l")
    d.link("write", "mat73", sa="b", sb="t", kind="control", label="or")
    return d


DIAGRAMS = {"framework_pzfit_export_page": page_export, "framework_pzfit_export_gateway": gateway_export}


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name, make in DIAGRAMS.items():
        d = make()
        d.check()
        d.save(FIGURES / name)
        pdf = (FIGURES / name).with_suffix(".pdf")
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
        print(f"written {name}.png")


if __name__ == "__main__":
    main()
