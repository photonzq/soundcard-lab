"""The Lock-in page's side of the plot history kept across implicit restarts (interfaces.md, Section 16.2).

web/lockin.js: the ring keeps each frame's own spacing, so that a change of the output rate (the gateway's frames now
carry capture time) keeps the history and a line still breaks where frames are missing; the ring keeps its newest
LI_MAX_FRAMES frames whatever the strip chart's span and the X-Y persistence, so that narrowing and widening them loses
nothing; Hold freezes what the plots show while the frames go on into the ring, as long as they push out none that
the held plots show; a start afresh that cannot be avoided (the capture started again, so that the time went back, or
another frame layout) waits for Resume while held and is noted in the strip chart's heading for one span. Run once from
the repository's root:

    python notes/framework/scripts_archive/perf/lockin_history_page.py"""
from pathlib import Path

ROOT = Path.cwd()


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a = a.replace("\n", nl)
        b = b.replace("\n", nl)
        k = s.count(a)
        if k != 1:
            raise SystemExit(f"{rel}: {k} matches for:\n{a[:300]}")
        s = s.replace(a, b)
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


edit("frontend/web/lockin.js", [
    # ---- the ring: each frame's spacing, the held view, the note of a start afresh
    ("""// The plots' history: a ring buffer of typed arrays, so that a new frame allocates nothing and dropping the oldest moves
// nothing. t holds the lock-in time (s) of each slot, v the frame's ch values (X and Y of each demodulator) at
// slot * ch; n frames are held, the newest just before head. The capacity starts small and doubles as the kept length
// needs it, up to LI_MAX_FRAMES. total counts the frames taken since the history last started afresh, so that frame i
// (0 the oldest held) is the history's frame number total - n + i whatever slot it is in, and gen counts the fresh
// starts (Clear, a new stream, another rate or layout): the X-Y plot keeps results per block of frames by these two
// (xyExtent).
const chart = {rate: 0, ch: 0, cap: 0, head: 0, n: 0, total: 0, gen: 0, t: new Float64Array(0), v: new Float32Array(0)};
""", """// The plots' history: a ring buffer of typed arrays, so that a new frame allocates nothing and dropping the oldest moves
// nothing. t holds the time (s) of each slot, the output's capture index over the capture rate (interfaces.md, Section
// 16.2), d the spacing of that frame's stream (1 / its output rate), v the frame's ch values (X and Y of each
// demodulator, NaN for one that is off) at slot * ch; n frames are held, the newest just before head. The ring keeps
// the newest LI_MAX_FRAMES frames whatever the strip chart's span and the X-Y persistence, so that narrowing them and
// widening them again loses nothing; its capacity starts small and doubles as frames come, up to LI_MAX_FRAMES. A new
// output rate keeps the frames: each keeps its own spacing, by which a line breaks where frames are missing. total
// counts the frames taken since the history last started afresh, so that frame i (0 the oldest held) is the history's
// frame number total - n + i whatever slot it is in, and gen counts the fresh starts (Clear, the capture starting
// again, another layout): the X-Y plot keeps results per block of frames by these two (xyExtent). heldTotal: total
// when Hold was pressed, the plots showing the frames up to it (viewN). restart: the time and cause of the last start
// afresh that Clear did not make, for the strip chart's heading.
const chart = {rate: 0, ch: 0, cap: 0, head: 0, n: 0, total: 0, gen: 0, heldTotal: 0, restart: null,
               t: new Float64Array(0), d: new Float32Array(0), v: new Float32Array(0)};
"""),
    ("""function histClear() { chart.n = 0; chart.head = 0; chart.total = 0; chart.gen++; }
""", """function histClear() { chart.n = 0; chart.head = 0; chart.total = 0; chart.heldTotal = 0; chart.gen++; }

// The frames the plots show: all held, or while held those up to the moment of Hold (frames 0 to viewN() - 1).
function viewN() { return holding ? Math.max(0, chart.n - (chart.total - chart.heldTotal)) : chart.n; }
"""),
    ("""    const t = new Float64Array(cap), v = new Float32Array(cap * chart.ch);
    for (let i = 0; i < chart.n; i++) {
        const s0 = slotOf(i);
        t[i] = chart.t[s0];
        v.set(chart.v.subarray(s0 * chart.ch, (s0 + 1) * chart.ch), i * chart.ch);
    }
    Object.assign(chart, {t, v, cap, head: chart.n % cap});
""", """    const t = new Float64Array(cap), d = new Float32Array(cap), v = new Float32Array(cap * chart.ch);
    for (let i = 0; i < chart.n; i++) {
        const s0 = slotOf(i);
        t[i] = chart.t[s0];
        d[i] = chart.d[s0];
        v.set(chart.v.subarray(s0 * chart.ch, (s0 + 1) * chart.ch), i * chart.ch);
    }
    Object.assign(chart, {t, d, v, cap, head: chart.n % cap});
"""),
    # ---- addFrames
    ("""function addFrames(buf) {
    const dv = new DataView(buf);
    const ch = dv.getUint32(4, true), n = dv.getUint32(8, true), x0 = dv.getFloat64(16, true), dx = dv.getFloat64(24, true);
    if (dx <= 0 || holding) return;
    const data = new Float32Array(buf, 32, ch * n);  // channel-major
    if (1 / dx !== chart.rate || ch !== chart.ch) {  // another rate or layout: a fresh buffer
        Object.assign(chart, {rate: 1 / dx, ch, cap: 0, t: new Float64Array(0), v: new Float32Array(0)});
        histClear();
    }
    if (chart.n && x0 < histT(chart.n - 1)) histClear();  // a new stream
    // the history the plots need: the strip chart's span or the X-Y persistence, whichever is longer (0: everything)
    const persist = num("li-persist", 10);
    const seconds = persist > 0 ? Math.max(num("li-span", 30), persist) : Infinity;
    const keep = Math.min(LI_MAX_FRAMES, Number.isFinite(seconds) ? Math.ceil(seconds * chart.rate) + 1 : LI_MAX_FRAMES);
    if (chart.cap < Math.min(keep, chart.n + n)) histGrow(Math.min(keep, chart.n + n));
    for (let k = 0; k < n; k++) {
        const s0 = chart.head;
        chart.t[s0] = x0 + k * dx;
        for (let c = 0; c < ch; c++) chart.v[s0 * ch + c] = data[c * n + k];
        chart.head = (s0 + 1) % chart.cap;
        if (chart.n < chart.cap) chart.n++;  // a full buffer: the newest frame took the oldest one's slot
    }
    chart.total += n;
    if (chart.n > keep) chart.n = keep;  // the oldest frames beyond what the plots need are dropped
    requestDraw(["strip", "polar"]);
}
""", """function addFrames(buf) {
    const dv = new DataView(buf);
    const ch = dv.getUint32(4, true), n = dv.getUint32(8, true), x0 = dv.getFloat64(16, true), dx = dv.getFloat64(24, true);
    if (dx <= 0 || !n) return;
    const data = new Float32Array(buf, 32, ch * n);  // channel-major
    // A start afresh: another layout of the frames, or the time going back, which only a capture that started again
    // gives (the engine restarted, or the input was opened again), since the time is the capture index over the
    // capture rate whatever the output rate. While held it waits for Resume, so that the held plots stay.
    const relaid = ch !== chart.ch, back = chart.n > 0 && x0 < histT(chart.n - 1);
    if (relaid || back) {
        if (holding) return;
        if (relaid) Object.assign(chart, {ch, cap: 0, t: new Float64Array(0), d: new Float32Array(0), v: new Float32Array(0)});
        if (chart.n) chart.restart = {t: x0, why: relaid ? "the frames' layout changed" : "the capture started again (the engine restarted, or the input was opened again)", at: new Date()};
        histClear();
    }
    chart.rate = 1 / dx;  // the newest frames' output rate; a new rate keeps the frames held (each keeps its spacing)
    // While held, frames go on into the ring as long as they push out none that the held plots show (the strip
    // chart's span or the X-Y persistence back from the moment of Hold, everything with persistence 0); the rest are
    // dropped, a gap in the lines after Resume.
    let take = n;
    if (holding) {
        const nh = viewN(), persist = num("li-persist", 10);
        const first = !nh ? chart.n : persist > 0 ? histFirstAt(histT(nh - 1) - Math.max(num("li-span", 30), persist)) : 0;
        const room = Math.max(LI_MAX_FRAMES - chart.n, 0) + first;  // free slots, and the frames before the held view's
        take = Math.min(n, room);
        if (!take) return;
    }
    if (chart.cap < Math.min(LI_MAX_FRAMES, chart.n + take)) histGrow(Math.min(LI_MAX_FRAMES, chart.n + take));
    for (let k = 0; k < take; k++) {
        const s0 = chart.head;
        chart.t[s0] = x0 + k * dx;
        chart.d[s0] = dx;
        for (let c = 0; c < ch; c++) chart.v[s0 * ch + c] = data[c * n + k];
        chart.head = (s0 + 1) % chart.cap;
        if (chart.n < chart.cap) chart.n++;  // a full buffer: the newest frame took the oldest one's slot
    }
    chart.total += take;
    if (!holding) requestDraw(["strip", "polar"]);
}
"""),
    # ---- the strip chart's lines break by each frame's own spacing
    ("""    const T = chart.t, V = chart.v, ch = chart.ch, cap = chart.cap, gap = 1.5 / chart.rate, k = cols / (t1 - t0);
""", """    const T = chart.t, Dt = chart.d, V = chart.v, ch = chart.ch, cap = chart.cap, k = cols / (t1 - t0);
"""),
    ("""            // frames further apart than gap lie on either side of missed frames; θ jumps by a turn where it wraps at
            // ±180°: the line breaks there instead of crossing the plot
            const brk = !started || ti - tp > gap || (theta && Math.abs(v - vp) > 180);
""", """            // frames further apart than 1.5 times the frame's own spacing lie on either side of missed frames (or of
            // a change of the output rate with a pause); θ jumps by a turn where it wraps at ±180°: the line breaks
            // there instead of crossing the plot
            const brk = !started || ti - tp > 1.5 * Dt[s] || (theta && Math.abs(v - vp) > 180);
"""),
    ("""    const P = strip, show = $("li-quantity").value, nh = chart.n, on = enabled();
""", """    const P = strip, show = $("li-quantity").value, nh = viewN(), on = enabled();
"""),
    ("""    const P = polar, nh = chart.n, on = enabled(), c = P.ctx;
""", """    const P = polar, nh = viewN(), on = enabled(), c = P.ctx;
"""),
    ("""    const T = chart.t, V = chart.v, ch = chart.ch, cap = chart.cap, gap = 1.5 / chart.rate, d = P.dpr;
""", """    const T = chart.t, Dt = chart.d, V = chart.v, ch = chart.ch, cap = chart.cap, d = P.dpr;
"""),
    ("""                const joined = have && ti - tp <= gap;
""", """                const joined = have && ti - tp <= 1.5 * Dt[s];
"""),
    # ---- the heading: held, or a start afresh within the last span
    ("""    if (holding) P.held();
    if (staleSince) P.stale(...staleTexts());
    stripInfo(nh);
}
""", """    if (holding) P.held();
    if (staleSince) P.stale(...staleTexts());
    stripInfo(nh, t1);
}
"""),
    ("""// The strip chart's heading says only "held" while held; the count of points the chart holds is in the title of its
// Save CSV link, so that the full heading needs no room for it (ui_audit.md, LCK-9). Written only when it changes.
const STRIP_CSV_TITLE = $("li-strip-csv").title;
function stripInfo(points) {
    const text = holding ? "held" : "";
    if ($("li-chart-info").textContent !== text) $("li-chart-info").textContent = text;
    const title = STRIP_CSV_TITLE + (points ? `. The strip chart holds ${points} points.` : "");
    if ($("li-strip-csv").title !== title) $("li-strip-csv").title = title;
}
""", """// The strip chart's heading says only "held" while held, and "started again" for one span after a start afresh that
// Clear did not make, its time and cause in the text's title; the count of points the chart holds is in the title of
// its Save CSV link, so that the full heading needs no room for it (ui_audit.md, LCK-9). Written only when it changes.
const STRIP_CSV_TITLE = $("li-strip-csv").title;
function stripInfo(points, tNewest) {
    const r = chart.restart, recent = r && points && tNewest - r.t < num("li-span", 30);
    const text = holding ? "held" : recent ? "started again" : "";
    const el = $("li-chart-info");
    if (el.textContent !== text) el.textContent = text;
    const why = recent ? `The plots' history started again at ${r.at.toLocaleTimeString()}: ${r.why}. Frames from ` +
        "before have no time in common with the new ones." : "";
    if (el.title !== why) el.title = why;
    const title = STRIP_CSV_TITLE + (points ? `. The strip chart holds ${points} points.` : "");
    if ($("li-strip-csv").title !== title) $("li-strip-csv").title = title;
}
"""),
    # ---- Hold marks the frames it shows; Clear leaves no note of a start afresh
    ("""$("li-hold").addEventListener("click", () => {
    holding = !holding;
""", """$("li-hold").addEventListener("click", () => {
    holding = !holding;
    if (holding) chart.heldTotal = chart.total;  // the plots show the frames up to here until Resume (viewN)
"""),
    ("""$("li-clear").addEventListener("click", () => {
    histClear();
""", """$("li-clear").addEventListener("click", () => {
    histClear();
    chart.restart = null;
"""),
])
