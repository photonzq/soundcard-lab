"""fra.js: the impulse trace's columns joined. Where more than one sample falls in a pixel column the trace drew each
column as a stroke from its least to its greatest sample, not joined to the next, so with a few samples per column (as
a zoom gives) the steep stretches showed as dashes. Now each column's two extremes are drawn in the order they occur
and joined to the column before, so that a steep stretch draws as one line and a dense one as a filled band.
Usage: python edit_fra_impulse_columns.py <path to frontend/web/fra.js>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")
old = """    for (let frame = first; frame < last; frame += per) {
        const xpos = p.m.l + x(frame), stop = Math.min(frame + per, last);
        let a = impulseSamples[frame - min], b = a;
        for (let i = frame + 1; i < stop; ++i) {
            a = Math.min(a, impulseSamples[i - min]);
            b = Math.max(b, impulseSamples[i - min]);
        }
        if (frame === first || per > 1) c.moveTo(xpos, p.m.t + ys(a));
        else c.lineTo(xpos, p.m.t + ys(a));
        if (per > 1) c.lineTo(xpos, p.m.t + ys(b));
    }"""
new = """    // each column of `per` samples drawn from one extreme to the other in the order they come, joined to the column
    // before, so that a steep stretch with a few samples per column draws as a line and not as dashes
    for (let frame = first; frame < last; frame += per) {
        const xpos = p.m.l + x(frame), stop = Math.min(frame + per, last);
        let a = impulseSamples[frame - min], b = a, ia = frame, ib = frame;
        for (let i = frame + 1; i < stop; ++i) {
            const v = impulseSamples[i - min];
            if (v < a) { a = v; ia = i; }
            if (v > b) { b = v; ib = i; }
        }
        const [early, late] = ia <= ib ? [a, b] : [b, a];
        if (frame === first) c.moveTo(xpos, p.m.t + ys(early));
        else c.lineTo(xpos, p.m.t + ys(early));
        if (late !== early) c.lineTo(xpos, p.m.t + ys(late));
    }"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("fra.js edited;", "CRLF" if crlf else "LF")
