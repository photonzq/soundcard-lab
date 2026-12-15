"""The main page's side of the X–Y window (framework_plan.md, Section 76; interfaces.md, Section 33): an X–Y button in
the scope's heading (index.html), and in app.js the frames' min-max flag named, the points asked for raised to every
frame of the trace while the window is open, the window opened, its hellos heard, and every scope trace forwarded to
it. Each anchor must occur exactly once.

    python edit_main_page_xy.py <path to frontend/web>"""
import sys
from pathlib import Path

web = Path(sys.argv[1])


def patch(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    out = s.replace("\n", "\r\n") if crlf else s
    path.write_bytes(out.encode("utf-8"))
    print(f"{path}: {len(raw)} -> {len(out)} characters")


SAVE_LINK = ('<a class="small" href="/api/trace/scope.csv" download title="The input\'s samples of the trace shown, with the '
             'settings">Save CSV</a>')
patch(web / "index.html", [
    (SAVE_LINK, SAVE_LINK + '<button type="button" id="scope-xy" class="small" title="Opens the X–Y display in a window '
     'of its own: one input against another, sample by sample, from these traces">X–Y</button>'),
])

XY_BLOCK = """
// ---- the X–Y window (framework_plan.md, Section 76; interfaces.md, Section 33) ------------------------------------------
//
// The X–Y display runs in a window of its own (xy.html), opened from the scope's heading. This page hands it every
// scope trace with postMessage, with each channel's factor and unit as this page shows them (linFactor, linUnit), and
// while it is open asks the engine for every frame of a trace (scopePixels): a trace of minima and maxima cannot be
// drawn one input against another. The window says hello once a second; it counts as open while it is not closed and
// its last hello is less than 3 s old, so that a window left open across a reload of this page is found again.
const XY_MAX_PIXELS = 65536;  // the most points a page may ask for (gateway/src/main_page.cpp: kScopePoints / 2)
let xyWin = null, xyHelloAt = -Infinity, xyWasOpen = false;
const xyOpen = () => !!(xyWin && !xyWin.closed && performance.now() - xyHelloAt < 3000);
// The points the X–Y window needs: every frame of the span, two per pixel asked for, at most XY_MAX_PIXELS.
const xyPixels = () => Math.min(XY_MAX_PIXELS, Math.ceil(parseFloat($("span").value) * inputRate() / 2) + 1);
function xyCheck() {  // the window opened or went: the points asked for change with it
    const open = xyOpen();
    if (open === xyWasOpen) return;
    xyWasOpen = open;
    if (synced) sendScope();
}
function forwardXY(f) {
    if (!xyOpen() || !f) return;
    const n = f.channels;
    try {
        xyWin.postMessage({type: "scm-xy-trace", channels: n, points: f.points, minmax: (f.flags & FLAG_MINMAX) !== 0,
                           x0: f.x0, dx: f.dx, rate: inputRate(), data: f.data.slice(),
                           factors: Array.from({length: n}, (_, c) => linFactor(c)),
                           units: Array.from({length: n}, (_, c) => linUnit(c)),
                           stopped: !!(state && state.scope && state.scope.run_state === "stopped"),
                           held: !!(state && state.running === false)}, location.origin);
    } catch (_) {
        xyHelloAt = -Infinity;  // the window is gone
    }
}
if (typeof window.addEventListener === "function") {
    window.addEventListener("message", ev => {
        if (ev.origin !== location.origin || !ev.data || typeof ev.data !== "object") return;
        if (ev.data.type === "scm-xy-hello") {
            const first = !xyOpen();
            xyWin = ev.source;
            xyHelloAt = performance.now();
            xyCheck();
            if (first) forwardXY(scopeFrame);  // the newest trace at once, not only with the next one
        } else if (ev.data.type === "scm-xy-bye" && ev.source === xyWin) {
            xyHelloAt = -Infinity;
            xyCheck();
        }
    });
}
setInterval(xyCheck, 1000);
$("scope-xy").addEventListener("click", () => {
    const w = typeof window.open === "function" ? window.open("/static/xy.html", "scm-xy", "popup,width=760,height=640") : null;
    if (w) {
        xyWin = w;
        xyHelloAt = performance.now();  // its first hello comes once it has loaded
        xyCheck();
        if (w.focus) w.focus();
    }
});
"""

patch(web / "app.js", [
    ("const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;\n",
     "const KIND_SCOPE = 1, KIND_SPECTRUM = 2, KIND_SPECTROGRAM = 3, KIND_PERSIST = 7, FLAG_CROSS = 2;\n"
     "const FLAG_MINMAX = 1;  // a scope frame of (minimum, maximum) pairs (gateway/src/main_page.cpp)\n"),
    ("""// pair) per pixel (interfaces.md, Section 9.8; the user's choice).
const scopePixels = () => {
    const base = Math.max(100, Math.round(scopePlot.pw * (window.devicePixelRatio || 1))), x = scopeZoom.group.x;
    if (!x) return base;
    const span = parseFloat($("span").value), samples = Math.ceil(span * inputRate());
    return Math.max(base, Math.min(32768, samples, Math.round(base * span / (x[1] - x[0]))));
};""",
     """// pair) per pixel (interfaces.md, Section 9.8; the user's choice). While the X–Y window is open, at least every frame
// of the trace (xyPixels), which it needs.
const scopePixels = () => {
    const base = Math.max(100, Math.round(scopePlot.pw * (window.devicePixelRatio || 1))), x = scopeZoom.group.x;
    const xy = xyOpen() ? xyPixels() : 0;
    if (!x) return Math.max(base, xy);
    const span = parseFloat($("span").value), samples = Math.ceil(span * inputRate());
    return Math.max(base, xy, Math.min(32768, samples, Math.round(base * span / (x[1] - x[0]))));
};"""),
    ("""    if (synced && px !== sentScopePixels) sendScope();
}
""", """    if (synced && px !== sentScopePixels) sendScope();
}
""" + XY_BLOCK),
    ("""            if (f.kind === KIND_SCOPE) { scopeFrame = f; if (!persistShown()) requestDraw("scope"); }""",
     """            if (f.kind === KIND_SCOPE) { scopeFrame = f; forwardXY(f); if (!persistShown()) requestDraw("scope"); }"""),
])
