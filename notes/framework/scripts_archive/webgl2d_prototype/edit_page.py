"""The main page's spectrogram drawn by WebGL2 as a choice of the display settings (framework_plan.md, Section 156.9,
the user's choices): display.js keeps the choice (gl: "auto", "2d" or "webgl"), the Settings dialog offers it
(settings.js), the cursor's lines have their style (style.css), index.html loads sgramgl.js, and app.js draws the
spectrogram through sgramgl.js where the choice and the browser allow: the rows reduced as now and uploaded into the
texture, the picture recorded in place of the 2D copy, the cursor as two elements, and the frame drawn at the end.
Applied to the working files of the worktree (their line endings kept); each replacement must find its text once.

    python edit_page.py WORKTREE_ROOT
"""
import sys
from pathlib import Path

EDITS = {}


def edit(path, old, new):
    EDITS.setdefault(path, []).append((old, new))


W = "frontend/web/"

# ---- display.js: the choice, kept with the other display settings ----------------------------------------------------
edit(W + "display.js", r"""    const REDRAW_CHOICES = [0, 30, 20, 15, 10];""",
     r"""    const REDRAW_CHOICES = [0, 30, 20, 15, 10];
    // The spectrogram's drawing (framework_plan.md, Section 156.9): Automatic takes WebGL2 where the browser draws it
    // on a graphics processor, else the 2D canvas; WebGL wherever WebGL2 exists; 2D never WebGL.
    const GL_CHOICES = ["auto", "2d", "webgl"];""")
edit(W + "display.js", r"""        return {redraw: REDRAW_CHOICES.includes(s?.redraw) ? s.redraw : 0, lowPower: s?.lowPower === true};""",
     r"""        return {redraw: REDRAW_CHOICES.includes(s?.redraw) ? s.redraw : 0, lowPower: s?.lowPower === true,
                gl: GL_CHOICES.includes(s?.gl) ? s.gl : "auto"};""")
edit(W + "display.js", r"""        if (settings.redraw === next.redraw && settings.lowPower === next.lowPower) return;""",
     r"""        if (settings.redraw === next.redraw && settings.lowPower === next.lowPower && settings.gl === next.gl) return;""")
edit(W + "display.js", r"""        REDRAW_CHOICES,
        get settings() { return settings; },""",
     r"""        REDRAW_CHOICES, GL_CHOICES,
        get settings() { return settings; },""")

# ---- settings.js: the Settings dialog's Display section ---------------------------------------------------------------
edit(W + "settings.js", r"""                "screen this makes plot lines and text less sharp. Both settings hold for every page of this " +
                "gateway in this browser.") + '</h3>' +
                '<div class="form"><label for="hdr-redraw">Plot redraws</label><select id="hdr-redraw">' +
                D.REDRAW_CHOICES.map(redrawChoice).join("") + '</select>' +
                '<label for="hdr-lowpower">Low-power drawing</label><input type="checkbox" id="hdr-lowpower"></div>'""",
     r"""                "screen this makes plot lines and text less sharp. Spectrogram drawing sets how the main page " +
                "draws its spectrogram: WebGL draws it on the graphics processor, each pixel row showing the " +
                "largest level of the rows that fall into it; 2D canvas draws it as before, the nearest row for each " +
                "pixel row; Automatic takes WebGL where the browser draws WebGL on a graphics processor and the 2D " +
                "canvas elsewhere. The settings hold for every page of this gateway in this browser.") + '</h3>' +
                '<div class="form"><label for="hdr-redraw">Plot redraws</label><select id="hdr-redraw">' +
                D.REDRAW_CHOICES.map(redrawChoice).join("") + '</select>' +
                '<label for="hdr-lowpower">Low-power drawing</label><input type="checkbox" id="hdr-lowpower">' +
                '<label for="hdr-gl">Spectrogram drawing</label><select id="hdr-gl">' +
                '<option value="auto">Automatic</option><option value="2d">2D canvas</option>' +
                '<option value="webgl">WebGL</option></select></div>'""")
