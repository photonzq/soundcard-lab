"""Figures 339 to 341 of plan Section 106.11: one flow diagram for each way to keep the direct sound's band energy
that the backward octave filters move before the start, for the STI and for the room parameters of Section 47.
  framework_sti_fix_zeros:   zeros placed before the start (suggested)
  framework_sti_fix_before:  the record's own samples before the start (limited)
  framework_sti_fix_forward: the octave filters run forward (limited)
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The PNGs go to ../../figures/,
the PDFs to ../../research_records/sti_check/local/ (git-ignored).
Run:  python fig_sti_cross_fix.py [figure name ...]   (all of them without a name)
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
    "out": ("Result", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Response, samples or energy",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Setting or decision",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, top_extra=0.06)


def fix_zeros():
    d = Diagram(cols=5, rows=2, verdict="Suggested: zeros before the start keep the direct sound's band energy "
                "and read nothing earlier", verdict_kind="good", legend_ncol=2, **GRID)
    d.block("imp", 0, 0, "Response", ["from the start", "to the end"], role="meas")
    d.block("pad", 1, 0, "Zeros", ["placed before", "the start"], role="eng")
    d.block("filt", 2, 0, "Octave filter", ["run backward", "over both"], role="eng")
    d.block("energy", 3, 0, "Energy", ["the zeros' part", "counted at", "the start"], role="eng")
    d.block("res", 4, 0, "STI and room", ["transfer, C50,", "D50, Ts, EDT"], role="out")
    d.block("len", 1, 1, "Length", ["fixed, or each", "octave's ringing"], role="user")
    d.link("imp", "pad", sa="r", sb="l")
    d.link("pad", "filt", sa="r", sb="l")
    d.link("filt", "energy", sa="r", sb="l")
    d.link("energy", "res", sa="r", sb="l")
    d.link("len", "pad", sa="t", sb="b", kind="control")
    return d


def fix_before():
    d = Diagram(cols=5, rows=2, verdict="Limited: the record's own samples before the start bring what lies there "
                "into the octaves", verdict_kind="limited", legend_ncol=2, **GRID)
    d.block("imp", 0, 0, "Response", ["from an earlier", "point to the end"], role="meas")
    d.block("filt", 1, 0, "Octave filter", ["run backward"], role="eng")
    d.block("energy", 2, 0, "Energy", ["from the", "earlier point"], role="eng")
    d.block("res", 3, 0, "STI and room", ["transfer, C50,", "D50, Ts, EDT"], role="out")
    d.block("lim", 1, 1, "Before the start", ["noise, and a", "sweep's harmonic", "responses"], role="limit")
    d.link("imp", "filt", sa="r", sb="l")
    d.link("filt", "energy", sa="r", sb="l")
    d.link("energy", "res", sa="r", sb="l")
    d.link("imp", "lim", sa="b", sb="l", via=None)
    return d


def fix_forward():
    d = Diagram(cols=5, rows=2, verdict="Limited: forward filters keep the direct sound but add their ringing to "
                "the decay", verdict_kind="limited", legend_ncol=2, **GRID)
    d.block("imp", 0, 0, "Response", ["from the start", "to the end"], role="meas")
    d.block("filt", 1, 0, "Octave filter", ["run forward"], role="eng")
    d.block("energy", 2, 0, "Energy", ["from the start"], role="eng")
    d.block("res", 3, 0, "STI and room", ["transfer, C50,", "D50, Ts, EDT"], role="out")
    d.block("lim", 1, 1, "Ringing", ["the filter's own", "decay after each", "sound"], role="limit")
    d.link("imp", "filt", sa="r", sb="l")
    d.link("filt", "energy", sa="r", sb="l")
    d.link("energy", "res", sa="r", sb="l")
    d.link("filt", "lim", sa="b", sb="t")
    return d


FIGURES = {
    "framework_sti_fix_zeros": fix_zeros,
    "framework_sti_fix_before": fix_before,
    "framework_sti_fix_forward": fix_forward,
}


def main():
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    bad = []
    for name in names:
        d = FIGURES[name]()
        try:
            d.save(LOCAL / name)
        except SystemExit as e:
            bad.append(str(e))
            continue
        png = LOCAL / (name + ".png")
        (FIG / (name + ".png")).write_bytes(png.read_bytes())
        png.unlink()
        print("wrote", name)
    if bad:
        sys.exit("; ".join(bad))


if __name__ == "__main__":
    main()
