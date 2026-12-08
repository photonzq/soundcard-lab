"""The Meters page's trend plot: frontend/web/meters.html (layout and markup) and meters.js (traces against time).
Refuses to write unless every piece occurs exactly once. Run from the repository root."""
import pathlib

HTML = pathlib.Path(r"frontend\web\meters.html")
JS = pathlib.Path(r"frontend\web\meters.js")


def apply(path, edits):
    t = path.read_text(encoding="utf-8")
    for old, new in edits:
        assert t.count(old) == 1, (path.name, old[:80])
        t = t.replace(old, new)
    path.write_text(t, encoding="utf-8")
    print("edited", path)


apply(HTML, [
    ("main.meters-main { flex-direction: column; overflow-y: auto; }\n",
     "main.meters-main { flex-direction: column; overflow: hidden; }\n"),
    (".meter-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 12px; align-content: start;\n"
     "    align-items: start; }\n",
     ".meter-grid { flex: 1 1 auto; min-height: 0; overflow-y: auto; display: grid;\n"
     "    grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 12px; align-content: start; align-items: start; }\n"),
    (".meter-settings { display: grid; grid-template-columns: auto 1fr; gap: 4px 8px; align-items: center; margin-top: 4px; }\n",
     ".meter-settings { display: grid; grid-template-columns: auto 1fr; gap: 4px 8px; align-items: center; margin-top: 4px; }\n"
     ".trend { flex: none; }\n"
     ".trend-body { display: flex; flex-direction: column; gap: 8px; height: 36vh; min-height: 220px; margin-top: 8px; }\n"
     ".trend-tools { display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: center; }\n"
     ".trend-list { display: flex; flex-wrap: wrap; gap: 4px 16px; align-items: center; min-height: 20px; }\n"
     ".trace-chip { display: inline-flex; align-items: center; gap: 6px; }\n"
     ".trace-chip .swatch { display: inline-block; width: 16px; height: 3px; }\n"
     ".trend-body canvas { flex: 1; min-height: 0; }\n"),
    ('    <div id="mt-grid" class="meter-grid"></div>\n',
     '    <div id="mt-grid" class="meter-grid"></div>\n'
     '    <section class="panel trend">\n'
     '        <details id="mt-trend-box" open>\n'
     '            <summary id="mt-tr-sum">Trend plot</summary>\n'
     '            <div class="trend-body">\n'
     '                <div class="trend-tools">\n'
     '                    <label for="mt-tr-ch">Add a trace</label>\n'
     '                    <select id="mt-tr-ch" aria-label="Channel of the new trace"></select>\n'
     '                    <select id="mt-tr-reading" aria-label="Reading of the new trace"></select>\n'
     '                    <select id="mt-tr-weighting" aria-label="Frequency weighting of the new trace" hidden></select>\n'
     '                    <select id="mt-tr-time" aria-label="Time weighting of the new trace" hidden></select>\n'
     '                    <select id="mt-tr-unit" aria-label="Unit of the new trace"></select>\n'
     '                    <button type="button" id="mt-tr-add">Add trace</button>\n'
     '                    <label for="mt-tr-span">Show the last</label>\n'
     '                    <select id="mt-tr-span">\n'
     '                        <option value="30">30 s</option>\n'
     '                        <option value="60" selected>1 min</option>\n'
     '                        <option value="300">5 min</option>\n'
     '                        <option value="900">15 min</option>\n'
     '                        <option value="3600">1 h</option>\n'
     '                    </select>\n'
     '                    <button type="button" id="mt-tr-clear">Clear</button>\n'
     '                    <button type="button" id="mt-tr-csv">Save CSV</button>\n'
     '                    <span id="mt-tr-info" class="small" role="status"></span>\n'
     '                </div>\n'
     '                <div id="mt-tr-list" class="trend-list small"></div>\n'
     '                <canvas id="mt-tr-plot"></canvas>\n'
     '            </div>\n'
     '        </details>\n'
     '    </section>\n'),
])

