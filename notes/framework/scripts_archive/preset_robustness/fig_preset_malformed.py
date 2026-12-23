"""Figure 432 of plan Section 147: the way of a preset from its file to the engine, and where a malformed one still
crashes or hangs the program (Table 348). Drawn with flow_style.py, whose layout check must pass before the figure is
saved; the blocks carry words only, the numbers stay in the section's text and table.

The PNG (600 dpi) goes to notes/framework/figures, the PDF to the ignored research_records/preset_robustness/local/.

Run:  python fig_preset_malformed.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402  (flow_style chose the Agg backend)

FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "preset_robustness" / "local"
NAME = "framework_preset_malformed_flow"


def main():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "step": ("A step of the load", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
        "fails": ("Where it can crash or hang", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("The preset's values",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Where a step fails",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=5, rows=2, cell_w=1.16, cell_h=0.84, gap_x=0.30, gap_y=0.44, legend_rows=1, legend_ncol=4,
                verdict="Not yet: a malformed preset can still crash or hang the gateway or the engine",
                verdict_kind="bad")
    d.block("file", 0, 0, "The preset file", ["from the list, or", "From a file in", "the browser"], role="step")
    d.block("read", 1, 0, "JSON reading", ["strict: refuses", "what is not JSON;", "takes any depth"], role="step")
    d.block("loader", 2, 0, "The loader", ["checks inputs,", "outputs, Nyquist;", "the rest as given"], role="step")
    d.block("handlers", 3, 0, "The handlers", ["check types and", "most ranges; keep", "some as given"], role="step")
    d.block("engine", 4, 0, "The engine", ["checks most", "values; a few", "from below only"], role="step")
    d.block("big", 0, 1, "A file too large", ["read whole into", "memory: the", "gateway ends"], role="fails")
    d.block("named", 1, 1, "Files it names", ["a table walks for", "ever; a rate or a", "name throws"], role="fails")
    d.block("lists", 2, 1, "Patterns, lists", ["a name pattern or", "long lists hold", "the gateway's lock"],
            role="fails")
    d.block("nested", 3, 1, "Nested values", ["copied by", "recursion: the", "stack overflows"], role="fails")
    d.block("extreme", 4, 1, "Extreme numbers", ["a time constant,", "a frequency, a", "period: hang, end"],
            role="fails")
    d.link("file", "read")
    d.link("read", "loader")
    d.link("loader", "handlers")
    d.link("handlers", "engine")
    d.link("file", "big", sa="b", sb="t", kind="control")
    d.link("loader", "named", sa="b", sb="t", fa=0.3, kind="control")
    d.link("loader", "lists", sa="b", sb="t", fa=0.7, fb=0.7, kind="control")
    d.link("handlers", "nested", sa="b", sb="t", kind="control")
    d.link("engine", "extreme", sa="b", sb="t", kind="control")
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"{NAME}: {len(problems)} layout problems")
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.fig.savefig(FIG / f"{NAME}.png", dpi=600)
    d.fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(d.fig)
    print(f"{NAME}: saved")


if __name__ == "__main__":
    main()
