"use strict";
// The 3D waterfall's slices drawn by WebGL2 (framework_plan.md, Sections 156.2, 156.11 and 156.12; interfaces.md,
// Section 35.4), in a plot area that sgramgl.js's area() made with a depth buffer and multisampling; the page records
// the drawing as one of the area's custom operations, so that it lies over the plot area's fill and the oblique view's
// floor and under the text and marks recorded after it.
//
// The levels: each slice's levels reduced to M columns by the page (Wf3d.columns, Wf3d.levels), in dBFS before the
// offset, in a texture of M + 1 columns by cap rows used as a ring (R32F, read with texelFetch); column M holds 1 for a
// slice that follows a break. A slice is pushed when it comes and uploaded at the next draw, one texSubImage2D for each
// run of rows. The shaders turn a level into a height by the scale (Wf3d.heights: Top, Bottom, the floor, the offset
// and the linear rule of Eq. 301 as uniforms), so that a change of the scale uploads nothing.
//
// The slices: one strip of 2 (M + 2) vertices for the fills and, for the lines, M - 1 strips of 4 vertices, one a
// segment, parted by the primitive restart index (drawElementsInstanced; G of Section 156.16, four vertices and eight
// level reads per segment for the same two triangles). Each vertex also reads the slice's break flag. Instances run
// from the front of the stack to the back with a depth test. A depth bias on the fills keeps a slice's own line on
// top of it. The oblique view follows Wf3d.geometry and Wf3d.drawSlice in whole device pixels of the plot area.
// The perspective view projects a square floor through the camera matrix. Both views build triangles from
// the projected endpoints to match the 2D stroke width on screen. The channel colour or a 256-entry map of
// normalised height supplies the line colour. A break selects the marker colour. The fills mix 15% of a solid
// colour or 40% of the mapped colour into the background. In Lines mode a background-coloured fill still writes
// depth to hide distant lines. A separate program draws the perspective floor, grid and ticks.
const Wf3dGl = (() => {
    // k is the place counted from the back, i0 + k the age in the ring. Use places for the number submitted
    // and n for the geometry so a partly filled stack stays anchored at the back. In oblique view increasing
    // k decreases depth. In perspective the camera matrix determines which slice is nearer.
    //
    // For a perspective line, form its normal after dividing by w and scaling to pixels. An offset of d pixels
    // is 2*d/tileSize in normalised coordinates. Multiply by the endpoint's own w to add it in clip space
    // without changing its depth or letting the stroke narrow with distance.
    const SLICE_VS = `#version 300 es
precision highp float;
precision highp int;
uniform highp sampler2D levels;  // R32F, M + 1 columns by cap rows, a ring; column M the break flag
uniform int M, cap, head, i0, count, places, n, mode;  // head: the ring's next row (modulo cap)
uniform bool persp;
uniform float dxs, dys, y0, hs, lw;      // the oblique view (Wf3d.geometry), device px; lw the line's width
uniform vec2 area0, cssPerDev;           // the plot area's top left (plot CSS px); CSS px per device px of the plot
uniform vec2 tile0, tileScale, tileSize; // the tile: its top left (CSS px), device px per CSS px, its size
uniform mat4 mvp;                        // the perspective view: world to clip
uniform float boxH;                      // the perspective view: the box's height (the floor 1 wide)
uniform float uTop, uBottom, uOff, uFloor, uRel;
uniform bool hasFloor, lin;
out float share;
flat out int brk;

float h01(float v) {  // Wf3d.heights: 0 at the baseline, 1 at the full height
    if (v < -1.0e29) return 0.0;  // no level (the page writes -1e30)
    v += uOff;
    if (hasFloor && v < uFloor) return 0.0;
    float s = lin ? (pow(10.0, (v - uTop) / 20.0) - uRel) / (1.0 - uRel) : (v - uBottom) / (uTop - uBottom);
    return clamp(s, 0.0, 1.0);
}
vec4 obliqueClip(vec2 dev, float z) {  // device px of the plot area to the tile's clip space
    vec2 d = (area0 + dev * cssPerDev - tile0) * tileScale;
    return vec4(d.x / tileSize.x * 2.0 - 1.0, 1.0 - d.y / tileSize.y * 2.0, z, 1.0);
}
void main() {
    int k = places - 1 - gl_InstanceID;  // the front first
    int i = i0 + k;
    if (i >= count || k < 0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); share = 0.0; brk = 0; return; }
    int slot = head - 1 - i;  // head: the newest row + 1, modulo cap; i < count <= cap, so one wrap at most
    if (slot < 0) slot += cap;
    brk = texelFetch(levels, ivec2(M, slot), 0).r > 0.5 ? 1 : 0;
    float zDepth = 1.0 - 2.0 * float(k + 1) / float(places + 1);  // the oblique view: the front nearest
    float zk = n > 1 ? -0.5 + float(k) / float(n - 1) : 0.0;     // the perspective view: the back at -0.5
    float xo = float(n - 1 - k) * dxs, yb = y0 + float(k) * dys;
    if (mode == 0) {  // the fill: a strip from the curve down to the baseline, its two ends at the baseline
        int j = gl_VertexID >> 1, side = gl_VertexID & 1;
        int c = clamp(j - 1, 0, M - 1);
        bool low = side == 1 || j == 0 || j == M + 1;
        float h = low ? 0.0 : h01(texelFetch(levels, ivec2(c, slot), 0).r);
        share = h;
        if (persp) {
            float u = j == 0 ? 0.0 : (j == M + 1 ? 1.0 : (float(c) + 0.5) / float(M));
            gl_Position = mvp * vec4(u - 0.5, h * boxH, zk, 1.0);
        } else {
            float x = xo + (j == 0 ? 0.0 : (j == M + 1 ? float(M) : float(c) + 0.5));
            gl_Position = obliqueClip(vec2(x, low ? yb + 0.5 : yb - h * hs), zDepth);
        }
        return;
    }
    // the line: segment s between columns s and s + 1, a strip of four vertices (index 4 s + q, q from 0 to 3), corner
    // q: (end, side) = (0,-) (0,+) (1,-) (1,+), whose two triangles are the ones six vertices made before; an end
    // inside the curve reaches half the width further along the segment, so that the joins close
    int s = gl_VertexID >> 2, q = gl_VertexID & 3;
    int e = q >> 1;
    float sd = (q & 1) == 1 ? 1.0 : -1.0;
    float h0 = h01(texelFetch(levels, ivec2(s, slot), 0).r), h1 = h01(texelFetch(levels, ivec2(s + 1, slot), 0).r);
    share = e == 0 ? h0 : h1;
    bool inner = e == 0 ? s > 0 : s < M - 2;
    if (persp) {
        vec4 a = mvp * vec4((float(s) + 0.5) / float(M) - 0.5, h0 * boxH, zk, 1.0);
        vec4 b = mvp * vec4((float(s) + 1.5) / float(M) - 0.5, h1 * boxH, zk, 1.0);
        if (a.w <= 0.0 || b.w <= 0.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
        vec2 sa = (a.xy / a.w * 0.5 + 0.5) * tileSize, sb = (b.xy / b.w * 0.5 + 0.5) * tileSize;
        vec2 d = sb - sa;
        float len = length(d);
        vec2 dir = len > 1.0e-6 ? d / len : vec2(1.0, 0.0), nrm = vec2(-dir.y, dir.x);
        vec2 off = nrm * sd * lw * 0.5 + (inner ? (e == 0 ? -dir : dir) * lw * 0.5 : vec2(0.0));
        vec4 p = e == 0 ? a : b;
        gl_Position = vec4(p.xy + off / tileSize * 2.0 * p.w, p.z, p.w);
    } else {
        vec2 pa = vec2(xo + float(s) + 0.5, yb - h0 * hs), pb = vec2(xo + float(s) + 1.5, yb - h1 * hs);
        vec2 d = pb - pa;
        float len = length(d);
        vec2 dir = len > 1.0e-6 ? d / len : vec2(1.0, 0.0), nrm = vec2(-dir.y, dir.x);
        vec2 p = (e == 0 ? pa : pb) + nrm * sd * lw * 0.5 + (inner ? (e == 0 ? -dir : dir) * lw * 0.5 : vec2(0.0));
        gl_Position = obliqueClip(p, zDepth);
    }
}`;
    const SLICE_FS = `#version 300 es
precision mediump float;
precision mediump int;
in float share;
flat in int brk;
uniform highp int mode;           // 0 the fill, 1 the line (highp, as the vertex shader declares it)
uniform bool byLevel, linesLook;  // Colouring By level; Draw Lines, hidden parts removed
uniform vec3 bg, lineRgb, markerRgb;
uniform mediump sampler2D lut;    // RGBA8, 256 by 1: the colour map
out vec4 o;
vec3 mapAt(float t) { return texelFetch(lut, ivec2(clamp(int(floor(t * 255.0 + 0.5)), 0, 255), 0), 0).rgb; }
void main() {
    vec3 c;
    float t = clamp(share, 0.0, 1.0);
    if (mode == 0) {
        if (linesLook) c = bg;
        else if (brk == 1) c = mix(bg, markerRgb, 0.15);
        else if (!byLevel) c = mix(bg, lineRgb, 0.15);
        else c = mix(bg, mapAt(t), 0.4);
    } else {
        if (brk == 1) c = markerRgb;
        else if (!byLevel) c = lineRgb;
        else c = mapAt(t);
    }
    o = vec4(c, 1.0);
}`;
    // The perspective view's floor, grid and ticks: segments a-b of width lw (device px) on the screen, each as two
    // triangles; t: 0 at a, 1 at b; sd the side.
    const SEG_VS = `#version 300 es
precision highp float;
in vec3 a;
in vec3 b;
in vec2 ts;  // t, side
in vec4 col;
uniform mat4 mvp;
uniform vec2 tileSize;
uniform float lw;
out vec4 vc;
void main() {
    vec4 ca = mvp * vec4(a, 1.0), cb = mvp * vec4(b, 1.0);
    vc = col;
    if (ca.w <= 0.0 || cb.w <= 0.0) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
    vec2 sa = (ca.xy / ca.w * 0.5 + 0.5) * tileSize, sb = (cb.xy / cb.w * 0.5 + 0.5) * tileSize;
    vec2 d = sb - sa;
    float len = length(d);
    vec2 dir = len > 1.0e-6 ? d / len : vec2(1.0, 0.0), nrm = vec2(-dir.y, dir.x);
    vec4 p = ts.x < 0.5 ? ca : cb;
    gl_Position = vec4(p.xy + nrm * ts.y * lw * 0.5 / tileSize * 2.0 * p.w, p.z, p.w);
}`;
    const SEG_FS = `#version 300 es
precision mediump float;
in vec4 vc;
out vec4 o;
void main() { o = vc; }`;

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
        const count = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
        for (let i = 0; i < count; i++) {
            const name = gl.getActiveUniform(p, i).name;
            u[name] = gl.getUniformLocation(p, name);
        }
        return {p, u};
    }

    // ---- the perspective view's camera (framework_plan.md, Section 156.12) ------------------------------------------
    // The box: the floor from -0.5 to 0.5 across (x, the frequency axis) and in depth (z, the back at -0.5), the height
    // boxH up (y). The camera looks at the box's centre from a turn az (degrees, positive to the left of the front) and
    // an elevation el (degrees above the floor). The vertical field of view is fixed at 35°. Fit the bounding
    // sphere in the narrower of the two fields. At zoom 1 a ray tangent to the sphere makes a right triangle
    // with sin(half the narrower angle) = R / dist. Matrices are column-major, as WebGL takes them.
    const FOV = 35 * Math.PI / 180;
    function camera(state, boxH, aspect) {
        const az = state.az * Math.PI / 180, el = state.el * Math.PI / 180;
        const R = Math.sqrt(0.5 + boxH * boxH / 4), target = [0, boxH / 2, 0];
        const hfov = 2 * Math.atan(Math.tan(FOV / 2) * aspect);
        const dist = R / Math.sin(Math.min(FOV, hfov) / 2) * state.zoom;
        const eye = [target[0] - dist * Math.sin(az) * Math.cos(el), target[1] + dist * Math.sin(el),
                     target[2] + dist * Math.cos(az) * Math.cos(el)];
        const near = Math.max(0.01, dist - 2 * R), far = dist + 2 * R;
        const mvp = mul(perspective(FOV, aspect, near, far), lookAt(eye, target, [0, 1, 0]));
        // a world point to the plot area's fractions (0 to 1 from the left and from the top), or null behind the camera
        const project = p => {
            const x = mvp[0] * p[0] + mvp[4] * p[1] + mvp[8] * p[2] + mvp[12];
            const y = mvp[1] * p[0] + mvp[5] * p[1] + mvp[9] * p[2] + mvp[13];
            const w = mvp[3] * p[0] + mvp[7] * p[1] + mvp[11] * p[2] + mvp[15];
            return w > 1e-9 ? [0.5 + 0.5 * x / w, 0.5 - 0.5 * y / w] : null;
        };
        return {mvp: new Float32Array(mvp), project, eye, dist};
    }
    function perspective(fovy, aspect, near, far) {
        const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
        return [f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0];
    }
    function lookAt(eye, target, up) {
        const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
        const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
        const unit = a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
        const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
        const z = unit(sub(eye, target)), x = unit(cross(up, z)), y = cross(z, x);
        return [x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0,
                -dot(x, eye), -dot(y, eye), -dot(z, eye), 1];
    }
    function mul(a, b) {
        const o = new Array(16);
        for (let c = 0; c < 4; c++) {
            for (let r = 0; r < 4; r++) {
                let s = 0;
                for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
                o[c * 4 + r] = s;
            }
        }
        return o;
    }

    // Segments for the perspective view: [a, b, colour as [r, g, b, alpha] from 0 to 1], as the vertices SEG_VS takes:
    // six a segment, each a (3), b (3), t and side (2), colour (4).
    function segments(list) {
        const v = new Float32Array(list.length * 6 * 12);
        let o = 0;
        const corner = [[0, -1], [0, 1], [1, -1], [1, -1], [0, 1], [1, 1]];
        for (const [a, b, c] of list) {
            for (const [t, sd] of corner) {
                v.set(a, o); v.set(b, o + 3); v[o + 6] = t; v[o + 7] = sd; v.set(c, o + 8);
                o += 12;
            }
        }
        return {data: v, count: list.length * 6};
    }

    // ---- the renderer -----------------------------------------------------------------------------------------------
    // renderer(area): for the area's WebGL2 context; throws where its programs cannot be made. fits(M, cap) says
    // whether textures of M + 1 by cap fit; alloc(M, cap) makes the ring empty at that size; push(levels, brk) puts a
    // slice's M levels (Float32Array, dBFS before the offset, -1e30 where none) into the ring's next row, the newest;
    // colourMap(name) the colour map's 256 colours (colormaps.js); draw(p) records the drawing as the area's custom
    // operation; dispose() lets the programs and textures go.
    function renderer(area) {
        const gl = area.webgl;
        const slice = program(gl, SLICE_VS, SLICE_FS), seg = program(gl, SEG_VS, SEG_FS);
        const levels = gl.createTexture(), lut = gl.createTexture();
        for (const t of [levels, lut]) {
            gl.bindTexture(gl.TEXTURE_2D, t);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
            gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        }
        const empty = gl.createVertexArray();  // the slices take no attributes: gl_VertexID and gl_InstanceID
        // the lines' indices, 4 s to 4 s + 3 for segment s and the restart index between segments (WebGL2 restarts a
        // strip at the type's largest value), in a vertex array of their own; made again when M changes
        const lineVao = gl.createVertexArray(), lineIdx = gl.createBuffer();
        let lineCount = 0;
        function lineIndices(m) {
            const n = Math.max(0, m - 1), ix = new Uint32Array(Math.max(0, 5 * n - 1));
            for (let s = 0, o = 0; s < n; s++) {
                if (s) ix[o++] = 0xFFFFFFFF;
                ix[o++] = 4 * s; ix[o++] = 4 * s + 1; ix[o++] = 4 * s + 2; ix[o++] = 4 * s + 3;
            }
            gl.bindVertexArray(lineVao);
            gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, lineIdx);
            gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, ix, gl.STATIC_DRAW);
            gl.bindVertexArray(null);
            lineCount = ix.length;
        }
        const segVao = gl.createVertexArray(), segBuf = gl.createBuffer();
        gl.bindVertexArray(segVao);
        gl.bindBuffer(gl.ARRAY_BUFFER, segBuf);
        const attr = (name, size, offset) => {
            const loc = gl.getAttribLocation(seg.p, name);
            gl.enableVertexAttribArray(loc);
            gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 48, offset);
        };
        attr("a", 3, 0); attr("b", 3, 12); attr("ts", 2, 24); attr("col", 4, 32);
        gl.bindVertexArray(null);
        let M = 0, cap = 0, head = 0, count = 0, mirror = null, dirty = null, dirtyList = [], lutName = "";

        // push writes M levels and their break flag together. Send each dirty slot once even if the ring
        // wrapped several times while waiting for a frame. The shader reads ages relative to the final head.
        function upload() {
            if (!dirtyList.length) return;
            dirtyList.sort((a, b) => a - b);
            gl.bindTexture(gl.TEXTURE_2D, levels);
            gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
            const W = M + 1;
            let s0 = dirtyList[0], k = 1;
            const send = () => gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, s0, W, k, gl.RED, gl.FLOAT,
                                                mirror.subarray(s0 * W, (s0 + k) * W));
            for (let i = 1; i < dirtyList.length; i++) {
                if (dirtyList[i] === s0 + k) { k++; continue; }
                send();
                s0 = dirtyList[i];
                k = 1;
            }
            send();
            for (const s of dirtyList) dirty[s] = 0;
            dirtyList = [];
        }

        function render(view, p) {
            if (!(M > 0 && cap > 0)) return;
            upload();
            gl.viewport(0, 0, view.width, view.height);
            gl.enable(gl.DEPTH_TEST);
            gl.depthFunc(gl.LESS);
            gl.depthMask(true);
            gl.clear(gl.DEPTH_BUFFER_BIT);
            gl.disable(gl.BLEND);
            gl.useProgram(slice.p);
            gl.bindVertexArray(empty);
            const u = slice.u, sc = p.sc, L = p.L, g = p.g;
            gl.activeTexture(gl.TEXTURE0);
            gl.bindTexture(gl.TEXTURE_2D, levels);
            gl.uniform1i(u.levels, 0);
            gl.activeTexture(gl.TEXTURE1);
            gl.bindTexture(gl.TEXTURE_2D, lut);
            gl.uniform1i(u.lut, 1);
            gl.activeTexture(gl.TEXTURE0);
            gl.uniform1i(u.M, M);
            gl.uniform1i(u.cap, cap);
            gl.uniform1i(u.head, head % cap);
            gl.uniform1i(u.i0, p.i0);
            gl.uniform1i(u.count, Math.min(p.count, count));
            gl.uniform1i(u.places, p.places);
            gl.uniform1i(u.n, p.n);
            gl.uniform1i(u.persp, p.persp ? 1 : 0);
            gl.uniform1f(u.dxs, g.dx);
            gl.uniform1f(u.dys, g.dy);
            gl.uniform1f(u.y0, g.y0);
            gl.uniform1f(u.hs, g.hs);
            gl.uniform1f(u.lw, p.lw);
            gl.uniform2f(u.area0, p.area0[0], p.area0[1]);
            gl.uniform2f(u.cssPerDev, 1 / p.dpr, 1 / p.dpr);
            gl.uniform2f(u.tile0, view.x0, view.y0);
            gl.uniform2f(u.tileScale, view.sx, view.sy);
            gl.uniform2f(u.tileSize, view.width, view.height);
            if (p.persp) {
                gl.uniformMatrix4fv(u.mvp, false, p.mvp);
                gl.uniform1f(u.boxH, p.boxH);
            }
            gl.uniform1f(u.uTop, sc.top);
            gl.uniform1f(u.uBottom, sc.bottom);
            gl.uniform1f(u.uOff, sc.off);
            gl.uniform1i(u.hasFloor, sc.floor === null ? 0 : 1);
            gl.uniform1f(u.uFloor, sc.floor === null ? 0 : sc.floor);
            gl.uniform1i(u.lin, sc.lin ? 1 : 0);
            gl.uniform1f(u.uRel, sc.rel || 0);
            gl.uniform1i(u.byLevel, L.colour === "map" ? 1 : 0);
            gl.uniform1i(u.linesLook, L.draw === "lines" ? 1 : 0);
            const c3 = (loc, rgb) => gl.uniform3f(loc, rgb[0] / 255, rgb[1] / 255, rgb[2] / 255);
            c3(u.bg, L.bg);
            c3(u.lineRgb, L.lineRgb);
            c3(u.markerRgb, L.markerRgb);
            // the fills, pushed back so that each slice's own line stays on top, then the lines. One unit of the depth
            // buffer was too little: the depth interpolated at a sample rounds by a few units, and a slice's line lost
            // samples to its own fill along whole stretches (a pale line in the render check's oblique picture).
            // The 64 units are the constant part of the bias. Oblique fills have constant depth, spaced by
            // 1 / (places + 1) in window depth. In perspective the factor of 1 also adds a slope-dependent term.
            gl.enable(gl.POLYGON_OFFSET_FILL);
            gl.polygonOffset(1, 64);
            gl.uniform1i(u.mode, 0);
            gl.drawArraysInstanced(gl.TRIANGLE_STRIP, 0, 2 * (M + 2), p.places);
            gl.disable(gl.POLYGON_OFFSET_FILL);
            if (M > 1 && lineCount) {
                gl.uniform1i(u.mode, 1);
                gl.bindVertexArray(lineVao);
                gl.drawElementsInstanced(gl.TRIANGLE_STRIP, lineCount, gl.UNSIGNED_INT, 0, p.places);
                gl.bindVertexArray(empty);
            }
            // Draw the perspective grid last. LEQUAL lets it meet the floor at equal depth, while nearer slices
            // hide it. Blend its colours without writing depth so one grid segment cannot mask the next.
            if (p.persp && p.segs && p.segs.count) {
                gl.useProgram(seg.p);
                gl.bindVertexArray(segVao);
                gl.bindBuffer(gl.ARRAY_BUFFER, segBuf);
                gl.bufferData(gl.ARRAY_BUFFER, p.segs.data, gl.STREAM_DRAW);
                gl.uniformMatrix4fv(seg.u.mvp, false, p.mvp);
                gl.uniform2f(seg.u.tileSize, view.width, view.height);
                gl.uniform1f(seg.u.lw, p.segLw);
                gl.enable(gl.BLEND);
                gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
                gl.depthFunc(gl.LEQUAL);
                gl.depthMask(false);
                gl.drawArrays(gl.TRIANGLES, 0, p.segs.count);
            }
            gl.bindVertexArray(null);
            gl.depthMask(true);
            gl.disable(gl.DEPTH_TEST);
            gl.disable(gl.BLEND);
        }

        return {
            area,
            fits: (m, c) => m + 1 <= area.maxTexture && c <= area.maxTexture && m > 0 && c > 0,
            alloc(m, c) {
                M = m;
                cap = c;
                head = 0;
                count = 0;
                gl.bindTexture(gl.TEXTURE_2D, levels);
                gl.texImage2D(gl.TEXTURE_2D, 0, gl.R32F, M + 1, cap, 0, gl.RED, gl.FLOAT, null);
                mirror = new Float32Array((M + 1) * cap);
                dirty = new Uint8Array(cap);
                dirtyList = [];
                lineIndices(M);
            },
            push(lv, brk) {
                if (!cap) return;
                const slot = head % cap, W = M + 1;
                mirror.set(lv.subarray(0, M), slot * W);
                mirror[slot * W + M] = brk ? 1 : 0;
                if (!dirty[slot]) { dirty[slot] = 1; dirtyList.push(slot); }
                head++;
                count = Math.min(count + 1, cap);
            },
            colourMap(name, rows) {
                if (name === lutName || !rows) return;
                const d = new Uint8Array(4 * 256);
                for (let i = 0; i < 256; i++) {
                    const e = rows[i];
                    d[4 * i] = Math.round(255 * e[0]); d[4 * i + 1] = Math.round(255 * e[1]);
                    d[4 * i + 2] = Math.round(255 * e[2]); d[4 * i + 3] = 255;
                }
                gl.bindTexture(gl.TEXTURE_2D, lut);
                gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 256, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, d);
                lutName = name;
            },
            draw(p) { area.custom((_, view) => render(view, p)); },
            dispose() {
                try {
                    gl.deleteTexture(levels); gl.deleteTexture(lut); gl.deleteBuffer(segBuf);
                    gl.deleteVertexArray(segVao); gl.deleteVertexArray(empty);
                    gl.deleteBuffer(lineIdx); gl.deleteVertexArray(lineVao);
                    gl.deleteProgram(slice.p); gl.deleteProgram(seg.p);
                } catch (_) { /* a lost context */ }
            },
        };
    }

    return {renderer, camera, segments, FOV};
})();
