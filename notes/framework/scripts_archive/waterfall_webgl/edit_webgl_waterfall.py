"""The 3D waterfall window drawn by WebGL2 (framework_plan.md, Sections 156.11 to 156.13): every edit of the pages for
it, in order, each an anchor that must occur exactly once and its replacement; an edit whose replacement is there
already is left (the first ones were applied by hand while the build went on, with these same texts). frontend/web/
wf3dgl.js, the renderer, is a new file written whole and is not made here.

- display.js: the setting wf (3D waterfall drawing), Automatic, 2D canvas or WebGL, beside the spectrogram's gl;
- settings.js: its list in the Settings dialog's Display section, and its sentence in the section's information;
- sgramgl.js: area() asks for a depth buffer and multisampling where told, gives its context and MAX_TEXTURE_SIZE,
  and runs a renderer's custom operation at its place among the recorded ones;
- wf3d.js: Wf3d.levels, a slice's column levels before the scale;
- waterfall.js: the drawing chosen (glApply), the ring of levels (glFill, glAdd), the WebGL frame (drawGl), the labels
  as page text (labelContext, perspectiveLabels), the perspective view's camera, gimbal button, dragging, wheel and
  double click, and the message line's note where Perspective cannot be drawn;
- waterfall.html: the gimbal button in the plot's heading, View and Reset view in the Look panel, the scripts, the
  labels' style and the information texts.

    python edit_webgl_waterfall.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "frontend" / "web"

EDITS = [
    # ---- display.js -------------------------------------------------------------------------------------------------
    ("display.js",
     """    // The spectrogram's drawing (framework_plan.md, Section 156.9): Automatic takes WebGL2 where the browser draws it
    // on a graphics processor, else the 2D canvas; WebGL wherever WebGL2 exists; 2D never WebGL.
    const GL_CHOICES = ["auto", "2d", "webgl"];""",
     """    // The spectrogram's drawing (framework_plan.md, Section 156.9), gl, and the 3D waterfall window's (Sections 156.11
    // and 156.12), wf: Automatic takes WebGL2 where the browser draws it on a graphics processor, else the 2D canvas;
    // WebGL wherever WebGL2 exists; 2D never WebGL.
    const GL_CHOICES = ["auto", "2d", "webgl"];"""),
    ("display.js",
     """                gl: GL_CHOICES.includes(s?.gl) ? s.gl : "auto"};""",
     """                gl: GL_CHOICES.includes(s?.gl) ? s.gl : "auto", wf: GL_CHOICES.includes(s?.wf) ? s.wf : "auto"};"""),
    ("display.js",
     """        if (settings.redraw === next.redraw && settings.lowPower === next.lowPower && settings.gl === next.gl) return;""",
     """        if (settings.redraw === next.redraw && settings.lowPower === next.lowPower && settings.gl === next.gl &&
            settings.wf === next.wf) return;"""),
    # ---- settings.js ------------------------------------------------------------------------------------------------
    ("settings.js",
     """                "pixel row; Automatic takes WebGL where the browser draws WebGL on a graphics processor and the 2D " +
                "canvas elsewhere. The settings hold for every page of this gateway in this browser.") + '</h3>' +""",
     """                "pixel row; Automatic takes WebGL where the browser draws WebGL on a graphics processor and the 2D " +
                "canvas elsewhere. 3D waterfall drawing sets the same for the 3D waterfall window's slices: " +
                "WebGL also draws its perspective view, which the 2D canvas cannot. The settings hold for every page " +
                "of this gateway in this browser.") + '</h3>' +"""),
    ("settings.js",
     """                '<option value="webgl">WebGL</option></select></div>'""",
     """                '<option value="webgl">WebGL</option></select>' +
                '<label for="hdr-wfgl">3D waterfall drawing</label><select id="hdr-wfgl">' +
                '<option value="auto">Automatic</option><option value="2d">2D canvas</option>' +
                '<option value="webgl">WebGL</option></select></div>'"""),
    ("settings.js",
     """    const redraw = $("hdr-redraw"), low = $("hdr-lowpower"), glSel = $("hdr-gl");""",
     """    const redraw = $("hdr-redraw"), low = $("hdr-lowpower"), glSel = $("hdr-gl"), wfSel = $("hdr-wfgl");"""),
    ("settings.js",
     """            if (glSel && glSel.value !== D.settings.gl) glSel.value = D.settings.gl;
        };""",
     """            if (glSel && glSel.value !== D.settings.gl) glSel.value = D.settings.gl;
            if (wfSel && wfSel.value !== D.settings.wf) wfSel.value = D.settings.wf;
        };"""),
    ("settings.js",
     """        if (glSel) glSel.addEventListener("change", () => D.set({gl: glSel.value}));""",
     """        if (glSel) glSel.addEventListener("change", () => D.set({gl: glSel.value}));
        if (wfSel) wfSel.addEventListener("change", () => D.set({wf: wfSel.value}));"""),
    # ---- sgramgl.js -------------------------------------------------------------------------------------------------
    ("sgramgl.js",
     """// colours, a 256 by 1 texture. A change of the colour scale or the colour map therefore uploads nothing but uniforms
// and that small texture.
"use strict";""",
     """// colours, a 256 by 1 texture. A change of the colour scale or the colour map therefore uploads nothing but uniforms
