// Drawing shared by the two pages (index.html with app.js, generator.html with generator.js): a plot area on a canvas
// with its grid, frame and labels, the axis helpers, and the paths of a scope trace and of a spectrum row. Colours are
// read from the CSS variables of style.css and theme.css (notes/framework/interfaces.md, Section 9).
"use strict";

// The theme's colours, read once each: getComputedStyle on every use would make the browser recompute styles in the
// middle of drawing whenever the page had just changed (a readout written, a class toggled). The colours are fixed while
// a page is open (style.css, and /theme.css which the gateway writes from the Windows accent when it starts); should
// the system's light or dark setting change, the cache is emptied and the plots drawn again.
const cssCache = new Map();
function cssVar(name) {
    let v = cssCache.get(name);
    if (v === undefined) {
        v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
        cssCache.set(name, v);
    }
    return v;
}
const allPlots = [];
// theme_boot.js raises "scm-theme" whenever the page's theme changes, by the user's choice or by the system's setting
// (framework_plan.md, Section 165.7): the colours are read again and the plots drawn again
if (typeof document !== "undefined" && typeof document.addEventListener === "function")
    document.addEventListener("scm-theme", () => {
        cssCache.clear();
        for (const P of allPlots) P.backdrop = ScmDisplay.backdropOf(P.canvas);
        if (typeof requestDraw === "function") requestDraw();
    });
const TRACES = ["--ch1", "--ch2", "--ch3", "--ch4"];

// The channels a plot shows (frontend/README.md, Display; the Generator page's Preview settings): a tickbox per channel
// in the trace's colour, in the element `<name>-chs`; a channel unticked is not drawn. `store` ({get(key),
// set(key, value)}; none: nothing kept) keeps the choice in the browser under `<name>-hidden`, the channels unticked
// from 0. Until a box is ticked or unticked, with nothing kept, a stream of more than DEFAULT_CHANNELS channels shows
// its first DEFAULT_CHANNELS only, again for each count of channels (framework_plan.md, Section 68): an interface that
// lists loopback or other channels beside its two analog ones starts with those two. A choice made, an empty one
// included (every channel shown), stays, and channels beyond the count it was made for are shown. `word` names the
// plot in the tooltips, `noun` the channel ("channel", "output"); `changed` runs after a tick. One channel: no box.
// build(n, active): with active, the channels from 1 the gateway's list leaves active (framework_plan.md, Section
// 145.11), the boxes and the plot are those channels' only, the default's first DEFAULT_CHANNELS counted among them, and
// an inactive channel's tick stays kept, so that it comes back as it was.
const DEFAULT_CHANNELS = 2;  // the user's choice (framework_plan.md, Section 68)
function channelTicks(name, word, changed, store, noun = "channel") {
    const keep = store || {get: () => null, set() {}};
    const hidden = new Set();
    let built = -1, builtKey = "";
    let act = [], limited = false;  // the channels offered, from 0; limited: by an active list
    let chosen = false;  // a box ticked or unticked, on this page or before the reload (an empty list kept counts)
    // with one channel offered there is no tickbox, so a channel hidden while there were more is shown again
    // without an active list as before (every channel until built, every one with a single channel); with one, the
    // active channels only
    const shows = ch => (limited ? act.includes(ch) && (act.length <= 1 || !hidden.has(ch))
                                 : built <= 1 || !hidden.has(ch));
    function build(n, active) {
        const offered = [];
        for (let ch = 0; ch < n; ch++) if (!Array.isArray(active) || active.includes(ch + 1)) offered.push(ch);
        const key = `${n}|${offered.join(",")}`;
        if (key === builtKey) return;
        builtKey = key;
        act = offered;
        limited = Array.isArray(active);
        if (built < 0) {  // the first time: the channels hidden before the reload
            const kept = keep.get(name + "-hidden");
            chosen = kept !== null && kept !== undefined;
            for (const v of (kept || "").split(",")) if (v !== "" && v >= 0) hidden.add(+v);
        }
        if (!chosen) {  // the default, again for each channel count until a choice is made
            hidden.clear();
            for (let i = DEFAULT_CHANNELS; i < act.length; i++) hidden.add(act[i]);
        }
        built = n;
        const items = [];
        for (const ch of act.length > 1 ? act : []) {  // one channel: nothing to choose
            const cb = document.createElement("input");
            cb.type = "checkbox";
            cb.id = `${name}-ch-${ch}`;
            cb.checked = shows(ch);
            cb.addEventListener("change", () => {
                chosen = true;
                if (cb.checked) hidden.delete(ch); else hidden.add(ch);
                keep.set(name + "-hidden", [...hidden].sort((a, b) => a - b).join(","));
                changed();
            });
            const lab = document.createElement("label");
            lab.title = `Show ${noun} ${ch + 1} in the ${word}`;
            const key = document.createElement("span");
            key.className = "trace-key-" + (ch % TRACES.length + 1);  // the colour of its trace
            key.textContent = String(ch + 1);
            lab.append(cb, key);
            items.push(lab, " ");
        }
        document.getElementById(name + "-chs").replaceChildren(...items);
    }
    return {shows, build};
}
const FONT = '12px "Cascadia Mono", Consolas, monospace';  // values and plot text in a fixed-width font (style.css)

// The centre of a crisp line one CSS pixel wide at v (CSS pixels of a canvas drawn at dpr device pixels to one): a line
// an odd number of device pixels wide on a device pixel's centre, an even number on a pixel's edge, so at most half a
// device pixel from v and no further to one side than to the other (interfaces.md, Section 9.2). Rounding to whole CSS
// pixels and adding a half put a line up to a whole pixel below or right of its value, so that a trace at a grid
// line's value showed beside it.
// The screen's own density, at which a plot's margins are drawn in tiles (display.js; Section 153).
function screenRatio() {
    return typeof ScmDisplay !== "undefined" && typeof ScmDisplay.screenRatio === "function" ? ScmDisplay.screenRatio()
        : (globalThis.devicePixelRatio || 1);
}

function lineAt(v, dpr = 1) {
    const r = dpr > 0 ? dpr : 1, w = Math.max(1, Math.round(r)), d = v * r;
    return (w % 2 ? Math.floor(d) + 0.5 : Math.round(d)) / r;
}

// A grid value within a rounding error of the plot area's edge, on the edge: a step counted from elsewhere (the scope's
// tenths from the trigger time) can end a hair outside it, where lineAt puts the line a whole device pixel beyond the
// edge, outside the plot area (framework_plan.md, Section 152).
function onEdge(v, size) {
    return Math.abs(v) < 1e-6 ? 0 : Math.abs(v - size) < 1e-6 ? size : v;
}

// One drawing context standing for several (a plot's tiles; framework_plan.md, Section 153): a property set or a method
// called on it goes to each in order. Property reads use the first context and calls return the last result.
// Each tile keeps its own transform, so that the same coordinates land in each where they belong, and a tile keeps only
// what falls inside it.
function fanContext(list) {
    return new Proxy({}, {
        get(_, k) {
            const v = list[0][k];
            if (typeof v !== "function") return v;
            return (...a) => {
                let r;
                for (const g of list) r = g[k](...a);
                return r;
            };
        },
        set(_, k, v) {
            for (const g of list) g[k] = v;
            return true;
        },
    });
}

// The margins' tiles drawn only when what is drawn there changes (framework_plan.md, Section 156.17): a stand-in for
// their context that records the properties set and the methods called on it while a plot is drawn, and at the end of
// the task (a microtask queued by the first record) compares the record with the one last drawn. A different record is
// drawn into the tiles (out, a fanContext of the four), in order, as the calls would have been; the same record is not
// drawn again, so that a frame whose margins hold what they held changes only the plot area's canvas, and the browser
// takes no margin canvas again. Methods that answer (measureText, the gradients and patterns, getLineDash) go to the
// first tile at once; a font set is set there too, for measureText. A record with nothing in it (a plot that keeps its
// margins, Section 152) leaves them as they are. reset() makes the next record be drawn, as after the tiles are laid out
// again, which empties them.
const ANSWERING = new Set(["measureText", "createLinearGradient", "createRadialGradient", "createConicGradient",
                           "createPattern", "getLineDash", "getTransform", "isPointInPath", "isPointInStroke"]);
function marginRecorder(out, first) {
    let ops = [], last = null, queued = false;
    const state = new Map();  // the properties set during this record
    // The records keep their arguments by reference. Arrays compare by contents, canvases and gradients by
    // identity. Replace a changed image (as drawColourBar does) or reset the record before drawing it again.
    const same = (a, b) => {
        if (a === b) return true;
        if (!Array.isArray(a) || !Array.isArray(b) || a.length !== b.length) return false;
        for (let i = 0; i < a.length; i++) if (!same(a[i], b[i])) return false;
        return true;
    };
    function finish() {
        queued = false;
        const rec = ops;
        ops = [];
        state.clear();
        if (!rec.length) return;  // nothing drawn into the margins: they stay
        if (last && same(rec, last)) return;  // what they hold already
        for (const op of rec) {
            if (op[0] === 0) out[op[1]] = op[2];
            else out[op[1]](...op[2]);
        }
        last = rec;
    }
    const record = op => {
        ops.push(op);
        if (!queued) { queued = true; queueMicrotask(finish); }
    };
    const proxy = new Proxy({}, {
        get(_, k) {
            if (k === "reset") return () => { last = null; };
            if (k === "flush") return finish;
            const v = first[k];
            if (typeof v !== "function") return state.has(k) ? state.get(k) : v;
            if (ANSWERING.has(k)) return (...a) => first[k](...a);
            return (...a) => { record([1, k, a]); };
        },
        set(_, k, v) {
            state.set(k, v);
            if (k === "font") first.font = v;  // for measureText
            record([0, k, v]);
            return true;
        },
    });
    return proxy;
}

class Plot {
    // onResize: called after the canvas changes size (the page redraws), and after the display settings change
    // (display.js: the pixel ratio of low-power drawing).
    // keepAxes (interfaces.md, Section 9.9): a plot that streams paints only its plot area at each draw; its margins,
    // with the tick labels and the units, are painted again by frame() only when what they hold changed.
    // ctx draws into the plot area, mctx into the margins and actx into both: one context without tiles, the plot
    // area's tile, the margins' four and all five with them (split; framework_plan.md, Section 153). A page draws its
    // traces with ctx and what lies in the margins (a colour bar, labels above the plot area) with mctx; labels that may
    // fall on either side with actx.
    constructor(canvas, marginRight, onResize, {boxedAxes = false, keepAxes = false} = {}) {
        this.canvas = canvas;
        this.own = canvas.getContext("2d", {alpha: false});  // the canvas's own context
        this.ctx = this.mctx = this.actx = this.own;
        this.tiles = null;    // {plot, top, bottom, left, right}: {cv, g}, while the plot is drawn in tiles
        this.glFactory = null;  // useGl: the maker of a WebGL plot area's context (sgramgl.js)
        this.glArea = null;     // that context while the plot area is drawn by WebGL
        this.tileKey = "";    // the tiles' places and sizes as laid out last (layoutTiles)
        this.boxedAxes = boxedAxes;
        this.keepAxes = keepAxes;
        this.marginSig = null;  // what the margins hold as painted last (paintMargins)
        this.outsideNow = this.outsideLast = false;
        this.m = {l: 60, r: marginRight, t: 18, b: 30};  // the unit of y above the plot area, clear of the tick labels
        allPlots.push(this);
        (globalThis.ScmPlots ??= []).push(this);  // for the picture of a plot (capture.js; framework_plan.md, Section 170)
        new ResizeObserver(() => { this.resize(); if (onResize) onResize(); }).observe(canvas);
        ScmDisplay.onChange(() => {
            if (this.dpr === ScmDisplay.pixelRatio() && this.mdpr === screenRatio()) return;
            this.resize();
            if (onResize) onResize();
        });
        this.resize();
    }

