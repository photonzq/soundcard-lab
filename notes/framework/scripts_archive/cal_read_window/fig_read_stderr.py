"""Figures of plan Section 95.10, the standard error of the Calibration page's averaged reading: one flow diagram for
each way of giving it that the section weighs.
  framework_read_se_measured: the spread of the N seconds' rms values, over the square root of N and the mean
      (good: what moves from second to second, noise and gain together; none for one second).
  framework_read_se_noise: the noise's share of the scatter, from the noise density each block measures beside the
      tone and the scatter's bandwidth of Eq. 383 (limited: the white noise near the tone only, but also for one second).
  framework_read_se_both: both, side by side (good: the measured spread and the part of it the noise explains).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The PNGs go to ../../figures/,
the PDFs to ../../research_records/cal_read_window/local/ (git-ignored).
Run:  python fig_read_stderr.py [figure name ...]   (all of them without a name)
"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "cal_read_window" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("Page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "eng": ("Engine", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Frames, values or requests",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, top_extra=0.06)


def measured():
    d = Diagram(cols=5, rows=2, verdict="Recommended: what moves from second to second, noise and gain together; none "
                "for one second", verdict_kind="good", **GRID)
    d.block("ring", 0, 0, "Engine's ring", ["the input's", "newest frames"], role="eng")
    d.block("blocks", 1, 0, "N blocks", ["of one second,", "each read as", "the Read does"], role="gw")
    d.block("spread", 2, 0, "Mean and spread", ["of the N rms", "values: the", "sample deviation"], role="gw")
    d.block("se", 3, 0, "Standard error", ["the spread over", "root N, relative", "to the mean"], role="gw")
    d.block("show", 4, 0, "Reply and state", ["beside the level;", "the cell's title", "on the page"], role="page")
    d.block("one", 2, 1, "One second", ["has no spread:", "nothing shown"], role="limit")
    d.link("ring", "blocks", sa="r", sb="l")
    d.link("blocks", "spread", sa="r", sb="l")
    d.link("spread", "se", sa="r", sb="l")
    d.link("se", "show", sa="r", sb="l")
    d.link("spread", "one", sa="b", sb="t")
    return d


def noise():
    d = Diagram(cols=5, rows=2, verdict="Limited: the white noise beside the tone only, not the gain's or the source's "
                "wander; given for one second too", verdict_kind="limited", **GRID)
    d.block("ring", 0, 0, "Engine's ring", ["the input's", "newest frames"], role="eng")
    d.block("blocks", 1, 0, "N blocks", ["each: the tone's", "level and the", "noise beside it"], role="gw")
    d.block("share", 2, 0, "Noise's share", ["from the noise", "density over the", "scatter's band"], role="gw")
    d.block("se", 3, 0, "Standard error", ["the predicted", "scatter over", "root N"], role="gw")
    d.block("show", 4, 0, "Reply and state", ["beside the level;", "the cell's title", "on the page"], role="page")
    d.block("miss", 2, 1, "Not counted", ["the gain's and", "the source's", "slow wander"], role="limit")
    d.link("ring", "blocks", sa="r", sb="l")
    d.link("blocks", "share", sa="r", sb="l")
    d.link("share", "se", sa="r", sb="l")
    d.link("se", "show", sa="r", sb="l")
    d.link("share", "miss", sa="b", sb="t")
    return d


def both():
    d = Diagram(cols=5, rows=2, verdict="Both: the measured spread and the part of it the noise explains; the longest "
                "reply", verdict_kind="good", **GRID)
    d.block("ring", 0, 0, "Engine's ring", ["the input's", "newest frames"], role="eng", rowspan=2)
    d.block("blocks", 1, 0, "N blocks", ["each: the rms", "value and the", "noise beside it"], role="gw", rowspan=2)
    d.block("spread", 2, 0, "Measured", ["the spread of", "the N values", "over root N"], role="gw")
    d.block("share", 2, 1, "Noise's share", ["predicted from", "the noise", "density"], role="gw")
    d.block("cmp", 3, 0, "Side by side", ["a measured error", "well above the", "noise's: wander"], role="gw",
            rowspan=2)
    d.block("show", 4, 0, "Reply and state", ["both values;", "the cell's title", "on the page"], role="page",
            rowspan=2)
    row0 = (GRID["cell_h"] * 1.5 + GRID["gap_y"]) / (2 * GRID["cell_h"] + GRID["gap_y"])
    row1 = (GRID["cell_h"] * 0.5) / (2 * GRID["cell_h"] + GRID["gap_y"])
    d.link("ring", "blocks", sa="r", sb="l")
    d.link("blocks", "spread", sa="r", sb="l", fa=row0)
    d.link("blocks", "share", sa="r", sb="l", fa=row1)
    d.link("spread", "cmp", sa="r", sb="l", fb=row0)
    d.link("share", "cmp", sa="r", sb="l", fb=row1)
    d.link("cmp", "show", sa="r", sb="l")
    return d


FIGURES = {"framework_read_se_measured": measured, "framework_read_se_noise": noise,
           "framework_read_se_both": both}

if __name__ == "__main__":
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:] or list(FIGURES):
        print(name)
        FIGURES[name]().save(FIG / name)
        shutil.move(str((FIG / name).with_suffix(".pdf")), str(LOCAL / (name + ".pdf")))
