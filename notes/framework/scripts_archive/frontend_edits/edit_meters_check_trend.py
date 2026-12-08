"""frontend/checks/meters_page_check.js: a stand-in that runs the trend plot (a clock the check sets, animation frames
run on demand, a canvas size, object URLs) and checks of the trend plot. Run from the repository root."""
import pathlib

P = pathlib.Path(r"frontend\checks\meters_page_check.js")
t = P.read_text(encoding="utf-8")

edits = [
    ("// Runs the Meters page's script (web/plot.js, then web/meters.js) in Node against a stand-in for the document, the\n"
     "// canvas, the local storage and the WebSocket, feeds it the gateway's messages (meters, readout, state), operates its\n"
     "// controls and panels, and checks what each panel shows, what the page sends and which layout it keeps. No browser\n"
     "// and no gateway are used.\n",
     "// Runs the Meters page's script (web/plot.js, then web/meters.js) in Node against a stand-in for the document, the\n"
     "// canvas, the local storage and the WebSocket, feeds it the gateway's messages (meters, readout, state), operates its\n"
     "// controls, panels and trend plot, and checks what each panel shows, which traces the trend plot keeps and draws,\n"
     "// what the page sends and which layout it keeps. The page's clock is the check's, so that times are exact. No\n"
     "// browser and no gateway are used.\n"),
    ("    get innerHTML() { return \"\"; }\n    set innerHTML(html) {\n",
     "    get innerHTML() { return this._html || \"\"; }\n    set innerHTML(html) {\n        this._html = html;\n"),
    ("    getContext() { return this.ctx || (this.ctx = mockContext()); }\n",
     "    getContext() { return this.ctx || (this.ctx = mockContext()); }\n"
     "    getBoundingClientRect() {\n"
     "        return this.tagName === \"CANVAS\" ? {left: 0, top: 0, width: 900, height: 260} : {left: 0, top: 0, width: 0, height: 0};\n"
     "    }\n"
     "    click() { this.clicked = (this.clicked || 0) + 1; }\n"),
    ("    const page = {body, byId, sent: [], socket: null};\n",
     "    const page = {body, byId, sent: [], socket: null, frames: [], blobs: []};\n"
     "    class FakeDate extends Date {\n"
     "        constructor(...a) { if (a.length) super(...a); else super(clock * 1000); }\n"
     "        static now() { return clock * 1000; }\n"
     "    }\n"),
    ("        setTimeout: () => 0,\n",
     "        setTimeout: () => 0,\n"
     "        setInterval: () => 0,\n"
     "        Date: FakeDate,\n"
     "        Blob,\n"
     "        URL: {createObjectURL: b => { page.blobs.push(b); return \"blob:trend\"; }, revokeObjectURL() {}},\n"
     "        ResizeObserver: class { observe() {} },\n"
     "        requestAnimationFrame: cb => { page.frames.push(cb); return page.frames.length; },\n"),
    ("    page.deliver = m => page.socket.onmessage({data: JSON.stringify(m)});\n",
     "    page.deliver = m => page.socket.onmessage({data: JSON.stringify(m)});\n"
     "    page.ev = expr => vm.runInContext(expr, sandbox);  // the script's own variables, such as `trend`\n"
     "    page.flush = () => page.frames.splice(0).forEach(cb => cb());  // run the animation frames asked for\n"),
    ("const store = {};\n",
     "let clock = 1.8e9;  // the page's clock, in seconds since 1970\n"
     "const store = {};\n"),
]
for old, new in edits:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)

TREND_DEFAULT = '''check("with nothing stored, the trend plot holds RMS and LAF of channel 1 (1 = yes)",
      A.ev("trend.traces.map(t => t.reading + t.ch + t.unit).join()") === "rms0dBFS,level0dBFS" ? 1 : 0, 1, 0);
check("its summary states the traces and the span (1 = yes)",
      A.byId("mt-tr-sum").textContent === "Trend plot: 2 traces, the last 1 min" ? 1 : 0, 1, 0);
check("each trace is listed with a remove button (1 = yes)",
      (A.byId("mt-tr-list").innerHTML.match(/data-remove=/g) || []).length === 2 &&
      A.byId("mt-tr-list").innerHTML.includes("Ch 1 · LAF (dBFS)") ? 1 : 0, 1, 0);
'''
anchor = 'A.socket.onopen();\n'
assert t.count(anchor) == 1
t = t.replace(anchor, TREND_DEFAULT + anchor)

