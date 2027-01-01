"""Figures of the plan's section on the cross-spectrum's accumulation in vector instructions (framework_plan.md,
Section 182): one flow diagram for each way the section weighs.
  framework_xspec_simd_plain: way (a), the plain loop as it was, each compiler making its own code of it (good: fast
      enough on every build; MSVC leaves it scalar, and the Android build fuses multiply-adds, so its last bits differ).
  framework_xspec_simd_kernels: way (b), the vector kernels in vector_kernels.cpp, one kind chosen by the processor,
      each giving the plain loop's bits (good: the same bits on every build, and faster; four kernels to keep). Built.
  framework_xspec_simd_contract: way (c), the plain loop kept and xspectrum.cpp compiled without fused multiply-adds
      by GCC and Clang (good: the same bits on every build from one compile option; MSVC's loop stays scalar).
  framework_xspec_simd_threads: way (d), the bins split between two threads (bad: a hand-off at every call for a loop
      too short to gain from it).
  framework_xspec_simd_fft: way (e), the two forward transforms on two threads, each with buffers of its own (limited:
      only a segment's latency shortens; the work is the same, with a worker and buffers to keep).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/xspec_simd/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_xspec_simd_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "xspec_simd" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "data": ("Spectra or averages", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "code": ("Engine code as it stands", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "new": ("Added by the way", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "compiler": ("What a compiler makes of it", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the way is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Values passed on",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Compiled into, chosen from, or what limits the way",) + flow_style.LINES["control"][1:]

CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46
WIDE = 2 * CELL_W + GAP_X
LEFT_COL = (CELL_W / 2) / WIDE


def grid(legend_rows):
    """The diagrams' common grid, with as many legend rows as the legend's two columns need."""
    return dict(cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y, legend_rows=legend_rows, legend_ncol=2,
                top_extra=0.06)


def spectra(d, col=0):
    d.block("spectra", col, 0, "Two spectra", ["X and Y of a", "segment or", "a record"], role="data")


def plain():
    d = Diagram(cols=4, rows=2, verdict="Good: fast enough on every build; MSVC leaves the loop scalar, and the "
                "Android build rounds otherwise", verdict_kind="good", **grid(4))
    spectra(d)
    d.block("acc", 1, 0, "accumulate()", ["the plain loop,", "bin by bin"], role="code")
    d.block("avg", 2, 0, "Averages", ["Gxx, Gyy and", "Gxy per bin"], role="data")
    d.block("est", 3, 0, "Estimates", ["H1, H2 and", "the coherence"], role="data")
    d.block("msvc", 0, 1, "MSVC", ["scalar", "instructions"], role="compiler")
    d.block("gcc", 1, 1, "GCC", ["vectorized", "in part"], role="compiler")
    d.block("clang", 2, 1, "Clang, Android", ["vectorized, with", "fused multiply-", "adds"], role="compiler")
    d.block("bits", 3, 1, "Last bits differ", ["Android's averages", "round otherwise", "than on x86"],
            role="limit")
    d.link("spectra", "acc", sa="r", sb="l")
    d.link("acc", "avg", sa="r", sb="l")
    d.link("avg", "est", sa="r", sb="l")
    d.link("acc", "msvc", sa="b", sb="t", fa=0.25, kind="control")
    d.link("acc", "gcc", sa="b", sb="t", kind="control")
    d.link("acc", "clang", sa="b", sb="t", fa=0.75, kind="control")
    d.link("clang", "bits", sa="r", sb="l", kind="control")
    return d


def kernels():
    d = Diagram(cols=5, rows=2, verdict="Good: the plain loop's bits on every build, and faster; four kernels to "
                "keep", verdict_kind="good", **grid(3))
    spectra(d)
    d.block("acc", 1, 0, "accumulate()", ["the weight, the", "first segment,", "the count"], role="code")
    d.block("kern", 2, 0, "Vector kernel", ["chosen once by", "the processor"], role="new")
    d.block("avg", 3, 0, "Averages", ["Gxx, Gyy and", "Gxy per bin"], role="data")
    d.block("est", 4, 0, "Estimates", ["H1, H2 and", "the coherence"], role="data")
    d.block("kinds", 2, 1, "Four kinds", ["scalar, SSE2,", "AVX and NEON,", "no fused steps"], role="new")
    d.block("more", 3, 1, "More code", ["four kernels, each", "checked against", "the plain loop"],
            role="limit", colspan=2)
    d.link("spectra", "acc", sa="r", sb="l")
    d.link("acc", "kern", sa="r", sb="l")
    d.link("kern", "avg", sa="r", sb="l")
    d.link("avg", "est", sa="r", sb="l")
    d.link("kern", "kinds", sa="b", sb="t", kind="control")
    d.link("kinds", "more", sa="r", sb="l", kind="control")
    return d


def contract():
    d = Diagram(cols=4, rows=2, verdict="Good: the same bits on every build from one compile option; MSVC's loop "
                "stays scalar", verdict_kind="good", **grid(4))
    spectra(d)
    d.block("acc", 1, 0, "accumulate()", ["the plain loop,", "bin by bin"], role="code")
    d.block("avg", 2, 0, "Averages", ["Gxx, Gyy and", "Gxy per bin"], role="data")
    d.block("est", 3, 0, "Estimates", ["H1, H2 and", "the coherence"], role="data")
    d.block("opt", 0, 1, "Compile option", ["no fused steps", "in xspectrum.cpp"], role="new")
    d.block("gnu", 1, 1, "GCC and Clang", ["vectorize it", "without fused", "multiply-adds"], role="compiler")
    d.block("msvc", 2, 1, "MSVC", ["scalar, as", "before"], role="compiler")
    d.block("slow", 3, 1, "No gain in speed", ["the loop as fast", "as it was on", "every build"], role="limit")
    d.link("spectra", "acc", sa="r", sb="l")
    d.link("acc", "avg", sa="r", sb="l")
    d.link("avg", "est", sa="r", sb="l")
    d.link("acc", "gnu", sa="b", sb="t", kind="control")
    d.link("acc", "msvc", sa="b", sb="t", fa=0.75, kind="control")
    d.link("opt", "gnu", sa="r", sb="l", kind="control")
    d.link("msvc", "slow", sa="r", sb="l", kind="control")
    return d


def threads():
    d = Diagram(cols=5, rows=2, verdict="Bad: a second thread to wake and wait for at every call, for a loop too "
                "short to gain from it", verdict_kind="bad", **grid(3))
    spectra(d)
    d.block("split", 1, 0, "accumulate()", ["the bins split", "into two ranges"], role="new")
    d.block("two", 2, 0, "Two threads", ["each folds its", "range into the", "averages"], role="new")
    d.block("avg", 3, 0, "Averages", ["Gxx, Gyy and", "Gxy per bin"], role="data")
    d.block("est", 4, 0, "Estimates", ["H1, H2 and", "the coherence"], role="data")
    d.block("pool", 1, 1, "Worker thread", ["kept waiting", "for each call"], role="new")
    d.block("handoff", 2, 1, "Hand-off per call", ["a wake-up and a wait", "around a short loop;", "the same work"],
            role="limit", colspan=2)
    d.link("spectra", "split", sa="r", sb="l")
    d.link("split", "two", sa="r", sb="l")
    d.link("two", "avg", sa="r", sb="l")
    d.link("avg", "est", sa="r", sb="l")
    d.link("split", "pool", sa="b", sb="t", kind="control")
    d.link("pool", "handoff", sa="r", sb="l", kind="control")
    return d


def fft():
    d = Diagram(cols=5, rows=2, verdict="Limited: a segment's latency shortens, the work does not; a worker and "
                "buffers to keep", verdict_kind="limited", **grid(3))
    d.block("seg", 0, 0, "Two segments", ["x and y, mean", "removed and", "windowed"], role="data")
    d.block("tx", 1, 0, "Transform X", ["on this thread"], role="code")
    d.block("join", 2, 0, "Join", ["wait for the", "transform of Y"], role="new")
    d.block("acc", 3, 0, "accumulate()", ["as built, with", "the kernel"], role="code")
    d.block("avg", 4, 0, "Averages", ["Gxx, Gyy and", "Gxy per bin"], role="data")
    d.block("ty", 1, 1, "Transform Y", ["on a worker, the", "same plan, its", "own buffers"], role="new")
    d.block("lat", 3, 1, "Latency only", ["the same work,", "spread over two", "threads"], role="limit", colspan=2)
    d.link("seg", "tx", sa="r", sb="l")
    d.link("seg", "ty", sa="b", sb="l")
    d.link("tx", "join", sa="r", sb="l")
    d.link("ty", "join", sa="r", sb="b")
    d.link("join", "acc", sa="r", sb="l")
    d.link("acc", "avg", sa="r", sb="l")
    d.link("acc", "lat", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


FIGURES = {"framework_xspec_simd_plain": plain, "framework_xspec_simd_kernels": kernels,
           "framework_xspec_simd_contract": contract, "framework_xspec_simd_threads": threads,
           "framework_xspec_simd_fft": fft}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
