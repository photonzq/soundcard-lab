"""The Generator page loads the shared block list and the map before the editor, and the map's canvas is taller with
the blocks' roots listed under it (frontend/web/generator.html, style.css); then the map's rings are labelled along
45 degrees in the right half-plane, a decade's label left out near the edge's, and a frequency below 1 micro-hertz
reads 0 Hz (frontend/web/polezero.js). Made after the first screenshots, where the labels on the frequency axis lay
on the notch's and the low-pass's zeros.

    python polezero_markup.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, old, new):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    assert s.count(old) == 1, (rel, old[:50])
    s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("frontend/web/generator.html", '<script src="/static/genfilter.js"></script>\n',
     '<script src="/static/filterblocks.js"></script>\n<script src="/static/polezero.js"></script>\n'
     '<script src="/static/genfilter.js"></script>\n')
edit("frontend/web/style.css", """.gf-plot canvas {
    flex: none;
    height: 110px;
}
""", """.gf-plot canvas {
    flex: none;
    height: 110px;
}

/* The map of poles and zeros (polezero.js): a taller canvas, so that its disk is not small, and the blocks' roots
   listed under it. */
.gf-plot.gf-pz canvas {
    height: 240px;
}

.gf-plot.gf-pz .plot-head select {
    margin-left: auto;
}

.gf-pz-list {
    white-space: pre-line;
    margin: 2px 0 6px;
}
""")
edit("frontend/web/polezero.js",
     """    const hz = f => f >= 1000 ? `${+(f / 1000).toPrecision(3)} kHz` : `${+f.toPrecision(3)} Hz`;
""", """    const hz = f => f < 1e-6 ? "0 Hz" : f >= 1000 ? `${+(f / 1000).toPrecision(3)} kHz` : `${+f.toPrecision(3)} Hz`;
    const DIAG = Math.SQRT1_2;  // the rings are labelled along 45 degrees right of the frequency axis, where no root
    // of a stable section's poles, nor of the designs' zeros (inside or on the unit circle), falls
""")
edit("frontend/web/polezero.js", """                ring(rho, false);
                label(hz(f), cx + 3, Y(rho) - 1);
            }
            ring(1, true);
            label(`${hz(fs / 2)} (fs/2)`, cx + 3, Y(1) - 1);""", """                ring(rho, false);
                if ((1 - rho) * R >= 12) label(hz(f), X(rho * DIAG) + 2, Y(rho * DIAG) - 1);
            }
            ring(1, true);
            label(`${hz(fs / 2)} (fs/2)`, X(DIAG) + 2, Y(DIAG) - 1);""")
edit("frontend/web/polezero.js", """                label(hz(Rhz * k / 4), cx + 3, Y(k / 4) - 1);""",
     """                label(hz(Rhz * k / 4), X(k / 4 * DIAG) + 2, Y(k / 4 * DIAG) - 1);""")
print("ok")