edit(W + "settings.js", r"""    const redraw = $("hdr-redraw"), low = $("hdr-lowpower");
    if (D && redraw && low) {
        const showDisplay = () => {
            if (redraw.value !== String(D.settings.redraw)) redraw.value = String(D.settings.redraw);
            if (low.checked !== D.settings.lowPower) low.checked = D.settings.lowPower;
        };
        showDisplay();
        D.onChange(showDisplay);
        redraw.addEventListener("change", () => D.set({redraw: parseInt(redraw.value, 10) || 0}));
        low.addEventListener("change", () => D.set({lowPower: low.checked}));
    }""",
     r"""    const redraw = $("hdr-redraw"), low = $("hdr-lowpower"), glSel = $("hdr-gl");
    if (D && redraw && low) {
        const showDisplay = () => {
            if (redraw.value !== String(D.settings.redraw)) redraw.value = String(D.settings.redraw);
            if (low.checked !== D.settings.lowPower) low.checked = D.settings.lowPower;
            if (glSel && glSel.value !== D.settings.gl) glSel.value = D.settings.gl;
        };
        showDisplay();
        D.onChange(showDisplay);
        redraw.addEventListener("change", () => D.set({redraw: parseInt(redraw.value, 10) || 0}));
        low.addEventListener("change", () => D.set({lowPower: low.checked}));
        if (glSel) glSel.addEventListener("change", () => D.set({gl: glSel.value}));
    }""")

# ---- style.css: the cursor's lines over a WebGL plot area ---------------------------------------------------------------
edit(W + "style.css", r"""canvas.plot-tile {
    position: absolute;
    flex: none;
    min-height: 0;
    pointer-events: none;
}""",
     r"""canvas.plot-tile {
    position: absolute;
    flex: none;
    min-height: 0;
    pointer-events: none;
}
/* The cursor's two dashed lines over a plot area that WebGL draws (sgramgl.js; framework_plan.md, Section 156.9), one CSS
   pixel wide, centred on the cursor as the 2D crosshair is. */
.sg-gl-cursor {
    position: absolute;
    pointer-events: none;
    border: 0 dashed var(--text2);
}
.sg-gl-cursor-v { width: 0; margin-left: -0.5px; border-left-width: 1px; }
.sg-gl-cursor-h { height: 0; margin-top: -0.5px; border-top-width: 1px; }""")

# ---- index.html: the renderer before app.js -----------------------------------------------------------------------------
edit(W + "index.html", r"""<script src="/static/knob.js"></script>
<script src="/static/app.js"></script>""",
     r"""<script src="/static/knob.js"></script>
<script src="/static/sgramgl.js"></script>
<script src="/static/app.js"></script>""")

