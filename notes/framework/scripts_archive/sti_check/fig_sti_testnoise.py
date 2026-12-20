"""Figures 319 to 323 of plan Section 106.9: one flow diagram for each way of making the STI's test noise.
  framework_sti_noise_periodic: a periodic table built when the noise is added (built).
  framework_sti_noise_iir: random noise streamed through a filter fitted to Table A.4 (limited).
  framework_sti_noise_geq: pink noise through the generator's graphic equaliser (limited).
  framework_sti_noise_firstrun: a file made at the first start, as the FFT's wisdom is (limited: it saves nothing).
  framework_sti_noise_shipped: a stored file shipped with the program (set aside by the user).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The PNGs go to ../../figures/,
the PDFs to ../../research_records/sti_check/local/ (git-ignored).
Run:  python fig_sti_testnoise.py [figure name ...]   (all of them without a name)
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
    "eng": ("Engine or gateway step", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "store": ("Kept: table, file", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "user": ("Set by the user", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "out": ("What is played", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Spectrum, samples or values",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Setting or decision",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, top_extra=0.06)


def noise_periodic():
    d = Diagram(cols=4, rows=2, verdict="Built: a periodic table built when the noise is added; exact octave levels, "
                "no file", verdict_kind="good", legend_ncol=2, **GRID)
    d.block("row", 0, 0, "Generator row", ["periodic noise,", "speech spectrum"], role="user")
    d.block("spec", 1, 0, "Spectrum", ["each octave at", "its table level,", "pink within it"], role="eng")
    d.block("tab", 2, 0, "Period table", ["one inverse", "transform, kept", "while it plays"], role="store")
    d.block("out", 3, 0, "Output", ["the period", "played again", "and again"], role="out")
    d.block("seed", 1, 1, "Seed", ["the phases,", "the same on", "every machine"], role="user")
    d.link("row", "spec", sa="r", sb="l")
    d.link("spec", "tab", sa="r", sb="l")
    d.link("tab", "out", sa="r", sb="l")
    d.link("seed", "spec", sa="t", sb="b", kind="control")
    return d


def noise_iir():
    d = Diagram(cols=4, rows=2, verdict="Limited: random noise streamed through a fitted filter; no table, but the "
                "levels miss by the fit and wander", verdict_kind="limited", legend_ncol=2, **GRID)
    d.block("rnd", 0, 0, "Random noise", ["sample by", "sample"], role="eng")
    d.block("filt", 1, 0, "Fitted filter", ["a few sections", "shaped like the", "table"], role="eng")
    d.block("out", 2, 0, "Output", ["a stream, no", "table kept"], role="out")
    d.block("lev", 3, 0, "Levels measured", ["at the listener"], role="eng")
    d.block("err", 1, 1, "Fit and spread", ["octaves off by", "the fit; random", "levels wander"], role="limit")
    d.link("rnd", "filt", sa="r", sb="l")
    d.link("filt", "out", sa="r", sb="l")
    d.link("out", "lev", sa="r", sb="l")
    d.link("filt", "err", sa="b", sb="t")
    return d


def noise_geq():
    d = Diagram(cols=4, rows=2, verdict="Limited: pink noise through the graphic equaliser; nothing new, but the "
                "overlapping bands miss the table", verdict_kind="limited", legend_ncol=2, **GRID)
    d.block("pink", 0, 0, "Pink noise", ["the generator's", "own"], role="eng")
    d.block("geq", 1, 0, "Graphic equaliser", ["the row's filter,", "the table's", "gains typed"], role="user")
    d.block("out", 2, 0, "Output", ["a stream"], role="out")
    d.block("lev", 3, 0, "Levels measured", ["at the listener"], role="eng")
    d.block("err", 1, 1, "Overlap", ["neighbouring", "bands add: the", "octaves miss"], role="limit")
    d.link("pink", "geq", sa="r", sb="l")
    d.link("geq", "out", sa="r", sb="l")
    d.link("out", "lev", sa="r", sb="l")
    d.link("geq", "err", sa="b", sb="t")
    return d


def noise_firstrun():
    d = Diagram(cols=4, rows=2, verdict="Limited: a file made at the first start, as the transform's wisdom is; "
                "it saves nothing the table does not", verdict_kind="limited", legend_ncol=2, **GRID)
    d.block("first", 0, 0, "First start", ["a tool makes", "the noise"], role="eng")
    d.block("file", 1, 0, "Noise file", ["kept in the", "program's folder"], role="store")
    d.block("read", 2, 0, "Read on use", ["from disk"], role="eng")
    d.block("out", 3, 0, "Output", ["the file played"], role="out")
    d.block("cost", 1, 1, "Upkeep", ["a file to find,", "check and make", "again"], role="limit")
    d.link("first", "file", sa="r", sb="l")
    d.link("file", "read", sa="r", sb="l")
    d.link("read", "out", sa="r", sb="l")
    d.link("file", "cost", sa="b", sb="t")
    return d


def noise_shipped():
    d = Diagram(cols=4, rows=2, verdict="Set aside by the user: a stored file shipped with the program takes room "
                "a small board lacks", verdict_kind="bad", legend_ncol=2, **GRID)
    d.block("pkg", 0, 0, "Package", ["a recording of", "the test noise"], role="store")
    d.block("disk", 1, 0, "Disk", ["installed with", "the program"], role="store")
    d.block("read", 2, 0, "Read on use", ["from disk"], role="eng")
    d.block("out", 3, 0, "Output", ["the file played"], role="out")
    d.block("size", 1, 1, "Size", ["room on a", "small board for", "a fixed noise"], role="limit")
    d.link("pkg", "disk", sa="r", sb="l")
    d.link("disk", "read", sa="r", sb="l")
    d.link("read", "out", sa="r", sb="l")
    d.link("disk", "size", sa="b", sb="t")
    return d


FIGURES = {
    "framework_sti_noise_periodic": noise_periodic,
    "framework_sti_noise_iir": noise_iir,
    "framework_sti_noise_geq": noise_geq,
    "framework_sti_noise_firstrun": noise_firstrun,
    "framework_sti_noise_shipped": noise_shipped,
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
