"""Redraw only the plots whose data or view changed (app.js and lockin.js)."""
import sys

root = sys.argv[1]


def patch(name, reps):
    path = f"{root}/{name}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{name}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", path)


patch("app.js", [
    ('''function requestDraw() {
    if (drawPending) return;
    drawPending = true;
    requestAnimationFrame(() => { drawPending = false; drawScope(); drawSpectrum(); drawSpectrogram(); });
}''',
     '''// The plots to draw in the next animation frame. A new trace, spectrum or spectrogram row marks only its own plot, a
// pointer move only the plot under it (and the one it left); settings, state and resizing mark all three. A call
// without a plot name, or with something else such as an event, marks all.
const ALL_PLOTS = ["scope", "spectrum", "spectrogram"];
const dirtyPlots = new Set();

function requestDraw(which) {
    for (const p of typeof which === "string" ? [which] : Array.isArray(which) ? which : ALL_PLOTS) dirtyPlots.add(p);
    if (drawPending) return;
    drawPending = true;
    requestAnimationFrame(() => {
        drawPending = false;
        const d = new Set(dirtyPlots);
        dirtyPlots.clear();
        if (d.has("scope")) drawScope();
        if (d.has("spectrum")) drawSpectrum();
        if (d.has("spectrogram")) drawSpectrogram();
    });
}'''),
    ('''            if (f.kind === KIND_SCOPE) scopeFrame = f;
            else if (f.kind === KIND_SPECTRUM) specFrame = f;
            else if (f.kind === KIND_SPECTROGRAM) sgAddRows(ev.data);
            requestDraw();''',
     '''            if (f.kind === KIND_SCOPE) { scopeFrame = f; requestDraw("scope"); }
            else if (f.kind === KIND_SPECTRUM) { specFrame = f; requestDraw("spectrum"); }
            else if (f.kind === KIND_SPECTROGRAM) { sgAddRows(ev.data); requestDraw("spectrogram"); }
            else requestDraw();'''),
    ('''        hover = inPlot ? {plot: name, x, y} : (hover && hover.plot === name ? null : hover);
        requestDraw();
    });
    P.canvas.addEventListener("pointerleave", () => {
        if (hover && hover.plot === name) { hover = null; requestDraw(); }
    });''',
     '''        const left = hover ? hover.plot : null;
        hover = inPlot ? {plot: name, x, y} : (hover && hover.plot === name ? null : hover);
        requestDraw(left && left !== name ? [name, left] : name);  // the crosshair is drawn with its plot
    });
    P.canvas.addEventListener("pointerleave", () => {
        if (hover && hover.plot === name) { hover = null; requestDraw(name); }
    });'''),
])

patch("lockin.js", [
    ('''function requestDraw() {
    if (drawPending) return;
    drawPending = true;
    requestAnimationFrame(() => { drawPending = false; drawStrip(); drawPolar(); drawPhasor(); });
}''',
     '''// The plots to draw in the next animation frame: new lock-in frames mark the strip chart and the X-Y plot, a snapshot
// the phasor diagram (and all three when the set of demodulators that are on changed); settings and resizing mark
// all. A call without a plot name, or with something else such as an event, marks all.
const ALL_PLOTS = ["strip", "polar", "phasor"];
const dirtyPlots = new Set();

function requestDraw(which) {
    for (const p of typeof which === "string" ? [which] : Array.isArray(which) ? which : ALL_PLOTS) dirtyPlots.add(p);
    if (drawPending) return;
    drawPending = true;
    requestAnimationFrame(() => {
        drawPending = false;
        const d = new Set(dirtyPlots);
        dirtyPlots.clear();
        if (d.has("strip")) drawStrip();
        if (d.has("polar")) drawPolar();
        if (d.has("phasor")) drawPhasor();
    });
}'''),
    ('''    const on = m.demods.find(d => d.enabled);
    $("li-info").textContent = on ? `output rate ${g(on.rate, 6)} Sa/s` : "";
    requestDraw();
}''',
     '''    const on = m.demods.find(d => d.enabled);
    $("li-info").textContent = on ? `output rate ${g(on.rate, 6)} Sa/s` : "";
    const onKey = enabled().join(",");  // the strip chart and the X-Y plot show only the demodulators that are on
    requestDraw(onKey === lastOnKey ? "phasor" : undefined);
    lastOnKey = onKey;
}
let lastOnKey = "";'''),
])
