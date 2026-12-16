"""Every line the pages draw at a value (grid lines, zero lines, the trigger's time and level, the crosshair, markers,
the 3D waterfall's ticks) through lineAt, the centre of a crisp line one CSS pixel wide on the canvas's device pixels,
at most half a device pixel from its value, as the user asked after the lock-in X-Y plot's points showed above its
axis: the pages rounded to whole CSS pixels and added a half, which put a line up to a whole pixel below or right of
its value. lineAt goes into plot.js and, as the lock-in page does not load plot.js, into lockin.js. Each passage must
occur exactly once in its file, or nothing is written; line endings kept. Argument: the repository's root."""
import sys
from pathlib import Path

FONT_LINE = ("const FONT = '12px \"Cascadia Mono\", Consolas, monospace';  // values and plot text in a fixed-width "
             "font (style.css)\n")
HELPER = """
// The centre of a crisp line one CSS pixel wide at v (CSS pixels of a canvas drawn at dpr device pixels to one): a line
// an odd number of device pixels wide on a device pixel's centre, an even number on a pixel's edge, so at most half a
// device pixel from v and no further to one side than to the other (interfaces.md, Section 9.2). Rounding to whole CSS
// pixels and adding a half put a line up to a whole pixel below or right of its value, so that a trace at a grid
// line's value showed beside it.
function lineAt(v, dpr = 1) {
    const r = dpr > 0 ? dpr : 1, w = Math.max(1, Math.round(r)), d = v * r;
    return (w % 2 ? Math.floor(d) + 0.5 : Math.round(d)) / r;
}
"""

GRID = [("const c = this.ctx, X = Math.round(this.m.l + x) + 0.5;", "const c = this.ctx, X = lineAt(this.m.l + x, this.dpr);"),
        ("const c = this.ctx, Y = Math.round(this.m.t + y) + 0.5;", "const c = this.ctx, Y = lineAt(this.m.t + y, this.dpr);")]

EDITS = {
    "plot.js": [(FONT_LINE, FONT_LINE + HELPER)] + GRID,
    "lockin.js": [(FONT_LINE, FONT_LINE + HELPER)] + GRID,
    "app.js": [
        ("const zy = ymin < 0 && ymax > 0 ? Math.round(P.m.t + Y(0)) + 0.5 : null;",
         "const zy = ymin < 0 && ymax > 0 ? lineAt(P.m.t + Y(0), P.dpr) : null;"),
        ("const tx = Math.round(P.m.l + X(0)) + 0.5;", "const tx = lineAt(P.m.l + X(0), P.dpr);"),
        ("const id = mk.id, ty = Math.round(mk.y) + 0.5;", "const id = mk.id, ty = lineAt(mk.y, P.dpr);"),
        ("const y = Math.round(P.m.t + age * P.ph) + 0.5;", "const y = lineAt(P.m.t + age * P.ph, P.dpr);"),
        ("const x = Math.round(P.m.l + (1 - age) * P.pw) + 0.5;", "const x = lineAt(P.m.l + (1 - age) * P.pw, P.dpr);"),
        ("const x = Math.round(hover.x) + 0.5, y = Math.round(hover.y) + 0.5;",
         "const x = lineAt(hover.x, P.dpr), y = lineAt(hover.y, P.dpr);"),
        ("const x = Math.round(P.m.l + X(k.delay_s)) + 0.5;", "const x = lineAt(P.m.l + X(k.delay_s), P.dpr);"),
        ("const xr = Math.round(x) + 0.5;", "const xr = lineAt(x, P.dpr);"),
    ],
    "filters.js": [
        ("const x = Math.round(Pl.m.l + X(k.f)) + 0.5;", "const x = lineAt(Pl.m.l + X(k.f), Pl.dpr);"),
        ("const x = Math.round(Pl.m.l + X(hoverF)) + 0.5;", "const x = lineAt(Pl.m.l + X(hoverF), Pl.dpr);"),
        ("const x = Math.round(Pl.m.l + X(n / fs)) + 0.5;", "const x = lineAt(Pl.m.l + X(n / fs), Pl.dpr);"),
    ],
    "fra.js": [
        ("const cx = Math.round(p.m.l + xpos(b.crossing_ms)) + 0.5;", "const cx = lineAt(p.m.l + xpos(b.crossing_ms), p.dpr);"),
        ("const x = Math.round(p.m.l + xpos(t)) + 0.5;", "const x = lineAt(p.m.l + xpos(t), p.dpr);"),
        ("const gx = Math.round(p.m.l + x(ms / scale)) + 0.5;", "const gx = lineAt(p.m.l + x(ms / scale), p.dpr);"),
        ("const gx = Math.round(p.m.l + x(frame)) + 0.5;", "const gx = lineAt(p.m.l + x(frame), p.dpr);"),
        ("const y = Math.round(p.m.t + ypos(v)) + 0.5;", "const y = lineAt(p.m.t + ypos(v), p.dpr);"),
        ("const x = Math.round(p.m.l + xpos(f)) + 0.5;", "const x = lineAt(p.m.l + xpos(f), p.dpr);"),
    ],
    "generator.js": [
        ("const tx = Math.round(P.m.l + X(0)) + 0.5;", "const tx = lineAt(P.m.l + X(0), P.dpr);"),
        ("const ty = Math.round(P.m.t + Y(readField(\"pv-level\", 0) * pu.k(trigChannel()))) + 0.5;",
         "const ty = lineAt(P.m.t + Y(readField(\"pv-level\", 0) * pu.k(trigChannel())), P.dpr);"),
    ],
    "waterfall.js": [
        ("c.beginPath(); c.moveTo(P.m.l - 4, Math.round(y) + 0.5); c.lineTo(P.m.l, Math.round(y) + 0.5); c.stroke();",
         "const ly = lineAt(y, P.dpr);\n        c.beginPath(); c.moveTo(P.m.l - 4, ly); c.lineTo(P.m.l, ly); c.stroke();"),
        ("c.beginPath(); c.moveTo(x + 1, Math.round(y) + 0.5); c.lineTo(x + 5, Math.round(y) + 0.5); c.stroke();",
         "const ly = lineAt(y, P.dpr);\n            c.beginPath(); c.moveTo(x + 1, ly); c.lineTo(x + 5, ly); c.stroke();"),
    ],
    "xy.js": [
        ("const zx = Math.round(P.m.l + X(0)) + 0.5;", "const zx = lineAt(P.m.l + X(0), P.dpr);"),
        ("const zy = Math.round(P.m.t + Y(0)) + 0.5;", "const zy = lineAt(P.m.t + Y(0), P.dpr);"),
    ],
}


def main():
    web = Path(sys.argv[1]) / "frontend" / "web"
    out = {}
    for name, edits in EDITS.items():
        raw = (web / name).read_bytes().decode("utf-8")
        crlf = raw.count("\r\n")
        if crlf and raw.count("\n") != crlf:
            sys.exit(f"{name}: mixed line endings; nothing written")
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{name}: a passage found {n} times, expected 1: {old[:80]}; nothing written")
            text = text.replace(old, new)
        out[name] = (text, crlf)
    for name, (text, crlf) in out.items():
        (web / name).write_bytes(text.replace("\n", "\r\n" if crlf else "\n").encode("utf-8"))
    print(f"{sum(len(e) for e in EDITS.values())} passages in {len(out)} files")


if __name__ == "__main__":
    main()