TREND = r'''// ---- the trend plot -------------------------------------------------------------------------------------------------
// Chosen readings as traces against time, at the bottom of the page: at most six, in the six colours of the page's
// palette (interfaces.md, Section 9), on at most two vertical axes, one per unit (the first on the left, the second on
// the right). Each trace keeps the values of the last hour, whatever span is shown, stamped with the time they arrived;
// Save CSV writes them all.

function addTrace(spec, store = true) {
    const r = READINGS[spec.reading];
    if (!r) return false;
    const t = {weighting: "a", time: "f", ...traceSpec({ch: 0, unit: r.units[0], ...spec})};
    if (!r.units.includes(t.unit)) t.unit = r.units[0];
    if (trend.traces.some(x => sameTrace(x, t))) return trendSay("That trace is already plotted."), false;
    if (trend.traces.length >= TREND_COLORS.length)
        return trendSay(`At most ${TREND_COLORS.length} traces; remove one first.`), false;
    const units = [...new Set(trend.traces.map(x => x.unit))];
    if (!units.includes(t.unit) && units.length >= 2)
        return trendSay(`The plot has two axes, in ${units[0]} and ${units[1]}; remove the traces of one first.`), false;
    const used = new Set(trend.traces.map(x => x.color));
    t.color = TREND_COLORS.find(c => !used.has(c));
    t.id = trend.nextId++;
    t.ts = [];
    t.vs = [];
    trend.traces.push(t);
    trendSay("");
    renderTraceList();
    if (store) save();
    scheduleTrend();
    return true;
}

function removeTrace(id) {
    trend.traces = trend.traces.filter(t => t.id !== id);
    trendSay("");
    renderTraceList();
    save();
    scheduleTrend();
}

function trendSay(text) {
    $("mt-tr-info").textContent = text;
}

function unitLabel(u) {
    return u === "ratio" ? "ratio" : u;
}

function renderTraceList() {
    $("mt-tr-list").innerHTML = trend.traces.map(t =>
        `<span class="trace-chip" title="${longTitle(t)}"><span class="swatch" style="background: var(${t.color})"></span>` +
        `${title(t)} (${unitLabel(t.unit)})<button type="button" data-remove="${t.id}" title="Remove" ` +
        `aria-label="Remove ${title(t)}">✕</button></span>`).join("");
    const n = trend.traces.length;
    $("mt-tr-sum").textContent = n ? `Trend plot: ${n} trace${n === 1 ? "" : "s"}, the last ${SPANS[trend.span]}`
                                   : "Trend plot: no traces";
}

// Appends the newest value of every trace that the message from `source` feeds.
function trendSample(source) {
    const now = nowS();
    for (const tr of trend.traces) {
        if (!feeds(tr.reading, source)) continue;
        tr.ts.push(now);
        tr.vs.push(valueOf(tr));
        if (tr.ts[0] < now - TREND_KEEP_S - 60) {  // values older than an hour leave in batches
            const k = tr.ts.findIndex(x => x >= now - TREND_KEEP_S);
            tr.ts.splice(0, k);
            tr.vs.splice(0, k);
        }
    }
    scheduleTrend();
}

function scheduleTrend() {
    if (trendPending) return;
    trendPending = true;
    requestAnimationFrame(() => { trendPending = false; drawTrend(); });
}

// The first index whose time is at or after t (times ascending).
function firstAt(ts, t) {
    let lo = 0, hi = ts.length;
    while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (ts[mid] < t) lo = mid + 1; else hi = mid;
    }
    return lo;
}

// One trace's path: where several values fall in one pixel column, the column's lowest and highest value; a value of
// null leaves a gap.
function tracePath(P, X, Y, tr, i0) {
    const c = P.ctx;
    c.beginPath();
    let col = null, lo = 0, hi = 0, started = false;
    const flush = () => {
        if (col === null) return;
        const x = P.m.l + col + 0.5;
        if (!started) { c.moveTo(x, P.m.t + Y(hi)); started = true; } else c.lineTo(x, P.m.t + Y(hi));
        if (lo !== hi) c.lineTo(x, P.m.t + Y(lo));
    };
    for (let i = i0; i < tr.ts.length; i++) {
        const v = tr.vs[i];
        if (v === null) { flush(); col = null; started = false; continue; }
        const xc = Math.floor(X(tr.ts[i]));
        if (xc !== col) { flush(); col = xc; lo = hi = v; } else { lo = Math.min(lo, v); hi = Math.max(hi, v); }
    }
    flush();
}

function drawTrend() {
    const P = trendPlot;
    if (!P || !P.visible) return;
    const now = nowS(), span = trend.span, t0 = now - span;
    const axes = [...new Set(trend.traces.map(t => t.unit))].map(unit => ({unit, lo: Infinity, hi: -Infinity}));
    for (const tr of trend.traces) {
        const a = axes.find(x => x.unit === tr.unit);
        for (let i = firstAt(tr.ts, t0); i < tr.ts.length; i++) {
            const v = tr.vs[i];
            if (v !== null) { a.lo = Math.min(a.lo, v); a.hi = Math.max(a.hi, v); }
        }
    }
    P.m.r = axes.length > 1 ? 64 : 16;
    P.begin();
    const c = P.ctx;
    // time before now, in seconds, or in minutes for spans of five minutes and more
    const k = span >= 300 ? 60 : 1, xs = niceStep(span / k, 6);
    const X = t => (t - t0) / span * P.pw;
    for (let u = -Math.floor(span / k / xs + 1e-9) * xs; u <= 1e-9; u += xs) P.gridX(X(now + u * k), fmt(u, xs));
    const scales = axes.map(a => {
        if (!(a.hi >= a.lo)) return null;  // no value in the span yet
        const pad = a.hi > a.lo ? 0.05 * (a.hi - a.lo) : Math.max(Math.abs(a.hi) * 0.01, 1e-6);
        const lo = a.lo - pad, hi = a.hi + pad, step = niceStep(hi - lo, 5);
        return {lo, hi, step, Y: v => P.ph - (v - lo) / (hi - lo) * P.ph};
    });
    const ticks = s => {
        const out = [];
        for (let v = Math.ceil(s.lo / s.step) * s.step; v <= s.hi + 1e-12; v += s.step) out.push(v);
        return out;
    };
    if (scales[0]) for (const v of ticks(scales[0])) P.gridY(scales[0].Y(v), fmt(v, scales[0].step));
    P.frame(k === 60 ? "min" : "s", axes.length ? unitLabel(axes[0].unit) : "");
    if (scales[1]) {
        c.fillStyle = cssVar("--text2");
        c.textAlign = "left";
        c.textBaseline = "middle";
        for (const v of ticks(scales[1])) c.fillText(fmt(v, scales[1].step), P.m.l + P.pw + 6, P.m.t + scales[1].Y(v));
        c.textBaseline = "top";
        c.textAlign = "right";
        c.fillText(unitLabel(axes[1].unit), P.w - 4, P.m.t);
    }
    P.clip();
    for (const tr of trend.traces) {
        const s = scales[axes.findIndex(a => a.unit === tr.unit)];
        if (!s) continue;
        c.strokeStyle = cssVar(tr.color);
        c.lineWidth = 1.5;
        tracePath(P, X, s.Y, tr, Math.max(0, firstAt(tr.ts, t0) - 1));
        c.stroke();
    }
    P.unclip();
    if (!trend.traces.length) P.message("No traces: choose a channel and a reading above, then Add trace");
    else if (scales.every(s => !s)) P.message("Waiting for values");
}

// Every trace's values, one row per value in time order: the time in UTC, the seconds from the first value, the
// trace in words, the value and its unit.
function trendCsv() {
    const all = [];
    for (const tr of trend.traces) for (let i = 0; i < tr.ts.length; i++) all.push([tr.ts[i], tr, tr.vs[i]]);
    all.sort((a, b) => a[0] - b[0]);
    const first = all.length ? all[0][0] : 0;
    const rows = ["time_utc,seconds,trace,value,unit"];
    for (const [t, tr, v] of all) {
        rows.push(`${new Date(t * 1000).toISOString()},${(t - first).toFixed(3)},"${longTitle(tr)}",` +
                  `${v === null ? "" : v},${unitLabel(tr.unit)}`);
    }
    return rows.join("\r\n") + "\r\n";
}

function saveCsv() {
    if (!trend.traces.some(t => t.ts.length)) return trendSay("Nothing to save yet.");
    const d = new Date(), p2 = n => String(n).padStart(2, "0");
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([trendCsv()], {type: "text/csv"}));
    a.download = `meters-trend-${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}-` +
                 `${p2(d.getHours())}${p2(d.getMinutes())}${p2(d.getSeconds())}.csv`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    trendSay(`Saved ${a.download}.`);
}

function fillTrendUnits() {
    const reading = $("mt-tr-reading").value, r = READINGS[reading], s = $("mt-tr-unit"), keep = s.value;
    s.innerHTML = "";
    r.units.forEach(u => s.add(new Option(unitLabel(u), u)));
    if (r.units.includes(keep)) s.value = keep;
    $("mt-tr-weighting").hidden = reading !== "level";
    $("mt-tr-time").hidden = reading !== "level";
}

'''

