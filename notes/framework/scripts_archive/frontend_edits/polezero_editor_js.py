"""genfilter.js: the block list from filterblocks.js, and the map of poles and zeros (polezero.js) in the editor
(framework_plan.md, Section 32.6).

    python polezero_editor_js.py <path of frontend/web/genfilter.js>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def cut(start, end):
    """Remove from the line that starts with `start` up to (not including) the line that starts with `end`."""
    global s
    i = s.index(start)
    j = s.index(end, i)
    s = s[:i] + s[j:]


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep("""// message (view), and opens the editor for a slot (open). The editor holds the slot's blocks being edited: a block of any kind is added, its fields set, bypassed,
// moved up or down and removed. Every change asks the gateway for a preview, at most ten times a second, and the
// response it answers, the magnitude, phase and group delay of the blocks being edited, is drawn with plot.js. Apply""",
    """// message (view), and opens the editor for a slot (open). The editor holds the slot's blocks being edited, in the
// block list of filterblocks.js: a block of any kind is added, its fields set, bypassed, moved up or down and removed.
// Every change asks the gateway for a preview, at most ten times a second, and the response it answers, the
// magnitude, phase and group delay of the blocks being edited, is drawn with plot.js, and its poles and zeros with
// polezero.js (framework_plan.md, Section 32.6). The page loads filterblocks.js and polezero.js before this script. Apply""")

# the constants now in filterblocks.js
cut("    const KINDS = [", "    const RUNNING = [")
rep("""    const RUNNING = [""", """    const {KINDS, KIND_NAMES, DEFAULTS} = FilterBlocks;
    const RUNNING = [""")
rep("""    const PHASE_ABOUT = "The FIR's constant delay, (L − 1)/(2 fs), is taken out of the phase, which would otherwise " +
        "turn by 360° every 1/delay hertz; the group delay includes it.";
""", """    const PHASE_ABOUT = "The FIR's constant delay, (L − 1)/(2 fs), is taken out of the phase, which would otherwise " +
        "turn by 360° every 1/delay hertz; the group delay includes it.";
    const PZ_ABOUT = "The poles (crosses) and zeros (circles) of the blocks being edited, exact from their sections. " +
        "In the s-plane each root z of the digital filter is shown at s = fs ln z divided by 2π, in hertz: across, " +
        "the rate at which its mode decays, up, the frequency at which it rings, so that a 20 Hz high-pass's poles " +
        "lie on a circle of 20 Hz. The log radius runs from 0.1 Hz at the centre to half the sample rate at the edge, " +
        "keeping each root's angle, which sets its Q; the other radii are linear. The z-plane shows the roots as the " +
        "digital filter has them, with the unit circle; there the roots of the audio band crowd at z = 1. Below the " +
        "map, each block's roots as a natural frequency and a Q (a pole pair rings at that frequency and decays in " +
        "about Q/(π f) seconds per factor e). A FIR's zeros are left out, and the step-invariant Bessel's zeros are " +
        "not computed.";
""")
rep("""    let previews = 0, uid = 0;
    const edits = {}, base = {};""", """    let previews = 0, pzMode = "log", pzDrawn = null;
    const edits = {}, base = {};""")
rep("""    for (const [key, label, about] of [["mag", "Magnitude", ""], ["phase", "Phase", PHASE_ABOUT],
                                       ["gd", "Group delay", ""]]) {
        const box = node("div", {className: "gf-plot"}, plotsEl);
        const ph = node("div", {className: "plot-head"}, box);
        node("span", {className: "small", textContent: label}, ph);
        if (about) infoIcon(`gf-${key}-about`, about, ph);
        canvases[key] = node("canvas", {id: `gf-${key}`}, box);
    }
""", """    for (const [key, label, about] of [["mag", "Magnitude", ""], ["phase", "Phase", PHASE_ABOUT],
                                       ["gd", "Group delay", ""], ["pz", "Poles and zeros", PZ_ABOUT]]) {
        const box = node("div", {className: "gf-plot" + (key === "pz" ? " gf-pz" : "")}, plotsEl);
        const ph = node("div", {className: "plot-head"}, box);
        node("span", {className: "small", textContent: label}, ph);
        if (about) infoIcon(`gf-${key}-about`, about, ph);
        if (key === "pz") {
            const sel = node("select", {id: "gf-pz-mode"}, ph);
            sel.setAttribute("aria-label", "Plane of the map");
            for (const [v, t] of PoleZero.MODES) sel.add(new Option(t, v));
            sel.value = pzMode;
            sel.addEventListener("change", () => { pzMode = sel.value; draw(); });
        }
        canvases[key] = node("canvas", {id: `gf-${key}`}, box);
    }
    const pzList = node("p", {id: "gf-pz-list", className: "small value gf-pz-list"}, plotsEl);
""")

# the box texts from filterblocks.js
cut("    // The active blocks in a few words each, for a row's filter box", "    // A row's filter box: two lines")
rep("""        return {lines: [{text: short(a.blocks), cls: ""}, {text: second, cls}], title: a.summary};""",
    """        return {lines: [{text: FilterBlocks.short(a.blocks), cls: ""}, {text: second, cls}], title: a.summary};""")

# the block list itself
cut("    // ---- the block list ---", "    // ---- previews and the slot's state ---")
rep("""    // ---- previews and the slot's state ---""", """    // ---- the block list (filterblocks.js) -------------------------------------------------------------------------------
    const list = FilterBlocks.make(blocksEl, {blocks, changed, rendered: keepInside, prefix: "gf-f"});
    const render = () => list.render();

    // ---- previews and the slot's state ---""")

rep("""    function ensurePlots() {
        if (!plots) plots = {mag: new Plot(canvases.mag, 12, draw), phase: new Plot(canvases.phase, 12, draw),
                             gd: new Plot(canvases.gd, 12, draw)};
    }""", """    function ensurePlots() {
        if (!plots) plots = {mag: new Plot(canvases.mag, 12, draw), phase: new Plot(canvases.phase, 12, draw),
                             gd: new Plot(canvases.gd, 12, draw), pz: new Plot(canvases.pz, 12, draw)};
    }""")
rep("""        drawPlot(plots.gd, "gd_ms", "ms");
    }""", """        drawPlot(plots.gd, "gd_ms", "ms");
        const v = view_ && view_.ok ? view_ : null;
        pzDrawn = PoleZero.draw(plots.pz, v, pzMode);
        setText(pzList, PoleZero.list(v).join("\\n"));
    }""")
rep("""        blocks().push(Object.assign({kind: kindSel.value, bypass: false}, copy(DEFAULTS[kindSel.value])));""",
    """        blocks().push(FilterBlocks.create(kindSel.value));""")
rep("""        update, view, open, close, summary, box, short,""", """        update, view, open, close, summary, box, short: FilterBlocks.short,""")
rep("""        debug: () => ({slot, blocks: blocks(), previews, view: view_}),""",
    """        debug: () => ({slot, blocks: blocks(), previews, view: view_, pzMode, pzDrawn}),""")
assert "DEFAULTS" not in s.replace("const {KINDS, KIND_NAMES, DEFAULTS} = FilterBlocks;", ""), "DEFAULTS still used"
s = s.replace("const {KINDS, KIND_NAMES, DEFAULTS} = FilterBlocks;", "const {KINDS, KIND_NAMES} = FilterBlocks;")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
