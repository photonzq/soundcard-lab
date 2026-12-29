// The lock-in page (notes/framework/interfaces.md, Sections 8 and 16): settings of the 8 demodulators and 2 PLLs,
// their readouts from the gateway's "lockin" messages, a strip chart and an X-Y plot of the lock-in stream (binary
// frames of kind 4). It shares the gateway, and through it the settings, with the scope and spectrum page; it asks the
// gateway for the lock-in view only. The plot helpers follow those of app.js (same margins, colours and fonts). The
// readouts, statistics and plots show full-scale units, or volts or sound pressure once the user picks them and the
// calibration allows it (interfaces.md, Section 22.6): units.js keeps the choice, and the conversion is made here when
// the values are shown (demodUnits).
"use strict";

const $ = id => document.getElementById(id);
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
const allPlots = [];  // the page's plots (Plot), whose backdrops follow the light or dark setting
// theme_boot.js raises "scm-theme" whenever the page's theme changes, by the user's choice or by the system's setting
// (framework_plan.md, Section 165.7): the colours are read again and the plots drawn again
if (typeof document !== "undefined" && typeof document.addEventListener === "function")
    document.addEventListener("scm-theme", () => {
        cssCache.clear();
        for (const P of allPlots) P.backdrop = ScmDisplay.backdropOf(P.canvas);
        if (typeof requestDraw === "function") requestDraw();
    });
const FONT = '12px "Cascadia Mono", Consolas, monospace';  // values and plot text in a fixed-width font (style.css)

// The centre of a crisp line one CSS pixel wide at v (CSS pixels of a canvas drawn at dpr device pixels to one): a line
// an odd number of device pixels wide on a device pixel's centre, an even number on a pixel's edge, so at most half a
// device pixel from v and no further to one side than to the other (interfaces.md, Section 9.2). Rounding to whole CSS
// pixels and adding a half put a line up to a whole pixel below or right of its value, so that a trace at a grid
// line's value showed beside it.
function lineAt(v, dpr = 1) {
    const r = dpr > 0 ? dpr : 1, w = Math.max(1, Math.round(r)), d = v * r;
    return (w % 2 ? Math.floor(d) + 0.5 : Math.round(d)) / r;
}
const KIND_LOCKIN = 4;
const LI_DEMODS = 8, LI_PLLS = 2, LI_MAX_FRAMES = 100000;
// A frame of the lock-in stream: X and Y of each demodulator, then four values of each PLL, its frequency as two
// 32-bit parts, its lock and its phase error (interfaces.md, Section 16.2; framework_plan.md, Section 92).
const LI_PLL_BASE = 2 * LI_DEMODS, LI_PLL_COLS = 4;
const LI_TONES = 4;  // generator tones a demodulator can follow, 1 to 4 (the engine's kMaxTones, gen_commands.h)
const COLOURS = ["--ch1", "--ch2", "--ch3", "--ch4", "--cross", "--marker"];
const INPUT_TEXT = {single: "", difference: "-"};

let ws = null;
let delta = null, outChannels = 0;  // the gateway's offset record (state field delta) and the output's channels
let lastState = null;  // the state message last shown, for its replies' origin (replies.js)
let snap = null, cfg = null, loaded = -1, pllLoaded = -1, lastPhase = null, holding = false;
// The plots' history: a ring buffer of typed arrays, so that a new frame allocates nothing and dropping the oldest moves
// nothing. t holds the time (s) of each slot, the output's capture index over the capture rate (interfaces.md, Section
// 16.2), d the spacing of that frame's stream (1 / its output rate), v the frame's ch values (X and Y of each
// demodulator, NaN for one that is off) at slot * ch; n frames are held, the newest just before head. The ring keeps
// the newest LI_MAX_FRAMES frames whatever the strip chart's span and the X-Y persistence, so that narrowing them and
// widening them again loses nothing; its capacity starts small and doubles as frames come, up to LI_MAX_FRAMES. A new
// output rate keeps the frames: each keeps its own spacing, by which a line breaks where frames are missing. total
// counts the frames taken since the history last started afresh, so that frame i (0 the oldest held) is the history's
// frame number total - n + i whatever slot it is in, and gen counts the fresh starts (Clear, the capture starting
// again, another layout): the X-Y plot keeps results per block of frames by these two (xyExtent). heldTotal: total
// when Hold was pressed, the plots showing the frames up to it (viewN). restart: the time and cause of the last start
// afresh that Clear did not make, for the strip chart's heading.
const chart = {rate: 0, ch: 0, cap: 0, head: 0, n: 0, total: 0, gen: 0, heldTotal: 0, restart: null,
               t: new Float64Array(0), d: new Float32Array(0), v: new Float32Array(0)};
const slotOf = i => (chart.head - chart.n + i + chart.cap) % chart.cap;  // i: 0 the oldest frame held, n - 1 the newest
const histT = i => chart.t[slotOf(i)];
const histV = (i, c) => chart.v[slotOf(i) * chart.ch + c];

function histClear() { chart.n = 0; chart.head = 0; chart.total = 0; chart.heldTotal = 0; chart.gen++; }

// The frames the plots show: all held, or while held those up to the moment of Hold (frames 0 to viewN() - 1).
function viewN() { return holding ? Math.max(0, chart.n - (chart.total - chart.heldTotal)) : chart.n; }

// Room for `need` frames: a larger buffer with the held frames copied over in order, the oldest at slot 0.
function histGrow(need) {
    const cap = Math.min(LI_MAX_FRAMES, Math.max(need, 2 * chart.cap, 1024));
    if (cap <= chart.cap) return;
    const t = new Float64Array(cap), d = new Float32Array(cap), v = new Float32Array(cap * chart.ch);
    for (let i = 0; i < chart.n; i++) {
        const s0 = slotOf(i);
        t[i] = chart.t[s0];
        d[i] = chart.d[s0];
        v.set(chart.v.subarray(s0 * chart.ch, (s0 + 1) * chart.ch), i * chart.ch);
    }
    Object.assign(chart, {t, d, v, cap, head: chart.n % cap});
}

// The first frame at or after time t0 (n if none): the times rise from the oldest frame to the newest.
function histFirstAt(t0) {
    let lo = 0, hi = chart.n;
    while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (histT(mid) < t0) lo = mid + 1; else hi = mid;
    }
    return lo;
}

// ---- plot helpers ---------------------------------------------------------------------------------------------------

// Text widths in the plots' font, measured once each: every text on the canvases is written in FONT, so a width
// depends on the text alone, and measureText for every label of every frame drawn was a cost of its own on a slow
// computer. The texts come from a small set (tick labels, units, the angles), but a stale line carries the time of
// day, so the table is emptied when it has grown large; the font is set before a text is measured, so that a width
// is never taken in another one.
const textWidths = new Map();
function textWidth(ctx, text) {
    let w = textWidths.get(text);
    if (w === undefined) {
        if (textWidths.size >= 4096) textWidths.clear();
        ctx.font = FONT;
        const tm = ctx.measureText(text);
        w = tm && tm.width ? tm.width : 0;
        textWidths.set(text, w);
    }
    return w;
}

// A grid value within a rounding error of the plot area's edge, on the edge (the same as plot.js): a step counted from
// elsewhere can end a hair outside it, where lineAt puts the line a whole device pixel beyond the edge, outside the
// plot area (framework_plan.md, Section 152).
function onEdge(v, size) {
    return Math.abs(v) < 1e-6 ? 0 : Math.abs(v - size) < 1e-6 ? size : v;
}

// The screen's own density, and one drawing context standing for several (the same as plot.js; framework_plan.md,
// Section 153): a property set or a method called on it is set or called on each, a read or a method's value is the
// first's.
function screenRatio() {
    return typeof ScmDisplay !== "undefined" && typeof ScmDisplay.screenRatio === "function" ? ScmDisplay.screenRatio()
        : (globalThis.devicePixelRatio || 1);
}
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

class Plot {
    // The canvas is opaque and painted with the colour behind it (backdropOf), and its pixels per CSS pixel follow the
    // display settings (display.js: one in low-power drawing), whose change resizes it and draws it again, as plot.js
    // does.
    // keepAxes: only the plot area painted at each draw, the margins only when what they hold changed (plot.js, Plot;
    // interfaces.md, Section 9.9)
    // tiles (the same as plot.js; framework_plan.md, Section 153): under low-power drawing on a denser screen the plot
    // area on a canvas of its own at low-power drawing's density and the margins on canvases at the screen's, side by
    // side over the plot's canvas, which stays for the pointer; false for a plot whose axes are not its margins (the
    // X-Y and polar plots lay theirs around a square inside the plot area). ctx draws into the plot area, mctx into the
    // margins, actx into both; one context without tiles.
    constructor(canvas, marginRight, name, {keepAxes = false, tiles = true} = {}) {
        this.canvas = canvas;
        this.name = name;  // its name for requestDraw
        (globalThis.ScmPlots ??= []).push(this);  // for the picture of a plot (capture.js; framework_plan.md, Section 170)
        this.keepAxes = keepAxes;
        this.allowTiles = tiles;
        this.marginSig = null;  // what the margins hold as painted last (paintMargins)
        this.outsideNow = this.outsideLast = false;
        this.own = canvas.getContext("2d", {alpha: false});  // the canvas's own context
        this.ctx = this.mctx = this.actx = this.own;
        this.tiles = null;
        this.tileKey = "";
        this.m = {l: 60, r: marginRight, t: 20, b: 30};  // the unit of y above the plot area
        allPlots.push(this);
        // drawn at once after a resize, which emptied the canvas (display.js, now)
        new ResizeObserver(() => { this.resize(); requestDraw(this.name, true); }).observe(canvas);
        ScmDisplay.onChange(() => {
            if (this.dpr === ScmDisplay.pixelRatio() && this.mdpr === (this.tiles ? screenRatio() : this.dpr)) return;
            this.resize();
            requestDraw();
        });
        this.resize();
    }

    resize() {
        const r = this.canvas.getBoundingClientRect();
        this.dpr = ScmDisplay.pixelRatio();  // the plot area's
        this.mdpr = screenRatio();           // the margins' with tiles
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
        this.split(this.allowTiles && this.mdpr > this.dpr + 1e-9);
        if (!this.tiles) this.mdpr = this.dpr;
    }

    // The tiles made or taken away (the same as plot.js, split).
    split(on) {
        const host = this.canvas.parentElement;
        on = on && !!host && typeof document !== "undefined" && typeof document.createElement === "function" &&
            typeof this.canvas.after === "function";
        if (!on) {
            if (this.tiles) {
                for (const t of Object.values(this.tiles)) t.cv.remove();
                this.tiles = null;
                this.canvas.style.opacity = "";
            }
            this.ctx = this.mctx = this.actx = this.own;
            this.tileKey = "";
            return;
        }
        if (!this.tiles) {
            if (host.classList) host.classList.add("zoom-host");
            this.tiles = {};
            let after = this.canvas;
            for (const name of ["plot", "top", "bottom", "left", "right"]) {
                const cv = document.createElement("canvas");
                cv.className = "plot-tile";
                cv.setAttribute("aria-hidden", "true");
                after.after(cv);
                after = cv;
                this.tiles[name] = {cv, g: cv.getContext("2d", {alpha: false})};
            }
            this.canvas.style.opacity = "0";
            const T = this.tiles;
            this.ctx = T.plot.g;
            this.mctx = fanContext([T.top.g, T.bottom.g, T.left.g, T.right.g]);
            this.actx = fanContext([T.plot.g, T.top.g, T.bottom.g, T.left.g, T.right.g]);
        }
        this.tileKey = "";
        this.layoutTiles();
    }

