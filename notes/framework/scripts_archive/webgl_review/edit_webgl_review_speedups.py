"""One-off edit: the speedups of notes/framework/webgl_drawing_review.md that the user asked to have built where they
make sense, with their checks, in three fixes after the review's items.

Item 1, frontend/web/app.js (the main page's spectrogram): linear Auto from each row's largest level, kept with its slot
  as the row arrives (sgReset, sgAddRows): sgPrepare takes the largest of the kept rows' maxima, at most 4096 values,
  instead of every bin of every row at every draw (4096 x 1025 at a 2048-point FFT); a peak overwritten with its row
  leaves the scale as before. A new high leaves sg.key alone in sgAddRows: sgPrepare recomputes Auto's top at every
  draw and its key holds that top, so the scale follows at the next draw while the next batch's rows go on being
  written (with WebGL into the texture, in 2D painted, then repainted with the new scale at the draw); clearing the key
  had made the next batch unpainted and forced a rebuild of every row. frontend/checks/page_logic_check.js: its checks.
Item 2, app.js: the levels keyed by the frequency columns alone (F, f0, fw) instead of the plot's placement, so that a
  change of the time axis's extent (a panel minimized beside the spectrogram, a window resized along it) keeps every
  row's reduction, in WebGL (glColKey) and in 2D (sg.key); and WebGL's rebuild reduces each kept row straight into its
  slot of the texture's store (rowTarget), uploaded at the flush in one or two runs, instead of an array of the whole
  ring beside the store copied in and sent whole. page_logic_check.js: the check of the key under a change of the time
  axis alone.
Item 3, frontend/web/waterfall.js (the 3D waterfall window): the one-second timer asks for a frame only when what the
  frame shows changes with time (the slices drawn again once after they stopped, the stale mark coming; a new row's
  frame takes the mark away); it had redrawn every slice each second while the window held a source.
  frontend/checks/waterfall_page_check.js: its checks.

Arguments: the repository root (every fix applied in turn to the four files in place, as they were edited), or --file
PATH KEY to apply one fix's edits of one file to the file at PATH (KEY: app1, app2, page1, page2, waterfall3, wf3), for
the commits, one a fix, built from HEAD's text. Each old text must occur exactly once.
"""
import sys
from pathlib import Path

APP1 = [  # item 1: linear Auto from the rows' maxima; a new high leaves the key
    ("""    sg.rows = new Float32Array(sg.cap * bins);
    sg.flags = new Uint8Array(sg.cap);
""", """    sg.rows = new Float32Array(sg.cap * bins);
    sg.flags = new Uint8Array(sg.cap);
    sg.rowMax = new Float32Array(sg.cap);  // each slot's largest level, kept as its row arrives (linear Auto's top)
"""),
    ("""    // Auto follows all bins in the retained history, including those outside the displayed frequency band.
    // Check before reusing the scale below. Overwriting the oldest row can remove the peak without a new high.
    if (s.lin && s.auto && sg.count > 0) {  // Auto's top from the rows kept (Section 96)
        let max = -Infinity;
        for (let j = 0; j < sg.count; j++) {
            const b0 = ((sg.head - sg.count + j + sg.cap) % sg.cap) * sg.bins;
            for (let i = 0; i < sg.bins; i++) if (sg.rows[b0 + i] > max) max = sg.rows[b0 + i];
        }
""", """    // Auto follows all bins in the retained history, including those outside the displayed frequency band: the largest
    // of the rows' maxima, each kept with its slot as the row arrives (sgAddRows), so that a peak overwritten with its
    // row leaves the scale and tied peaks stay. Checked at every draw before the scale is reused below.
    if (s.lin && s.auto && sg.count > 0) {  // Auto's top from the rows kept (Section 96)
        let max = -Infinity;
        for (let j = 0; j < sg.count; j++) {
            const m = sg.rowMax[(sg.head - sg.count + j + sg.cap) % sg.cap];
            if (m > max) max = m;
        }
"""),
    ("""    for (let j = 0; j < nrows; j++) {
        sg.rows.set(data.subarray(j * bins, (j + 1) * bins), sg.head * bins);
        sg.flags[sg.head] = flags[j];
""", """    for (let j = 0; j < nrows; j++) {
        const row = data.subarray(j * bins, (j + 1) * bins);
        sg.rows.set(row, sg.head * bins);
        let max = -Infinity;  // the row's largest level, kept with its slot for linear Auto's top (sgPrepare)
        for (let i = 0; i < bins; i++) if (row[i] > max) max = row[i];
        sg.rowMax[sg.head] = max;
        sg.flags[sg.head] = flags[j];
"""),
    ("""    // A skipped write invalidates the reduced levels. A new high can invalidate the scale alone.
    // sgPrepare also checks for a peak leaving the ring.
    if (!painted) { sg.key = ""; sg.glStale = true; }
    else if (sg.scale && sg.scale.lin && sg.scale.auto) {
        let max = -Infinity;
        for (let i = 0; i < data.length; i++) if (data[i] > max) max = data[i];
        if (max > -299 && ampOf(max + sg.scale.off, sg.scale.ref) > sg.scale.aTop * (1 + 1e-9)) sg.key = "";
    }
}
""", """    // A skipped write invalidates the reduced levels. A new high changes linear Auto's top alone, which sgPrepare takes
    // from the rows' maxima at the next draw (with WebGL a uniform, in 2D a repaint of the image), so the rows go on
    // being written meanwhile (webgl_drawing_review.md, 1).
    if (!painted) { sg.key = ""; sg.glStale = true; }
}
"""),
]

