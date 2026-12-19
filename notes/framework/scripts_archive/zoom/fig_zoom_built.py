"""Plan Figure 266, the zoom spectrum as built (framework_plan.md, Section 99.12): the lock-in bank's tap, the half-band
chain, the ring and the worker thread in the engine, its result slot, the gateway with the settings, frames and rows it
keeps, the zoom window, and the pages that open it; the commands from the window through the gateway to the engine.
Drawn with flow_style.py (its layout check must pass), in the roles of fig_zoom_designs.py; no numbers in the diagram.
The PNG goes into figures/, the PDF is removed (only the PNG a note embeds is kept).

Run:  python fig_zoom_built.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
sys.path.insert(0, str(HERE))
import fig_zoom_designs  # noqa: E402,F401  (its roles and lines, set on import)
from fig_zoom_designs import FIG, GRID  # noqa: E402
from flow_style import Diagram  # noqa: E402


def built():
    d = Diagram(cols=5, rows=3, verdict="Built: one demodulator's zoom, its chain checked against its design and "
                "against SciPy, shown in a window of its own", verdict_kind="good", **GRID)
    d.block("lock", 0, 0, "Lock-in bank", ["its IQ product", "tapped before", "the sections"], role="lock")
    d.block("chain", 1, 0, "Half-band chain", ["equiripple", "stages, kept", "outputs only"], role="eng")
    d.block("ring", 2, 0, "Ring", ["outputs since", "a reset, only", "written"], role="eng")
    d.block("work", 3, 0, "Worker thread", ["records averaged,", "the record in", "progress, rows"], role="worker")
    d.block("slot", 4, 0, "Result slot", ["average, record", "in progress,", "newest rows"], role="eng")
    d.block("cmd", 0, 1, "Commands", ["zoom set, off,", "average; the", "reference"], role="eng")
    d.block("gw", 4, 1, "Gateway", ["settings in its", "state, frames,", "rows kept"], role="gw")
    d.block("pages", 3, 2, "Main, Lock-in", ["open the window;", "the main page's", "cursor"], role="page")
    d.block("win", 4, 2, "Zoom window", ["trace and bar,", "spectrogram,", "3D view"], role="page")
    d.link("lock", "chain", sa="r", sb="l")
    d.link("chain", "ring", sa="r", sb="l")
    d.link("ring", "work", sa="r", sb="l")
    d.link("work", "slot", sa="r", sb="l")
    d.link("slot", "gw", sa="b", sb="t", fa=0.35, fb=0.35)
    d.link("gw", "win", sa="b", sb="t", fa=0.35, fb=0.35)
    d.link("win", "gw", sa="t", sb="b", fa=0.65, fb=0.65, kind="control")
    d.link("gw", "cmd", sa="l", sb="r", kind="control")
    d.link("cmd", "lock", sa="t", sb="b", kind="control")
    d.link("pages", "win", sa="r", sb="l", kind="control")
    return d


if __name__ == "__main__":
    d = built()
    d.legend()
    d.save(FIG / "framework_zoom_built")
    pdf = FIG / "framework_zoom_built.pdf"
    if pdf.exists():
        pdf.unlink()
    print("wrote", FIG / "framework_zoom_built.png")
