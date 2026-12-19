"""Figures of the plan's section on the calibration files on the Files page (framework_plan.md, Section 97): one flow
diagram for the upload of a .json file, placed by its format, and one for each way of filling the two tables that the
section weighs.
  framework_calfiles_upload: a .json file read whole and placed by its format, into the presets, the calibration or
      the fixture sets' folder when its own page could read it, any other refused (good, chosen).
  framework_calfiles_state: the tables built from the state the page receives, the calibration files by name alone
      (limited: no note, time or size for a calibration file).
  framework_calfiles_route: the tables from a listing route with each file's note, time, size and the calibration in
      force, the downloads and Delete through each page's own route and request (good, chosen).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_cal_files.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "file": ("Files in the data folder", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "page": ("Page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Files, lists or requests",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Request to the owning page's part",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=1, top_extra=0.06)


def frac(row, rows, cell_h, gap_y):
    """The centre of grid row `row` on a block `rows` rows high, as a fraction of its height from its bottom."""
    h = rows * cell_h + (rows - 1) * gap_y
    return (h - (row * (cell_h + gap_y) + cell_h / 2)) / h


def upload():
    g = dict(GRID, cell_h=0.70, gap_y=0.22)
    d = Diagram(cols=4, rows=4, verdict="Chosen: each kind into its own folder, and only when its own page could load it",
                verdict_kind="good", **g)
    d.block("page", 0, 0, "Files page", ["Upload: the", "files chosen,", "any Folder"], role="page", rowspan=4)
    d.block("read", 1, 0, "Gateway", ["reads a JSON", "file whole,", "then its format"], role="gw", rowspan=4)
    d.block("pre", 3, 0, "presets", ["a preset, by", "its format alone"], role="file")
    d.block("cal", 3, 1, "calibration", ["a calibration file", "that Load reads"], role="file")
    d.block("set", 3, 2, "impedance_sets", ["a fixture set of", "a version it reads"], role="file")
    d.block("no", 3, 3, "Refused", ["any other JSON;", "nothing written"], role="gw")
    d.block("check", 2, 0, "Owning part", ["checks the name", "and reads the", "text as its page"], role="gw", rowspan=4)
    d.link("page", "read", sa="r", sb="l")
    d.link("read", "check", sa="r", sb="l")
    for k, row in (("pre", 0), ("cal", 1), ("set", 2), ("no", 3)):
        f = frac(row, 4, g["cell_h"], g["gap_y"])
        d.link("check", k, sa="r", sb="l", fa=f)
    return d


def state():
    d = Diagram(cols=4, rows=2, verdict="Limited: a calibration file's row has its name alone, no note, time or size",
                verdict_kind="limited", **dict(GRID, legend_rows=2, legend_ncol=2))
    d.block("files", 0, 0, "Data folder", ["calibration and", "impedance_sets"], role="file")
    d.block("gw", 1, 0, "Gateway's state", ["the calibration", "files' names; the", "sets' comments"], role="gw")
    d.block("page", 2, 0, "Files page", ["two tables built", "from the state", "it receives"], role="page")
    d.block("rows", 3, 0, "Rows", ["a link and", "Delete each"], role="page")
    d.block("lim", 2, 1, "Calibration rows", ["the name alone;", "no note, time", "or size"], role="limit")
    d.link("files", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="r", sb="l")
    d.link("page", "rows", sa="r", sb="l")
    d.link("page", "lim", sa="b", sb="t")
    return d


def route():
    d = Diagram(cols=5, rows=2, verdict="Chosen: the rows as full as the presets', downloads and Delete through each "
                "page's own route and request", verdict_kind="good", **dict(GRID, legend_rows=2))
    d.block("files", 0, 0, "Data folder", ["calibration and", "impedance_sets"], role="file")
    d.block("list", 1, 0, "Listing route", ["note, time, size,", "in force; read", "when files change"], role="gw")
    d.block("page", 2, 0, "Files page", ["two tables,", "fetched with", "the other lists"], role="page")
    d.block("json", 3, 0, "JSON link", ["each page's own", "download route"], role="gw")
    d.block("del", 3, 1, "Delete", ["after a question,", "each page's own", "request"], role="page")
    d.block("owner", 4, 1, "Owning part", ["deletes the file", "by its own rules"], role="gw")
    d.link("files", "list", sa="r", sb="l")
    d.link("list", "page", sa="r", sb="l")
    d.link("page", "json", sa="r", sb="l")
    d.link("page", "del", sa="b", sb="l")
    d.link("del", "owner", sa="r", sb="l", kind="control")
    return d


FIGURES = {"framework_calfiles_upload": upload, "framework_calfiles_state": state, "framework_calfiles_route": route}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
