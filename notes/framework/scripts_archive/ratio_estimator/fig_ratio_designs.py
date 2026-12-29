"""Figures of the plan's section on a third two-input estimate for the stepped sine, the ratio of the two inputs'
demodulated amplitudes, Hr (framework_plan.md, Section 175): one flow diagram for each design the section weighs.
  framework_ratio_segments: Hr from the sums of the four segments that H1, H2 and the coherence already demodulate
      (good: two sums and a division, on the same windows as H1 and H2).
  framework_ratio_whole: Hr from whole-window fits of both inputs with one model, the response's fundamental and
      harmonics as the distortion already fits them and the same model on the reference (good: the one-input mode's
      computation on both inputs, four times the window against other tones).
  framework_ratio_existing: Hr from the whole-window fits the engine makes today, the response's with harmonics and
      the reference's of the fundamental alone, the latter only under the automatic level (limited).
  framework_ratio_gateway: Hr formed in the gateway from the result table (bad: the table keeps H1, H2 and the
      coherence, not the inputs' amplitudes).
  framework_ratio_third: the page draws and exports Hr as a third curve, while limits, curve fit, impedance and
      calibration keep H1 (good, additive).
  framework_ratio_setting: a setting picks H1 or Hr as the main curve, which every user of the main curve then takes
      (open: one switch, more paths to change and check).
  framework_ratio_replace: Hr shown and used in H1's place (bad: the curve named H1 would not be H1, and the coherence
      would no longer be the ratio of the two curves shown).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/ratio_estimator/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_ratio_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "ratio_estimator" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "ring": ("Input ring, every frame", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "fit": ("Demodulation against the oscillator", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "eng": ("Engine stage as today", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "new": ("Added by the design", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "gw": ("Gateway", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("What limits the design",) + flow_style.LINES["control"][1:]

CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46
# the side fractions of a block two rows tall at the two rows' centres, so that arrows run straight
TALL = 2 * CELL_H + GAP_Y
UPPER, LOWER = (TALL - CELL_H / 2) / TALL, (CELL_H / 2) / TALL
# the top side of a block two columns wide at the centre of its first and of its second column
WIDE = 2 * CELL_W + GAP_X
LEFT_COL, RIGHT_COL = (CELL_W / 2) / WIDE, (CELL_W + GAP_X + CELL_W / 2) / WIDE


def grid(legend_rows):
    """The diagrams' common grid, with as many legend rows as the legend's two columns need."""
    return dict(cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y, legend_rows=legend_rows, legend_ncol=2,
                top_extra=0.06)


def segments():
    d = Diagram(cols=5, rows=2, verdict="Good: the four segments already demodulated give Hr for two sums and a "
                "division, on the windows of H1 and H2", verdict_kind="good", **grid(3))
    d.block("ring", 0, 0, "Input ring", ["reference and", "response, every", "frame"], role="ring")
    d.block("seg", 1, 0, "Four segments", ["Hann-weighted,", "one oscillator", "for both inputs"], role="fit")
    d.block("prod", 2, 0, "Products", ["give H1, H2", "and the", "coherence"], role="eng")
    d.block("table", 3, 0, "Result table", ["two rows more:", "Hr's gain", "and phase"], role="new")
    d.block("page", 4, 0, "Gateway, page", ["relay, normalise", "and draw"], role="gw")
    d.block("sums", 2, 1, "Sums", ["of X and of Y,", "Hr their ratio"], role="new")
    d.link("ring", "seg", sa="r", sb="l")
    d.link("seg", "prod", sa="r", sb="l")
    d.link("prod", "table", sa="r", sb="l")
    d.link("table", "page", sa="r", sb="l")
    d.link("seg", "sums", sa="b", sb="l")
    d.link("sums", "table", sa="r", sb="b")
    return d


def whole():
    d = Diagram(cols=5, rows=2, verdict="Good: both inputs fitted over the whole dwell with one model, as the "
                "one-input mode fits the response", verdict_kind="good", **grid(3))
    d.block("ring", 0, 0, "Input ring", ["reference and", "response, every", "frame"], role="ring", rowspan=2)
    d.block("seg", 1, 0, "Four segments", ["for H1, H2 and", "the coherence,", "as today"], role="fit")
    d.block("prod", 2, 0, "Products", ["give H1, H2", "and the", "coherence"], role="eng")
    d.block("table", 3, 0, "Result table", ["two rows more:", "Hr's gain", "and phase"], role="new")
    d.block("page", 4, 0, "Gateway, page", ["relay, normalise", "and draw"], role="gw")
    d.block("fits", 1, 1, "Fits of X and Y", ["whole dwell, one", "harmonic model;", "Y's exists today"], role="new")
    d.block("ratio", 2, 1, "Ratio", ["fundamentals,", "Hr = Y over X"], role="new")
    d.link("ring", "seg", sa="r", sb="l", fa=UPPER)
    d.link("ring", "fits", sa="r", sb="l", fa=LOWER)
    d.link("seg", "prod", sa="r", sb="l")
    d.link("prod", "table", sa="r", sb="l")
    d.link("table", "page", sa="r", sb="l")
    d.link("fits", "ratio", sa="r", sb="l")
    d.link("ratio", "table", sa="r", sb="b")
    return d


def existing():
    d = Diagram(cols=5, rows=2, verdict="Limited: the fits made today differ in model, and the reference's runs only "
                "under the automatic level", verdict_kind="limited", **grid(4))
    d.block("ring", 0, 0, "Input ring", ["reference and", "response, every", "frame"], role="ring", rowspan=2)
    d.block("fx", 1, 0, "Fit of X", ["whole window,", "fundamental", "alone"], role="fit")
    d.block("fy", 1, 1, "Fit of Y", ["whole window,", "with harmonics", "2 to 10"], role="fit")
    d.block("ratio", 2, 0, "Ratio", ["Y's fit over", "X's fit"], role="new", rowspan=2)
    d.block("table", 3, 0, "Result table", ["two rows more:", "Hr's gain", "and phase"], role="new")
    d.block("page", 4, 0, "Gateway, page", ["relay, normalise", "and draw"], role="gw")
    d.block("lim", 3, 1, "Two mismatches", ["harmonics on one", "input only; X's fit", "only with auto level"],
            role="limit", colspan=2)
    d.link("ring", "fx", sa="r", sb="l", fa=UPPER)
    d.link("ring", "fy", sa="r", sb="l", fa=LOWER)
    d.link("fx", "ratio", sa="r", sb="l", fb=UPPER)
    d.link("fy", "ratio", sa="r", sb="l", fb=LOWER)
    d.link("ratio", "table", sa="r", sb="l", fa=UPPER)
    d.link("table", "page", sa="r", sb="l")
    d.link("ratio", "lim", sa="r", sb="l", fa=LOWER, kind="control")
    return d


def gateway():
    d = Diagram(cols=5, rows=2, verdict="Bad: the gateway sees H1, H2 and the coherence only; the inputs' amplitudes "
                "never leave the engine", verdict_kind="bad", **grid(4))
    d.block("ring", 0, 0, "Input ring", ["reference and", "response, every", "frame"], role="ring")
    d.block("seg", 1, 0, "Four segments", ["Hann-weighted,", "one oscillator"], role="fit")
    d.block("prod", 2, 0, "Products", ["give H1, H2", "and the", "coherence"], role="eng")
    d.block("table", 3, 0, "Result table", ["H1, H2 and", "the coherence", "per point"], role="eng")
    d.block("gw", 4, 0, "Gateway", ["would form Hr", "from the table"], role="gw")
    d.block("lim", 3, 1, "Nothing to divide", ["the table keeps no", "amplitude of X", "or of Y"], role="limit",
            colspan=2)
    d.link("ring", "seg", sa="r", sb="l")
    d.link("seg", "prod", sa="r", sb="l")
    d.link("prod", "table", sa="r", sb="l")
    d.link("table", "gw", sa="r", sb="l")
    d.link("gw", "lim", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    return d


def third():
    d = Diagram(cols=4, rows=2, verdict="Good: additive; Hr drawn and exported beside H1 and H2, every other use keeps "
                "H1", verdict_kind="good", **grid(2))
    d.block("table", 0, 0, "Result table", ["H1, H2, the", "coherence", "and Hr"], role="new", rowspan=2)
    d.block("gw", 1, 0, "Gateway", ["normalises each", "by its own", "1 kHz gain"], role="gw", rowspan=2)
    d.block("drawn", 2, 0, "Drawn, exported", ["H1, H2 dashed,", "Hr a third style;", "CSV with Hr"], role="new")
    d.block("users", 2, 1, "Other uses", ["limits, curve fit,", "impedance and", "calibration: H1"], role="page")
    d.block("cursor", 3, 0, "Readouts", ["cursor, picture", "bar and legend", "name Hr too"], role="new")
    d.link("table", "gw", sa="r", sb="l")
    d.link("gw", "drawn", sa="r", sb="l", fa=UPPER)
    d.link("gw", "users", sa="r", sb="l", fa=LOWER)
    d.link("drawn", "cursor", sa="r", sb="l")
    return d


def setting():
    d = Diagram(cols=4, rows=2, verdict="Open: one setting decides which estimate every user of the main curve takes; "
                "more paths to change", verdict_kind="open", **grid(2))
    d.block("table", 0, 0, "Result table", ["H1, H2, the", "coherence", "and Hr"], role="new", rowspan=2)
    d.block("gw", 1, 0, "Gateway", ["normalises each", "by its own", "1 kHz gain"], role="gw", rowspan=2)
    d.block("choice", 2, 0, "Estimator setting", ["H1 or Hr as", "the main curve"], role="new")
    d.block("h2", 2, 1, "H2", ["dashed beside", "the main curve"], role="page")
    d.block("users", 3, 0, "Its users", ["limits, fit, store,", "export, impedance,", "calibration"],
            role="new")
    d.link("table", "gw", sa="r", sb="l")
    d.link("gw", "choice", sa="r", sb="l", fa=UPPER)
    d.link("gw", "h2", sa="r", sb="l", fa=LOWER)
    d.link("choice", "users", sa="r", sb="l")
    return d


def replace():
    d = Diagram(cols=4, rows=2, verdict="Bad: the curve named H1 would not be H1, and the coherence would not be the "
                "ratio of the curves shown", verdict_kind="bad", **grid(3))
    d.block("table", 0, 0, "Result table", ["Hr in the", "rows of H1"], role="new")
    d.block("gw", 1, 0, "Gateway", ["relays as", "today"], role="gw")
    d.block("page", 2, 0, "Page", ["draws and uses", "Hr as H1"], role="page")
    d.block("lim", 2, 1, "Names lost", ["H1 / H2 no longer", "the coherence;", "old results differ"],
            role="limit", colspan=2)
    d.link("table", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="r", sb="l")
    d.link("page", "lim", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


FIGURES = {"framework_ratio_segments": segments, "framework_ratio_whole": whole,
           "framework_ratio_existing": existing, "framework_ratio_gateway": gateway,
           "framework_ratio_third": third, "framework_ratio_setting": setting, "framework_ratio_replace": replace}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