    resize() {
        const r = this.canvas.getBoundingClientRect();
        this.dpr = ScmDisplay.pixelRatio();  // the plot area's
        this.mdpr = screenRatio();           // the margins': the screen's (with tiles; else as the plot area's)
        this.w = Math.max(1, r.width);
        this.h = Math.max(1, r.height);
        // Even assigning the existing dimension resets the context. CSS geometry
        // and tile positions can still change when the backing size rounds the same.
        const bw = Math.round(this.w * this.dpr), bh = Math.round(this.h * this.dpr);
        if (this.canvas.width !== bw) this.canvas.width = bw;
        if (this.canvas.height !== bh) this.canvas.height = bh;
        this.own.setTransform(this.dpr, 0, 0, this.dpr, 0, 0);
        this.backdrop = ScmDisplay.backdropOf(this.canvas);
        this.own.fillStyle = this.backdrop;  // a new size empties the canvas, black when opaque: never shown so
        this.own.fillRect(0, 0, this.w, this.h);
        this.marginSig = null;  // the margins emptied with it
        this.split(!!this.glFactory || this.mdpr > this.dpr + 1e-9);
        if (!this.tiles) this.mdpr = this.dpr;
    }

    // Tiles (framework_plan.md, Section 153): under low-power drawing on a screen whose density is above it, the plot is
    // drawn on five canvases laid over its own, which stays in the layout for the pointer and is not shown: the plot
    // area's at pixelRatio() and the four margins' at the screen's density, side by side, so that the tick labels, the
    // units and the frame keep the screen's sharpness while the plot area saves the drawing, with nothing for the
    // browser to blend (no canvas lies over another that is shown). Without low-power drawing, or on a screen of one
    // pixel per CSS pixel, there are none and the plot draws on its canvas as before. A plot whose plot area WebGL draws
    // (useGl) keeps its tiles at any density: its plot area's tile is the WebGL canvas.
    split(on) {
        const host = this.canvas.parentElement;
        on = on && !!host && typeof document !== "undefined" && typeof document.createElement === "function" &&
            typeof this.canvas.after === "function";
        if (!on) {
            if (this.tiles) {
                for (const t of Object.values(this.tiles)) {
                    if (t.g && typeof t.g.dispose === "function") t.g.dispose();
                    t.cv.remove();
                }
                this.tiles = null;
                this.canvas.style.opacity = "";
            }
            this.glArea = null;
            this.ctx = this.mctx = this.actx = this.own;
            this.tileKey = "";
            return;
        }
        if (!this.tiles) {
            if (host.classList) host.classList.add("zoom-host");  // the tiles placed in it, as the zoom rectangle is
            this.tiles = {};
            let after = this.canvas;
            for (const name of ["plot", "top", "bottom", "left", "right"]) {
                let cv = document.createElement("canvas");
                cv.className = "plot-tile";
                cv.setAttribute("aria-hidden", "true");
                after.after(cv);  // right after the canvas: what a page lays over the plot comes later and stays above
                let g = null;
                if (name === "plot" && this.glFactory) {
                    g = this.glFactory(cv);  // the WebGL plot area's context, or null where WebGL cannot draw
                    if (!g) {  // a canvas that was asked for WebGL is not asked again for 2D: a fresh one
                        const fresh = document.createElement("canvas");
                        fresh.className = cv.className;
                        fresh.setAttribute("aria-hidden", "true");
                        cv.replaceWith(fresh);
                        cv = fresh;
                    }
                    this.glArea = g;
                }
                after = cv;
                this.tiles[name] = {cv, g: g || cv.getContext("2d", {alpha: false})};
            }
            this.canvas.style.opacity = "0";
            const T = this.tiles;
            this.ctx = T.plot.g;
            // the margins through their recorder, drawn only when what they hold changes (Section 156.17)
            this.mctx = marginRecorder(fanContext([T.top.g, T.bottom.g, T.left.g, T.right.g]), T.top.g);
            this.actx = fanContext([T.plot.g, this.mctx]);
        }
        this.tileKey = "";
        this.layoutTiles();
    }

    // The plot area drawn by WebGL (framework_plan.md, Section 156.9): factory(canvas) gives the plot area's context,
    // which records the 2D calls a page makes there and draws them with its picture (sgramgl.js), or null where WebGL
    // cannot draw; null as the factory draws the plot area in 2D again. The tiles are made again either way.
    useGl(factory) {
        // split(false) disposes the old area. A caller changing renderers mid-frame must reacquire ctx and
        // the tile geometry before it can paint into the replacement.
        this.glFactory = factory || null;
        this.split(false);
        this.resize();
    }

    // The plot area inside its frame (framework_plan.md, Section 156.10): one CSS pixel in from each side, where the
    // frame's line lies, its edges on whole pixels of the screen with tiles (the plot area's tile, layoutTiles) or of
    // the canvas without them. {l, t, w, h} in the plot's CSS pixels.
    inner() {
        const sd = this.tiles ? this.mdpr : this.dpr, snap = v => Math.round(v * sd) / sd;
        const pw = this.boxedAxes ? Math.round(this.pw) : this.pw, ph = this.boxedAxes ? Math.round(this.ph) : this.ph;
        const l = snap(this.m.l + 1), t = snap(this.m.t + 1);
        const r = Math.max(l, snap(this.m.l + pw - 1)), b = Math.max(t, snap(this.m.t + ph - 1));
        return {l, t, w: r - l, h: b - t};
    }

    // The tiles placed and sized for the margins in force and the canvas's place in its parent: the plot area's inside
    // the frame, the margins' around it with the frame's one CSS pixel, their edges on whole pixels of the screen. True
    // when they moved or changed size, which empties them and the record of the margins.
    layoutTiles() {
        if (!this.tiles) return false;
        const c = this.canvas, sd = this.mdpr, snap = v => Math.round(v * sd) / sd;
        const ox = c.offsetLeft || 0, oy = c.offsetTop || 0, W = this.w, H = this.h;
        const pw = this.boxedAxes ? Math.round(this.pw) : this.pw, ph = this.boxedAxes ? Math.round(this.ph) : this.ph;
        const L = snap(this.m.l + 1), T = snap(this.m.t + 1);
        const R = Math.max(L, snap(this.m.l + pw - 1)), B = Math.max(T, snap(this.m.t + ph - 1));
        const key = [ox, oy, W, H, L, T, R, B, this.dpr, sd, this.backdrop].join("|");
        if (key === this.tileKey) return false;
        this.tileKey = key;
        const place = (t, x0, y0, x1, y1, ratio) => {
            const w = Math.max(0, x1 - x0), h = Math.max(0, y1 - y0), s = t.cv.style;
            s.left = (ox + x0) + "px"; s.top = (oy + y0) + "px"; s.width = w + "px"; s.height = h + "px";
            const bw = Math.max(1, Math.round(w * ratio)), bh = Math.max(1, Math.round(h * ratio));
            if (t.cv.width !== bw) t.cv.width = bw;
            if (t.cv.height !== bh) t.cv.height = bh;
            t.cv.hidden = !(w > 0 && h > 0);
            const sx = w > 0 ? bw / w : ratio, sy = h > 0 ? bh / h : ratio;
            t.g.setTransform(sx, 0, 0, sy, -x0 * sx, -y0 * sy);  // drawn in the plot's own CSS pixels
            t.g.fillStyle = this.backdrop;
            t.g.fillRect(x0, y0, w, h);
        };
        const P = this.tiles;
        place(P.plot, L, T, R, B, this.dpr);
        place(P.top, 0, 0, W, T, sd);
        place(P.bottom, 0, B, W, H, sd);
        place(P.left, 0, T, L, B, sd);
        place(P.right, R, T, W, B, sd);
        this.marginSig = null;  // the margins emptied with them
        if (this.mctx && this.mctx !== this.own) this.mctx.reset();  // their next record drawn whole (Section 156.17)
        return true;
    }

    // The band that begin() paints again at every frame under keepAxes and paintMargins leaves alone: whole device
    // pixels from one CSS pixel before the plot area's near edges to one past its far ones. The grid's lines at the
    // edges, drawn by lineAt on the device pixels nearest their values, reach up to half a line beyond the edge on
    // either side (a whole device pixel at 1.5 and 2 device pixels to a CSS pixel); whatever a frame draws must lie
    // where the next frame paints again, or its translucent strokes pile up there until the margins are painted again
    // (framework_plan.md, Section 152).
    band() {
        const d = this.dpr > 0 ? this.dpr : 1;
        return {L: Math.floor((this.m.l - 1) * d) / d, T: Math.floor((this.m.t - 1) * d) / d,
                R: Math.ceil((this.m.l + this.pw + 1) * d) / d, B: Math.ceil((this.m.t + this.ph + 1) * d) / d};
    }

    get pw() { return Math.max(1, this.w - this.m.l - this.m.r); }
    get ph() { return Math.max(1, this.h - this.m.t - this.m.b); }
    get visible() { return this.canvas.offsetParent !== null; }

    begin() {
        if (this.tiles) this.layoutTiles();  // the margins may have changed (labelMargin) or the canvas moved
        const c = this.ctx;
        this.lastLabelY = this.lastLabelXEnd = undefined;  // label thinning starts afresh (roomX, roomY)
        this.legendRight = undefined;  // a mini legend's right edge, where one is drawn (the main page's plotLegend)
        this.outsideLast = this.outsideNow;  // the last frame drew into the margins besides them (stale)
        this.outsideNow = false;
        if (this.keepAxes) {
            // only the plot area (interfaces.md, Section 9.9); the backdrop first over the band around it (band()), so
            // that its anti-aliased edges and the grid's lines at its edges come out as a full repaint gives them
            this.marginOps = [];
            this.marginLate = [];
            this.framed = false;
            if (this.tiles) {  // the plot area's own canvas, painted whole: the band is the margins' (Section 153)
                c.fillStyle = cssVar("--plot");
                c.fillRect(this.m.l, this.m.t, this.pw, this.ph);
                c.font = FONT;
                return;
            }
            const {L, T, R, B} = this.band();
            c.fillStyle = this.backdrop;
            c.fillRect(L, T, R - L, B - T);
            c.fillStyle = cssVar("--plot");
            c.fillRect(this.m.l, this.m.t, this.pw, this.ph);
            c.font = FONT;
            return;
        }
        const m = this.mctx;  // the margins (the same canvas without tiles)
        m.fillStyle = this.backdrop;  // the canvas is opaque: the colour behind it instead of clearing
        m.fillRect(0, 0, this.w, this.h);
        m.fillStyle = cssVar("--plot");
        m.fillRect(this.m.l, this.m.t, this.pw, this.ph);
        if (this.tiles) {
            c.fillStyle = cssVar("--plot");
            c.fillRect(this.m.l, this.m.t, this.pw, this.ph);
        }
        c.font = FONT;
    }

