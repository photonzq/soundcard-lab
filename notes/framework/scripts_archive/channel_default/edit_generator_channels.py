"""Channels 1 and 2 by default on the Generator page too (the user's request; framework_plan.md, Section 68.3): the
output preview's two plots get the main page's tickboxes, one per output, outputs 1 and 2 until a box is ticked, and
the readout table shows the outputs either plot shows. The tickboxes move into plot.js, which both pages load, so that
the main page and the Generator page share one implementation.

  frontend/web/plot.js         channelTicks(name, word, changed, store, noun) and DEFAULT_CHANNELS, from app.js, with
                               the browser store passed in ({get, set}; none: nothing kept) and the channel's noun;
  frontend/web/app.js          its own copy removed; the Scope and Spectrum pass PLOT_STORE (remember, recalled);
  frontend/web/generator.js    pvTimeTicks and pvFreqTicks (kept under scm-ui:/generator:plot-<name>-hidden), built
                               from the state's output channels; the time plot, its Auto range and the spectrum skip
                               an unticked output and say so when none is ticked; outTable and pvTable take the list
                               of outputs shown; a tick redraws the plot and the table;
  frontend/web/generator.html  "Output in time shows" and "Output spectrum shows" in Preview settings;
  frontend/web/index.css, style.css  the tickboxes' rules (.plot-chs) shared.

Each anchor must occur exactly once; the files' line endings are kept. Argument: the repository root.

    python edit_generator_channels.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    path = ROOT / rel
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: anchor found {n} times: {old[:80]!r}")
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


OLD_TICKS = """// The channels a plot shows (README, Display): a tickbox per input channel beside the plot's name in the Display panel,
// in the trace's colour, in the element `<name>-chs`; a channel unticked is not drawn. Kept in the browser per page
// under `<name>-hidden` (the channels unticked, from 0), as the plots' layout is. Until a box is ticked or unticked
// (nothing kept in the browser), a stream with more than DEFAULT_CHANNELS channels shows its first DEFAULT_CHANNELS
// only (framework_plan.md, Section 68): an interface that lists loopback or other channels beside its two analog ones
// starts with those two. `word` names the plot in the tickboxes' tooltips; `changed` runs after a tick.
const DEFAULT_CHANNELS = 2;  // the user's choice (framework_plan.md, Section 68)
function channelTicks(name, word, changed) {
    const hidden = new Set();
    let built = -1;
    let chosen = false;  // a box ticked or unticked, on this page or before the reload (an empty list kept counts)
    // with one channel there is no tickbox, so a channel hidden while there were more is shown again
    const shows = ch => built <= 1 || !hidden.has(ch);
    function build(n) {
        if (n === built) return;
        if (built < 0) {  // the first time: the channels hidden before the reload
            const kept = recalled(name + "-hidden");
            chosen = kept !== null && kept !== undefined;
            for (const v of (kept || "").split(",")) if (v !== "" && v >= 0) hidden.add(+v);
        }
        if (!chosen) {  // the default, again for each channel count until a choice is made
            hidden.clear();
            for (let ch = DEFAULT_CHANNELS; ch < n; ch++) hidden.add(ch);
        }
        built = n;
        const items = [];
        for (let ch = 0; n > 1 && ch < n; ch++) {  // one channel: nothing to choose
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.id = `${name}-ch-${ch}`;
            cb.checked = shows(ch);
            cb.addEventListener("change", () => {
                chosen = true;
                if (cb.checked) hidden.delete(ch); else hidden.add(ch);
                remember(name + "-hidden", [...hidden].sort((a, b) => a - b).join(","));
                changed();
            });
            const lab = document.createElement("label");
            lab.title = `Show channel ${ch + 1} in the ${word}`;
            const key = document.createElement("span");
            key.className = "trace-key-" + (ch % TRACES.length + 1);  // the colour of its trace
            key.textContent = String(ch + 1);
            lab.append(cb, key);
            items.push(lab, " ");
        }
        $(name + "-chs").replaceChildren(...items);
    }
    return {shows, build};
}
"""

NEW_APP = """// The channels a plot shows (README, Display): a tickbox per input channel beside the plot's name in the Display panel
// (channelTicks, plot.js; channels 1 and 2 until a box is ticked, framework_plan.md, Section 68), kept in the browser
// per page under `<name>-hidden` (the channels unticked, from 0), as the plots' layout is.
const PLOT_STORE = {get: k => recalled(k), set: (k, v) => remember(k, v)};
"""

SHARED = """const TRACES = ["--ch1", "--ch2", "--ch3", "--ch4"];