# ---- app.js ---------------------------------------------------------------------------------------------------------------
A = W + "app.js"
edit(A, r"""    F: 0, key: "", lo: null, hi: null, w: null, lut: null, scale: null,
};
sg.ictx = sg.img.getContext("2d");""",
     r"""    F: 0, key: "", lo: null, hi: null, w: null, lut: null, scale: null,
    // with WebGL (sgramgl.js): a reduced row; the columns' key and the colour map in the texture; rows not yet uploaded
    glRow: null, glColKey: "", glLutKey: "", glStale: true,
};
sg.ictx = sg.img.getContext("2d");

// The spectrogram drawn by WebGL2 (sgramgl.js; framework_plan.md, Section 156.9), as the display settings choose
// (display.js, gl): Automatic where the browser draws WebGL on a graphics processor (failIfMajorPerformanceCaveat),
// WebGL wherever WebGL2 exists, 2D never. Whether WebGL2 can draw is asked once for each kind; a lost context goes
// back to the 2D drawing until the choice changes.
const sgGl = {mode: null, maxAuto: null, maxAny: null, failed: false};
function sgGlApply() {
    const choice = (typeof ScmDisplay !== "undefined" && ScmDisplay.settings.gl) || "auto";
    let mode = "2d";
    if (choice !== "2d" && typeof SgramGl !== "undefined" && !sgGl.failed) {
        const caveat = choice === "auto";
        const max = caveat ? (sgGl.maxAuto ??= SgramGl.available(true)) : (sgGl.maxAny ??= SgramGl.available(false));
        if (max > 0) mode = caveat ? "gl-gpu" : "gl-any";
    }
    if (mode === sgGl.mode) return;
    sgGl.mode = mode;
    const caveat = mode === "gl-gpu";
    sgramPlot.useGl(mode === "2d" ? null : cv => SgramGl.area(cv, {caveat, lost: sgGlLost}));
    sg.key = ""; sg.glColKey = ""; sg.glLutKey = ""; sg.glStale = true;
    requestDraw("spectrogram");
}
function sgGlLost() {
    sgGl.failed = true;
    sgGl.mode = null;
    setTimeout(sgGlApply, 0);  // not inside the context's own event
}
if (typeof ScmDisplay !== "undefined") ScmDisplay.onChange(() => { sgGl.failed = false; sgGlApply(); });""")
edit(A, r"""    binZoom.reset("x");  // the bin slice's absolute time starts again: its x view goes
    sg.key = "";  // repaint
}""",
     r"""    binZoom.reset("x");  // the bin slice's absolute time starts again: its x view goes
    sg.key = "";  // repaint
    sg.glStale = true;  // with WebGL, every row uploaded again
}""")
edit(A, r"""function sgPaintRow(slot) {
    const F = sg.F, d = sg.line.data, lut = sg.lut, b0 = slot * sg.bins, r = sg.rows;""",
     r"""// A kept row reduced to the F columns (sgColumns), into out: the same reduction as sgPaintRow's, for WebGL's texture.
function sgReduce(slot, out) {
    const F = sg.F, b0 = slot * sg.bins, r = sg.rows;
    for (let c = 0; c < F; c++) {
        let v;
        if (sg.hi[c] >= 0) {
            v = -Infinity;
            for (let i = sg.lo[c]; i <= sg.hi[c]; i++) if (r[b0 + i] > v) v = r[b0 + i];
        } else {
            const i = sg.lo[c], w = sg.w[c];
            v = (1 - w) * r[b0 + i] + w * r[b0 + i + 1];
        }
        out[c] = v;
    }
}

function sgPaintRow(slot) {
    const gl = sgramPlot.glArea;
    if (gl) {  // the reduced row into its slot of the texture; the colour is the shader's (sgramgl.js)
        sgReduce(slot, sg.glRow);
        gl.row(slot, sg.glRow);
        return;
    }
    const F = sg.F, d = sg.line.data, lut = sg.lut, b0 = slot * sg.bins, r = sg.rows;""")
edit(A, r"""    if (key === sg.key) return;
    sg.key = key;
    sg.scale = s;
    sg.F = F;
    sg.img.width = F;""",
     r"""    if (key === sg.key) return;
    const gl = P.glArea;
    if (gl && !gl.fits(F, sg.cap)) {  // larger than WebGL's textures here: the 2D drawing (Section 156.9)
        sgGl.failed = true;
        sgGl.mode = null;
        sgGlApply();
        return sgPrepare();
    }
    if (gl) {
        // the levels: reduced and uploaded again only when the columns or the rows changed; the colour scale and the
        // colour map are the shader's uniforms and its 256 colours
        sg.key = key;
        sg.scale = s;
        sg.F = F;
        const colKey = [F, sg.cap, sg.bins, sg.dx, $("xaxis").value, $("f-lo").value, $("f-hi").value,
                        inputRate()].join(",");
        if (colKey !== sg.glColKey || sg.glStale) {
            sgColumns(F);
            sg.glRow = new Float32Array(F);
            gl.alloc(F, sg.cap);
            const all = new Float32Array(F * sg.cap);
            for (let j = 0; j < sg.count; j++) {
                const slot = (sg.head - sg.count + j + sg.cap) % sg.cap;
                sgReduce(slot, all.subarray(slot * F, (slot + 1) * F));
            }
            gl.rows(all);
            sg.glColKey = colKey;
            sg.glStale = false;
        }
        if (sg.glLutKey !== $("sg-cmap").value) {
            gl.colourMap(sgLut());
            sg.glLutKey = $("sg-cmap").value;
        }
        return;
    }
    sg.key = key;
    sg.scale = s;
    sg.F = F;
    sg.img.width = F;""")