    gridX(x, label) {
        const c = this.ctx, X = lineAt(this.m.l + onEdge(x, this.pw), this.dpr);
        const top = this.m.t, bottom = top + this.ph;
        c.strokeStyle = cssVar("--grid");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(X, top); c.lineTo(X, bottom); c.stroke();
        if (this.boxedAxes && X > this.m.l + 0.5 && X < this.m.l + this.pw - 0.5) {
            const tick = label === null ? 3 : 5;
            c.strokeStyle = cssVar("--axis-stroke");
            c.beginPath();
            c.moveTo(X, top); c.lineTo(X, top + tick);
            c.moveTo(X, bottom); c.lineTo(X, bottom - tick);
            c.stroke();
        }
        if (label !== null && this.roomX(X, label)) {
            if (this.keepAxes) { this.marginOps.push(["t", label, X, this.m.t + this.ph + 6, "center", "top"]); return; }
            const t = this.mctx;
            t.font = FONT;
            t.fillStyle = cssVar("--text2");
            t.textAlign = "center"; t.textBaseline = "top";
            t.fillText(label, X, this.m.t + this.ph + 6);
        }
    }

    gridY(y, label) {
        const c = this.ctx, Y = lineAt(this.m.t + onEdge(y, this.ph), this.dpr);
        const left = this.m.l, right = left + this.pw;
        c.strokeStyle = cssVar("--grid");
        c.lineWidth = 1;
        c.beginPath(); c.moveTo(left, Y); c.lineTo(right, Y); c.stroke();
        if (this.boxedAxes && Y > this.m.t + 0.5 && Y < this.m.t + this.ph - 0.5) {
            c.strokeStyle = cssVar("--axis-stroke");
            c.beginPath();
            c.moveTo(left, Y); c.lineTo(left + 5, Y);
            c.moveTo(right, Y); c.lineTo(right - 5, Y);
            c.stroke();
        }
        if (label !== null && this.roomY(Y)) {
            if (this.keepAxes) { this.marginOps.push(["t", label, this.m.l - 6, Y, "right", "middle"]); return; }
            const t = this.mctx;
            t.font = FONT;
            t.fillStyle = cssVar("--text2");
            t.textAlign = "right"; t.textBaseline = "middle";
            t.fillText(label, this.m.l - 6, Y);
        }
    }

    // Label thinning (usability review 4.1): a grid label is drawn only when it keeps 16 px from the last y label, or
    // 6 px from the last x label's end; the grid line itself is always drawn. begin() starts afresh.
    roomY(Y) {
        if (this.lastLabelY !== undefined && Math.abs(Y - this.lastLabelY) < 16) return false;
        this.lastLabelY = Y;
        return true;
    }

    roomX(X, label) {
        const tm = this.ctx.measureText(label), w = tm && tm.width ? tm.width : 7 * String(label).length;
        if (this.lastLabelXEnd !== undefined && Math.abs(X - this.lastLabelX) < (w + this.lastLabelW) / 2 + 6)
            return false;
        this.lastLabelX = X; this.lastLabelW = w; this.lastLabelXEnd = X + w / 2;
        return true;
    }

    // The frame around the plot area, on g.
    strokeFrame(g) {
        const width = this.boxedAxes ? Math.round(this.pw) : this.pw;
        const height = this.boxedAxes ? Math.round(this.ph) : this.ph;
        g.strokeStyle = cssVar(this.boxedAxes ? "--axis-stroke" : "--frame");
        g.lineWidth = 1;
        g.strokeRect(this.m.l + 0.5, this.m.t + 0.5, width - 1, height - 1);
    }

    frame(xUnit, yUnit) {
        const c = this.ctx;
        // the frame: with tiles it lies in the margins' tiles, and under keepAxes is painted with the margins
        // (paintMargins); otherwise at every draw, as before
        if (!(this.tiles && this.keepAxes)) this.strokeFrame(this.mctx);
        // the y unit above the plot area at the axis, where no tick label can reach it (the lock-in page's layout); the
        // x unit below the tick labels, as before
        const units = [["t", yUnit, this.m.l, this.m.t - 5, "left", "bottom"],
                       ["t", xUnit, this.m.l + this.pw, this.m.t + this.ph + 18, "right", "top"]];
        if (this.keepAxes) this.paintMargins(units);
        else for (const op of units) this.marginDraw(op);
        // where the y unit ends in the strip above the plot area, for what a page puts right of it there (the main
        // page's cursor readouts; interfaces.md, Section 9.2)
        c.font = FONT;
        const tm = yUnit ? c.measureText(yUnit) : null;
        this.yUnitRight = this.m.l + (tm && tm.width > 0 ? tm.width : 7.2 * String(yUnit || "").length);
        if (this.zoom && this.zoom.zoomed) this.zoomedMark();
    }

    // A text in a margin, as an operation ["t", text, x, y, align, baseline], in the secondary text colour.
    marginDraw([, text, x, y, align, baseline]) {
        const c = this.mctx;
        c.font = FONT;
        c.fillStyle = cssVar("--text2");
        c.textAlign = align; c.textBaseline = baseline;
        c.fillText(text, x, y);
    }

    // A text in a margin, such as a second axis's labels: kept with the margins under keepAxes, else drawn at once.
    marginText(text, x, y, align, baseline) {
        const op = ["t", text, x, y, align, baseline];
        if (this.keepAxes) this.marginOps.push(op); else this.marginDraw(op);
    }

    // keepAxes (interfaces.md, Section 9.9): the margins painted again, with the labels and units recorded since
    // begin(), only when what they hold differs from the last frame painted into this canvas (its size, margins and
    // colours, the texts and their places), or when the last frame drew into them besides (a stale line wider than the
    // plot area); otherwise they stay as painted. A text drawn twice on an opaque canvas would thicken, so the texts are
    // drawn only with their margins.
    paintMargins(units) {
        const c = this.ctx, ops = this.marginOps.concat(units);
        const sig = [this.w, this.h, this.dpr, this.mdpr, this.m.l, this.m.r, this.m.t, this.m.b, this.backdrop,
                     cssVar("--text2"), ...ops.map(op => op.join("\u0001"))].join("\u0002");
        const into = this.tiles ? this.mctx : c;
        if (sig !== this.marginSig || into !== this.marginCtx || this.outsideLast) {
            if (this.tiles) {  // the margins' tiles whole, with the frame (Section 153)
                const m = this.mctx;
                m.fillStyle = this.backdrop;
                m.fillRect(0, 0, this.w, this.h);
                m.fillStyle = cssVar("--plot");
                m.fillRect(this.m.l, this.m.t, this.pw, this.ph);
                this.strokeFrame(m);
            } else {
                const {L, T, R, B} = this.band();  // around begin()'s band, which holds the grid's lines at the edges
                c.fillStyle = this.backdrop;
                c.fillRect(0, 0, this.w, T);
                c.fillRect(0, B, this.w, this.h - B);
                c.fillRect(0, T, L, B - T);
                c.fillRect(R, T, this.w - R, B - T);
            }
            for (const op of ops) this.marginDraw(op);
            this.marginSig = sig;
            this.marginCtx = into;
        }
        this.framed = true;
        for (const draw of this.marginLate) draw();
    }

    // A plot drawn over a zoomed view: "zoomed" at the top left of the plot area in the secondary text colour, so that
    // part of a range is not taken for all of it (interfaces.md, Section 9.8); "held" and the stale line keep the top
    // right and the middle.
    zoomedMark() {
        const c = this.ctx, text = "zoomed";
        c.font = FONT;
        const tm = c.measureText(text), w = (tm && tm.width ? tm.width : 7 * text.length) + 12;
        // at the top left of the plot area, or just right of a mini legend there (interfaces.md, Section 9.8)
        const x = Math.max(this.m.l + 4, this.legendRight === undefined ? 0 : this.legendRight + 8);
        c.fillStyle = cssVar("--plot");
        c.fillRect(x, this.m.t + 2, w, 18);
        c.fillStyle = cssVar("--text2");
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(text, x + 6, this.m.t + 5);
    }

    clip() {
        this.ctx.save();
        this.ctx.beginPath();
        this.ctx.rect(this.m.l, this.m.t, this.pw, this.ph);
        this.ctx.clip();
    }

    unclip() { this.ctx.restore(); }

    message(text) {
        const c = this.ctx;
        c.fillStyle = cssVar("--text-disabled");
        c.textAlign = "center"; c.textBaseline = "middle";
        c.fillText(text, this.m.l + this.pw / 2, this.m.t + this.ph / 2);
    }

    // A plot the user has held: "held" at the top right of the plot area in the caution colour, so that a frozen
    // trace is not taken for a live one (usability review 6.8).
    held(text = "held") {
        const c = this.ctx;
        c.font = FONT;
        const tm = c.measureText(text), w = (tm && tm.width ? tm.width : 7 * text.length) + 12;
        const x = this.m.l + this.pw - w - 4;
        c.fillStyle = cssVar("--plot");
        c.fillRect(x, this.m.t + 2, w, 18);
        c.fillStyle = cssVar("--warning");
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(text, x + 6, this.m.t + 5);
    }

    // Data that stopped coming: a line at the top of the plot area in the error colour over the last trace, so that a
    // frozen trace is not taken for a live one (usability review 3.1).
    stale(text) {
        const c = this.ctx;
        c.font = FONT;
        const tm = c.measureText(text), w = (tm && tm.width ? tm.width : 7 * text.length) + 12;
        const x = this.m.l + this.pw / 2;
        const g = this.tiles && w > this.pw ? this.actx : c;  // with tiles, a line wider than the plot area in both
        const draw = () => {
            const c = g;
            c.font = FONT;
            c.fillStyle = cssVar("--plot");
            c.fillRect(x - w / 2, this.m.t + 2, w, 18);
            c.fillStyle = cssVar("--error");
            c.textAlign = "center"; c.textBaseline = "top";
            c.fillText(text, x, this.m.t + 5);
        };
        // keepAxes: a line wider than the plot area reaches into the margins, which the next frame paints again;
        // before frame() it waits until the margins are painted (paintMargins)
        if (this.keepAxes && w > this.pw) {
            this.outsideNow = true;
            if (!this.framed) { this.marginLate.push(draw); return; }
        }
        draw();
    }
}

// ---- copying values (usability review 7) ----------------------------------------------------------------------------
// Readouts are written again several times a second. So that a value can be selected and copied, a readout the user has
// selected text in is left as it is until the selection goes, and otherwise only the text and attributes that changed
// are written: the elements stay, and a cell whose text has not changed keeps a selection made in it. (The same code is
// in lockin.js.)
// Whether the page holds a selection at all, kept from the browser's selectionchange events, so that the many readouts
// written each second need not ask for the selection while there is none (on a slow computer asking took a third of
// the readouts' time). Where the event does not exist (the checks' stand-ins) the selection is asked for every time.
let selectionKnown = false, selectionAny = false;
if (typeof document !== "undefined" && document && typeof document.addEventListener === "function"
        && "onselectionchange" in document) {
    selectionKnown = true;
    document.addEventListener("selectionchange", () => {
        const s = getSelection();
        selectionAny = !!(s && !s.isCollapsed && s.rangeCount);
    });
}

