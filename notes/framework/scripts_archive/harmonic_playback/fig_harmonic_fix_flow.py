"""Figure 399 of plan Section 133.4, framework_harmonic_fix_flow: the harmonic playback's fix as built, a flow diagram
with flow_style.py (the layout check must pass; no numbers in the diagram). The budget lowers the sources' bands at
each block when together they would play more than it; harmonic_value sums by four chains, the AVX2 and FMA copy where
the processor has it; the render thread times the block and the engine's console names a slow one. The PNG to
../../figures/, the PDF to ../../research_records/harmonic_playback/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "harmonic_playback" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "src": ("Sources", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
        "eng": ("Render thread", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "main": ("Engine's main loop", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "out": ("Result", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("Harmonics or samples",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Timing",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2,
                verdict="Built: the sum runs faster, the sources share a budget, and a slow block is named",
                verdict_kind="good", legend_ncol=2, cell_w=1.18, cell_h=0.84, gap_x=0.40, gap_y=0.46,
                legend_rows=3, top_extra=0.06)
    d.block("src", 0, 0, "Sources", ["filtered waves,", "modulated waves,", "harmonic tables"], role="src")
    d.block("budget", 1, 0, "Budget", ["each block: bands", "lowered if together", "above it"], role="eng")
    d.block("sum", 2, 0, "Harmonic sum", ["four chains;", "AVX2 and FMA", "where present"], role="eng")
    d.block("out", 3, 0, "Output", ["the block's", "samples"], role="out")
    d.block("time", 2, 1, "Block timed", ["longer than", "it lasts?"], role="eng")
    d.block("log", 3, 1, "Console line", ["names the", "generator"], role="main")
    d.link("src", "budget", sa="r", sb="l")
    d.link("budget", "sum", sa="r", sb="l")
    d.link("sum", "out", sa="r", sb="l")
    d.link("sum", "time", sa="b", sb="t", kind="control")
    d.link("time", "log", sa="r", sb="l", kind="control")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_harmonic_fix_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