    // The tiles placed and sized (the same as plot.js, layoutTiles): the plot area's inside the frame, the margins'
    // around it with the frame's one CSS pixel, on whole pixels of the screen; true when they changed, which empties them.
    layoutTiles() {
        if (!this.tiles) return false;
        const c = this.canvas, sd = this.mdpr, snap = v => Math.round(v * sd) / sd;
        const ox = c.offsetLeft || 0, oy = c.offsetTop || 0, W = this.w, H = this.h;
        const L = snap(this.m.l + 1), T = snap(this.m.t + 1);
        const R = Math.max(L, snap(this.m.l + this.pw - 1)), B = Math.max(T, snap(this.m.t + this.ph - 1));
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
            t.g.setTransform(sx, 0, 0, sy, -x0 * sx, -y0 * sy);
            t.g.fillStyle = this.backdrop;
            t.g.fillRect(x0, y0, w, h);
        };
        const P = this.tiles;
        place(P.plot, L, T, R, B, this.dpr);
        place(P.top, 0, 0, W, T, sd);
        place(P.bottom, 0, B, W, H, sd);
        place(P.left, 0, T, L, B, sd);
        place(P.right, R, T, W, B, sd);
        this.marginSig = null;
        return true;
    }

    // The band that begin() paints again at every frame under keepAxes and paintMargins leaves alone (the same as
    // plot.js): whole device pixels from one CSS pixel before the plot area's near edges to one past its far ones, which
    // holds the grid's lines at the edges, so that no stroke of a frame piles up in the margins (framework_plan.md,
    // Section 152).
    band() {
        const d = this.dpr > 0 ? this.dpr : 1;
        return {L: Math.floor((this.m.l - 1) * d) / d, T: Math.floor((this.m.t - 1) * d) / d,
                R: Math.ceil((this.m.l + this.pw + 1) * d) / d, B: Math.ceil((this.m.t + this.ph + 1) * d) / d};
    }

    get pw() { return Math.max(1, this.w - this.m.l - this.m.r); }
    get ph() { return Math.max(1, this.h - this.m.t - this.m.b); }

    begin() {
        if (this.tiles) this.layoutTiles();  // the margins may have changed (labelMargin) or the canvas moved
        const c = this.ctx;
        this.lastLabelY = this.lastLabelXEnd = undefined;  // label thinning starts afresh (roomX, roomY)
        this.outsideLast = this.outsideNow;  // the last frame drew into the margins besides them (stale)
        this.outsideNow = false;
        if (this.keepAxes) {
            // only the plot area (interfaces.md, Section 9.9); the backdrop first over the band around it (band()), so
            // that its anti-aliased edges and the grid's lines at its edges come out as a full repaint gives them
            this.marginOps = [];
            this.marginLate = [];
            this.framed = false;
            if (this.tiles) {  // the plot area's own canvas, painted whole (Section 153)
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
        c.strokeStyle = cssVar("--grid"); c.lineWidth = 1;
        c.beginPath(); c.moveTo(X, this.m.t); c.lineTo(X, this.m.t + this.ph); c.stroke();
        if (!this.roomX(X, label)) return;
        if (this.keepAxes) { this.marginOps.push(["t", label, X, this.m.t + this.ph + 6, "center", "top"]); return; }
        this.marginDraw(["t", label, X, this.m.t + this.ph + 6, "center", "top"]);
    }

    gridY(y, label) {
        const c = this.ctx, Y = lineAt(this.m.t + onEdge(y, this.ph), this.dpr);
        c.strokeStyle = cssVar("--grid"); c.lineWidth = 1;
        c.beginPath(); c.moveTo(this.m.l, Y); c.lineTo(this.m.l + this.pw, Y); c.stroke();
        if (!this.roomY(Y)) return;
        if (this.keepAxes) { this.marginOps.push(["t", label, this.m.l - 6, Y, "right", "middle"]); return; }
        this.marginDraw(["t", label, this.m.l - 6, Y, "right", "middle"]);
    }

    // Label thinning (usability review 4.1; the same as plot.js): a label keeps 16 px from the last y label, or 6 px
    // from the last x label; the grid line itself is always drawn.
    roomY(Y) {
        if (this.lastLabelY !== undefined && Math.abs(Y - this.lastLabelY) < 16) return false;
        this.lastLabelY = Y;
        return true;
    }

    roomX(X, label) {
        const w = textWidth(this.ctx, label) || 7 * String(label).length;
        if (this.lastLabelXEnd !== undefined && Math.abs(X - this.lastLabelX) < (w + this.lastLabelW) / 2 + 6)
            return false;
        this.lastLabelX = X; this.lastLabelW = w; this.lastLabelXEnd = X + w / 2;
        return true;
    }

    // The frame around the plot area, on g.
    strokeFrame(g) {
        g.strokeStyle = cssVar("--frame"); g.lineWidth = 1;
        g.strokeRect(this.m.l + 0.5, this.m.t + 0.5, this.pw - 1, this.ph - 1);
    }

    frame(xUnit, yUnit) {
        // with tiles the frame lies in the margins' tiles, and under keepAxes comes with them (paintMargins)
        if (!(this.tiles && this.keepAxes)) this.strokeFrame(this.mctx);
        const units = [["t", yUnit, this.m.l, 4, "left", "top"],
                       ["t", xUnit, this.m.l + this.pw, this.m.t + this.ph + 18, "right", "top"]];
        if (this.keepAxes) this.paintMargins(units);
        else for (const op of units) this.marginDraw(op);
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

    clip() {
        this.ctx.save();
        this.ctx.beginPath();
        this.ctx.rect(this.m.l, this.m.t, this.pw, this.ph);
        this.ctx.clip();
    }

    unclip() { this.ctx.restore(); }

    message(text) {
        const c = this.ctx;
        c.fillStyle = cssVar("--text-disabled"); c.textAlign = "center"; c.textBaseline = "middle";
        c.fillText(text, this.m.l + this.pw / 2, this.m.t + this.ph / 2);
    }

    // A plot the user has held: "held" at the top right of the plot area in the caution colour (usability review
    // 6.8; the same as plot.js).
    held(text = "held") {
        const c = this.ctx;
        c.font = FONT;
        const w = (textWidth(c, text) || 7 * text.length) + 12;
        const x = this.m.l + this.pw - w - 4;
        c.fillStyle = cssVar("--plot");
        c.fillRect(x, this.m.t + 2, w, 18);
        c.fillStyle = cssVar("--warning");
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(text, x + 6, this.m.t + 5);
    }

    // A plot drawn over a zoom's view (interfaces.md, Section 9.8): "zoomed" in the secondary text colour on the plot
    // area's colour, its box's right edge at `right` and its top at `top` (by default the plot area's top right, where
    // the caller leaves room for "held"; plot.js puts it at the top left, which the strip chart's names take here).
    zoomedMark(right = this.m.l + this.pw - 4, top = this.m.t + 2) {
        const c = this.ctx, text = "zoomed";
        c.font = FONT;
        const w = (textWidth(c, text) || 7 * text.length) + 12;
        c.fillStyle = cssVar("--plot");
        c.fillRect(right - w, top, w, 18);
        c.fillStyle = cssVar("--text2");
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(text, right - w + 6, top + 3);
    }

    // Data that stopped coming: a line at the top of the plot area in the error colour over the last picture
    // (usability review 3.1; the same as plot.js). Of several texts, the first whose box fits the canvas, so that a
    // small canvas takes a shorter one rather than cutting it at its edges (ui_audit.md, LCK-21), the last otherwise;
    // the box centred over the plot area, or moved towards the canvas's middle as far as it needs to stay inside.
    stale(...texts) {
        const c = this.ctx;
        c.font = FONT;
        const width = t => (textWidth(c, t) || 7 * t.length) + 12;
        const text = texts.find(t => width(t) <= this.w - 4) ?? texts[texts.length - 1];
        const w = width(text);
        const x = Math.min(Math.max(this.m.l + this.pw / 2, w / 2 + 2), this.w - w / 2 - 2);
        const beyond = x - w / 2 < this.m.l || x + w / 2 > this.m.l + this.pw;
        const g = this.tiles && beyond ? this.actx : c;  // with tiles, a line beyond the plot area in both
        const draw = () => {
            const c = g;
            c.font = FONT;
            c.fillStyle = cssVar("--plot");
            c.fillRect(x - w / 2, this.m.t + 2, w, 18);
            c.fillStyle = cssVar("--error");
            c.textAlign = "center"; c.textBaseline = "top";
            c.fillText(text, x, this.m.t + 5);
        };
        // keepAxes: a line beyond the plot area reaches into the margins, which the next frame paints again; before
        // frame() it waits until the margins are painted (paintMargins)
        if (this.keepAxes && (x - w / 2 < this.m.l || x + w / 2 > this.m.l + this.pw)) {
            this.outsideNow = true;
            if (!this.framed) { this.marginLate.push(draw); return; }
        }
        draw();
    }
}

function niceStep(range, n) {
    const raw = range / n, p = Math.pow(10, Math.floor(Math.log10(raw))), f = raw / p;
    return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
}

function fmt(v, step) {
    return Engineering.tick(v, step);
}

// The grid lines of an axis from lo to hi, `step` apart, each with its label: [[value, label], ...]. The values stay
// in the axis's base unit, where the plot places them; the labels are written in units of `scale`, the axis's SI
// prefix (axisScale), so that an axis in volts reads 2 with mV in its unit rather than 0.002 with V.
function ticks(lo, hi, step, scale = 1) {
    const out = [];
    for (let y = Math.ceil(lo / step - 1e-9) * step; y <= hi + step * 1e-9; y += step)
        out.push([y, fmt(y / scale, step / scale)]);
    return out;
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

// A value in a unit written with an SI prefix (units.js, CalUnits.prefix), where a row's values lie between about 1
// and 1000: a plain decimal, which is what the prefix is for, with the five significant digits that sciText gives.
// The decimals come from `ref`, the row's largest magnitude in the prefixed unit, so that the values of a row end at
// the same digit and X and Y read to R's precision; without a ref (no value yet) four, and never more than seven.
function prefixedText(v, ref) {
    const dec = ref > 0 && Number.isFinite(ref) ? Math.min(7, Math.max(0, 4 - Math.floor(Math.log10(ref)))) : 4;
    return fixedText(v, dec);
}

// A standard deviation in its row's prefixed unit: five significant digits of its own, since a deviation is often far
// smaller than the mean beside it; a plain decimal while it is at least a thousandth of the unit, sciText below,
// where a decimal would need more than seven places.
const devText = v => v >= 1e-3 || v === 0 ? prefixedText(v, v) : sciText(v);

// Automatic axis ranges in nice steps, with hysteresis, as in plot.js: niceCeil rounds up to 1, 2 or 5 times a power
// of ten; niceRange gives `div` grid steps of one such size, centred on the data, holding lo to hi with some room, and
// keeps the previous range `prev` while it still holds the data and the data fill at least a third of it.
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

// ---- copying values (usability review 7) -------------------------------------------------------------------------
// The snapshot comes ten times a second. So that a value can be selected and copied, a readout the user has selected
// text in is left as it is until the selection goes, and otherwise only the text and attributes that changed are
// written, in the page's own elements, which stay.
//
// Whether the document holds a selection at all is kept from the selectionchange event, so that the common case, no
// selection, costs no call of getSelection for every readout of every snapshot (it was a measurable share of the page's
// work; performance_review.md, The pages on weak computers). A selection only arises with that event, so the flag is
// set there and cleared by the first check that finds none; without the event every check asks.
let selectionAny = typeof document.addEventListener !== "function";
if (!selectionAny) document.addEventListener("selectionchange", () => { selectionAny = true; });
function selectionIn(el) {
    if (!selectionAny) return false;
    const s = typeof getSelection === "function" ? getSelection() : null;
    if (!s || s.isCollapsed || !s.rangeCount) {
        if (typeof document.addEventListener === "function") selectionAny = false;
        return false;
    }
    if (typeof el.contains !== "function") return false;
    return el.contains(s.anchorNode) || el.contains(s.focusNode);
}

// Writes that change nothing are not made: the state comes about twice a second and the snapshot ten times, and a
// write of the same text, class or flag still makes the browser check styles and layout again. setText changes the
// text of an element holding one text node in place, as the morphing it replaced did; setHtml keeps the HTML it last
// wrote, so that unchanged numbers in boxes are not parsed again.
function setText(el, text) {
    if (el.textContent === text) return;
    const n = el.firstChild;
    if (n && n.nodeType === 3 && !n.nextSibling) n.data = text; else el.textContent = text;
}
function setProp(el, prop, v) {
    if (el[prop] !== v) el[prop] = v;
}
function setValue(el, v) {
    if (String(el.value) !== String(v)) el.value = v;
}
function setHtml(el, html) {
    if (el.scmHtml === html) return;
    el.innerHTML = html;
    el.scmHtml = html;
}

// A table written in place (the readout and statistics tables): its rows are laid out anew only when `key`, which
// names the rows (the demodulators that are on), changes, or when the table does not hold the rows laid out last;
// otherwise each cell [text, class, title] of `rows` is written where it differs from what was written there before.
// js: the demodulator of each row, whose colour its number takes (tableRow); build: how a row is laid out. A table the
// user has selected text in is left as it is, asked once per table and snapshot.
function showTable(t, key, rows, js, build = tableRow) {
    if (selectionIn(t.el)) return;
    const kids = t.el.childNodes;
    if (key !== t.key || kids.length !== t.trs.length || (t.trs.length && kids[0] !== t.trs[0])) {
        t.trs = rows.map((cells, r) => build(cells, js[r]));
        t.el.replaceChildren(...t.trs);
        t.cells = rows.map((cells, r) => cells.map(([text = "", cls = "", title = ""], i) =>
            ({td: t.trs[r].childNodes[i], text, cls, title})));
        t.key = key;
        return;
    }
    for (let r = 0; r < rows.length; r++)
        for (let i = 0; i < rows[r].length; i++) {
            const [text = "", cls = "", title = ""] = rows[r][i], c = t.cells[r][i];
            if (c.text !== text) { setText(c.td, text); c.text = text; }
            if (c.cls !== cls) { c.td.className = cls; c.cls = cls; }
            if (c.title !== title) { c.td.title = title; c.title = title; }
        }
}

// Lines of a readout written in place (the PLLs', the fast demodulators' and the controller's): laid out anew by
// build(k), k from 0 to count - 1, only when `key` changes (which lines there are) or the element does not hold the
// nodes laid out last; build returns the line's nodes ({nodes: [...]}) and the parts the caller writes, which
// liveLines returns. s keeps what was laid out: {key, nodes, parts}.
function liveLines(el, s, key, count, build) {
    const kids = el.childNodes;
    if (key !== s.key || kids.length !== s.nodes.length || (s.nodes.length && kids[0] !== s.nodes[0])) {
        s.parts = [];
        s.nodes = [];
        for (let k = 0; k < count; k++) {
            const p = build(k);
            s.parts.push(p);
            s.nodes.push(...p.nodes);
        }
        el.replaceChildren(...s.nodes);
        s.key = key;
    }
    return s.parts;
}

// The colour of demodulator j wherever it is drawn or listed, whatever else is on (usability review 6.7).
const colourOf = j => COLOURS[j % COLOURS.length];

// Scale controls in a plot's heading (interfaces.md, Section 9.2), as in plot.js: "-" and "+" around the value in force,
// stepping through 1, 2 and 5 times the powers of ten, and for a y axis an Auto button. steps125 lists the 1-2-5 values
// from lo to hi, ascending, each rounded to one significant digit.
function steps125(lo, hi) {
    const out = [];
    for (let e = Math.floor(Math.log10(lo)) - 1; e <= Math.ceil(Math.log10(hi)); e++)
        for (const m of [1, 2, 5]) {
            const v = Number((m * Math.pow(10, e)).toPrecision(1));
            if (v >= lo * (1 - 1e-9) && v <= hi * (1 + 1e-9)) out.push(v);
        }
    return out;
}

// One step: the first value of the ascending list above `cur` (dir > 0) or the last below it (dir < 0), or null past
// the end. `cur` need not be in the list: a typed span, or the range Auto drew, steps to the next 1-2-5 value.
function scaleStep(values, cur, dir) {
    if (!(cur > 0)) return null;
    if (dir > 0) {
        for (const v of values) if (v > cur * (1 + 1e-9)) return v;
        return null;
    }
    for (let i = values.length - 1; i >= 0; i--) if (values[i] < cur * (1 - 1e-9)) return values[i];
    return null;
}

// A scale control's behaviour (plot.js has the full description): buttons `${id}-dn` and `${id}-up`, the value's box
// `${id}-val` where no input field shows the value, and `${id}-auto` for a y axis. o: values(), get() (a number or
// "auto"), set(v), text(v), auto() (the value Auto draws now, or null), fixed() and fixedText for an axis whose scale
// is fixed for now. It returns refresh(), which the page calls whenever it draws the plot.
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
            o.text ? o.text(cur) : "";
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

// Puts a value in a field of the page as a person would: the field's own change handlers do the rest.
function setField(el, v) {
    el.value = String(v);
    if (typeof Event === "function" && el.dispatchEvent) el.dispatchEvent(new Event("change"));
}

// A text cut with an ellipsis to fit `width` pixels in the plots' font, as the canvas measures it (as sweeps.js has it;
// ui_audit.md, LCK-21); the widths from textWidth, so that the search measures each candidate once a session. Named
// apart from fitText above, which fits a number to its box of characters.
function fitCanvasText(ctx, text, width) {
    const fits = t => textWidth(ctx, t) <= width;
    if (fits(text)) return text;
    let lo = 0, hi = text.length;  // the longest start of the text that fits with the ellipsis
    while (lo < hi) {
        const mid = (lo + hi + 1) >> 1;
        if (fits(text.slice(0, mid).trimEnd() + "…")) lo = mid; else hi = mid - 1;
    }
    return lo ? text.slice(0, lo).trimEnd() + "…" : "";
}

// The left margin a plot needs for its y labels (ui_audit.md, LCK-21): the widest label as the canvas measures it in
// the plots' font, the 6 px between a label and the axis and 4 px to the canvas's edge; at least the 60 px the plots
// have always had, so that a plot whose labels fit stays as it was. The margin is kept per canvas until its labels
// change, which they do only when the range does.
// With a key, naming what the axis shows (its quantity and unit, the history or run it draws, home or zoomed), the
// margin never shrinks while the key stays the same: labels whose width changes as an automatic range follows the data
// (a minus sign, one digit more) would otherwise move the plot area sideways at a draw, and with it the x axis and the
// grid, which the user saw "dither" (interfaces.md, Section 9.9). Another key, after a deliberate change, starts from
// its own labels again.
const margins = new WeakMap();  // per canvas context: {labels, least, margin} of the last call
const keptMargins = new WeakMap();  // per canvas context: key -> the widest margin drawn under it
function labelMargin(ctx, labels, least = 60, key) {
    const last = margins.get(ctx);
    let margin;
    if (last && last.least === least && last.labels.length === labels.length &&
        last.labels.every((text, i) => text === labels[i])) {
        margin = last.margin;
    } else {
        let widest = 0;
        for (const text of labels) widest = Math.max(widest, textWidth(ctx, text));
        margin = Math.max(least, Math.ceil(widest) + 10);
        margins.set(ctx, {labels: labels.slice(), least, margin});
    }
    if (key === undefined) return margin;
    let kept = keptMargins.get(ctx);
    if (!kept || (kept.size > 64 && !kept.has(key))) keptMargins.set(ctx, kept = new Map());
    const held = Math.max(margin, kept.get(key) || 0);
    kept.set(key, held);
    return held;
}

// Numbers as a list in words: "3", "3 and 5", "3, 5 and 6".
const andList = xs => xs.length < 2 ? xs.join("") : `${xs.slice(0, -1).join(", ")} and ${xs[xs.length - 1]}`;


function num(id, d) {
    const v = parseFloat($(id).value);
    return isFinite(v) ? v : d;
}

const g = (v, n) => Number.isFinite(v) ? v.toPrecision(n || 5) : "-";  // settings and messages, not live values
const dbfs = v => v > 0 ? (20 * Math.log10(v)).toFixed(2) : "-inf";
// An rms value in dBFS as the rest of the program gives it: 20 log10(sqrt(2) x), a full-scale sine at 0 dBFS (AES17;
// interfaces.md, Section 19.1). For fnum, -Infinity shows as "-inf".
const dbOf = v => v > 0 ? 20 * Math.log10(Math.SQRT2 * v) : -Infinity;
const dbRatio = v => v > 0 ? 20 * Math.log10(v) : -Infinity;  // a ratio of two demodulators in dB, without the sqrt(2)
const deg = rad => rad * 180 / Math.PI;
let stripAuto = null, polarAuto = null, phasorAuto = null;  // automatic ranges last drawn, kept while they fit
// The strip chart's y scale from its heading: "auto", or a number v, the axis then spanning -v to v for X and Y and
// 0 to v for R (theta keeps -180 to 180 degrees). The number is in the linear unit of the system chosen when it was
// set (FS, V or Pa: stripScaleIn); another system puts the scale back to Auto (CalUnits.onChange, at the end).
let stripScale = "auto", stripScaleIn = "FS";
const STRIP_SCALES = steps125(1e-9, 10);
const STRIP_SPANS = steps125(1, 10000);  // the strip chart's time span (s): the field's least value is 1 s
let refreshStripX = () => {}, refreshStripY = () => {};  // set with the controls, at the end of the file
const strip = new Plot($("li-strip"), 14, "strip", {keepAxes: true});  // it streams: its margins kept (Section 9.9)
// the X-Y and polar plots lay their axes around a square inside the plot area: no tiles (Section 153)
const polar = new Plot($("li-polar"), 14, "polar", {tiles: false});
const phasor = new Plot($("li-phasor"), 8, "phasor", {tiles: false});
// Zooming (interfaces.md, Section 9.8): the strip chart, whose time streams (its view is kept in the history's times,
// so that a zoomed chart stops following), and the X-Y and phasor plots on equal scales in their squares, whose places
// their zooms read from a stand-in updated at each drawing.
const stripZoom = zoomButtons("li-strip", new Zoom(strip, {onChange: () => requestDraw("strip")}));
const polarSquare = {canvas: polar.canvas, m: {l: 0, t: 0}, pw: 1, ph: 1};
const polarZoom = zoomButtons("li-polar", new Zoom(polarSquare, {equal: true, onChange: () => requestDraw("polar")}));
const phasorSquare = {canvas: phasor.canvas, m: {l: 0, t: 0}, pw: 1, ph: 1};
const phasorZoom = zoomButtons("li-phasor", new Zoom(phasorSquare, {equal: true, onChange: () => requestDraw("phasor")}));
let stripAxes = null, polarUnit = null, phasorUnit = null;  // what the zoomed axes showed when last drawn
// The right edge for "zoomed" at a plot's top right: left of "held" while the plots are held.
const zoomedRight = P => P.m.l + P.pw - 4 - (holding ? (textWidth(P.ctx, "held") || 28) + 16 : 0);
phasor.m = {l: 8, r: 8, t: 8, b: 8};
const EMPTY_PLOT = "no lock-in output yet";  // the one text of the three plots while they have nothing (LCK-32)

// ---- messages -------------------------------------------------------------------------------------------------------

// Returns whether the message went to the gateway, so that a form says "not applied" until its change was sent. A
// change that could not be sent is said on the reply line `line` of the panel that sent it, as the Files and
// Calibration pages say it, and held there until that panel's next request (ui_audit.md, LCK-28), and in the header's
// status line (header.js), where "…; retrying" soon follows.
const NOT_SENT = "the gateway is not reachable; the last change was not sent";
function send(obj, line) {
    if (ws && ws.readyState === WebSocket.OPEN) {
        ws.send(JSON.stringify(obj));
        if (line) delete notes[line];  // the panel's next request: its line follows the gateway again
        return true;
    }
    globalThis.ScmHeader?.notSent();  // not dropped in silence: the change did not reach the gateway (header.js)
    if (line) {
        notes[line] = {text: NOT_SENT, at: Date.now(), held: true};
        showNote(line);
    }
    return false;
}

// ---- data that stopped coming (usability review 3.1) ------------------------------------------------------------
// The snapshot comes ten times a second while the engine runs the lock-in; when the gateway connection is lost, the
// engine is gone or no snapshot came for 2 s, the readouts and the plots say since when there has been no data.
let lastSnapAt = 0, staleSince = null, staleWhy = "", engineSeen = true;

function staleReason() {
    if (!ws || ws.readyState !== WebSocket.OPEN) return "the gateway is not reachable";
    if (!engineSeen) return "no engine";
    const now = Date.now();
    if (lastSnapAt && now - lastSnapAt > 2000) return "nothing from the engine";
    return "";
}

const clock = t => new Date(t).toTimeString().slice(0, 8);
const staleText = () => `no data since ${clock(staleSince)}: ${staleWhy}`;
// the stale line for a plot, then shorter ones for a canvas too small for it (Plot.stale; ui_audit.md, LCK-21)
const staleTexts = () => [staleText(), `no data since ${clock(staleSince)}`, "no data"];

// While no data come, the readout and statistics tables, the PLL lines and the fast demodulators' and controller's
// lines keep their rows, with "-" for every value and the state "no data" (its title says since when and why), so that
// nothing changes height (ui_audit.md, LCK-7); the plots say it over their last picture. A PLL line is there only for a
// PLL that was on. Data that come again are shown by showSnapshot; a held statistics table gets its values back here.
// Check for stale data again when a hidden tab returns to the foreground.
function checkStale() {
    if (tabHidden()) return;
    const why = staleReason();
    if (why && (!staleSince || why !== staleWhy)) {
        staleSince = staleSince || lastSnapAt || Date.now();
        staleWhy = why;
        if (snap) {
            showReadouts(snap);
            showPlls(snap);
            showFeedbackSnapshot(snap);
        } else if (cfg && cfg.fast) feedbackSummary();
        if (statsSnap) showStats(statsSnap);
        requestDraw();
    } else if (!why && staleSince) {
        staleSince = null;
        staleWhy = "";
        if (holding && statsSnap) showStats(statsSnap);
        if (cfg && cfg.fast) feedbackSummary();
        requestDraw();
    }
}
setInterval(checkStale, 1000);

const demodIndex = () => parseInt($("li-demod").value, 10);
const pllIndex = () => parseInt($("li-pll").value, 10);

function settings() {
    return {input: $("li-input").value, a: parseInt($("li-a").value, 10) - 1, b: parseInt($("li-b").value, 10) - 1,
            ref: $("li-ref").value, ref_index: parseInt($("li-refn").value, 10) - 1, freq_hz: num("li-freq", 1000),
            harmonic: Math.max(1, Math.round(num("li-harm", 1))), phase_deg: num("li-phase", 0),
            poles: parseInt($("li-poles").value, 10), tau: num("li-tau", 0.1),
            periods: Math.max(1, Math.round(num("li-periods", 1))), ratio_to: parseInt($("li-ratio").value, 10)};
}

// A Set sends the demodulator's fields and the bank's output rate: each is checked first, and one left empty or
// outside its bounds is named instead of sent as a default (interfaces.md, Section 8.3). The gateway keeps the rate for
// the next Set; Off, Auto phase and Restart pass it on only when the field holds a valid one. Returns whether it sent.
const DEMOD_FIELDS = ["li-a", "li-b", "li-refn", "li-freq", "li-harm", "li-phase", "li-tau", "li-periods", "li-rate"];
function sendDemod(action, extra) {
    if (action === "set" && !fieldNote("li-msg", badFields(DEMOD_FIELDS))) return false;
    const m = {type: "lockin", action: action, index: demodIndex(), means: parseInt($("li-means").value, 10)};
    if (!badFields(["li-rate"]).length) m.rate = num("li-rate", 100);
    return send(Object.assign(m, extra || {}), "li-msg");
}

// ---- settings shown -------------------------------------------------------------------------------------------------

// ---- the side forms follow the gateway (usability review 3.3) ----------------------------------------------------
// Each form shows the gateway's settings of the selected demodulator, PLL, fast demodulator or the controller at every
// state message; a field keeps the user's value while it has focus, and after a change until the panel's Set sends
// it ("edited"); while such edits are pending the panel says so beside its Set, naming the button (ui_audit.md,
// LCK-26: a button names what it acts on). Choosing another number drops the edits of the one before.
const FORMS = {
    demod: {fields: ["li-input", "li-a", "li-b", "li-ref", "li-refn", "li-freq", "li-harm", "li-phase", "li-poles",
                     "li-tau", "li-periods", "li-ratio"], pending: "li-pending", set: "li-set",
            note: "not applied: press Set demodulator"},
    pll: {fields: ["li-pch", "li-pf", "li-pbw", "li-plock", "li-pmin"], pending: "li-p-pending", set: "li-pset",
          note: "not applied: press Start PLL"},
    fast: {fields: ["li-f-in", "li-f-ref", "li-f-tone", "li-f-freq", "li-f-harm", "li-f-phase", "li-f-poles",
                    "li-f-tau"], pending: "li-f-pending", set: "li-f-set",
           note: "not applied: press Set fast demodulator"},
    ctl: {fields: ["li-c-demod", "li-c-q", "li-c-act", "li-c-tone", "li-c-sp", "li-c-kp", "li-c-ki", "li-c-min",
                   "li-c-max", "li-c-slew"], pending: "li-c-pending", set: "li-c-set",
          note: "not applied: press Set controller"},
};

// The lock-in's channel lists (framework_plan.md, Section 145.17): the active inputs of the stream open, values from 1
// as the number fields' were; a channel in use that the list leaves out stays, marked "(not active)" (Section
// 145.13). Built again only when what it offers changes, the value kept.
const CHAN_IDS = ["li-a", "li-b", "li-pch", "li-f-in", "li-d-in"];
function buildChans(id, inUse) {
    const el = $(id);
    if (!el || !el.options) return;
    const n = lastState && lastState.input ? lastState.input.channels : 0;
    const act = globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(n)
                                                     : Array.from({length: n}, (_, i) => i + 1);
    const extra = Number.isInteger(inUse) && inUse >= 1 && !act.includes(inUse) ? inUse : 0;
    const key = `${act.join(",")}|${extra}`;
    if (el.dataset.chans === key) return;
    el.dataset.chans = key;
    const keep = el.value;
    const all = extra ? [...act, extra].sort((a, b) => a - b) : act;
    el.innerHTML = "";
    for (const c of all) el.add(new Option(`Ch ${c}${c === extra ? " (not active)" : ""}`, String(c)));
    if (all.includes(parseInt(keep, 10))) el.value = keep;
}

function follow(id, value) {
    const el = $(id);
    if (CHAN_IDS.includes(id)) buildChans(id, Number(value));  // the channel among the options, marked if inactive
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) return;
    if (String(el.value) !== String(value)) el.value = value;
}

function clearEdits(form) {
    for (const id of FORMS[form].fields) delete $(id).dataset.edited;
    showPending(form);
}

function showPending(form) {
    const f = FORMS[form];
    const bank = form === "demod" && ($("li-rate").dataset.touched || $("li-means").dataset.touched);
    const text = bank || f.fields.some(id => $(id).dataset.edited) ? f.note : "";
    // one line in a place of its own, cut with an ellipsis where it is narrow, the full text as its title (LCK-5)
    if ($(f.pending).textContent !== text) {
        $(f.pending).textContent = text;
        $(f.pending).title = text;
    }
}

for (const [form, f] of Object.entries(FORMS))
    for (const id of f.fields) {
        $(id).addEventListener("input", () => { $(id).dataset.edited = "1"; showPending(form); });
        $(id).addEventListener("change", () => { $(id).dataset.edited = "1"; showPending(form); });
        $(id).addEventListener("keydown", e => {  // Enter in a field presses the panel's Set
            if (e.key === "Enter") { e.preventDefault(); $(f.set).click(); }
        });
    }

// The selectors say which numbers are on: "3 (on)"; an option is written only when that changes.
function markOn() {
    const opt = (sel, j, on) => {
        const o = $(sel).options[j], text = `${j + 1}${on ? " (on)" : ""}`;
        if (o && o.text !== text) o.text = text;
    };
    cfg.demods.forEach((d, j) => opt("li-demod", j, d.on));
    cfg.plls.forEach((p, j) => opt("li-pll", j, p.on));
    if (cfg.fast) cfg.fast.forEach((f, j) => opt("li-f-n", j, f.on));
}

function loadDemod(j, fresh) {
    if (!cfg) return;
    if (fresh) clearEdits("demod");
    const d = cfg.demods[j];
    follow("li-input", d.input); follow("li-a", d.a + 1); follow("li-b", d.b + 1);
    follow("li-ref", d.ref); follow("li-refn", d.ref_index + 1);
    follow("li-phase", +d.phase_deg.toFixed(3)); follow("li-periods", Math.max(1, d.periods));
    follow("li-ratio", d.ratio_to);
    if (engineOnly(j)) {
        // set before this gateway started: the frequency and the filter come from the engine (usability review 3.5),
        // never the gateway's defaults in their place; the input, reference kind and phase are not known here
        const e = snap.demods[j];
        follow("li-freq", e.ref_hz); follow("li-harm", 1);
        follow("li-poles", e.poles > 0 ? e.poles : 0);
        if (e.poles > 0) follow("li-tau", e.tau);
        // that it was set before this gateway started, and that its input and reference are not known here, its row
        // of the table says (describe); this line says only what the form holds (ui_audit.md, LCK-14)
        if (!noteHeld("li-msg")) {
            const note = `The form shows the engine's reference frequency (${g(e.ref_hz, 8)} Hz, as harmonic 1), ` +
                "filter and time constant; check the input, reference kind, harmonic and phase before Set demodulator.";
            setText($("li-msg"), note);
            setProp($("li-msg"), "title", note);
            setProp($("li-msg"), "className", "small");
        }
    } else {
        follow("li-freq", d.freq_hz); follow("li-harm", d.harmonic); follow("li-poles", d.poles); follow("li-tau", d.tau);
    }
    loaded = j;
    lastPhase = d.phase_deg;
    fields();
}

function loadPll(p, fresh) {
    if (!cfg) return;
    if (fresh) clearEdits("pll");
    const q = cfg.plls[p];
    follow("li-pch", q.channel + 1); follow("li-pf", q.f_start); follow("li-pbw", q.bandwidth);
    follow("li-plock", q.lock_limit); follow("li-pmin", q.min_amplitude);
    pllLoaded = p;
}

// Fields that do not apply to the choices made are disabled. Called at every state message (loadDemod), so each
// flag, bound and text is written only when it changes.
function fields() {
    const diff = $("li-input").value === "difference", ref = $("li-ref").value, sync = $("li-poles").value === "0";
    setProp($("li-b"), "disabled", !diff);
    setProp($("li-freq"), "disabled", ref !== "oscillator");
    setProp($("li-freq-knob"), "disabled", $("li-freq").disabled);
    setProp($("li-refn"), "disabled", ref === "oscillator");
    // the number's bounds are the engine's: tones 1 to 4, PLLs 1 and 2, so that Set names a number beyond them
    const pll = ref === "pll";
    setProp($("li-refn"), "max", String(pll ? LI_PLLS : LI_TONES));
    setText($("li-refn-label"), pll ? "PLL number" : "Tone (1: the tone generator)");
    setProp($("li-refn-label"), "title", pll ? `PLL 1 or ${LI_PLLS}, started in the PLL panel` :
        `Tone 1 is the tone generator of the main and generator pages; tones 2 to ${LI_TONES} are set on the generator page`);
    setProp($("li-tau"), "disabled", sync);
    setProp($("li-periods"), "disabled", !sync);
}

// A demodulator the engine runs but the gateway holds no settings for: set before this gateway started (the gateway
// keeps the settings only in its memory, filled from the page's commands; interfaces.md, Section 8).
const engineOnly = j => !!(snap && cfg && snap.demods[j].enabled && !cfg.demods[j].on);
// A demodulator divided by another one (ratio_to): its R, X and Y are ratios, not FS rms.
const isRatio = j => !!(cfg && cfg.demods[j].on && cfg.demods[j].ratio_to >= 0);

// ---- physical units (interfaces.md, Section 22.6; framework_plan.md, Eqs. 75, 76 and 79) ---------------------------
// The engine's X, Y and R are in FS rms. In volts they are X_V + i Y_V = (X + i Y) c, where c = K_in H_eq(h f_r) is the
// complex factor the gateway gives per demodulator in the snapshot (`cal`, [re, im]): K_in turns full scale into volts
// at the input's connector (Eq. 75), and H_eq is the response of the input's equaliser at the demodulator's
// frequency, which the lock-in would otherwise miss because it reads the raw input, not the filtered one (Section
// 22.2). So R_V = |c| R, the phase gains arg c, and R reads 20 log10(R_V) dBV, or that plus 2.2185 dB in dBu (Eq. 76).
// Sound pressure multiplies the volts by the input's pascals per volt (paPerVolt) and reads 20 log10(p / 20 uPa)
// dB SPL. The page converts only what it shows; the history stays in FS rms, so a change of the choice or of the
// calibration redraws everything at once with the factor in force.
//
// What cannot be converted stays in FS rms and says so in its unit: a ratio demodulator (its X and Y are already a
// ratio), an input without K (or, for sound pressure, without L_FS), the difference of two inputs whose factors
// differ by more than 1 % (the gateway then gives no factor), and a demodulator set before this gateway started,
// whose input is not known here, so that the gateway's factor could belong to another channel.
//
// Values in V or Pa are written with an SI prefix (units.js, CalUnits.prefix), 12.346 mV rms rather than 1.2346e-02:
// a row of the readout or statistics table takes the prefix that puts its largest value between 1 and 1000 and keeps
// it while the value stays near it (rowPrefix), and a plot's axis takes the prefix of its range (axisScale). FS rms,
// ratios, dB and degrees take none and keep their formats. The prefix is only how a value is written: the history,
// the gateway's Save CSV files and the numbers sent to the engine (the controller's set point and limits) stay as
// they were.
//
// demodUnits(j, m) gives, for demodulator j in snapshot m: the factor (re, im), the units' names (linear, level) and
// the conversions of a pair X, Y (x, y), of R (r), of a phase in radians (phase), of the standard deviations of X and
// Y (sx, sy) and of R to its level in dB (db).
function unitsIdentity(linear, level, db) {
    return {re: 1, im: 0, linear, level, db, x: x => x, y: (x, y) => y, r: r => r, phase: p => p,
            sx: sx => sx, sy: (sx, sy) => sy};
}

function unitsComplex(re, im, linear, level, db) {
    const mag = Math.hypot(re, im), arg = Math.atan2(im, re);
    // X_V = re X - im Y has the variance re^2 sx^2 + im^2 sy^2 - 2 re im cov(X, Y). The engine reports no covariance
    // (Section 16.3), so the page takes it as zero: exact for a real factor (no equaliser), and whenever X and Y vary
    // independently, as noise added to the signal does; the statistics' heading says so when the factor rotates.
    return {re, im, linear, level, db,
            x: (x, y) => re * x - im * y, y: (x, y) => im * x + re * y, r: r => mag * r,
            phase: p => { const q = p + arg; return Math.atan2(Math.sin(q), Math.cos(q)); },
            sx: (sx, sy) => Math.hypot(re * sx, im * sy), sy: (sx, sy) => Math.hypot(im * sx, re * sy)};
}

function demodUnits(j, m = snap) {
    if (isRatio(j)) return unitsIdentity("ratio", "dB", dbRatio);
    const sys = CalUnits.system(), cal = m && m.demods[j] ? m.demods[j].cal : null;
    if (sys === "fs" || engineOnly(j) || !Array.isArray(cal) || !(Math.hypot(cal[0], cal[1]) > 0))
        return unitsIdentity("FS rms", "dBFS", dbOf);
    if (sys === "spl") {
        const pv = paPerVolt(j);
        if (pv === null) return unitsIdentity("FS rms", "dBFS", dbOf);
        const re = cal[0] * pv, im = cal[1] * pv, mag = Math.hypot(re, im);
        return unitsComplex(re, im, "Pa rms", "dB SPL", r => dbRatio(mag * r / CalUnits.P0));
    }
    const mag = Math.hypot(cal[0], cal[1]), add = sys === "dbu" ? CalUnits.DBU : 0;
    return unitsComplex(cal[0], cal[1], "V rms", sys === "dbu" ? "dBu" : "dBV", r => dbRatio(mag * r) + add);
}

// Pascals per volt of demodulator j's input: units.js's factor for sound pressure over its factor for volts, which is
// 1/S, S the microphone's sensitivity in V/Pa (Eq. 79), or null when the input lacks L_FS or K. The difference of two
// inputs needs it on both, within 1 % of each other, as the gateway asks of their K (calibrationweb.py, lockin_cal),
// and takes the mean.
function paPerVolt(j) {
    const d = cfg && cfg.demods[j];
    if (!d) return null;
    const one = ch => {
        const pa = CalUnits.factor(ch, "input", "spl"), v = CalUnits.factor(ch, "input", "dbv");
        return pa !== null && v > 0 ? pa / v : null;
    };
    const a = one(d.a);
    if (d.input !== "difference" || a === null) return a;
    const b = one(d.b);
    return b !== null && Math.abs(a - b) <= 0.01 * a ? (a + b) / 2 : null;
}

// The unit of a plot's values for the demodulators shown: one unit for all, or each unit with the numbers of its
// demodulators, "V rms (1, 2), FS rms (3)", so that no value is read in another one's unit. `scale` is the axis's SI
// prefix (axisScale), written before each unit that takes one: "mV rms".
function plotUnit(on, scale = 1) {
    const groups = new Map();
    for (const j of on) {
        const u = demodUnits(j).linear;
        if (!groups.has(u)) groups.set(u, []);
        groups.get(u).push(j + 1);
    }
    const name = u => takesPrefix(u) ? CalUnits.prefix(scale, u, scale).unit : u;
    if (groups.size === 0) return "FS rms";
    if (groups.size === 1) return name([...groups.keys()][0]);
    return [...groups].map(([u, js]) => `${name(u)} (${js.join(", ")})`).join(", ");
}

// Whether a unit is written with SI prefixes: V rms and Pa rms are, FS rms and ratios are not (units.js decides, so
// that every page draws the line in the same place).
const takesPrefix = unit => CalUnits.prefix(1e-3, unit).scale !== 1;

// The SI prefix of a plot's axis (units.js, CalUnits.prefix): the scale that puts `mag`, the largest magnitude of the
// range drawn, between 1 and 1000 of the unit. The demodulators `on` share the axis and so its prefix, which plotUnit
// writes before each of their units. An axis that also holds a unit without prefixes (FS rms, a ratio) takes none, so
// that its numbers read alike for every trace on it and an FS number never stands under a prefixed volt. The prefix
// needs no hysteresis of its own: it follows the range, which holds still while it fits the data (niceRange, the
// phasor diagram's scale) or is the scale the user set.
function axisScale(on, mag) {
    const units = [...new Set(on.map(j => demodUnits(j).linear))];
    return units.length && units.every(takesPrefix) ? CalUnits.prefix(mag, units[0]).scale : 1;
}

// The SI prefix shown last in each demodulator's row of the readout table and of the statistics table, with its unit:
// {unit, scale} per demodulator (rowPrefix).
const readKept = [], statsKept = [];

// The SI prefix of demodulator j's row in a table: {scale, unit}, chosen from `mag`, the row's largest magnitude in the
// base unit `unit` ("V rms" or "Pa rms"). `kept` holds the prefix the row showed last in this unit, which stays while
// the magnitude lies from 0.9 of it up to the next prefix (units.js), so that a value near 1 mV does not switch between
// mV and µV at every snapshot; a missing value or a zero keeps it as well, so that the unit holds while a reading is
// absent. A row without a prefix of its own in this unit starts from `seed`, a scale in the same unit, or chooses
// afresh.
function rowPrefix(kept, j, unit, mag, seed) {
    const k = kept[j], last = k && k.unit === unit ? k.scale : seed;
    const pre = CalUnits.prefix(mag > 0 ? mag : last, unit, last);
    kept[j] = {unit, scale: pre.scale};
    return pre;
}

// R, X and Y of demodulator j as the readout table writes them, from its entry d of a snapshot and its units u
// (demodUnits), with the text of its Unit cell. In V or Pa the three share one prefix, chosen from R since X and Y
// never exceed it, and R's decimals; FS rms and ratios stay in sciText, their unit as it is.
function readoutValues(j, d, u) {
    const r = u.r(d.r), x = u.x(d.x, d.y), y = u.y(d.x, d.y);
    if (!takesPrefix(u.linear)) return {r: sciText(r), x: sciText(x), y: sciText(y), unit: `${u.linear}; ${u.level}`};
    const pre = rowPrefix(readKept, j, u.linear, Math.abs(r)), ref = Math.abs(r) / pre.scale;
    return {r: prefixedText(r / pre.scale, ref), x: prefixedText(x / pre.scale, ref),
            y: prefixedText(y / pre.scale, ref), unit: `${pre.unit}; ${u.level}`};
}

// The means and standard deviations of X and Y of demodulator j as the statistics table writes them, from its entry d
// of a snapshot and its units u, with the text of its Unit cell. In V or Pa the four share the row's own prefix,
// chosen from the larger of the means' magnitude and the deviations; it starts from the prefix of the demodulator's
// readout row, so that the two tables agree while their values are alike, and a held table, whose values may lie
// far from the live ones, still takes one that fits. The means have the row's decimals, as X and Y have R's; each
// deviation has its own (devText).
function statsValues(j, d, u) {
    const mx = u.x(d.mean_x, d.mean_y), my = u.y(d.mean_x, d.mean_y);
    const sx = u.sx(d.std_x, d.std_y), sy = u.sy(d.std_x, d.std_y);
    if (!takesPrefix(u.linear))
        return {mx: sciText(mx), sx: sciText(sx), my: sciText(my), sy: sciText(sy), unit: u.linear};
    const read = readKept[j], mag = Math.max(Math.hypot(mx, my), sx, sy);
    const pre = rowPrefix(statsKept, j, u.linear, mag, read && read.unit === u.linear ? read.scale : undefined);
    const ref = mag / pre.scale;
    return {mx: prefixedText(mx / pre.scale, ref), sx: devText(sx / pre.scale), my: prefixedText(my / pre.scale, ref),
            sy: devText(sy / pre.scale), unit: pre.unit};
}

// A demodulator with the generator as reference whose offset is not set, or belongs to other streams.
function deltaProblem(j) {
    if (!cfg || !cfg.demods[j].on || cfg.demods[j].ref !== "generator" || !delta) return "";
    if (delta.source === "none") return "offset not set";
    return delta.stale ? "offset stale" : "";
}

function describe(j) {
    if (!cfg) return "";
    if (engineOnly(j)) return "set before this gateway started: input and reference not known here";
    const dp = deltaProblem(j);
    const d = cfg.demods[j];
    const inp = d.input === "difference" ? `in ${d.a + 1} - in ${d.b + 1}` : `in ${d.a + 1}`;
    const ref = d.ref === "oscillator" ? `oscillator ${g(d.freq_hz, 7)} Hz` :
        d.ref === "generator" ? `tone ${d.ref_index + 1}` : `PLL ${d.ref_index + 1}`;
    return `${inp}, ${ref}` + (d.harmonic > 1 ? `, harmonic ${d.harmonic}` : "") +
        (d.ratio_to >= 0 ? `, ratio to ${d.ratio_to + 1}` : "") + (dp ? `; ${dp}` : "");
}

// The engine's statistics of each demodulator that is on: mean and standard deviation of X and Y over its statistics
// window, which follows the strip chart's time span (the gateway's stats_window); Clear starts them again. The means
// convert as X and Y do and the deviations as demodUnits says, each row in its own demodulator's unit (Section 22.6)
// and, in V or Pa, with its own SI prefix (statsValues).
// statsSnap keeps the snapshot shown, so that a held table can be shown again in other units.
let statsSnap = null;
const statsTable = {el: $("li-stats"), key: null, trs: [], cells: []};  // written in place (showTable)
function showStats(m) {
    statsSnap = m;
    const rows = [], js = [];
    let rotated = false;
    for (let j = 0; j < LI_DEMODS; j++) {
        const d = m.demods[j];
        if (!d.enabled) continue;
        const u = demodUnits(j, m), v = statsValues(j, d, u);  // V and Pa with the row's SI prefix
        if (Math.abs(u.im) > 1e-9 * Math.abs(u.re)) rotated = true;
        // no data: the row stays, its values "-" (LCK-7); and while it settles, since the statistics take only
        // settled outputs (impedance_plan.md, Section 9.4) and the mean of none reads 0
        const val = t => (staleSince || !d.settled ? "-" : t);
        rows.push([[`${j + 1}`, ""], [val(v.mx), "num"], [val(v.sx), "num"], [val(v.my), "num"], [val(v.sy), "num"],
                   [v.unit, ""]]);
        js.push(j);
    }
    showTable(statsTable, js.join(","), rows, js);
    // the table only while there is something in it: no empty heading under the chart (usability review 4.8)
    setProp($("li-stats").parentElement, "hidden", rows.length === 0);
    // the heading cell: the unit and the window; what the window is, in its bubble (LCK-15)
    const w = +(cfg && cfg.stats_window ? cfg.stats_window : num("li-span", 30)).toFixed(3);
    const head = `Unit (${w} s)`;
    if ($("li-stats-head").textContent !== head) $("li-stats-head").textContent = head;
    const about = "The unit of each row: FS rms, or V rms or Pa rms with an SI prefix as Units chooses, or ratio " +
        `for a demodulator with Ratio to. The statistics are the engine's over the last ${w} s, the strip chart's ` +
        "Time span (s). They cover a shorter time when they started again since then: at Clear, at Set demodulator " +
        "or Restart of that demodulator, at a change of Means before each output, or when the output rate changed." +
        (rotated ? " The deviations in V or Pa take X and Y as varying independently, since the input's equaliser " +
                   "turns their phase." : "");
    if ($("li-stats-unit-help").textContent !== about) $("li-stats-unit-help").textContent = about;
}

// A table row of [text, class] cells; the first cell, the demodulator's number, in its colour as the colour key of the
// plots (usability review 6.7).
function tableRow(cells, j) {
    const tr = document.createElement("tr");
    cells.forEach(([text, cls, title], i) => {
        const td = document.createElement("td");
        td.textContent = text;
        if (cls) td.className = cls;
        if (title) td.title = title;
        if (i === 0) { td.style.color = `var(${colourOf(j)})`; td.style.fontWeight = "600"; }
        tr.appendChild(td);
    });
    return tr;
}

// The time span is also the engine's statistics window: a change goes to the gateway, and the gateway's value (set
// from any page) is shown here unless the field is being edited.
function sendStatsWindow() {
    send({type: "lockin", action: "stats", window: Math.max(1, num("li-span", 30))}, "li-stats-msg");
}

function showState(m) {
    lastState = m;
    engineSeen = !!m.engine;
    globalThis.ScmHeader?.gateway(m);  // the header's status line: the gateway's warnings and errors only (header.js)
    if (m.lockin) cfg = m.lockin;
    // the calibration in force (state field calibration), taken after the settings that say which demodulators can be
    // converted; a change redraws at once (CalUnits.onChange, at the end)
    CalUnits.update(m);
    if (!m.lockin) return;
    for (const id of CHAN_IDS) buildChans(id, parseInt($(id).value, 10));  // the active inputs as they stand
    const j = demodIndex();
    loadDemod(j, loaded !== j);  // every state: fields not being edited follow the gateway (usability review 3.3)
    loadPll(pllIndex(), pllLoaded !== pllIndex());
    markOn();
    for (const form of Object.keys(FORMS)) showPending(form);
    if (document.activeElement !== $("li-rate") && !$("li-rate").dataset.touched) setValue($("li-rate"), cfg.rate);
    Knob.refresh();  // an open knob dialog follows: the value, the bounds, and whether a step retunes at once
    if (document.activeElement !== $("li-means") && !$("li-means").dataset.touched && cfg.means)
        setValue($("li-means"), String(cfg.means));
    if (cfg.stats_window && document.activeElement !== $("li-span") && num("li-span", 30) !== cfg.stats_window) {
        $("li-span").value = cfg.stats_window;
        requestDraw();
    }
    showReplies();
    showHistory();
    delta = m.delta || null;
    outChannels = m.output ? m.output.channels : 0;
    showDelta();
    showFeedbackState();
}

// Number fields left empty or outside their min and max: their labels, so that the page names what to correct instead
// of sending nothing or a default (usability review 2.8). Hidden and disabled fields do not count.
function badFields(ids) {
    const label = id => {
        const l = document.querySelector ? document.querySelector(`label[for="${id}"]`) : null;
        return (l && l.textContent && l.textContent.trim()) || id;
    };
    return ids.filter(id => {
        const el = $(id);
        if (!el || el.hidden || el.disabled) return false;
        if (String(el.value).trim() === "" || !Number.isFinite(parseFloat(el.value))) return true;
        return typeof el.checkValidity === "function" && !el.checkValidity();
    }).map(label);
}

// A page note in a panel's reply line, kept for 8 s against the gateway's replies, which showReplies writes there; a
// change not sent (send) is kept until the panel's next request.
const notes = {};
const noteHeld = id => Boolean(notes[id] && (notes[id].held || Date.now() - notes[id].at < 8000));
function showNote(id) {
    $(id).textContent = notes[id].text;
    $(id).title = notes[id].text;
    $(id).className = "small status-error";
}
function fieldNote(id, bad) {
    if (!bad.length) { delete notes[id]; return true; }
    notes[id] = {text: `Enter a valid value for: ${bad.join(", ")}.`, at: Date.now()};
    showNote(id);
    return false;
}

// Each panel's own reply from the gateway (usability review 2.2): the demodulator's, the PLL's, the fast
// demodulators', the controller's, and under the strip chart only a refused statistics request. A refusal is shown in
// the error colour where its Set was pressed. The selected demodulator's filter as last set stays beside its time
// constant: the ENBW and the settling time to 99 %.
// Refusals and reservations are shown: the plain confirmations ("demodulator 1: ENBW …", "PLL 1: PLL started",
// "controller: controller set", "statistics: statistics started again", "demodulator 1: phase offset set") are not
// (interfaces.md, Section 8.3; ui_audit.md, LCK-2), and only the replies to this page's own requests and the gateway's
// own (replies.js; LCK-3): the Impedance page's spot mode sets demodulators 7 and 8, and their replies stay on that
// page. The gateway marks every refusal "refused: " (lockin.cpp), the statistics' too, but not "statistics: no
// lock-in", a window it keeps for when a demodulator runs, so that is the one test (LCK-8). The reservations are Auto
// phase's lines that it waits for settled outputs, with the time left, and that the wait ended without applying, shown
// in the caution colour; "phase offset set" then takes their place and clears the line, as the Phase offset field
// takes the new value (framework_plan.md, Sections 58.1 and 58.2).
const isRefusal = t => /\brefused: /.test(t || "");
const isReservation = t => /: Auto phase (averaging|cancelled)\b/.test(t || "");
function reply(id, text, hint) {
    if (noteHeld(id)) return;  // the page's own note about a field stays a while
    const bad = isRefusal(text), held = !bad && isReservation(text);
    const shown = bad ? text + (hint ? ` (${hint})` : "") : held ? text : "";
    setText($(id), shown);
    setProp($(id), "title", shown);
    setProp($(id), "className", "small" + (bad ? " status-error" : held ? " status-warning" : ""));
}

function showReplies() {
    const msgs = cfg.messages || {};
    const own = key => (msgs[key] && ScmReplies.mine(lastState, `lockin.messages.${key}`) ? msgs[key] : "");
    // a panel's reply only under the number it names, the one selected (LCK-3): the gateway's replies begin with it
    const named = (key, prefix) => (own(key).startsWith(prefix) ? own(key) : "");
    const j = demodIndex();
    if (!engineOnly(j)) reply("li-msg", named("demod", `demodulator ${j + 1}:`));
    reply("li-p-msg", named("pll", `PLL ${pllIndex() + 1}:`));
    reply("li-f-msg", named("fast", `fast demodulator ${fbIndex() + 1}:`));
    reply("li-c-msg", own("ctl"));  // one controller; the engine's refusal names the setting at fault
    reply("li-stats-msg", own("stats"));  // a refused statistics request, under the statistics table (LCK-8)
    // the selected demodulator's filter as last set, a row of the form after its time constant, "-" while the
    // demodulator is off (LCK-4); written only when it changes
    const d = cfg.demods[j];
    const info = d.on && d.enbw > 0 ?
        `As set: ENBW ${fixedText(d.enbw, 4)} Hz, settles to 99 % in ${fixedText(d.settle_s, 2)} s` : "As set: -";
    setText($("li-filter-info"), info);
    setProp($("li-filter-info"), "title", info);
}

// The offset: value in frames and milliseconds, where it came from, and whether it belongs to the present streams.
// It is shown at every state message, so each text, flag and value is written only when it changes, and the state's
// line is laid anew only when its words do (deltaStatShown).
let deltaStatShown = null;
function showDelta() {
    const sum = $("li-d-sum"), stat = $("li-d-stat");
    const sel = $("li-d-out");
    if (sel.options.length !== outChannels + 1) {
        const keep = sel.value;
        sel.textContent = "";
        sel.add(new Option("all", "0"));
        for (let c = 0; c < outChannels; c++) sel.add(new Option(`${c + 1}`, `${1 << c}`));
        sel.value = [...sel.options].some(o => o.value === keep) ? keep : "0";
    }
    if (!delta) {
        setText(sum, "Output-to-input offset: not offered by this gateway");
        setProp($("li-d-measure"), "disabled", true);
        setProp($("li-d-set"), "disabled", true);
        return;
    }
    setProp($("li-d-measure"), "disabled", !!delta.measuring);
    setProp($("li-d-set"), "disabled", false);
    const ms = delta.rate > 0 ? ` = ${(1e3 * delta.frames / delta.rate).toFixed(3)} ms` : "";
    const val = `${delta.frames.toFixed(3)} frames${ms}`;
    let state, cls;
    if (delta.measuring) { state = "measuring"; cls = "status-warning"; }
    else if (delta.source === "none") { state = "not set"; cls = "status-warning"; }
    else if (delta.stale) { state = "stale: the streams were reopened"; cls = "status-error"; }
    else { state = delta.source === "measured" ? "measured for these streams" : "set by hand for these streams";
           cls = "status-ok"; }
    const summary = delta.source === "none" ? "Output-to-input offset: not set" : `Output-to-input offset: ${val}`;
    setText(sum, summary);
    setProp(sum, "title", summary);
    const found = delta.source === "measured" && delta.ratio != null ?
        `; peak ${g(delta.ratio, 3)} times the next, quality ${g(delta.quality, 3)}` : "";
    const statKey = `${cls}\n${state}\n${found}`;
    if (statKey !== deltaStatShown || !stat.childNodes.length) {
        deltaStatShown = statKey;
        const tag = document.createElement("span");
        tag.textContent = state;
        tag.className = cls;
        if (found) stat.replaceChildren(tag, found); else stat.replaceChildren(tag);
    }
    setProp(stat, "hidden", state === "not set");  // the summary already says "not set"
    // the loop through the interface (plan Eqs. 41 and 42): what a feedback loop through this output could follow
    // the values in view, in the Feedback box's wording (loopText; LCK-16), what the loop is made of and what the
    // crossover is in the information bubble
    const loop = !delta.stale && delta.loop_ms != null;
    setText($("li-d-loop"), loop ? loopText() : "");
    setText($("li-d-loop-about"), loop ? loopAbout() : "");
    setProp($("li-d-loop-about-i"), "hidden", !loop);
    if (!noteHeld("li-d-msg")) {  // the page's own note about Measure or Set stays a while (fieldNote, send)
        // the reply to this page's own Measure or Set, a refusal or a failure only (ui_audit.md, LCK-2): the plain
        // "offset set by hand: …", "measuring: a noise burst plays" (the state says "measuring") and "measured …
        // frames (… ms); … ms beyond the time stamps" (the summary gives the value) are not shown (delta.cpp)
        const said = delta.message && ScmReplies.mine(lastState, "delta.message") ? delta.message : "";
        const shown = said && !/^(offset set by hand|measuring: |measured )/.test(said) ? said : "";
        setText($("li-d-msg"), shown);
        setProp($("li-d-msg"), "title", shown);
        setProp($("li-d-msg"), "className", "small" + (shown ? " status-error" : ""));
    }
    for (const [id, key] of [["li-d-level", "level_db"], ["li-d-sec", "seconds"]])
        if (document.activeElement !== $(id) && delta[key] != null) setValue($(id), delta[key]);
    if (document.activeElement !== $("li-d-in") && delta.input != null) {
        buildChans("li-d-in", delta.input + 1);
        setValue($("li-d-in"), delta.input + 1);
    }
}

let histShown = null;  // the history line as last written (showHistory)
let recShown = null;  // the saving state the button shows (plan Section 56)
// The history of the lock-in stream that the gateway keeps for the strip chart's Save CSV (state field lockin.history_s,
// and history_frames when a frame limit shortens it; interfaces.md, Section 8.2).
function showHistory() {
    const h = cfg ? cfg.history_s : undefined;
    if (h === undefined || h === null) {
        setText($("li-hist-sum"), "History for Save CSV: not offered by this gateway");
        setProp($("li-hist"), "disabled", true);
        setProp($("li-strip-rec"), "disabled", true);
        return;
    }
    // saving to disk is the page's choice, off when the gateway starts (plan Section 56); a gateway without the
    // history on disk has no history_recording, and the button stays disabled
    const rec = cfg.history_recording;
    setProp($("li-strip-rec"), "disabled", rec === undefined);
    if (recShown !== rec) {
        recShown = rec;
        $("li-strip-rec").textContent = rec ? "Stop saving" : "Start saving";
        $("li-strip-rec").setAttribute("aria-pressed", rec ? "true" : "false");
    }
    setProp($("li-hist"), "disabled", false);
    // the length in hours on the page, in seconds in the state (plan Section 54)
    if (document.activeElement !== $("li-hist")) setValue($("li-hist"), +(h / 3600).toPrecision(6));
    setText($("li-hist-sum"), `History for Save CSV: ${+(h / 3600).toPrecision(4)} h` +
        (rec === undefined ? "" : rec ? ", saving" : ", not saving"));
    // history_frames: what the length holds at the stream's rate (0 until the rate is known); history_kept: frames held
    // so far; history_capped: the gateway's frame limit shortens the history
    const frames = cfg.history_frames, kept = cfg.history_kept;
    const parts = [];
    if (rec === false && !kept) {
        parts.push("not saving: Save CSV gives the last 10 minutes kept in memory");
    } else {
        if (frames) parts.push(`room for ${frames} frames`);
        if (kept !== undefined && kept !== null) parts.push(`${fnum(kept, 10, 0, false)} kept so far`);
        if (cfg.history_bytes) parts.push(`${fnum(cfg.history_bytes / 1e6, 6, 1, false)} MB on disk`);
    }
    // written only when it changes, and the frame limit's note on its own line, so that the line neither grows nor is
    // rewritten at every state message (LCK-34)
    const html = parts.join(", ");
    if (html !== histShown) {
        histShown = html;
        $("li-hist-info").innerHTML = html;
        $("li-hist-info").title = $("li-hist-info").textContent;
    }
    // the gateway's reason it cannot write the history to disk, else the frame limit of a gateway without it
    const cap = cfg.history_error ? cfg.history_error.replace(/^./, ch => ch.toUpperCase()) + "." :
        cfg.history_capped ? "Shortened by the gateway's frame limit." : "";
    if ($("li-hist-cap").textContent !== cap) {
        $("li-hist-cap").textContent = cap;
        $("li-hist-cap").title = cap;
    }
}

// ---- readouts -------------------------------------------------------------------------------------------------------

function showSnapshot(m, received = Date.now()) {
    lastSnapAt = received;
    if (staleSince) checkStale();
    snap = m;
    showFeedbackSnapshot(m);
    showReadouts(m);
    if (!holding) showStats(m);  // Hold freezes the statistics with the plots (usability review 6.8)
    // (1) the gateway's settings against the engine (ui_audit.md, LCK-14): the demodulators the gateway thinks are on
    // that the engine does not run (the engine was restarted), said once, on a reserved line under the table, written
    // only when it changes; a demodulator the engine runs that was set before this gateway started says so in its own
    // row (describe), not here
    const gone = [];
    for (let j = 0; j < LI_DEMODS; j++) if (cfg && cfg.demods[j].on && !m.demods[j].enabled) gone.push(j + 1);
    const many = gone.length > 1;
    const sync = gone.length ? `Demodulator${many ? "s" : ""} ${andList(gone)} ${many ? "are" : "is"} on in the ` +
        `gateway's settings but not running in the engine (it may have been restarted): Set ${many ? "them" : "it"} ` +
        "again." : "";
    if ($("li-sync").textContent !== sync) {
        $("li-sync").textContent = sync;
        $("li-sync").title = sync;
    }
    showPlls(m);
    // the strip chart and the X-Y plot show only the demodulators that are on, with their factors: a change of either
    // redraws all three plots, also while they are held (a new factor comes with the snapshot, up to 0.1 s after the
    // state message that changed the calibration). The factors are compared to 4 digits, so that a PLL reference
    // whose frequency wanders does not redraw everything at every snapshot.
    let onKey = "";
    for (const d of m.demods)
        onKey += d.enabled && Array.isArray(d.cal) ? `${+Number(d.cal[0]).toPrecision(4)},${+Number(d.cal[1]).toPrecision(4)};` :
            d.enabled ? "on;" : "-;";
    requestDraw(onKey === lastOnKey ? "phasor" : undefined);
    lastOnKey = onKey;
}
let lastOnKey = "";

// A line per PLL that is on: its numbers in boxes, then its state at the end, "locked for 12.3 s" or "not locked", so
// that a change of state moves no number (ui_audit.md, LCK-13); while no data come, "-" and "no data" (LCK-7). The
// lines are laid out once for the PLLs that are on, then written in place (liveLines).
const pllLines = {key: null, nodes: [], parts: []};
function showPlls(m) {
    const el = $("li-pll-read");
    if (selectionIn(el)) return;
    const on = [];
    for (let p = 0; p < LI_PLLS; p++) if (m.plls[p] && m.plls[p].enabled) on.push(p);
    const parts = liveLines(el, pllLines, on.map(p => `${p}:${m.plls[p].channel}`).join(","), on.length, k => {
        const line = document.createElement("p"), nums = document.createElement("span"), tag = document.createElement("span");
        line.append(`PLL ${on[k] + 1} on input ${m.plls[on[k]].channel + 1}: `, nums, tag);
        return {nodes: [line], nums, tag};
    });
    const v = x => (staleSince ? null : x);
    on.forEach((p, k) => {
        const q = m.plls[p], {nums, tag} = parts[k];
        setHtml(nums, `${fnum(v(q.freq_hz), 5, 4, false)} Hz, phase error ${fnum(v(q.phase_err), 1, 4, false)} rad ` +
                      `rms, amplitude ${fnum(v(dbOf(q.amplitude)), 3, 2, true)} dBFS; `);
        const [html, cls, title] = staleSince ? ["no data", "status-error", staleText()] :
            q.locked ? [`locked for ${fnum(q.locked_s, 6, 1, false)} s`, "status-ok", ""] :
            ["not locked", "status-warning", ""];
        setHtml(tag, html);
        setProp(tag, "className", cls);
        setProp(tag, "title", title);
    });
}

// A value kept to `max` characters, its column's width less its space (interfaces.md, Section 9.4): its decimals,
// fewer while it is too long, then scientific notation; [text, full value] for the cell and its tooltip.
function lockinFit(v, dec, max) {
    if (v === null || v === undefined || Number.isNaN(v)) return ["-", ""];
    let d = dec, t = fixedText(v, d);
    while (t.length > max && d > 0) t = fixedText(v, --d);
    if (t.length > max) t = sciText(v, Math.max(0, max - 6 - (v < 0 ? 1 : 0)));
    return [t, Number.isFinite(v) ? String(+v.toPrecision(10)) : ""];
}

// The readout table: one row per demodulator that is on, in the units chosen where its factor allows (demodUnits;
// interfaces.md, Section 22.6), its unit with the row's SI prefix in the Unit column; and the output rate, with the
// calibration whose factors are in use, in the panel's heading. The rows are laid out once for the demodulators that
// are on and then written cell by cell (showTable).
const readTable = {el: $("li-read"), key: null, trs: [], cells: []};
// A window under 1300 px: each demodulator's "Input, reference" and state on a line of their own (lockin.css, REN-9).
const narrowReadoutMq = typeof matchMedia === "function" ? matchMedia("(max-width: 1300px)") : null;
const narrowReadout = () => !!(narrowReadoutMq && narrowReadoutMq.matches);
if (narrowReadoutMq && typeof narrowReadoutMq.addEventListener === "function")
    narrowReadoutMq.addEventListener("change", () => { if (snap) showReadouts(snap); });
// That line: an empty cell under the number, the description across six columns, the state across two.
function readSubRow(cells) {
    const tr = document.createElement("tr");
    tr.className = "li-sub small";
    [1, 6, 2].forEach((span, i) => {
        const [text = "", cls = "", title = ""] = cells[i], td = document.createElement("td");
        td.textContent = text;
        if (cls) td.className = cls;
        if (title) td.title = title;
        td.colSpan = span;
        tr.appendChild(td);
    });
    return tr;
}
// the row while nothing is on: one cell across the table's 11 columns
function noneRow([[text, cls]]) {
    const tr = document.createElement("tr"), td = document.createElement("td");
    td.colSpan = 11; td.className = cls; td.textContent = text;
    tr.appendChild(td);
    return tr;
}
function showReadouts(m) {
    const rows = [], js = [];
    for (let j = 0; j < LI_DEMODS; j++) {
        const d = m.demods[j];
        if (!d.enabled) continue;
        // no data: the row stays, every value "-" and the state "no data", since when and why in its title (LCK-7)
        const st = staleSince ? ["no data", "status-error", staleText()] : d.ref_missing ? ["no reference", "status-error"] :
            d.overload ? ["overload", "status-error"] : d.settled ? ["settled", "status-ok"] : ["settling", "status-warning"];
        const u = demodUnits(j, m), v = readoutValues(j, d, u);
        const val = t => (staleSince ? "-" : t);
        // R, X and Y in scientific notation of one width, or in V and Pa with the row's SI prefix and five
        // significant digits (readoutValues); dB and degrees with 2 decimals, the reference and ENBW in hertz with 4
        // (interfaces.md, Section 9)
        const desc = describe(j);
        // the columns' room (lockin.html, less a character of space): R in dB 8, the phase 8, the reference 10, the ENBW
        // 9; R, X and Y keep their own fixed width (sciText, 11 characters at most, or five significant digits)
        const fit = (x, dec, max) => { const [t, full] = lockinFit(x, dec, max); return [val(t), "num", full]; };
        const cells = [[`${j + 1}`, ""], [val(v.r), "num"], fit(u.db(d.r), 2, 8),
                       fit(deg(u.phase(d.phase)), 2, 8), [val(v.x), "num"], [val(v.y), "num"],
                       fit(d.ref_hz, 4, 10), fit(d.enbw, 4, 9),
                       [v.unit, "", v.unit],
                       [desc, engineOnly(j) || deltaProblem(j) ? "status-warning" : "", desc], st];
        rows.push(cells);
        js.push(j);
        // In a narrow window "Input, reference" and the state go on a line of their own under the values (lockin.css,
        // REN-9): an empty cell under the number, then the two texts across the value columns (readSubRow).
        if (narrowReadout()) {
            const sub = [["", ""], cells[9], cells[10]];
            sub.sub = true;
            rows.push(sub);
            js.push(j);
        }
    }
    if (rows.length) showTable(readTable, js.join(",") + (narrowReadout() ? ":narrow" : ""), rows, js,
                               (cells, j) => (cells.sub ? readSubRow(cells) : tableRow(cells, j)));
    else showTable(readTable, "none", [[["No demodulator is on: set one in the panel on the right.", "small"]]], [-1],
                   noneRow);
    // the output rate with one decimal (interfaces.md, Section 9), in the heading's free room (shrink), so that the
    // Save CSV link after it stays where it is when the text comes or changes (LCK-23)
    const on = m.demods.find(d => d.enabled);
    const info = on ? `output rate ${fixedText(on.rate, 1)} Sa/s` +
        (CalUnits.system() !== "fs" && m.calibration !== undefined ?
            `; calibration ${m.calibration || "(unsaved)"}` : "") : "";
    if ($("li-info").textContent !== info) {
        $("li-info").textContent = info;
        $("li-info").title = info;
    }
}

// ---- strip chart and X-Y plot -----------------------------------------------------------------------------------------

function addFrames(buf) {
    const dv = new DataView(buf);
    const ch = dv.getUint32(4, true), n = dv.getUint32(8, true), x0 = dv.getFloat64(16, true), dx = dv.getFloat64(24, true);
    if (dx <= 0 || !n) return;
    const data = new Float32Array(buf, 32, ch * n);  // channel-major
    // A start afresh: another layout of the frames, or the time going back, which only a capture that started again
    // gives (the engine restarted, or the input was opened again), since the time is the capture index over the
    // capture rate whatever the output rate. While held it waits for Resume, so that the held plots stay.
    const relaid = ch !== chart.ch, back = chart.n > 0 && x0 < histT(chart.n - 1);
    if (relaid || back) {
        if (holding) return;
        if (relaid) Object.assign(chart, {ch, cap: 0, t: new Float64Array(0), d: new Float32Array(0), v: new Float32Array(0)});
        if (chart.n) chart.restart = {t: x0, why: relaid ? "the frames' layout changed" : "the capture started again (the engine restarted, or the input was opened again)", at: new Date()};
        histClear();
    }
    chart.rate = 1 / dx;  // the newest frames' output rate; a new rate keeps the frames held (each keeps its spacing)
    // While held, frames go on into the ring as long as they push out none that the held plots show (the strip
    // chart's span or the X-Y persistence back from the moment of Hold, everything with persistence 0); the rest are
    // dropped, a gap in the lines after Resume.
    let take = n;
    if (holding) {
        const nh = viewN(), persist = num("li-persist", 10);
        const first = !nh ? chart.n : persist > 0 ? histFirstAt(histT(nh - 1) - Math.max(num("li-span", 30), persist)) : 0;
        const room = Math.max(LI_MAX_FRAMES - chart.n, 0) + first;  // free slots, and the frames before the held view's
        take = Math.min(n, room);
        if (!take) return;
    }
    if (chart.cap < Math.min(LI_MAX_FRAMES, chart.n + take)) histGrow(Math.min(LI_MAX_FRAMES, chart.n + take));
    for (let k = 0; k < take; k++) {
        const s0 = chart.head;
        chart.t[s0] = x0 + k * dx;
        chart.d[s0] = dx;
        for (let c = 0; c < ch; c++) chart.v[s0 * ch + c] = data[c * n + k];
        chart.head = (s0 + 1) % chart.cap;
        if (chart.n < chart.cap) chart.n++;  // a full buffer: the newest frame took the oldest one's slot
    }
    chart.total += take;
    if (!holding) requestDraw(["strip", "polar"]);
}

function enabled() {
    const on = [];
    for (let j = 0; j < LI_DEMODS; j++) if (snap && snap.demods[j].enabled) on.push(j);
    return on;
}

// The Plots panel's tickboxes, Demodulators shown and PLLs shown (framework_plan.md, Section 92): the demodulators the strip chart and the X-Y plot
// draw, and the PLLs the strip chart draws for the PLL quantities; a box that is missing counts as ticked.
const ticked = id => { const b = $(id); return !b || b.checked; };
const shownDemods = () => enabled().filter(j => ticked(`li-show-d${j + 1}`));
function pllsOn() {
    const on = [];
    for (let p = 0; p < LI_PLLS; p++) if (snap && snap.plls && snap.plls[p] && snap.plls[p].enabled) on.push(p);
    return on;
}
const shownPlls = () => pllsOn().filter(p => ticked(`li-show-p${p + 1}`));
const pllQuantity = () => ["pllf", "pllerr"].includes($("li-quantity").value);
const pllColour = p => COLOURS[(4 + p) % COLOURS.length];  // apart from the first demodulators' colours

// The strip chart's lines reduced to what the canvas's pixels can show, as plot.js's spectrumPath does for a spectrum:
// of the frames that fall in one column of pixels only the lowest and the highest are drawn, in the order they came,
// so that a line has at most two points per column however long the history (up to LI_MAX_FRAMES frames for each of
// up to 16 lines), where it had one point per frame. Each point drawn is a frame of the history at its own place, and
// a column's lowest and highest frames span all of the line in that column, so the line looks as it did. The columns
// divide the whole canvas's width in device pixels: the plot area's own width follows from its left margin, which
// follows from the range found here, and is narrower, so that a column is never wider than one of its pixels. A line
// breaks where frames were missed, and θ where it wraps at ±180°, as before, each piece drawn from its first frame to
// its last. The same pass gives the lowest and highest value of all lines, for the automatic y range.
// fns: per line [c, f], c the channel of its demodulator's X (Y follows it) and f(x, y) its value from them.
// stripPts holds the points, [time, value, 1 where a piece starts] each, kept from draw to draw.
let stripPts = new Float64Array(3 * 8192);
let stripCols = new Float64Array(0), stripBreaks = new Uint8Array(0);
function stripReduce(fns, i0, nh, t0, t1, cols, theta) {
    const T = chart.t, Dt = chart.d, V = chart.v, ch = chart.ch, cap = chart.cap, k = cols / (t1 - t0);
    let n = 0, lo = Infinity, hi = -Infinity, lastAt = NaN;  // lastAt: the time of the point put last
    const put = (t, v, start) => {
        if (3 * n + 3 > stripPts.length) {
            const a = new Float64Array(2 * stripPts.length);
            a.set(stripPts);
            stripPts = a;
        }
        stripPts[3 * n] = t; stripPts[3 * n + 1] = v; stripPts[3 * n + 2] = start;
        n++;
        lastAt = t;
    };
    // Record the time geometry during the first line, including frames where
    // that line has no value. A single line needs neither storage nor a prepass.
    const shared = fns.length > 1;
    if (shared && nh - i0 > stripCols.length) {
        const size = Math.max(nh - i0, 2 * stripCols.length);
        stripCols = new Float64Array(size);
        stripBreaks = new Uint8Array(size);
    }
    const starts = [];
    for (const [c0, f] of fns) {
        const reuse = starts.length !== 0;
        starts.push(n);
        lastAt = NaN;
        // tp, vp: the frame before, as the line had it; broken: a frame without a value broke the line
        let started = false, broken = false, open = false, tp = 0, vp = 0, endT = 0, endV = 0;
        let col = -1, have = false, minT = 0, minV = 0, maxT = 0, maxV = 0;
        const flush = () => {  // the column's lowest and highest frame, in the order they came
            if (!have) return;
            if (minT <= maxT) { if (minT !== lastAt) put(minT, minV, 0); if (maxT !== lastAt) put(maxT, maxV, 0); }
            else { if (maxT !== lastAt) put(maxT, maxV, 0); if (minT !== lastAt) put(minT, minV, 0); }
            have = false;
        };
        for (let i = i0, s = (chart.head - chart.n + i0 + cap) % cap; i < nh; i++, s = s + 1 === cap ? 0 : s + 1) {
            const ti = T[s], v = f(V[s * ch + c0], V[s * ch + c0 + 1]);
            // frames further apart than 1.5 times the frame's own spacing lie on either side of missed frames (or of
            // a change of the output rate with a pause); θ jumps by a turn where it wraps at ±180°: the line breaks
            // there instead of crossing the plot
            const j = i - i0;
            const gap = reuse ? stripBreaks[j] : !started || ti - tp > 1.5 * Dt[s];
            const b = reuse ? stripCols[j] : Math.floor((ti - t0) * k);
            if (shared && !reuse) {
                stripCols[j] = b;
                stripBreaks[j] = gap;
            }
            const brk = gap || (theta && Math.abs(v - vp) > 180);
            started = true; tp = ti; vp = v;
            if (!Number.isFinite(v)) { broken = true; continue; }  // a frame without a value is not drawn
            if (v < lo) lo = v;
            if (v > hi) hi = v;
            if (brk || broken) {  // the piece before ends at its last frame, the new one starts at this frame
                broken = false;
                flush();
                if (open && endT !== lastAt) put(endT, endV, 0);
                put(ti, v, 1);
                col = b; have = true; minT = maxT = ti; minV = maxV = v;
            } else if (b !== col) {
                flush();
                col = b; have = true; minT = maxT = ti; minV = maxV = v;
            } else {
                if (v < minV) { minV = v; minT = ti; }
                if (v > maxV) { maxV = v; maxT = ti; }
            }
            open = true; endT = ti; endV = v;
        }
        flush();
        if (open && endT !== lastAt) put(endT, endV, 0);
    }
    starts.push(n);
    return {starts, lo, hi};
}

function drawStrip() {
    const P = strip, show = $("li-quantity").value, nh = viewN(), pll = pllQuantity();
    const on = pll ? shownPlls() : shownDemods();
    // frames of an engine from before the PLLs' columns hold none (a new layout starts the history again)
    const pllCols = chart.ch >= LI_PLL_BASE + LI_PLL_COLS * LI_PLLS;
    refreshStripX(); refreshStripY();
    if (nh < 2 || !on.length || (pll && !pllCols)) {
        P.m.l = 60;
        P.begin();
        P.message(nh < 2 ? EMPTY_PLOT : pll ? (!pllCols ? "the lock-in's frames carry no PLL" :
            !pllsOn().length ? "no PLL on" : "no PLL ticked in PLLs shown") :
            !enabled().length ? EMPTY_PLOT : "no demodulator ticked in Demodulators shown");
        P.frame("s", "");
        stripInfo(0);
        return;
    }
    const lines = [];  // [demodulator, 0: X / R / theta, 1: Y], or [PLL, 0] for the PLL quantities
    for (const j of on) { lines.push([j, 0]); if (show === "xy") lines.push([j, 1]); }
    // the history is in FS rms (or a ratio); each frame is shown in the units of its demodulator's factor in force
    // (demodUnits; interfaces.md, Section 22.6), so that theta gains arg c and R becomes |c| R
    const fns = lines.map(([j, w]) => {
        // a PLL: its frequency as the sum of the frame's two 32-bit parts (Hz), or its phase error rms (rad)
        if (pll) return show === "pllf" ? [LI_PLL_BASE + LI_PLL_COLS * j, (hi, lo) => hi + lo] :
            [LI_PLL_BASE + LI_PLL_COLS * j + 3, x => x];
        const u = demodUnits(j);
        const f = show === "xy" ? (w ? (x, y) => u.y(x, y) : (x, y) => u.x(x, y)) :
            show === "theta" ? (x, y) => Math.atan2(u.y(x, y), u.x(x, y)) * 180 / Math.PI :
            (x, y) => Math.hypot(u.x(x, y), u.y(x, y));
        return [2 * j, f];
    });
    // The time drawn (Section 9.8): it streams, so the view is kept in the history's own times; while x is zoomed it
    // stays and the chart stops following, at Home it follows again. Another quantity, other lines or another unit
    // drops the y view (the scale controls drop their axis's view).
    const tNew = histT(nh - 1), span = num("li-span", 30), xView = stripZoom.group.x;
    const t0 = xView ? xView[0] : tNew - span, t1 = xView ? xView[1] : tNew;
    const i0 = histFirstAt(t0), iEnd = xView ? Math.min(nh, histFirstAt(t1) + 1) : nh;
    const unitKey = pll ? show : plotUnit(on);  // the PLLs' lines are in Hz or rad whatever the units
    const axesKey = show + lines.map(([j, w]) => `${j}${w}`).join(",") + unitKey;
    if (stripAxes !== null && stripAxes !== axesKey) stripZoom.reset("y");
    stripAxes = axesKey;
    const red = stripReduce(fns, i0, iEnd, t0, t1, Math.max(1, Math.ceil(P.w * P.dpr)), show === "theta");
    let lo = Infinity, hi = -Infinity;
    if (show === "theta") { lo = -180; hi = 180; } else if (stripScale !== "auto" && !pll) {
        lo = show === "r" ? 0 : -stripScale; hi = stripScale;  // the scale from the heading; a trace beyond it is cut
    } else {
        lo = red.lo; hi = red.hi;  // every frame of every line in the span (stripReduce)
        if (!Number.isFinite(lo)) { lo = 0; hi = 0; }
        const key = show + lines.map(([j, w]) => `${j}${w}`).join(",") + unitKey;
        if (!stripAuto || stripAuto.key !== key) stripAuto = null;  // other quantities or units: a fresh range
        const r = niceRange(lo, hi, 5, stripAuto);
        stripAuto = {ymin: r.ymin, ymax: r.ymax, key};
        lo = r.ymin; hi = r.ymax;
    }
    // the view: the time above, and the values' range unless zoomed (then a 1-2-5 step of its own)
    const view = stripZoom.view({x: [tNew - span, tNew], y: [lo, hi]});
    if (view.yZoomed) [lo, hi] = view.y;
    const sy = view.yZoomed ? niceStep(hi - lo, 5) : show === "theta" ? 45 : stripScale !== "auto" && !pll ?
        niceStep(hi - lo, 5) : (hi - lo) / 5;
    // in V or Pa the axis's numbers and its unit take the SI prefix of its range (axisScale); θ stays in degrees
    const ps = show === "theta" || pll ? 1 : axisScale(on, Math.max(Math.abs(lo), Math.abs(hi)));
    const yTicks = ticks(lo, hi, sy, ps);
    // the left margin from the widest y label as measured, so that "0.0001005" is not cut at the canvas's edge (LCK-21);
    // set before the plot area is drawn, since its width follows from it; kept while the axis shows the same (the
    // quantity, the lines, the unit, the scale, the history since Clear, home or zoomed: Section 9.9), so that the
    // plot area, the time axis and its grid stay put as the range follows the data
    P.m.l = labelMargin(P.ctx, yTicks.map(([, label]) => label), 60,
        `${axesKey}|${stripScale}|${chart.gen}|${view.yZoomed ? "zoom" : "home"}`);
    P.begin();
    const X = s => (s - t0) / (t1 - t0) * P.pw, Y = y => (hi - y) / (hi - lo) * P.ph;
    const sx = niceStep(t1 - t0, 6), timeAxis = Engineering.time(t1 - t0);
    // the labels are the time before the newest frame, on the multiples of the step in the time drawn
    for (let s = Math.ceil((t0 - tNew) / sx - 1e-9) * sx; s <= t1 - tNew + sx * 1e-9; s += sx)
        P.gridX(X(tNew + s), fmt(s / timeAxis.scale, sx / timeAxis.scale));
    for (const [y, label] of yTicks) P.gridY(Y(y), label);
    P.clip();
    const c = P.ctx;
    // Each demodulator in its own colour, whatever else is on (usability review 6.7); with X and Y shown, Y is dashed.
    // The points are those stripReduce kept, a new piece where the line breaks.
    lines.forEach(([j, w], li) => {
        c.strokeStyle = cssVar(pll ? pllColour(j) : colourOf(j));
        c.setLineDash(w ? [5, 4] : []);
        c.lineWidth = 1.25;
        c.beginPath();
        for (let p = 3 * red.starts[li], e = 3 * red.starts[li + 1]; p < e; p += 3) {
            const px = P.m.l + X(stripPts[p]), py = P.m.t + Y(stripPts[p + 1]);
            if (stripPts[p + 2]) c.moveTo(px, py); else c.lineTo(px, py);
        }
        c.stroke();
    });
    c.setLineDash([]);
    P.unclip();
    c.font = FONT; c.textAlign = "left"; c.textBaseline = "top";
    const name = show === "xy" ? ["X", "Y (dashed)"] : show === "theta" ? ["θ"] : ["R"];
    lines.forEach(([j, w], k) => {
        c.fillStyle = cssVar(pll ? pllColour(j) : colourOf(j));
        c.fillText(pll ? `PLL ${j + 1}` : `${name[w]} ${j + 1}`, P.m.l + 8, P.m.t + 6 + 16 * k);
    });
    P.frame(timeAxis.unit + " (0: latest)", show === "theta" ? "θ (°)" : show === "pllf" ? "f (Hz)" :
        show === "pllerr" ? "phase error (rad)" : plotUnit(on, ps));
    if (holding) P.held();
    if (stripZoom.zoomed) P.zoomedMark(zoomedRight(P));
    if (staleSince) P.stale(...staleTexts());
    stripInfo(nh, tNew);
}

// The strip chart's heading says only "held" while held, and "started again" for one span after a start afresh that
// Clear did not make, its time and cause in the text's title; the count of points the chart holds is in the title of
// its Save CSV link, so that the full heading needs no room for it (ui_audit.md, LCK-9). Written only when it changes.
const STRIP_CSV_TITLE = $("li-strip-csv").title.replace(/\.$/, "");  // the count follows its own full stop
function stripInfo(points, tNewest) {
    const r = chart.restart, recent = r && points && tNewest - r.t < num("li-span", 30);
    const text = holding ? "held" : recent ? "started again" : "";
    const el = $("li-chart-info");
    if (el.textContent !== text) el.textContent = text;
    const why = recent ? `The plots' history started again at ${r.at.toLocaleTimeString()}: ${r.why}. Frames from ` +
        "before have no time in common with the new ones." : "";
    if (el.title !== why) el.title = why;
    const title = STRIP_CSV_TITLE + (points ? `. The strip chart holds ${points} points.` : "");
    if ($("li-strip-csv").title !== title) $("li-strip-csv").title = title;
}

// The square plot area of a plot: the largest square inside its margins, centred; background and frame in it only.
// The square of the X-Y plot and of the phasors, on whole pixels and an odd number of them a side, so that its middle
// row and column have centres: the X-Y plot's axes at home and the phasors' centre fall on them (drawPolar,
// drawPhasor), and the frame runs through the centres of the outer rows and columns (squareFrame).
function square(P) {
    const most = Math.max(1, Math.floor(Math.min(P.pw, P.ph))), side = most % 2 ? most : most - 1;
    const sq = {side, ox: Math.floor(P.m.l + (P.pw - side) / 2), oy: Math.floor(P.m.t + (P.ph - side) / 2)};
    const c = P.ctx;
    c.fillStyle = P.backdrop;  // the canvas is opaque: the colour behind it instead of clearing (Plot)
    c.fillRect(0, 0, P.w, P.h);
    c.fillStyle = cssVar("--plot");
    c.fillRect(sq.ox, sq.oy, side, side);
    c.font = FONT;
    return sq;
}

function squareFrame(P, sq) {
    const c = P.ctx;
    c.strokeStyle = cssVar("--frame"); c.lineWidth = 1;
    c.strokeRect(Math.round(sq.ox) + 0.5, Math.round(sq.oy) + 0.5, Math.round(sq.side) - 1, Math.round(sq.side) - 1);
}

function squareMessage(P, sq, text) {
    const c = P.ctx;
    c.fillStyle = cssVar("--text-disabled"); c.textAlign = "center"; c.textBaseline = "middle";
    const x = sq.ox + sq.side / 2, y = sq.oy + sq.side / 2;
    // a text wider than the square goes on two lines, split at the space nearest its middle (ui_audit.md, REN-9)
    const words = text.split(" ");
    if (words.length > 1 && c.measureText(text).width > sq.side - 8) {
        let best = 1;
        for (let i = 1; i < words.length; i++)
            if (Math.abs(words.slice(0, i).join(" ").length - text.length / 2) <
                Math.abs(words.slice(0, best).join(" ").length - text.length / 2)) best = i;
        c.fillText(words.slice(0, best).join(" "), x, y - 8);
        c.fillText(words.slice(best).join(" "), x, y + 8);
    } else c.fillText(text, x, y);
}

// Colour of demodulator number k among those on: that of its first line in the strip chart.
const demodColour = j => cssVar(colourOf(j));  // by the demodulator's number (usability review 6.7)

// X against Y over the strip chart's span, equal scales on both axes, the newest point marked.
// The X-Y trail's persistence: points older than `persist` seconds are not drawn (0: all kept since Clear), and the
// rest fade with age, linearly to nothing at `persist` or exponentially with a third of it as the time constant.
const FADE_STEPS = 12;  // the trail is drawn in this many bands of opacity
function trailAlpha(age, persist, fade) {
    if (fade === "none" || persist <= 0) return 1;
    if (fade === "exponential") return Math.exp(-3 * age / persist);
    return Math.max(0, 1 - age / persist);
}

// The largest |X| and |Y| of the demodulators `on` in their units (units) over frames i0 to nh - 1, which sets the X-Y
// plot's scale. A long history ("all since Clear": up to LI_MAX_FRAMES frames of each of 8 demodulators) was read
// through for it at every frame drawn. Now the result of each whole block of XY_BLOCK frames is kept by the block's
// number in the history (chart.total and chart.gen give each frame a number that stays while the frame is held), as long
// as the demodulators and their units' factors stay the same; each time only the frames at the two ends that fill no
// block are read. The result is that of reading every frame.
const XY_BLOCK = 1024;
const xyBlocks = {key: "", max: new Map()};
function xyExtent(on, units, i0, nh) {
    const key = `${chart.gen}|${on.map(j => `${j}:${units[j].re},${units[j].im}`).join(";")}`;
    if (key !== xyBlocks.key) { xyBlocks.key = key; xyBlocks.max.clear(); }
    const base = chart.total - chart.n;  // the number of the oldest frame held
    const read = (a, b) => {  // the frames numbered a to b - 1
        const V = chart.v, ch = chart.ch, cap = chart.cap;
        let r = 0;
        for (let i = a - base, s = slotOf(a - base); i < b - base; i++, s = s + 1 === cap ? 0 : s + 1)
            for (let k = 0; k < on.length; k++) {
                const j = on[k], x0 = V[s * ch + 2 * j], y0 = V[s * ch + 2 * j + 1], u = units[j];
                if (Number.isFinite(x0) && Number.isFinite(y0))
                    r = Math.max(r, Math.abs(u.x(x0, y0)), Math.abs(u.y(x0, y0)));
            }
        return r;
    };
    const a0 = base + i0, a1 = base + nh, b0 = Math.ceil(a0 / XY_BLOCK), b1 = Math.floor(a1 / XY_BLOCK);
    if (b0 >= b1) return read(a0, a1);
    let r = Math.max(read(a0, b0 * XY_BLOCK), read(b1 * XY_BLOCK, a1));
    for (let b = b0; b < b1; b++) {
        let m = xyBlocks.max.get(b);
        if (m === undefined) {
            m = read(b * XY_BLOCK, (b + 1) * XY_BLOCK);
            xyBlocks.max.set(b, m);
        }
        r = Math.max(r, m);
    }
    if (xyBlocks.max.size > b1 - b0 + 8)  // blocks of frames no longer in the range are dropped
        for (const b of xyBlocks.max.keys()) if (b < b0) xyBlocks.max.delete(b);
    return r;
}

function drawPolar() {
    const P = polar, nh = viewN(), on = shownDemods(), c = P.ctx;  // the demodulators ticked in Demodulators shown
    P.m.l = 60;
    if (nh < 2 || !on.length) {
        const sq = square(P);
        squareMessage(P, sq, EMPTY_PLOT);
        squareFrame(P, sq);
        return;
    }
    const persist = num("li-persist", 10), fade = $("li-fade").value, tNow = histT(nh - 1);
    const i0 = persist > 0 ? histFirstAt(tNow - persist) : 0;
    // X and Y in the units of each demodulator's factor in force, as in the strip chart (interfaces.md, Section 22.6)
    const units = [];
    for (const j of on) units[j] = demodUnits(j);
    let r = xyExtent(on, units, i0, nh);
    // fewer labels on a narrow plot, so that they do not touch: by the square's side with the least margin, which the
    // labels widen by a few pixels at most
    const div = Math.min(P.pw, P.ph) < 260 ? 2 : 4;
    polarAuto = niceRange(-(r || 1e-6), r || 1e-6, div, polarAuto);
    r = polarAuto.ymax;
    // both axes in the SI prefix of the range when it is in V or Pa (axisScale), as the scales are equal
    let s = 2 * r / div, ps = axisScale(on, r);
    // the view (Section 9.8): equal scales in the square, whose place the zoom reads from polarSquare; another unit
    // drops it; a zoomed view has a grid of its own on each axis, of one step
    const unitKey = plotUnit(on);
    if (polarUnit !== null && polarUnit !== unitKey) polarZoom.reset();
    polarUnit = unitKey;
    const view = polarZoom.view({x: [-r, r], y: [-r, r]});
    const [x0, x1] = view.x, [y0, y1] = view.y;
    if (view.zoomed) {
        s = niceStep(x1 - x0, div);
        ps = axisScale(on, Math.max(Math.abs(x0), Math.abs(x1), Math.abs(y0), Math.abs(y1)));
    }
    const grid = view.zoomed ? ticks(x0, x1, s, ps) : ticks(-r, r, s, ps), gridY = view.zoomed ? ticks(y0, y1, s, ps) : grid;
    // the left margin from the widest label as measured (LCK-21), before the square is placed in it; kept while the
    // axes show the same (Section 9.9), so that the square stays put as the range follows the data
    P.m.l = labelMargin(c, gridY.map(([, lab]) => lab), 60,
        `${unitKey}|${div}|${chart.gen}|${view.zoomed ? "zoom" : "home"}`);
    const sq = square(P);
    // A value goes to the square's pixel centres, the view's ends to those of its outer rows and columns, where the
    // frame runs, and a grid line through the centre of the pixel its value falls in (centreOf). The trace and the
    // newest point are drawn where their values go, not moved to a pixel, so an axis is drawn where 0 goes: at home
    // X = 0 and Y = 0 go to the centres of the middle column and row (the side is odd), and a zoomed view with an axis
    // in it is moved by less than a pixel to put that axis on a pixel centre. Rounding each line to the nearest whole
    // pixel and adding a half, as before, drew a line half a pixel below or right of its value on average and up to a
    // whole pixel, so that a trace at Y = 0 (a phase of 0) showed above the X axis.
    const centreOf = v => Math.floor(v) + 0.5;
    const X0 = x => sq.ox + 0.5 + (x - x0) / (x1 - x0) * (sq.side - 1);
    const Y0 = y => sq.oy + 0.5 + (y1 - y) / (y1 - y0) * (sq.side - 1);
    const dx = x0 < 0 && x1 > 0 ? centreOf(X0(0)) - X0(0) : 0, dy = y0 < 0 && y1 > 0 ? centreOf(Y0(0)) - Y0(0) : 0;
    const X = x => X0(x) + dx, Y = y => Y0(y) + dy;
    // the zoom reads the same mapping back (Section 9.8)
    polarSquare.m.l = sq.ox + 0.5 + dx; polarSquare.m.t = sq.oy + 0.5 + dy;
    polarSquare.pw = polarSquare.ph = Math.max(1, sq.side - 1);
    c.lineWidth = 1;
    gridY.forEach(([q, lab]) => {  // across, labelled at the left
        const py = centreOf(Y(q));
        c.strokeStyle = cssVar(Math.abs(q) < s / 1e6 ? "--frame" : "--grid");
        c.beginPath(); c.moveTo(sq.ox, py); c.lineTo(sq.ox + sq.side, py); c.stroke();
        c.fillStyle = cssVar("--text2");
        c.textAlign = "right"; c.textBaseline = "middle"; c.fillText(lab, sq.ox - 6, py);
    });
    grid.forEach(([q, lab], i) => {  // up, labelled below
        const px = centreOf(X(q));
        c.strokeStyle = cssVar(Math.abs(q) < s / 1e6 ? "--frame" : "--grid");
        c.beginPath(); c.moveTo(px, sq.oy); c.lineTo(px, sq.oy + sq.side); c.stroke();
        c.fillStyle = cssVar("--text2");
        // the bottom labels centred on their grid lines, but kept inside the canvas; the first starts at the square's
        // corner and the last ends at the other, so that the first does not sit under the left axis's lowest label
        // (ui_audit.md, ACT-9)
        const half = textWidth(c, lab) / 2 + 2;
        c.textBaseline = "top";
        if (i === 0) { c.textAlign = "left"; c.fillText(lab, sq.ox, sq.oy + sq.side + 6); }
        else if (i === grid.length - 1) { c.textAlign = "right"; c.fillText(lab, sq.ox + sq.side, sq.oy + sq.side + 6); }
        else { c.textAlign = "center"; c.fillText(lab, Math.max(half, Math.min(P.w - half, px)), sq.oy + sq.side + 6); }
    });
    c.save(); c.beginPath(); c.rect(sq.ox, sq.oy, sq.side, sq.side); c.clip();
    // The bands of opacity, the same for every demodulator: [first frame, frame after the last, band]. The opacity
    // falls with age (trailAlpha), so the band grows from the oldest frame to the newest, and where each band ends is
    // found by bisection instead of from the opacity of every frame.
    const bandOf = i => Math.min(FADE_STEPS - 1, Math.floor(trailAlpha(tNow - histT(i), persist, fade) * FADE_STEPS));
    const segs = [];
    for (let i = i0; i < nh;) {
        const b = bandOf(i);
        let lo = i + 1, hi = nh;  // the first frame of a later band, or nh
        if (lo < hi && bandOf(hi - 1) > b)
            while (lo < hi) { const mid = (lo + hi) >> 1; if (bandOf(mid) > b) hi = mid; else lo = mid + 1; }
        else lo = hi;
        segs.push([i, lo, b]);
        i = lo;
    }
    const T = chart.t, Dt = chart.d, V = chart.v, ch = chart.ch, cap = chart.cap, d = P.dpr;
    on.forEach(j => {
        const u = units[j];
        c.strokeStyle = demodColour(j);
        // One path per band of opacity: a new band starts at the frame where the age crosses into it, joined to the
        // frame before. A frame that lands in the same device pixel as the point drawn last in its band is not drawn
        // (on a slow or steady trail most frames do, and the line through them looks the same); a frame left out is
        // drawn after all where a piece or a band ends, so that each ends where it did.
        let band = -1, px0 = 0, py0 = 0, have = false, tp = 0, qx = NaN, qy = NaN, skipped = false;
        for (const [first, end, b] of segs)
            for (let i = first, s = slotOf(first); i < end; i++, s = s + 1 === cap ? 0 : s + 1) {
                const ti = T[s], x0 = V[s * ch + 2 * j], y0 = V[s * ch + 2 * j + 1];
                if (!Number.isFinite(x0) || !Number.isFinite(y0)) {
                    if (skipped) c.lineTo(px0, py0);
                    have = skipped = false;
                    continue;
                }
                const px = X(u.x(x0, y0)), py = Y(u.y(x0, y0)), cx = Math.floor(px * d), cy = Math.floor(py * d);
                const joined = have && ti - tp <= 1.5 * Dt[s];
                tp = ti;
                if (b !== band) {
                    if (band >= 0) { if (skipped) c.lineTo(px0, py0); c.stroke(); }
                    band = b;
                    c.globalAlpha = (b + 1) / FADE_STEPS;
                    c.beginPath();
                    if (joined) { c.moveTo(px0, py0); c.lineTo(px, py); } else c.moveTo(px, py);
                    skipped = false;
                } else if (!joined) {
                    if (skipped) c.lineTo(px0, py0);
                    c.moveTo(px, py);
                    skipped = false;
                } else if (cx === qx && cy === qy) skipped = true;
                else { c.lineTo(px, py); skipped = false; }
                qx = cx; qy = cy; px0 = px; py0 = py; have = true;
            }
        if (band >= 0) { if (skipped) c.lineTo(px0, py0); c.stroke(); }
        c.globalAlpha = 1;
        c.fillStyle = c.strokeStyle;
        const xn = histV(nh - 1, 2 * j), yn = histV(nh - 1, 2 * j + 1);
        if (Number.isFinite(xn) && Number.isFinite(yn)) {
            c.beginPath(); c.arc(X(u.x(xn, yn)), Y(u.y(xn, yn)), 3, 0, 2 * Math.PI); c.fill();
        }
    });
    c.restore();
    squareFrame(P, sq);
    c.fillStyle = cssVar("--text2"); c.textBaseline = "top";
    // the unit cut to the canvas's width where several units share the axis (LCK-21)
    c.textAlign = "left";
    c.fillText(fitCanvasText(c, `Y (${plotUnit(on, ps)})`, P.w - sq.ox - 2), sq.ox, Math.max(2, sq.oy - 18));
    c.textAlign = "right"; c.fillText("X", sq.ox + sq.side, sq.oy + sq.side + 18);
    if (holding) P.held();
    if (polarZoom.zoomed) P.zoomedMark(zoomedRight(P));
    if (staleSince) P.stale(...staleTexts());
}

// The phasors R∠θ of the demodulators that are on, from the newest snapshot, on circles of constant R and spokes
// every 30°; 0° points along +X, angles grow anticlockwise.
function drawPhasor() {
    const P = phasor, c = P.ctx, on = enabled();
    const sq = square(P);
    let cx = sq.ox + sq.side / 2, cy = sq.oy + sq.side / 2;
    // room for the angles outside the circle, from their widths as measured, so that "180°" and "0°" stay inside the
    // canvas (LCK-21): 22 px as before where they fit
    const tw = t => textWidth(c, t);
    let rad = Math.max(10, Math.min(sq.side / 2 - 22, cx - 6 - tw("180°"), P.w - 6 - tw("0°") - cx, cy - 18,
                                    P.h - cy - 18));
    const cxHome = cx;
    if (!on.length) {  // nothing to show: the outer circle and the note, no scale for nothing (usability review 4.8)
        c.lineWidth = 1;
        c.strokeStyle = cssVar("--frame");
        c.beginPath(); c.arc(cx, cy, rad, 0, 2 * Math.PI); c.stroke();
        squareMessage(P, sq, EMPTY_PLOT);
        if (staleSince) P.stale(...staleTexts());
        return;
    }
    // R and theta in the units of each demodulator's factor (interfaces.md, Section 22.6)
    const units = [];
    for (const j of on) units[j] = demodUnits(j);
    let rmax = 0;
    for (const j of on) rmax = Math.max(rmax, units[j].r(snap.demods[j].r));
    // the scale: the next grid step above the largest R, so that every arrow ends inside the outer circle
    if (!phasorAuto || rmax > phasorAuto.rs || rmax < phasorAuto.rs / 3) {
        const st = niceStep((rmax || 1e-6) * 1.05, 4);
        phasorAuto = {step: st, rs: Math.ceil((rmax || 1e-6) * 1.05 / st) * st};
    }
    const {step, rs} = phasorAuto, ps = axisScale(on, rs);  // the SI prefix of the outer circle's R in V or Pa
    // the view (Section 9.8): equal scales in the square, whose place the zoom reads from phasorSquare; at home the
    // circle of R rs has the radius rad about the square's centre, and a zoom moves the centre and the scale; another
    // unit drops the view
    phasorSquare.m.l = sq.ox; phasorSquare.m.t = sq.oy; phasorSquare.pw = phasorSquare.ph = sq.side;
    const unitKey = plotUnit(on);
    if (phasorUnit !== null && phasorUnit !== unitKey) phasorZoom.reset();
    phasorUnit = unitKey;
    const half = sq.side / 2 / rad * rs, view = phasorZoom.view({x: [-half, half], y: [-half, half]});
    const k = sq.side / (view.x[1] - view.x[0]);  // pixels per unit of R
    cx = sq.ox - view.x[0] * k; cy = sq.oy + view.y[1] * k; rad = rs * k;
    if (view.zoomed) { c.save(); c.beginPath(); c.rect(sq.ox, sq.oy, sq.side, sq.side); c.clip(); }
    c.lineWidth = 1;
    for (let q = step; q <= rs * (1 + 1e-9); q += step) {
        c.strokeStyle = cssVar(q >= rs * (1 - 1e-9) ? "--frame" : "--grid");
        c.beginPath(); c.arc(cx, cy, q / rs * rad, 0, 2 * Math.PI); c.stroke();
        if (q >= rs * (1 - 1e-9)) {  // only the outer circle is labelled: it gives the full scale; inner ones are grid
            c.fillStyle = cssVar("--text2"); c.textAlign = "left"; c.textBaseline = "bottom";
            c.fillText(fmt(q / ps, step / ps), cx + rad * Math.cos(Math.PI / 3) + 3,
                       cy - rad * Math.sin(Math.PI / 3));  // at 60 deg
        }
    }
    for (let a = 0; a < 360; a += 30) {
        const ca = Math.cos(a * Math.PI / 180), sa = Math.sin(a * Math.PI / 180);
        c.strokeStyle = cssVar(a % 90 ? "--grid" : "--frame");
        c.beginPath(); c.moveTo(cx, cy); c.lineTo(cx + rad * ca, cy - rad * sa); c.stroke();
        if (a % 90 === 0) {
            c.fillStyle = cssVar("--text2");
            c.textAlign = a === 0 ? "left" : a === 180 ? "right" : "center";
            c.textBaseline = a === 90 ? "bottom" : a === 270 ? "top" : "middle";
            c.fillText(`${a > 180 ? a - 360 : a}°`, cx + (rad + 4) * ca, cy - (rad + 4) * sa);  // outside the circle
        }
    }
    on.forEach((j, n) => {
        const d = snap.demods[j], u = units[j], L = u.r(d.r) / rs * rad, ph = u.phase(d.phase);
        const ex = cx + L * Math.cos(ph), ey = cy - L * Math.sin(ph);
        c.strokeStyle = c.fillStyle = demodColour(j);
        c.lineWidth = 2;
        c.beginPath(); c.moveTo(cx, cy); c.lineTo(ex, ey); c.stroke();
        if (L > 8) {  // arrowhead
            const hd = 8, a = Math.atan2(cy - ey, ex - cx);
            c.beginPath(); c.moveTo(ex, ey);
            c.lineTo(ex - hd * Math.cos(a - 0.4), ey + hd * Math.sin(a - 0.4));
            c.lineTo(ex - hd * Math.cos(a + 0.4), ey + hd * Math.sin(a + 0.4));
            c.closePath(); c.fill();
        }
        c.textAlign = "left"; c.textBaseline = "top";
        c.fillText(`${j + 1}`, sq.ox + 4, sq.oy + 4 + 16 * n);
    });
    if (view.zoomed) c.restore();
    c.lineWidth = 1;
    c.fillStyle = cssVar("--text2"); c.textAlign = "right"; c.textBaseline = "top";
    // the unit at the top right, cut where it would reach the "90°" above the circle (LCK-21)
    const unitRoom = sq.ox + sq.side - (cxHome + tw("90°") / 2 + 6);
    c.fillText(fitCanvasText(c, `R (${plotUnit(on, ps)})`, unitRoom), sq.ox + sq.side, sq.oy + 4);
    if (view.zoomed) P.zoomedMark(sq.ox + sq.side - 4, sq.oy + sq.side - 22);  // the top's corners hold the names and R
    if (staleSince) P.stale(...staleTexts());
}

// The plots to draw: new lock-in frames mark the strip chart and the X-Y plot, a snapshot the phasor diagram (and all
// three when the set of demodulators that are on changed); settings and resizing mark all. A call without a plot name,
// or with something else such as an event, marks all. The plots marked are drawn together in one animation frame, at
// most as often as the display setting allows (display.js, Section 9.7 of interfaces.md): on a computer that composites
// on its processor every canvas drawn again costs a copy and a composite of its own, so fewer and coalesced redraws
// are most of what the page can save.
const ALL_PLOTS = ["strip", "polar", "phasor"];
const drawMarked = ScmDisplay.scheduler(ALL_PLOTS, d => {
    if (d.has("strip")) drawStrip();
    if (d.has("polar")) drawPolar();
    if (d.has("phasor")) drawPhasor();
});

function requestDraw(which, now = false) {
    if (now) drawMarked.now(which); else drawMarked(which);
}

// ---- connection -----------------------------------------------------------------------------------------------------

// A lock-in plot is a history. Keep taking every binary frame even when the user switches
// tabs. Defer DOM updates and keep the latest snapshot with its actual arrival time.
let hiddenState = null, hiddenSnapshot = null;
const tabHidden = () => document.hidden === true;
function sendViews() {
    ws.send(JSON.stringify({type: "views", scope: false, spectrum: false, spectrogram: false, lockin: true, readout: false}));
}
document.addEventListener("visibilitychange", () => {
    if (tabHidden()) return;
    if (hiddenState) showState(hiddenState);
    if (hiddenSnapshot) showSnapshot(hiddenSnapshot.data, hiddenSnapshot.at);
    hiddenState = hiddenSnapshot = null;
    checkStale();
    requestDraw();
});

function connect() {
    ws = new WebSocket(`ws://${location.host}/ws`);
    (globalThis.scmSockets ||= []).push(ws);  // the header listens for the state on this connection (header.js)
    ws.binaryType = "arraybuffer";
    ws.onopen = sendViews;
    ws.onmessage = ev => {
        if (typeof ev.data === "string") {
            const m = JSON.parse(ev.data);
            if (m.type === "page") ScmReplies.hello(m);  // this connection's number (replies.js)
            else if (m.type === "state") {
                if (tabHidden()) hiddenState = m; else showState(m);
            } else if (m.type === "lockin") {
                if (tabHidden()) hiddenSnapshot = {data: m, at: Date.now()};
                else showSnapshot(m);
            }
        } else if (new DataView(ev.data).getUint32(0, true) === KIND_LOCKIN) {
            addFrames(ev.data);
        }
    };
    ws.onclose = () => {
        if (globalThis.ScmHeader?.isShutDown) return;  // shut down from this page (settings.js): nothing to connect to
        globalThis.ScmHeader?.retrying();
        setTimeout(connect, 1000);
    };
}

// ---- controls -------------------------------------------------------------------------------------------------------

for (let j = 0; j < LI_DEMODS; j++) {
    $("li-demod").add(new Option(`${j + 1}`, `${j}`));
    $("li-ratio").add(new Option(`demodulator ${j + 1}`, `${j}`));
}
for (let p = 0; p < LI_PLLS; p++) $("li-pll").add(new Option(`${p + 1}`, `${p}`));
$("li-demod").addEventListener("change", () => { loadDemod(demodIndex(), true); if (cfg) showReplies(); });
$("li-pll").addEventListener("change", () => { loadPll(pllIndex(), true); if (cfg) showReplies(); });
["li-input", "li-ref", "li-poles"].forEach(id => $(id).addEventListener("change", fields));
for (const id of ["li-rate", "li-means"]) {
    $(id).addEventListener("input", () => { $(id).dataset.touched = "1"; showPending("demod"); });
    $(id).addEventListener("change", () => { $(id).dataset.touched = "1"; showPending("demod"); });
    $(id).addEventListener("keydown", e => { if (e.key === "Enter") { e.preventDefault(); $("li-set").click(); } });
}
// Each panel's Set (the PLL's Start PLL) has one handler that checks the panel's fields, sends, and only then clears
// the panel's "not applied: press …" (usability review 2.8): a field left empty or out of bounds is named on the panel's
// reply line and nothing is sent, so the note stays; once sent, a refusal comes back on that line.
$("li-set").addEventListener("click", () => {
    if (sendDemod("set", {settings: settings()})) {
        delete $("li-rate").dataset.touched;
        delete $("li-means").dataset.touched;
        clearEdits("demod");
    }
});
$("li-off").addEventListener("click", () => sendDemod("off"));
// The zoom spectrum window with the selected demodulator chosen (framework_plan.md, Sections 99.11 and 99.17;
// interfaces.md, Section 40.5): a link to /zoom?demod=J, its address following the demodulator selected, so that a
// middle click, a copied address or a bookmark names it too; a plain left click opens the window of 1200 by 820 pixels
// named scm-zoom, which the main page's spectrum heading opens as well.
const zoomUrl = () => `/zoom?demod=${demodIndex()}`;
function showZoomLink() {
    const url = zoomUrl();
    if ($("li-zoom").getAttribute("href") !== url) $("li-zoom").setAttribute("href", url);
}
$("li-zoom").addEventListener("click", (ev = {}) => {
    showZoomLink();
    if ((ev.button ?? 0) !== 0 || ev.ctrlKey || ev.shiftKey || ev.metaKey || ev.altKey) return;
    const w = typeof window.open === "function" ? window.open(zoomUrl(), "scm-zoom", "popup,width=1200,height=820") : null;
    if (!w) return;  // the pop-up refused: the link opens as a link
    if (ev.preventDefault) ev.preventDefault();
    if (w.focus) w.focus();
});
$("li-demod").addEventListener("change", showZoomLink);
showZoomLink();
$("li-auto").addEventListener("click", () => sendDemod("autophase"));
// Restart: the selected demodulator's filters only (command 53 with its number); the others and the PLLs run on
$("li-reset").addEventListener("click", () => sendDemod("reset"));
$("li-pset").addEventListener("click", () => {
    if (!fieldNote("li-p-msg", badFields(FORMS.pll.fields))) return;
    const sent = send({type: "lockin", action: "pll_set", index: pllIndex(),
        settings: {channel: parseInt($("li-pch").value, 10) - 1, f_start: num("li-pf", 1000),
                   bandwidth: num("li-pbw", 10), lock_limit: num("li-plock", 0.05),
                   min_amplitude: num("li-pmin", 1e-4)}}, "li-p-msg");
    if (sent) clearEdits("pll");
});
$("li-poff").addEventListener("click", () => send({type: "lockin", action: "pll_off", index: pllIndex()}, "li-p-msg"));
// ---- feedback (interfaces.md, Section 16.6) ---------------------------------------------------------------------------

let fbLoaded = -1, ctlLoaded = false;
const fbIndex = () => parseInt($("li-f-n").value, 10);

// ---- the frequency knob (knob.js; interfaces.md, Section 8.8) ------------------------------------------------------
// A demodulator or a fast demodulator that is on, on a fixed oscillator, with no other change of its form waiting, is
// retuned at each step (command 76: the phase goes on and the filter keeps its state), at most one message every 50 ms
// and the last value always sent; otherwise a step waits for the panel's button as a typed value does. The PLL's start
// frequency always waits for Start PLL. The largest frequency is the last millihertz below half the input's rate over
// the harmonic in the form.
const liInputRate = () => (lastState && lastState.input && lastState.input.rate > 0 ? lastState.input.rate : 0);
function knobTop(harmId) {
    const fs = liInputRate(), h = harmId ? Math.max(1, Math.round(num(harmId, 1))) : 1;
    return fs > 0 ? (Math.ceil(fs / 2 / h * 1000) - 1) / 1000 : 1e6;
}
const formEdited = form => FORMS[form].fields.some(id => $(id).dataset.edited);
const retuneDemod = Knob.throttle(m => send(m, "li-msg"), 50);
const retuneFast = Knob.throttle(m => send(m, "li-f-msg"), 50);
const rephaseDemod = Knob.throttle(m => send(m, "li-msg"), 50);
const rephaseFast = Knob.throttle(m => send(m, "li-f-msg"), 50);
const KNOB_LI = {
    demod: {
        title: () => `Demodulator ${demodIndex() + 1}: frequency`, input: $("li-freq"), unit: "Hz", decimals: 3,
        min: () => 0.001, max: () => knobTop("li-harm"),
        live() {
            const j = demodIndex(), d = cfg && cfg.demods && cfg.demods[j];
            return !!(d && d.on && d.ref === "oscillator" && !engineOnly(j) && !formEdited("demod"));
        },
        apply(v) {
            if (this.live()) {
                retuneDemod({type: "lockin", action: "retune", index: demodIndex(), freq_hz: v});
            } else {
                $("li-freq").dataset.edited = "1";
                showPending("demod");
            }
        },
        status() { return this.live() ? "Each step retunes the demodulator at once." : "Not applied: press Set demodulator."; },
    },
    fast: {
        title: () => `Fast demodulator ${fbIndex() + 1}: frequency`, input: $("li-f-freq"), unit: "Hz", decimals: 3,
        min: () => 0.001, max: () => knobTop("li-f-harm"),
        live() {
            const f = cfg && cfg.fast && cfg.fast[fbIndex()];
            return !!(f && f.on && f.ref === "oscillator" && !formEdited("fast"));
        },
        apply(v) {
            if (this.live()) {
                retuneFast({type: "lockin", action: "fast_retune", index: fbIndex(), freq_hz: v});
            } else {
                $("li-f-freq").dataset.edited = "1";
                showPending("fast");
            }
        },
        status() {
            return this.live() ? "Each step retunes the fast demodulator at once." : "Not applied: press Set fast demodulator.";
        },
    },
    // The phase offsets, to 0.001 degree, going round at -180 and 180 degrees: a step turns a demodulator that runs,
    // set by this gateway, with nothing else of its form waiting, at once (interfaces.md, Section 16.9), and otherwise
    // waits for the panel's Set, as typing does.
    phase: {
        title: () => `Demodulator ${demodIndex() + 1}: phase offset`, input: $("li-phase"), unit: "°", decimals: 3,
        min: () => -180, max: () => 180, wrap: true,
        live() {
            const j = demodIndex(), d = cfg && cfg.demods && cfg.demods[j];
            return !!(d && d.on && !engineOnly(j) && !formEdited("demod"));
        },
        apply(v) {
            if (this.live()) {
                rephaseDemod({type: "lockin", action: "phase", index: demodIndex(), phase_deg: v});
            } else {
                $("li-phase").dataset.edited = "1";
                showPending("demod");
            }
        },
        status() {
            return this.live() ? "Each step turns the demodulator's phase at once." : "Not applied: press Set demodulator.";
        },
    },
    fastPhase: {
        title: () => `Fast demodulator ${fbIndex() + 1}: phase offset`, input: $("li-f-phase"), unit: "°", decimals: 3,
        min: () => -180, max: () => 180, wrap: true,
        live() {
            const f = cfg && cfg.fast && cfg.fast[fbIndex()];
            return !!(f && f.on && !formEdited("fast"));
        },
        apply(v) {
            if (this.live()) {
                rephaseFast({type: "lockin", action: "fast_phase", index: fbIndex(), phase_deg: v});
            } else {
                $("li-f-phase").dataset.edited = "1";
                showPending("fast");
            }
        },
        status() {
            return this.live() ? "Each step turns the fast demodulator's phase at once."
                               : "Not applied: press Set fast demodulator.";
        },
    },
    pll: {
        title: () => `PLL ${pllIndex() + 1}: start frequency`, input: $("li-pf"), unit: "Hz", decimals: 3,
        min: () => 0, max: () => knobTop(null),
        apply() {
            $("li-pf").dataset.edited = "1";
            showPending("pll");
        },
        status: () => "Not applied: press Start PLL (0 Hz: the PLL finds the frequency).",
    },
};
$("li-freq-knob").addEventListener("click", () => Knob.open(KNOB_LI.demod, $("li-freq-knob")));
$("li-f-freq-knob").addEventListener("click", () => Knob.open(KNOB_LI.fast, $("li-f-freq-knob")));
$("li-pf-knob").addEventListener("click", () => Knob.open(KNOB_LI.pll, $("li-pf-knob")));
$("li-phase-knob").addEventListener("click", () => Knob.open(KNOB_LI.phase, $("li-phase-knob")));
$("li-f-phase-knob").addEventListener("click", () => Knob.open(KNOB_LI.fastPhase, $("li-f-phase-knob")));
// Units on the page (usability review 6.1): phase in degrees throughout, for the held quantity and for the actuator,
// although the engine works in radians; the page converts when it sends and when it shows (interfaces.md 16.6). The
// gateway takes the setpoint in degrees already and every other number in the engine's units.
const ACT_UNITS = {amplitude: "FS peak", phase: "°", frequency: "Hz"};
const Q_UNITS = {r: "FS rms", x: "FS rms", y: "FS rms", phase: "°"};
const RAD = Math.PI / 180;
const actScale = a => a === "phase" ? RAD : 1;  // engine units per page unit of the actuator
const qScale = q => q === "phase" ? RAD : 1;    // the same for the held quantity (its error)
// A gain is actuator change per unit of error: k_engine = k_page × actScale / qScale.
const gainToEngine = (k, q, a) => k * actScale(a) / qScale(q);
const gainToPage = (k, q, a) => k * qScale(q) / actScale(a);
const round6 = v => +Number(v).toPrecision(6);
// Limits offered when the actuator changes, and the fields' bounds, in page units: an amplitude never above 1 FS peak
// (the engine refuses more), a phase within a turn either side, a frequency within the audio band.
const ACT_LIMITS = {amplitude: [0, 0.5, 0, 1], phase: [-180, 180, -360, 360], frequency: [20, 20000, 1, 24000]};

function actuatorLimits() {
    const [lo, hi] = ACT_LIMITS[$("li-c-act").value];
    for (const id of ["li-c-min", "li-c-max"]) $(id).dataset.edited = "1";
    $("li-c-min").value = +lo.toFixed(4);
    $("li-c-max").value = +hi.toFixed(4);
    showPending("ctl");
}

// Called at every state message (loadFast, loadCtl), so each flag, label and bound is written only when it changes.
function fbFields() {
    const gen = $("li-f-ref").value === "generator";
    setProp($("li-f-tone"), "disabled", !gen);
    setProp($("li-f-freq"), "disabled", gen);
    setProp($("li-f-freq-knob"), "disabled", gen);
    const q = $("li-c-q").value, act = $("li-c-act").value, qu = Q_UNITS[q], au = ACT_UNITS[act];
    setText($("li-c-sp-label"), `Setpoint (${qu})`);
    setText($("li-c-kp-label"), `Proportional gain (${au} per ${qu})`);
    setText($("li-c-ki-label"), `Integral gain (${au} per ${qu} per s)`);
    setText($("li-c-min-label"), `Actuator minimum (${au})`);
    setText($("li-c-max-label"), `Actuator maximum (${au})`);
    setText($("li-c-slew-label"), `Slew limit (${au} per s, 0: none)`);
    // the fields' bounds follow the actuator shown, also when it comes from the gateway's settings
    const [, , min, max] = ACT_LIMITS[act];
    for (const id of ["li-c-min", "li-c-max"]) { setProp($(id), "min", String(min)); setProp($(id), "max", String(max)); }
}

function loadFast(j, fresh) {
    if (!cfg || !cfg.fast) return;
    if (fresh) clearEdits("fast");
    const f = cfg.fast[j];
    follow("li-f-in", f.input + 1); follow("li-f-ref", f.ref); follow("li-f-tone", f.tone + 1);
    follow("li-f-freq", f.freq_hz); follow("li-f-harm", f.harmonic); follow("li-f-phase", f.phase_deg);
    follow("li-f-poles", f.poles); follow("li-f-tau", f.tau);
    fbLoaded = j;
    fbFields();
}

function loadCtl() {
    if (!cfg || !cfg.ctl) return;
    const c = cfg.ctl, q = c.quantity, a = c.actuator;
    follow("li-c-demod", c.demod); follow("li-c-q", q); follow("li-c-act", a);
    follow("li-c-tone", c.tone + 1); follow("li-c-sp", c.setpoint);
    follow("li-c-kp", round6(gainToPage(c.kp, q, a))); follow("li-c-ki", round6(gainToPage(c.ki, q, a)));
    follow("li-c-min", round6(c.out_min / actScale(a))); follow("li-c-max", round6(c.out_max / actScale(a)));
    follow("li-c-slew", round6(c.slew / actScale(a)));
    ctlLoaded = true;
    fbFields();
}

function showFeedbackState() {
    if (!cfg || !cfg.fast) {
        $("li-fb-sum").textContent = "Feedback: not offered by this gateway";
        return;
    }
    loadFast(fbIndex(), fbLoaded !== fbIndex());
    loadCtl();
    feedbackSummary();
    const loop = delta && !delta.stale && delta.loop_ms != null;  // the values in view, where the crossover comes from in the bubble
    $("li-fb-loop").textContent = loop ? loopText() : "Loop: measure the offset first.";
    $("li-fb-loop-about").textContent = loop ? "From the last measurement of the Output-to-input offset. " +
        loopAbout() : "";
    $("li-fb-loop-about-i").hidden = !loop;
}

// The loop through the interface and the crossover it allows, in one wording on the offset's line and in the Feedback
// box (ui_audit.md, LCK-16): from the last measurement of the offset (delta.loop_ms, delta.crossover_hz).
// The loop's parts and where the crossover comes from, for the bubbles of the offset's and the feedback's loop lines
// (gateway/src/delta_est.cpp: the crossover of an integrator with a pure delay at a 45° phase margin).
function loopAbout() {
    return `The loop is the time from a change of the output to its arrival at the input, the sum of the output queue ` +
        `(${delta.queue_ms.toFixed(1)} ms), the median of the frames written ahead of the device's position; the time ` +
        `beyond the time stamps (${delta.outside_ms.toFixed(1)} ms), the measured offset less the one from the time ` +
        "stamps; and the gateway's polls (4 ms). The crossover is 1/(8 T), T being the loop: the highest frequency a " +
        "feedback loop with an integrator and this delay can follow at a 45° phase margin, the integrator taking 90° of " +
        "phase and the delay 360° times the frequency times T.";
}

const loopText = () => `Loop about ${delta.loop_ms.toFixed(1)} ms, crossover about ${g(delta.crossover_hz, 2)} Hz.`;

// The fast demodulators and the controller that the gateway's settings have on but the engine does not run (after an
// engine restart): on a reserved line of their own under the Feedback box, in the caution colour, written only when it
// changes (ui_audit.md, LCK-10); empty while no snapshot or no data come. c: the snapshot's controller, or null.
function feedbackSync(c) {
    let text = "";
    if (c && snap && snap.fast) {
        const fast = cfg.fast.map((f, j) => (f.on && snap.fast[j] && !snap.fast[j].enabled ? j + 1 : 0)).filter(x => x);
        const names = [];
        if (fast.length) names.push(`Fast demodulator${fast.length > 1 ? "s" : ""} ${andList(fast)}`);
        if (cfg.ctl.on && !c.on) names.push(names.length ? "the controller" : "The controller");
        const many = fast.length > 1 || names.length > 1;
        if (names.length) text = `${names.join(" and ")} ${many ? "are" : "is"} set on in the gateway but not running ` +
            `in the engine (restarted?): Set ${many ? "them" : "it"} again.`;
    }
    const e = $("li-fb-sync");
    if (e.textContent !== text) {
        e.textContent = text;
        e.title = text;
    }
}

// The folded box's summary from what the engine reports (the snapshot), so that it never claims a controller acts
// that is held, without a tone, or not running at all (usability review 3.2); a disagreement between the gateway's
// settings and the engine (after an engine restart) is said on a line of its own (feedbackSync).
function feedbackSummary() {
    const sum = $("li-fb-sum");
    // Keep the same spans while the status is unchanged, even when the snapshot
    // arrives ten times a second. Remove old trailing states on disconnect.
    let n = 0;
    const add = (text, cls = "") => {
        let sp = sum.childNodes[n++];
        if (!sp || sp.nodeType !== 1) {
            sp = document.createElement("span");
            if (sum.childNodes[n - 1]) sum.replaceChild(sp, sum.childNodes[n - 1]);
            else sum.append(sp);
        }
        setText(sp, text);
        setProp(sp, "className", cls);
    };
    const finish = controller => {
        if (sum.childNodes.length > n) sum.replaceChildren(...Array.from(sum.childNodes).slice(0, n));
        setProp(sum, "title", sum.textContent);
        feedbackSync(controller);
    };
    add("Feedback: ");
    if (staleSince) {
        add(staleText(), "status-error");
        finish(null);
        return;
    }
    if (!snap || !snap.fast || !snap.ctl) {
        add("no engine report yet");
        finish(null);
        return;
    }
    const fast = snap.fast.map((f, j) => f.enabled ? `${j + 1} ${f.valid ? "valid" : "settling"}` : null).filter(x => x);
    add(`fast demodulators ${fast.length ? fast.join(", ") : "off"}; controller `);
    const c = snap.ctl;
    if (!c.on) add("off");
    else {
        const what = `holds ${c.quantity === "phase" ? "θ" : c.quantity.toUpperCase()} by the tone's ${c.actuator}: `;
        const [txt, cls] = c.outside ? ["not started (present value outside the limits)", "status-error"] :
            c.no_tone ? ["no tone to act on", "status-error"] : c.held ? ["held", "status-warning"] :
            c.limited ? ["at a limit", "status-warning"] : ["acting", "status-ok"];
        add(what);
        add(txt, cls);
    }
    finish(c);
}

const fastLines = {key: null, nodes: [], parts: []};
const controlLines = {key: null, nodes: [], parts: []};
function feedbackLine(label) {
    const head = document.createElement("div"), tag = document.createElement("span");
    if (label) head.append(label);
    else head.className = "li-state-line";
    head.append(tag);
    const line = document.createElement("div"), nums = document.createElement("span");
    line.append(nums);
    return {nodes: [head, line], head, tag, nums};
}

function showFeedbackSnapshot(m) {
    if (cfg && cfg.fast) feedbackSummary();
    const fast = $("li-f-read"), ctl = $("li-c-read");
    if (!selectionIn(fast)) {
        const on = [];
        (m.fast || []).forEach((f, j) => { if (f.enabled) on.push(j); });
        const lines = liveLines(fast, fastLines, on.join(","), on.length, k => feedbackLine("Fast " + (on[k] + 1) + ": "));
        const v = x => staleSince ? null : x;
        on.forEach((j, k) => {
            const f = m.fast[j], {tag, nums} = lines[k];
            setText(tag, staleSince ? "no data" : f.valid ? "valid" : "settling");
            setProp(tag, "className", staleSince ? "status-error" : f.valid ? "status-ok" : "status-warning");
            setProp(tag, "title", staleSince ? staleText() : "");
            // The controller and its set point are always in FS rms (Section 22.6).
            setHtml(nums, `R ${fsci(v(f.r))} FS rms (${fnum(v(dbOf(f.r)), 3, 2, true)} dBFS), ` +
                `θ ${fnum(v(deg(f.phase)), 3, 2, true)}°, X ${fsci(v(f.x))}, Y ${fsci(v(f.y))}, ` +
                `ENBW ${fnum(v(f.enbw), 3, 4, false)} Hz`);
        });
    }
    if (selectionIn(ctl)) return;
    const on = !!m.ctl?.on;
    const parts = liveLines(ctl, controlLines, on, on ? 1 : 0, () => feedbackLine(""));
    if (on) ctlRead(m.ctl, parts[0]);
}

// Keep the state separate from the numeric fields so a warning never moves a value.
function ctlRead(c, {head, tag, nums}) {
    const as = actScale(c.actuator), v = x => (staleSince ? null : x);
    if (!staleSince && c.outside) {  // not started: clamping to the limits would step the output, so the engine does not act
        setText(tag, "not started: the tone's present value lies outside the limits");
        setProp(tag, "className", "status-error");
        setProp(head, "title", tag.textContent);
        setHtml(nums, `${c.actuator} now ${fsci(c.output / as)} ${ACT_UNITS[c.actuator]}, limits ` +
                    `${fsci(c.out_min / as)} to ${fsci(c.out_max / as)}; widen them or change the tone, then press ` +
                    "Set controller");
        return;
    }
    const [txt, cls] = staleSince ? ["no data", "status-error"] : c.no_tone ? ["no tone to act on", "status-error"] :
        c.held ? ["held: no valid fast output", "status-warning"] : c.limited ? ["at a limit", "status-warning"] :
        ["acting", "status-ok"];
    setText(tag, txt);
    setProp(tag, "className", cls);
    setProp(head, "title", staleSince ? staleText() : txt);
    const unit = Q_UNITS[c.quantity], qs = qScale(c.quantity);
    setHtml(nums, `measured ${fsci(v(c.measured / qs))}, error ${fsci(v(c.error / qs))} ${unit}; ` +
                `${c.actuator} ${fsci(v(c.output / as))} ${ACT_UNITS[c.actuator]}`);
}

$("li-f-n").addEventListener("change", () => { loadFast(fbIndex(), true); if (cfg) showReplies(); });
["li-f-ref", "li-c-q", "li-c-act"].forEach(id => $(id).addEventListener("change", fbFields));
$("li-c-act").addEventListener("change", actuatorLimits);  // limits of the new actuator, not the old one's numbers
// One handler per Set, as for the demodulator: check the fields, send, then clear the note.
$("li-f-set").addEventListener("click", () => {
    if (!fieldNote("li-f-msg", badFields(["li-f-in", "li-f-tone", "li-f-freq", "li-f-harm", "li-f-phase", "li-f-tau"])))
        return;
    const sent = send({type: "lockin", action: "fast_set", index: fbIndex(), settings: {
        input: Math.max(0, Math.round(num("li-f-in", 1)) - 1), ref: $("li-f-ref").value,
        tone: Math.max(0, Math.round(num("li-f-tone", 1)) - 1), freq_hz: num("li-f-freq", 1000),
        harmonic: Math.max(1, Math.round(num("li-f-harm", 1))), phase_deg: num("li-f-phase", 0),
        poles: parseInt($("li-f-poles").value, 10), tau: num("li-f-tau", 0.005)}}, "li-f-msg");
    if (sent) clearEdits("fast");
});
$("li-f-off").addEventListener("click", () => send({type: "lockin", action: "fast_off", index: fbIndex()}, "li-f-msg"));
$("li-c-set").addEventListener("click", () => {
    if (!fieldNote("li-c-msg", badFields(["li-c-tone", "li-c-sp", "li-c-kp", "li-c-ki", "li-c-min", "li-c-max",
                                          "li-c-slew"]))) return;
    if (sendCtl()) clearEdits("ctl");
});

// The controller's settings in the gateway's units: the setpoint as shown (degrees for θ), the gains, limits and slew
// converted from the page's degrees to the engine's radians where the quantity or the actuator is a phase. Returns
// whether it sent.
function sendCtl() {
    const q = $("li-c-q").value, a = $("li-c-act").value, as = actScale(a);
    return send({type: "lockin", action: "ctl_set", settings: {
        demod: parseInt($("li-c-demod").value, 10), quantity: q, actuator: a,
        tone: Math.max(0, Math.round(num("li-c-tone", 1)) - 1), setpoint: num("li-c-sp", 0.01),
        kp: gainToEngine(num("li-c-kp", 0), q, a), ki: gainToEngine(num("li-c-ki", 1), q, a),
        out_min: num("li-c-min", 0) * as, out_max: num("li-c-max", 0.5) * as, slew: num("li-c-slew", 0) * as}},
        "li-c-msg");
}
$("li-c-off").addEventListener("click", () => send({type: "lockin", action: "ctl_off"}, "li-c-msg"));

// The offset's Measure and Set check their fields first, as every Set does; a field left empty is named on the
// offset's reply line, which keeps the note against the gateway's next state message for a while (showDelta).
$("li-d-measure").addEventListener("click", () => {
    if (!fieldNote("li-d-msg", badFields(["li-d-level", "li-d-sec", "li-d-in"]))) return;
    send({type: "delta", action: "measure", level_db: num("li-d-level", -20), seconds: num("li-d-sec", 0.5),
          outputs: parseInt($("li-d-out").value, 10), input: Math.max(0, Math.round(num("li-d-in", 1)) - 1)},
         "li-d-msg");
});
$("li-d-set").addEventListener("click", () => {
    if (!fieldNote("li-d-msg", badFields(["li-d-frames"]))) return;
    send({type: "delta", action: "set", frames: num("li-d-frames", NaN)}, "li-d-msg");
});
$("li-hist").addEventListener("change", () => {  // hours on the page, 0.01 to 1000 (plan Section 54)
    const hours = Math.min(1000, Math.max(0.01, num("li-hist", 10)));
    $("li-hist").value = hours;
    send({type: "lockin", history_s: hours * 3600});
});
$("li-strip-rec").addEventListener("click", () => {  // Start saving / Stop saving (plan Section 56)
    if (!cfg || cfg.history_recording === undefined) return;
    send({type: "lockin", history_record: !cfg.history_recording});
});
$("li-strip-clear").addEventListener("click", () => {  // Clear CSV, after asking
    const kept = cfg && cfg.history_kept ? `${cfg.history_kept} frames` : "everything it holds";
    if (!confirm(`Delete the gateway's history behind Save CSV (${kept})? This cannot be undone.\n\n` +
                 "The strip chart on this page is a separate buffer and keeps its points.")) return;
    send({type: "lockin", history_clear: true});
});
$("li-hold").addEventListener("click", () => {
    holding = !holding;
    if (holding) chart.heldTotal = chart.total;  // the plots show the frames up to here until Resume (viewN)
    $("li-hold").textContent = holding ? "Resume plots" : "Hold plots";
    requestDraw();
});
// Clear: the page's history behind the strip chart and the X-Y plot starts again from the next frames (the phasor
// diagram shows the present values only; the gateway's history for Save CSV is not touched)
$("li-clear").addEventListener("click", () => {
    histClear();
    chart.restart = null;
    stripAuto = polarAuto = null;  // the axes start afresh with the new history
    send({type: "lockin", action: "stats", reset: true}, "li-stats-msg");  // and the engine's statistics
    requestDraw();
});
// The y scale's box: the scale as the axis draws it, with the axis's SI prefix (axisScale) and its unit without "rms",
// "±2 mV" for X and Y and "2 mV" for R (0 to the value), so that the number reads in the unit above the plot. An axis
// shared by several units, or by ratios alone, takes no prefix: the box then gives the number alone, in the base units
// of the axis's labels. With no demodulator on, the unit is the one the scale was set in (stripScaleIn). The box has
// one width in lockin.html, enough for every value of STRIP_SCALES in FS, V and Pa ("±0.005 FS").
function stripScaleText(v) {
    if (v === "auto") return "Auto";
    const on = enabled(), units = [...new Set(on.map(j => demodUnits(j).linear))];
    const unit = on.length ? (units.length === 1 ? units[0] : null) : stripScaleIn;
    const scale = on.length ? axisScale(on, v) : CalUnits.prefix(v, stripScaleIn).scale;
    const n = v / scale, t = n >= 1e-3 ? String(Number(n.toPrecision(3))) : n.toExponential(0);
    const name = unit === null || unit === "ratio" ? "" : " " + CalUnits.prefix(v, unit, scale).unit.replace(/ rms$/, "");
    return ($("li-quantity").value === "r" ? "" : "±") + t + name;
}

// The strip chart's scale controls in its heading: "-" and "+" beside the time span field, which step it through 1-2-5
// values (and so the window of the engine's statistics, as typing does), and the y scale with Auto.
refreshStripX = scaleControl("li-x", {values: () => STRIP_SPANS, get: () => num("li-span", 30),
    set: v => setField($("li-span"), v)});
refreshStripY = scaleControl("li-y", {values: () => STRIP_SCALES, get: () => stripScale,
    set: v => {
        stripScale = v;
        stripScaleIn = CalUnits.SYSTEMS[CalUnits.system()].linear;
        stripZoom.reset("y");  // the y scale control: the y view goes (Section 9.8)
        requestDraw("strip");
    },
    text: stripScaleText,
    auto: () => stripAuto ? Math.max(Math.abs(stripAuto.ymin), Math.abs(stripAuto.ymax)) : null,
    fixed: () => ["theta", "pllf", "pllerr"].includes($("li-quantity").value),
    get fixedText() { return $("li-quantity").value === "theta" ? "±180°" : "Auto"; }});
["li-quantity", "li-span", "li-persist", "li-fade"].forEach(id => $(id).addEventListener("change", requestDraw));
// the tickboxes: their numbers in the colour of the lines they draw, and a tick redraws
for (let j = 0; j < LI_DEMODS; j++) {
    const key = $(`li-show-dk${j + 1}`);
    if (key && key.style) key.style.color = cssVar(colourOf(j));
}
for (let p = 0; p < LI_PLLS; p++) {
    const key = $(`li-show-pk${p + 1}`);
    if (key && key.style) key.style.color = cssVar(pllColour(p));
}
for (const id of [...Array(LI_DEMODS).keys()].map(j => `li-show-d${j + 1}`)
                     .concat([...Array(LI_PLLS).keys()].map(p => `li-show-p${p + 1}`)))
    if ($(id)) $(id).addEventListener("change", requestDraw);
$("li-span").addEventListener("change", sendStatsWindow);
$("li-span").addEventListener("change", () => stripZoom.reset("x"));  // the time span is the x scale control
// The units (interfaces.md, Section 22.6): full scale until the user picks volts or sound pressure on this page;
// units.js keeps the choice for the page and offers only what the calibration in force allows for the inputs.
// The volume warning of units.js goes to its reserved line under the readout table, beside the values it is about,
// not into the Plots panel's grid of labels and fields.
CalUnits.attach($("li-units"), {kinds: ["input"], warn: $("li-units-warn")});
// A new choice or a new calibration redraws at once: the readouts, the statistics (held ones too, with the factors of
// the snapshot they came from) and the plots, whose automatic ranges start afresh in the new units. A fixed y scale
// of the strip chart is a number in the linear unit it was set in (FS, V or Pa); in another unit the same number
// would mean something else, so the chart goes back to Auto, while a change between dBV and dBu, both volts, keeps it.
CalUnits.onChange(() => {
    if (stripScale !== "auto" && CalUnits.SYSTEMS[CalUnits.system()].linear !== stripScaleIn) stripScale = "auto";
    stripAuto = polarAuto = phasorAuto = null;
    if (snap && !staleSince) showReadouts(snap);
    if (statsSnap && !staleSince) showStats(statsSnap);
    requestDraw();
});
fields();
connect();
requestDraw();
