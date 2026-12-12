"""frontend/checks/page_logic_check.js: a check that the scope's time axis stands at the trigger position set, so that
a trace whose crossing fell at a fraction of a frame moves by that fraction while the t = 0 line stays (the fix of the
trigger marker that wandered by up to one frame). Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend" / "checks" / "page_logic_check.js"
b = p.read_bytes()
crlf = b"\r\n" in b
s = b.decode("utf-8").replace("\r\n", "\n")
anchor = """const scopeVals = new Float32Array(2 * 480).map((_, i) => Math.sin(i / 10));
deliver(frame(1, 2, 480, 0, -0.001, 1 / 48000, scopeVals));
"""
block = """// The scope's time axis stands at the trigger position set (tpos x span), not at the trace's first frame: two traces
// whose crossings fell 0.4 frame apart keep the axis, so the t = 0 line, where it is, and each trace is drawn at its own
// x0, so it moves by the 0.4 frame and its crossing stays on t = 0 (trigger.h).
{
    const ctx = elements.scope.getContext("2d"), P = run("scopePlot");
    const drawAt = x0 => {
        const starts = [];
        ctx.moveTo = (x, y) => starts.push(x);
        deliver(frame(1, 2, 480, 0, x0, 1 / 48000, scopeVals));
        delete ctx.moveTo;
        return {starts, sm: Object.assign({}, run("scopeMap"))};
    };
    const fr = 0.4 / 48000, a = drawAt(-0.001), b = drawAt(-0.001 + fr);
    const axis = -parseFloat(elements.tpos.value) * parseFloat(elements.span.value);
    check("scope: the axis starts at the trigger position set (s)", a.sm.x0, axis, 1e-12);
    check("scope: a trace 0.4 frame later leaves the axis where it was (s)", b.sm.x0 - a.sm.x0, 0, 1e-15);
    const at = (x0, sm) => P.m.l + (x0 - sm.x0) / sm.span * P.pw;
    const hit = (r, x) => r.starts.some(v => Math.abs(v - x) < 1e-6) ? 1 : 0;
    check("scope: the first trace starts at its own x0 on that axis (1 = yes)", hit(a, at(-0.001, a.sm)), 1, 0);
    check("scope: the second starts 0.4 frame later on it (1 = yes)", hit(b, at(-0.001 + fr, b.sm)), 1, 0);
    check("scope: the trace's shift in pixels is 0.4 frame on the axis (px)",
          at(-0.001 + fr, b.sm) - at(-0.001, a.sm), fr / a.sm.span * P.pw, 1e-9);
}
"""
if s.count(anchor) != 1:
    sys.exit("anchor not found once")
s = s.replace(anchor, anchor + block)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("page_logic_check.js: scope axis check added")
