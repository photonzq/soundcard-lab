"""Figure 470 of plan Section 158: the double-precision FFT of an AArch64 build with PFFFT, a proposal.

The callers keep fft.h as it is. A plan for a length that PFFFT transforms (2^a 3^b 5^c with a >= 5, every power of two
from 32 on) holds a PFFFT setup, which several threads may share; a plan for any other length holds a pocketfft plan,
as today. The PFFFT forward transform writes its ordered output and the Nyquist term is moved to the slot fft.h gives
it; the inverse packs the half spectrum into N doubles, transforms with a scratch array and scales by 1/N. Both
paths deliver fft.h's layout. Uses flow_style.py, whose layout check must pass. The PNG (600 dpi) goes to
notes/framework/figures, the PDF to the ignored research_records/fft_neon/local/.

Run:  python fig_fft_neon.py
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
LOCAL = FW / "research_records" / "fft_neon" / "local"
NAME = "framework_fft_neon_backend"


def main():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "asis": ("As it is today", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
        "new": ("New in an AArch64 build", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("Plans or data",) + flow_style.LINES["data"][1:]
    flow_style.LINES["control"] = ("Chosen by the length",) + flow_style.LINES["control"][1:]
    d = Diagram(cols=4, rows=2, cell_w=1.40, cell_h=0.92, gap_x=0.62, gap_y=0.42, top_extra=0.24,
                bottom_extra=0.24, legend_rows=2, legend_ncol=2,
                verdict="Open: PFFFT for its lengths, pocketfft for the rest, fft.h unchanged", verdict_kind="open")
    d.block("call", 0, 0, "Callers", ["spectrum, correlation,", "zoom, FRA, filters:", "fft.h as it is"],
            role="asis", rowspan=2)
    d.block("pf", 1, 0, "PFFFT setup", [r"$n = 2^a 3^b 5^c,\ a \geq 5$;", "read-only, shared", "by every thread"],
            role="new")
    d.block("pk", 1, 1, "pocketfft plan", ["any other length,", "as today"], role="asis")
    d.block("pft", 2, 0, "PFFFT transforms", ["NEON doubles; Nyquist", "moved; the inverse", "packed, with a",
                                              "scratch, times 1/N"], role="new")
    d.block("pkt", 2, 1, "pocketfft transforms", ["scalar for one", "transform, as today"], role="asis")
    d.block("out", 3, 0, "fft.h's layout", ["N/2 + 1 complex", "values forward,", "N samples back"],
            role="asis", rowspan=2)
    cb = d.blocks["call"]
    for key, label in (("pf", "PFFFT's n"), ("pk", "other n")):
        bb = d.blocks[key]
        d.link("call", key, fa=(bb.y + bb.h / 2 - cb.y) / cb.h, label=label, kind="control")
    d.link("pf", "pft")
    d.link("pk", "pkt")
    ob = d.blocks["out"]
    for key in ("pft", "pkt"):
        bb = d.blocks[key]
        d.link(key, "out", fb=(bb.y + bb.h / 2 - ob.y) / ob.h)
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
