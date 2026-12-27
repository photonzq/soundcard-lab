"use strict";
// The Nyquist pop-up, shared by the FRA page and the Impedance page (framework_plan.md, Section 144; interfaces.md,
// Section 9.12): a floating dialog, not modal (show(); Close and Escape shut it), that draws curves of the imaginary
// against the real part on equal scales, so that a circle stays a circle. Each page gives it its curves through one
// accessor and keeps what is its own (the FRA page's history, 1k Norm, reference and curve fit; the Impedance page's
// corrected and uncorrected impedance and its T/S fit). The pop-up adds a view fitted to the curves, a dot at each
// decade of frequency along every curve, and the curves coloured by frequency through a colour map (colormaps.js) with
// the scale beside the plot. Nothing is saved from it.
//
// NyquistPopup.mount(o) builds the dialog and returns {open, close, draw, isOpen, plot}, plot its Plot (with its Zoom,
// plot.zoom, whose last view the render check reads). o holds:
//   id: the prefix of the dialog's element ids ("fra-nyq", "imp-nyq"); title: its title; info: the text of its
//   information bubble; button: its opener; ranges: the Range list's keys, of "curves" (the view fitted to the curves),
//   "circle" (the view that holds the unit circle) and the half-widths "2", "5" and "20"; the list is left out when it
//   would hold one;
//   curves(): the curves in drawing order, the last on top, each
//   {f, re, im, colour, dash, dots, flags, main, labelled}: the frequencies (Hz), the real and imaginary parts (null
//   where there is none), its CSS colour, a dashed line, a dot at each point, the points flagged (drawn as rings in the
//   warning colour, as the Impedance page's plots draw them), whether the page's cursor counts its points (one curve at
//   most), and whether its marks of the decades carry their frequencies;
//   unit(): {base, si}: the unit of both axes, and whether an SI prefix is chosen from the view ("Ω");
//   labels(unit): [the x axis's name, the y axis's name] for the unit with its prefix;
//   critical(): null, or {x, label}: the critical point on the real axis (-1 or +1), drawn with the unit circle;
//   cursor(): the page's cursor, an index of the main curve's points, or null;
//   hover(index), leave(), click(index) (optional): the pointer came nearest the main curve's point index, left the
//   plot, clicked;
//   readout(index, point): the readout's HTML at the page's cursor, point = {f, re, im};
//   empty(): the plot's message when no curve has a point.
// Loaded after plot.js (Plot, Zoom, zoomButtons, cssVar, FONT, niceStep, fmt, showIn), units.js (Engineering) and
// colormaps.js (COLORMAPS).
const NyquistPopup = (() => {
    const RANGE_NAMES = {curves: "Fitted to the curves", circle: "Holding the unit circle",
                         2: "±2", 5: "±5", 20: "±20"};
    const MAPS = ["viridis", "magma", "inferno", "cividis", "plasma", "turbo"];
    const MARGIN_RIGHT = 18;  // the plot area's right margin without the colour scale, as the pages' plots have it
    const SCALE_MARGIN = 84;  // with the colour scale: its bar and the frequencies beside it

    const finite = v => typeof v === "number" && Number.isFinite(v);

    // The smallest of 1, 2 and 5 times a power of ten at or above v (as the FRA page's niceUp).
    function niceUp(v) {
        const p = 10 ** Math.floor(Math.log10(v));
        for (const m of [1, 2, 5, 10]) if (m * p >= v * (1 - 1e-12)) return m * p;
        return 10 * p;
    }

    // The points of a curve at each decade of frequency (1, 10, 100 Hz and so on) within its frequencies, each
    // interpolated against log f between the two points around it; none where either of them has no value.
    function decadeMarks(f, re, im) {
        const order = [];
        for (let i = 0; i < (f ? f.length : 0); i++) if (finite(f[i]) && f[i] > 0) order.push(i);
        order.sort((a, b) => f[a] - f[b]);
        const out = [];
        if (order.length < 2) return out;
        const lo = f[order[0]], hi = f[order[order.length - 1]];
        for (let k = Math.ceil(Math.log10(lo) - 1e-9); 10 ** k <= hi * (1 + 1e-9); k++) {
            const d = 10 ** k;
            const j = order.findIndex(i => f[i] >= d * (1 - 1e-9));
            if (j < 0) continue;
            const b = order[j];
            if (Math.abs(f[b] - d) <= d * 1e-9) {  // a point at the decade itself
                if (finite(re[b]) && finite(im[b])) out.push({f: d, re: re[b], im: im[b]});
                continue;
            }
            if (j === 0) continue;
            const a = order[j - 1];
            if (![re[a], im[a], re[b], im[b]].every(finite)) continue;
            const t = (Math.log10(d) - Math.log10(f[a])) / (Math.log10(f[b]) - Math.log10(f[a]));
            out.push({f: d, re: re[a] + t * (re[b] - re[a]), im: im[a] + t * (im[b] - im[a])});
        }
        return out;
    }

    // The view fitted to the points on equal scales: their box centred, the span that needs more units per pixel
    // setting the scale, with a tenth more around them. points: [[x, y], ...]; pw and ph: the plot area in pixels.
    function fittedView(points, pw, ph) {
        let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
        for (const [x, y] of points) {
            if (!finite(x) || !finite(y)) continue;
            x0 = Math.min(x0, x); x1 = Math.max(x1, x);
            y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        }
        if (!(x1 >= x0)) return null;
        const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
        let u = 1.1 * Math.max((x1 - x0) / pw, (y1 - y0) / ph);  // units per pixel
        if (!(u > 0)) u = 0.2 * Math.max(Math.abs(cx), Math.abs(cy), 1e-12) / Math.min(pw, ph);  // a single point
        return {x: [cx - u * pw / 2, cx + u * pw / 2], y: [cy - u * ph / 2, cy + u * ph / 2]};
    }

    // A view about the origin whose shorter half-width is r, on equal scales.
    function originView(r, pw, ph) {
        const side = Math.min(pw, ph), xr = r * pw / side, yr = r * ph / side;
        return {x: [-xr, xr], y: [-yr, yr]};
    }

    // The view that holds the unit circle, as the FRA page's Loop plot panel takes it with Range on All points
    // (framework_plan.md, Section 144.1): a half-width of 1.1 times the larger of 1.2 and the curves' reach, rounded
    // up.
    function circleView(points, pw, ph) {
        let reach = 0;
        for (const [x, y] of points) if (finite(x) && finite(y)) reach = Math.max(reach, Math.abs(x), Math.abs(y));
        return originView(niceUp(1.1 * Math.max(1.2, reach)), pw, ph);
    }

    // The colour of a map at t in [0, 1] (the lowest frequency at 0), as CSS.
    function mapColour(name, t) {
        const maps = typeof COLORMAPS !== "undefined" ? COLORMAPS : null;
        const map = maps ? maps[name] || maps.viridis : null;
        if (!map) return "rgb(128, 128, 128)";
        const k = Math.max(0, Math.min(map.length - 1, Math.round((finite(t) ? t : 0.5) * (map.length - 1))));
        const [r, g, b] = map[k];
        return `rgb(${Math.round(255 * r)}, ${Math.round(255 * g)}, ${Math.round(255 * b)})`;
    }

    // A decade's frequency in few characters: 1 Hz, 100 Hz, 10 kHz, 0.1 Hz.
    const decadeText = f => (f >= 1e6 ? +(f / 1e6).toPrecision(3) + " MHz" :
        f >= 1e3 ? +(f / 1e3).toPrecision(3) + " kHz" : +f.toPrecision(3) + " Hz");

    function mount(o) {
        // a page without a document body (the Node checks' stand-in page) gets the handle without the dialog, as
        // fra_decay.js does
        const page = typeof document !== "undefined" && document.body &&
            typeof document.body.insertAdjacentHTML === "function";
        if (!page)
            return {open() {}, close() {}, draw() {}, isOpen: () => false};
        const id = name => `${o.id}-${name}`;
        const ranges = (o.ranges && o.ranges.length ? o.ranges : ["curves"]).map(String);
        document.body.insertAdjacentHTML("beforeend",
            `<dialog id="${id("dialog")}" class="floating nyq-dialog" aria-labelledby="${id("title")}">` +
            // the title takes the focus when the dialog opens (autofocus), not the information icon after it, whose
            // bubble header.js shows on focus (ui_audit.md, the bubble that opened with seven dialogs)
            `<h2><span id="${id("title")}" tabindex="-1" autofocus>${o.title}</span>` +
            `<button type="button" class="info" id="${id("help")}-i" data-info="${id("help")}" ` +
            `aria-label="Information">&#xE946;</button>` +
            `<span id="${id("help")}" class="info-pop" popover="manual">${o.info}</span></h2>` +
            '<div class="nyq-panel"><div class="plot-head nyq-head">' +
            (ranges.length > 1 ? `<label class="small" for="${id("range")}">Range</label>` +
                `<select id="${id("range")}" data-persist>` +
                ranges.map(k => `<option value="${k}">${RANGE_NAMES[k] || k}</option>`).join("") + "</select>" : "") +
            `<label class="small"><input type="checkbox" id="${id("colour")}" data-persist> ` +
            "Colour by frequency</label>" +
            `<select id="${id("map")}" data-persist aria-label="Colour map">` +
            MAPS.map(m => `<option value="${m}">${m}</option>`).join("") + "</select>" +
            `</div><canvas id="${id("plot")}" class="nyq-plot" ` +
            'aria-label="Imaginary against real part"></canvas></div>' +
            `<p id="${id("readout")}" class="small value msg-line"></p>` +
            `<div class="dialog-buttons"><button type="button" id="${id("close")}">Close</button></div></dialog>`);
        const $ = name => document.getElementById(id(name));
        const dialog = $("dialog");
        const plot = new Plot($("plot"), MARGIN_RIGHT, () => draw(), {boxedAxes: true});
        const zoom = new Zoom(plot, {equal: true, onChange: () => draw()});
        zoomButtons(id("plot"), zoom);
        let viewKey = null;   // the range and unit as last drawn: another one drops the zoomed view
        let mainPts = null;   // the main curve's points as last drawn (plot-area pixels), for the pointer

        function draw() {
            const colourOn = $("colour").checked;
            $("map").disabled = !colourOn;
            if (!dialog.open || !plot.visible) return;
            const curves = (o.curves() || []).filter(c => c && c.f && c.f.length);
            const margin = colourOn ? SCALE_MARGIN : MARGIN_RIGHT;
            if (plot.m.r !== margin) plot.m.r = margin;
            plot.begin();
            mainPts = null;
            const points = [];
            for (const cv of curves)
                for (let i = 0; i < cv.f.length; i++)
                    if (finite(cv.re[i]) && finite(cv.im[i])) points.push([cv.re[i], cv.im[i]]);
            const unit = o.unit();
            if (!points.length) {
                const [lx, ly] = o.labels(unit.base);
                plot.frame(lx, ly);
                plot.message(o.empty());
                showIn($("readout"), "");
                return;
            }
            const range = $("range") ? $("range").value : "curves";
            const home = range === "circle" ? circleView(points, plot.pw, plot.ph) :
                range === "curves" ? fittedView(points, plot.pw, plot.ph) : originView(Number(range), plot.pw, plot.ph);
            const key = range + " " + unit.base;
            if (viewKey !== null && viewKey !== key) zoom.reset();
            viewKey = key;
            const view = zoom.view({x: home.x, y: home.y});
            const [x0, x1] = view.x, [y0, y1] = view.y, wx = x1 - x0, wy = y1 - y0;
            // an SI prefix from the view's reach, where the unit takes one (mΩ, Ω, kΩ)
            let scale = 1, unitText = unit.base;
            if (unit.si && typeof Engineering !== "undefined") {
                const [s, p] = Engineering.prefixFor(Math.max(Math.abs(x0), Math.abs(x1), Math.abs(y0), Math.abs(y1)));
                scale = s;
                unitText = p + unit.base;
            }
            const X = x => (x - x0) / wx * plot.pw, Y = y => (y1 - y) / wy * plot.ph;
            // one grid step along both axes, about four along the shorter side, so that the cells are square on the
            // equal scales and the longer side's labels keep their room (the Loop plot panel steps each axis apart)
            const s = niceStep(Math.min(wx, wy), 4);
            for (let x = Math.ceil(x0 / s - 1e-9) * s; x <= x1 + s * 1e-9; x += s)
                plot.gridX(X(x), fmt(Math.abs(x) < s * 1e-9 ? 0 : x / scale, s / scale));
            for (let y = Math.ceil(y0 / s - 1e-9) * s; y <= y1 + s * 1e-9; y += s)
                plot.gridY(Y(y), fmt(Math.abs(y) < s * 1e-9 ? 0 : y / scale, s / scale));
            const c = plot.ctx, L = plot.m.l, T = plot.m.t;
            plot.clip();
            const crit = o.critical ? o.critical() : null;
            if (crit) {  // the unit circle, dashed, and the critical point, as the Loop plot panel draws them
                c.strokeStyle = cssVar("--text2");
                c.lineWidth = 1;
                c.setLineDash([4, 4]);
                c.beginPath();
                c.ellipse(L + X(0), T + Y(0), Math.abs(X(1) - X(0)), Math.abs(Y(0) - Y(1)), 0, 0, 2 * Math.PI);
                c.stroke();
                c.setLineDash([]);
                const px = L + X(crit.x), py = T + Y(0);
                c.strokeStyle = c.fillStyle = cssVar("--error");
                c.lineWidth = 2;
                c.beginPath();
                c.moveTo(px - 6, py); c.lineTo(px + 6, py); c.moveTo(px, py - 6); c.lineTo(px, py + 6);
                c.stroke();
                c.font = FONT;
                c.textAlign = "left"; c.textBaseline = "bottom";
                c.fillText(crit.label, px + 5, py - 4);
            }
            // the colours by frequency: the span of every curve's frequencies, on a logarithmic scale
            let fLo = Infinity, fHi = -Infinity;
            for (const cv of curves)
                for (const f of cv.f)
                    if (finite(f) && f > 0) {
                        fLo = Math.min(fLo, f);
                        fHi = Math.max(fHi, f);
                    }
            const lgLo = Math.log10(fLo), lgHi = Math.log10(fHi);
            const tOf = f => (fHi > fLo ? (Math.log10(f) - lgLo) / (lgHi - lgLo) : 0.5);
            const mapName = $("map").value;
            const colourAt = (cv, f) => (colourOn && finite(f) && f > 0 ? mapColour(mapName, tOf(f)) : cv.colour);
            for (const cv of curves) {
                c.lineWidth = 1.5;
                c.setLineDash(cv.dash ? [5, 4] : []);
                if (colourOn) {
                    // each segment in the colour of its middle frequency on the log scale. A dashed curve's pattern
                    // runs on from segment to segment (lineDashOffset), or a curve whose points lie closer than one
                    // dash and gap, as the fit's response does, would be drawn solid; a solid curve's segments of one
                    // colour go in one path.
                    let run = 0;  // the dashed curve's length drawn so far, in pixels
                    const solid = new Map();
                    for (let i = 1; i < cv.f.length; i++) {
                        if (![cv.re[i - 1], cv.im[i - 1], cv.re[i], cv.im[i]].every(finite)) continue;
                        const xa = L + X(cv.re[i - 1]), ya = T + Y(cv.im[i - 1]);
                        const xb = L + X(cv.re[i]), yb = T + Y(cv.im[i]);
                        const colour = colourAt(cv, Math.sqrt(cv.f[i - 1] * cv.f[i]));
                        if (cv.dash) {
                            c.strokeStyle = colour;
                            c.lineDashOffset = run;
                            c.beginPath(); c.moveTo(xa, ya); c.lineTo(xb, yb); c.stroke();
                            run += Math.hypot(xb - xa, yb - ya);
                        } else {
                            if (!solid.has(colour)) solid.set(colour, []);
                            solid.get(colour).push(xa, ya, xb, yb);
                        }
                    }
                    for (const [colour, seg] of solid) {
                        c.strokeStyle = colour;
                        c.beginPath();
                        for (let k = 0; k < seg.length; k += 4) {
                            c.moveTo(seg[k], seg[k + 1]);
                            c.lineTo(seg[k + 2], seg[k + 3]);
                        }
                        c.stroke();
                    }
                    c.lineDashOffset = 0;
                } else {
                    c.strokeStyle = cv.colour;
                    c.beginPath();
                    let open = false;
                    for (let i = 0; i < cv.f.length; i++) {
                        if (!finite(cv.re[i]) || !finite(cv.im[i])) { open = false; continue; }
                        const x = L + X(cv.re[i]), y = T + Y(cv.im[i]);
                        if (open) c.lineTo(x, y); else c.moveTo(x, y);
                        open = true;
                    }
                    c.stroke();
                }
                c.setLineDash([]);
                if (cv.dots)
                    for (let i = 0; i < cv.f.length; i++) {
                        if (!finite(cv.re[i]) || !finite(cv.im[i])) continue;
                        const x = L + X(cv.re[i]), y = T + Y(cv.im[i]);
                        c.beginPath();
                        if (cv.flags && cv.flags[i]) {  // a flagged point as a ring in the warning colour
                            c.arc(x, y, 3.5, 0, 2 * Math.PI);
                            c.strokeStyle = cssVar("--warning");
                            c.lineWidth = 1.5;
                            c.stroke();
                        } else {
                            c.arc(x, y, 2.2, 0, 2 * Math.PI);
                            c.fillStyle = colourAt(cv, cv.f[i]);
                            c.fill();
                        }
                    }
            }
            // a dot at each decade of frequency over the curves, its frequency beside it on the curves that carry
            // labels: filled in the curve's colour, ringed in the plot's background; a ring in the text's colour over
            // the colours by frequency, which then show through it (Figure 424). A label takes the first of four places
            // around its dot (right above, right below, left above, left below) inside the plot area and clear of the
            // labels drawn; where none is free, as where a curve stands still over decades, the dot goes without it
            // and the readout gives the frequency.
            c.font = FONT;
            const placed = [], LABEL_H = 12;
            const free = b => b.l >= L && b.r <= L + plot.pw && b.t >= T && b.b <= T + plot.ph &&
                !placed.some(o => b.l < o.r && b.r > o.l && b.t < o.b && b.b > o.t);
            for (const cv of curves) {
                for (const m of decadeMarks(cv.f, cv.re, cv.im)) {
                    const x = L + X(m.re), y = T + Y(m.im);
                    c.beginPath(); c.arc(x, y, 4, 0, 2 * Math.PI);
                    c.lineWidth = 1.5;
                    if (colourOn) {
                        c.strokeStyle = cssVar("--text");
                        c.stroke();
                    } else {
                        c.fillStyle = cv.colour;
                        c.strokeStyle = cssVar("--plot");
                        c.fill(); c.stroke();
                    }
                    if (cv.labelled) {
                        const text = decadeText(m.f), w = c.measureText(text).width;
                        const spots = [[x + 6, y - 4 - LABEL_H], [x + 6, y + 4], [x - 6 - w, y - 4 - LABEL_H],
                                       [x - 6 - w, y + 4]];
                        const box = spots.map(([l, t]) => ({l, t, r: l + w, b: t + LABEL_H})).find(free);
                        if (box) {
                            placed.push(box);
                            c.fillStyle = cssVar("--text2");
                            c.textAlign = "left"; c.textBaseline = "top";
                            c.fillText(text, box.l, box.t);
                        }
                    }
                }
            }
            // the page's cursor on the main curve, and the main curve's points for the pointer
            const main = curves.find(cv => cv.main) || null;
            if (main)
                mainPts = main.f.map((_, i) => (finite(main.re[i]) && finite(main.im[i]) ?
                    [X(main.re[i]), Y(main.im[i])] : null));
            const at = o.cursor();
            const q = main && at !== null && at !== undefined && mainPts && mainPts[at] ? mainPts[at] : null;
            if (q) {
                c.strokeStyle = cssVar("--frame");
                c.lineWidth = 1.5;
                c.beginPath(); c.arc(L + q[0], T + q[1], 6, 0, 2 * Math.PI); c.stroke();
            }
            plot.unclip();
            const [lx, ly] = o.labels(unitText);
            plot.frame(lx, ly);
            if (colourOn && fHi > fLo) drawScale(plot.mctx, fLo, fHi, mapName);  // in the margin (plan Section 153)
            showIn($("readout"), q ? o.readout(at, {f: main.f[at], re: main.re[at], im: main.im[at]}) : "");
        }

        // The colour scale in the right margin: the map from the lowest frequency at the foot to the highest at the
        // top, on a logarithmic scale, with each decade's frequency beside it.
        function drawScale(c, fLo, fHi, mapName) {
            const x = plot.m.l + plot.pw + 14, w = 10, top = plot.m.t, h = plot.ph, n = 64;
            for (let k = 0; k < n; k++) {
                c.fillStyle = mapColour(mapName, (k + 0.5) / n);
                c.fillRect(x, Math.floor(top + h - (k + 1) * h / n), w, Math.ceil(h / n) + 1);
            }
            c.strokeStyle = cssVar("--axis-stroke");
            c.lineWidth = 1;
            c.strokeRect(x + 0.5, top + 0.5, w - 1, h - 1);
            c.fillStyle = cssVar("--text2");
            c.font = FONT;
            c.textAlign = "left"; c.textBaseline = "middle";
            const lgLo = Math.log10(fLo), lgHi = Math.log10(fHi);
            for (let k = Math.ceil(lgLo - 1e-9); k <= lgHi + 1e-9; k++) {
                const y = top + h - (k - lgLo) / (lgHi - lgLo) * h;
                c.fillRect(x + w, Math.round(y), 3, 1);
                c.fillText(decadeText(10 ** k), x + w + 5, y);
            }
        }

        // the pointer: the main curve's point nearest it on the screen
        const canvas = $("plot");
        const nearest = event => {
            if (!mainPts) return null;
            const x = event.offsetX - plot.m.l, y = event.offsetY - plot.m.t;
            let best = null, distance = Infinity;
            mainPts.forEach((p, n) => {
                if (!p) return;
                const d = Math.hypot(p[0] - x, p[1] - y);
                if (d < distance) { distance = d; best = n; }
            });
            return best;
        };
        canvas.addEventListener("pointermove", event => {
            if (zoom.drag) return;
            const n = nearest(event);
            if (n !== null) o.hover(n);
        });
        canvas.addEventListener("pointerleave", () => o.leave());
        // a click the zoom's rectangle took is stopped before it gets here (Zoom.swallowClick)
        canvas.addEventListener("click", event => {
            if (!o.click) return;
            const n = nearest(event);
            if (n !== null) o.click(n);
        });
        for (const name of ["range", "colour", "map"]) if ($(name)) $(name).addEventListener("change", () => draw());
        $("close").addEventListener("click", () => dialog.close());
        document.addEventListener("keydown", e => {
            if (e.key !== "Escape" || e.defaultPrevented) return;
            if (dialog.open) dialog.close();
        });

        // opened under its button, kept inside the window, the way the pages place their floating dialogs
        function open() {
            if (!dialog.open) {
                dialog.show();
                const b = o.button.getBoundingClientRect(), r = dialog.getBoundingClientRect();
                const left = Math.min(b.left, window.innerWidth - r.width - 8);
                const top = Math.min(b.bottom + 8, window.innerHeight - r.height - 8);
                dialog.style.left = Math.round(Math.max(8, left)) + "px";
                dialog.style.top = Math.round(Math.max(8, top)) + "px";
                plot.resize();  // its size now that it shows, before the resize observer reports it
            }
            draw();
        }
        if (o.button) o.button.addEventListener("click", open);
        return {open, close: () => { if (dialog.open) dialog.close(); }, draw, isOpen: () => dialog.open, plot};
    }

    return {mount, decadeMarks, fittedView, circleView, originView, mapColour, decadeText, niceUp, MAPS, RANGE_NAMES};
})();
if (typeof module !== "undefined" && module.exports) module.exports = NyquistPopup;
