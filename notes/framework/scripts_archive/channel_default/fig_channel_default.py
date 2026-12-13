"""Figure of the plan's section on channels 1 and 2 by default (framework_plan.md, Section 68).

A flow diagram with flow_style.py (the layout check must pass; no numbers in the diagram):
  framework_channel_default: a stream opens; with no choice kept or made, the Scope and the Spectrum show channels 1
    and 2 and the others' boxes are unticked; a box ticked or a choice kept in the browser decides instead, and stays
    when the count of channels changes; the Measurements tables follow the channels either plot shows, the
    largest-tones line the spectrum's; the tone and the sources start on outputs 1 and 2.

Run:  python fig_channel_default.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "stream": ("The stream as the engine opens it", COLORS["neutral"], "#FFFFFF", "-"),
    "default": ("The default", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.88), "-"),
    "choice": ("The user's choice", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "follow": ("What follows the plots", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("What decides",) + flow_style.LINES["data"][1:]
GRID = dict(cell_w=1.35, cell_h=0.86, gap_x=0.95, gap_y=0.7, legend_rows=2, legend_ncol=2, top_extra=0.06)


def default_flow():
    d = Diagram(cols=4, rows=2, verdict="Chosen: channels 1 and 2 until a box is ticked, on every platform",
                verdict_kind="good", **GRID)
    d.block("open", 0, 0, "Stream opens", ["more than two", "channels"], role="stream")
    d.block("def", 1, 0, "Default", ["channels 1 and 2", "shown, the others'", "boxes unticked"], role="default")
    d.block("pick", 1, 1, "A choice", ["a box ticked,", "or one kept", "in the browser"], role="choice")
    d.block("plots", 2, 0, "Scope, Spectrum", ["the channels", "ticked"], role="follow")
    d.block("tables", 3, 0, "Tables", ["channels either", "plot shows"], role="follow")
    d.block("peaks", 3, 1, "Largest tones", ["the spectrum's", "channels"], role="follow")
    d.block("outs", 0, 1, "Tone, sources", ["outputs 1 and 2", "until changed"], role="default")
    d.link("open", "def", label="no choice")
    d.link("def", "plots")
    d.link("pick", "plots", sa="r", sb="b", fb=0.5, label="it decides", label_side="below")
    d.link("plots", "tables")
    d.link("plots", "peaks", sa="b", sb="l", fa=0.75, fb=0.5)
    d.link("open", "outs", sa="b", sb="t")
    return d


if __name__ == "__main__":
    problems = default_flow().save(FIG / "framework_channel_default")
    print("saved framework_channel_default problems:", len(problems))