APP2 = [  # item 2: the levels keyed by the frequency columns alone; the rebuild into the texture's store
    ("""    const place = [R.l, R.t, R.w, R.h, P.m.l, P.m.t, P.pw, P.ph, waterfall].join("/");
""", """    // The levels' columns follow the frequency axis alone (F, f0, fw): a change of the time axis's extent keeps every
    // row's reduction, in WebGL (glColKey) and in 2D (webgl_drawing_review.md, 2).
    const place = [sg.f0, sg.fw].join("/");
"""),
    ("""        // sg.key covers the whole display. glColKey tracks the layout and bin mapping, glLutKey the palette.""",
     """        // sg.key covers the whole display. glColKey tracks the frequency columns and the bin mapping, glLutKey the
        // palette."""),
    ("""            gl.alloc(F, sg.cap);
            const all = new Float32Array(F * sg.cap);
            for (let j = 0; j < sg.count; j++) {
                const slot = (sg.head - sg.count + j + sg.cap) % sg.cap;
                sgReduce(slot, all.subarray(slot * F, (slot + 1) * F));
            }
            gl.rows(all);
""", """            gl.alloc(F, sg.cap);
            // each kept row reduced straight into its slot of the texture's store and uploaded at this frame's flush,
            // in a run or two of slots, with no array of the whole ring beside the store (webgl_drawing_review.md, 2);
            // the slots past count are not read (the shader stops at count)
            for (let j = 0; j < sg.count; j++) {
                const slot = (sg.head - sg.count + j + sg.cap) % sg.cap, out = gl.rowTarget(slot);
                if (out) sgReduce(slot, out);
            }
"""),
]

WATERFALL3 = [  # item 3: the one-second timer
    ("""let stoppedDrawn = true;  // every slice drawn again since the slices stopped coming
""", """let stoppedDrawn = true;  // every slice drawn again since the slices stopped coming
let staleDrawn = false;   // whether the last frame showed the stale mark (the one-second timer's test)
"""),
    ("""    if (!context || !src || slices.length === 0) {
        P.message(window.opener ?""", """    if (!context || !src || slices.length === 0) {
        staleDrawn = false;
        P.message(window.opener ?"""),
    ("""    if (context.held) P.held();
    else if (stale()) P.stale("no new row for 3 s");
""", """    staleDrawn = staleShown();
    if (context.held) P.held();
    else if (staleDrawn) P.stale("no new row for 3 s");
"""),
    ("""const stale = () => performance.now() - lastRowsAt > Math.max(3000, 3000 * src.rowInterval);
""", """const stale = () => performance.now() - lastRowsAt > Math.max(3000, 3000 * src.rowInterval);
// Whether a frame drawn now would show the stale mark: the slices drawn, not held by the main page, and stale.
const staleShown = () => !!context && !!src && slices.length > 0 && !context.held && stale();
"""),
    ("""setInterval(() => {
    hello();
    // the slices stopped: every slice drawn again once, as the SR785 draws its records again when paused
    if (!stoppedDrawn && slices.length && performance.now() - lastSliceAt > 1000) { stoppedDrawn = true; repaintDue = true; }
    if (src) requestDraw("wf");  // the stale mark after 3 s without a row
}, 1000);
""", """setInterval(() => {
    hello();
    // A frame only where what it shows changes with time (webgl_drawing_review.md, 3): every slice drawn again once
    // after the slices stopped, as the SR785 draws its records again when paused, and the stale mark after 3 s without
    // a row (a new row's frame takes it away). Any other frame would repeat the last one.
    let due = false;
    if (!stoppedDrawn && slices.length && performance.now() - lastSliceAt > 1000) {
        stoppedDrawn = true;
        repaintDue = true;
        due = true;
    }
    if (staleShown() !== staleDrawn) due = true;
    if (src && due) requestDraw("wf");
}, 1000);
"""),
]

