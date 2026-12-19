"""waterfall.js: the slices that have left the front of the stack keep sinking down and to the left with each new slice
until they have left the picture, in a repaint as in the shift (the user's report: the pile at the bottom left
"retracted" periodically). Before, a repaint of every slice once every n new slices, and whenever the slices stopped
for 1 s, drew only the stack's n slices, so the pile of slices past the front vanished at once and grew again.
Now the window keeps, besides the stack, the slices past its front that still show (spill), the repaint draws them
too, and the repaint every n slices, whose only purpose was to clear them, is gone. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "web" / "waterfall.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

pairs = [
    ("""// (the stroke first, then the fill, which so lies behind its own line). Every slice is drawn again, back to front with
// source-over (design A), after a change of the settings, the plot's size or the main page's units or axis; once N new
// slices have come, since the slices that left the front cover parts of the stack until they have scrolled out; and
// once when no new slice has come for 1 s.""",
     """// (the stroke first, then the fill, which so lies behind its own line). A slice that leaves the front goes on sinking
// down and to the left with each new slice until it has left the picture (spill): the window keeps those slices too,
// so that a repaint shows them where the shift has them and the pile at the bottom left moves all the way out instead
// of vanishing at each repaint (framework_plan.md, Section 80.8). Every slice is drawn again, back to front with
// source-over (design A), after a change of the settings, the plot's size or the main page's units or axis, and once
// when no new slice has come for 1 s."""),
    ("""let repaintDue = true;  // every slice to be drawn again at the next draw
let sinceRepaint = 0;   // slices added by the shift since every slice was last drawn
""",
     """let repaintDue = true;  // every slice to be drawn again at the next draw
"""),
    ("""// The frequency axis over the front slice's Mw columns (plot.js, freqAxisOf): logarithmic or linear as the window's""",
     """// The places past the front of the stack whose slice still shows (Section 80.8): a slice at place k (0 at the back) has
// its baseline at y0 + k dy, its full height hs above it and its left end at (n - 1 - k) dx, so the j-th place past the
// front, k = n - 1 + j, still shows while j dy < hs + the line's width (its top above the picture's last row) and
// j dx < Mw (its right end right of the picture's left edge).
function spill(g) {
    const line = Math.max(1, Math.round(g.dpr));
    const down = Math.ceil((g.hs + line) / g.dy), left = g.dx > 0 ? Math.ceil(g.Mw / g.dx) : Infinity;
    return Math.max(0, Math.min(down, left));
}
// The slices kept: those the Z range draws from i0, and those past the front that still show; at least N.
const keepCount = () => {
    const g = geometry(plot);
    return Math.max(N(), g.i0 + g.n + spill(g));
};

// The frequency axis over the front slice's Mw columns (plot.js, freqAxisOf): logarithmic or linear as the window's"""),
    ("""// Every slice drawn again, back to front with source-over (plan Section 80.3, design A): slice i0 + k at place k.
function repaint(g, C, sc, L, key) {
    pic = canvasOf(g.W, g.H, pic);
    spare = canvasOf(g.W, g.H, spare);
    const cx = pic.cx;
    cx.globalCompositeOperation = "source-over";
    cx.clearRect(0, 0, g.W, g.H);
    const h = new Float32Array(g.Mw), n = Math.min(slices.length - g.i0, g.n);
    for (let k = 0; k < n; k++) {
        const s = slices[g.i0 + k];
        drawSlice(cx, g, k, heights(s, C, sc, h), styles(cx, L, g.y0 + k * g.dy, g.hs, s.brk), false);
    }
    picKey = key;
    sinceRepaint = 0;
    repaintDue = false;
}""",
     """// Every slice drawn again, back to front with source-over (plan Section 80.3, design A): slice i0 + k at place k, the
// stack's n and the places past its front that still show (spill), where the shift has them.
function repaint(g, C, sc, L, key) {
    pic = canvasOf(g.W, g.H, pic);
    spare = canvasOf(g.W, g.H, spare);
    const cx = pic.cx;
    cx.globalCompositeOperation = "source-over";
    cx.clearRect(0, 0, g.W, g.H);
    const h = new Float32Array(g.Mw), n = Math.min(slices.length - g.i0, g.n + spill(g));
    for (let k = 0; k < n; k++) {
        const s = slices[g.i0 + k];
        drawSlice(cx, g, k, heights(s, C, sc, h), styles(cx, L, g.y0 + k * g.dy, g.hs, s.brk), false);
    }
    picKey = key;
    repaintDue = false;
}"""),
    ("""// A new slice (design B): every slice one slice older, so the picture moves one step toward the front, and the slice
// that now comes to the back, slice i0 (the new one itself while Z starts at the newest), is drawn there behind what
// is there. Where the picture cannot take it so (none yet, or drawn with other settings), or once n slices have been
// added so since every slice was drawn, every slice is drawn again at the next draw.
function addSlice(slice) {
    const N0 = N();
    slices.unshift(slice);
    if (slices.length > N0) slices.length = N0;
    lastSliceAt = performance.now();
    stoppedDrawn = false;
    if (repaintDue || !pic || !src || !context) { repaintDue = true; return; }
    const g = geometry(plot);
    if (++sinceRepaint >= g.n) { repaintDue = true; return; }
    const C = columns(g), sc = scale(), L = look();""",
     """// A new slice (design B): every slice one slice older, so the picture moves one step toward the front, the slices past
// the front sinking on until they leave it, and the slice that now comes to the back, slice i0 (the new one itself
// while Z starts at the newest), is drawn there behind what is there. Where the picture cannot take it so (none yet,
// or drawn with other settings), every slice is drawn again at the next draw.
function addSlice(slice) {
    slices.unshift(slice);
    const keep = keepCount();
    if (slices.length > keep) slices.length = keep;
    lastSliceAt = performance.now();
    stoppedDrawn = false;
    if (repaintDue || !pic || !src || !context) { repaintDue = true; return; }
    const g = geometry(plot);
    const C = columns(g), sc = scale(), L = look();"""),
    ("""        else if (id === "wf-slices") {
            if (slices.length > N()) slices.length = N();
            else wantHistory("more");
        }""",
     """        else if (id === "wf-slices") {
            if (slices.length > keepCount()) slices.length = keepCount();
            if (slices.length < N()) wantHistory("more");
        }"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:80])
    s = s.replace(a, b)
if "sinceRepaint" in s:
    sys.exit("sinceRepaint is still used")
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
