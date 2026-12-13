// Runs the lock-in page's history code (the ring buffer in web/lockin.js: chart, slotOf, histT, histV, histClear,
// viewN, histGrow, histFirstAt and addFrames) in Node on synthetic lock-in frames, and checks that the frames come back
// in order with their values, that the history keeps its newest LI_MAX_FRAMES frames whatever the span, that the buffer
// grows past its first capacity and wraps around, that another output rate keeps the frames with each frame's own
// spacing, that the time going back (the capture started again), another layout and Clear start it afresh, the first
// two with a note, and that Hold keeps taking frames without pushing out those the held plots show (interfaces.md,
// Section 16.2). The functions are taken from the page's own source; the page's controls and drawing are stood in for.
// No browser and no engine are used.
//
//     node frontend/checks/lockin_history_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}

// ---- the page's history code, cut from its source ------------------------------------------------------------------
const src = fs.readFileSync(path.join(__dirname, "..", "web", "lockin.js"), "utf8");
// from the chart's definition to the end of histFirstAt (its closing brace at the start of a line)
const hStart = src.indexOf("const chart = {"), hFirst = src.indexOf("function histFirstAt");
const hEnd = /\r?\n}/.exec(src.slice(hFirst));
const history = src.slice(hStart, hFirst + hEnd.index + hEnd[0].length);
const addFrames = src.slice(src.indexOf("function addFrames(buf)"), src.indexOf("\nfunction enabled()"));
const max = /LI_MAX_FRAMES = (\d+)/.exec(src)[1];

// stand-ins: the persistence and span fields, the draw request, the Hold state
const fields = {"li-persist": "10", "li-span": "30"};
const sandbox = {
    $: id => ({value: fields[id]}),
    num: (id, d) => { const v = parseFloat(fields[id]); return isFinite(v) ? v : d; },
    requestDraw: () => {},
    holding: false,
    Float32Array, Float64Array, DataView, ArrayBuffer, Math, Number, Infinity, Object, Date,
};
vm.createContext(sandbox);
vm.runInContext(`const LI_MAX_FRAMES = ${max};\n${history}\n${addFrames}\n` +
    "this.chart = chart; this.histT = histT; this.histV = histV; this.histClear = histClear; " +
    "this.histFirstAt = histFirstAt; this.addFrames = addFrames; this.viewN = viewN;", sandbox);
const {chart, histT, histV, histClear, histFirstAt, viewN} = sandbox;

// A lock-in frame as the gateway sends it: kind, channels, frames, x0 (s), dx (s), then channel-major float32 values.
// Channel c of frame k holds 1000 c + its frame index, so that every value says where it belongs.
function frame(ch, n, first, rate) {
    const buf = new ArrayBuffer(32 + 4 * ch * n), dv = new DataView(buf);
    dv.setUint32(0, 4, true); dv.setUint32(4, ch, true); dv.setUint32(8, n, true);
    dv.setFloat64(16, first / rate, true); dv.setFloat64(24, 1 / rate, true);
    const data = new Float32Array(buf, 32, ch * n);
    for (let c = 0; c < ch; c++) for (let k = 0; k < n; k++) data[c * n + k] = 1000 * c + (first + k) % 1000;
    return buf;
}
function feed(ch, rate, from, to, block) {
    for (let f = from; f < to; f += block) sandbox.addFrames(frame(ch, Math.min(block, to - f), f, rate));
}
// every frame held in order: time of frame i is (index) / rate, channel c holds 1000 c + index mod 1000
function inOrder(ch, rate, firstIndex) {
    let bad = 0;
    for (let i = 0; i < chart.n; i++) {
        const idx = firstIndex + i;
        if (Math.abs(histT(i) - idx / rate) > 1e-9) bad++;
        for (let c = 0; c < ch; c++) if (histV(i, c) !== 1000 * c + idx % 1000) bad++;
    }
    return bad;
}

