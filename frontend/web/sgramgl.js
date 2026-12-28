// The main page's spectrogram drawn by WebGL2 (framework_plan.md, Section 156.9; the method of maia-sdr's waterfall,
// Section 156.6): the plot area is a canvas of its own with a WebGL2 context, the margins stay 2D canvases (plot.js,
// the tiles of Section 153). The plot area's context that the page draws with is a recorder of the 2D calls it makes
// there, so that app.js draws the grid, the break ticks and the pin mark as before: lines and filled rectangles are
// drawn by WebGL over the picture, and text goes to a 2D canvas laid over the plot area only while there is text (no
// data, held, stale), so that in the usual case nothing is blended over the picture. The cursor's two lines are thin
// elements of the page (the user's choice).
//
// The picture: the levels of the kept rows, reduced to the plot's pixel columns by the page (sgColumns), in a texture
// of F columns by cap rows used as a ring (R16I, codes of 0.01 dB, read with texelFetch; framework_plan.md, Section
// 162). New rows upload together at flush. At each draw
// one rectangle covers the plot area; its fragment shader finds the rows whose centres fall into its pixel row, takes
// the largest level among them (the user's choice; the 2D copy takes the nearest row), and turns it into a colour by
// the page's rule (app.js, sgPaintRow: Top, Bottom and the offset, or the linear scale) and the colour map's 256
// colours, a 256 by 1 texture. A change of the colour scale or the colour map therefore uploads nothing but uniforms
// and that small texture.
//
// The 3D waterfall window draws its slices in the same kind of plot area (wf3dgl.js; Sections 156.11 and 156.12): it
// asks area() for a depth buffer and multisampling, and records its drawing as a custom operation, which runs with the
// WebGL context at its place among the recorded ones.
"use strict";