function selectionIn(el) {
    if (selectionKnown && !selectionAny) return false;
    const s = typeof getSelection === "function" ? getSelection() : null;
    if (!s || s.isCollapsed || !s.rangeCount || typeof el.contains !== "function") return false;
    return el.contains(s.anchorNode) || el.contains(s.focusNode);
}

function morphNodes(a, b) {
    const an = a.childNodes, bn = b.childNodes;
    if (an.length !== bn.length) { a.replaceChildren(...Array.from(bn, n => n.cloneNode(true))); return; }
    for (let i = 0; i < an.length; i++) {
        const x = an[i], y = bn[i];
        if (x.nodeType !== y.nodeType || x.nodeName !== y.nodeName) { a.replaceChild(y.cloneNode(true), x); continue; }
        if (x.nodeType === 3) { if (x.data !== y.data) x.data = y.data; continue; }
        if (x.nodeType !== 1) continue;
        const xa = x.attributes, ya = y.attributes;
        for (let k = 0; k < ya.length; k++) {
            const at = ya[k];
            if (x.getAttribute(at.name) !== at.value) x.setAttribute(at.name, at.value);
        }
        // x now has every attribute of y: only with more of them has it any that y lacks
        if (xa.length > ya.length)
            for (let k = xa.length - 1; k >= 0; k--) if (!y.hasAttribute(xa[k].name)) x.removeAttribute(xa[k].name);
        morphNodes(x, y);
    }
}

// The content of el becomes `html`, a string of HTML; setText does the same for plain text. The same HTML as last time
// is not parsed again (most readouts repeat between messages); the element's first node and count of nodes, kept with
// it, show whether anything else wrote to the element meanwhile.
const shownHtml = new WeakMap();
function showIn(el, html) {
    const last = shownHtml.get(el);
    if (last && last.html === html && last.first === el.firstChild && last.n === (el.childNodes ? el.childNodes.length : 0))
        return;
    if (selectionIn(el)) return;
    const t = el.childNodes && typeof el.replaceChildren === "function" ? document.createElement("template") : null;
    if (!t || !t.content) { el.innerHTML = html; return; }  // (the checks' stand-in elements)
    t.innerHTML = html;
    morphNodes(el, t.content);
    shownHtml.set(el, {html, first: el.firstChild, n: el.childNodes.length});
}

function setText(el, text) {
    if (el.textContent !== text && !selectionIn(el)) el.textContent = text;
}

// What a source's level means, by kind (usability review 6.3; interfaces.md, the `source` message): a peak amplitude
// for the wave, the sweep and the sequence, and the peak of the tones' sum for the multitone (framework_plan.md,
// Section 123, the user's choice); an rms value referred to a full-scale sine for the noises, so that a sine and a
// noise of the same dBFS have the same rms.
const RMS_KINDS = ["white", "pink", "periodic"];
function sourceLevelLabel(kind) {
    if (RMS_KINDS.includes(kind)) return "RMS level (dBFS, a full-scale sine is 0)";
    return kind === "multitone" ? "Peak level of the sum (dBFS)" : "Peak level (dBFS)";
}

// The multitone's standard signals (framework_plan.md, Section 123, Table 307), each with its tones in Hz and their
// amplitudes' ratio. SMPTE (SMPTE RP120-1983) and DIN (DIN 45403, 250 Hz or 70 Hz with the upper tone) as B. Metzler,
// Audio Measurement Handbook (Audio Precision), pp. 36-38, gives them; the CCIF twin tones, pp. 38-40 there, 13 and
// 14 kHz for systems limited to 15 kHz; AES17's MD pair, Rohde & Schwarz application note 1GA64, p. 18; AES17's DFD
// pair, the FADGI guideline, p. 22; the three-tone signals, REW's signal generator help, section "Triple Tone"
// (https://www.roomeqwizard.com/help/help_en-GB/html/siggen.html).
const MT_SIGNALS = {
    smpte: {name: "SMPTE", tones: [60, 7000], ratio: [4, 1]},
    din: {name: "DIN", tones: [250, 8000], ratio: [4, 1]},
    din70: {name: "DIN, 70 Hz", tones: [70, 7000], ratio: [4, 1]},
    ccif: {name: "CCIF", tones: [19000, 20000], ratio: [1, 1]},
    ccif13: {name: "CCIF, 13 kHz", tones: [13000, 14000], ratio: [1, 1]},
    aes17md: {name: "AES17 MD", tones: [41, 7993], ratio: [4, 1]},
    aes17dfd: {name: "AES17 DFD", tones: [18000, 20000], ratio: [1, 1]},
    borberly: {name: "Borberly", tones: [9000, 19030, 20000], ratio: [1, 1, 1]},
    cordell: {name: "Cordell", tones: [9000, 10050, 20000], ratio: [1, 1, 1]},
    klingelnberg: {name: "Klingelnberg", tones: [10504, 19027, 19997], ratio: [1, 1, 1]},
};
// A square set by its pulse width (framework_plan.md, Section 126.7): the duty, 0 to 1, that a width `w` in output
// samples (unit "samples") or microseconds ("us") gives at `f` Hz and the output's rate `fs` (d = w f / fs or
// w 1e-6 f), as the gateway sets it; null with no width, or in samples while the rate is not known.
function pulseDuty(w, unit, f, fs) {
    if (!(w > 0) || !(f > 0)) return null;
    const seconds = unit === "us" ? w * 1e-6 : fs > 0 ? w / fs : NaN;
    return Number.isFinite(seconds) ? seconds * f : null;
}
// Why a wave's duty or pulse width cannot be sent, or "": a square with a width needs it shorter than the period; any
// other wave a duty or symmetry strictly between 0 and 100 %, as the engine takes it.
function dutyProblem(kind, shape, dutyPct, w, unit, f, fs) {
    if (kind !== "wave") return "";
    if (Number(shape) === 0 && w > 0) {
        const d = pulseDuty(w, unit, f, fs);
        return d !== null && !(d < 1) ? "The pulse width must be shorter than the period." : "";
    }
    return dutyPct > 0 && dutyPct < 100 ? "" : "The duty or symmetry must lie between 0 and 100 %, both left out.";
}
// The numbers typed in a list field, separated by spaces, commas or semicolons.
const numList = text => String(text).split(/[\s,;]+/).map(parseFloat).filter(Number.isFinite);
// A signal's tone levels as the Tone levels field shows them: each in dB re the strongest, to 0.01 dB.
const mtRelText = rel => rel.map(v => String(Number(v.toFixed(2)) || 0)).join(" ");
const mtSignalRel = key => MT_SIGNALS[key].ratio.map(r => 20 * Math.log10(r / Math.max(...MT_SIGNALS[key].ratio)));
// The multitone's tones as the gateway takes them, [Hz, dBFS] each (the first four frequencies typed): each tone's
// level relative to the others in dB (0 where none is typed), the level L the peak of their sum, which each tone shares
// in proportion to its amplitude (Eq. 488: a_i = A r_i / sum r_j, A = 10^(L/20)). A standard signal whose fields are
// unchanged gives its exact ratio.
function mtTones(freqText, relText, level, signal) {
    const f = numList(freqText).slice(0, 4), rel = numList(relText);
    const exact = signal && MT_SIGNALS[signal] && mtSignalOf(freqText, relText) === signal;
    const r = f.map((_, i) => exact ? MT_SIGNALS[signal].ratio[i] : 10 ** ((rel[i] ?? 0) / 20));
    const sum = r.reduce((a, b) => a + b, 0);
    return f.map((fi, i) => [fi, level + 20 * Math.log10(r[i] / sum)]);
}
// The peak of a multitone's sum in dBFS, the sum of its tones' amplitudes (Eq. 488).
function mtPeakDb(tones) {
    const s = (tones || []).reduce((a, t) => a + 10 ** (t[1] / 20), 0);
    return s > 0 ? 20 * Math.log10(s) : -Infinity;
}
// The rms of a multitone's sum per unit of its peak: sqrt(sum a_i^2 / 2) / sum a_i (Eq. 488).
function mtRmsPerPeak(tones) {
    const a = (tones || []).map(t => 10 ** (t[1] / 20)), s = a.reduce((x, y) => x + y, 0);
    return s > 0 ? Math.sqrt(a.reduce((x, y) => x + y * y, 0) / 2) / s : null;
}
// Each tone's level re the strongest, in dB, from the gateway's tones.
const mtRel = tones => (tones || []).map(t => t[1] - Math.max(...tones.map(x => x[1])));
// A multitone source's level as its fields show it: the level sent, where it is the peak of the tones' sum, else that
// peak from the tones themselves (a source set when the level was each tone's), to 0.0001 dB.
function mtLevelDb(s) {
    const peak = mtPeakDb(s.tones);
    return Math.abs(s.level_db - peak) < 0.005 ? s.level_db : Number(peak.toFixed(4));
}
// The standard signal whose tones and levels the fields hold (to 0.01 Hz and 0.01 dB), or "" for a custom one.
function mtSignalOf(freqText, relText) {
    const f = numList(freqText), rel = numList(relText);
    for (const [key, s] of Object.entries(MT_SIGNALS)) {
        if (f.length !== s.tones.length) continue;
        const want = mtSignalRel(key);
        if (s.tones.every((x, i) => Math.abs(x - f[i]) < 0.01) &&
            want.every((x, i) => Math.abs(x - (rel[i] ?? 0)) < 0.01)) return key;
    }
    return "";
}

// The left or right margin of a plot that holds the widest of its tick labels `labels` (texts, or null for a line
// without one), drawn in FONT 6 px from the plot area, with 4 px to the canvas's edge, and never less than `least`, so
// that a long label such as "1000.005" or "-0.00004" is not cut by a fixed margin (ui_audit.md, MTR-13 and MAIN-17).
// The page sets P.m.l or P.m.r from it before P.begin(); a label's width falls back to 7.2 px a character where the
// canvas cannot measure (the checks' stand-ins).
// With a key, naming what the axis shows (its quantity and unit, the history or run it draws, home or zoomed), the
// margin never shrinks while the key stays the same: labels whose width changes as an automatic range follows the data
// (a minus sign, one digit more) would otherwise move the plot area sideways at a draw, and with it the x axis and the
// grid, which the user saw "dither" (interfaces.md, Section 9.9). Another key, after a deliberate change, starts from
// its own labels again.
function labelMargin(P, labels, least, key) {
    const c = P.ctx;
    c.font = FONT;
    let w = 0;
    for (const t of labels) {
        if (t === null || t === undefined) continue;
        const m = c.measureText(String(t)), tw = m && m.width > 0 ? m.width : 7.2 * String(t).length;
        if (tw > w) w = tw;
    }
    const need = Math.max(least, Math.ceil(w + 6 + 4));
    if (key === undefined) return need;
    const kept = P.labelMargins || (P.labelMargins = new Map());  // key -> the widest margin drawn under it
    if (kept.size > 64 && !kept.has(key)) kept.clear();
    const margin = Math.max(need, kept.get(key) || 0);
    kept.set(key, margin);
    return margin;
}

function niceStep(range, n) {
    const raw = range / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
    return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
}

// Scope and Generator label every other grid line. Include the offset for an asymmetric range.
function yTickText(ymin, ystep, scale) {
    const at = i => (ymin + i * ystep) / scale;
    let step = 2 * ystep / scale;
    for (let d = 0; d < 6 && Math.abs(Number(fmt(at(0), step)) - at(0)) > step * 1e-6; ++d)
        step /= 10;
    return i => fmt(at(i), step);
}