TREND_FIRST = '''check("the first meters message gives each trace one value (RMS of the 0.5 sine, dBFS)",
      A.ev("trend.traces[0].vs.length === 1 ? trend.traces[0].vs[0] : NaN"), 20 * Math.log10(0.5), 1e-9);
check("and LAF its value (dB)", A.ev("trend.traces[1].vs[0]"), -7.5, 1e-9);
'''
anchor = 'const [rms, level, pkpk, pf] = A.panels();\n'
assert t.count(anchor) == 1
t = t.replace(anchor, anchor + TREND_FIRST)

TREND_SECTION = r'''console.log("trend plot");
const nTraces = () => A.ev("trend.traces.length");
const addTraceVia = (ch, reading, unit, weighting, time) => {
    A.byId("mt-tr-ch").value = String(ch);
    A.byId("mt-tr-reading").value = reading;
    A.byId("mt-tr-reading").fire("change");
    if (weighting) A.byId("mt-tr-weighting").value = weighting;
    if (time) A.byId("mt-tr-time").value = time;
    if (unit) A.byId("mt-tr-unit").value = unit;
    A.byId("mt-tr-add").fire("click");
};
A.byId("mt-tr-reading").value = "level";
A.byId("mt-tr-reading").fire("change");
check("a sound level shows the weighting and time lists (1 = yes)",
      !A.byId("mt-tr-weighting").hidden && !A.byId("mt-tr-time").hidden ? 1 : 0, 1, 0);
addTraceVia(0, "peak_freq", "Hz");
check("Add trace: the peak frequency of channel 1 is a third trace", nTraces(), 3, 0);
check("the other readings hide the weighting and time lists (1 = yes)",
      A.byId("mt-tr-weighting").hidden && A.byId("mt-tr-time").hidden ? 1 : 0, 1, 0);
const nRms = A.ev("trend.traces[0].vs.length");
clock += 0.2;
A.deliver(READOUT);
check("a readout gives the peak frequency trace its value (Hz)", A.ev("trend.traces[2].vs[0]"), 1000.004, 1e-9);
check("and adds nothing to the meters' traces (values of RMS before and after)", A.ev("trend.traces[0].vs.length"), nRms, 0);
A.flush();
const plot = A.byId("mt-tr-plot");
check("two units: the plot keeps a right margin for the second axis (px)", A.ev("trendPlot.m.r"), 64, 0);
check("the plot strokes its traces (stroke calls, at least 3)", Math.min(plot.ctx.calls.stroke || 0, 3), 3, 0);
addTraceVia(0, "thd", "%");
check("a third unit is refused: still three traces", nTraces(), 3, 0);
check("and the reason is shown (1 = names the two axes)",
      A.byId("mt-tr-info").textContent.includes("two axes, in dBFS and Hz") ? 1 : 0, 1, 0);
addTraceVia(0, "peak_freq", "Hz");
check("the same trace twice is refused (1 = yes)",
      nTraces() === 3 && A.byId("mt-tr-info").textContent === "That trace is already plotted." ? 1 : 0, 1, 0);
const pfId = A.ev("trend.traces[2].id");
A.byId("mt-tr-list").fire("click", {target: {dataset: {remove: String(pfId)}}});
check("its remove button takes the trace away", nTraces(), 2, 0);
check("and the stored layout follows (1 = two traces stored)",
      JSON.parse(store["scm.meters.v1"]).trend.traces.length === 2 ? 1 : 0, 1, 0);
const crestPanel = A.panels().find(p => titleOf(p) === "Ch 1 · Crest factor");
crestPanel.querySelector('[data-act="trend"]').fire("click");
check("a panel's Add to the trend plot adds its reading in its unit (1 = crest factor in dB)",
      A.ev("trend.traces[2].reading + ' ' + trend.traces[2].unit") === "crest dB" ? 1 : 0, 1, 0);
addTraceVia(0, "level", "dBFS", "z", "f");
addTraceVia(0, "level", "dBFS", "c", "f");
addTraceVia(0, "level", "dBFS", "a", "s");
check("six traces in the six colours of the palette (1 = all different)",
      nTraces() === 6 && A.ev("new Set(trend.traces.map(t => t.color)).size") === 6 ? 1 : 0, 1, 0);
addTraceVia(0, "level", "dBFS", "c", "s");
check("a seventh is refused (1 = six traces and the reason)",
      nTraces() === 6 && A.byId("mt-tr-info").textContent === "At most 6 traces; remove one first." ? 1 : 0, 1, 0);
clock += 0.1;
A.deliver(metersMsg());
clock += 0.1;
A.deliver(metersMsg({levels: Object.assign({}, channel().levels, {zf: -5.5})}));
check("LZF trace: the two values in order (dB)", A.ev("trend.traces[3].vs[1] - trend.traces[3].vs[0]"), 0.52, 1e-9);
const csv = A.ev("trendCsv()").split("\r\n");
check("CSV: a header and one row per value (rows)", csv.length - 2,
      A.ev("trend.traces.reduce((n, t) => n + t.ts.length, 0)"), 0);
check("CSV: the header names the columns (1 = yes)", csv[0] === "time_utc,seconds,trace,value,unit" ? 1 : 0, 1, 0);
check("CSV: the first row starts at 0 s and rows run in time order (1 = yes)",
      csv[1].split(",")[1] === "0.000" &&
      csv.slice(1, -1).every((r, i, a) => i === 0 || r.split(",")[0] >= a[i - 1].split(",")[0]) ? 1 : 0, 1, 0);
check("CSV: a trace is named in words, quoted (1 = yes)",
      csv.some(r => r.includes('"Channel 1: sound level, Z weighting, Fast time weighting",-5.5,dBFS')) ? 1 : 0, 1, 0);
A.byId("mt-tr-csv").fire("click");
check("Save CSV hands the browser one file (1 = a Blob, and the message names it)",
      A.blobs.length === 1 && A.byId("mt-tr-info").textContent.startsWith("Saved meters-trend-") ? 1 : 0, 1, 0);
A.byId("mt-tr-span").value = "300";
A.byId("mt-tr-span").fire("change");
check("a span of 5 min is stored and stated (1 = yes)",
      JSON.parse(store["scm.meters.v1"]).trend.span === 300 &&
      A.byId("mt-tr-sum").textContent === "Trend plot: 6 traces, the last 5 min" ? 1 : 0, 1, 0);
clock += 3700;
A.deliver(metersMsg());
check("values older than an hour are dropped (age of the oldest RMS value, s, at most 3600)",
      Math.min(A.ev("nowS() - trend.traces[0].ts[0]"), 3600), A.ev("nowS() - trend.traces[0].ts[0]"), 0);
A.byId("mt-tr-clear").fire("click");
check("Clear empties every trace (values left)", A.ev("trend.traces.reduce((n, t) => n + t.ts.length, 0)"), 0, 0);
check("and keeps the traces", nTraces(), 6, 0);

'''
anchor = 'console.log("reload");\n'
assert t.count(anchor) == 1
t = t.replace(anchor, TREND_SECTION + anchor)

RELOAD = '''check("the trend plot's traces and span survive the reload (1 = six traces, 5 min)",
      B.ev("trend.traces.length") === 6 && B.byId("mt-tr-span").value === "300" ? 1 : 0, 1, 0);
'''
anchor = 'B.byId("mt-default").fire("click");\n'
assert t.count(anchor) == 1
t = t.replace(anchor, RELOAD + anchor)

P.write_text(t, encoding="utf-8")
print("ok")
