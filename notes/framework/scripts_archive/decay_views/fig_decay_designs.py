"""Figures 375 and 376 of plan Section 122: the two places the decay views of an impulse response can be computed, as
flow diagrams (flow_style.py, its layout check passing; no numbers in them; PNG to ../../figures/ at 600 dpi, PDF to
../../research_records/decay_views/local/):

  375  framework_decay_gateway  the gateway computes the slices from the impulse it keeps, on the pop-up's request,
                                as it computes the gate and the room parameters (suggested)
  376  framework_decay_page     the page computes them from the samples it fetched, with an FFT and a wavelet of its
                                own (limited)

Run:  python fig_decay_designs.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIGURES = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "decay_views" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("FRA page and its pop-up", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "data": ("The impulse response", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "gw": ("Gateway", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "check": ("Checks", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Numbers",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Request or test",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


def gateway_design():
    d = Diagram(cols=5, rows=2, verdict="Suggested: the gateway computes the slices from the impulse it keeps, on the "
                "pop-up's request, as it computes the gate", verdict_kind="good", **GRID)
    d.block("popup", 0, 0, "Decay pop-up", ["the view and", "its settings,", "from the panel"], role="page")
    d.block("imp", 1, 1, "Impulse kept", ["the run's", "samples, as the", "room uses them"], role="data")
    d.block("calc", 2, 0, "Slices", ["a transform per", "slice, or a", "wavelet per point"], role="gw")
    d.block("reply", 3, 0, "Reply", ["slices against", "frequency, in", "levels"], role="gw")
    d.block("draw", 4, 0, "Drawing", ["slices one", "behind another,", "a cursor"], role="page")
    d.block("checks", 3, 1, "Checks", ["made-up modes", "of known decay;", "the page's"], role="check")
    d.link("popup", "calc", sa="r", sb="l", kind="control", label="asks")
    d.link("imp", "calc", sa="t", sb="b")
    d.link("calc", "reply", sa="r", sb="l")
    d.link("reply", "draw", sa="r", sb="l")
    d.link("checks", "reply", sa="t", sb="b", kind="control", label="tests")
    return d


def page_design():
    d = Diagram(cols=5, rows=2, verdict="Limited: the page needs an FFT and a wavelet of its own, and works out every "
                "slice again at each change", verdict_kind="limited", **GRID)
    d.block("popup", 0, 0, "Decay pop-up", ["the view and", "its settings,", "from the panel"], role="page")
    d.block("samples", 1, 1, "Samples", ["fetched by the", "page for its", "impulse plot"], role="data")
    d.block("calc", 2, 0, "Slices", ["in the browser,", "an FFT and a", "wavelet anew"], role="limit")
    d.block("draw", 3, 0, "Drawing", ["slices one", "behind another,", "a cursor"], role="page")
    d.block("checks", 4, 0, "Checks", ["Node only, no", "C++ reference", "beside them"], role="check")
    d.link("popup", "calc", sa="r", sb="l", kind="control", label="asks")
    d.link("samples", "calc", sa="t", sb="b")
    d.link("calc", "draw", sa="r", sb="l")
    d.link("checks", "draw", sa="l", sb="r", kind="control", label="tests")
    return d


DIAGRAMS = {"framework_decay_gateway": gateway_design, "framework_decay_page": page_design}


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
