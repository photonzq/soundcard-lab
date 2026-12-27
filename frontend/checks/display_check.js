'use strict';
// Drive display.js with a deterministic frame clock, including changes from another tab.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const web = path.join(__dirname, "..", "web");
const script = fs.readFileSync(path.join(web, "display.js"), "utf8");
for (const page of fs.readdirSync(web).filter(f => f.endsWith(".html"))) {
    const html = fs.readFileSync(path.join(web, page), "utf8");
    // the head loads theme_boot.js, the theme before the first paint (framework_plan.md, Section 165.7); the body's
    // first script is display.js
    const head = html.slice(0, html.indexOf("</head>")), body = html.slice(html.indexOf("</head>"));
    assert.equal((head.match(/<script src="[^"]+"/g) || []).join(" "), '<script src="/static/theme_boot.js"', page);
    assert.equal(body.match(/<script src="[^"]+"/)[0], '<script src="/static/display.js"', page);
}
let stored = "{invalid", wake = null, onStorage;
const frames = [], draws = [];
const env = {
    devicePixelRatio: 2,
    localStorage: {getItem: () => stored, setItem: (_, v) => { stored = v; }},
    addEventListener(type, fn) { if (type === "storage") onStorage = fn; },
    requestAnimationFrame(fn) { frames.push(fn); },
    setTimeout(fn) { assert.equal(wake, null); wake = fn; return 1; },
    clearTimeout() { wake = null; },
};
vm.runInNewContext(script, env);
const display = env.ScmDisplay;
assert.equal(display.settings.redraw, 0);
assert.equal(display.pixelRatio(), 2);
const request = display.scheduler(["a", "b"], dirty => draws.push([...dirty]));
function frame(now) {
    assert.equal(frames.length, 1);
    frames.shift()(now);
}
request("a");
request(["a", "b"]);
frame(0);
assert.deepEqual(draws, [["a", "b"]]);
display.set({redraw: 10, lowPower: true});
assert.equal(display.pixelRatio(), 1);
assert.equal(JSON.parse(stored).redraw, 10);
request("b");
frame(15);
assert.equal(draws.length, 1);
request("a");
assert.equal(frames.length, 0);
const timer = wake;
wake = null;
timer();
frame(90);
assert.equal(draws.length, 1);
frame(100);
assert.deepEqual(draws[1], ["b", "a"]);
request("a");
frame(110);
stored = JSON.stringify({redraw: 0, lowPower: false});
onStorage({key: "scm-display"});
assert.equal(wake, null);
assert.equal(display.pixelRatio(), 2);
frame(120);
assert.deepEqual(draws[2], ["a"]);
stored = JSON.stringify({redraw: 90, lowPower: "false"});
onStorage({key: "scm-display"});
assert.equal(display.settings.redraw, 0);
assert.equal(display.settings.lowPower, false);
// the spectrogram's drawing (framework_plan.md, Section 156.9): Automatic by default, an unknown choice Automatic
assert.equal(display.settings.gl, "auto");
display.set({gl: "webgl"});
assert.equal(display.settings.gl, "webgl");
assert.equal(JSON.parse(stored).gl, "webgl");
stored = JSON.stringify({redraw: 0, lowPower: false, gl: "vulkan"});
onStorage({key: "scm-display"});
assert.equal(display.settings.gl, "auto");
// the 3D waterfall window's drawing (framework_plan.md, Sections 156.11 and 156.12): Automatic by default, kept apart
// from the spectrogram's, an unknown choice Automatic
assert.equal(display.settings.wf, "auto");
display.set({wf: "2d"});
assert.equal(display.settings.wf, "2d");
assert.equal(display.settings.gl, "auto");
assert.equal(JSON.parse(stored).wf, "2d");
stored = JSON.stringify({redraw: 0, lowPower: false, gl: "webgl", wf: "metal"});
onStorage({key: "scm-display"});
assert.equal(display.settings.wf, "auto");
assert.equal(display.settings.gl, "webgl");
display.set({redraw: 20});
stored = null;
onStorage({key: null});
assert.equal(display.settings.redraw, 0);
// now(): a resized plot is drawn at once with whatever else is marked, and the frame already asked for finds
// nothing marked (a resize empties the canvas before the browser paints).
const nowDraws = [];
const resized = display.scheduler(["a", "b"], dirty => nowDraws.push([...dirty]));
resized("a");
resized.now("b");
assert.deepEqual(nowDraws, [["a", "b"]]);
frame(200);
assert.deepEqual(nowDraws, [["a", "b"]]);
display.set({redraw: 10});
resized("a");
resized.now("b");
resized("b");
frame(205);  // the empty callback at 200 did not spend a frame
assert.deepEqual(nowDraws, [["a", "b"], ["a", "b"], ["b"]]);
resized("a");
frame(210);
assert.equal(nowDraws.length, 3);
resized.now("b");
wake();
assert.equal(frames.length, 0);
assert.deepEqual(nowDraws[3], ["a", "b"]);
const denied = {get localStorage() { throw Error("disabled"); }};
vm.runInNewContext(script, denied);
denied.ScmDisplay.set({redraw: 15});
assert.equal(denied.ScmDisplay.settings.redraw, 15);
console.log("display checks passed");
