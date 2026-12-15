"""frontend/checks/page_logic_check.js: checks of the main page's side of the X–Y window (framework_plan.md, Section 76):
the sandbox gains window.open (a stand-in window that records what it is sent), window.addEventListener, a clock for
performance.now() and location.origin; a block of checks follows the scope's first traces. Each anchor must occur
exactly once.

    python edit_page_logic_check_xy.py <path to frontend/checks>"""
import sys
from pathlib import Path

checks = Path(sys.argv[1])
p = checks / "page_logic_check.js"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def rep(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:80]!r}")
    s = s.replace(old, new)


rep("""const sandbox = {
    console, Math, JSON, Object, Array, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array, Uint32Array,
    DataView, ArrayBuffer, Infinity, parseFloat, parseInt, String, Number, Proxy,
    window: {devicePixelRatio: 1},
    location: {host: "127.0.0.1:8765", pathname: "/"},""",
    """// The X–Y window's stand-ins (framework_plan.md, Section 76): window.open gives a window that records what the page
// posts to it, the page's message listeners are kept to be called by the checks, and performance.now() reads a clock
// the checks move.
const xyPosted = [], xyOpened = [], winListeners = {}, clock = {t: 10000};
const xyWindow = {closed: false, focus() {}, postMessage: (m, origin) => xyPosted.push({m, origin})};
const sandbox = {
    console, Math, JSON, Object, Array, Float32Array, Float64Array, Uint8Array, Uint8ClampedArray, Int32Array, Uint32Array,
    DataView, ArrayBuffer, Infinity, parseFloat, parseInt, String, Number, Proxy,
    window: {devicePixelRatio: 1,
             open: (url, name, features) => { xyOpened.push({url, name, features}); return xyWindow; },
             addEventListener: (type, fn) => { (winListeners[type] = winListeners[type] || []).push(fn); }},
    performance: {now: () => clock.t},
    location: {host: "127.0.0.1:8765", pathname: "/", origin: "http://127.0.0.1:8765"},""")

BLOCK = r"""
// ---- the X–Y window (framework_plan.md, Section 76; interfaces.md, Section 33) ---------------------------------------
console.log("the X–Y window");
{
    sandbox.performance = {now: () => clock.t};  // an earlier block deletes its own clock
    const lastPixels = () => sent.filter(m => m.type === "scope").at(-1).pixels;
    const xyMessage = (data, origin = "http://127.0.0.1:8765", source = xyWindow) =>
        (winListeners.message || []).forEach(fn => fn({origin, data, source}));
    const before = lastPixels();
    elements["span"].value = "0.01";
    fire("scope-xy");
    check("X–Y: the button opens /static/xy.html in the window named scm-xy (1 = yes)",
          xyOpened.length === 1 && xyOpened[0].url === "/static/xy.html" && xyOpened[0].name === "scm-xy" ? 1 : 0, 1, 0);
    check("X–Y: opened, the scope asks for every frame of a 10 ms span at 48 kHz, 480 frames: 241 points (pixels)",
          lastPixels(), Math.max(before, 241), 0);
    const vals = new Float32Array(2 * 480).map((_, i) => i < 480 ? Math.sin(i / 10) : Math.cos(i / 10));
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));
    const m = xyPosted.at(-1);
    check("X–Y: a scope trace is posted to the window (1 = yes)", m && m.m.type === "scm-xy-trace" ? 1 : 0, 1, 0);
    check("X–Y: to this page's origin only (1 = yes)", m && m.origin === "http://127.0.0.1:8765" ? 1 : 0, 1, 0);
    check("X–Y: with every value of both channels (values that differ)",
          m.m.data.length === 960 ? m.m.data.reduce((k, v, i) => k + (v !== vals[i] ? 1 : 0), 0) : -1, 0, 0);
    check("X–Y: channels, points and the min-max mark (1 = 2, 480, false)",
          m.m.channels === 2 && m.m.points === 480 && m.m.minmax === false ? 1 : 0, 1, 0);
    check("X–Y: each channel's factor and unit as the page shows them (1 = [1, 1], [FS, FS])",
          JSON.stringify(m.m.factors) === "[1,1]" && JSON.stringify(m.m.units) === '["FS","FS"]' ? 1 : 0, 1, 0);
    deliver(frame(1, 2, 480, 1, -0.001, 2 / 48000, vals));
    check("X–Y: a trace of minima and maxima is posted marked as such (1 = yes)", xyPosted.at(-1).m.minmax ? 1 : 0, 1, 0);
    elements["span"].value = "1";
    run("sendScope()");
    check("X–Y: a 1 s span asks for 48 000 frames: 24 001 points (pixels)", lastPixels(), 24001, 0);
    elements["span"].value = "10";
    run("sendScope()");
    check("X–Y: a 10 s span is held at the gateway's 65 536 points (pixels)", lastPixels(), 65536, 0);
    elements["span"].value = "0.01";
    run("sendScope()");
    clock.t += 4000;  // no hello for 4 s: the window counts as gone
    run("xyCheck()");
    check("X–Y: no hello for 3 s, the points fall back to the plot's own (pixels)", lastPixels(), before, 0);
    const n = xyPosted.length;
    deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, vals));
    check("X–Y: and no trace is posted (traces posted)", xyPosted.length - n, 0, 0);
    xyMessage({type: "scm-xy-hello"});
    check("X–Y: a hello makes it open again and posts the newest trace at once (traces posted)", xyPosted.length - n, 1, 0);
    check("X–Y: with the points it needs (pixels)", lastPixels(), Math.max(before, 241), 0);
    xyMessage({type: "scm-xy-hello"}, "http://elsewhere.example");
    xyMessage({type: "scm-xy-bye"}, "http://elsewhere.example");
    check("X–Y: hellos and byes from another origin change nothing (pixels)", lastPixels(), Math.max(before, 241), 0);
    xyMessage({type: "scm-xy-bye"});
    check("X–Y: a bye from the window: the points fall back (pixels)", lastPixels(), before, 0);
    xyMessage({type: "scm-xy-hello"});
    xyWindow.closed = true;
    run("xyCheck()");
    check("X–Y: a closed window: the points fall back (pixels)", lastPixels(), before, 0);
    xyWindow.closed = false;
    xyMessage({type: "scm-xy-bye"});
    run("xyWin = null");  // the later blocks run without the window, and without the clock, as before this block
    delete sandbox.performance;
}
"""
rep("\n(async () => {\n", "\n" + BLOCK + "\n(async () => {\n")
out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print(f"{p}: {len(raw)} -> {len(out)} characters")