CONTROLS = r'''Object.entries(READINGS).forEach(([k, r]) => $("mt-tr-reading").add(new Option(r.label, k)));
Object.entries(WEIGHTINGS).forEach(([k, w]) => $("mt-tr-weighting").add(new Option(w, k)));
Object.entries(TIMES).forEach(([k, w]) => $("mt-tr-time").add(new Option(w, k)));
$("mt-tr-weighting").value = "a";
fillTrendUnits();
$("mt-tr-reading").addEventListener("change", fillTrendUnits);
$("mt-tr-add").addEventListener("click", () => addTrace({
    reading: $("mt-tr-reading").value, ch: parseInt($("mt-tr-ch").value || "0", 10), unit: $("mt-tr-unit").value,
    weighting: $("mt-tr-weighting").value, time: $("mt-tr-time").value}));
$("mt-tr-list").addEventListener("click", ev => {
    const id = ev.target && ev.target.dataset ? ev.target.dataset.remove : undefined;
    if (id !== undefined) removeTrace(parseInt(id, 10));
});
$("mt-tr-span").addEventListener("change", () => {
    trend.span = parseInt($("mt-tr-span").value, 10);
    renderTraceList();
    save();
    scheduleTrend();
});
$("mt-tr-clear").addEventListener("click", () => {
    trend.traces.forEach(t => { t.ts = []; t.vs = []; });
    trendSay("");
    scheduleTrend();
});
$("mt-tr-csv").addEventListener("click", saveCsv);
$("mt-trend-box").addEventListener("toggle", scheduleTrend);
trendPlot = new Plot($("mt-tr-plot"), 16, scheduleTrend);
setInterval(scheduleTrend, 1000);  // the time axis moves on while no values arrive
'''