// and that small texture.
//
// The 3D waterfall window draws its slices in the same kind of plot area (wf3dgl.js; Sections 156.11 and 156.12): it
// asks area() for a depth buffer and multisampling, and records its drawing as a custom operation, which runs with the
// WebGL context at its place among the recorded ones.
"use strict";"""),
    ("sgramgl.js",
     """    // area(canvas, opts) makes the WebGL2 context of the plot area's tile and the recorder that stands for its 2D
    // context; null where WebGL2 cannot draw (opts.caveat as available()). opts.lost(): called when the context is
    // lost, so that the page goes back to the 2D drawing.
    function area(cv, opts = {}) {
        let gl = null;
        try {
            gl = cv.getContext("webgl2", {alpha: false, antialias: false, depth: false, stencil: false,
                                          premultipliedAlpha: true, preserveDrawingBuffer: false,
                                          failIfMajorPerformanceCaveat: !!opts.caveat});""",
     """    // area(canvas, opts) makes the WebGL2 context of the plot area's tile and the recorder that stands for its 2D
    // context; null where WebGL2 cannot draw (opts.caveat as available()). opts.lost(): called when the context is
    // lost, so that the page goes back to the 2D drawing. opts.depth and opts.antialias ask for a depth buffer and for
    // the context's multisampling (the 3D waterfall's slices, wf3dgl.js).
    function area(cv, opts = {}) {
        let gl = null;
        try {
            gl = cv.getContext("webgl2", {alpha: false, antialias: !!opts.antialias, depth: !!opts.depth,
                                          stencil: false, premultipliedAlpha: true, preserveDrawingBuffer: false,
                                          failIfMajorPerformanceCaveat: !!opts.caveat});"""),
    ("sgramgl.js",
     """        const g = {
            isGl: true,
            canvas: cv,""",
     """        const g = {
            isGl: true,
            canvas: cv,
            webgl: gl,          // the context itself, for a renderer of its own (wf3dgl.js)
            maxTexture: max,    // MAX_TEXTURE_SIZE"""),
    ("sgramgl.js",
     """            // The picture drawn at this point of the frame: {area: [l, t, w, h], head, count, classic, lin, bottom, k,
            // kl}; the plot colour where there is no row.
            picture(p) { ops.push({t: "picture", p}); },""",
     """            // The picture drawn at this point of the frame: {area: [l, t, w, h], head, count, classic, lin, bottom, k,
            // kl}; the plot colour where there is no row.
            picture(p) { ops.push({t: "picture", p}); },
            // A drawing of a renderer's own at this point of the frame: fn(gl, view) with the tile's mapping, view =
            // {x0, y0, sx, sy, width, height} (the plot's CSS px at the tile's top left, device px per CSS px, the
            // tile's size in device px); fn leaves the depth test and blending off.
            custom(fn) { ops.push({t: "custom", fn}); },"""),
    ("sgramgl.js",
     """            for (const op of list) {
                if (op.t === "solid") {
                    gl.enable(gl.BLEND);""",
     """            for (const op of list) {
                if (op.t === "custom") {
                    try {
                        op.fn(gl, {x0, y0, sx, sy, width: size[0], height: size[1]});
                    } catch (e) {
                        console.error("WebGL2 drawing:", e);
                    }
                    gl.disable(gl.DEPTH_TEST);
                    gl.disable(gl.BLEND);
                    gl.disable(gl.POLYGON_OFFSET_FILL);
                    gl.depthMask(true);
                    gl.viewport(0, 0, cv.width, cv.height);
                } else if (op.t === "solid") {
                    gl.enable(gl.BLEND);"""),
    # ---- wf3d.js ----------------------------------------------------------------------------------------------------
    ("wf3d.js",
     """    const rgbCache = new Map();
    function cssRgb(color) {  // [r, g, b] of a CSS colour, as xy.js's""",
     """    // The levels of a slice per pixel column (columns), in dBFS before the offset, reduced as heights reduces them: the
    // largest of the column's bins, or the two around its centre interpolated; -1e30 where there is none. The WebGL
    // drawing turns them into heights in its shader, with the scale (wf3dgl.js; framework_plan.md, Section 156.11).
    function levels(slice, C, out) {
        const r = slice.data;
        for (let c = 0; c < out.length; c++) {
            let v;
            if (C.hi[c] >= 0) {
                v = -Infinity;
                for (let i = C.lo[c]; i <= C.hi[c]; i++) if (r[i] > v) v = r[i];
            } else {
                const i = C.lo[c], w = C.w[c];
                v = (1 - w) * r[i] + w * r[i + 1];
            }
            out[c] = Number.isFinite(v) ? v : -1e30;
        }
        return out;
    }

    const rgbCache = new Map();
    function cssRgb(color) {  // [r, g, b] of a CSS colour, as xy.js's"""),
    ("wf3d.js",
     """    return {geometry, spill, shown, columns, heights, cssRgb, mix, styles, drawSlice, canvasOf, linearOf, drawFloor,
            drawLabels, buffer, shift, drawBehind, stack};""",
     """    return {geometry, spill, shown, columns, heights, levels, cssRgb, mix, styles, drawSlice, canvasOf, linearOf,
            drawFloor, drawLabels, buffer, shift, drawBehind, stack};"""),
    # ---- waterfall.js -----------------------------------------------------------------------------------------------
    ("waterfall.js",
     """// Slices dropped while they could still show, other than by the user's own action (Clear, or a setting of this""",
     """// Drawing by WebGL2 (framework_plan.md, Sections 156.11 to 156.13; wf3dgl.js), as the display settings choose
// (display.js, wf): the plot area is a WebGL canvas (plot.js, useGl; sgramgl.js, area), the slices' levels reduced to
// its columns are kept in a ring texture, and every slice is drawn again at every frame with a depth test, so that no
// picture is moved or kept; the oblique view looks as the 2D drawing's. Only this drawing has the perspective view
// (Look, View), turned by dragging while the gimbal button over the plot is on. The labels that fall inside the plot
// area, and in the perspective view all of them, are page text over it, so that no 2D canvas lies over the picture.
//
// Slices dropped while they could still show, other than by the user's own action (Clear, or a setting of this"""),
    ("waterfall.js",
     """let keptWith = {shows: 0, keep: 0, W: 0, H: 0};  // the geometry the slices were last kept with (noteKept)""",
     """let keptWith = {shows: 0, keep: 0, W: 0, H: 0};  // the geometry the slices were last kept with (noteKept)
let sliceGen = 0;       // one more whenever the slices are replaced as a whole: the WebGL ring is then filled again
let colsOther = null;   // the columns for the other count asked for (columnsFor)"""),
    ("waterfall.js",
     """function columns(g) {
    const ax = axis(), key = `${g.Mw}|${src.bins}|${src.dx}|${ax.log}|${ax.fmin}|${ax.fmax}`;
    if (cols && cols.key === key) return cols;
    cols = Object.assign(Wf3d.columns(g.Mw, src.bins, src.dx, ax), {key});
    return cols;
}""",
     """function columns(g) { return columnsFor(g.Mw); }
// For Mw pixel columns: the oblique view's g.Mw, and in the perspective view drawn by WebGL the plot area's width; the
// last two counts asked for are kept.
function columnsFor(Mw) {
    const ax = axis(), key = `${Mw}|${src.bins}|${src.dx}|${ax.log}|${ax.fmin}|${ax.fmax}`;
    if (cols && cols.key === key) return cols;
    if (colsOther && colsOther.key === key) { [cols, colsOther] = [colsOther, cols]; return cols; }
    colsOther = cols;
    cols = Object.assign(Wf3d.columns(Mw, src.bins, src.dx, ax), {key});
    return cols;
}"""),
    ("waterfall.js",
     """    const g = geometry(plot);
    for (const s of list) keepSlice(s, g);
    if (repaintDue || !pic || !src || !context) { repaintDue = true; return; }""",
     """    const g = geometry(plot);
    for (const s of list) keepSlice(s, g);
    if (plot.glArea) { glAdd(list, g); return; }  // drawn by WebGL: the new slices into the ring
    if (repaintDue || !pic || !src || !context) { repaintDue = true; return; }"""),
    ("waterfall.js",
     """function showNote() {
    const text = openerNote || dropNote;""",
     """function showNote() {
    const view = perspectiveView() && !plot.glArea ? "Perspective needs the WebGL drawing, which this window does " +
        "not have here (Settings, 3D waterfall drawing): drawn oblique." : "";
    const text = [openerNote, view, dropNote].filter(Boolean).join(" ");"""),
    ("waterfall.js",
     """function draw() {
    const P = plot, c = P.ctx;
    if (!P.visible) return;
    P.m.l = MARGIN_L; P.m.r = MARGIN_R;
    P.begin();
    if (!context || !src || slices.length === 0) {
        P.message(window.opener ? "Waiting for the spectrogram's rows from the main page" :
            "Open the 3D waterfall from the main page's spectrogram (its 3D button)");
        P.frame("", "");
        showInfo(null);
        showNote();
        showRanges(null, null);
        return;
    }
    const g = geometry(P), C = columns(g), sc = scale(), L = look(), key = pictureKey(g, C, sc, L);
    if (repaintDue || key !== picKey || !pic) repaint(g, C, sc, L, key);
    drawFloor(c, P, g, C.ax);
    const smooth = c.imageSmoothingEnabled;
    c.imageSmoothingEnabled = false;
    // the plot area's part of the picture, at L in it (geometry), into the plot area: the frame crops the chart, while
    // the picture reaches under the left and lower margins, so that the slices past the front sink out behind the
    // frame's edges (plan Section 142.5)
    c.drawImage(pic.cv, g.L, 0, g.W, g.H, P.m.l, P.m.t, g.W / g.dpr, g.H / g.dpr);
    c.imageSmoothingEnabled = smooth;
    drawLabels(P.actx, P, g, C.ax, sc, context.unit || "dBFS");  // margins and plot area alike (plan Section 153)
    if (context.held) P.held();
    else if (stale()) P.stale("no new row for 3 s");
    P.frame("", "");
    showInfo(g);
    showNote();
    showRanges(C.ax, sc);
}""",
     """function draw() {
    const P = plot, c = P.ctx;
    if (!P.visible) return;
    P.m.l = MARGIN_L; P.m.r = MARGIN_R;
    P.begin();
    labelsBegin();
    showControls();
    if (!context || !src || slices.length === 0) {
        P.message(window.opener ? "Waiting for the spectrogram's rows from the main page" :
            "Open the 3D waterfall from the main page's spectrogram (its 3D button)");
        P.frame("", "");
        if (P.glArea) P.glArea.flush([P.m.l, P.m.t, P.pw, P.ph]);
        labelsEnd();
        showInfo(null);
        showNote();
        showRanges(null, null);
        return;
    }
    const g = geometry(P), C = columns(g), sc = scale(), L = look(), unit = context.unit || "dBFS";
    if (P.glArea) {
        // drawn by WebGL (drawGl): the labels inside the plot area as page text, and in the perspective view all of
        // them at their projected places
        if (drawGl(P, g, C, sc, L)) {
            if (perspectiveDrawn()) perspectiveLabels(P, C.ax, sc);
            else drawLabels(labelContext(P), P, g, C.ax, sc, unit);
        }
    } else {
        const key = pictureKey(g, C, sc, L);
        if (repaintDue || key !== picKey || !pic) repaint(g, C, sc, L, key);
        drawFloor(c, P, g, C.ax);
        const smooth = c.imageSmoothingEnabled;
        c.imageSmoothingEnabled = false;
        // the plot area's part of the picture, at L in it (geometry), into the plot area: the frame crops the chart,
        // while the picture reaches under the left and lower margins, so that the slices past the front sink out
        // behind the frame's edges (plan Section 142.5)
        c.drawImage(pic.cv, g.L, 0, g.W, g.H, P.m.l, P.m.t, g.W / g.dpr, g.H / g.dpr);
        c.imageSmoothingEnabled = smooth;
        drawLabels(P.actx, P, g, C.ax, sc, unit);  // margins and plot area alike (plan Section 153)
    }
    if (context.held) P.held();
    else if (stale()) P.stale("no new row for 3 s");
    P.frame("", "");
    if (P.glArea) P.glArea.flush([P.m.l, P.m.t, P.pw, P.ph]);  // the frame recorded since begin(), drawn by WebGL
    labelsEnd();
    showInfo(g);
    showNote();
    showRanges(C.ax, sc);
}

// ---- the drawing by WebGL2 (framework_plan.md, Sections 156.11 to 156.13; wf3dgl.js) -------------------------------

// As the display settings choose (display.js, wf): Automatic where the browser draws WebGL on a graphics processor
// (failIfMajorPerformanceCaveat), WebGL wherever WebGL2 exists, 2D never. Whether WebGL2 can draw is asked once for
// each kind. A lost context, a renderer that cannot be made, or textures too small for the columns or the slices go
// back to the 2D drawing until the choice changes.
const glState = {mode: null, maxAuto: null, maxAny: null, failed: false, r: null, key: "", C: null};
function glApply() {
    const choice = (typeof ScmDisplay !== "undefined" && ScmDisplay.settings.wf) || "auto";
    let mode = "2d";
    if (choice !== "2d" && typeof SgramGl !== "undefined" && typeof Wf3dGl !== "undefined" && !glState.failed) {
        const caveat = choice === "auto";
        const max = caveat ? (glState.maxAuto ??= SgramGl.available(true))
                           : (glState.maxAny ??= SgramGl.available(false));
        if (max > 0) mode = caveat ? "gl-gpu" : "gl-any";
    }
    if (mode === glState.mode) return;
    glState.mode = mode;
    if (glState.r) { glState.r.dispose(); glState.r = null; }
    glState.key = "";
    repaintDue = true;
    if (mode !== "2d") {
        const caveat = mode === "gl-gpu";
        plot.useGl(cv => SgramGl.area(cv, {caveat, depth: true, antialias: true, lost: glFail}));
    } else if (plot.glFactory) {
        plot.useGl(null);
    }
    requestDraw("wf");
}
function glFail() {  // the 2D drawing from the next frame, not inside the context's own event
    glState.failed = true;
    glState.mode = null;
    setTimeout(glApply, 0);
}
if (typeof ScmDisplay !== "undefined") ScmDisplay.onChange(() => { glState.failed = false; glApply(); });

// The renderer of the plot area's WebGL context, made again for a new context.
function glRenderer() {
    const a = plot.glArea;
    if (!a || a.lost()) return null;
    if (glState.r && glState.r.area === a) return glState.r;
    if (glState.r) glState.r.dispose();
    glState.r = null;
    glState.key = "";
    try {
        glState.r = Wf3dGl.renderer(a);
    } catch (e) {
        console.error("3D waterfall, WebGL2:", e);
        glFail();
    }
    return glState.r;
}

let glBuf = new Float32Array(0);
function glLevels(s, C, M) {
    if (glBuf.length !== M) glBuf = new Float32Array(M);
    return Wf3d.levels(s, C, glBuf);
}
// The columns the drawing takes: the oblique view's Mw (columns), or the plot area's width in the perspective view.
const glColumns = (g, C) => (perspectiveView() ? {M: g.W, C: columnsFor(g.W)} : {M: g.Mw, C});
// The ring filled again with every slice kept, when its columns, its rows or the slices as a whole changed.
function glFill(r, M, C, cap) {
    const key = `${M}|${C.key}|${cap}|${sliceGen}`;
    if (key === glState.key) return true;
    if (!r.fits(M, cap)) { glFail(); return false; }  // larger than WebGL's textures here: the 2D drawing
    r.alloc(M, cap);
    for (let i = Math.min(slices.length, cap) - 1; i >= 0; i--) r.push(glLevels(slices[i], C, M), slices[i].brk);
    glState.key = key;
    glState.C = C;
    return true;
}
// New slices into the ring, the oldest first, when it holds this geometry's columns; otherwise the next draw fills it.
function glAdd(list, g) {
    const r = glState.r;
    if (!r || !src || !context) return;
    const {M, C} = glColumns(g, columns(g));
    if (glState.key !== `${M}|${C.key}|${keepOf(g)}|${sliceGen}`) return;
    for (const s of list) r.push(glLevels(s, C, M), s.brk);
}

// A frame drawn by WebGL: in the oblique view the floor recorded under the slices, as the 2D drawing has it; in the
// perspective view the floor, its grid and the scales' ticks drawn by the renderer in the box. False when the
// renderer or its ring could not be made (the 2D drawing then follows).
let persp = null;  // the perspective view's camera and plot area as drawn last, for its labels
function drawGl(P, g, C, sc, L) {
    const r = glRenderer();
    if (!r) return false;
    const {M, C: CG} = glColumns(g, C);
    if (!glFill(r, M, CG, keepOf(g))) return false;
    r.colourMap(L.cmap, COLORMAPS[L.cmap] || COLORMAPS.viridis);
    const avail = Math.max(0, slices.length - g.i0);
    const p = {g, sc, L, i0: g.i0, n: g.n, count: slices.length, lw: Math.max(1, Math.round(P.dpr)),
               area0: [P.m.l, P.m.t], dpr: P.dpr, persp: perspectiveView()};
    if (p.persp) {
        const A = P.inner(), boxH = boxHeight(), cam = Wf3dGl.camera(camera, boxH, A.w / Math.max(1, A.h));
        const E = perspectiveEdges(cam, A);
        persp = {cam, A, boxH, E};
        Object.assign(p, {places: Math.min(g.n, avail), mvp: cam.mvp, boxH, segLw: P.dpr,
                          segs: Wf3dGl.segments(perspectiveSegments(C.ax, sc, boxH, E))});
    } else {
        drawFloor(P.ctx, P, g, C.ax);  // under the slices: recorded before them
        p.places = Math.min(g.n + spill(g), avail);
    }
    r.draw(p);
    return true;
}

// ---- labels as page text over the plot area drawn by WebGL ----------------------------------------------------------

// Spans in the plot's parent, kept from one frame to the next: labelsBegin, a labelAdd for each label (x, y in the
// plot's CSS px, aligned as the canvas's textAlign and textBaseline would align it), labelsEnd hides the rest.
const labelPool = [];
let labelsUsed = 0;
function labelsBegin() { labelsUsed = 0; }
function labelAdd(text, x, y, align, baseline) {
    const host = plot.canvas.parentElement;
    if (!host || typeof host.appendChild !== "function") return;
    let e = labelPool[labelsUsed];
    if (!e) {
        e = document.createElement("span");
        e.className = "wf-label";
        e.setAttribute("aria-hidden", "true");
        host.appendChild(e);
        labelPool.push(e);
    }
    labelsUsed++;
    const left = `${plot.canvas.offsetLeft + x}px`, top = `${plot.canvas.offsetTop + y}px`;
    const tx = align === "right" || align === "end" ? "-100%" : align === "center" ? "-50%" : "0";
    const ty = baseline === "middle" ? "-50%" : baseline === "bottom" || baseline === "alphabetic" ? "-100%" : "0";
    const tr = `translate(${tx}, ${ty})`;
    if (e.textContent !== text) e.textContent = text;
    if (e.style.left !== left) e.style.left = left;
    if (e.style.top !== top) e.style.top = top;
    if (e.style.transform !== tr) e.style.transform = tr;
    if (e.hidden) e.hidden = false;
}
function labelsEnd() {
    for (let i = labelsUsed; i < labelPool.length; i++) if (!labelPool[i].hidden) labelPool[i].hidden = true;
}

// The oblique view's labels drawn by WebGL: drawLabels as in 2D, through this stand-in for the plot's context of both
// (actx), which writes a text whose anchor lies inside the plot area as page text (labelAdd) and any other into the
// margins' canvases, so that no 2D canvas lies over the picture.
function labelContext(P) {
    const a = P.actx, inside = (x, y) => x >= P.m.l && x <= P.m.l + P.pw && y >= P.m.t && y <= P.m.t + P.ph;
    return new Proxy({}, {
        get(_, k) {
            if (k === "fillText") return (s, x, y) => {
                if (inside(x, y)) labelAdd(String(s), x, y, a.textAlign, a.textBaseline);
                else P.mctx.fillText(s, x, y);
            };
            const v = a[k];
            return typeof v === "function" ? (...args) => a[k](...args) : v;
        },
        set(_, k, v) { a[k] = v; return true; },
    });
}

// ---- the perspective view (framework_plan.md, Sections 156.12 and 156.13) ------------------------------------------

const perspectiveView = () => $("wf-view").value === "perspective";
const perspectiveDrawn = () => perspectiveView() && !!plot.glArea;
const boxHeight = () => (parseFloat($("wf-height").value) || 55) / 100;  // Height: the box's height over its width

// The ticks in the box, at their places along the scales: the frequency grid's across the floor (x), the level scale's
// as drawLabels gives them (y), and the slices' ages from the back slice's (z); the edges they stand on follow the
// camera (perspectiveEdges).
function perspectiveTicks(ax, sc, boxH) {
    const freq = ax.ticks.map(t => ({x: ax.frac(t.f) - 0.5, t})).filter(o => o.x >= -0.5 - 1e-9 && o.x <= 0.5 + 1e-9);
    const level = [];
    let levelUnit = context.unit || "dBFS";
    if (sc.lin) {
        const p = CalUnits.prefix(sc.aTop, sc.unit), t = linearTicks(sc.aFrom, sc.aTop, 5);
        for (const a of t.values)
            level.push({y: boxH * (a - sc.aFrom) / (sc.aTop - sc.aFrom), text: fmt(a / p.scale, t.step / p.scale)});
        levelUnit = p.unit;
    } else {
        const span = sc.top - sc.bottom, st = span > 100 ? 40 : 20;
        for (let v = Math.ceil(sc.bottom / st) * st; v <= sc.top + 1e-9; v += st)
            level.push({y: boxH * (v - sc.bottom) / span, text: fmt(v, st)});
    }
    const time = [], dt = sliceSeconds(), z = zRange();
    let timeUnit = "";
    if (dt > 0) {
        const n = z.n, t0 = z.i0 * dt, total = (n - 1) * dt, step = niceStep(Math.max(total, dt), 4);
        const tu = Engineering.time(Math.max(t0 + total, step));
        timeUnit = tu.unit;
        for (let t = Math.ceil(t0 / step - 1e-9) * step; t <= (t0 + total) * (1 + 1e-9) + 1e-12; t += step)
            time.push({z: n > 1 ? -0.5 + (t - t0) / dt / (n - 1) : 0, text: fmt(-t / tu.scale, step / tu.scale)});
    }
    return {freq, level, levelUnit, time, timeUnit};
}

// The edges the scales stand on, those nearer the camera (the user's choice, framework_plan.md, Section 156.14), so
// that the slices do not hide them: the frequencies along the floor's front edge (z = 0.5) while the camera is in front
// of the box's middle, else along its back edge; the times along its left edge (x = -0.5) while the camera is left of
// the middle, else along its right edge; the level scale at the corner where the two meet. The times' ticks point out
// of the box along x, the level scale's along x or z, whichever is the longer on the screen (A: the plot area).
function perspectiveEdges(cam, A) {
    const fz = cam.eye[2] >= 0 ? 0.5 : -0.5, tx = cam.eye[0] < 0 ? -0.5 : 0.5;
    const onScreen = d => {
        const a = cam.project([tx, 0, fz]), b = cam.project([tx + d[0] * TICK, 0, fz + d[2] * TICK]);
        return a && b ? Math.hypot((b[0] - a[0]) * A.w, (b[1] - a[1]) * A.h) : 0;
    };
    const ox = [Math.sign(tx), 0, 0], oz = [0, 0, Math.sign(fz)];
    return {fz, tx, levelOut: onScreen(ox) >= onScreen(oz) ? ox : oz};
}

// The floor's outline, its grid and the scales' ticks, as segments for the renderer (wf3dgl.js, segments): the grid's
// colour for the frequencies' lines, the frame's for the rest; the scales on the edges E gives (perspectiveEdges).
const TICK = 0.02;  // a tick's length, in the floor's width
function perspectiveSegments(ax, sc, boxH, E) {
    const T = perspectiveTicks(ax, sc, boxH), {fz, tx, levelOut: L} = E;
    const grid = SgramGl.rgba(cssVar("--grid")), edge = SgramGl.rgba(cssVar("--frame"));
    const s = [], corner = [[-0.5, 0, -0.5], [0.5, 0, -0.5], [0.5, 0, 0.5], [-0.5, 0, 0.5]];
    for (const o of T.freq) s.push([[o.x, 0, -0.5], [o.x, 0, 0.5], grid]);
    for (let i = 0; i < 4; i++) s.push([corner[i], corner[(i + 1) % 4], edge]);
    s.push([[tx, 0, fz], [tx, boxH, fz], edge]);
    for (const o of T.level) s.push([[tx, o.y, fz], [tx + L[0] * TICK, o.y, fz + L[2] * TICK], edge]);
    for (const o of T.time) s.push([[tx, 0, o.z], [tx + Math.sign(tx) * TICK, 0, o.z], edge]);
    return s;
}

// The perspective view's labels at the projected places of their ticks (the user's choice), on the edges
// perspectiveEdges gives: each a few pixels off its edge on the screen, on the side away from the box's middle, and
// left out where it would overlap a label placed before it, of any scale. The units come first and always show: the
// frequency axis's at its high end, the level scale's over its vertical, the time's on the first time placed. A level
// or a time within 16 px of the one before is left out, and a label whose place lies behind the camera or outside the
// plot.
function perspectiveLabels(P, ax, sc) {
    if (!persp) return;
    const {cam, A, boxH, E} = persp, T = perspectiveTicks(ax, sc, boxH), {fz, tx, levelOut: L} = E;
    const proj = q => {  // a point of the box in the plot's CSS px, or null behind the camera
        const f = cam.project(q);
        return f ? [A.l + f[0] * A.w, A.t + f[1] * A.h] : null;
    };
    const at = q => {  // the same inside the plot only
        const p = proj(q);
        return p && p[0] >= 0 && p[0] <= P.w && p[1] >= 0 && p[1] <= P.h ? p : null;
    };
    const m = P.mctx;
    m.font = FONT;
    const width = s => { const w = m.measureText(s).width; return w > 0 ? w : 7.2 * s.length; };
    // the screen's normal of the edge from a to b, pointing away from the box's middle
    const middle = proj([0, boxH / 2, 0]) || [A.l + A.w / 2, A.t + A.h / 2];
    const away = (a, b) => {
        const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, n = [-(b[1] - a[1]) / l, (b[0] - a[0]) / l];
        const out = n[0] * ((a[0] + b[0]) / 2 - middle[0]) + n[1] * ((a[1] + b[1]) / 2 - middle[1]);
        return out < 0 ? [-n[0], -n[1]] : n;
    };
    // a label d px from q along n, aligned to lie on that side; false where it would overlap one placed (unless force)
    const boxes = [];
    const put = (text, q, n, d, align = null, base = null, force = false) => {
        const across = Math.abs(n[0]) > Math.abs(n[1]);
        align = align || (across ? (n[0] < 0 ? "right" : "left") : "center");
        base = base || (across ? "middle" : (n[1] > 0 ? "top" : "bottom"));
        const x = q[0] + n[0] * d, y = q[1] + n[1] * d, w = width(text), h = 12;
        const x0 = align === "right" ? x - w : align === "center" ? x - w / 2 : x;
        const y0 = base === "middle" ? y - h / 2 : base === "bottom" ? y - h : y;
        if (!force && boxes.some(b => x0 < b[2] + 4 && x0 + w > b[0] - 4 && y0 < b[3] && y0 + h > b[1])) return false;
        boxes.push([x0, y0, x0 + w, y0 + h]);
        labelAdd(text, x, y, align, base);
        return true;
    };
    const fa = proj([-0.5, 0, fz]), fb = proj([0.5, 0, fz]), c0 = proj([tx, 0, fz]), c1 = proj([tx, boxH, fz]);
    const t0 = proj([tx, 0, -0.5]), t1 = proj([tx, 0, 0.5]);
    const nf = fa && fb ? away(fa, fb) : null, nl = c0 && c1 ? away(c0, c1) : null, nt = t0 && t1 ? away(t0, t1) : null;
    const hi = at([0.5, 0, fz]), top = at([tx, boxH, fz]);
    if (nf && hi) put(ax.unit, hi, nf, 18, nf[1] > Math.abs(nf[0]) ? "right" : null, null, true);
    if (nl && top) put(T.levelUnit, [top[0], top[1] - 10], nl, 6, nl[0] < 0 ? "right" : "left", "bottom", true);
    if (nf) {
        const density = Math.hypot(fb[0] - fa[0], fb[1] - fa[1]) / Math.log10(ax.fmax / ax.fmin);
        for (const o of T.freq) {
            const label = ax.log ? logFrequencyLabel(o.t.f, density) : o.t.label, q = at([o.x, 0, fz]);
            if (label !== null && q) put(label, q, nf, 6);
        }
    }
    const along = (list, place, text, n) => {
        let last = null, first = true;
        for (const o of list) {
            const q = at(place(o));
            if (!q || (last && Math.hypot(q[0] - last[0], q[1] - last[1]) < 16) || !put(text(o, first), q, n, 2))
                continue;
            last = q;
            first = false;
        }
    };
    if (nl) along(T.level, o => [tx + L[0] * TICK, o.y, fz + L[2] * TICK], o => o.text, nl);
    const timeText = (o, first) => o.text + (first ? ` ${T.timeUnit}` : "");
    if (nt) along(T.time, o => [tx + Math.sign(tx) * TICK, 0, o.z], timeText, nt);
}

// The camera: the turn az (degrees, positive to the left of the front), the elevation el (degrees above the floor, 5
// to 85) and the zoom (the factor of the distance that holds the box, 0.35 to 3), kept by the browser; it starts 30°
// to the left of the front and 25° above the floor.
const CAMERA_KEY = "scm-wf-camera", CAMERA0 = {az: 30, el: 25, zoom: 1};
function clampCamera(c) {
    const num = (v, d) => (Number.isFinite(v) ? v : d);
    return {az: ((num(c.az, CAMERA0.az) + 180) % 360 + 360) % 360 - 180,
            el: Math.min(85, Math.max(5, num(c.el, CAMERA0.el))), zoom: Math.min(3, Math.max(0.35, num(c.zoom, 1)))};
}
let camera = (() => {
    try {
        const c = JSON.parse(localStorage.getItem(CAMERA_KEY) || "null");
        if (c && typeof c === "object") return clampCamera(c);
    } catch (_) { /* no storage: the start */ }
    return {...CAMERA0};
})();
function saveCamera() {
    try { localStorage.setItem(CAMERA_KEY, JSON.stringify(camera)); } catch (_) { /* this window's alone */ }
}
function resetCamera() {
    camera = {...CAMERA0};
    saveCamera();
    requestDraw("wf");
}

// The gimbal button (the user's choice): the camera turns only while it is on, so that a drag or the wheel over the
// plot does nothing by accident. Angle belongs to the oblique view; the gimbal and Reset view to the perspective view
// as drawn.
let gimbal = false, drag = null;
const turning = () => gimbal && perspectiveDrawn();
function showControls() {
    const p = perspectiveDrawn(), set = (id, v) => { const e = $(id); if (e && e.disabled !== v) e.disabled = v; };
    set("wf-angle", p);
    set("wf-gimbal", !p);
    set("wf-reset-view", !p);
    const cur = drag ? "grabbing" : turning() ? "grab" : "";
    if (plot.canvas.style.cursor !== cur) plot.canvas.style.cursor = cur;
}
$("wf-gimbal").addEventListener("click", () => {
    gimbal = !gimbal;
    const b = $("wf-gimbal");
    if (typeof b.setAttribute === "function") b.setAttribute("aria-pressed", gimbal ? "true" : "false");
    showControls();
});
$("wf-reset-view").addEventListener("click", resetCamera);
// Dragging turns the camera, 0.4° a pixel across and 0.3° a pixel up and down (down looks more from above); the wheel
// moves it nearer or further, 10 % a notch; a double click brings back the start.
const wfCanvas = plot.canvas;
wfCanvas.addEventListener("pointerdown", e => {
    if (!turning() || e.button !== 0) return;
    drag = {x: e.clientX, y: e.clientY, az: camera.az, el: camera.el, id: e.pointerId};
    if (wfCanvas.setPointerCapture) wfCanvas.setPointerCapture(e.pointerId);
    if (e.preventDefault) e.preventDefault();
    showControls();
});
wfCanvas.addEventListener("pointermove", e => {
    if (!drag || e.pointerId !== drag.id) return;
    camera = clampCamera({az: drag.az + 0.4 * (e.clientX - drag.x), el: drag.el + 0.3 * (e.clientY - drag.y),
                          zoom: camera.zoom});
    requestDraw("wf");
});
const endDrag = e => {
    if (!drag || (e && e.pointerId !== drag.id)) return;
    if (wfCanvas.hasPointerCapture && wfCanvas.hasPointerCapture(drag.id)) wfCanvas.releasePointerCapture(drag.id);
    drag = null;
    saveCamera();
    showControls();
};
wfCanvas.addEventListener("pointerup", endDrag);
wfCanvas.addEventListener("pointercancel", endDrag);
wfCanvas.addEventListener("wheel", e => {
    if (!turning()) return;
    if (e.preventDefault) e.preventDefault();
    camera = clampCamera({...camera, zoom: camera.zoom * (e.deltaY > 0 ? 1.1 : 1 / 1.1)});
    saveCamera();
    requestDraw("wf");
}, {passive: false});
wfCanvas.addEventListener("dblclick", () => { if (turning()) resetCamera(); });"""),
    ("waterfall.js",
     """        src = {bins: m.bins, dx: m.dx, rowInterval: m.rowInterval, channel: m.channel};
        slices = [];
        for (let j = m.rows - 1; j >= 0 && slices.length < N(); j--)""",
     """        src = {bins: m.bins, dx: m.dx, rowInterval: m.rowInterval, channel: m.channel};
        slices = [];
        sliceGen++;
        for (let j = m.rows - 1; j >= 0 && slices.length < N(); j--)"""),
    ("waterfall.js",
     """        slices = [];
        sinceSlice = 0;
        brkSince = false;
        repaintDue = true;
    }
    if (m.rows) lastRowsAt = performance.now();""",
     """        slices = [];
        sliceGen++;
        sinceSlice = 0;
        brkSince = false;
        repaintDue = true;
    }
    if (m.rows) lastRowsAt = performance.now();"""),
    ("waterfall.js",
     """$("wf-clear").addEventListener("click", () => {  // the stack starts again from the next row
    slices = [];""",
     """$("wf-clear").addEventListener("click", () => {  // the stack starts again from the next row
    slices = [];
    sliceGen++;"""),
    ("waterfall.js",
     """for (const id of ["wf-slices", "wf-every", "wf-angle", "wf-height", "wf-draw", "wf-colour", "wf-cmap", "wf-faxis",
                  "wf-laxis", "wf-floor", "wf-top", "wf-bottom", "wf-xlo", "wf-xhi", "wf-zlo", "wf-zhi"]) {""",
     """for (const id of ["wf-slices", "wf-every", "wf-angle", "wf-height", "wf-draw", "wf-colour", "wf-cmap", "wf-faxis",
                  "wf-laxis", "wf-floor", "wf-top", "wf-bottom", "wf-xlo", "wf-xhi", "wf-zlo", "wf-zhi", "wf-view"]) {"""),
    ("waterfall.js",
     """$("wf-cmap-row").hidden = $("wf-colour").value !== "map";
$("wf-bottom").disabled = linearLevels();
relabel();
requestDraw("wf");
""",
     """$("wf-cmap-row").hidden = $("wf-colour").value !== "map";
$("wf-bottom").disabled = linearLevels();
relabel();
glApply();  // the drawing the display settings choose (Section 156.11)
requestDraw("wf");
"""),
    # ---- waterfall.html ---------------------------------------------------------------------------------------------
    ("waterfall.html",
     """.wf-steps { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 2px 0 4px; }
</style>""",
     """.wf-steps { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 2px 0 4px; }
/* The labels over the plot area that WebGL draws (waterfall.js, labelAdd; framework_plan.md, Section 156.13): page text
   in the plot's font and label colour, placed by the script; the gimbal button's drawing in the text's colour. */
.wf-label { position: absolute; font: 12px "Cascadia Mono", Consolas, monospace; color: var(--text2);
    white-space: nowrap; pointer-events: none; }
#wf-gimbal svg { display: block; width: 14px; height: 14px; margin: 1px auto; }
</style>"""),
    ("waterfall.html",
     """<span class="info-item">• Every slice is drawn again after a change of the settings, once the stack has moved on by all its slices, and when no new slice has come for a second.</span></span></div>""",
     """<span class="info-item">• Every slice is drawn again after a change of the settings, once the stack has moved on by all its slices, and when no new slice has come for a second.</span><span class="info-item">• Drawn by WebGL (Settings, 3D waterfall drawing; Automatic takes it where the browser draws WebGL on a graphics processor), every slice is drawn again at each frame from the levels kept on the graphics processor, and the view can be a perspective (Look, View).</span></span><span class="zoom-tools"><button type="button" id="wf-gimbal" aria-pressed="false" disabled title="Turn the perspective view: while on, drag over the plot to turn it, the wheel to move nearer or further, a double click to go back to the start" aria-label="Turn the perspective view"><svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.5" fill="none" stroke="currentColor"/><ellipse cx="8" cy="8" rx="6.5" ry="2.6" fill="none" stroke="currentColor"/><ellipse cx="8" cy="8" rx="2.6" ry="6.5" fill="none" stroke="currentColor"/><circle cx="8" cy="8" r="1.2" fill="currentColor"/></svg></button></span></div>"""),
    ("waterfall.html",
     """the line gives the angle drawn where it differs from the one chosen by more than half a degree. Clear starts""",
     """the line gives the angle drawn where it differs from the one chosen by more than half a degree; Angle is the oblique view's (Look, View). Clear starts"""),
    ("waterfall.html",
     """A slice whose rows include a break in the data is drawn in the marker colour.</span></h2>""",
     """A slice whose rows include a break in the data is drawn in the marker colour. View draws the stack Oblique, each slice a whole number of pixels from the next, or in Perspective, a box as deep as it is wide seen through a camera, which only the WebGL drawing can draw (Settings, 3D waterfall drawing): where the slices are drawn in 2D, Perspective is drawn oblique and the line under Clear says so. In Perspective the gimbal button over the plot turns the camera while it is on: drag to turn it all the way round and from 5° to 85° above the floor, use the wheel to move it nearer or further, and double click, or press Reset view, to bring back its start, 30° to the left of the front and 25° above the floor; the browser keeps where it was left. Height sets the box's height as a share of its width.</span></h2>"""),
    ("waterfall.html",
     """                    <option value="-60">-60 dBFS</option>
                </select>
            </div>
        </div>
        <div class="panel">
            <h2>Ranges""",
     """                    <option value="-60">-60 dBFS</option>
                </select>
                <label for="wf-view">View</label>
                <select id="wf-view" data-persist>
                    <option value="oblique" selected>Oblique</option>
                    <option value="perspective">Perspective</option>
                </select>
            </div>
            <div class="buttons"><button type="button" id="wf-reset-view" disabled>Reset view</button></div>
        </div>
        <div class="panel">
            <h2>Ranges"""),
    ("waterfall.html",
     """<script src="/static/wf3d.js"></script>
<script src="/static/waterfall.js"></script>""",
     """<script src="/static/wf3d.js"></script>
<script src="/static/sgramgl.js"></script>
<script src="/static/wf3dgl.js"></script>
<script src="/static/waterfall.js"></script>"""),
]

done = applied = 0
for name, old, new in EDITS:
    path = ROOT / name
    text = path.read_text(encoding="utf-8")
    if new in text:
        done += 1
        continue
    n = text.count(old)
    if n != 1:
        sys.exit(f"{name}: anchor found {n} times: {old[:70]!r}")
    path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")
    applied += 1
print(f"{applied} edits applied, {done} there already")
