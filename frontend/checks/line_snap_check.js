// lineAt (plot.js, and its copy in lockin.js): the centre of a crisp line one CSS pixel wide at a value, on the
// canvas's device pixels (interfaces.md, Section 9.2). Checked in Node: both copies the same text; for values spread
// over 0 to 2800 CSS px in steps of a tenth of the square root of 2 (so that their fractions of a pixel spread evenly)
// and the device pixel ratios 1, 1.25, 1.5, 2 and 3, every line within half a device pixel of its value either way and
// on average on it (the mean distance, signed); at a whole ratio the line crisp, its centre on a device pixel's centre
// for an odd width and on an edge for an even one; and the old rounding to whole CSS pixels plus a half, for
// comparison, up to a whole CSS pixel to one side and half a pixel on average. Each check prints the value found, the
// reference, the difference and the tolerance.
//
//     node frontend/checks/line_snap_check.js
"use strict";
const fs = require("fs");
const path = require("path");

const WEB = path.join(__dirname, "..", "web");
const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, ` +
                `tolerance ${tolerance}`);
}

// the function's text in each file, from its first line to the closing brace at the start of a line
const textOf = file => {
    const src = fs.readFileSync(path.join(WEB, file), "utf8").replace(/\r\n/g, "\n");
    const m = /\nfunction lineAt\([\s\S]*?\n\}\n/.exec(src);
    return m ? m[0] : "";
};
const plotText = textOf("plot.js"), lockinText = textOf("lockin.js");
console.log("lineAt in plot.js and lockin.js");
check("plot.js has lineAt (1 = yes)", plotText ? 1 : 0, 1, 0);
check("lockin.js's copy is the same text (1 = yes)", plotText && plotText === lockinText ? 1 : 0, 1, 0);
const lineAt = new Function(`${plotText}; return lineAt;`)();

const values = Array.from({length: 20001}, (_, k) => k * Math.SQRT2 / 10);  // 0 to 2828 CSS px
for (const dpr of [1, 1.25, 1.5, 2, 3]) {
    let below = 0, above = 0, notCrisp = 0, sum = 0;
    for (const v of values) {
        const c = lineAt(v, dpr), dev = (c - v) * dpr;  // the distance in device pixels, + below or right
        above = Math.max(above, -dev); below = Math.max(below, dev); sum += dev;
        if (Number.isInteger(dpr)) {
            const w = Math.max(1, Math.round(dpr)), centre = c * dpr - (w % 2 ? 0.5 : 0);
            if (Math.abs(centre - Math.round(centre)) > 1e-9) notCrisp++;
        }
    }
    check(`ratio ${dpr}: the largest distance below or right of the value (device px, at most 0.5)`,
          Math.min(below, 0.5 + 1e-9), below, 0);
    check(`ratio ${dpr}: below or right within half a device pixel (1 = yes; ${below.toFixed(4)})`,
          below <= 0.5 + 1e-9 ? 1 : 0, 1, 0);
    check(`ratio ${dpr}: above or left within half a device pixel (1 = yes; ${above.toFixed(4)})`,
          above <= 0.5 + 1e-9 ? 1 : 0, 1, 0);
    check(`ratio ${dpr}: on average on the value (mean distance, signed, device px)`, sum / values.length, 0, 0.01);
    if (Number.isInteger(dpr)) check(`ratio ${dpr}: lines not crisp (count)`, notCrisp, 0, 0);
}
// the old rule, for comparison: up to a whole CSS pixel below or right, never above or left
let oldBelow = 0, oldAbove = 0, oldSum = 0;
for (const v of values) {
    const d = Math.round(v) + 0.5 - v;
    oldBelow = Math.max(oldBelow, d); oldAbove = Math.max(oldAbove, -d); oldSum += d;
}
console.log(`  (the old rule: up to ${oldBelow.toFixed(3)} CSS px below or right, ${oldAbove.toFixed(3)} above or ` +
            `left, ` +
            `${(oldSum / values.length).toFixed(3)} on average)`);
check("the old rule put lines up to a whole CSS pixel to one side, never the other (1 = yes)",
      oldBelow > 0.98 && oldAbove === 0 ? 1 : 0, 1, 0);
check("the old rule: half a CSS pixel below or right on average (mean distance, CSS px)", oldSum / values.length, 0.5,
      0.01);
// a value of 0 or less, and a ratio that is not a number, stay finite
check("a ratio of 0 is taken as 1 (CSS px)", lineAt(10.3, 0), 10.5, 0);
check("no ratio given is 1 (CSS px)", lineAt(10.7), 10.5, 0);
check("a negative value (CSS px)", lineAt(-0.2, 1), -0.5, 0);

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