apply(JS, [
    ("// gateway's measurements in the readout (Section 18).\n",
     "// gateway's measurements in the readout (Section 18). A trend plot at the bottom draws chosen readings against time.\n"),
    ("let lastMeters = null, lastReadout = null;\n",
     "let lastMeters = null, lastReadout = null;\n"
     "\n"
     "const TREND_COLORS = [\"--ch1\", \"--ch2\", \"--ch3\", \"--ch4\", \"--cross\", \"--marker\"];  // style.css, Section 9\n"
     "const TREND_KEEP_S = 3600;  // values kept per trace, whatever span is shown\n"
     "const SPANS = {30: \"30 s\", 60: \"1 min\", 300: \"5 min\", 900: \"15 min\", 3600: \"1 h\"};\n"
     "const DEFAULT_TRACES = [{reading: \"rms\", ch: 0, unit: \"dBFS\"},\n"
     "                        {reading: \"level\", ch: 0, weighting: \"a\", time: \"f\", unit: \"dBFS\"}];\n"
     "const trend = {span: 60, traces: [], nextId: 1};\n"
     "let trendPlot = null, trendPending = false;\n"
     "const nowS = () => Date.now() / 1000;\n"
     "const traceSpec = t => ({reading: t.reading, ch: t.ch, unit: t.unit, weighting: t.weighting, time: t.time});\n"
     "const sameTrace = (a, b) => a.reading === b.reading && a.ch === b.ch && a.unit === b.unit &&\n"
     "    (a.reading !== \"level\" || (a.weighting === b.weighting && a.time === b.time));\n"
     "// Whether a message from `source` (\"meters\" or \"readout\") carries a reading.\n"
     "const feeds = (reading, source) => {\n"
     "    const src = READINGS[reading].src;\n"
     "    return source === \"meters\" ? (src === \"meters\" || src === \"level\") : (src === \"spectrum\" || src === \"waveform\");\n"
     "};\n"),
    ("    localStorage.setItem(STORE, JSON.stringify({interval: $(\"mt-interval\").value, panels: keep}));\n",
     "    localStorage.setItem(STORE, JSON.stringify({interval: $(\"mt-interval\").value, panels: keep,\n"
     "                                                trend: {span: trend.span, traces: trend.traces.map(traceSpec)}}));\n"),
    ("    (s && Array.isArray(s.panels) ? s.panels : DEFAULTS).forEach(p => addPanel(p, false));\n",
     "    (s && Array.isArray(s.panels) ? s.panels : DEFAULTS).forEach(p => addPanel(p, false));\n"
     "    if (s && s.trend && SPANS[s.trend.span]) {\n"
     "        trend.span = s.trend.span;\n"
     "        $(\"mt-tr-span\").value = String(s.trend.span);\n"
     "    }\n"
     "    (s && s.trend && Array.isArray(s.trend.traces) ? s.trend.traces : DEFAULT_TRACES).forEach(t => addTrace(t, false));\n"
     "    renderTraceList();\n"),
    ("            <label>History</label><input type=\"checkbox\" data-f=\"history\">\n",
     "            <label>History</label><input type=\"checkbox\" data-f=\"history\">\n"
     "            <label>Trend</label><button type=\"button\" data-act=\"trend\">Add to the trend plot</button>\n"),
    ("    el.querySelector(\".meter-set\").addEventListener(\"click\", () => {\n",
     "    el.querySelector('[data-act=\"trend\"]').addEventListener(\"click\", () => addTrace(traceSpec(panel)));\n"
     "    el.querySelector(\".meter-set\").addEventListener(\"click\", () => {\n"),
    ("""    panels.forEach(p => {
        const src = READINGS[p.reading].src;
        const mine = source === "meters" ? (src === "meters" || src === "level") : (src === "spectrum" || src === "waveform");
        if (!mine) return;
""", """    panels.forEach(p => {
        if (!feeds(p.reading, source)) return;
"""),
    ("        render(p);\n    });\n}\n",
     "        render(p);\n    });\n    trendSample(source);\n}\n"),
    ("""    if (keep && parseInt(keep, 10) < channels) s.value = keep;
    panels.forEach(fillSettings);
""", """    if (keep && parseInt(keep, 10) < channels) s.value = keep;
    const tc = $("mt-tr-ch"), tkeep = tc.value;
    tc.innerHTML = "";
    for (let c = 0; c < channels; c++) tc.add(new Option(`Channel ${c + 1}`, `${c}`));
    if (tkeep && parseInt(tkeep, 10) < channels) tc.value = tkeep;
    panels.forEach(fillSettings);
"""),
    ("// ---- controls ---", TREND + "// ---- controls ---"),
    ("window.addEventListener(\"resize\", () => panels.forEach(drawHistory));\nload();\n",
     "window.addEventListener(\"resize\", () => panels.forEach(drawHistory));\n" + CONTROLS + "load();\n"),
])
