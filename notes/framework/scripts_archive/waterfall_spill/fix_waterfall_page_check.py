"""waterfall_page_check.js for the slices past the front (framework_plan.md, Section 80.8): the section "every slice
again once N slices have been added" becomes "the slices past the front": the 20th new slice after the change is
shifted in like the others, the places past the front that still show are ceil((hs + line) / dy) (or the left
edge's limit), the window keeps the stack's slices and those, and a repaint draws them all; the later counts of
repainted slices take the same number. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "waterfall_page_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

pairs = [
    ("""// ---- every slice again after N slices added so ----------------------------------------------------------------------
console.log("every slice again once N slices have been added");
setSel("wf-slices", 20);
check("20 slices: a hello asks for 20 more from the main page (slices asked)", hellos().at(-1).m.slices, 20, 0);
deliver(rowsMsg(Array.from({length: 19}, (_, i) => -45 + i)));
let shifts = 0;
for (const c of canvases) if (c.ctx) shifts += c.ctx.ops.filter(o => o.name === "drawImage" && o.args[1] < 0).length;
const sinceRep = run("sinceRepaint");
check("after the change every slice was drawn again, then 19 new slices each shifted (since the repaint)",
      sinceRep, 19, 0);
deliver(rowsMsg([-20]));
check("the 20th: every slice drawn again instead (since the repaint)", run("sinceRepaint"), 0, 0);
check("  the 20 slices of the stack, back to front with source-over (fills)",
      run("pic").cx.ops.filter(o => o.name === "fill" && o.op === "source-over").length >= 20 ? 20 : -1, 20, 0);
check("  the stack holds N = 20 slices (slices)", run("slices.length"), 20, 0);""",
     """// ---- the slices past the front: they sink out, in the shift as in a repaint (Section 80.8) ---------------------------
console.log("the slices past the front of the stack");
setSel("wf-slices", 20);
check("20 slices: a hello asks for 20 more from the main page (slices asked)", hellos().at(-1).m.slices, 20, 0);
deliver(rowsMsg(Array.from({length: 19}, (_, i) => -45 + i)));
deliver(rowsMsg([-20]));
const g20 = run("geometry(plot)"), spill20 = run("spill(geometry(plot))");
const lineW = Math.max(1, Math.round(g20.dpr));
check("the places past the front that still show: ceil((hs + line) / dy), or fewer at the left edge (places)",
      spill20, Math.min(Math.ceil((g20.hs + lineW) / g20.dy), g20.dx > 0 ? Math.ceil(g20.Mw / g20.dx) : Infinity), 0);
const ops20 = run("pic").cx.ops, fromClear = ops20.slice(ops20.map(o => o.name).lastIndexOf("clearRect"));
check("the 20th new slice is shifted in like the others, no repaint every N slices (fills since the clear)",
      fromClear.filter(o => o.name === "fill").length, 1, 0);
const kept20 = Math.min(26, 20 + spill20);  // 6 slices before, 20 new
check("the slices kept: the stack's 20 and those past its front that still show (slices)", run("slices.length"), kept20,
      0);"""),
    ("""check("1.5 s without a slice: every slice drawn again once (fills added)",
      run("pic").cx.ops.filter(o => o.name === "fill").length - fillsBefore, 20, 0);
intervals.forEach(fn => fn());
flush();
check("  and not again at the next second (fills added)",
      run("pic").cx.ops.filter(o => o.name === "fill").length - fillsBefore, 20, 0);""",
     """check("1.5 s without a slice: every slice drawn again once, those past the front too (fills added)",
      run("pic").cx.ops.filter(o => o.name === "fill").length - fillsBefore, kept20, 0);
intervals.forEach(fn => fn());
flush();
check("  and not again at the next second (fills added)",
      run("pic").cx.ops.filter(o => o.name === "fill").length - fillsBefore, kept20, 0);"""),
    ("""check("  every slice drawn again for it (fills added)", run("pic").cx.ops.filter(o => o.name === "fill").length - fillsLog,
      run("Math.min(slices.length, N())"), 0);""",
     """check("  every slice drawn again for it (fills added)", run("pic").cx.ops.filter(o => o.name === "fill").length - fillsLog,
      run("Math.min(slices.length, N() + spill(geometry(plot)))"), 0);"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:80])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
