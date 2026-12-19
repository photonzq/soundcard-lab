"""waterfall_page_check.js: three counts of a repaint that assumed it draws only the stack's n slices (the run on the
Linux machine, 2026-12-19: 25 for 20, 50 for 40, 15 for 7). A repaint draws the stack and the slices past its front
that the window holds (plan Section 80.8), min(slices held from i0, n + spill), which drawnNow() reads from the page's
own geometry; the gradient checks take it once (lines) and twice (filled), the Z range's check the same for its
seven. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "waterfall_page_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
pairs = [
    ("""const grads = ops.slice(ops.map(o => o.name).lastIndexOf("clearRect")).filter(o => o.name === "createLinearGradient");
check("by level: a gradient per slice for the line, lines filled plain (gradients)", grads.length, 20, 0);""",
     """const grads = ops.slice(ops.map(o => o.name).lastIndexOf("clearRect")).filter(o => o.name === "createLinearGradient");
// the slices a repaint draws: the stack's and those past its front the window holds (plan Section 80.8)
const drawnNow = () => run("Math.min(slices.length - geometry(plot).i0, geometry(plot).n + spill(geometry(plot)))");
check("by level: a gradient per slice drawn for the line, lines filled plain (gradients)", grads.length, drawnNow(), 0);"""),
    ("""check("by level, filled: two gradients per slice, line and fill (gradients)",
      ops.slice(ops.map(o => o.name).lastIndexOf("clearRect")).filter(o => o.name === "createLinearGradient").length, 40, 0);""",
     """check("by level, filled: two gradients per slice drawn, line and fill (gradients)",
      ops.slice(ops.map(o => o.name).lastIndexOf("clearRect")).filter(o => o.name === "createLinearGradient").length,
      2 * drawnNow(), 0);"""),
    ("""check("  every one of the seven drawn again, back to front (fills)", zrep.filter(o => o.name === "fill").length, 7, 0);""",
     """check("  the seven drawn again, back to front, and the older ones past their front (fills)",
      zrep.filter(o => o.name === "fill").length, drawnNow(), 0);"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:80])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")

# Second pass (the same run): a slice after a break is drawn in the marker colour, with no gradient, so the gradient
# checks count the slices drawn less those with a break (gradedNow); the history's third slice, flagged, now lies past
# the front and is drawn.
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
pairs = [
    ("""check("by level: a gradient per slice drawn for the line, lines filled plain (gradients)", grads.length, drawnNow(), 0);""",
     """// a slice after a break is drawn in the marker colour, with no gradient
const gradedNow = () => drawnNow() - run(`slices.slice(geometry(plot).i0, geometry(plot).i0 + ${drawnNow()})` +
                                         ".filter(s => s.brk).length");
check("by level: a gradient per slice drawn for the line, none after a break, lines filled plain (gradients)",
      grads.length, gradedNow(), 0);"""),
    ("""      2 * drawnNow(), 0);""",
     """      2 * gradedNow(), 0);"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("second pass, not found once: " + a[:80])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited (second pass)")
