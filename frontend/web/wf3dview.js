"use strict";
// The 3D views' drawing (framework_plan.md, Sections 181.4 to 181.6): a stack of slices drawn one behind another, by
// WebGL2 (wf3dgl.js; Sections 156.11 to 156.13) where a display setting chooses it and the browser can draw it, and
// otherwise as wf3d.js's 2D picture (Wf3d.stack; Section 80.3, designs A and B). It is shared by the 3D waterfall window
// (waterfall.js) and the FRA page's decay views (fra_decay.js); the zoom spectrum window's 3D view can follow. Its code
// was the 3D waterfall window's own until the decay views took it (Section 181.4, the user's way (b), with the 2D
// drawing in it too as the user suggested).
//
// What the view does for its page:
// - It chooses between WebGL and the 2D canvas from the display setting (display.js, opts.setting): Automatic asks the
//   browser to refuse a major performance caveat, WebGL accepts it and 2D skips the probe, each probe's answer kept for
//   the page. A lost context, a renderer that cannot be made or a ring larger than WebGL's textures allow select the 2D
//   drawing until the display settings change.
// - It keeps the WebGL renderer, made again for a new context, and its ring of the slices' levels, filled again when
//   the columns, the ring's capacity or the slices as a whole change (the page's gen), the new slices pushed as they
//   come (add).
// - It keeps the 2D picture, drawn again when what it was drawn with changes or the page asks (repaint), and moved one
//   step toward the front for each new slice (add; design B).
// - It lays the oblique view's floor under the slices and copies the plot area's part of the 2D picture into the plot
//   area. The page draws its labels into the context the view gives it: in 2D the plot's own, which draws into the
//   plot area and the margins alike (actx); over a plot area that WebGL draws a stand-in that writes a text whose anchor
//   lies inside the plot area as page text (spans of the class wf-label, style.css) and any other into the margins'
//   canvases, so that no 2D canvas lies over the picture.
// - It draws the perspective view, which only WebGL draws (Sections 156.12 to 156.15): the camera, turned by dragging
//   while the gimbal button is on and kept by the browser; the floor's outline, grid and ticks drawn by the renderer in
//   the box; the labels at their projected places as page text.
//
// Wf3dView.create(plot, opts) gives the view of one plot (plot.js, Plot). opts:
//   setting        the key of ScmDisplay.settings that chooses the drawing ("wf": Settings' 3D drawing)
//   name           the view's name in the console's messages
//   request()      asks the page for a frame
//   perspective()  true while the page's control chooses the perspective view (none: the oblique view alone)
//   cameraKey      the browser's key for the perspective view's camera
//   gimbal, reset, angle   the page's gimbal button, Reset view button and Angle list, each optional: the gimbal and
//                  Reset view work in the perspective view as drawn, Angle in the oblique view
//   active         false: no WebGL area until setActive(true) (a pop-up that is closed)
// For each frame, between the plot's begin() and after its frame(): begin(); draw(frame), when there is a stack to
// draw; end(). Between frames: add(list, frame) with the new slices of a stream (the newest first in frame.slices),
// repaint() for the 2D picture drawn again at the next frame, invalidate() for the ring and the picture both, apply()
// for the choice made again (at the page's start), setActive(on).
// frame: g (Wf3d.geometry), C (the columns of g.Mw, Wf3d.columns' shape with a key and the frequency axis ax), sc (the
// level scale, Wf3d.heights'), L (the look, Wf3d.styles'), slices ({data, brk}, the slice drawn at the back at index
// g.i0 and the older ones after it), cap (the ring's rows), gen (changes whenever the slices are replaced as a whole),
// labels(c) (the page's labels into the context c), and for the perspective view columnsFor(M) (the columns of M pixel
// columns), boxH (the box's height over its width), levelUnit (the level scale's unit in dB) and depth() ({ticks:
// [{z, text}], unit}: the depth's ticks, z from -0.5 at the back slice to 0.5 at the front one, the unit given with the
// first tick placed).
// Loaded after plot.js (cssVar, FONT, fmt, niceStep, linearTicks, logFrequencyLabel), units.js (CalUnits),
// colormaps.js (COLORMAPS), wf3d.js, sgramgl.js and wf3dgl.js.
const Wf3dView = (() => {
    // The probes' answers, kept for the page (each probe makes a context of its own and lets it go; sgramgl.js,
    // available): the largest texture where WebGL2 draws without a major performance caveat (Automatic) and where it
    // draws at all (WebGL); 0 where it cannot.
    const probe = {auto: null, any: null};

    // The camera's start: 30° to the left of the front and 25° above the floor, the box filling the view (zoom 1); the
    // turn az in degrees, positive to the left of the front, the elevation el from 5° to 85° above the floor, and the
    // zoom (the factor of the distance that holds the box) from 0.35 to 3 (framework_plan.md, Sections 156.12 and
    // 156.13, the user's choices).
    const CAMERA0 = {az: 30, el: 25, zoom: 1};
    function clampCamera(c) {
        const num = (v, d) => (Number.isFinite(v) ? v : d);
        return {az: ((num(c.az, CAMERA0.az) + 180) % 360 + 360) % 360 - 180,
                el: Math.min(85, Math.max(5, num(c.el, CAMERA0.el))), zoom: Math.min(3, Math.max(0.35, num(c.zoom, 1)))};
    }
    // A tick's length in the perspective view, in the floor's width (Section 156.13).
    const TICK = 0.02;

    function create(plot, opts) {
        const P = plot;
        const request = () => opts.request();
        // The drawing chosen (mode: "2d", "gl-gpu" for Automatic's WebGL, "gl-any" for WebGL), whether WebGL failed
        // since the display settings last changed, the renderer, and what its ring was filled with (key).
        const gl = {mode: null, failed: false, r: null, key: ""};
        const pic = Wf3d.stack();  // the 2D picture (pic.pic, pic.spare) and what it was drawn with (pic.key)
        let due = true;            // the 2D picture to be drawn again at the next frame
        let active = opts.active !== false;
        let persp = null;          // the perspective view's camera, plot area, box height and edges as drawn last
        let drawnPersp = false;    // the last frame drawn in the perspective view

        // ---- the choice between WebGL and the 2D canvas --------------------------------------------------------------
        function apply() {
            const choice = (typeof ScmDisplay !== "undefined" && ScmDisplay.settings[opts.setting]) || "auto";
            let mode = "2d";
            if (active && choice !== "2d" && typeof SgramGl !== "undefined" && typeof Wf3dGl !== "undefined" &&
                !gl.failed) {
                const caveat = choice === "auto";
                const max = caveat ? (probe.auto ??= SgramGl.available(true)) : (probe.any ??= SgramGl.available(false));
                if (max > 0) mode = caveat ? "gl-gpu" : "gl-any";
            }
            if (mode === gl.mode) return;
            gl.mode = mode;
            if (gl.r) { gl.r.dispose(); gl.r = null; }
            gl.key = "";
            due = true;
            if (mode !== "2d") {
                const caveat = mode === "gl-gpu";
                P.useGl(cv => SgramGl.area(cv, {caveat, depth: true, antialias: true, lost: fail}));
            } else if (P.glFactory) {
                P.useGl(null);
            }
            request();
        }
        function fail() {  // the 2D drawing from the next frame, not inside the context's own event
            gl.failed = true;
            gl.mode = null;
            setTimeout(apply, 0);
        }
        if (typeof ScmDisplay !== "undefined") ScmDisplay.onChange(() => { gl.failed = false; apply(); });

        // ---- the renderer and its ring ------------------------------------------------------------------------------
        // The renderer of the plot area's WebGL context, made again for a new context.
        function renderer() {
            const a = P.glArea;
            if (!a || a.lost()) return null;
            if (gl.r && gl.r.area === a) return gl.r;
            if (gl.r) gl.r.dispose();
            gl.r = null;
            gl.key = "";
            try {
                gl.r = Wf3dGl.renderer(a);
            } catch (e) {
                console.error(`${opts.name}, WebGL2:`, e);
                fail();
            }
            return gl.r;
        }
        let buf = new Float32Array(0);
        function levelsOf(s, C, M) {
            if (buf.length !== M) buf = new Float32Array(M);
            return Wf3d.levels(s, C, buf);
        }
        const perspectiveChosen = () => typeof opts.perspective === "function" && !!opts.perspective();
        const perspectiveOn = () => perspectiveChosen() && !!P.glArea;
        // The columns the ring takes: the oblique view's Mw (frame.C), or the plot area's width in the perspective view.
        const ringColumns = f => (perspectiveChosen() ? {M: f.g.W, C: f.columnsFor(f.g.W)} : {M: f.g.Mw, C: f.C});
        const ringKey = (M, C, f) => `${M}|${C.key}|${f.cap}|${f.gen}`;
        // The ring filled from the slices kept: the oldest first, so that the shader's head - 1 - i selects slices[i]
        // after a fill just as it does after the pushes of a stream; push copies the levels before levelsOf reuses
        // its buffer. False where the ring is larger than WebGL's textures here, which selects the 2D drawing.
        function fill(r, M, C, f) {
            const key = ringKey(M, C, f);
            if (key === gl.key) return true;
            if (!r.fits(M, f.cap)) { fail(); return false; }
            r.alloc(M, f.cap);
            for (let i = Math.min(f.slices.length, f.cap) - 1; i >= 0; i--)
                r.push(levelsOf(f.slices[i], C, M), f.slices[i].brk);
            gl.key = key;
            return true;
        }

        // ---- the 2D picture -------------------------------------------------------------------------------------------
        const pictureKey = f => {
            const {g, C, sc, L} = f;
            return [g.W, g.H, g.L, g.B, g.n, g.i0, g.hs, g.dy, g.dx, C.key, sc.top, sc.bottom, sc.floor, sc.off, sc.lin,
                    sc.rel, L.draw, L.colour, L.cmap, L.line, L.marker, L.bg.join(","), f.gen].join("|");
        };

        // New slices of a stream, as many as one message brings, already at the front of frame.slices (newest
        // first): into the ring where WebGL draws and the ring holds this geometry's columns, otherwise its key
        // cleared, so that the next frame fills it, also where the settings come back to the ring's own before that
        // frame, which would otherwise find the key unchanged and keep the ring without these slices
        // (webgl_drawing_review.md, correctness case 4); in 2D the picture moved as many steps toward the front and the
        // slices now at the back drawn behind what is there (Wf3d.stack's add; plan Section 150.4, case F), or drawn
        // again at the next frame where the picture cannot take them so (none yet, or drawn with other settings).
        function add(list, f) {
            if (!list.length) return;
            if (P.glArea) {
                const r = gl.r;
                if (!r) return;
                const {M, C} = ringColumns(f);
                if (gl.key !== ringKey(M, C, f)) {
                    gl.key = "";
                    return;
                }
                for (const s of list) r.push(levelsOf(s, C, M), s.brk);
                return;
            }
            if (due || !pic.pic) { due = true; return; }
            if (!pic.add(f.slices, f.g, f.C, f.sc, f.L, pictureKey(f), list.length)) due = true;
        }

        // ---- labels as page text over a plot area that WebGL draws -----------------------------------------------
        // Spans in the plot's parent, kept from one frame to the next: labelsBegin, a labelAdd for each label (x, y in
        // the plot's CSS px, aligned as the canvas's textAlign and textBaseline would align it), labelsEnd hides the
        // rest.
        const labelPool = [];
        let labelsUsed = 0;
        function labelAdd(text, x, y, align, baseline) {
            const host = P.canvas.parentElement;
            if (!host || typeof host.appendChild !== "function") return;
            let e = labelPool[labelsUsed];
            if (!e) {
                e = document.createElement("span");
                e.className = "wf-label";
                e.setAttribute("aria-hidden", "true");
                e.setAttribute("data-plot-text", "");  // drawn into a picture of the plot by capture.js (Section 170.13)
                host.appendChild(e);
                labelPool.push(e);
            }
            labelsUsed++;
            const left = `${P.canvas.offsetLeft + x}px`, top = `${P.canvas.offsetTop + y}px`;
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
        // The labels of the oblique view drawn by WebGL: the page's labels as in 2D, through this stand-in for the
        // plot's context of both (actx), which writes a text whose anchor lies inside the plot area as page text
        // (labelAdd) and any other into the margins' canvases.
        function labelContext() {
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

        // ---- the perspective view (framework_plan.md, Sections 156.12 to 156.15) -------------------------------------
        // The ticks in the box, at their places along the scales: the frequency grid's across the floor (x), the level
        // scale's as Wf3d.drawLabels gives them (y), and the depth's (z) as the page gives them; the edges they stand on
        // follow the camera (perspectiveEdges).
        function perspectiveTicks(ax, sc, f) {
            const boxH = f.boxH;
            const freq = ax.ticks.map(t => ({x: ax.frac(t.f) - 0.5, t}))
                .filter(o => o.x >= -0.5 - 1e-9 && o.x <= 0.5 + 1e-9);
            const level = [];
            let levelUnit = f.levelUnit;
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
            const d = typeof f.depth === "function" ? f.depth() : null;
            return {freq, level, levelUnit, time: d ? d.ticks : [], timeUnit: d ? d.unit : ""};
        }

        // The edges the scales stand on (the user's choices, framework_plan.md, Sections 156.14 and 156.15): the
        // frequencies along the floor's front edge (z = 0.5) while the camera is in front of the box's middle, else
        // along its back edge; the depth along its left edge (x = -0.5) while the camera is left of the middle, else
        // along its right edge, both the nearer ones, so that the slices do not hide them; the level scale at the back
        // end of the depth's edge (z = lz = -0.5), beside the back slice. The depth's ticks point out of the box along
        // x, the level scale's along x or out of the back along z, whichever is the longer on the screen (A: the plot
        // area).
        function perspectiveEdges(cam, A) {
            const fz = cam.eye[2] >= 0 ? 0.5 : -0.5, tx = cam.eye[0] < 0 ? -0.5 : 0.5, lz = -0.5;
            const onScreen = d => {
                const a = cam.project([tx, 0, lz]), b = cam.project([tx + d[0] * TICK, 0, lz + d[2] * TICK]);
                return a && b ? Math.hypot((b[0] - a[0]) * A.w, (b[1] - a[1]) * A.h) : 0;
            };
            const ox = [Math.sign(tx), 0, 0], oz = [0, 0, -1];
            return {fz, tx, lz, levelOut: onScreen(ox) >= onScreen(oz) ? ox : oz};
        }

        // The floor's outline, its grid and the scales' ticks, as segments for the renderer (wf3dgl.js, segments): the
        // grid's colour for the frequencies' lines, the frame's for the rest; the scales on the edges E gives.
        function perspectiveSegments(ax, sc, f, E) {
            const T = perspectiveTicks(ax, sc, f), {tx, lz, levelOut: L} = E, boxH = f.boxH;
            const grid = SgramGl.rgba(cssVar("--grid")), edge = SgramGl.rgba(cssVar("--frame"));
            const s = [], corner = [[-0.5, 0, -0.5], [0.5, 0, -0.5], [0.5, 0, 0.5], [-0.5, 0, 0.5]];
            for (const o of T.freq) s.push([[o.x, 0, -0.5], [o.x, 0, 0.5], grid]);
            for (let i = 0; i < 4; i++) s.push([corner[i], corner[(i + 1) % 4], edge]);
            s.push([[tx, 0, lz], [tx, boxH, lz], edge]);
            for (const o of T.level) s.push([[tx, o.y, lz], [tx + L[0] * TICK, o.y, lz + L[2] * TICK], edge]);
            for (const o of T.time) s.push([[tx, 0, o.z], [tx + Math.sign(tx) * TICK, 0, o.z], edge]);
            return s;
        }

        // The perspective view's labels at the projected places of their ticks (the user's choice), on the edges
        // perspectiveEdges gives: each a few pixels off its edge on the screen, on the side away from the box's
        // middle, and left out where it would overlap a label placed before it, of any scale. The units come first
        // and always show: the frequency axis's at its high end, the level scale's over its vertical, the depth's on
        // the first depth label placed; then the frequencies, the depth's labels and the levels, so that the first
        // depth label keeps the corner where the level scale stands. A level or a depth label within 16 px of the one
        // before is left out, and a label whose place lies behind the camera or outside the plot.
        function perspectiveLabels(ax, sc, f) {
            if (!persp) return;
            const {cam, A, E} = persp, boxH = f.boxH, T = perspectiveTicks(ax, sc, f), {fz, tx, lz, levelOut: L} = E;
            const proj = q => {  // a point of the box in the plot's CSS px, or null behind the camera
                const fr = cam.project(q);
                return fr ? [A.l + fr[0] * A.w, A.t + fr[1] * A.h] : null;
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
            // a label d px from q along n, aligned to lie on that side; false where it would overlap one placed
            // (unless force)
            const boxes = [];
            const put = (text, q, n, d, align = null, base = null, force = false) => {
                const across = Math.abs(n[0]) > Math.abs(n[1]);
                align = align || (across ? (n[0] < 0 ? "right" : "left") : "center");
                base = base || (across ? "middle" : (n[1] > 0 ? "top" : "bottom"));
                const x = q[0] + n[0] * d, y = q[1] + n[1] * d, w = width(text), h = 12;
                const x0 = align === "right" ? x - w : align === "center" ? x - w / 2 : x;
                const y0 = base === "middle" ? y - h / 2 : base === "bottom" ? y - h : y;
                if (!force && boxes.some(b => x0 < b[2] + 4 && x0 + w > b[0] - 4 && y0 < b[3] && y0 + h > b[1]))
                    return false;
                boxes.push([x0, y0, x0 + w, y0 + h]);
                labelAdd(text, x, y, align, base);
                return true;
            };
            const fa = proj([-0.5, 0, fz]), fb = proj([0.5, 0, fz]), c0 = proj([tx, 0, lz]), c1 = proj([tx, boxH, lz]);
            const t0 = proj([tx, 0, -0.5]), t1 = proj([tx, 0, 0.5]);
            const nf = fa && fb ? away(fa, fb) : null, nl = c0 && c1 ? away(c0, c1) : null;
            const nt = t0 && t1 ? away(t0, t1) : null;
            const hi = at([0.5, 0, fz]), top = at([tx, boxH, lz]);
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
            const timeText = (o, first) => o.text + (first && T.timeUnit ? ` ${T.timeUnit}` : "");
            if (nt) along(T.time, o => [tx + Math.sign(tx) * TICK, 0, o.z], timeText, nt);
            if (nl) along(T.level, o => [tx + L[0] * TICK, o.y, lz + L[2] * TICK], o => o.text, nl);
        }

        // ---- the camera and the gimbal button -----------------------------------------------------------------------
        let camera = (() => {
            try {
                const c = opts.cameraKey ? JSON.parse(localStorage.getItem(opts.cameraKey) || "null") : null;
                if (c && typeof c === "object") return clampCamera(c);
            } catch (_) { /* no storage: the start */ }
            return {...CAMERA0};
        })();
        function saveCamera() {
            if (!opts.cameraKey) return;
            try { localStorage.setItem(opts.cameraKey, JSON.stringify(camera)); } catch (_) { /* this page's alone */ }
        }
        function resetCamera() {
            camera = {...CAMERA0};
            saveCamera();
            request();
        }
        // The gimbal button (the user's choice): the camera turns only while it is on, so that a drag or the wheel over
        // the plot does nothing by accident. Angle belongs to the oblique view, the gimbal and Reset view to the
        // perspective view as drawn.
        let gimbal = false, drag = null;
        const turning = () => gimbal && perspectiveOn();
        function showControls() {
            const p = perspectiveOn(), set = (e, v) => { if (e && e.disabled !== v) e.disabled = v; };
            set(opts.angle, p);
            set(opts.gimbal, !p);
            set(opts.reset, !p);
            const cur = drag ? "grabbing" : turning() ? "grab" : "";
            if (P.canvas.style.cursor !== cur) P.canvas.style.cursor = cur;
        }
        if (opts.gimbal) {
            opts.gimbal.addEventListener("click", () => {
                gimbal = !gimbal;
                const b = opts.gimbal;
                if (typeof b.setAttribute === "function") b.setAttribute("aria-pressed", gimbal ? "true" : "false");
                showControls();
            });
        }
        if (opts.reset) opts.reset.addEventListener("click", resetCamera);
        // Dragging turns the camera, 0.4° a pixel across and 0.3° a pixel up and down (down looks more from above); the
        // wheel moves it nearer or further, 10 % a notch; a double click brings back the start.
        const cv = P.canvas;
        cv.addEventListener("pointerdown", e => {
            if (!turning() || e.button !== 0) return;
            drag = {x: e.clientX, y: e.clientY, az: camera.az, el: camera.el, id: e.pointerId};
            if (cv.setPointerCapture) cv.setPointerCapture(e.pointerId);
            if (e.preventDefault) e.preventDefault();
            showControls();
        });
        cv.addEventListener("pointermove", e => {
            if (!drag || e.pointerId !== drag.id) return;
            camera = clampCamera({az: drag.az + 0.4 * (e.clientX - drag.x), el: drag.el + 0.3 * (e.clientY - drag.y),
                                  zoom: camera.zoom});
            request();
        });
        const endDrag = e => {
            if (!drag || (e && e.pointerId !== drag.id)) return;
            if (cv.hasPointerCapture && cv.hasPointerCapture(drag.id)) cv.releasePointerCapture(drag.id);
            drag = null;
            saveCamera();
            showControls();
        };
        cv.addEventListener("pointerup", endDrag);
        cv.addEventListener("pointercancel", endDrag);
        cv.addEventListener("wheel", e => {
            if (!turning()) return;
            if (e.preventDefault) e.preventDefault();
            camera = clampCamera({...camera, zoom: camera.zoom * (e.deltaY > 0 ? 1.1 : 1 / 1.1)});
            saveCamera();
            request();
        }, {passive: false});
        cv.addEventListener("dblclick", () => { if (turning()) resetCamera(); });

        // ---- a frame ---------------------------------------------------------------------------------------------
        function begin() {
            labelsUsed = 0;
            showControls();
        }
        // The stack drawn: by WebGL (in the oblique view the floor recorded under the slices, as the 2D drawing lays
        // it; in the perspective view the floor, its grid and the scales' ticks drawn by the renderer in the box), or
        // as the 2D picture, the plot area's part of it at L in it (Wf3d.geometry) copied into the plot area with the
        // floor under it, so that the frame crops the chart while the picture reaches under the left and lower
        // margins where the page asks for it (plan Section 142.5). False when WebGL's renderer or its ring could not be
        // made: the 2D drawing then follows from the next frame, and this one shows the plot area without its slices
        // (webgl_drawing_review.md, case 3, open for the user's decision).
        function draw(f) {
            const {g, C, sc, L} = f;
            drawnPersp = false;
            if (P.glArea) {
                const r = renderer();
                if (!r) return false;
                const {M, C: CG} = ringColumns(f);
                if (!fill(r, M, CG, f)) return false;
                r.colourMap(L.cmap, COLORMAPS[L.cmap] || COLORMAPS.viridis);
                const avail = Math.max(0, f.slices.length - g.i0);
                const p = {g, sc, L, i0: g.i0, n: g.n, count: f.slices.length, lw: Math.max(1, Math.round(P.dpr)),
                           area0: [P.m.l, P.m.t], dpr: P.dpr, persp: perspectiveChosen()};
                if (p.persp) {
                    const A = P.inner(), cam = Wf3dGl.camera(camera, f.boxH, A.w / Math.max(1, A.h));
                    const E = perspectiveEdges(cam, A);
                    persp = {cam, A, E};
                    Object.assign(p, {places: Math.min(g.n, avail), mvp: cam.mvp, boxH: f.boxH, segLw: P.dpr,
                                      segs: Wf3dGl.segments(perspectiveSegments(C.ax, sc, f, E))});
                } else {
                    Wf3d.drawFloor(P.ctx, P, g, C.ax);  // under the slices: recorded before them
                    // A tall slice can still project into the tile after its baseline has passed the front edge.
                    // Perspective uses the slices drawn alone and has no such continuation of the stack.
                    p.places = Math.min(g.n + Wf3d.spill(g), avail);
                }
                r.draw(p);
                drawnPersp = p.persp;
                if (p.persp) perspectiveLabels(C.ax, sc, f);
                else f.labels(labelContext());
                return true;
            }
            const key = pictureKey(f);
            if (due || key !== pic.key || !pic.pic) {
                pic.repaint(f.slices, g, C, sc, L, key);
                due = false;
            }
            const c = P.ctx;
            Wf3d.drawFloor(c, P, g, C.ax);
            const smooth = c.imageSmoothingEnabled;
            c.imageSmoothingEnabled = false;
            c.drawImage(pic.pic.cv, g.L, 0, g.W, g.H, P.m.l, P.m.t, g.W / g.dpr, g.H / g.dpr);
            c.imageSmoothingEnabled = smooth;
            f.labels(P.actx);  // margins and plot area alike (plan Section 153)
            return true;
        }
        function end() {
            if (P.glArea) P.glArea.flush([P.m.l, P.m.t, P.pw, P.ph]);  // the frame recorded since begin(), by WebGL
            labelsEnd();
        }

        return {
            apply, begin, draw, end, add,
            repaint() { due = true; },
            invalidate() { due = true; gl.key = ""; },
            setActive(on) {
                if (active === !!on) return;
                active = !!on;
                apply();
            },
            mode: () => gl.mode,
            // the perspective view chosen and drawn by WebGL, as the next frame will draw it; and as the last drew it
            perspectiveOn,
            perspectiveDrawn: () => drawnPersp,
            // the perspective view chosen where the 2D canvas draws, which draws it oblique: for the page's message
            perspectiveRefused: () => perspectiveChosen() && !P.glArea,
            // for the checks: the state behind the drawing (the 2D picture to be drawn again at the next frame: due)
            gl, pic,
            get due() { return due; },
            get camera() { return camera; },
            set camera(c) { camera = clampCamera(c); },
            get gimbal() { return gimbal; },
            resetCamera, clampCamera, perspectiveTicks, perspectiveEdges, perspectiveSegments, labelAdd, ringColumns,
        };
    }

    return {create, clampCamera, CAMERA0};
})();
if (typeof module !== "undefined" && module.exports) module.exports = Wf3dView;
