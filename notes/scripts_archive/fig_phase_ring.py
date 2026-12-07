"""Figure: the ring buffer that keeps every sample's index, from the device packet to the lock-in reference.

The capture thread compares each packet's device position with its own 64-bit write count, fills a gap with zero
samples so that the count stays equal to the device's sample index, and writes the samples and a block record (first
index, device position, time stamp, frame count, flags) into the ring. Lossless readers (processing, recorder) each
keep their own 64-bit read count; a lossy reader (the Python tap) detects from the counts how many samples it missed.
The lock-in computes its reference phase from the sample index with an integer oscillator.

Writes figures/phase_ring.png (600 dpi) and .pdf with flow_style.py; the layout check must pass.
Run:  python fig_phase_ring.py
"""

from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "phase_ring"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "os": ("Operating-system audio interface", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "native": ("Engine thread (C++)", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "store": ("Shared memory", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "python": ("Python", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples with their index",) + flow_style.LINES["data"][1:]
flow_style.LINES["optional"] = ("Optional",) + flow_style.LINES["optional"][1:]


def build():
    d = Diagram(cols=5, rows=3, cell_w=1.10, cell_h=0.86, gap_x=0.30, gap_y=0.30,
                verdict="Suggested: one 64-bit sample index from the device position to the lock-in; the reference "
                        "phase is computed, never accumulated", verdict_kind="good", legend_rows=2, legend_ncol=3)
    d.block("dev", 0, 0, "Device packet", ["frames, device", "position, time", "stamp, flags"], role="os")
    d.block("cap", 1, 0, "Capture thread", ["compares position", "with its count;", "fills gaps with", "zeros"],
            role="native")
    d.block("ring", 2, 0, "Ring buffer", ["samples and", "block records;", "64-bit write", "count; slot is", "count modulo",
                                          "size"], role="store", rowspan=3)
    d.block("proc", 3, 0, "Processing", ["lossless reader", "with its own", "64-bit count"], role="native")
    d.block("lock", 4, 0, "Lock-in", ["reference phase", "from the index,", "integer", "oscillator"],
            role="native")
    d.block("rec", 3, 1, "Recorder", ["lossless reader"], role="native")
    d.block("tap", 3, 2, "Python tap", ["lossy reader;", "knows how many", "samples it missed"], role="python")
    d.link("dev", "cap")
    d.link("cap", "ring", fb=0.83)
    d.link("ring", "proc", fa=0.83)
    d.link("proc", "lock")
    d.link("ring", "rec", fa=0.5)
    d.link("ring", "tap", fa=0.17, kind="optional")
    return d


if __name__ == "__main__":
    problems = build().save(OUT)
    print("saved", OUT.with_suffix(".png"), "problems:", len(problems))