// Absolute Hz on cursors. Keep adjacent bins distinguishable even on a narrow sweep.
function cursorHz(f, spacing) {
    const decimals = Engineering.frequencyDecimals(spacing);
    return fnum(f, 5, decimals, false) + " Hz";
}

function fmt(v, step) {
    return Engineering.tick(v, step);
}

// Fixed-width numbers (interfaces.md, Section 9): a live value goes in a box `width` characters of the monospaced font
// wide, right-aligned, so that it holds still as the value changes. The box adds no characters, so a copied value is
// just the number; numbers use ASCII only (the hyphen-minus, "-" for a missing value, "inf").
function fw(text, width) {
    return `<span class="fw" style="width:${width}ch">${text}</span>`;
}

function fixedText(v, dec) {
    if (v === null || v === undefined || Number.isNaN(v)) return "-";
    if (!Number.isFinite(v)) return v > 0 ? "inf" : "-inf";
    const t = v.toFixed(dec);
    return /^-0(\.0*)?$/.test(t) ? t.slice(1) : t;  // no "-0.00"
}

// v with `dec` decimals in a box wide enough for `int` integer digits and, if `signed`, a sign; a value that
// needs more room is fitted in the box (fitText), its full value as the box's title, so the box keeps its width.
function fnum(v, int, dec, signed) {
    const w = (signed ? 1 : 0) + int + (dec > 0 ? dec + 1 : 0), full = fixedText(v, dec);
    const t = full.length <= w ? full : fitText(v, dec, w);
    const title = t !== full && Number.isFinite(v) ? ` title="${+v.toPrecision(10)}"` : "";
    return `<span class="fw" style="width:${Math.max(w, t.length)}ch"${title}>${t}</span>`;
}

// v in at most `max` characters (interfaces.md, Section 9): with `dec` decimals, fewer while it is too long, then in
// scientific notation; a box of fewer than 5 characters cannot hold even that, and gets the shortest form.
function fitText(v, dec, max) {
    if (v === null || v === undefined || Number.isNaN(v) || !Number.isFinite(v)) return fixedText(v, dec);
    let d = dec, t = fixedText(v, d);
    while (t.length > max && d > 0) t = fixedText(v, --d);
    return t.length <= max ? t : sciText(v, Math.max(0, max - 6 - (v < 0 ? 1 : 0)));
}

// Scientific notation of a fixed width for values that span many decades: sign, mantissa with `dec` decimals and a
// signed two-digit exponent, "-3.2010e-04" (dec 4: 11 characters).
function sciText(v, dec = 4) {
    if (v === null || v === undefined || Number.isNaN(v)) return "-";
    if (!Number.isFinite(v)) return v > 0 ? "inf" : "-inf";
    const [m, e] = v.toExponential(dec).split("e");
    const n = parseInt(e, 10);
    return `${m}e${n < 0 ? "-" : "+"}${String(Math.abs(n)).padStart(2, "0")}`;
}

function fsci(v, dec = 4) {
    return fw(sciText(v, dec), dec + 7);
}

// Automatic axis ranges in nice steps, with hysteresis (interfaces.md, Section 9). niceCeil rounds up to 1, 2 or 5
// times a power of ten. niceRange gives `div` grid steps of one such size, centred on the data, that hold lo to hi with
// some room. The previous range `prev` stays while it still holds the data and the data fill at least a third of it,
// so the axis and its labels, which take their decimals from the step, do not change with every frame.
function niceCeil(x) {
    const p = Math.pow(10, Math.floor(Math.log10(x)));
    const m = x / p;
    return (m <= 1 ? 1 : m <= 2 ? 2 : m <= 5 ? 5 : 10) * p;
}

function niceRange(lo, hi, div, prev) {
    if (!(hi - lo > 1e-9 * Math.max(1, Math.abs(lo)))) {
        const pad = lo !== 0 ? Math.abs(lo) * 0.01 : 1e-5;  // a flat trace: 1 % of its value either side
        lo -= pad; hi += pad;
    }
    if (prev && prev.ymin <= lo && prev.ymax >= hi && hi - lo >= (prev.ymax - prev.ymin) / 3) return prev;
    let step = niceCeil((hi - lo) * 1.1 / div);
    for (let k = 0; k < 8; k++) {
        const ymin = step * Math.round((lo + hi) / 2 / step - div / 2), ymax = ymin + div * step;
        if (ymin <= lo && ymax >= hi) return {ymin, ymax};
        step = niceCeil(step * 1.01);  // the next of 1, 2, 5, 10
    }
    return {ymin: lo, ymax: hi};
}

// Scale controls in a plot's heading (interfaces.md, Section 9.2): the axis's letter, "-" and "+" around the value in
// force, which step through 1, 2 and 5 times the powers of ten, and for a y axis an Auto button. The same code is in
// lockin.js, which does not load this file.
// steps125 lists the 1-2-5 values from lo to hi, ascending, each rounded to one significant digit so that a value is
// written as plainly as an option of a list ("0.005", not "0.005000000000000001").
function steps125(lo, hi) {
    const out = [];
    for (let e = Math.floor(Math.log10(lo)) - 1; e <= Math.ceil(Math.log10(hi)); e++)
        for (const m of [1, 2, 5]) {
            const v = Number((m * Math.pow(10, e)).toPrecision(1));
            if (v >= lo * (1 - 1e-9) && v <= hi * (1 + 1e-9)) out.push(v);
        }
    return out;
}

// One step of a scale control: the first value of the ascending list `values` above `cur` (dir > 0) or the last below it
// (dir < 0), or null past the end of the list. `cur` need not be in the list: a typed value, or the range Auto drew,
// steps to the next 1-2-5 value.
function scaleStep(values, cur, dir) {
    if (!(cur > 0)) return null;
    if (dir > 0) {
        for (const v of values) if (v > cur * (1 + 1e-9)) return v;
        return null;
    }
    for (let i = values.length - 1; i >= 0; i--) if (values[i] < cur * (1 - 1e-9)) return values[i];
    return null;
}

// A scale control's behaviour. Its parts are elements of the page: buttons `${id}-dn` and `${id}-up`, the value's box
// `${id}-val` (absent where an input field of the page shows the value) and, for a y axis that has it, the button
// `${id}-auto`. The page gives:
//   values()  the values to step through, ascending;
//   get()     the value in force: a number, or "auto";
//   set(v)    puts a value, a number or "auto", in force (the page's own field and what changing it does);
//   text(v)   the value's text in the box;
//   auto()    with Auto in force, the value Auto draws now (half the range of a y axis), or null before a trace;
//   fixed()   optional: true while the axis has a fixed scale (the lock-in page's theta), which greys the control;
//   fixedText the box's text then.
// It returns refresh(), which the page calls whenever it draws the plot: it writes the box and greys a button that
// cannot step, writing to the page only what changed.
function scaleControl(id, o) {
    const dn = document.getElementById(id + "-dn"), up = document.getElementById(id + "-up");
    const val = document.getElementById(id + "-val"), auto = document.getElementById(id + "-auto");
    let shown = null;
    const base = () => {
        const cur = o.get();
        return cur === "auto" ? (o.auto ? o.auto() : null) : cur;
    };
    const setDisabled = (el, on) => { if (el && el.disabled !== on) el.disabled = on; };
    const refresh = () => {
        const cur = o.get(), fixed = o.fixed ? o.fixed() : false, b = base(), list = o.values();
        // While Auto holds, the box shows the range in force, greyed: the list's value at or above the range the
        // trace takes, "\u2013" before there is one, so that it never repeats the Auto button (ui_audit.md, REN-6).
        const isAuto = !fixed && cur === "auto";
        const autoVal = isAuto && Number.isFinite(b) && list.length ?
            (list.find(v => v >= b * (1 - 1e-9)) ?? list[list.length - 1]) : null;
        const text = fixed ? o.fixedText : isAuto ? (autoVal === null ? "\u2013" : o.text(autoVal)) :
            o.text(cur);
        if (val && val.classList) val.classList.toggle("auto-range", isAuto);
        if (val && text !== shown) { val.textContent = text; shown = text; }
        setDisabled(dn, fixed || scaleStep(list, b, -1) === null);
        setDisabled(up, fixed || scaleStep(list, b, 1) === null);
        setDisabled(auto, fixed || cur === "auto");
    };
    const step = dir => {
        const next = scaleStep(o.values(), base(), dir);
        if (next !== null) { o.set(next); refresh(); }
    };
    dn.addEventListener("click", () => step(-1));
    up.addEventListener("click", () => step(1));
    if (auto) auto.addEventListener("click", () => { o.set("auto"); refresh(); });
    return refresh;
}

// A list's numeric options, ascending (a scale control over a list of the side panel), and the text of the option in
// force; the value itself where the list has no such option.
function listValues(sel) {
    return Array.from(sel.options, opt => parseFloat(opt.value)).filter(v => v > 0).sort((a, b) => a - b);
}

function listText(sel, v) {
    const opt = Array.from(sel.options).find(o => o.value === String(v));
    return opt && opt.text ? opt.text : String(v);
}

// Puts a value in a field of the page as a person would: the field's own change handlers do the rest.
function setField(el, v) {
    el.value = String(v);
    if (typeof Event === "function" && el.dispatchEvent) el.dispatchEvent(new Event("change"));
}

// The 2 and 5 ticks are at least log10(2) decades from the nearest major tick.
// Reserve room for the decade before drawing those labels. Plot.roomX checks actual glyph widths.
function logFrequencyLabel(f, pixelsPerDecade) {
    const multiple = Math.round(f / 10 ** Math.floor(Math.log10(f) + 1e-10));
    if (multiple !== 1 && (multiple !== 2 && multiple !== 5 || pixelsPerDecade < 130 && f !== 20)) return null;
    return f >= 1000 ? Number((f / 1000).toPrecision(6)) + "k" : String(Number(f.toPrecision(6)));
}

// The lowest and highest frequency lists of a spectrum's display (interfaces.md, Section 8): the values chosen in Hz,
// undefined for "auto" (the axis's default lowest) and "half" (half the rate).
function freqLimits(loSel, hiSel) {
    const lo = parseFloat(loSel ? loSel.value : ""), hi = parseFloat(hiSel ? hiSel.value : "");
    return [lo > 0 ? lo : undefined, hi > 0 ? hi : undefined];
}

// Hide the highest-frequency choices above half the rate; the one chosen stays shown, and draws to half the rate.
function fitFreqLists(hiSel, rate) {
    if (!hiSel) return;
    for (const o of hiSel.options) {
        const f = parseFloat(o.value);
        const hide = f > 0 && f > rate / 2 && o.value !== hiSel.value;
        if (o.hidden !== hide) o.hidden = hide;
    }
}

function frequencyGrid(P, ax, vertical = false) {
    const density = (vertical ? P.ph : P.pw) / Math.log10(ax.fmax / ax.fmin);
    for (const t of ax.ticks) {
        const label = ax.log ? logFrequencyLabel(t.f, density) : t.label;
        if (vertical) P.gridY((1 - ax.frac(t.f)) * P.ph, label);
        else P.gridX(ax.frac(t.f) * P.pw, label);
    }
}