PAGE1 = [  # item 1's checks
    ("""check("new history length: rows cleared", sg.count, 0, 0);
""", """check("new history length: rows cleared", sg.count, 0, 0);

// Linear Auto from the rows' maxima (webgl_drawing_review.md, 1): each row's largest level kept with its slot as it
// arrives, Auto's top from the largest of them over the rows kept, a peak overwritten with its row leaving the scale; a
// new high leaves the key as it was, so that the next batch is still painted.
{
    const sgRows = levels => {  // a batch of rows at -120 dBFS, each with its peak at bin 100
        const n = levels.length, pd = (4 - n % 4) % 4;
        const b = new ArrayBuffer(56 + n + pd + 4 * n * bins), v = new DataView(b);
        v.setUint32(0, 3, true); v.setUint32(4, 1, true); v.setUint32(8, bins, true); v.setUint32(12, 0, true);
        v.setFloat64(16, 0, true); v.setFloat64(24, 48000 / 2048, true); v.setUint32(32, n, true);
        v.setUint32(36, 0, true); v.setFloat64(40, 512 / 48000, true); v.setFloat64(48, 1.0, true);
        const r = new Float32Array(b, 56 + n + pd, n * bins);
        levels.forEach((L, j) => { r.fill(-120, j * bins, (j + 1) * bins); r[j * bins + 100] = L; });
        return b;
    };
    const topFor = dbfs => run(`(() => { const s = sgScale(); return linAutoTop(ampOf(${dbfs} + s.off, s.ref), null); })()`);
    const before = {laxis: elements["sg-laxis"].value, top: elements["sg-top-lin"].value};
    elements["sg-laxis"].value = "lin";
    fire("sg-laxis");
    elements["sg-top-lin"].value = "auto";
    fire("sg-top-lin");
    deliver(sgRows([-20, -40, -60]));
    const kept = [0, 1, 2].map(j => sg.rowMax[(sg.head - 3 + j + sg.cap) % sg.cap]);
    check("linear Auto: each row's largest level kept with its slot, -20, -40, -60 dBFS (largest error, dB)",
          Math.max(...kept.map((m, j) => Math.abs(m - [-20, -40, -60][j]))), 0, 1e-6);
    check("linear Auto: the top from the largest row maximum, -20 dBFS", sg.autoTop, topFor(-20), 0);
    const keyBefore = sg.key;
    run("sgAddRows")(sgRows([-10]));
    check("  a new high leaves the key as it was until the draw, the next batch still painted (1 = yes)",
          sg.key === keyBefore && keyBefore !== "" ? 1 : 0, 1, 0);
    run("requestDraw('spectrogram')");
    check("  at the draw the top follows the new high, -10 dBFS", sg.autoTop, topFor(-10), 0);
    deliver(sgRows(Array(sg.cap).fill(-60)));
    let ringMax = -Infinity;
    for (let j = 0; j < sg.count; j++) ringMax = Math.max(ringMax, sg.rowMax[(sg.head - sg.count + j + sg.cap) % sg.cap]);
    check("  every row overwritten by rows peaking at -60 dBFS: the kept maxima's largest (dBFS)", ringMax, -60, 1e-6);
    check("  and the top falls with the peaks gone, -60 dBFS", sg.autoTop, topFor(-60), 0);
    elements["sg-laxis"].value = before.laxis;
    fire("sg-laxis");
    elements["sg-top-lin"].value = before.top;
    fire("sg-top-lin");
    elements["sg-history"].value = "5";
    fire("sg-history");
}
"""),
]

