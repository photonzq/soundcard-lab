"""Figures of the plan's section on choosing the best audio interface by default (framework_plan.md, Section 185): one
flow diagram for each way the section weighs.
  framework_best_apart: way (a), the inputs and the outputs ranked apart (bad: the best input and the best output can
      be on two devices, whose two clocks drift (Section 18), and at two rates, which the FRA refuses (Section 16)).
  framework_best_max: way (b), whole interfaces ranked, the best opened at the highest rate both its directions accept
      (limited: at the default transform length the lines widen, the band starts higher and the load grows with it).
  framework_best_capped: way (c), whole interfaces ranked, the best opened at the highest rate up to the user's limit
      (good, as far as the drivers' answers go: rates and formats, not the converters; channels known in part).
  framework_best_offered: way (d), the system's default kept at start and the best interface offered in the Settings
      dialog (limited: nothing is chosen by itself).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/best_interface/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_best_interface_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "best_interface" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "data": ("The device list, as the engine probes it", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86),
             "-"),
    "code": ("The engine as it stands", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "new": ("Added by the way", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the way is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("What a step hands on",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Sets, or what limits the way",) + flow_style.LINES["control"][1:]

CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46
WIDE = 2 * CELL_W + GAP_X
LEFT_COL = (CELL_W / 2) / WIDE
RIGHT_COL = (CELL_W + GAP_X + CELL_W / 2) / WIDE


def grid(legend_rows):
    """The diagrams' common grid, with as many legend rows as the legend's two columns need."""
    return dict(cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y, legend_rows=legend_rows, legend_ncol=2,
                top_extra=0.06)


def device_list(d):
    d.block("list", 0, 0, "Device list", ["rates, formats", "and channels", "of each endpoint"], role="data")


def apart():
    d = Diagram(cols=4, rows=2, verdict="Bad: the best input and the best output can be on two devices, whose "
                "clocks drift, and at two rates", verdict_kind="bad", **grid(3))
    device_list(d)
    d.block("rank", 1, 0, "Rank each", ["direction apart:", "rate, format,", "channels"], role="new")
    d.block("best", 2, 0, "Best of each", ["an input and", "an output, maybe", "two devices"], role="new")
    d.block("open", 3, 0, "Engine opens", ["both at start"], role="code")
    d.block("clocks", 2, 1, "Two clocks or rates", ["the offset drifts;", "the FRA refuses", "two rates"],
            role="limit", colspan=2)
    d.link("list", "rank", sa="r", sb="l")
    d.link("rank", "best", sa="r", sb="l")
    d.link("best", "open", sa="r", sb="l")
    d.link("best", "clocks", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def ranked(verdict, verdict_kind, open_lines, limit_title, limit_lines, with_cap):
    d = Diagram(cols=4, rows=2, verdict=verdict, verdict_kind=verdict_kind, **grid(3))
    device_list(d)
    d.block("group", 1, 0, "Group", ["container, card", "or driver"], role="new")
    d.block("rank", 2, 0, "Rank interfaces", ["both directions;", "rate, format,", "channels"], role="new")
    d.block("open", 3, 0, "Open the best", open_lines, role="new")
    if with_cap:
        d.block("cap", 3, 1, "Rate limit", ["the user's,", "in Settings"], role="page")
        d.block("lim", 1, 1, limit_title, limit_lines, role="limit", colspan=2)
        d.link("cap", "open", sa="t", sb="b", kind="control")
        d.link("rank", "lim", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    else:
        d.block("lim", 2, 1, limit_title, limit_lines, role="limit", colspan=2)
        d.link("open", "lim", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    d.link("list", "group", sa="r", sb="l")
    d.link("group", "rank", sa="r", sb="l")
    d.link("rank", "open", sa="r", sb="l")
    return d


def at_max():
    return ranked("Limited: the best whole interface, but at the default length the highest rate widens the "
                  "lines and adds load", "limited", ["at the highest", "rate both", "directions take"],
                  "The highest rate's cost", ["more load, wider", "lines, the band", "starting higher"],
                  with_cap=False)


def capped():
    return ranked("Good: the whole interface its drivers describe best, at the highest rate the user allows",
                  "good", ["at the highest", "rate up to", "the limit"], "What drivers answer",
                  ["rates and formats,", "not the converters;", "channels in part"], with_cap=True)


def offered():
    d = Diagram(cols=4, rows=2, verdict="Limited: nothing changes by itself; the best interface is one click away",
                verdict_kind="limited", **grid(4))
    device_list(d)
    d.block("open", 1, 0, "Engine opens", ["the system's", "default, as", "today"], role="code")
    d.block("dialog", 2, 0, "Settings dialog", ["the best interface", "marked"], role="page")
    d.block("click", 3, 0, "One click", ["reopens both", "directions on it"], role="new")
    d.block("manual", 1, 1, "By hand", ["until the user", "picks, the default", "stays"], role="limit", colspan=2)
    d.link("list", "open", sa="r", sb="l")
    d.link("open", "dialog", sa="r", sb="l")
    d.link("dialog", "click", sa="r", sb="l")
    d.link("open", "manual", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


FIGURES = {"framework_best_apart": apart, "framework_best_max": at_max, "framework_best_capped": capped,
           "framework_best_offered": offered}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