// A frequency axis from 0 (linear) or 20 Hz (logarithmic), or from fminOpt, to half the sample rate, or to fmaxOpt when
// that is lower: range, position of a frequency as a fraction of the axis, the frequency at a fraction, and the grid
// lines with their labels. A lowest frequency at or above the highest is not taken; the default lowest is then used,
// or a tenth of the highest on a logarithmic axis where even that lies above it.
function freqAxisOf(log, rate, df, fminOpt, fmaxOpt) {
    const fmax = fmaxOpt > 0 && fmaxOpt < rate / 2 ? fmaxOpt : rate / 2;
    let fmin = log ? Math.max(fminOpt > 0 ? fminOpt : 20, df) : (fminOpt > 0 ? fminOpt : 0);
    if (fmin >= fmax) fmin = log ? Math.max(20, df) : 0;
    if (log && fmin >= fmax) fmin = fmax / 10;
    const lmin = Math.log10(fmin), lmax = Math.log10(fmax);
    const ax = {
        log, fmin, fmax, unit: "Hz",
        frac: f => log ? (Math.log10(f) - lmin) / (lmax - lmin) : (f - fmin) / (fmax - fmin),
        at: u => log ? Math.pow(10, lmin + u * (lmax - lmin)) : fmin + u * (fmax - fmin),
        ticks: [],
    };
    if (log) {
        for (let dec = Math.floor(lmin); dec <= Math.ceil(lmax); dec++) {
            for (let k = 1; k <= 9; k++) {
                const f = k * Math.pow(10, dec);
                if (f < fmin * (1 - 1e-9) || f > fmax * (1 + 1e-9)) continue;
                ax.ticks.push({f, label: logFrequencyLabel(f, Infinity)});
            }
        }
    } else {
        const st = niceStep(fmax - fmin, 10);
        const scale = fmax >= 1000 && st >= 1 ? 1000 : 1;
        if (scale === 1000) ax.unit = "kHz";
        for (let f = Math.ceil(fmin / st) * st; f <= fmax + 1e-9; f += st)
            ax.ticks.push({f, label: fmt(f / scale, st / scale)});
    }
    return ax;
}

// The path of one channel of a scope frame f (values d): minimum-maximum pairs as vertical strokes, or the samples
// joined. X maps a time in s and Y a value in FS to the plot area. With dots (interfaces.md, Section 9.13), each value
// is drawn as a square of 2 px in the stroke's colour, a pair's minimum and maximum as two, and the path is left empty
// for the caller's stroke.
function scopePath(P, X, Y, f, d, dots, range) {
    const c = P.ctx, pairs = (f.flags & 1) !== 0;
    const first = range ? range[0] : 0, end = range ? range[1] : f.points;
    c.beginPath();
    if (dots) {
        for (let i = first; i < end; i++) {
            const t = pairs ? f.x0 + (Math.floor(i / 2) + 0.5) * f.dx : f.x0 + i * f.dx;
            c.rect(P.m.l + X(t) - 1, P.m.t + Y(d[i]) - 1, 2, 2);
        }
        c.fillStyle = c.strokeStyle;
        c.fill();
        c.beginPath();
        return;
    }
    if (f.flags & 1) {  // minimum-maximum pairs
        for (let i = first; i < end; i += 2) {
            const x = P.m.l + X(f.x0 + (i / 2 + 0.5) * f.dx);
            if (i === first) c.moveTo(x, P.m.t + Y(d[i]));
            else c.lineTo(x, P.m.t + Y(d[i]));
            c.lineTo(x, P.m.t + Y(d[i + 1]));
        }
    } else {
        for (let i = first; i < end; i++) {
            const x = P.m.l + X(f.x0 + i * f.dx), y = P.m.t + Y(d[i]);
            if (i === first) c.moveTo(x, y); else c.lineTo(x, y);
        }
    }
}

// The wide frame owns the final grids. They expire with its samples, even when
// the next frame has exactly the same size. Bound retained grids on long X-Y
// acquisitions. A channel over budget still uses the same full reconstruction.
const scopeScratch = [];
const SCOPE_GRID_BYTES = 32 * 1024 * 1024;
function scopeGrid(f, ch) {
    const w = f.wide;
    if (!w.grids) { w.grids = []; w.gridBytes = 0; }
    if (w.grids[ch] !== undefined) return w.grids[ch];
    const data = w.data.subarray(ch * w.points, (ch + 1) * w.points);
    const g = globalThis.ScmBandLimit.grid(data, w.x0, f.dx, scopeScratch);
    if (!g || w.gridBytes + g.y.byteLength <= SCOPE_GRID_BYTES) {
        w.grids[ch] = g;
        if (g) w.gridBytes += g.y.byteLength;
    }
    return g;
}

// The path of channel ch of a scope frame f sent with frames beyond each end of its span (f.wide; interfaces.md, Sections
// 8 and 9.13): the band-limited waveform the samples stand for (bandlimit.js), two points a pixel from t0 to t1 (s), the
// part of the span the plot shows. False, and no path, when the frame is too short for the steps.
function scopeCurvePath(P, X, Y, f, ch, t0, t1) {
    const c = P.ctx;
    c.beginPath();
    const g = scopeGrid(f, ch);
    if (!g) return false;
    const [ra, rb] = globalThis.ScmBandLimit.reach(g);
    const a = Math.max(t0, f.x0, ra), b = Math.min(t1, f.x0 + (f.points - 1) * f.dx, rb);
    if (!(b > a)) return true;
    const n = Math.max(2, Math.ceil(2 * Math.abs(X(b) - X(a))) + 1);
    for (let i = 0; i < n; i++) {
        const t = a + (b - a) * i / (n - 1), x = P.m.l + X(t), y = P.m.t + Y(globalThis.ScmBandLimit.at(g, t));
        if (i === 0) c.moveTo(x, y); else c.lineTo(x, y);
    }
    return true;
}

// The path of one spectrum row d of frame f between the axis limits: where several bins fall in one pixel column, the
// column's lowest and highest value; otherwise the bins joined. With gaps, values of -299 dB or less (not positive)
// leave a gap rather than a plunge.
function spectrumPath(P, ax, X, Y, f, d, gaps) {
    const c = P.ctx;
    c.beginPath();
    let col = null, lo = 0, hi = 0, started = false;
    const flush = () => {
        if (col === null) return;
        const x = P.m.l + col + 0.5;
        if (!started) { c.moveTo(x, P.m.t + Y(hi)); started = true; } else c.lineTo(x, P.m.t + Y(hi));
        if (lo !== hi) c.lineTo(x, P.m.t + Y(lo));
    };
    for (let i = 0; i < f.points; i++) {
        const fr = f.x0 + i * f.dx;
        if (fr < ax.fmin) continue;
        if (fr > ax.fmax) break;
        if (!started && col === null && i > 0 && fr > ax.fmin) {
            const f0 = f.x0 + (i - 1) * f.dx;
            if (f0 < ax.fmin && (!gaps || (d[i - 1] > -299 && d[i] > -299))) {
                const v0 = d[i - 1] + (d[i] - d[i - 1]) * (ax.fmin - f0) / (fr - f0);
                c.moveTo(P.m.l, P.m.t + Y(v0));
                started = true;
            }
        }
        if (gaps && d[i] <= -299) {
            flush();
            col = null;
            started = false;
            continue;
        }
        const xc = Math.floor(X(fr));
        if (xc !== col) { flush(); col = xc; lo = hi = d[i]; }
        else { lo = Math.min(lo, d[i]); hi = Math.max(hi, d[i]); }
    }
    flush();
}

// Compare the same floating-point coordinates as the trace loop. Rounding a quotient
// to get the first bin can include a neighbour at an exactly aligned edge.
function spectrumWindow(f, ax) {
    function bound(edge, after) {
        let lo = 0, hi = f.points;
        while (lo < hi) {
            const i = (lo + hi) >>> 1, hz = f.x0 + i * f.dx;
            if (after ? hz <= edge : hz < edge) lo = i + 1;
            else hi = i;
        }
        return lo;
    }
    return [bound(ax.fmin, false), bound(ax.fmax, true)];
}

// Every shown row shares these runs of bins. Home and zoom map log frequencies
// slightly differently near a pixel boundary. Keep CSS columns, including the
// endpoint on the right, just as in spectrumPath.
function spectrumColumns(old, f, ax, X, width, zoomed) {
    const {points, x0, dx} = f, {fmin, fmax, log} = ax;
    if (old && old.points === points && old.x0 === x0 && old.dx === dx &&
        old.fmin === fmin && old.fmax === fmax && old.log === log &&
        old.width === width && old.zoomed === zoomed) return old;
    const [first, end] = spectrumWindow(f, ax), starts = [], xs = [];
    let last = null;
    for (let i = first; i < end; i++) {
        const col = Math.floor(X(x0 + i * dx));
        if (col !== last) {
            starts.push(i);
            xs.push(col + 0.5);
            last = col;
        }
    }
    starts.push(end);
    return {points, x0, dx, fmin, fmax, log, width, zoomed, starts, xs};
}

// One row of the current frame. Retain only the path in column and level coordinates.
// A gap can split even a single column into several unconnected pieces. For signed
// cross power, the root is monotone, so convert just the extrema. Round as the old
// Float32Array.map did, including both neighbours BEFORE interpolating the left edge.
function spectrumEnvelope(map, d, gaps, gain, path) {
    const {starts, xs, x0, dx, fmin} = map;
    const r = path || {x: [], v: [], line: []};
    let n = 0, started = false;
    const convert = v => gain == null ? v : Math.fround(Math.sign(v) * gain * Math.sqrt(Math.abs(v)));
    function put(x, v) {
        r.x[n] = x;
        r.v[n] = v;
        r.line[n++] = started;
        started = true;
    }
    const first = starts[0];
    if (xs.length && first > 0 && (!gaps || (d[first - 1] > -299 && d[first] > -299))) {
        const a = x0 + (first - 1) * dx, b = x0 + first * dx;
        if (a < fmin && b > fmin) {
            const v = convert(d[first - 1]);
            put(0, v + (convert(d[first]) - v) * (fmin - a) / (b - a));
        }
    }
    for (let j = 0; j < xs.length; j++) {
        const end = starts[j + 1];
        let i = starts[j];
        while (i < end) {
            if (gaps && d[i] <= -299) { started = false; i++; continue; }
            let lo = d[i++], hi = lo;
            while (i < end && !(gaps && d[i] <= -299)) {
                lo = Math.min(lo, d[i]);
                hi = Math.max(hi, d[i++]);
            }
            hi = convert(hi);
            lo = convert(lo);
            put(xs[j], hi);
            if (lo !== hi) put(xs[j], lo);
        }
    }
    r.count = n;
    r.gain = gain;
    r.gaps = gaps;
    return r;
}

function drawSpectrumEnvelope(P, Y, r) {
    const c = P.ctx;
    c.beginPath();
    for (let i = 0; i < r.count; i++) {
        const x = P.m.l + r.x[i], y = P.m.t + Y(r.v[i]);
        if (r.line[i]) c.lineTo(x, y);
        else c.moveTo(x, y);
    }
}