PAGE2 = [  # item 2: the levels' key under a change of the time axis alone
    ("""// new high leaves the key as it was, so that the next batch is still painted.
{
""",
     """\
// new high leaves the key as it was, so that the next batch is still painted; and a change of the time axis's extent
// alone keeps the key (2).
{
"""),
    ("""    check("  and the top falls with the peaks gone, -60 dBFS", sg.autoTop, topFor(-60), 0);
""", """    check("  and the top falls with the peaks gone, -60 dBFS", sg.autoTop, topFor(-60), 0);
    // classic orientation (above): the time axis runs across, so a wider plot changes the time axis alone
    const keyNow = sg.key, fNow = sg.F;
    const rect = elements.spectrogram.getBoundingClientRect;
    elements.spectrogram.getBoundingClientRect = () => ({left: 0, top: 0, width: 900, height: 300});
    run("sgramPlot.resize()");
    run("requestDraw('spectrogram')");
    check("classic, the plot 100 px wider (the time axis alone): the levels' key and columns kept (1 = yes)",
          sg.key === keyNow && sg.F === fNow ? 1 : 0, 1, 0);
    elements.spectrogram.getBoundingClientRect = rect;
    run("sgramPlot.resize()");
"""),
]

WF3 = [  # item 3's checks
    ("""deliver(Object.assign({type: "scm-wf-context"}, CONTEXT, {held: true}));
run("requestDraw.now('wf')");
check("held by the main page: the plot marked held (1 = yes)", yes(texts().includes("held")), 1, 0);
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT));
""", """deliver(Object.assign({type: "scm-wf-context"}, CONTEXT, {held: true}));
run("requestDraw.now('wf')");
check("held by the main page: the plot marked held (1 = yes)", yes(texts().includes("held")), 1, 0);
deliver(Object.assign({type: "scm-wf-context"}, CONTEXT));
// The one-second timer asks for a frame only where what the frame shows changes with time (webgl_drawing_review.md,
// section 3): none with the stale mark drawn already, one when the mark comes after rows, none at the next second.
run("requestDraw.now('wf')");
rafs.length = 0;
timeouts.length = 0;
intervals.forEach(fn => fn());
check("the timer with the stale mark drawn: no frame asked for (frames and timeouts queued)",
      rafs.length + timeouts.length, 0, 0);
deliver(rowsMsg([-58]));
clock.t += 3500;
rafs.length = 0;
timeouts.length = 0;
intervals.forEach(fn => fn());
check("the timer when the slices stop and the stale mark comes: a frame asked for (1 = yes)",
      yes(rafs.length + timeouts.length > 0), 1, 0);
flush();
check("  the mark drawn (1 = yes)", yes(texts().some(t => /no new row for 3 s/.test(t))), 1, 0);
rafs.length = 0;
timeouts.length = 0;
intervals.forEach(fn => fn());
check("  and no frame asked for at the next second (frames and timeouts queued)", rafs.length + timeouts.length, 0, 0);
"""),
]

# In the order the fixes were made and are committed: item 1, item 2, item 3.
FILES = {"app1": ("frontend/web/app.js", APP1), "page1": ("frontend/checks/page_logic_check.js", PAGE1),
         "app2": ("frontend/web/app.js", APP2), "page2": ("frontend/checks/page_logic_check.js", PAGE2),
         "waterfall3": ("frontend/web/waterfall.js", WATERFALL3),
         "wf3": ("frontend/checks/waterfall_page_check.js", WF3)}


def edit(path, pairs):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


def main():
    if sys.argv[1] == "--file":
        edit(sys.argv[2], FILES[sys.argv[3]][1])
        return
    root = Path(sys.argv[1])
    for rel, pairs in FILES.values():
        edit(root / rel, pairs)


if __name__ == "__main__":
    main()
