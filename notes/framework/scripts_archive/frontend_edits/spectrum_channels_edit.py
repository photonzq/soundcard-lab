"""The spectrum's channel tickboxes beside Spectrum in the Display panel and its mini legend, with the scope's tickboxes
made from the same helper (frontend/web/app.js, index.html, index.css). Run from the repository's root; each passage
must be found exactly once."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:90])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


OLD_SCOPE = '''// The scope's channels shown (README, Display): a tickbox per input channel beside Scope, in the trace's colour; a
// channel unticked is not drawn, not counted in Auto's range and left out of the persistence picture. Its trigger and
// its measurements stay. Kept in the browser per page, as the plots' layout is.
const scopeHidden = new Set();
let scopeChsBuilt = -1;
function scopeShows(ch) { return !scopeHidden.has(ch); }
function scopeChannelBoxes(n) {
    if (n === scopeChsBuilt) return;
    if (scopeChsBuilt < 0) {  // the first time: the channels hidden before the reload
        for (const v of (recalled("scope-hidden") || "").split(",")) if (v !== "" && v >= 0) scopeHidden.add(+v);
    }
    scopeChsBuilt = n;
    const items = [];
    for (let ch = 0; n > 1 && ch < n; ch++) {  // one channel: nothing to choose
        const cb = document.createElement("input");
        cb.type = "checkbox";
        cb.id = `scope-ch-${ch}`;
        cb.checked = scopeShows(ch);
        cb.addEventListener("change", () => {
            if (cb.checked) scopeHidden.delete(ch); else scopeHidden.add(ch);
            remember("scope-hidden", [...scopeHidden].sort((a, b) => a - b).join(","));
            persistCache = null;  // the picture painted again without the channel
            requestDraw();
        });
        const lab = document.createElement("label");
        lab.title = `Show channel ${ch + 1} in the scope`;
        const key = document.createElement("span");
        key.className = "trace-key-" + (ch % TRACES.length + 1);  // the colour of its trace
        key.textContent = String(ch + 1);
        lab.append(cb, key);
        items.push(lab, " ");
    }
    $("scope-chs").replaceChildren(...items);
}
'''

NEW_SCOPE = '''// The channels a plot shows (README, Display): a tickbox per input channel beside the plot's name in the Display panel,
// in the trace's colour, in the element `<name>-chs`; a channel unticked is not drawn. Kept in the browser per page
// under `<name>-hidden` (the channels unticked, from 0), as the plots' layout is. `word` names the plot in the
// tickboxes' tooltips; `changed` runs after a tick.
function channelTicks(name, word, changed) {
    const hidden = new Set();
    let built = -1;
    // with one channel there is no tickbox, so a channel hidden while there were more is shown again
    const shows = ch => built <= 1 || !hidden.has(ch);
    function build(n) {
        if (n === built) return;
        if (built < 0) {  // the first time: the channels hidden before the reload
            for (const v of (recalled(name + "-hidden") || "").split(",")) if (v !== "" && v >= 0) hidden.add(+v);
        }
        built = n;
        const items = [];
        for (let ch = 0; n > 1 && ch < n; ch++) {  // one channel: nothing to choose
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.id = `${name}-ch-${ch}`;
            cb.checked = shows(ch);
            cb.addEventListener("change", () => {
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

// The scope's: a channel unticked is not drawn, not counted in Auto's range and left out of the persistence picture.
// Its trigger and its measurements stay.
const scopeTicks = channelTicks("scope", "scope", () => {
    persistCache = null;  // the picture painted again without the channel
    requestDraw();
});
const scopeShows = scopeTicks.shows;
const scopeChannelBoxes = scopeTicks.build;

// The spectrum's: a channel unticked is not drawn, in the octave bands too. The cross-spectrum row keeps its own box
// (Cross, in the Spectrum panel), and the cursor's readout and the measurements keep every channel, as the scope's do.
const specTicks = channelTicks("spec", "spectrum", () => requestDraw());
const specShows = specTicks.shows;

// The mini legend at a plot's top left, as the Lock-in's strip chart has it: [text, colour variable] per trace drawn.
function plotLegend(P, entries) {
    const c = P.ctx;
    c.font = FONT;
    c.textAlign = "left";
    c.textBaseline = "top";
    entries.forEach(([text, colour], k) => {
        c.fillStyle = cssVar(colour);
        c.fillText(text, P.m.l + 8, P.m.t + 6 + 16 * k);
    });
}
'''

OLD_SCOPE_LEGEND = '''    if (scopeFrame && scopeFrame.channels > 1) {
        c.font = FONT;
        c.textAlign = "left";
        c.textBaseline = "top";
        let k = 0;
        for (let ch = 0; ch < scopeFrame.channels; ch++) {
            if (!scopeShows(ch)) continue;
            c.fillStyle = cssVar(TRACES[ch % TRACES.length]);
            c.fillText(`Ch ${ch + 1}`, P.m.l + 8, P.m.t + 6 + 16 * k++);
        }
    }
'''
NEW_SCOPE_LEGEND = '''    if (scopeFrame && scopeFrame.channels > 1)
        plotLegend(P, Array.from({length: scopeFrame.channels}, (_, ch) => ch).filter(scopeShows)
            .map(ch => [`Ch ${ch + 1}`, TRACES[ch % TRACES.length]]));
'''

OLD_SPEC = '''    drawBand(P, ax, X);
    if (specFrame) {
        const f = specFrame;
        const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1;  // the cross-spectrum comes last
        const corrRow = crossRow >= 0 && corrShown() ? crossRow : -1;  // a correlation: the cross box draws it'''
NEW_SPEC = '''    drawBand(P, ax, X);
    // the traces drawn, for the legend: [text, colour variable]; null without a frame
    let legend = null, inputRows = 0;
    if (specFrame) {
        const f = specFrame;
        const crossRow = (f.flags & FLAG_CROSS) ? f.channels - 1 : -1;  // the cross-spectrum comes last
        const corrRow = crossRow >= 0 && corrShown() ? crossRow : -1;  // a correlation: the cross box draws it
        inputRows = crossRow >= 0 ? f.channels - 1 : f.channels;
        legend = [];
        for (let ch = 0; ch < inputRows; ch++) if (specShows(ch)) legend.push([`Ch ${ch + 1}`, TRACES[ch % TRACES.length]]);
        if (crossRow >= 0 && corrRow < 0 && !$("rta-on").checked) legend.push(["Cross", "--cross"]);
        if (inputRows < 2 && crossRow < 0) legend = [];  // one trace: nothing to tell apart'''

OLD_RTA = '''            for (let ch = 0; ch < f.channels; ch++) {
                if (ch === crossRow) continue;
                const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
                const bands = octaveBands(f, d, enbw, b, ax.fmin);'''
NEW_RTA = '''            for (let ch = 0; ch < f.channels; ch++) {
                if (ch === crossRow || !specShows(ch)) continue;  // a channel unticked beside Spectrum
                const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
                const bands = octaveBands(f, d, enbw, b, ax.fmin);'''

OLD_LINES = '''            for (let ch = 0; ch < f.channels; ch++) {
                if (ch === corrRow) continue;
                const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
                c.strokeStyle = cssVar(ch === crossRow ? "--cross" : TRACES[ch % TRACES.length]);'''
NEW_LINES = '''            for (let ch = 0; ch < f.channels; ch++) {
                if (ch === corrRow || (ch !== crossRow && !specShows(ch))) continue;  // unticked beside Spectrum
                const d = f.data.subarray(ch * f.points, (ch + 1) * f.points);
                c.strokeStyle = cssVar(ch === crossRow ? "--cross" : TRACES[ch % TRACES.length]);'''

OLD_SPEC_END = '''    P.unclip();
    specCursor();
    if (!specFrame) P.message(noDataText());'''
NEW_SPEC_END = '''    P.unclip();
    if (legend && legend.length) plotLegend(P, legend);
    specCursor();
    if (!specFrame) P.message(noDataText());
    else if (inputRows > 0 && legend && !legend.length && Array.from({length: inputRows}, (_, ch) => ch).every(ch => !specShows(ch)))
        P.message("No channel ticked beside Spectrum in the Display panel");'''

edit("frontend/web/app.js", [
    (OLD_SCOPE, NEW_SCOPE),
    (OLD_SCOPE_LEGEND, NEW_SCOPE_LEGEND),
    (OLD_SPEC, NEW_SPEC),
    (OLD_RTA, NEW_RTA),
    (OLD_LINES, NEW_LINES),
    (OLD_SPEC_END, NEW_SPEC_END),
    ("    scopeChannelBoxes(inputChannels());\n",
     "    scopeChannelBoxes(inputChannels());\n    specTicks.build(inputChannels());\n"),
])
edit("frontend/web/index.html", [
    ('<span id="scope-chs" class="scope-chs"></span><br>\n'
     '                    <label><input type="checkbox" id="show-spectrum" checked data-persist> Spectrum</label><br>',
     '<span id="scope-chs" class="plot-chs"></span><br>\n'
     '                    <label><input type="checkbox" id="show-spectrum" checked data-persist> Spectrum</label>\n'
     '                    <span id="spec-chs" class="plot-chs"></span><br>'),
])
edit("frontend/web/index.css", [
    ("/* The scope's channel tickboxes beside Scope in the Display panel (layout only). */\n"
     ".scope-chs { margin-left: 6px; }\n"
     ".scope-chs label { margin-right: 4px; white-space: nowrap; }",
     "/* The channel tickboxes beside Scope and Spectrum in the Display panel (layout only). */\n"
     "/* the group stays on its plot's line, moving under it as a whole only where the panel is too narrow */\n"
     ".plot-chs { margin-left: 2px; display: inline-block; white-space: nowrap; }\n"
     ".plot-chs label { margin-right: 2px; }\n"
     ".plot-chs input { margin-left: 2px; margin-right: 1px; }"),
])
print("ok")

# The checks (frontend/checks/page_logic_check.js), after the scope's block, and the documents.
CHECK_ANCHOR = ('    elements["vrange"].value = prevRange;\n'
                '    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, scopeVals));\n}\n')
CHECK_BLOCK = Path(__file__).with_name("spectrum_channels_check_block.js").read_text(encoding="utf-8")
edit("frontend/checks/page_logic_check.js", [(CHECK_ANCHOR, CHECK_ANCHOR + CHECK_BLOCK)])
edit("frontend/README.md", [
    ("the channels it draws at its top left in their colours, as the Lock-in page's strip chart does), the frequency axis of",
     "the channels it draws at its top left in their colours, as the Lock-in page's strip chart does), and one beside\n"
     "  Spectrum that hides the channel's spectrum, in the octave bands too (the cross-spectrum row keeps its own box,\n"
     "  Cross; the cursor's readout and the measurements keep every channel; kept in the browser; the spectrum names the\n"
     "  traces it draws, the cross-spectrum included, at its top left in their colours), the frequency axis of"),
])
edit("notes/framework/interfaces.md", [
    ("The main page's scope channel tickboxes beside Scope, made for the input's channels, are kept by the page itself under "
     "`scm-ui:/:plot-scope-hidden` (the channels unticked, from 0), as the plots' layout is.",
     "The main page's channel tickboxes beside Scope and beside Spectrum, made for the input's channels, are kept by the "
     "page itself under `scm-ui:/:plot-scope-hidden` and `scm-ui:/:plot-spec-hidden` (the channels unticked, from 0), as "
     "the plots' layout is; with one input channel there is no tickbox and the channel is shown."),
])
print("docs ok")