// Integrate one spectrum row d (dBFS per bin, sine-scaled) into IEC 61260-1 base-10 fractional-octave bands
// (1, 3, 6, 12 or 24 bands per octave). Matches scm_client.processing.fractional_octave_bands.
function octaveBands(f, d, enbwBins, bandsPerOctave, fminOpt) {
    const b = Math.max(1, bandsPerOctave | 0);
    const df = f.dx;
    if (!(df > 0) || !(enbwBins > 0) || f.points < 2) return [];
    const fmin = Math.max(fminOpt > 0 ? fminOpt : 20, df);
    const fmax = (f.points - 1) * df;
    if (fmin >= fmax) return [];
    const G = Math.pow(10, 0.3), lnG = Math.log(G);
    const half = Math.pow(G, 0.5 / b);
    const shift = (b % 2 === 0) ? 0.5 : 0;
    const mMin = Math.floor(b * Math.log(fmin / 1000) / lnG - shift) - 1;
    const mMax = Math.ceil(b * Math.log(fmax / 1000) / lnG - shift) + 1;
    const bands = [];
    for (let m = mMin; m <= mMax; m++) {
        const fc = 1000 * Math.pow(G, (m + shift) / b);
        const flo = fc / half, fhi = fc * half;
        if (fhi <= fmin || flo >= fmax) continue;
        const k0 = Math.max(1, Math.floor(flo / df - 0.5));
        const k1 = Math.min(f.points - 1, Math.ceil(fhi / df + 0.5));
        if (k0 > k1) continue;
        let sum = 0;
        for (let k = k0; k <= k1; k++) {
            const ov = Math.max(0, Math.min((k + 0.5) * df, Math.min(fhi, fmax)) - Math.max((k - 0.5) * df, Math.max(flo, 0))) / df;
            if (ov > 0 && d[k] > -299) sum += ov * Math.pow(10, d[k] / 10);
        }
        const db = 10 * Math.log10(Math.max(sum / enbwBins, 1e-30));
        bands.push({fc, flo, fhi, db});
    }
    return bands;
}

// Draw fractional-octave bands as translucent bars with a stepped top outline.
function drawOctaveBands(P, ax, X, Y, bands, color, fillAlpha) {
    const c = P.ctx;
    if (!bands.length) return;
    if (fillAlpha > 0) {
        c.save();
        c.fillStyle = color;
        c.globalAlpha = fillAlpha;
        for (const b of bands) {
            const lo = Math.max(b.flo, ax.fmin), hi = Math.min(b.fhi, ax.fmax);
            if (hi <= lo) continue;
            const x0 = P.m.l + X(lo), x1 = P.m.l + X(hi);
            const y = Math.min(P.m.t + P.ph, Math.max(P.m.t, P.m.t + Y(b.db)));
            c.fillRect(x0, y, Math.max(1, x1 - x0), P.m.t + P.ph - y);
        }
        c.restore();
    }
    c.strokeStyle = color;
    c.lineWidth = 1.5;
    c.beginPath();
    let started = false;
    for (const b of bands) {
        const lo = Math.max(b.flo, ax.fmin), hi = Math.min(b.fhi, ax.fmax);
        if (hi <= lo) continue;
        const x0 = P.m.l + X(lo), x1 = P.m.l + X(hi), y = P.m.t + Y(b.db);
        if (!started) { c.moveTo(x0, y); started = true; } else c.lineTo(x0, y);
        c.lineTo(x1, y);
    }
    if (started) c.stroke();
}

// ---- zooming a plot (interfaces.md, Section 9.8) ---------------------------------------------------------------------
// A page draws a plot over its home range, the range it works out from its settings, Auto and the data. A Zoom kept by
// the plot holds a view instead: for each axis the lowest and highest value shown, in the axis's base units, or null for
// an axis that follows the home range. Each draw the page calls view(home) with its home range and the kinds of its
// axes and draws over what view() returns, working out its grid from that range; xAt and yAt give the value under a
// pixel of the last draw, for cursors. Plots stacked over one axis share a ZoomGroup: one x view and one list of steps.
// While the Zoom button is on, a rectangle dragged over the plot area becomes the view; the button turns off once a
// rectangle has been taken. Nothing is kept in pixels, so a resize or another unit prefix keeps the view.

const ZOOM_MIN_PX = 5;  // a rectangle narrower than this on an axis leaves that axis as it is (a click: neither)
const ZOOM_MIN_FRACTION = 1e-6;  // a view narrower than a millionth of the home range is not taken

// The value at the fraction u of an axis from a to b, and the fraction of a value: linear, or logarithmic (a, b > 0).
function axisValue(range, log, u) {
    const [a, b] = range;
    return log ? a * Math.pow(b / a, u) : a + u * (b - a);
}
function axisFraction(range, log, v) {
    const [a, b] = range;
    return log ? Math.log(v / a) / Math.log(b / a) : (v - a) / (b - a);
}
// Whether a view keeps at least ZOOM_MIN_FRACTION of the home range's width (in decades on a logarithmic axis).
function zoomWideEnough(view, home, log) {
    const w = log ? Math.log(view[1] / view[0]) : view[1] - view[0];
    const hw = log ? Math.log(home[1] / home[0]) : home[1] - home[0];
    return Number.isFinite(w) && w > 0 && w >= ZOOM_MIN_FRACTION * Math.abs(hw);
}

class ZoomGroup {
    constructor() {
        this.members = [];
        this.steps = [];  // the views before each rectangle taken: {x, y: [one per member], y2: [one per member]}
        this.x = null;  // the shared x view, or null
    }
    get zoomed() { return this.x !== null || this.members.some(z => z.yView !== null); }
    snapshot() {
        return {x: this.x && this.x.slice(), y: this.members.map(z => z.yView && z.yView.slice()),
                y2: this.members.map(z => z.yView2 && z.yView2.slice())};
    }
    restore(s) {
        this.x = s.x;
        this.members.forEach((z, i) => { z.yView = s.y[i]; z.yView2 = s.y2 ? s.y2[i] : null; });
    }
    changed() {
        for (const z of this.members) z.refreshButtons();
        for (const z of this.members) if (z.onChange) z.onChange();
    }
    undo() {
        if (!this.steps.length) return;
        this.restore(this.steps.pop());
        this.changed();
    }
    home() {
        this.steps = [];
        this.x = null;
        for (const z of this.members) z.yView = z.yView2 = null;
        this.changed();
    }
}

class Zoom {
    // plot: the Plot; equal: both axes keep one scale (linear axes only); group: a ZoomGroup shared with the plots
    // stacked over the same x axis; onChange: draws the plot (and is called for every plot of the group).
    constructor(plot, {equal = false, group = null, onChange = null} = {}) {
        this.plot = plot;
        plot.zoom = this;
        this.equal = equal;
        this.onChange = onChange;
        this.group = group || new ZoomGroup();
        this.group.members.push(this);
        this.yView = null;
        this.yView2 = null;  // a second y axis's view (home.y2), taken with y from the same rows of pixels
        this.last = null;  // the range of the last draw: {x, y, xlog, ylog, y2, y2log}
        this.homeRange = null;
        this.active = false;
        this.buttons = null;
        this.drag = null;
        this.rect = null;
        const c = plot.canvas;
        if (c && c.addEventListener) {
            // capture: at the canvas these run before the page's own handlers, which a drag of the zoom keeps out
            c.addEventListener("pointerdown", e => this.down(e), {capture: true});
            c.addEventListener("pointermove", e => this.move(e), {capture: true});
            c.addEventListener("pointerup", e => this.up(e), {capture: true});
            c.addEventListener("pointercancel", () => this.drop(false), {capture: true});
        }
        // Escape while Zoom is on is Zoom's: heard in the capture phase, before a page's own Escape (which shuts its
        // dialogs, such as the filter editor holding this plot), and marked handled so that the page leaves it; every
        // plot whose Zoom is on hears it
        this.onKey = e => {
            if (e.key !== "Escape") return;
            e.preventDefault();
            if (this.drag) this.drop(true);
            else this.setActive(false);
        };
    }

    get zoomed() { return this.group.x !== null || this.yView !== null; }

    // The range to draw: home = {x: [a, b], y: [c, d], xlog, ylog}, with y2 and y2log for a second y axis. Returns
    // {x, y, zoomed, xZoomed, yZoomed, y2, y2Zoomed}: the ranges, and whether the plot or each axis is drawn over a
    // view (on equal scales a zoom moves both axes). An x axis that streams (a strip chart) gives its home in absolute
    // time, ending at its newest value: while x is zoomed its view stays, so that the plot stops following time.
    view(home) {
        const xlog = !!home.xlog, ylog = !!home.ylog;
        this.homeRange = {x: home.x.slice(), y: home.y.slice(), xlog, ylog};
        let x = this.group.x ? this.group.x.slice() : home.x.slice();
        let y = this.yView ? this.yView.slice() : home.y.slice();
        if (this.equal && this.zoomed) {  // one scale: the view's centre, the larger value per pixel of the two
            const P = this.plot, cx = (x[0] + x[1]) / 2, cy = (y[0] + y[1]) / 2;
            const u = Math.max((x[1] - x[0]) / P.pw, (y[1] - y[0]) / P.ph);
            x = [cx - u * P.pw / 2, cx + u * P.pw / 2];
            y = [cy - u * P.ph / 2, cy + u * P.ph / 2];
        }
        const y2log = !!home.y2log, y2 = home.y2 ? (this.yView2 ? this.yView2.slice() : home.y2.slice()) : null;
        this.last = {x, y, xlog, ylog, y2, y2log};
        this.refreshButtons();
        const both = this.equal && this.zoomed;
        return {x: x.slice(), y: y.slice(), zoomed: this.zoomed,
                xZoomed: both || this.group.x !== null, yZoomed: both || this.yView !== null,
                y2: y2 && y2.slice(), y2Zoomed: this.yView2 !== null};
    }

    // The value under a pixel of the last draw; px and py count from the canvas's left and top (offsetX, offsetY).
    xAt(px) {
        const L = this.last, P = this.plot;
        return L ? axisValue(L.x, L.xlog, (px - P.m.l) / P.pw) : NaN;
    }
    yAt(py) {
        const L = this.last, P = this.plot;
        return L ? axisValue(L.y, L.ylog, 1 - (py - P.m.t) / P.ph) : NaN;
    }

    // Takes a rectangle of the plot area, r = {l, r, t, b} in pixels from the area's left and top; true if a view was
    // taken (the four rules of Section 9.8, the equal scales, the least width).
    take(r) {
        const P = this.plot, L = this.last, H = this.homeRange;
        if (!L || !H) return false;
        const dx = r.r - r.l, dy = r.b - r.t;
        const useX = dx >= ZOOM_MIN_PX, useY = dy >= ZOOM_MIN_PX;
        if (!useX && !useY) return false;  // a click
        let nx = null, ny = null;
        if (this.equal) {
            const ux = (L.x[1] - L.x[0]) / P.pw, uy = (L.y[1] - L.y[0]) / P.ph;
            const u = Math.max(useX ? dx * ux / P.pw : 0, useY ? dy * uy / P.ph : 0);
            const cx = axisValue(L.x, false, (r.l + r.r) / 2 / P.pw), cy = axisValue(L.y, false, 1 - (r.t + r.b) / 2 / P.ph);
            nx = [cx - u * P.pw / 2, cx + u * P.pw / 2];
            ny = [cy - u * P.ph / 2, cy + u * P.ph / 2];
        } else {
            if (useX) nx = [axisValue(L.x, L.xlog, r.l / P.pw), axisValue(L.x, L.xlog, r.r / P.pw)];
            if (useY) ny = [axisValue(L.y, L.ylog, 1 - r.b / P.ph), axisValue(L.y, L.ylog, 1 - r.t / P.ph)];
        }
        if (nx && !zoomWideEnough(nx, H.x, H.xlog)) return false;
        if (ny && !zoomWideEnough(ny, H.y, H.ylog)) return false;
        this.group.steps.push(this.group.snapshot());
        if (nx) this.group.x = nx;
        if (ny) {
            this.yView = ny;
            // a second y axis takes the same rows of pixels
            if (L.y2) this.yView2 = [axisValue(L.y2, L.y2log, 1 - r.b / P.ph), axisValue(L.y2, L.y2log, 1 - r.t / P.ph)];
        }
        this.group.changed();
        return true;
    }

