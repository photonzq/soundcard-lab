"""Figures of the plan's section on modulation in the generator (framework_plan.md, Section 100): one flow diagram
for each design the section weighs, and the Generator page's layout with the block diagram above the preview.
  framework_mod_rowbox: a modulation box on each row of the block diagram, after the filter box; AM multiplies the
      filtered value of any kind of source, PM and FM are added to the carrier's own phase in the kinds that keep one
      (good: exact for every kind it offers, the phase references unchanged).
  framework_mod_source: the modulation as a part of each source's settings, computed in the source before its filter
      (limited: exact in the source, but a modulated tone loses its exact filtering, and the diagram does not show
      the modulation).
  framework_mod_hilbert: a processing block after the filter for any kind: AM multiplies, PM and FM rotate the
      analytic signal made by a long Hilbert FIR (bad: approximate near the band's ends, a long FIR per row, the
      output late by half of it).
  framework_mod_timebase: a variable delay as the block, a windowed-sinc interpolator reading the row's signal at a
      moving time (limited: one block for every kind, but it modulates time, not a carrier: wow, flutter, jitter).
  framework_mod_page: the Generator page with an upper panel holding the block diagram across the window's width and
      a lower panel holding the preview (open: the user's proposal, its details to decide).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs are removed (only the PNG a note embeds is kept).
Run:  python fig_modulation_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "gen": ("Generator stage, render thread", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "modu": ("Modulator", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "ref": ("Reference for other parts", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "dbox": ("Box of the block diagram", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "pane": ("Other part of the page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Modulating signal or reference",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


def rowbox():
    d = Diagram(cols=5, rows=2, verdict="Good: AM is exact on any kind after its filter, PM and FM are exact in the "
                "carrier's own phase, and the references stay the carrier's", verdict_kind="good", **GRID)
    d.block("src", 0, 0, "Row's source", ["tone, wave or", "cycle table:", "a carrier phase"], role="gen")
    d.block("filt", 1, 0, "Filter box", ["the slot's", "filter, as", "built"], role="gen")
    d.block("mod", 2, 0, "Modulation box", ["AM multiplies", "the filtered", "value"], role="gen")
    d.block("out", 3, 0, "Outputs", ["junctions, sum", "and level limit"], role="gen")
    d.block("prev", 4, 0, "Preview", ["time and", "spectrum of", "the output"], role="page")
    d.block("ref", 0, 1, "Phase reference", ["the carrier,", "unmodulated:", "lock-in, FRA,", "trigger"], role="ref")
    d.block("osc", 1, 1, "Modulator", ["the row's own", "oscillator, a", "function of", "the index"], role="modu")
    d.link("src", "filt", sa="r", sb="l")
    d.link("filt", "mod", sa="r", sb="l")
    d.link("mod", "out", sa="r", sb="l")
    d.link("out", "prev", sa="r", sb="l")
    d.link("src", "ref", sa="b", sb="t", kind="control")
    src, osc, mod = d.blocks["src"], d.blocks["osc"], d.blocks["mod"]
    xg = src.x + src.w + d.gx / 2  # the gap between the first two columns
    a = osc.side("l", 0.80)
    b = src.side("r", 0.20)
    d.link("osc", "src", sa="l", sb="r", fa=0.80, fb=0.20, kind="control", label="PM, FM",
           via=[(xg, a[1]), (xg, b[1])], label_at=1, label_side="right")
    c = osc.side("r", 0.5)
    d.link("osc", "mod", sa="r", sb="b", kind="control", label="AM", via=[(mod.x + mod.w / 2, c[1])], label_at=0)
    return d


def source():
    d = Diagram(cols=5, rows=2, verdict="Limited: exact in the source, but a modulated tone loses its exact "
                "filtering, and the diagram hides the modulation", verdict_kind="limited", **GRID)
    d.block("src", 0, 0, "Row's source", ["modulated in", "its own", "synthesis"], role="gen")
    d.block("filt", 1, 0, "Filter box", ["streams a", "modulated tone", "through it"], role="gen")
    d.block("out", 2, 0, "Outputs", ["junctions, sum", "and level limit"], role="gen")
    d.block("prev", 3, 0, "Preview", ["time and", "spectrum of", "the output"], role="page")
    d.block("dlg", 0, 1, "Settings dialog", ["a modulation", "part in each", "kind's dialog"], role="page")
    d.block("trans", 1, 1, "Exact path lost", ["a filtered tone", "starts with the", "filter's transient"],
            role="limit")
    d.block("hide", 2, 1, "Hidden", ["only the row's", "text says it"], role="limit")
    d.link("src", "filt", sa="r", sb="l")
    d.link("filt", "out", sa="r", sb="l")
    d.link("out", "prev", sa="r", sb="l")
    d.link("dlg", "src", sa="t", sb="b", kind="control")
    d.link("filt", "trans", sa="b", sb="t", kind="control")
    d.link("out", "hide", sa="b", sb="t", kind="control")
    return d


def hilbert():
    d = Diagram(cols=5, rows=2, verdict="Bad: PM and FM are only approximate, poorest near the band's ends, each row "
                "runs a long FIR, and the output is late by half of it", verdict_kind="bad", **GRID)
    d.block("src", 0, 0, "Row's source", ["any kind"], role="gen")
    d.block("filt", 1, 0, "Filter box", ["the slot's", "filter, as", "built"], role="gen")
    d.block("dly", 2, 0, "Delay line", ["the direct path,", "late by half", "the FIR"], role="limit")
    d.block("rot", 3, 0, "Rotation", ["turns the", "analytic signal", "by the phase"], role="gen")
    d.block("out", 4, 0, "Outputs", ["junctions, sum", "and level limit"], role="gen")
    d.block("hil", 2, 1, "Hilbert FIR", ["thousands of", "taps, inexact at", "the band's ends"], role="limit")
    d.block("osc", 4, 1, "Modulator", ["the block's", "own oscillator"], role="modu")
    d.link("src", "filt", sa="r", sb="l")
    d.link("filt", "dly", sa="r", sb="l")
    d.link("dly", "rot", sa="r", sb="l")
    d.link("rot", "out", sa="r", sb="l")
    d.link("filt", "hil", sa="b", sb="l")
    rot, hil, osc = d.blocks["rot"], d.blocks["hil"], d.blocks["osc"]
    d.link("hil", "rot", sa="r", sb="b", fb=0.3, via=[(rot.x + 0.3 * rot.w, hil.y + hil.h / 2)])
    d.link("osc", "rot", sa="l", sb="b", fb=0.75, kind="control", via=[(rot.x + 0.75 * rot.w, osc.y + osc.h / 2)])
    return d


def timebase():
    d = Diagram(cols=5, rows=2, verdict="Limited: one block serves every kind, but it modulates time, not a carrier: "
                "the index grows with frequency, as in wow, flutter and jitter", verdict_kind="limited", **GRID)
    d.block("src", 0, 0, "Row's source", ["any kind"], role="gen")
    d.block("filt", 1, 0, "Filter box", ["the slot's", "filter, as", "built"], role="gen")
    d.block("vd", 2, 0, "Variable delay", ["a windowed-sinc", "interpolator", "reads a moving", "time"], role="gen")
    d.block("out", 3, 0, "Outputs", ["junctions, sum", "and level limit"], role="gen")
    d.block("prev", 4, 0, "Preview", ["time and", "spectrum of", "the output"], role="page")
    d.block("grow", 1, 1, "Index grows", ["with each", "component's", "frequency"], role="limit")
    d.block("osc", 2, 1, "Modulator", ["the delay's", "own oscillator"], role="modu")
    d.block("late", 3, 1, "Late output", ["by half the", "kernel: the", "references must", "allow for it"],
            role="limit")
    d.link("src", "filt", sa="r", sb="l")
    d.link("filt", "vd", sa="r", sb="l")
    d.link("vd", "out", sa="r", sb="l")
    d.link("out", "prev", sa="r", sb="l")
    d.link("osc", "vd", sa="t", sb="b", kind="control")
    d.link("vd", "grow", sa="b", sb="t", fa=0.15, kind="control")
    d.link("vd", "late", sa="b", sb="t", fa=0.85, kind="control")
    return d


def page():
    d = Diagram(cols=5, rows=3, verdict="Proposed by the user: the block diagram across the window's width above, "
                "the preview below it", verdict_kind="open", cell_w=1.04, cell_h=0.66, gap_x=0.34, gap_y=0.32,
                margin=0.30, legend_rows=2, legend_ncol=2, top_extra=0.20, bottom_extra=0.36)
    down = -0.36  # the lower panel's row moved down, so that the two panels' frames stay apart
    d.block("src", 0, 0, "Row's source", ["name, On,", "Settings"], role="dbox")
    d.block("filt", 1, 0, "Filter box", ["its response,", "small"], role="dbox")
    d.block("mod", 2, 0, "Modulation box", ["what modulates,", "how much"], role="dbox")
    d.block("junc", 3, 0, "Junctions", ["one box for", "each output"], role="dbox")
    d.block("sum", 4, 0, "Sum and limit", ["each output's", "bus"], role="dbox")
    d.block("more", 0, 1, "More rows", ["tones, sources, inputs", "and the excitation"], role="dbox", colspan=3)
    d.block("stat", 3, 1, "Status and output", ["units, messages,", "output stream"], role="pane", colspan=2)
    d.block("time", 0, 2, "Output in time", ["the output ring's", "newest frames"], role="pane", colspan=2, dy=down)
    d.block("spec", 2, 2, "Output spectrum", ["of the same", "frames"], role="pane", colspan=2, dy=down)
    d.block("pvs", 4, 2, "Preview settings", ["folded"], role="pane", dy=down)
    d.link("src", "filt", sa="r", sb="l")
    d.link("filt", "mod", sa="r", sb="l")
    d.link("mod", "junc", sa="r", sb="l")
    d.link("junc", "sum", sa="r", sb="l")
    d.group(["src", "filt", "mod", "junc", "sum", "more", "stat"], "Upper panel: the block diagram, the window's "
            "full width", pad=0.22)
    d.group(["time", "spec", "pvs"], "Lower panel: the preview", pad=0.22)
    return d


FIGURES = {"framework_mod_rowbox": rowbox, "framework_mod_source": source, "framework_mod_hilbert": hilbert,
           "framework_mod_timebase": timebase, "framework_mod_page": page}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.unlink()
