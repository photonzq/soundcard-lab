"""Figure 325 of plan Section 106.10: a flow diagram of the STI as built, from the FRA page's impulse response and the
levels of the Levels dialog to the panel. Drawn with flow_style.py (the layout check must pass); no numbers in the
diagram. The PNG to ../../figures/framework_sti_built.png, the PDF to the git-ignored
../../research_records/sti_check/local/.
Run:  python fig_sti_built.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "sti_check" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "meas": ("Measured on the FRA page", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "eng": ("Gateway step", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "user": ("Set by the user", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "out": ("What the page shows", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Response, samples or levels",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, top_extra=0.06)


def sti_built():
    d = Diagram(cols=5, rows=2, verdict="Built: the STI of the FRA page's impulse response, with the levels from "
                "their sources", verdict_kind="good", legend_ncol=2, **GRID)
    d.block("run", 0, 0, "FRA run", ["the impulse", "response, the", "room's range"], role="meas")
    d.block("filt", 1, 0, "Octave filters", ["steep, run on", "the reversed", "response"], role="eng")
    d.block("mtf", 2, 0, "Transfer", ["at the", "modulation", "frequencies"], role="eng")
    d.block("apply", 3, 0, "Levels applied", ["noise; masking", "and threshold", "in sound pressure"], role="eng")
    d.block("panel", 4, 0, "STI panel", ["value, octaves,", "transfer plot,", "Save STI"], role="out")
    d.block("dlg", 0, 1, "Levels dialog", ["sources, time;", "saved in", "presets"], role="user")
    d.block("meter", 1, 1, "Octave meter", ["response input", "or a recording"], role="eng")
    d.block("units", 2, 1, "Units", ["sound pressure", "with a calibration,", "else relative"], role="eng")
    d.block("lev", 3, 1, "Levels", ["measured, typed", "or the curve;", "speech alone"], role="eng")
    d.link("run", "filt", sa="r", sb="l")
    d.link("filt", "mtf", sa="r", sb="l")
    d.link("mtf", "apply", sa="r", sb="l")
    d.link("apply", "panel", sa="r", sb="l")
    d.link("dlg", "meter", sa="r", sb="l")
    d.link("meter", "units", sa="r", sb="l")
    d.link("units", "lev", sa="r", sb="l")
    d.link("lev", "apply", sa="t", sb="b")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_sti_built"
    sti_built().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
