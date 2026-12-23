// Checks the Nyquist pop-up's own parts (web/nyquist_popup.js; notes/framework/interfaces.md, Section 9.12;
// framework_plan.md, Section 144.7) in Node, with colormaps.js beside it as the pages load it: the marks at each decade
// of frequency, interpolated against log f between the two points around each decade, in any order of the points and
// with gaps; the view fitted to the curves and the view that holds the unit circle, both on equal scales; the views
// about the origin; the colour maps' ends; the decades' texts; the handle a page without a document gets; and the
// order in which the FRA and Impedance pages load the module and what it needs. The pages' own curves are checked by
// fra_page_check.js and impedance_page_check.js, the dialog itself by nyquist_popup_render_check.py. No browser,
// gateway or engine is used.
//
//     node frontend/checks/nyquist_popup_check.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const WEB = path.join(__dirname, "..", "web");
const failed = [];
function check(name, value, reference, tolerance) {
    const err = Math.abs(value - reference), ok = err <= tolerance;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}, error ${err}, tolerance ${tolerance}`);
}
function checkText(name, value, reference) {
    const ok = value === reference;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value "${value}", reference "${reference}"`);
}

// the module and the colour maps in one context, as the pages load them (no document: mount gives its stand-in handle)
const sandbox = {console};
vm.createContext(sandbox);
for (const f of ["colormaps.js", "nyquist_popup.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
const N = vm.runInContext("NyquistPopup", sandbox);
const COLORMAPS = vm.runInContext("COLORMAPS", sandbox);

console.log("the marks at each decade (decadeMarks)");
{
    // 5, 20, 100, 400, 1000 and 3000 Hz: 10 Hz lies halfway between 5 and 20 Hz on a log scale, 100 and 1000 Hz are points
    const f = [5, 20, 100, 400, 1000, 3000], re = [0, 2, 4, 6, 8, 10], im = [-1, -3, -5, -7, -9, -11];
    const m = N.decadeMarks(f, re, im);
    check("decades within 5 Hz to 3 kHz (count: 10, 100 and 1000 Hz)", m.length, 3, 0);
    check("  10 Hz: the real part halfway between 0 and 2 against log f", m[0].re, 1, 1e-12);
    check("  10 Hz: the imaginary part halfway between -1 and -3", m[0].im, -2, 1e-12);
    check("  100 Hz: the point itself, real part", m[1].re, 4, 0);
    check("  1000 Hz: the point itself, imaginary part", m[2].im, -9, 0);
    check("  the decades' frequencies (sum of 10, 100 and 1000 Hz)", m.reduce((a, q) => a + q.f, 0), 1110, 1e-9);
    // the same points in another order give the same marks
    const order = [3, 0, 5, 1, 4, 2];
    const m2 = N.decadeMarks(order.map(i => f[i]), order.map(i => re[i]), order.map(i => im[i]));
    check("points in another order: the same marks (largest difference of the real parts)",
          Math.max(...m2.map((q, k) => Math.abs(q.re - m[k].re))), 0, 1e-12);
    // a gap beside a decade: no mark there, the others kept
    const gap = N.decadeMarks(f, [0, null, 4, 6, 8, 10], im);
    check("a point without a value beside 10 Hz: no mark at 10 Hz (count: 100 and 1000 Hz)", gap.length, 2, 0);
    check("  the first mark is 100 Hz (Hz)", gap[0].f, 100, 1e-9);
    // 31.6 Hz to 316 Hz: one decade inside, interpolated between 63.2 and 126.5 Hz (a third of a decade apart)
    const g = [31.6, 63.2, 126.5, 316], v = [0, 1, 2, 3];
    const t = Math.log(100 / 63.2) / Math.log(126.5 / 63.2);
    check("100 Hz between 63.2 and 126.5 Hz: the fraction of the log step", N.decadeMarks(g, v, v)[0].re, 1 + t, 1e-12);
    check("a single point: no marks (count)", N.decadeMarks([100], [1], [1]).length, 0, 0);
    check("no frequencies: no marks (count)", N.decadeMarks([], [], []).length, 0, 0);
}

console.log("the views on equal scales (fittedView, circleView, originView)");
{
    // two points, 2 wide and 1 high, in a plot area of 200 by 100 pixels: both spans need 0.01 per pixel, a tenth more
    const v = N.fittedView([[0, 0], [2, 1]], 200, 100);
    check("fitted: x from the centre 1 less 1.1 (left)", v.x[0], -0.1, 1e-12);
    check("fitted: x to 2.1 (right)", v.x[1], 2.1, 1e-12);
    check("fitted: y from 0.5 less 0.55 (bottom)", v.y[0], -0.05, 1e-12);
    check("fitted: equal scales (units per pixel in x less those in y)",
          (v.x[1] - v.x[0]) / 200 - (v.y[1] - v.y[0]) / 100, 0, 1e-15);
    // a tall curve in a wide area: the height sets the scale, the width follows it
    const tall = N.fittedView([[0, -1], [0.1, 1]], 300, 100);
    check("fitted, a tall curve: the height with a tenth more (units)", tall.y[1] - tall.y[0], 2.2, 1e-12);
    check("  the width at the same scale (units)", tall.x[1] - tall.x[0], 6.6, 1e-12);
    // the E2x2's loop of Figure 423 reaches 0.021 FS/FS: the view fitted to it is 100 times narrower than the circle's
    const small = N.fittedView([[0, 0], [0.021, -0.01]], 400, 400);
    check("fitted, a loop of 0.021: its half-width (units)", (small.x[1] - small.x[0]) / 2, 0.01155, 1e-12);
    const one = N.fittedView([[3, 4]], 100, 100);
    check("fitted, one point: a view about it 20 % of its larger part wide (units)", one.x[1] - one.x[0], 0.8, 1e-12);
    check("fitted, no finite point: none (1 = null)", N.fittedView([[NaN, 1]], 100, 100) === null ? 1 : 0, 1, 0);
    // holding the unit circle: 1.1 times the larger of 1.2 and the reach, rounded up to 1, 2 or 5 times a power of ten
    const c1 = N.circleView([[0.02, 0.01]], 200, 100);
    check("circle, a reach of 0.02: half-width 2 on the shorter side (y)", c1.y[1], 2, 1e-12);
    check("  and 4 along the longer side (x)", c1.x[1], 4, 1e-12);
    check("circle, a reach of 3: half-width 5 (3.3 rounded up)", N.circleView([[-3, 0]], 100, 100).x[1], 5, 1e-12);
    check("circle, a reach of 15: half-width 20 (16.5 rounded up)", N.circleView([[0, 15]], 100, 100).y[1], 20, 1e-12);
    check("about the origin, ±5 in 300 by 100 pixels: x to 15", N.originView(5, 300, 100).x[1], 15, 1e-12);
    check("niceUp of 1.32 (2)", N.niceUp(1.32), 2, 0);
    check("niceUp of 5 (5 itself)", N.niceUp(5), 5, 1e-12);
}

console.log("the colour maps and the decades' texts");
{
    checkText("the maps' list, viridis first", N.MAPS.join(", "), "viridis, magma, inferno, cividis, plasma, turbo");
    check("every map in the list is in colormaps.js (count)", N.MAPS.filter(m => Array.isArray(COLORMAPS[m])).length, 6, 0);
    checkText("viridis at the lowest frequency: its first entry", N.mapColour("viridis", 0), "rgb(68, 1, 84)");
    checkText("viridis at the highest frequency: its last entry", N.mapColour("viridis", 1), "rgb(253, 231, 37)");
    checkText("an unknown map: viridis", N.mapColour("none", 0), "rgb(68, 1, 84)");
    checkText("10 kHz", N.decadeText(1e4), "10 kHz");
    checkText("1 Hz", N.decadeText(1), "1 Hz");
    checkText("0.1 Hz", N.decadeText(0.1), "0.1 Hz");
    checkText("1 MHz", N.decadeText(1e6), "1 MHz");
    const handle = N.mount({id: "x"});
    check("mount without a document: a handle that does nothing (1 = closed, its draw callable)",
          handle.isOpen() === false && typeof handle.draw === "function" ? 1 : 0, 1, 0);
}

console.log("the pages load the module after what it needs");
for (const page of ["fra.html", "impedance.html"]) {
    const html = fs.readFileSync(path.join(WEB, page), "utf8");
    const at = name => html.indexOf(`<script src="/static/${name}"></script>`);
    const own = page === "fra.html" ? "fra.js" : "impedance.js";
    check(`${page}: plot.js, units.js and colormaps.js before nyquist_popup.js, before ${own} (1 = yes)`,
          at("plot.js") >= 0 && at("plot.js") < at("nyquist_popup.js") && at("units.js") < at("nyquist_popup.js") &&
          at("colormaps.js") >= 0 && at("colormaps.js") < at("nyquist_popup.js") && at("nyquist_popup.js") < at(own) ?
              1 : 0, 1, 0);
    check(`${page}: the pop-up's style sheet linked (1 = yes)`,
          html.includes('<link rel="stylesheet" href="/static/nyquist_popup.css">') ? 1 : 0, 1, 0);
    const button = page === "fra.html" ? "fra-nyquist-open" : "imp-nyquist-open";
    check(`${page}: the button ${button}, Nyquist… (1 = yes)`,
          new RegExp(`<button id="${button}" type="button"[^>]*>Nyquist…</button>`).test(html) ? 1 : 0, 1, 0);
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exit(failed.length ? 1 : 0);