// The channels a plot shows (frontend/README.md, Display; the Generator page's Preview settings): a tickbox per channel
// in the trace's colour, in the element `<name>-chs`; a channel unticked is not drawn. `store` ({get(key),
// set(key, value)}; none: nothing kept) keeps the choice in the browser under `<name>-hidden`, the channels unticked
// from 0. Until a box is ticked or unticked, with nothing kept, a stream of more than DEFAULT_CHANNELS channels shows
// its first DEFAULT_CHANNELS only, again for each count of channels (framework_plan.md, Section 68): an interface that
// lists loopback or other channels beside its two analog ones starts with those two. A choice made, an empty one
// included (every channel shown), stays, and channels beyond the count it was made for are shown. `word` names the
// plot in the tooltips, `noun` the channel ("channel", "output"); `changed` runs after a tick. One channel: no box.
const DEFAULT_CHANNELS = 2;  // the user's choice (framework_plan.md, Section 68)
function channelTicks(name, word, changed, store, noun = "channel") {
    const keep = store || {get: () => null, set() {}};
    const hidden = new Set();
    let built = -1;
    let chosen = false;  // a box ticked or unticked, on this page or before the reload (an empty list kept counts)
    // with one channel there is no tickbox, so a channel hidden while there were more is shown again
    const shows = ch => built <= 1 || !hidden.has(ch);
    function build(n) {
        if (n === built) return;
        if (built < 0) {  // the first time: the channels hidden before the reload
            const kept = keep.get(name + "-hidden");
            chosen = kept !== null && kept !== undefined;
            for (const v of (kept || "").split(",")) if (v !== "" && v >= 0) hidden.add(+v);
        }
        if (!chosen) {  // the default, again for each channel count until a choice is made
            hidden.clear();
            for (let ch = DEFAULT_CHANNELS; ch < n; ch++) hidden.add(ch);
        }
        built = n;
        const items = [];
        for (let ch = 0; n > 1 && ch < n; ch++) {  // one channel: nothing to choose
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.id = `${name}-ch-${ch}`;
            cb.checked = shows(ch);
            cb.addEventListener("change", () => {
                chosen = true;
                if (cb.checked) hidden.delete(ch); else hidden.add(ch);
                keep.set(name + "-hidden", [...hidden].sort((a, b) => a - b).join(","));
                changed();
            });
            const lab = document.createElement("label");
            lab.title = `Show ${noun} ${ch + 1} in the ${word}`;
            const key = document.createElement("span");
            key.className = "trace-key-" + (ch % TRACES.length + 1);  // the colour of its trace
            key.textContent = String(ch + 1);
            lab.append(cb, key);
            items.push(lab, " ");
        }
        document.getElementById(name + "-chs").replaceChildren(...items);
    }
    return {shows, build};
}"""

GEN = [
    ("""    showOutputDevice(m);
    showDiagram(m);""", """    showOutputDevice(m);
    showPreviewChannels(m);
    showDiagram(m);"""),
    ("""    for (let ch = 0; ch < chans; ch++) {  // each output's samples in its own units (K > 0 keeps the order)
        const k = pu.k(ch);""", """    for (let ch = 0; ch < chans; ch++) {  // each output's samples in its own units (K > 0 keeps the order)
        if (!pvTimeTicks.shows(ch)) continue;  // Auto holds the outputs shown
        const k = pu.k(ch);"""),
    ("""        for (let ch = 0; ch < f.channels; ch++) {
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            const k = pu.k(ch);""", """        for (let ch = 0; ch < f.channels; ch++) {
            if (!pvTimeTicks.shows(ch)) continue;  // unticked in Preview settings
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            const k = pu.k(ch);"""),
    ("""    if (!timeFrame) P.message(state && !state.output ? "no output stream" : "no data");""",
     """    if (!timeFrame) P.message(state && !state.output ? "no output stream" : "no data");
    else if (!Array.from({length: timeFrame.channels}, (_, ch) => ch).some(pvTimeTicks.shows))
        P.message("No output ticked in Preview settings");"""),
    ("""        for (let ch = 0; ch < f.channels; ch++) {
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            // a bin's level""", """        for (let ch = 0; ch < f.channels; ch++) {
            if (!pvFreqTicks.shows(ch)) continue;  // unticked in Preview settings
            c.strokeStyle = cssVar(TRACES[ch % TRACES.length]);
            c.lineWidth = 1;
            // a bin's level"""),
    ("""    if (!specFrame) P.message(state && !state.output ? "no output stream" : "no data");""",
     """    if (!specFrame) P.message(state && !state.output ? "no output stream" : "no data");
    else if (!Array.from({length: specFrame.channels}, (_, ch) => ch).some(pvFreqTicks.shows))
        P.message("No output ticked in Preview settings");"""),
    ("""let pvCells = null;  // {n: the columns, names: a name cell per row, cells: per row a value cell per column}""",
     """let pvCells = null;  // {key: the outputs shown, names: a name cell per row, cells: per row a value cell per column}

// The outputs the preview shows (framework_plan.md, Section 68): a tickbox per output beside "Output in time shows" and
// "Output spectrum shows" in Preview settings (channelTicks, plot.js), outputs 1 and 2 until a box is ticked, kept in
// the browser for this page. The readout table shows the outputs either plot shows. With one output there is nothing
// to choose, and the two rows are hidden.
const PV_STORE = {
    get: k => { try { return globalThis.localStorage ? localStorage.getItem("scm-ui:/generator:plot-" + k) : null; }
                catch (_) { return null; } },
    set: (k, v) => { try { if (globalThis.localStorage) localStorage.setItem("scm-ui:/generator:plot-" + k, v); }
                     catch (_) { /* not kept */ } },
};
const pvTimeTicks = channelTicks("pvt", "output in time", () => { requestDraw("time"); redrawOutTable(); },
                                 PV_STORE, "output");
const pvFreqTicks = channelTicks("pvf", "output spectrum", () => { requestDraw("freq"); redrawOutTable(); },
                                 PV_STORE, "output");
function showPreviewChannels(m) {
    const C = m && m.output ? m.output.channels : 0;
    pvTimeTicks.build(C);
    pvFreqTicks.build(C);
    for (const id of ["pvt-lab", "pvt-chs", "pvf-lab", "pvf-chs"]) put($(id), "hidden", C <= 1);
}
function redrawOutTable() {
    if (lastReadout) outTable(lastReadout.channels || [], !!staleSince);
}"""),
    ("""function pvTable(n) {
    if (pvCells && pvCells.n === n) return pvCells;
    const t = $("pv-table");
    t.textContent = "";
    t.style.width = `${16 + 11 * n}ch`;
    const cg = el("colgroup", null, t);
    el("col", null, cg).style.width = "16ch";
    for (let c = 0; c < n; c++) el("col", null, cg).style.width = "11ch";
    const head = el("tr", null, t);
    el("th", null, head);
    for (let c = 0; c < n; c++) {""", """function pvTable(cs) {  // cs: the outputs shown, from 0
    const key = cs.join(","), n = cs.length;
    if (pvCells && pvCells.key === key) return pvCells;
    const t = $("pv-table");
    t.textContent = "";
    t.style.width = `${16 + 11 * n}ch`;
    const cg = el("colgroup", null, t);
    el("col", null, cg).style.width = "16ch";
    for (let k = 0; k < n; k++) el("col", null, cg).style.width = "11ch";
    const head = el("tr", null, t);
    el("th", null, head);
    for (const c of cs) {"""),
    ("""    pvCells = {n, names: [], cells: []};""", """    pvCells = {key, names: [], cells: []};"""),
    ("""    const pu = previewUnits(), pre = readoutPrefix(stale ? [] : ch, pu);  // with no peak, the prefix shown last
    const n = ch.length || Math.max(1, pu.C);
    const cols = Array.from({length: n}, (_, c) => (stale ? {} : ch[c] || {}));""",
     """    const pu = previewUnits(), n = ch.length || Math.max(1, pu.C);
    // the columns: the outputs the time plot or the spectrum shows (Section 68); the prefix follows them
    const cs = Array.from({length: n}, (_, c) => c).filter(c => pvTimeTicks.shows(c) || pvFreqTicks.shows(c));
    const pre = readoutPrefix(stale ? [] : ch.map((x, c) => (cs.includes(c) ? x : {})), pu);  // none: the last
    const cols = cs.map(c => (stale ? {} : ch[c] || {}));"""),
    ("""    const t = pvTable(n);
    rowsShown.forEach(([name, f], r) => {
        put(t.names[r], "textContent", name);
        cols.forEach((x, c) => put(t.cells[r][c], "textContent", f(x, c)));""",
     """    const t = pvTable(cs);
    rowsShown.forEach(([name, f], r) => {
        put(t.names[r], "textContent", name);
        cols.forEach((x, k) => put(t.cells[r][k], "textContent", f(x, cs[k])));"""),
]


def main():
    edit("frontend/web/plot.js", [('const TRACES = ["--ch1", "--ch2", "--ch3", "--ch4"];', SHARED)])
    edit("frontend/web/app.js", [
        (OLD_TICKS, NEW_APP),
        ('const scopeTicks = channelTicks("scope", "scope", () => {', 'const scopeTicks = channelTicks("scope", "scope", () => {'),
        ("""    persistCache = null;  // the picture painted again without the channel
    requestDraw();
    redrawReadout();
});""", """    persistCache = null;  // the picture painted again without the channel
    requestDraw();
    redrawReadout();
}, PLOT_STORE);"""),
        ("""const specTicks = channelTicks("spec", "spectrum", () => {
    requestDraw();
    redrawReadout();
});""", """const specTicks = channelTicks("spec", "spectrum", () => {
    requestDraw();
    redrawReadout();
}, PLOT_STORE);"""),
    ])
    edit("frontend/web/generator.js", GEN)
    edit("frontend/web/generator.html", [
        ("""                <div class="form pv-form">
                    <label for="pv-span">Time span</label>""",
         """                <div class="form pv-form">
                    <span id="pvt-lab">Output in time shows</span><span id="pvt-chs" class="plot-chs"></span>
                    <span id="pvf-lab">Output spectrum shows</span><span id="pvf-chs" class="plot-chs"></span>
                    <label for="pv-span">Time span</label>"""),
    ])
    rules = (".plot-chs { margin-left: 2px; display: inline-block; white-space: nowrap; }\n"
             ".plot-chs label { margin-right: 2px; }\n"
             ".plot-chs input { margin-left: 2px; margin-right: 1px; }\n")
    edit("frontend/web/index.css", [(rules, "")])
    edit("frontend/web/style.css", [(".trace-key-1 { color: var(--ch1); font-weight: 600; }",
                                     "/* A plot's tickboxes, one per channel (channelTicks, plot.js): the main page's Display, the Generator's\n"
                                     "   Preview settings. */\n" + rules + ".trace-key-1 { color: var(--ch1); font-weight: 600; }")])


if __name__ == "__main__":
    main()