    undo() { this.group.undo(); }
    home() { this.group.home(); }

    // Drops the view of an axis ("x", "y" or "both") when what it shows changes, and with it the list of steps; draws
    // nothing (the page that calls it draws).
    reset(axis = "both") {
        if (axis !== "y") this.group.x = null;
        if (axis !== "x") this.yView = this.yView2 = null;
        this.group.steps = [];
        for (const z of this.group.members) z.refreshButtons();
    }

    setActive(on) {
        if (this.active === on) return;
        this.active = on;
        if (!on) this.drop(false);
        if (this.plot.canvas && this.plot.canvas.style) this.plot.canvas.style.cursor = on ? "crosshair" : "";
        if (typeof document !== "undefined" && document && document.addEventListener) {
            if (on) document.addEventListener("keydown", this.onKey, true);
            else document.removeEventListener("keydown", this.onKey, true);
        }
        this.refreshButtons();
    }

    refreshButtons() {
        const b = this.buttons;
        if (!b) return;
        const set = (el, attr, v) => { if (el && el.getAttribute && el.getAttribute(attr) !== v) el.setAttribute(attr, v); };
        const dis = (el, on) => { if (el && el.disabled !== on) el.disabled = on; };
        set(b.zoom, "aria-pressed", (this.peers || [this]).some(z => z.active) ? "true" : "false");
        dis(b.undo, !this.group.steps.length);
        dis(b.home, !this.group.zoomed);
    }

    // ---- the rectangle ----
    local(e) {
        const P = this.plot;
        return {x: e.offsetX - P.m.l, y: e.offsetY - P.m.t};
    }
    down(e) {
        if (!this.active || e.button !== 0) return;
        const P = this.plot, p = this.local(e);
        if (p.x < 0 || p.y < 0 || p.x > P.pw || p.y > P.ph) return;
        e.preventDefault();
        e.stopImmediatePropagation();
        if (P.canvas.setPointerCapture) P.canvas.setPointerCapture(e.pointerId);
        this.drag = {x0: p.x, y0: p.y, x1: p.x, y1: p.y};
        this.showRect();
    }
    move(e) {
        if (!this.drag) return;
        const P = this.plot, p = this.local(e);
        this.drag.x1 = Math.min(Math.max(p.x, 0), P.pw);
        this.drag.y1 = Math.min(Math.max(p.y, 0), P.ph);
        this.showRect();
    }
    up(e) {
        if (!this.drag) return;
        e.stopImmediatePropagation();
        this.move(e);
        const d = this.drag;
        this.drop(false);
        const r = {l: Math.min(d.x0, d.x1), r: Math.max(d.x0, d.x1), t: Math.min(d.y0, d.y1), b: Math.max(d.y0, d.y1)};
        this.swallowClick();
        // one rectangle per press of the button, for every plot that shares the button
        if (this.take(r)) for (const z of this.peers || [this]) z.setActive(false);
    }
    // The click the browser sends after the button's release belongs to the rectangle (or to the click that rule 4
    // ignores), not to the page: a page that pins its cursor on a click (Impedance) would otherwise pin it there. It is
    // stopped once, in the capture phase at the canvas, or forgotten after half a second.
    swallowClick() {
        const c = this.plot.canvas;
        if (!c || !c.addEventListener || !c.removeEventListener) return;
        let timer = null;
        const done = () => { c.removeEventListener("click", stop, true); clearTimeout(timer); };
        const stop = e => { e.stopImmediatePropagation(); e.preventDefault(); done(); };
        c.addEventListener("click", stop, true);
        timer = setTimeout(done, 500);
    }
    // Ends a drag without taking it; with off, Zoom turns off too (Escape).
    drop(off) {
        this.drag = null;
        if (this.rect) this.rect.hidden = true;
        if (off) this.setActive(false);
    }
    // The rectangle as an element over the canvas, so that the plot is not drawn again while it moves.
    showRect() {
        const c = this.plot.canvas, host = c && c.parentElement;
        if (!host || typeof document === "undefined" || !document.createElement) return;
        if (!this.rect) {
            if (host.classList) host.classList.add("zoom-host");
            this.rect = document.createElement("div");
            this.rect.className = "zoom-rect";
            host.appendChild(this.rect);
        }
        const P = this.plot, d = this.drag;
        const l = Math.min(d.x0, d.x1), t = Math.min(d.y0, d.y1);
        const s = this.rect.style;
        s.left = (c.offsetLeft + P.m.l + l) + "px";
        s.top = (c.offsetTop + P.m.t + t) + "px";
        s.width = Math.abs(d.x1 - d.x0) + "px";
        s.height = Math.abs(d.y1 - d.y0) + "px";
        this.rect.hidden = false;
    }
}

// The three buttons of a plot's heading (Section 9.8): glyph, title and label.
const ZOOM_BUTTONS = [
    ["zoom", "\uE71E", "Zoom: drag a rectangle over the plot"],
    ["undo", "\uE7A7", "Undo the last zoom"],
    ["home", "\uE80F", "Show the whole range"],
];

// Wires a plot's heading buttons <prefix>-zoom, <prefix>-undo and <prefix>-home to a Zoom, or to a list of Zooms of one
// group whose plots share one heading (each plot then takes the rectangle drawn on it, and Zoom turns off for all once
// one is taken). Where the page's HTML has none, they are made in a span.zoom-tools in the heading of the first plot
// (the .plot-head beside the canvas, else that of the .panel holding it), before its scale controls (.scales), or
// else its first single scale control (.scale), else its window buttons (.caption). Returns what it was given.
function zoomButtons(prefix, zooms) {
    const list = Array.isArray(zooms) ? zooms : [zooms], zoom = list[0];
    const get = id => (typeof document !== "undefined" && document && typeof document.getElementById === "function" ?
        document.getElementById(id) : null);
    const canvas = zoom.plot.canvas;
    const headOf = box => (box && box.querySelector ? box.querySelector(":scope > .plot-head") : null);
    const head = canvas ? headOf(canvas.parentElement) || headOf(canvas.closest && canvas.closest(".panel")) : null;
    if (!get(prefix + "-zoom") && head && typeof document.createElement === "function") {
        const tools = document.createElement("span");
        tools.className = "zoom-tools";
        for (const [part, glyph, text] of ZOOM_BUTTONS) {
            const b = document.createElement("button");
            b.type = "button";
            b.id = prefix + "-" + part;
            b.textContent = glyph;
            b.title = text;
            b.setAttribute("aria-label", text);
            tools.appendChild(b);
        }
        const before = head.querySelector(":scope > .scales") || head.querySelector(":scope > .scale") ||
            head.querySelector(":scope > .caption");
        if (before) head.insertBefore(tools, before); else head.appendChild(tools);
    }
    const buttons = {zoom: get(prefix + "-zoom"), undo: get(prefix + "-undo"), home: get(prefix + "-home")};
    for (const z of list) {
        z.buttons = buttons;
        z.peers = list;
    }
    if (buttons.zoom) buttons.zoom.addEventListener("click", () => {
        const on = !list.some(z => z.active);
        for (const z of list) z.setActive(on);
    });
    if (buttons.undo) buttons.undo.addEventListener("click", () => zoom.undo());
    if (buttons.home) buttons.home.addEventListener("click", () => zoom.home());
    zoom.refreshButtons();
    return zooms;
}

// The grid of any range, so that a page works out its grid from the range it draws. linearTicks: the multiples of a
// 1-2-5 step in [a, b], about n of them. logTicks: on a logarithmic axis, the 1, 2 and 5 of each decade where the range
// spans more than a decade, the 1 to 9 where it spans more than a third of one, and a linear grid below that.
function linearTicks(a, b, n = 5) {
    const step = niceStep(b - a, n), out = [];
    for (let v = Math.ceil(a / step - 1e-9) * step; v <= b + step * 1e-9; v += step)
        out.push(Math.abs(v) < step * 1e-9 ? 0 : v);
    return {step, values: out};
}
function logTicks(a, b) {
    const decades = Math.log10(b / a);
    if (decades < 0.3) return linearTicks(a, b, 5).values;
    const multiples = decades >= 1 ? [1, 2, 5] : [1, 2, 3, 4, 5, 6, 7, 8, 9], out = [];
    for (let e = Math.floor(Math.log10(a)); e <= Math.ceil(Math.log10(b)); e++)
        for (const m of multiples) {
            const v = m * Math.pow(10, e);
            if (v >= a * (1 - 1e-9) && v <= b * (1 + 1e-9)) out.push(v);
        }
    return out;
}
// ---- end of zooming a plot: the section from its heading to here is also in lockin.js, the same text (the user's
// choice; frontend/checks/zoom_logic_check.js checks both copies) ------------------------------------------------------

// The grid of a zoomed frequency axis over `range` (Hz) along a plot's x: logarithmic (zoomFrequencyTicks) or linear
// (a 1-2-5 step, labelled in Hz, or in kHz with "k", to the step).
function zoomFrequencyGrid(P, range, log) {
    const [a, b] = range;
    if (log) {
        for (const [f, label] of zoomFrequencyTicks(a, b, P.pw / Math.log10(b / a)))
            P.gridX(axisFraction(range, true, f) * P.pw, label);
        return;
    }
    const t = linearTicks(a, b, 6);
    for (const f of t.values)
        P.gridX(axisFraction(range, false, f) * P.pw, Math.abs(f) >= 1000 ? fmt(f / 1000, t.step / 1000) + "k" : fmt(f, t.step));
}

// The grid of a zoomed logarithmic frequency axis from a to b Hz: [f, label] for each of logTicks's lines. Over a decade
// or more the labels are those of the whole axis (logFrequencyLabel, which labels the 1, 2 and 5 of a decade where
// there is room); over less, every line has a label, to the decade's digit (3k) or to the linear grid's step (1.25k),
// and Plot.gridX leaves out the labels that would overlap.
function zoomFrequencyTicks(a, b, pixelsPerDecade) {
    const values = logTicks(a, b), decades = Math.log10(b / a);
    if (decades >= 1) return values.map(f => [f, logFrequencyLabel(f, pixelsPerDecade)]);
    const step = decades < 0.3 ? linearTicks(a, b, 5).step : null;
    return values.map(f => {
        const s = step ?? Math.pow(10, Math.floor(Math.log10(f) + 1e-10));
        return [f, f >= 1000 ? fmt(f / 1000, s / 1000) + "k" : fmt(f, s)];
    });
}