edit(A, r"""    if (!painted) sg.key = "";
    else if (sg.scale && sg.scale.lin && sg.scale.auto) {""",
     r"""    if (!painted) { sg.key = ""; sg.glStale = true; }
    else if (sg.scale && sg.scale.lin && sg.scale.auto) {""")
edit(A, r"""function drawSpectrogram() {
    const P = sgramPlot, c = P.ctx;
    if (!P.visible) return;
    P.begin();""",
     r"""function drawSpectrogram() {
    if (sgGl.mode === null) sgGlApply();  // the drawing the display settings choose (Section 156.9)
    const P = sgramPlot, c = P.ctx;
    if (!P.visible) return;
    P.begin();""")
edit(A, r"""    if (sg.count > 0) {
        sgPrepare();
        c.save();
        c.beginPath(); c.rect(P.m.l, P.m.t, P.pw, P.ph); c.clip();""",
     r"""    if (sg.count > 0) sgPrepare();
    if (sg.count > 0 && P.glArea) {  // the picture drawn by WebGL here, before the grid (sgramgl.js)
        const s = sg.scale, top = s.top - s.off, bottom = s.bottom - s.off;
        P.glArea.picture({area: [P.m.l, P.m.t, P.pw, P.ph], head: sg.head, count: sg.count, classic: !waterfall,
                          lin: !!s.lin, bottom, k: 255 / (top - bottom),
                          kl: s.lin ? 255 * s.ref * Math.pow(10, s.off / 20) / s.aTop : 0, plot: cssVar("--plot")});
    } else if (sg.count > 0) {
        c.save();
        c.beginPath(); c.rect(P.m.l, P.m.t, P.pw, P.ph); c.clip();""")
edit(A, r"""        $("sgram-info").title = sgN + " points, " + $("sgram-info").textContent;
    }
}""",
     r"""        $("sgram-info").title = sgN + " points, " + $("sgram-info").textContent;
    }
    if (P.glArea) P.glArea.flush([P.m.l, P.m.t, P.pw, P.ph]);  // the frame recorded since begin(), drawn by WebGL
}""")
edit(A, r"""function crosshair(P) {
    const c = P.ctx;""",
     r"""function crosshair(P) {
    if (P.glArea) {  // over a WebGL plot area: two thin elements (sgramgl.js)
        P.glArea.cursor(hover.x, hover.y);
        return;
    }
    const c = P.ctx;""")
edit(A, r"""    if (!hover || hover.plot !== "spectrogram" || !sgMap) { clearReadout(sgramPlot, out, "spectrogram"); return; }""",
     r"""    if (!hover || hover.plot !== "spectrogram" || !sgMap) {
        if (sgramPlot.glArea) sgramPlot.glArea.cursor(null);
        clearReadout(sgramPlot, out, "spectrogram");
        return;
    }""")


def main():
    root = Path(sys.argv[1])
    out = {}
    for rel, pairs in EDITS.items():
        raw = (root / rel).read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in pairs:
            if text.count(old) != 1:
                sys.exit(f"{rel}: found {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        out[rel] = text.replace("\n", "\r\n") if crlf else text
    for rel, text in out.items():
        (root / rel).write_bytes(text.encode("utf-8"))
        print("written", rel)


if __name__ == "__main__":
    main()
