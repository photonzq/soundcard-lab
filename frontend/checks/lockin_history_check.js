// Runs the lock-in page's history code (the ring buffer in web/lockin.js: chart, slotOf, histT, histV, histClear,
// histGrow, histFirstAt and addFrames) in Node on synthetic lock-in frames, and checks that the frames come back in
// order with their values, that the history is trimmed to what the plots need, that the buffer grows past its first
// capacity and wraps around, and that a new stream, another rate and Clear start it afresh. The functions are taken
// from the page's own source; the page's controls and drawing are stood in for. No browser and no engine are used.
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
    Float32Array, Float64Array, DataView, ArrayBuffer, Math, Number, Infinity, Object,
};
vm.createContext(sandbox);
vm.runInContext(`const LI_MAX_FRAMES = ${max};\n${history}\n${addFrames}\n` +
    "this.chart = chart; this.histT = histT; this.histV = histV; this.histClear = histClear; " +
    "this.histFirstAt = histFirstAt; this.addFrames = addFrames;", sandbox);
const {chart, histT, histV, histClear, histFirstAt} = sandbox;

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
// 100 Sa/s, span 30 s and persistence 10 s: the plots need 30 s, 3001 frames
feed(16, 100, 0, 500, 10);
check("500 frames in blocks of 10: all held (frames)", chart.n, 500, 0);
check("500 frames: in order with their values (wrong entries)", inOrder(16, 100, 0), 0, 0);
check("first capacity is 1024 frames", chart.cap, 1024, 0);
feed(16, 100, 500, 5000, 10);
check("5000 frames: trimmed to the 30 s the strip chart shows, 3001 (frames)", chart.n, 3001, 0);
check("5000 frames: the newest 3001 in order (wrong entries)", inOrder(16, 100, 5000 - 3001), 0, 0);
check("capacity grew by doubling to hold 3001 frames (4096)", chart.cap, 4096, 0);
feed(16, 100, 5000, 20000, 37);  // blocks that do not divide the capacity: the head wraps many times
check("20000 frames in blocks of 37: still 3001 held (frames)", chart.n, 3001, 0);
check("after wrapping: the newest 3001 in order (wrong entries)", inOrder(16, 100, 20000 - 3001), 0, 0);
check("capacity unchanged once it holds what the plots need", chart.cap, 4096, 0);
// the span's first frame by binary search
check("first frame at or after 190.005 s: frame 19001, held as i = 19001 - 16999", histFirstAt(190.005), 19001 - (20000 - 3001), 0);
check("a time before the oldest frame gives 0", histFirstAt(-1), 0, 0);
check("a time after the newest frame gives n", histFirstAt(1e9), chart.n, 0);
// a shorter span: the oldest frames are dropped
fields["li-span"] = "5";
feed(16, 100, 20000, 20010, 10);
check("span 5 s, persistence 10 s: 1001 frames kept (frames)", chart.n, 1001, 0);
check("span 5 s: the newest 1001 in order (wrong entries)", inOrder(16, 100, 20010 - 1001), 0, 0);
// a longer persistence again: the history grows from what is left, nothing reappears
fields["li-span"] = "30";
feed(16, 100, 20010, 20510, 50);
check("back to 30 s: 1001 + 500 frames (frames)", chart.n, 1501, 0);
check("back to 30 s: in order (wrong entries)", inOrder(16, 100, 20510 - 1501), 0, 0);
// a new stream starts at an earlier time: a fresh history
feed(16, 100, 0, 100, 10);
check("a new stream (time went back): only its 100 frames (frames)", chart.n, 100, 0);
check("a new stream: in order (wrong entries)", inOrder(16, 100, 0), 0, 0);
// another rate, and another channel count: a fresh buffer
feed(16, 200, 100, 300, 20);
check("another rate: only its 200 frames (frames)", chart.n, 200, 0);
check("another rate: in order (wrong entries)", inOrder(16, 200, 100), 0, 0);
feed(4, 200, 300, 400, 20);
check("another channel count: only its 100 frames (frames)", chart.n, 100, 0);
check("another channel count: in order (wrong entries)", inOrder(4, 200, 300), 0, 0);
// persistence 0 keeps everything, up to LI_MAX_FRAMES
fields["li-persist"] = "0";
feed(4, 200, 400, 400 + Number(max) + 5000, 500);
check("persistence 0: the history fills to LI_MAX_FRAMES (frames)", chart.n, Number(max), 0);
check("persistence 0: the newest LI_MAX_FRAMES in order (wrong entries)",
      inOrder(4, 200, 400 + Number(max) + 5000 - Number(max)), 0, 0);
check("capacity never above LI_MAX_FRAMES", chart.cap, Number(max), 0);
// Clear
histClear();
check("Clear: nothing held (frames)", chart.n, 0, 0);
feed(4, 200, 200000, 200010, 10);
check("after Clear: the next 10 frames (frames)", chart.n, 10, 0);
check("after Clear: in order (wrong entries)", inOrder(4, 200, 200000), 0, 0);
// Hold: frames are not taken
sandbox.holding = true;
vm.runInContext("holding = true;", sandbox);
feed(4, 200, 200010, 200020, 10);
check("Hold: no frames taken (frames)", chart.n, 10, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
