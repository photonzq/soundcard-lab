"""Figures of the plan's section on a zoom spectrum (framework_plan.md, Section 99): one flow diagram for each design
the section weighs.
  framework_zoom_lockin: an FFT of a lock-in demodulator's output, its whole pipeline (limited: its sections keep
      only a sliver of the output rate flat and protected, and the bank's one decimation puts every demodulator at
      the zoom's rate).
  framework_zoom_iq: the lock-in's IQ demodulation alone (its reference and mixing), then a chain of equiripple
      half-band stages of the zoom's own, a complex record transformed and averaged as the spectrum is (good, the
      user's design: the whole span flat and protected for little arithmetic; a chain, a result and a view to
      build).
  framework_zoom_long: one transform of the whole band, as long as the resolution needs, cropped to the span (limited:
      exact, but its memory, planning and data grow with the resolution).
  framework_zoom_goertzel: a Goertzel filter for each line, at the full rate (limited: any lines at any spacing, but
      every line costs a filter at the full rate).
  framework_zoom_record: the user's design of the record (Section 99.7): the chain's outputs in a ring of the newest N,
      a worker thread that transforms the newest n at a fixed rate whether or not the ring is full, the window's
      progress bar, spectrum, spectrogram and 3D view (chosen: the display sharpens as the record fills, and no
      transform holds the processing thread).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs are removed (only the PNG a note embeds is kept).
Run:  python fig_zoom_designs.py [figure name ...]   (all of them without a name)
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
    "ring": ("Input ring, every frame", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "eng": ("Engine stage", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "lock": ("Lock-in bank", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "worker": ("Worker thread", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings or limits",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


def lockin():
    d = Diagram(cols=5, rows=2, verdict="Limited: only a sliver of the output rate is flat and protected, and the "
                "whole bank runs at the zoom's rate", verdict_kind="limited", **GRID)
    d.block("ring", 0, 0, "Input ring", ["every frame at", "the full rate"], role="ring")
    d.block("dem", 1, 0, "Demodulator", ["mixes at the", "centre, then", "its sections"], role="lock")
    d.block("out", 2, 0, "Bank's output", ["X and Y at the", "bank's one rate"], role="lock")
    d.block("fft", 3, 0, "Transform", ["outputs kept,", "windowed and", "transformed"], role="gw")
    d.block("page", 4, 0, "Page", ["shows the", "middle bins"], role="page")
    d.block("flat", 1, 1, "Not flat, not steep", ["sections keep a", "sliver flat and", "protected"], role="limit")
    d.block("rate", 2, 1, "One rate for all", ["every demodulator", "streams at the", "zoom's rate"], role="limit")
    d.link("ring", "dem", sa="r", sb="l")
    d.link("dem", "out", sa="r", sb="l")
    d.link("out", "fft", sa="r", sb="l")
    d.link("fft", "page", sa="r", sb="l")
    d.link("dem", "flat", sa="b", sb="t", kind="control")
    d.link("out", "rate", sa="b", sb="t", kind="control")
    return d


def iq():
    d = Diagram(cols=5, rows=2, verdict="Good: the lock-in's IQ demodulation with a chain of its own keeps the whole "
                "span flat and protected, for little arithmetic", verdict_kind="good", **GRID)
    d.block("ring", 0, 0, "Input ring", ["every frame at", "the full rate"], role="ring")
    d.block("mix", 1, 0, "IQ demodulator", ["the lock-in's", "reference and", "mixing"], role="lock")
    d.block("half", 2, 0, "Half-band stages", ["equiripple,", "each halves", "the rate"], role="eng")
    d.block("last", 3, 0, "Last half-band", ["flat over the", "span, steep", "beyond it"], role="eng")
    d.block("rec", 4, 0, "Record and FFT", ["complex points,", "windowed and", "averaged"], role="eng")
    d.block("cen", 1, 1, "Reference", ["a tone, a fixed", "oscillator or", "a PLL"], role="lock")
    d.block("page", 2, 1, "Page", ["the zoom plot", "with its own", "controls"], role="page")
    d.block("gw", 3, 1, "Gateway", ["relays it as", "the spectrum"], role="gw")
    d.block("res", 4, 1, "Result slot", ["the span's lines", "for every input"], role="eng")
    d.link("ring", "mix", sa="r", sb="l")
    d.link("mix", "half", sa="r", sb="l")
    d.link("half", "last", sa="r", sb="l")
    d.link("last", "rec", sa="r", sb="l")
    d.link("rec", "res", sa="b", sb="t")
    d.link("res", "gw", sa="l", sb="r")
    d.link("gw", "page", sa="l", sb="r")
    d.link("cen", "mix", sa="t", sb="b", kind="control")
    return d


def long_fft():
    d = Diagram(cols=5, rows=2, verdict="Limited: exact, but the transform grows with the resolution, and memory, "
                "planning and data with it", verdict_kind="limited", **GRID)
    d.block("ring", 0, 0, "Input ring", ["every frame at", "the full rate"], role="ring")
    d.block("fft", 1, 0, "Window and FFT", ["of the whole", "band, as long as", "the resolution"], role="eng")
    d.block("crop", 2, 0, "Crop", ["the span's", "bins kept"], role="eng")
    d.block("gw", 3, 0, "Gateway", ["relays it as", "the spectrum"], role="gw")
    d.block("page", 4, 0, "Page", ["the zoom plot"], role="page")
    d.block("grow", 1, 1, "Length grows", ["memory, planning", "and data with", "the resolution"], role="limit")
    d.block("cap", 2, 1, "Longest offered", ["no finer than", "the longest", "transform"], role="limit")
    d.link("ring", "fft", sa="r", sb="l")
    d.link("fft", "crop", sa="r", sb="l")
    d.link("crop", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="r", sb="l")
    d.link("fft", "grow", sa="b", sb="t", kind="control")
    d.link("grow", "cap", sa="r", sb="l", kind="control")
    return d


def goertzel():
    d = Diagram(cols=5, rows=2, verdict="Limited: any lines at any spacing, but every line costs a filter running at "
                "the full rate", verdict_kind="limited", **GRID)
    d.block("ring", 0, 0, "Input ring", ["every frame at", "the full rate"], role="ring")
    d.block("win", 1, 0, "Window", ["over each", "record, at the", "full rate"], role="eng")
    d.block("bank", 2, 0, "Goertzel filters", ["one for each", "line, each at", "the full rate"], role="eng")
    d.block("gw", 3, 0, "Gateway", ["relays it as", "the spectrum"], role="gw")
    d.block("page", 4, 0, "Page", ["the zoom plot"], role="page")
    d.block("cost", 2, 1, "Arithmetic", ["grows with the", "lines times", "the rate"], role="limit")
    d.link("ring", "win", sa="r", sb="l")
    d.link("win", "bank", sa="r", sb="l")
    d.link("bank", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="r", sb="l")
    d.link("bank", "cost", sa="b", sb="t", kind="control")
    return d


def record():
    d = Diagram(cols=5, rows=2, verdict="Chosen, the user's: the display sharpens as the record fills, and no "
                "transform holds the processing thread", verdict_kind="good", **GRID)
    d.block("chain", 0, 0, "Chain output", ["complex samples", "at the output", "rate"], role="eng")
    d.block("ring", 1, 0, "Ring", ["the newest N", "samples, filled", "since a reset"], role="eng")
    d.block("wake", 2, 0, "Worker thread", ["wakes at a fixed", "rate, copies the", "newest n"], role="worker")
    d.block("fft", 3, 0, "Transform", ["window over n,", "padded to N,", "scaled for n"], role="worker")
    d.block("res", 4, 0, "Result slot", ["the span's lines", "with n and N"], role="eng")
    d.block("reset", 1, 1, "Reset", ["new centre, span", "or reference, or", "a break in data"], role="eng")
    d.block("win", 3, 1, "Zoom window", ["spectrum with a", "progress bar,", "spectrogram, 3D"], role="page")
    d.block("gw", 4, 1, "Gateway", ["relays the", "lines"], role="gw")
    d.link("chain", "ring", sa="r", sb="l")
    d.link("ring", "wake", sa="r", sb="l")
    d.link("wake", "fft", sa="r", sb="l")
    d.link("fft", "res", sa="r", sb="l")
    d.link("res", "gw", sa="b", sb="t")
    d.link("gw", "win", sa="l", sb="r")
    d.link("reset", "ring", sa="t", sb="b", kind="control")
    return d


FIGURES = {"framework_zoom_lockin": lockin, "framework_zoom_iq": iq, "framework_zoom_long": long_fft,
           "framework_zoom_goertzel": goertzel, "framework_zoom_record": record}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.unlink()
