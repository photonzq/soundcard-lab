"""Figures of the plan's section on an external-excitation mode for H1 and H2 (framework_plan.md, Section 176): one
flow diagram for each design the section weighs.
  framework_external_freerun: the FRA page plays nothing; both inputs are cut into overlapping Hann segments whose
      auto- and cross-spectra xspectrum.cpp averages; H1, H2, the coherence and an SNR from it per FFT bin travel as
      the stepped table (good: continuous external excitation; the averages exist, the page's two-input display takes
      the result).
  framework_external_hits: the external trigger extended to several hits: each hit triggers a record, windowed
      transient on the force and exponential on the response, and adds to the averages; H1, H2 and the coherence after
      every hit (good: impact testing; per-channel windows and a re-armed trigger to build).
  framework_external_correlation: the correlation page's averager, which already averages each pair's cross-spectrum
      and each signal's power, divided into H1 and H2 (limited: no trigger, and none of the FRA page's response views).
  framework_external_untick: the mode entered by unticking every output (limited: a different measurement behind the
      tick boxes, refused today by page, gateway and engine, and the impulse method's fields do not map).
  framework_external_method: the mode as a third entry of the Method list with its own fields (good: named, its fields
      shown as the other methods' are).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/external_mode/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_external_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "external_mode" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "ring": ("Input ring, every frame", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "eng": ("Engine stage as today", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "new": ("Added by the design", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "gw": ("Gateway", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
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


def freerun():
    d = Diagram(cols=5, rows=2, verdict="Good: continuous external excitation; the averages exist, and the page "
                "shows the result as a two-input run", verdict_kind="good", **grid(3))
    d.block("ring", 0, 0, "Input ring", ["reference and", "response, every", "frame"], role="ring")
    d.block("seg", 1, 0, "Segments", ["nfft frames,", "overlapping,", "Hann on both"], role="new")
    d.block("avg", 2, 0, "Averages", ["auto- and cross-", "spectra over N", "(xspectrum)"], role="eng")
    d.block("table", 3, 0, "Result table", ["H1, H2 and the", "coherence per", "bin in the band"], role="new")
    d.block("page", 4, 0, "Page", ["draws it as a", "two-input run"], role="page")
    d.block("delay", 2, 1, "Delay setting", ["a known delay", "removed, or the", "coherence falls"], role="new")
    d.block("snr", 3, 1, "SNR", ["from the", "coherence and", "the count N"], role="new")
    d.link("ring", "seg", sa="r", sb="l")
    d.link("seg", "avg", sa="r", sb="l")
    d.link("avg", "table", sa="r", sb="l")
    d.link("table", "page", sa="r", sb="l")
    d.link("delay", "avg", sa="t", sb="b", kind="control")
    d.link("table", "snr", sa="b", sb="t")
    return d


def hits():
    d = Diagram(cols=5, rows=2, verdict="Good: impact testing, each hit added to the averages; per-channel windows "
                "and a re-armed trigger to build", verdict_kind="good", **grid(4))
    d.block("ring", 0, 0, "Input ring", ["force and", "response, every", "frame"], role="ring")
    d.block("trig", 1, 0, "Trigger", ["level on the", "force, armed,", "0.1 s before"], role="eng")
    d.block("win", 2, 0, "Record, windows", ["transient on the", "force, exponential", "on the response"],
            role="new")
    d.block("avg", 3, 0, "Averages", ["spectra over N", "hits; doubles and", "overloads left out"], role="new")
    d.block("page", 4, 0, "Table, page", ["H1, H2 and the", "coherence after", "every hit"], role="page")
    d.block("leak", 2, 1, "Added damping", ["the exponential", "window's decay", "taken out"], role="limit")
    d.block("blind", 3, 1, "Coherence blind", ["hits repeat:", "leakage keeps", "it at 1"], role="limit")
    d.link("ring", "trig", sa="r", sb="l")
    d.link("trig", "win", sa="r", sb="l")
    d.link("win", "avg", sa="r", sb="l")
    d.link("avg", "page", sa="r", sb="l")
    d.link("win", "leak", sa="b", sb="t", kind="control")
    d.link("avg", "blind", sa="b", sb="t", kind="control")
    return d


def correlation():
    d = Diagram(cols=5, rows=2, verdict="Limited: the averages exist and the delay shows in the lags, but no trigger "
                "and none of the FRA's response views", verdict_kind="limited", **grid(4))
    d.block("ring", 0, 0, "Input ring", ["inputs, or an", "output aligned", "by its delay"], role="ring")
    d.block("rec", 1, 0, "Records", ["continuous,", "Hann or padded", "with zeros"], role="eng")
    d.block("avg", 2, 0, "Averager", ["each signal's", "power, each", "pair's spectrum"], role="eng")
    d.block("div", 3, 0, "Division", ["H1, H2 and", "the coherence"], role="new")
    d.block("page", 4, 0, "Correlation page", ["shows lags;", "response plots", "to be added"], role="page")
    d.block("trig", 1, 1, "No trigger", ["records run", "whatever the", "signal does"], role="limit")
    d.block("views", 3, 1, "No response views", ["units, fit, limits", "and exports live", "on the FRA page"],
            role="limit", colspan=2)
    d.link("ring", "rec", sa="r", sb="l")
    d.link("rec", "avg", sa="r", sb="l")
    d.link("avg", "div", sa="r", sb="l")
    d.link("div", "page", sa="r", sb="l")
    d.link("rec", "trig", sa="b", sb="t", kind="control")
    d.link("page", "views", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    return d


def untick():
    d = Diagram(cols=4, rows=2, verdict="Limited: a different measurement behind the tick boxes, which page, gateway "
                "and engine refuse today", verdict_kind="limited", **grid(3))
    d.block("boxes", 0, 0, "Outputs", ["every box", "unticked"], role="page")
    d.block("mode", 1, 0, "Mode", ["external, read", "from the empty", "output mask"], role="new")
    d.block("fields", 2, 0, "Fields", ["Minimum dwell", "sets the", "segments"], role="page")
    d.block("run", 3, 0, "Gateway, engine", ["accept an empty", "mask, refused", "today"], role="new")
    d.block("lim", 1, 1, "Hidden choice", ["impulse fields do", "not map; two ways", "to play nothing"],
            role="limit", colspan=2)
    d.link("boxes", "mode", sa="r", sb="l")
    d.link("mode", "fields", sa="r", sb="l")
    d.link("fields", "run", sa="r", sb="l")
    d.link("mode", "lim", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def method():
    d = Diagram(cols=4, rows=2, verdict="Good: the method names the measurement and shows its own fields, as the "
                "other methods do", verdict_kind="good", **grid(3))
    d.block("list", 0, 0, "Method list", ["a third entry:", "External,", "averaged"], role="new")
    d.block("fields", 1, 0, "Its fields", ["segment, count,", "overlap, window,", "trigger"], role="new")
    d.block("gw", 2, 0, "Gateway", ["sends the", "method and", "its settings"], role="gw")
    d.block("engine", 3, 0, "Engine", ["free run or", "one record", "per hit"], role="new")
    d.block("single", 0, 1, "External trigger", ["one hit, as", "today, stays", "beside it"], role="page")
    d.link("list", "fields", sa="r", sb="l")
    d.link("fields", "gw", sa="r", sb="l")
    d.link("gw", "engine", sa="r", sb="l")
    d.link("list", "single", sa="b", sb="t", kind="control")
    return d


FIGURES = {"framework_external_freerun": freerun, "framework_external_hits": hits,
           "framework_external_correlation": correlation, "framework_external_untick": untick,
           "framework_external_method": method}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
