"""Figures of the plan's section on the Time response computed four times as finely (framework_plan.md, Section 180):
one flow diagram for each design the section weighs.
  framework_time_ifft_padded: a stepped sine, an impulse measurement other than the newest, or a curve relative to the
      reference: the response on the uniform grid up to half the rate, then zeros to four times the length, and one
      inverse transform at four times the rate, the cap on the points sent raised as many times (good: the user's
      design; the same band-limited response, its course between the samples shown).
  framework_time_impulse_gateway: the newest impulse transformed by the gateway, which keeps it: a stretch around the
      window, its spectrum padded with zeros to four times the length, transformed back (good: the same operation as
      the stepped sine's; a round trip, and the stretch's ends kept away from the window by margins).
  framework_time_impulse_sinc: the newest impulse interpolated in the page by a windowed sinc (limited: no round trip,
      but an approximation that errs near half the rate, and a kernel of its own to design and check).
  framework_time_impulse_measured: the newest impulse as measured, as today (limited: unchanged and immediate, but
      four times coarser than the panel's other curves).
  framework_time_fit_points: a curve fit's model at four times as many points (good: exact at every point; the count
      of points a setting).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/time_interp/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_time_interp_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "time_interp" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "data": ("Measured data", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "gw": ("Gateway as today", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "new": ("Added by the design", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings, or what limits the design",) + flow_style.LINES["control"][1:]

CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46
WIDE = 2 * CELL_W + GAP_X
LEFT_COL, RIGHT_COL = (CELL_W / 2) / WIDE, (CELL_W + GAP_X + CELL_W / 2) / WIDE


def grid(legend_rows):
    """The diagrams' common grid, with as many legend rows as the legend's two columns need."""
    return dict(cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y, legend_rows=legend_rows, legend_ncol=2,
                top_extra=0.06)


def ifft_padded():
    d = Diagram(cols=5, rows=2, verdict="Good: the user's design; the same band-limited response, with its course "
                "between the samples shown", verdict_kind="good", **grid(3))
    d.block("res", 0, 0, "Result", ["a stepped sine's", "points, or a", "stored curve"], role="data")
    d.block("grid", 1, 0, "Uniform grid", ["gain against", "log f, phase", "against f"], role="gw")
    d.block("pad", 2, 0, "Zeros", ["above half the", "rate, to four times", "the length"], role="new")
    d.block("ifft", 3, 0, "Inverse transform", ["at four times", "the rate: the", "same response"], role="new")
    d.block("page", 4, 0, "Page", ["draws the curve", "and the step,", "its running sum"], role="page")
    d.block("edges", 1, 1, "Band's edges", ["held or tapered", "below, tapered", "above the band"], role="gw")
    d.block("cap", 3, 1, "Cap on points", ["raised as many", "times, so the", "stride stays"], role="new")
    d.link("res", "grid", sa="r", sb="l")
    d.link("grid", "pad", sa="r", sb="l")
    d.link("pad", "ifft", sa="r", sb="l")
    d.link("ifft", "page", sa="r", sb="l")
    d.link("edges", "grid", sa="t", sb="b", kind="control")
    d.link("cap", "ifft", sa="t", sb="b", kind="control")
    return d


def impulse_gateway():
    d = Diagram(cols=5, rows=2, verdict="Good: the stepped sine's operation on the measured impulse, where the FFT is; "
                "a round trip, and margins keep the stretch's ends away", verdict_kind="good", **grid(4))
    d.block("page", 0, 0, "Page asks", ["the run, the", "window, its origin", "and the units"], role="page")
    d.block("imp", 1, 0, "Newest impulse", ["kept by the", "gateway for", "its gate"], role="data")
    d.block("stretch", 2, 0, "Stretch", ["the window with", "a margin either", "side"], role="new")
    d.block("pad", 3, 0, "Spectrum, zeros", ["padded to four", "times the length,", "then transformed"],
            role="new")
    d.block("back", 4, 0, "Page", ["draws the", "window's samples", "and the step"], role="page")
    d.block("trip", 0, 1, "Round trip", ["the curve comes", "with the reply", "and is kept"], role="limit")
    d.block("ends", 2, 1, "Stretch's ends", ["wrap round and", "ring into the", "window, fading"], role="limit")
    d.link("page", "imp", sa="r", sb="l")
    d.link("imp", "stretch", sa="r", sb="l")
    d.link("stretch", "pad", sa="r", sb="l")
    d.link("pad", "back", sa="r", sb="l")
    d.link("page", "trip", sa="b", sb="t", kind="control")
    d.link("stretch", "ends", sa="b", sb="t", kind="control")
    return d


def impulse_sinc():
    d = Diagram(cols=4, rows=2, verdict="Limited: no round trip, but approximate near half the rate, with a kernel "
                "to design", verdict_kind="limited", **grid(4))
    d.block("imp", 0, 0, "Newest impulse", ["the samples", "the page holds"], role="data")
    d.block("sinc", 1, 0, "Windowed sinc", ["each new sample", "a weighted sum", "of neighbours"], role="new")
    d.block("win", 2, 0, "Window, cap", ["the samples", "of the window,", "the step summed"], role="page")
    d.block("page", 3, 0, "Page", ["draws the", "curve"], role="page")
    d.block("lim", 1, 1, "Approximate", ["errs near half the rate;", "a kernel of its own", "to design and check"],
            role="limit", colspan=2)
    d.link("imp", "sinc", sa="r", sb="l")
    d.link("sinc", "win", sa="r", sb="l")
    d.link("win", "page", sa="r", sb="l")
    d.link("sinc", "lim", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def impulse_measured():
    d = Diagram(cols=4, rows=2, verdict="Limited: unchanged and immediate, but four times coarser than the panel's "
                "other curves", verdict_kind="limited", **grid(3))
    d.block("imp", 0, 0, "Newest impulse", ["the samples", "the page holds"], role="data")
    d.block("win", 1, 0, "Window, cap", ["one sample per", "sample period,", "the step summed"], role="page")
    d.block("page", 2, 0, "Page", ["draws them", "joined by", "straight lines"], role="page")
    d.block("coarse", 1, 1, "Four times coarser", ["than the other", "curves; lobes fall", "between samples"],
            role="limit", colspan=2)
    d.link("imp", "win", sa="r", sb="l")
    d.link("win", "page", sa="r", sb="l")
    d.link("win", "coarse", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def fit_points():
    d = Diagram(cols=4, rows=2, verdict="Good: exact at every point; only the count of points changes, which is a "
                "setting", verdict_kind="good", **grid(3))
    d.block("model", 0, 0, "Fit's model", ["poles, zeros,", "gain and", "delay"], role="data")
    d.block("exact", 1, 0, "Gateway, exact", ["the response in", "continuous time", "at each point"], role="gw")
    d.block("count", 2, 0, "More points", ["four times as", "many across", "the window"], role="new")
    d.block("page", 3, 0, "Page", ["draws the fit", "dashed over", "the measurement"], role="page")
    d.block("cases", 2, 1, "Count's cases", ["as today, four", "times, or as the", "measured curve"], role="new")
    d.link("model", "exact", sa="r", sb="l")
    d.link("exact", "count", sa="r", sb="l")
    d.link("count", "page", sa="r", sb="l")
    d.link("cases", "count", sa="t", sb="b", kind="control")
    return d


FIGURES = {"framework_time_ifft_padded": ifft_padded, "framework_time_impulse_gateway": impulse_gateway,
           "framework_time_impulse_sinc": impulse_sinc, "framework_time_impulse_measured": impulse_measured,
           "framework_time_fit_points": fit_points}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
