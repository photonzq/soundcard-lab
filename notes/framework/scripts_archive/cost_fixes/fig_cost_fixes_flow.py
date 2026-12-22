"""Figure 407 of plan Section 137, framework_cost_fixes_flow: the four costs fixed, a flow diagram with flow_style.py
(the layout check must pass; no numbers in the diagram). The readout's rows share one set of A-weighting gains and its
scope trace is measured once per take; the harmonic fit adds a few sums per frame and forms its matrix once; the
Filters page's FIR responses advance by rotations and its long time responses convolve by FFT. The PNG to
../../figures/, the PDF to ../../research_records/cost_fixes/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "cost_fixes" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "in": ("Input of the work", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "kept": ("Made once, then kept", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "work": ("The remaining work", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
    })
    flow_style.LINES["data"] = ("Values",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Reused",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Built: the same results with each part computed once or by a cheaper route",
                verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("rows", 0, 0, "Spectrum rows", ["the readout's", "measurements"], role="in")
    d.block("gains", 1, 0, "A-weighting", ["gains made once", "per bin spacing"], role="kept")
    d.block("trace", 2, 0, "Scope trace", ["a new take,", "or the same"], role="in")
    d.block("wave", 3, 0, "Waveform readings", ["measured once", "per take and hints"], role="kept")
    d.block("frames", 0, 1, "Harmonic fit", ["a few sums", "per frame"], role="in")
    d.block("gram", 1, 1, "Gram matrix", ["formed once", "from the sums"], role="kept")
    d.block("fir", 2, 1, "Filters page FIR", ["its previews"], role="in")
    d.block("conv", 3, 1, "Responses", ["rotation per tap;", "time responses", "by FFT in blocks"], role="work")
    d.link("rows", "gains", sa="r", sb="l", kind="control")
    d.link("trace", "wave", sa="r", sb="l", kind="control")
    d.link("frames", "gram", sa="r", sb="l")
    d.link("fir", "conv", sa="r", sb="l")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_cost_fixes_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