const SgramGl = (() => {
    // ---- the shaders (GLSL ES 3.00, WebGL2) -------------------------------------------------------------------------
    const QUAD_VS = `#version 300 es
in vec2 p;  // the plot's own CSS pixels
uniform vec2 tile0, tileScale, tileSize;  // the tile's top left (CSS px), device px per CSS px, its size (device px)
void main() {
    vec2 d = (p - tile0) * tileScale;
    gl_Position = vec4(d.x / tileSize.x * 2.0 - 1.0, 1.0 - d.y / tileSize.y * 2.0, 0.0, 1.0);
}`;
    const SOLID_VS = `#version 300 es
in vec2 p;  // the plot's own CSS pixels
in vec4 c;  // the colour, with its opacity
uniform vec2 tile0, tileScale, tileSize;
out vec4 vc;
void main() {
    vec2 d = (p - tile0) * tileScale;
    gl_Position = vec4(d.x / tileSize.x * 2.0 - 1.0, 1.0 - d.y / tileSize.y * 2.0, 0.0, 1.0);
    vc = c;
}`;
    const SOLID_FS = `#version 300 es
precision mediump float;
in vec4 vc;
out vec4 o;
void main() { o = vc; }`;
    // Row j has its centre at age j + 0.5. Solving a0 <= j + 0.5 < a1 gives the two ceil bounds below,
    // with j1 exclusive. Choose the nearest row for an interval with no centre, then clip to count.
    // An empty result after clipping is unfilled history. Keep the loop bound in step with
    // SGRAM_MAX_ROWS in app.js, even when the whole span falls in one device pixel.
    const PICTURE_FS = `#version 300 es
precision highp float;
precision highp int;
uniform highp isampler2D levels;  // R16I: F columns by cap rows of 0.01 dB codes, a ring; slot head - 1 the newest
uniform highp sampler2D lut;      // RGBA8: 256 by 1, the colour map
uniform vec2 tile0, invScale, tileSize;  // invScale: CSS px per device px of the tile (1 / its scale)
uniform vec4 area;                // the plot area: left, top, width, height (CSS px)
uniform vec2 invArea, capPer;     // 1 / (width, height); cap / (width, height): products in place of divisions
uniform int F, cap, head, count;
uniform bool classic, lin;        // time across instead of down; the linear level scale
uniform float bottom, k, kl;      // the colour index: (v - bottom) k, or kl 10^(v / 20) on the linear scale
uniform vec4 plot;                // the plot area's colour where there is no row
out vec4 o;
void main() {
    // the fragment's device pixel from the tile's top left, its centre and its edges in the plot's CSS pixels
    vec2 dev = vec2(gl_FragCoord.x, tileSize.y - gl_FragCoord.y);
    vec2 mid = tile0 + dev * invScale, lo = mid - 0.5 * invScale, hi = mid + 0.5 * invScale;
    float fu, a0, a1;  // the frequency's fraction of the axis; the pixel's extent in rows of age (0 the newest)
    if (!classic) {
        fu = (mid.x - area.x) * invArea.x;
        a0 = (lo.y - area.y) * capPer.y;
        a1 = (hi.y - area.y) * capPer.y;
    } else {
        fu = 1.0 - (mid.y - area.y) * invArea.y;
        a0 = float(cap) - (hi.x - area.x) * capPer.x;
        a1 = float(cap) - (lo.x - area.x) * capPer.x;
    }
    if (fu < 0.0 || fu >= 1.0) { o = plot; return; }
    int col = clamp(int(floor(fu * float(F))), 0, F - 1);
    // the rows whose centres lie in the pixel, or the nearest row where none does (more pixels than rows)
    int j0 = int(ceil(a0 - 0.5)), j1 = int(ceil(a1 - 0.5));
    if (j1 <= j0) { j0 = int(floor(0.5 * (a0 + a1))); j1 = j0 + 1; }
    j0 = max(j0, 0);
    j1 = min(j1, count);
    if (j1 <= j0) { o = plot; return; }
    // the newest of them first, then one slot back at a time with a wrap: no remainder for each read
    int q = -32768;  // the largest code, then its level in dB: codes rise with the level
    int slot = head - 1 - j0;
    if (slot < 0) slot += cap;  // head < cap and j0 < count <= cap: one wrap at most
    for (int i = 0; i < 4096; ++i) {
        if (j0 + i >= j1) break;
        q = max(q, texelFetch(levels, ivec2(col, slot), 0).r);
        slot = slot == 0 ? cap - 1 : slot - 1;
    }
    float v = float(q) * 0.01;
    float idx = lin ? kl * pow(10.0, v / 20.0) : (v - bottom) * k;
    // clamped while a float, then converted: an index beyond the range of int (a linear Top of 1e-9 FS under a level
    // of 0 dBFS gives about 1.8e11) has no defined conversion to int, so that a clamp after it could not be relied on
    // (The OpenGL ES Shading Language 3.00, revision 6, Section 5.4.1, p. 61,
    // https://registry.khronos.org/OpenGL/specs/es/3.0/GLSL_ES_Specification_3.00.pdf; webgl_drawing_review.md,
    // correctness case 1)
    o = texelFetch(lut, ivec2(int(clamp(floor(idx + 0.5), 0.0, 255.0)), 0), 0);
}`;

    // ---- colours ----------------------------------------------------------------------------------------------------
    // A CSS colour as [r, g, b, a] from 0 to 1, read back from a 2D context, which writes any colour it takes as
    // "#rrggbb" or "rgba(r, g, b, a)" (the HTML standard's serialisation of a colour).
    const colourCache = new Map();
    let parser = null;
    function rgba(css) {
        const key = String(css);
        if (colourCache.has(key)) return colourCache.get(key);
        if (!parser) parser = document.createElement("canvas").getContext("2d");
        parser.fillStyle = "#000000";
        parser.fillStyle = key;
        const s = String(parser.fillStyle);
        let c = [0, 0, 0, 1];
        let m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(s);
        if (m) c = [parseInt(m[1], 16) / 255, parseInt(m[2], 16) / 255, parseInt(m[3], 16) / 255, 1];
        else if ((m = /^rgba?\(([^)]*)\)/.exec(s))) {
            const p = m[1].split(/[\s,/]+/).filter(Boolean).map(Number);
            c = [p[0] / 255, p[1] / 255, p[2] / 255, p.length > 3 ? p[3] : 1];
        }
        colourCache.set(key, c);
        return c;
    }

    // ---- whether WebGL2 can draw here -------------------------------------------------------------------------------
    // Automatic sets failIfMajorPerformanceCaveat. The browser judges the caveat, so this probe reports a
    // texture dimension limit (or 0 on failure) without identifying the underlying hardware. Release the probe
    // context immediately, since the plot needs a context on its own tile.
    function available(caveat) {
        if (typeof WebGL2RenderingContext === "undefined" || typeof document === "undefined") return 0;
        try {
            const gl = document.createElement("canvas").getContext("webgl2", {failIfMajorPerformanceCaveat: caveat});
            if (!(gl instanceof WebGL2RenderingContext)) return 0;
            const max = gl.getParameter(gl.MAX_TEXTURE_SIZE) || 0;
            const lose = gl.getExtension("WEBGL_lose_context");
            if (lose) lose.loseContext();
            return max;
        } catch (_) {
            return 0;
        }
    }

    function program(gl, vs, fs) {
        const make = (type, src) => {
            const s = gl.createShader(type);
            gl.shaderSource(s, src);
            gl.compileShader(s);
            if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s) || "shader");
            return s;
        };
        const p = gl.createProgram();
        gl.attachShader(p, make(gl.VERTEX_SHADER, vs));
        gl.attachShader(p, make(gl.FRAGMENT_SHADER, fs));
        gl.linkProgram(p);
        if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p) || "program");
        const u = {};
        const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
        for (let i = 0; i < n; i++) {
            const name = gl.getActiveUniform(p, i).name;
            u[name] = gl.getUniformLocation(p, name);
        }
        return {p, u, a: gl.getAttribLocation(p, "p"), c: gl.getAttribLocation(p, "c")};
    }

    // ---- the plot area's context ------------------------------------------------------------------------------------
    // area(canvas, opts) makes the WebGL2 context of the plot area's tile and the recorder that stands for its 2D
    // context; null where WebGL2 cannot draw (opts.caveat as available()). opts.lost(): called when the context is
    // lost while the area is in use, so that the page goes back to the 2D drawing; not for the loss that dispose()
    // asks for. opts.depth and opts.antialias ask for a depth buffer and for the context's multisampling (the 3D
    // waterfall's slices, wf3dgl.js).
    function area(cv, opts = {}) {
        let gl = null;
        try {
            gl = cv.getContext("webgl2", {alpha: false, antialias: !!opts.antialias, depth: !!opts.depth,
                                          stencil: false, premultipliedAlpha: true, preserveDrawingBuffer: false,
                                          failIfMajorPerformanceCaveat: !!opts.caveat});
        } catch (_) {
            gl = null;
        }
        if (!gl) return null;
        let solid, picture;
        try {
            solid = program(gl, SOLID_VS, SOLID_FS);
            picture = program(gl, QUAD_VS, PICTURE_FS);
        } catch (e) {
            console.error("spectrogram, WebGL2:", e);
            return null;
        }
        const buf = gl.createBuffer(), quad = gl.createBuffer();
        const levels = gl.createTexture(), lut = gl.createTexture();
        for (const t of [levels, lut]) {
            gl.bindTexture(gl.TEXTURE_2D, t);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        }
        gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
        let texF = 0, texCap = 0;
        // the ring's levels as the page gave them, and the slots given since the last draw: uploaded at the draw, one
        // texSubImage2D for each run of slots (maia-sdr uploads the lines written since the last frame the same way)
        let mirror = null, dirty = null, dirtyList = [];
        const max = gl.getParameter(gl.MAX_TEXTURE_SIZE) || 0;

        // the text over the plot area, and the cursor's two lines: elements next to the tile
        const text = document.createElement("canvas");
        text.className = "plot-tile";
        text.setAttribute("aria-hidden", "true");
        text.hidden = true;
        cv.after(text);
        const tg = text.getContext("2d");
        let prev = text;
        const cursor = ["v", "h"].map(kind => {
            const e = document.createElement("div");
            e.className = "sg-gl-cursor sg-gl-cursor-" + kind;
            e.setAttribute("aria-hidden", "true");
            e.hidden = true;
            prev.after(e);
            prev = e;
            return e;
        });

        // the tile's mapping, from the plot's CSS pixels to its device pixels (plot.js, layoutTiles)
        let sx = 1, sy = 1, x0 = 0, y0 = 0;
        // vn counts floats in vb (x, y, r, g, b, a), while a solid run's first and count are in vertices.
        // All runs share one upload. A picture or custom draw ends the current run so a grid or marker drawn
        // later stays above it, even if the next triangle has the same colour.
        let ops = [], vb = new Float32Array(6 * 1024), vn = 0;
        // the last frame's list, which repaint() draws again: its solid vertices stay in the buffer until the next
        // frame's flush uploads others (draw skips the upload with vn 0)
        let last = null;
        let textUsed = false, cursorAt = null, lost = false, disposed = false;
        // the 2D state the page sets; dash holds the pattern's positive lengths, read once when it is set
        const st = {fillStyle: "#000", strokeStyle: "#000", lineWidth: 1, font: "10px sans-serif", textAlign: "start",
                    textBaseline: "alphabetic", globalAlpha: 1, imageSmoothingEnabled: true, dash: []};
        const KEYS = Object.keys(st);
        const stack = [];
        // the path: its points' x and y and where each subpath starts, arrays kept from draw to draw (B of Section
        // 156.16: nothing made for each point or segment)
        const px = [], py = [], sub = [];
        let pn = 0, sn = 0;

        // dispose() loses the context on purpose, and the browser fires its event later, in a task of its own, when a
        // new area may already draw in this one's place: that loss is not the page's (webgl_drawing_review.md,
        // correctness case 2)
        cv.addEventListener("webglcontextlost", e => {
            e.preventDefault();
            lost = true;
            if (opts.lost && !disposed) opts.lost();
        });

        function textOn() {
            if (!textUsed) {
                textUsed = true;
                tg.setTransform(1, 0, 0, 1, 0, 0);
                tg.clearRect(0, 0, text.width, text.height);
                tg.setTransform(sx, 0, 0, sy, -x0 * sx, -y0 * sy);
            }
            tg.font = st.font;
            tg.fillStyle = st.fillStyle;
            tg.textAlign = st.textAlign;
            tg.textBaseline = st.textBaseline;
            tg.globalAlpha = st.globalAlpha;
        }

        // A vertex of colour c into the frame's solid triangles; a new run unless the last operation is one.
        function vertex(x, y, c) {
            if (vn + 6 > vb.length) {
                const bigger = new Float32Array(2 * vb.length);
                bigger.set(vb);
                vb = bigger;
            }
            vb[vn] = x; vb[vn + 1] = y; vb[vn + 2] = c[0]; vb[vn + 3] = c[1]; vb[vn + 4] = c[2]; vb[vn + 5] = c[3];
            vn += 6;
            const last = ops[ops.length - 1];
            if (last && last.t === "solid") last.count++;
            else ops.push({t: "solid", first: vn / 6 - 1, count: 1});
        }
        function quadOf(c, x0q, y0q, x1q, y1q, x2q, y2q, x3q, y3q) {  // two triangles: 0 1 2 and 2 1 3
            vertex(x0q, y0q, c); vertex(x1q, y1q, c); vertex(x2q, y2q, c);
            vertex(x2q, y2q, c); vertex(x1q, y1q, c); vertex(x3q, y3q, c);
        }
        // the stretch s0 to s1 along a segment from (ax, ay) in the direction (ux, uy), half its width (nx, ny) across
        function piece(c, ax, ay, ux, uy, nx, ny, s0, s1) {
            const p0x = ax + ux * s0, p0y = ay + uy * s0, p1x = ax + ux * s1, p1y = ay + uy * s1;
            quadOf(c, p0x + nx, p0y + ny, p0x - nx, p0y - ny, p1x + nx, p1y + ny, p1x - nx, p1y - ny);
        }
        // a segment from (ax, ay) to (bx, by), width w (CSS px), as two triangles of colour c; dashed after st.dash
        function segment(c, ax, ay, bx, by, w) {
            const dx = bx - ax, dy = by - ay, len = Math.hypot(dx, dy);
            if (!(len > 0)) return;
            const ux = dx / len, uy = dy / len, nx = -uy * w / 2, ny = ux * w / 2, dash = st.dash;
            if (!dash.length) { piece(c, ax, ay, ux, uy, nx, ny, 0, len); return; }
            let s = 0, i = 0, on = true;
            while (s < len) {
                const e = Math.min(len, s + dash[i % dash.length]);
                if (on) piece(c, ax, ay, ux, uy, nx, ny, s, e);
                s = e; i++; on = !on;
            }
        }
        // a colour with its opacity, kept by its text and the opacity so that a draw makes none
        const colours = new Map();
        const colourOf = (css, alpha) => {
            const key = alpha === 1 ? css : css + "\u0001" + alpha;
            let c = colours.get(key);
            if (!c) {
                const r = rgba(css);
                c = [r[0], r[1], r[2], r[3] * alpha];
                colours.set(key, c);
            }
            return c;
        };
        const lineTo = (x, y) => {
            if (!sn) { sub[0] = 0; sn = 1; }
            px[pn] = x; py[pn] = y; pn++;
        };
        const moveTo = (x, y) => {
            sub[sn++] = pn;
            px[pn] = x; py[pn] = y; pn++;
        };

        // Only the Canvas calls used by these plots are implemented. The tile bounds supply the clip and
        // Plot.begin paints the background. The page must use picture() or custom() for the data, since
        // arbitrary transforms, clearRect and drawImage do nothing here. Text always sits above the GL tile.
        const g = {
            isGl: true,
            canvas: cv,
            webgl: gl,          // the context itself, for a renderer of its own (wf3dgl.js)
            maxTexture: max,    // MAX_TEXTURE_SIZE
            textCanvas: text,  // the 2D canvas over the plot area, shown only while there is text
            get fillStyle() { return st.fillStyle; }, set fillStyle(v) { st.fillStyle = v; },
            get strokeStyle() { return st.strokeStyle; }, set strokeStyle(v) { st.strokeStyle = v; },
            get lineWidth() { return st.lineWidth; }, set lineWidth(v) { st.lineWidth = v; },
            get font() { return st.font; }, set font(v) { st.font = v; },
            get textAlign() { return st.textAlign; }, set textAlign(v) { st.textAlign = v; },
            get textBaseline() { return st.textBaseline; }, set textBaseline(v) { st.textBaseline = v; },
            get globalAlpha() { return st.globalAlpha; }, set globalAlpha(v) { st.globalAlpha = v; },
            get imageSmoothingEnabled() { return st.imageSmoothingEnabled; },
            set imageSmoothingEnabled(v) { st.imageSmoothingEnabled = v; },
            // the tile's mapping as plot.js sets it: (sx, 0, 0, sy, -x0 sx, -y0 sy); the text canvas over it follows
            setTransform(a, b, c, d, e, f) {
                if (b || c || !(a > 0) || !(d > 0)) return;
                sx = a; sy = d; x0 = -e / a; y0 = -f / d;
                const s = text.style, cs = cv.style;
                s.left = cs.left; s.top = cs.top; s.width = cs.width; s.height = cs.height;
                if (text.width !== cv.width) text.width = cv.width;
                if (text.height !== cv.height) text.height = cv.height;
                textUsed = false;
            },
            transform() {},
            save() {  // the state field by field; the dash pattern is replaced, never changed, so it is shared
                const s = {};
                for (const key of KEYS) s[key] = st[key];
                stack.push(s);
            },
            restore() {
                const s = stack.pop();
                if (s) for (const key of KEYS) st[key] = s[key];
            },
            setLineDash(d) { st.dash = Array.isArray(d) ? d.filter(v => v > 0) : []; },
            getLineDash() { return st.dash.slice(); },
            beginPath() { pn = 0; sn = 0; },
            moveTo,
            lineTo,
            rect(x, y, w, h) { moveTo(x, y); lineTo(x + w, y); lineTo(x + w, y + h); lineTo(x, y + h); lineTo(x, y); },
            closePath() {
                if (!sn) return;
                const a = sub[sn - 1];
                if (pn - a > 1) lineTo(px[a], py[a]);
            },
            clip() {},  // the tile is the plot area
            stroke() {
                const c = colourOf(st.strokeStyle, st.globalAlpha), w = st.lineWidth;
                for (let k = 0; k < sn; k++) {
                    const end = k + 1 < sn ? sub[k + 1] : pn;
                    for (let i = sub[k] + 1; i < end; i++) segment(c, px[i - 1], py[i - 1], px[i], py[i], w);
                }
            },
            fillRect(x, y, w, h) {
                quadOf(colourOf(st.fillStyle, st.globalAlpha), x, y, x + w, y, x, y + h, x + w, y + h);
            },
            strokeRect(x, y, w, h) {  // a path of its own; the page's path is left as it was
                const c = colourOf(st.strokeStyle, st.globalAlpha), lw = st.lineWidth;
                segment(c, x, y, x + w, y, lw);
                segment(c, x + w, y, x + w, y + h, lw);
                segment(c, x + w, y + h, x, y + h, lw);
                segment(c, x, y + h, x, y, lw);
            },
            clearRect() {},
            fillText(s, x, y, maxWidth) {
                textOn();
                if (maxWidth === undefined) tg.fillText(s, x, y); else tg.fillText(s, x, y, maxWidth);
            },
            measureText(s) {
                tg.font = st.font;
                return tg.measureText(s);
            },
            drawImage() {},  // the picture is the renderer's (picture())

            // ---- the renderer's own --------------------------------------------------------------------------------
            // Whether textures of F by cap fit (MAX_TEXTURE_SIZE).
            fits(F, cap) { return F > 0 && cap > 0 && F <= max && cap <= max; },
            // The ring of levels made F by cap, emptied, at a new size; at the same size the store keeps what it holds,
            // its slots past the rows in use read by nothing (the shader stops at count), so that anything that comes
            // to read the whole ring must empty it here. Rows go in through rowTarget().
            alloc(F, cap) {
                if (F === texF && cap === texCap) return;
                gl.bindTexture(gl.TEXTURE_2D, levels);
                // 16-bit integer codes of 0.01 dB, the page's own (app.js, SG_DB; framework_plan.md, Section 162, the
                // user's choice): half the memory of 32-bit floats and of each read, exact to the code
                gl.texImage2D(gl.TEXTURE_2D, 0, gl.R16I, F, cap, 0, gl.RED_INTEGER, gl.SHORT, null);
                texF = F;
                texCap = cap;
                mirror = new Int16Array(F * cap);
                dirty = new Uint8Array(cap);
                dirtyList = [];
            },
            // The mirror's place for one row of the ring, to be filled now (E of Section 156.16: the page reduces a row
            // straight into it) and uploaded at the next draw; null where there is none.
            rowTarget(slot) {
                if (lost || !mirror || slot >= texCap) return null;
                if (!dirty[slot]) {
                    dirty[slot] = 1;
                    dirtyList.push(slot);
                }
                return mirror.subarray(slot * texF, (slot + 1) * texF);
            },
            // The colour map's 256 colours (Uint8Array of 4 x 256, RGBA, as app.js's sgLut gives them).
            colourMap(lutData) {
                if (lost) return;
                gl.bindTexture(gl.TEXTURE_2D, lut);
                gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 256, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, lutData);
            },
            // The picture drawn at this point of the frame: {area: [l, t, w, h], head, count, classic, lin, bottom, k,
            // kl}; the plot colour where there is no row.
            picture(p) { ops.push({t: "picture", p}); },
            // A drawing of a renderer's own at this point of the frame: fn(gl, view) with the tile's mapping, view =
            // {x0, y0, sx, sy, width, height} (the plot's CSS px at the tile's top left, device px per CSS px, the
            // tile's size in device px); fn leaves the depth test and blending off.
            custom(fn) { ops.push({t: "custom", fn}); },
            // The cursor's lines at (x, y), plot CSS px; null hides them.
            cursor(x, y) { cursorAt = x === null || x === undefined ? null : [x, y]; },
            // The frame drawn: what was recorded since the last flush, in order; the text canvas shown only with text.
            flush(plotArea) {
                const list = ops;
                last = list;
                ops = [];
                if (!lost && !gl.isContextLost()) {
                    upload();
                    draw(list);
                }
                vn = 0;
                if (text.hidden === textUsed) text.hidden = !textUsed;  // shown only in a frame that drew text
                textUsed = false;  // the next frame starts without text; textOn clears the canvas when it draws again
                placeCursor(plotArea);
            },
            // The last frame drawn again, now: for a copy of the canvas in this task (capture.js; framework_plan.md,
            // Section 170), which preserveDrawingBuffer: false would otherwise find cleared once the frame was shown.
            repaint() {
                if (!lost && !gl.isContextLost() && last) draw(last);
            },
            lost: () => lost,
            dispose() {
                disposed = true;  // the loss asked for below is not passed on (the listener above)
                text.remove();
                for (const e of cursor) e.remove();
                const lose = gl.getExtension("WEBGL_lose_context");
                if (lose) lose.loseContext();
            },
        };

        function placeCursor(A) {
            const on = !!cursorAt && !!A;
            for (const e of cursor) if (e.hidden === on) e.hidden = !on;
            if (!on) return;
            const ox = cv.offsetLeft - x0, oy = cv.offsetTop - y0;  // the plot's CSS pixels in the parent
            const [x, y] = cursorAt, [l, t, w, h] = A;
            const v = cursor[0].style, hz = cursor[1].style;
            v.left = (ox + x) + "px"; v.top = (oy + t) + "px"; v.height = h + "px";
            hz.left = (ox + l) + "px"; hz.top = (oy + y) + "px"; hz.width = w + "px";
        }

        // Dirty entries are physical slots. Multiple writes before flush leave one entry and the last values
        // in mirror. Sorting joins neighbouring slots for texSubImage2D, splitting a wrapped run at row zero.
        function upload() {
            if (!dirtyList.length) return;
            dirtyList.sort((a, b) => a - b);
            gl.bindTexture(gl.TEXTURE_2D, levels);
            let s0 = dirtyList[0], n = 1;
            const send = () => gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, s0, texF, n, gl.RED_INTEGER, gl.SHORT,
                                                mirror.subarray(s0 * texF, (s0 + n) * texF));
            for (let i = 1; i < dirtyList.length; i++) {
                if (dirtyList[i] === s0 + n) { n++; continue; }
                send();
                s0 = dirtyList[i];
                n = 1;
            }
            send();
            for (const s of dirtyList) dirty[s] = 0;
            dirtyList = [];
        }

        // D of Section 156.16: the attributes in vertex array objects made once, and each uniform sent only when its
        // value differs from the one last sent (each call is a command for the GPU process to decode)
        const solidVao = gl.createVertexArray(), quadVao = gl.createVertexArray();
        gl.bindVertexArray(solidVao);
        gl.bindBuffer(gl.ARRAY_BUFFER, buf);
        gl.enableVertexAttribArray(solid.a);
        gl.vertexAttribPointer(solid.a, 2, gl.FLOAT, false, 24, 0);
        gl.enableVertexAttribArray(solid.c);
        gl.vertexAttribPointer(solid.c, 4, gl.FLOAT, false, 24, 8);
        gl.bindVertexArray(quadVao);
        gl.bindBuffer(gl.ARRAY_BUFFER, quad);
        gl.enableVertexAttribArray(picture.a);
        gl.vertexAttribPointer(picture.a, 2, gl.FLOAT, false, 0, 0);
        gl.bindVertexArray(null);
        const sent = new Map();  // uniform location -> the values last sent
        function uni(loc, kind, ...v) {
            if (!loc) return;
            const old = sent.get(loc);
            if (old && old.length === v.length && old.every((x, n) => x === v[n])) return;
            sent.set(loc, v);
            gl[kind](loc, ...v);
        }
        let solidBytes = 0;

        let quadKey = "";
        function draw(list) {
            gl.viewport(0, 0, cv.width, cv.height);
            const W = cv.width, H = cv.height;
            const use = prog => {
                gl.useProgram(prog.p);
                uni(prog.u.tile0, "uniform2f", x0, y0);
                uni(prog.u.tileScale, "uniform2f", sx, sy);
                uni(prog.u.invScale, "uniform2f", 1 / sx, 1 / sy);
                uni(prog.u.tileSize, "uniform2f", W, H);
            };
            if (vn) {  // every solid triangle of the frame in one upload, into the buffer as large as it has been
                gl.bindBuffer(gl.ARRAY_BUFFER, buf);
                if (4 * vn > solidBytes) {
                    solidBytes = 4 * vb.length;
                    gl.bufferData(gl.ARRAY_BUFFER, solidBytes, gl.STREAM_DRAW);
                }
                gl.bufferSubData(gl.ARRAY_BUFFER, 0, vb, 0, vn);
            }
            for (const op of list) {
                if (op.t === "custom") {
                    // The waterfall owns its programs and vertex arrays but shares this context. Restore the
                    // state the subsequent 2D runs rely on even if the custom draw throws.
                    try {
                        op.fn(gl, {x0, y0, sx, sy, width: W, height: H});
                    } catch (e) {
                        console.error("WebGL2 drawing:", e);
                    }
                    gl.bindVertexArray(null);
                    gl.disable(gl.DEPTH_TEST);
                    gl.disable(gl.BLEND);
                    gl.disable(gl.POLYGON_OFFSET_FILL);
                    gl.depthMask(true);
                    gl.viewport(0, 0, W, H);  // a program's uniforms are its own: what was sent stands
                } else if (op.t === "solid") {
                    gl.enable(gl.BLEND);
                    gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
                    use(solid);
                    gl.bindVertexArray(solidVao);
                    gl.drawArrays(gl.TRIANGLES, op.first, op.count);
                } else if (op.t === "picture") {
                    const p = op.p, [l, t, w, h] = p.area;
                    gl.disable(gl.BLEND);
                    gl.bindVertexArray(quadVao);
                    const key = p.area.join(",");
                    if (key !== quadKey) {  // the plot area's rectangle, made again when it moves
                        gl.bindBuffer(gl.ARRAY_BUFFER, quad);
                        gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([l, t, l + w, t, l, t + h,
                                                                         l, t + h, l + w, t, l + w, t + h]),
                                      gl.STATIC_DRAW);
                        quadKey = key;
                    }
                    use(picture);
                    const u = picture.u;
                    gl.activeTexture(gl.TEXTURE0);
                    gl.bindTexture(gl.TEXTURE_2D, levels);
                    gl.activeTexture(gl.TEXTURE1);
                    gl.bindTexture(gl.TEXTURE_2D, lut);
                    gl.activeTexture(gl.TEXTURE0);
                    uni(u.levels, "uniform1i", 0);
                    uni(u.lut, "uniform1i", 1);
                    uni(u.area, "uniform4f", l, t, w, h);
                    uni(u.invArea, "uniform2f", 1 / w, 1 / h);
                    uni(u.capPer, "uniform2f", texCap / w, texCap / h);
                    uni(u.F, "uniform1i", texF);
                    uni(u.cap, "uniform1i", texCap);
                    uni(u.head, "uniform1i", p.head);
                    uni(u.count, "uniform1i", p.count);
                    uni(u.classic, "uniform1i", p.classic ? 1 : 0);
                    uni(u.lin, "uniform1i", p.lin ? 1 : 0);
                    uni(u.bottom, "uniform1f", p.bottom);
                    uni(u.k, "uniform1f", p.k);
                    uni(u.kl, "uniform1f", p.kl);
                    const pc = rgba(p.plot);
                    uni(u.plot, "uniform4f", pc[0], pc[1], pc[2], 1);
                    gl.drawArrays(gl.TRIANGLES, 0, 6);
                }
            }
            gl.bindVertexArray(null);
        }
        return g;
    }

    return {available, area, rgba};
})();
