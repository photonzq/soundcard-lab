// The X-Y window's persistence line (frontend/web/xy.js, showGrade; plan Section 76.9): takes showGrade out of xy.js and
// runs it with stand-ins for the window's state, for a length in seconds, an infinite length, a gateway without the
// frames held, and the picture of older settings. Plain checks: value, reference, ok.
//
//     node notes/framework/scripts_archive/frontend_edits/xy_frames_held_line_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const src = fs.readFileSync(path.join(__dirname, "..", "..", "..", "..", "frontend", "web", "xy.js"), "utf8")
    .replace(/\r\n/g, "\n");  // the file's line endings are CRLF
const start = src.indexOf("function showGrade()");
const end = src.indexOf("\n}\n", start) + 3;
if (start < 0 || end < 3) throw new Error("showGrade not found in xy.js");
let failed = 0;
function check(name, value, reference) {
    const ok = value === reference;
    if (!ok) failed++;
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${JSON.stringify(value)}, reference ${JSON.stringify(reference)}`);
}
function line(grade, picture) {
    const out = {};
    const ctx = {grade, picture, trace: null, say: (id, text) => { out[id] = text; }};
    vm.runInNewContext(src.slice(start, end) + "\nshowGrade();", ctx);
    return out["xy-persist-info"];
}
const g2 = {length_by: "seconds", length: 2, seq: 4}, gInf = {length_by: "infinite", length: 2, seq: 5};
check("2 s: the frames of the last 2 s", line(g2, {seq: 4, records: 2880000, framesHeld: 96000}),
      "96 000 frames in the last 2 s");
check("0.5 s: the length as chosen", line({length_by: "seconds", length: 0.5, seq: 6},
      {seq: 6, records: 50000, framesHeld: 24000}), "24 000 frames in the last 0.5 s");
check("infinite: every frame since Clear", line(gInf, {seq: 5, records: 1234567, framesHeld: 1234567}),
      "1 234 567 frames since Clear");
check("a gateway without the frames held: the frames counted", line(g2, {seq: 4, records: 2880000, framesHeld: null}),
      "2 880 000 frames counted");
check("the picture of older settings: waiting", line(g2, {seq: 3, records: 10, framesHeld: 10}),
      "waiting for the engine's picture");
console.log(failed ? `${failed} checks failed` : "all checks passed");
process.exitCode = failed ? 1 : 0;