// ---- checks --------------------------------------------------------------------------------------------------------
const MAX = Number(max);
// 100 Sa/s, span 30 s and persistence 10 s
feed(16, 100, 0, 500, 10);
check("500 frames in blocks of 10: all held (frames)", chart.n, 500, 0);
check("500 frames: in order with their values (wrong entries)", inOrder(16, 100, 0), 0, 0);
check("first capacity is 1024 frames", chart.cap, 1024, 0);
feed(16, 100, 500, 5000, 10);
check("5000 frames: all held, though the strip chart shows 30 s (frames)", chart.n, 5000, 0);
check("5000 frames: in order (wrong entries)", inOrder(16, 100, 0), 0, 0);
check("capacity grew by doubling to hold 5000 frames (8192)", chart.cap, 8192, 0);
feed(16, 100, 5000, 20000, 37);  // blocks that do not divide the capacity
check("20000 frames in blocks of 37: all held (frames)", chart.n, 20000, 0);
check("20000 frames: in order (wrong entries)", inOrder(16, 100, 0), 0, 0);
check("capacity 32768", chart.cap, 32768, 0);
// the span's first frame by binary search
check("first frame at or after 190.005 s: frame 19001", histFirstAt(190.005), 19001, 0);
check("a time before the oldest frame gives 0", histFirstAt(-1), 0, 0);
check("a time after the newest frame gives n", histFirstAt(1e9), chart.n, 0);
// a shorter span and back: nothing is dropped
fields["li-span"] = "5";
feed(16, 100, 20000, 20010, 10);
fields["li-span"] = "30";
check("span 5 s, then 30 s again: every frame still held (frames)", chart.n, 20010, 0);
check("span 5 s, then 30 s again: in order (wrong entries)", inOrder(16, 100, 0), 0, 0);
// another output rate, the time going on (capture time): the frames stay, each with its own spacing
feed(16, 200, 40020, 40220, 20);  // 200.1 s to 201.095 s at 200 Sa/s, right after 200.09 s at 100 Sa/s
check("another rate: the 20010 frames before stay, 200 more (frames)", chart.n, 20210, 0);
check("another rate: the last frame at 100 Sa/s at 200.09 s", histT(20009), 200.09, 1e-9);
check("another rate: the first frame at 200 Sa/s at 200.1 s", histT(20010), 200.1, 1e-9);
check("another rate: the spacing kept at 100 Sa/s (s)", chart.d[(chart.head - chart.n + 20009 + chart.cap) % chart.cap], 0.01, 1e-9);
check("another rate: the spacing kept at 200 Sa/s (s)", chart.d[(chart.head - chart.n + 20010 + chart.cap) % chart.cap], 0.005, 1e-9);
check("another rate: no note of a start afresh (1 = none)", chart.restart === null ? 1 : 0, 1, 0);
check("another rate: the chart's rate is the newest frames' (Sa/s)", chart.rate, 200, 1e-9);
// the time goes back (the capture started again): a fresh history, noted
feed(16, 200, 0, 100, 10);
check("time went back: only the new 100 frames (frames)", chart.n, 100, 0);
check("time went back: in order (wrong entries)", inOrder(16, 200, 0), 0, 0);
check("time went back: noted, at the new history's first time (s)", chart.restart ? chart.restart.t : NaN, 0, 0);
check("time went back: the note names the capture (1 = yes)", chart.restart && /capture/.test(chart.restart.why) ? 1 : 0, 1, 0);
// another channel count: a fresh buffer, noted
feed(4, 200, 100, 200, 20);
check("another channel count: only its 100 frames (frames)", chart.n, 100, 0);
check("another channel count: in order (wrong entries)", inOrder(4, 200, 100), 0, 0);
check("another channel count: noted (1 = yes)", chart.restart && /layout/.test(chart.restart.why) ? 1 : 0, 1, 0);
// the ring keeps at most LI_MAX_FRAMES
feed(4, 200, 200, 200 + MAX + 5000, 500);
check("the history fills to LI_MAX_FRAMES (frames)", chart.n, MAX, 0);
check("the newest LI_MAX_FRAMES in order (wrong entries)", inOrder(4, 200, 200 + 5000), 0, 0);
check("capacity never above LI_MAX_FRAMES", chart.cap, MAX, 0);
// Clear
histClear();
chart.restart = null;
check("Clear: nothing held (frames)", chart.n, 0, 0);
feed(4, 200, 200000, 200010, 10);
check("after Clear: the next 10 frames (frames)", chart.n, 10, 0);
check("after Clear: in order (wrong entries)", inOrder(4, 200, 200000), 0, 0);
// Hold (as the button does): the plots show the 10 frames; new frames are taken behind them
vm.runInContext("holding = true;", sandbox);
chart.heldTotal = chart.total;
feed(4, 200, 200010, 200020, 10);
check("Hold: frames go on into the history (frames)", chart.n, 20, 0);
check("Hold: the plots show the 10 frames of the moment of Hold (frames)", viewN(), 10, 0);
// enough frames to fill the ring: those that would push out the held frames are dropped
feed(4, 200, 200020, 200020 + MAX, 500);
check("Hold: the ring full (frames)", chart.n, MAX, 0);
check("Hold: the held frames kept, the oldest at its time (s)", histT(0), 200000 / 200, 1e-9);
check("Hold: still the 10 frames shown (frames)", viewN(), 10, 0);
// a start afresh while held waits for Resume
feed(4, 200, 0, 10, 10);
check("Hold: the time going back is not taken while held (frames)", chart.n, MAX, 0);
vm.runInContext("holding = false;", sandbox);
check("Resume: the plots show every frame held (frames)", viewN(), MAX, 0);
feed(4, 200, 0, 10, 10);
check("after Resume: the time going back starts afresh (frames)", chart.n, 10, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
