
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
        this.steps = [];  // the views before each rectangle taken: {x, y: [one per member]}
        this.x = null;  // the shared x view, or null
    }
    get zoomed() { return this.x !== null || this.members.some(z => z.yView !== null); }
    snapshot() { return {x: this.x && this.x.slice(), y: this.members.map(z => z.yView && z.yView.slice())}; }
    restore(s) {
        this.x = s.x;
        this.members.forEach((z, i) => { z.yView = s.y[i]; });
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
        for (const z of this.members) z.yView = null;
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
        this.last = null;  // the range of the last draw: {x, y, xlog, ylog}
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
        this.onKey = e => {
            if (e.key !== "Escape") return;
            if (this.drag) this.drop(true);
            else this.setActive(false);
        };
    }

    get zoomed() { return this.group.x !== null || this.yView !== null; }

    // The range to draw: home = {x: [a, b], y: [c, d], xlog, ylog}. Returns {x, y, zoomed}.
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
        this.last = {x, y, xlog, ylog};
        this.refreshButtons();
        return {x: x.slice(), y: y.slice(), zoomed: this.zoomed};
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
        if (ny) this.yView = ny;
        this.group.changed();
        return true;
    }

    undo() { this.group.undo(); }
    home() { this.group.home(); }

    // Drops the view of an axis ("x", "y" or "both") when what it shows changes, and with it the list of steps; draws
    // nothing (the page that calls it draws).
    reset(axis = "both") {
        if (axis !== "y") this.group.x = null;
        if (axis !== "x") this.yView = null;
        this.group.steps = [];
        for (const z of this.group.members) z.refreshButtons();
    }

    setActive(on) {
        if (this.active === on) return;
        this.active = on;
        if (!on) this.drop(false);
        if (this.plot.canvas && this.plot.canvas.style) this.plot.canvas.style.cursor = on ? "crosshair" : "";
        if (typeof document !== "undefined" && document && document.addEventListener) {
            if (on) document.addEventListener("keydown", this.onKey);
            else document.removeEventListener("keydown", this.onKey);
        }
        this.refreshButtons();
    }

    refreshButtons() {
        const b = this.buttons;
        if (!b) return;
        const set = (el, attr, v) => { if (el && el.getAttribute && el.getAttribute(attr) !== v) el.setAttribute(attr, v); };
        const dis = (el, on) => { if (el && el.disabled !== on) el.disabled = on; };
        set(b.zoom, "aria-pressed", this.active ? "true" : "false");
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
        if (this.take(r)) this.setActive(false);  // one rectangle per press of the button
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

// Wires a plot's heading buttons <prefix>-zoom, <prefix>-undo and <prefix>-home to a Zoom.
function zoomButtons(prefix, zoom) {
    const get = id => (typeof document !== "undefined" && document ? document.getElementById(id) : null);
    zoom.buttons = {zoom: get(prefix + "-zoom"), undo: get(prefix + "-undo"), home: get(prefix + "-home")};
    const {zoom: z, undo, home} = zoom.buttons;
    if (z) z.addEventListener("click", () => zoom.setActive(!zoom.active));
    if (undo) undo.addEventListener("click", () => zoom.undo());
    if (home) home.addEventListener("click", () => zoom.home());
    zoom.refreshButtons();
    return zoom;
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
