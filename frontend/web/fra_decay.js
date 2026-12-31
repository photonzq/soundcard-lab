"use strict";
// The decay views of the FRA page's impulse response, a pop-up of the Room acoustics panel (interfaces.md, Section
// 13.10; framework_plan.md, Section 122): the sliding window, the cumulative spectral decay (CSD) and the burst decay,
// which the gateway computes from the impulse it keeps (fra action "decay", reply fra_decay), drawn as slices one behind
// another in 3D, the first slice (the impulse's peak) at the back and the later ones toward the front. The drawing is
// the shared 3D view's (wf3dview.js; framework_plan.md, Sections 181.4 to 181.6), the 3D waterfall window's too: by
// WebGL or in 2D as Settings' 3D drawing chooses (display.js, wf), the WebGL area made when the pop-up opens and given
// back when it closes; Projection draws the slices oblique or, by WebGL only, in perspective, its camera turned with the
// gimbal button above the plot and kept by the browser (the user's S1 and P1, Section 181.5). The
// band is the one picked in the Room acoustics table (Broadband the measured band, an octave row that octave). The
// settings start from the Room or the Speaker case and are named as REW names them (Rise time, Window, Time range,
// Slices, Smoothing; for the burst decay the band and the span in periods), so that REW, given the same impulse
// response (Save impulse WAV), draws the same slices. Save CSV writes the slices in REW's text conventions: header lines
// beginning "* ", values separated by a comma and a space, the frequency first.
//
// FraDecay.mount({send, impulse, band, fileStem, panel, button}) builds the dialog and returns {open, close, onMessage,
// onImpulse, onBand}: send(message) sends to the gateway; impulse() the impulse shown ({run, sample_rate, low_hz,
// high_hz}) or null; band() the room table's picked band ({label, low_hz, high_hz}) or null; fileStem(run) the start of
// the measurement's file names, "fra-N" (as Save room's); panel the Room acoustics panel the dialog opens beside; button
// its opener.
// Loaded after plot.js (Plot, cssVar, TRACES, FONT, lineAt, niceStep, fmt, freqAxisOf), units.js, colormaps.js, wf3d.js,
// sgramgl.js, wf3dgl.js and wf3dview.js.
const FraDecay = (() => {
    // The two cases (framework_plan.md, Sections 122.7 and 122.8), each field editable after. The Speaker case's time
    // range is 9 ms, not the 10 ms first chosen: in the cumulative spectral decay the window's right end stays at the
    // peak plus the window, so the range must be shorter than the window (10 ms), and the gateway refuses it
    // otherwise; the user kept 9 ms rather than an 11 ms window (framework_plan.md, Section 122.8).
    const CASES = {
        room: {view: "window", fourier: {rise_ms: 100, window_ms: 500, range_ms: 300, slices: 51, smoothing: 48, ppo: 96},
               burst: {bandwidth: 3, periods: 40, slices: 201, ppo: 48}},
        speaker: {view: "csd", fourier: {rise_ms: 1, window_ms: 10, range_ms: 9, slices: 51, smoothing: 48, ppo: 96},
                  burst: {bandwidth: 3, periods: 40, slices: 201, ppo: 48}},
    };
    const VIEW_NAMES = {window: "Sliding window", csd: "Cumulative spectral decay", burst: "Burst decay"};
    const ANGLE = 45, HEIGHT = 0.55;  // the zoom spectrum's 3D view's defaults (zoomspectrum.html)
    const DEBOUNCE_MS = 250;

    function mount({send, impulse, band, fileStem, panel, button}) {
        // a page without a document body (the Node checks' stand-in page) gets the handle without the dialog, as
        // refine_ui.js does
        if (!(typeof document !== "undefined" && document.body && typeof document.body.insertAdjacentHTML === "function"))
            return {open() {}, close() {}, onMessage: m => !!m && m.type === "fra_decay", onImpulse() {}, onBand() {}};
        const id = name => `fra-decay-${name}`;
        const info = (key, text) => `<button type="button" class="info" id="${id(key)}-i" data-info="${id(key)}" ` +
            `aria-label="Information">&#xE946;</button>` +
            `<span id="${id(key)}" class="info-pop" popover="manual">${text}</span>`;
        // a label and its field; kind (data-fourier or data-burst) on both, so that a view hides the pair together and
        // the form's grid keeps each label beside its field
        const num = (name, label, attrs, kind = "") => `<label for="${id(name)}" ${kind}>${label}</label>` +
            `<input id="${id(name)}" type="number" ${attrs} ${kind} required>`;
        document.body.insertAdjacentHTML("beforeend",
            `<dialog id="${id("dialog")}" class="floating fra-decay-dialog" aria-labelledby="${id("title")}">` +
            // the title takes the focus when the dialog opens (autofocus), not the information icon after it, whose
            // bubble header.js shows on focus (ui_audit.md, the bubble that opened with seven dialogs)
            `<h2><span id="${id("title")}" tabindex="-1" autofocus>Decay views</span>${info("help",
                "How the response dies away after each moment, frequency by frequency, from the measured impulse " +
                "response. Sliding window: a window of fixed width (Rise time before the delay, Window after it) moves " +
                "along, every slice with the same resolution, for room modes. Cumulative spectral decay: the window's " +
                "right end stays, each slice is what is left, for drive units and cabinets over a few milliseconds; " +
                "its Time range must be shorter than its Window (the Speaker case: 9 ms with a 10 ms window). " +
                "Burst decay: a band of 1/3 or 1/6 octave around each frequency, its envelope read in periods, so that " +
                "resonances of equal Q decay alike. The first slice, at the back, starts at the impulse's peak. Given " +
                "this measurement's impulse WAV and the same settings, REW should draw the same slices. Where " +
                "the plot is too low for every slice it draws every second, third or so and says so under the " +
                "band; the cursor " +
                "reads the slices drawn, Save CSV writes them all. Projection draws the stack Oblique, each slice a " +
                "whole number of pixels from the next, or in Perspective, a box seen through a camera, which only " +
                "the WebGL drawing can draw (Settings, 3D drawing): where the slices are drawn in 2D, Perspective " +
                "is drawn oblique and the line under the plot says so. In Perspective the gimbal button above the " +
                "plot turns the camera while it is on: drag to turn it, use the wheel to move it nearer or further, " +
                "and double click, or press Reset view, to bring back its start; the browser keeps where it was " +
                "left. The cursor reads the slices in the oblique view only.")}</h2>` +
            '<div class="form fra-decay-form">' +
            `<label for="${id("view")}">View</label><select id="${id("view")}">` +
            Object.entries(VIEW_NAMES).map(([v, t]) => `<option value="${v}">${t}</option>`).join("") + "</select>" +
            `<label for="${id("case")}">Case</label><select id="${id("case")}">` +
            '<option value="room">Room</option><option value="speaker">Speaker</option></select>' +
            num("rise", "Rise time (ms)", 'min="0.01" step="any"', "data-fourier") +
            num("window", "Window (ms)", 'min="0.1" step="any"', "data-fourier") +
            num("range", "Time range (ms)", 'min="0" step="any"', "data-fourier") +
            `<label for="${id("smoothing")}" data-fourier>Smoothing</label><select id="${id("smoothing")}" data-fourier>` +
            '<option value="0">None</option>' +
            [3, 6, 12, 24, 48, 96].map(n => `<option value="${n}">1/${n} octave</option>`).join("") + "</select>" +
            `<label for="${id("bandwidth")}" data-burst>Band</label><select id="${id("bandwidth")}" data-burst>` +
            '<option value="3">1/3 octave</option><option value="6">1/6 octave</option></select>' +
            num("periods", "Span (periods)", 'min="0.1" max="200" step="any"', "data-burst") +
            num("slices", "Slices", 'min="2" max="401" step="1"') +
            num("ppo", "Points per octave", 'min="1" max="192" step="1"') +
            num("range-db", "Level range (dB)", 'min="10" max="200" step="10"') +
            `<label for="${id("projection")}">Projection</label><select id="${id("projection")}" data-persist>` +
            '<option value="oblique">Oblique</option><option value="perspective">Perspective</option></select>' +
            "</div>" +
            `<p id="${id("band")}" class="small msg-line"></p>` +
            // Reset view and the gimbal button, as the 3D waterfall window's, each enabled in the perspective view as
            // drawn (wf3dview.js)
            `<div class="fra-decay-tools"><button type="button" id="${id("reset-view")}" disabled>Reset view</button>` +
            `<span class="zoom-tools"><button type="button" id="${id("gimbal")}" aria-pressed="false" disabled ` +
            'title="Turn the perspective view: while on, drag over the plot to turn it, the wheel to move nearer or ' +
            'further, a double click to go back to the start" aria-label="Turn the perspective view">' +
            '<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="8" cy="8" r="6.5" fill="none" ' +
            'stroke="currentColor"/><ellipse cx="8" cy="8" rx="6.5" ry="2.6" fill="none" stroke="currentColor"/>' +
            '<ellipse cx="8" cy="8" rx="2.6" ry="6.5" fill="none" stroke="currentColor"/>' +
            '<circle cx="8" cy="8" r="1.2" fill="currentColor"/></svg></button></span></div>' +
            `<canvas id="${id("plot")}" class="fra-decay-plot" aria-label="Decay slices against frequency"></canvas>` +
            `<p id="${id("cursor")}" class="small value msg-line"></p>` +
            `<p id="${id("msg")}" class="small msg-line" role="status"></p>` +
            '<div class="dialog-buttons">' +
            `<button type="button" id="${id("csv")}" ` +
            'title="Saves the slices as text: the frequency, then a level per slice">Save CSV</button>' +
            `<button type="button" id="${id("close")}">Close</button></div></dialog>`);
        const $ = name => document.getElementById(id(name));
        const dialog = $("dialog");

        // The plot and its drawing (wf3dview.js; framework_plan.md, Section 181.5): by WebGL or in 2D as Settings' 3D
        // drawing chooses (display.js, wf), the WebGL area only while the pop-up is open (setActive); the perspective
        // view as Projection chooses, its camera kept by the browser under scm-decay-camera.
        const plot = new Plot($("plot"), 72, () => { view.repaint(); draw(); });
        const view = Wf3dView.create(plot, {
            setting: "wf", name: "Decay views", request: () => draw(),
            perspective: () => $("projection").value === "perspective", cameraKey: "scm-decay-camera",
            gimbal: $("gimbal"), reset: $("reset-view"), active: false,
        });

        // the settings shown, one set per kind of view; the Room case to begin with
        let fourier = Object.assign({}, CASES.room.fourier), burstSet = Object.assign({}, CASES.room.burst);
        $("range-db").value = "60";
        let revision = 0, reply = null, timer = 0;

        const isBurst = () => $("view").value === "burst";
        function showFields() {
            const b = isBurst();
            for (const e of dialog.querySelectorAll("[data-fourier]")) e.hidden = b;
            for (const e of dialog.querySelectorAll("[data-burst]")) e.hidden = !b;
            const s = b ? burstSet : fourier;
            if (b) {
                $("bandwidth").value = String(s.bandwidth);
                $("periods").value = String(s.periods);
            } else {
                $("rise").value = String(s.rise_ms);
                $("window").value = String(s.window_ms);
                $("range").value = String(s.range_ms);
                $("smoothing").value = String(s.smoothing);
            }
            $("slices").value = String(s.slices);
            $("ppo").value = String(s.ppo);
        }
        function applyCase(name) {
            const c = CASES[name];
            $("view").value = c.view;
            fourier = Object.assign({}, c.fourier);
            burstSet = Object.assign({}, c.burst);
            showFields();
        }
        // the fields into the set of the view shown
        function takeFields() {
            const n = name => Number($(name).value);
            if (isBurst()) {
                burstSet = {bandwidth: n("bandwidth"), periods: n("periods"), slices: n("slices"), ppo: n("ppo")};
            } else {
                fourier = {rise_ms: n("rise"), window_ms: n("window"), range_ms: n("range"), smoothing: n("smoothing"),
                           slices: n("slices"), ppo: n("ppo")};
            }
        }

        // the band: the room table's pick, else the measured band up to 0.45 times the rate
        function bandNow(imp) {
            const b = band();
            if (b && b.low_hz > 0 && b.high_hz > b.low_hz) return b;
            return {label: "broadband", low_hz: imp.low_hz > 0 ? imp.low_hz : 20,
                    high_hz: Math.min(imp.high_hz > 0 ? imp.high_hz : 20000, 0.45 * imp.sample_rate)};
        }
        const bandName = b => b.label === "broadband" ? "Broadband" :
            (b.label.endsWith("k") ? b.label.slice(0, -1) + " kHz" : b.label + " Hz") + " octave";
        const hz = f => (f >= 1000 ? fmt(f / 1000, 0.01) + " kHz" : fmt(f, 0.1) + " Hz");

        // the band line: the band and the resolution (bandText, which Save CSV writes too), then how many slices the
        // plot draws when it cannot draw them all
        let bandText = "";
        function showBand(drawnNote) {
            const e = $("band");
            e.textContent = bandText + (drawnNote || "");
            e.title = e.textContent;
        }

        // The message line: the last message said, and after it, while Projection asks for the perspective view where
        // the 2D canvas draws, that it is drawn oblique; the whole text in its tooltip.
        let msgText = "", msgError = false;
        function say(text, error) {
            msgText = text;
            msgError = !!error;
            showMsg();
        }
        function showMsg() {
            const note = view.perspectiveRefused() ? "Perspective needs the WebGL drawing, which this page does not " +
                "have here (Settings, 3D drawing): drawn oblique." : "";
            const e = $("msg"), text = [msgText, note].filter(Boolean).join(" ");
            const cls = "small msg-line" + (msgError ? " status-error" : "");
            if (e.textContent !== text) e.textContent = text;
            if (e.title !== text) e.title = text;
            if (e.className !== cls) e.className = cls;
        }

        function request() {
            clearTimeout(timer);
            if (!dialog.open) return;
            const imp = impulse();
            if (!imp) {
                reply = null;
                say("No impulse response: measure with the impulse method.");
                draw();
                return;
            }
            takeFields();
            const b = bandNow(imp), view = $("view").value;
            const m = Object.assign({type: "fra", action: "decay", run: imp.run, revision: ++revision, view,
                                     low_hz: b.low_hz, high_hz: b.high_hz}, isBurst() ? burstSet : fourier);
            bandText = `${bandName(b)}, ${hz(b.low_hz)} to ${hz(b.high_hz)}`;
            showBand("");
            if (!send(m)) say("Not sent: the page is not connected.", true);
            else say("Computing…");
        }
        const requestSoon = () => { clearTimeout(timer); timer = setTimeout(request, DEBOUNCE_MS); };

        function onMessage(m) {
            if (!m || m.type !== "fra_decay") return false;
            if (m.revision !== revision) return true;  // an older request's answer
            reply = m;
            view.repaint();
            $("cursor").textContent = "";  // the last reading was of the slices before
            $("cursor").title = "";
            if (m.error) say(m.error, true);
            else {
                const extra = m.resolution_hz ? `, resolution ${fmt(m.resolution_hz, 0.01)} Hz` : "";
                bandText = bandText.replace(/, resolution .*$/, "") + extra;
                showBand("");
                say(m.note || "", false);
            }
            draw();
            return true;
        }

        // ---- the drawing -------------------------------------------------------------------------------------
        let cols = [], lastGeom = null;  // the columns of the last two counts asked for; the oblique view drawn last

        // For each pixel column of a slice, the points on the log grid whose frequencies fall in it (the largest drawn),
        // or where points are wider than a pixel the two around its centre and the weight between them: the shape
        // Wf3d.columns gives for a linear grid. For the oblique view's Mw columns, and in the perspective view drawn
        // by WebGL the plot area's width; the last two counts asked for are kept.
        function logColumns(Mw, f, ax) {
            const key = `${Mw}|${f.length}|${f[0]}|${f[f.length - 1]}|${ax.fmin}|${ax.fmax}`;
            const kept = cols.find(c => c.key === key);
            if (kept) return kept;
            const n = f.length, f0 = f[0], ppo = n > 1 ? 1 / Math.log2(f[1] / f0) : 1;
            const at = fr => Math.log2(fr / f0) * ppo;
            const lo = new Int32Array(Mw), hi = new Int32Array(Mw), w = new Float32Array(Mw);
            for (let c = 0; c < Mw; c++) {
                const ia = Math.ceil(at(ax.at(c / Mw))), ib = Math.ceil(at(ax.at((c + 1) / Mw))) - 1;
                if (ib >= ia && ia >= 0 && ib < n) {
                    lo[c] = ia; hi[c] = ib;
                } else {
                    const u = Math.min(n - 1.000001, Math.max(0, at(ax.at((c + 0.5) / Mw))));
                    lo[c] = Math.floor(u); hi[c] = -1; w[c] = u - Math.floor(u);
                }
            }
            const made = {lo, hi, w, ax, key};
            cols = [made, cols[0]].filter(Boolean);
            return made;
        }
        // The slices drawn as the drawing takes them, the first (the peak) at the back: made again only when the reply
        // or the thinning changes (key), so that WebGL's ring is filled again only then.
        let drawnKey = "", drawnSlices = [];
        function slicesOf(r, idx, key) {
            if (key !== drawnKey) {
                drawnSlices = idx.map(i => ({data: Float64Array.from(r.levels[i], v => (v === null ? NaN : v)),
                                             brk: false}));
                drawnKey = key;
            }
            return drawnSlices;
        }
        // The slices drawn (framework_plan.md, Section 122.8): all of them while each step between two slices'
        // baselines keeps MIN_STEP px of the height a slice leaves (Wf3d.geometry gives a step 1 device px at the least,
        // and more slices than the height holds run off the plot's top); else every s-th from the first, s the
        // smallest step that fits, or a larger one that ends on the last slice where it still draws at least half as
        // many, the drawn slices keeping even delays. The cursor reads the drawn slices; Save CSV writes all.
        const MIN_STEP = 2;  // CSS px
        function stepOf(n, g2) {
            const fit = Math.max(2, Math.floor((g2.H - g2.hs) / (MIN_STEP * g2.dpr)) + 1);
            if (n <= fit) return 1;
            const s0 = Math.ceil((n - 1) / (fit - 1));
            for (let s = s0; (n - 1) / s + 1 >= fit / 2; s++) if ((n - 1) % s === 0) return s;
            return s0;
        }
        function topOf(r) {
            let mx = -Infinity;
            for (const row of r.levels) for (const v of row) if (v !== null && v > mx) mx = v;
            return Number.isFinite(mx) ? 10 * Math.ceil((mx + 1) / 10) : 0;
        }
        function look() {
            const line = cssVar(TRACES[0]);
            return {draw: "filled", colour: "line", cmap: "", line, marker: cssVar("--marker"),
                    bg: Wf3d.cssRgb(cssVar("--plot")), lineRgb: Wf3d.cssRgb(line),
                    markerRgb: Wf3d.cssRgb(cssVar("--marker"))};
        }
        // the delays of the drawn slices d at their right ends, the first (the peak) at the back, each label 16 px from
        // the last
        function delayLabels(c, P, g, d, delayUnit) {
            const X = x => P.m.l + x / g.dpr, Y = y => P.m.t + y / g.dpr;
            const n = d.length, last = d[n - 1] || 1, unit = delayUnit === "periods" ? "periods" : "ms";
            const step = niceStep(last, 4);
            c.font = FONT;
            c.fillStyle = cssVar("--text2");
            c.strokeStyle = cssVar("--frame");
            c.textAlign = "left"; c.textBaseline = "middle";
            let lastY = null, first = true;
            for (let t = 0; t <= last * (1 + 1e-9); t += step) {
                const q = t / last * (n - 1), x = X(g.Mw + (g.n - 1 - q) * g.dx), y = Y(g.y0 + q * g.dy);
                if (lastY !== null && Math.abs(y - lastY) < 16) continue;
                lastY = y;
                const ly = lineAt(y, P.dpr);
                c.beginPath(); c.moveTo(x + 1, ly); c.lineTo(x + 5, ly); c.stroke();
                c.fillText(fmt(t, step) + (first ? ` ${unit}` : ""), x + 7, y);
                first = false;
            }
        }
        // The perspective view's depth (wf3dview.js): the drawn slices' delays d, as delayLabels steps them, z from
        // -0.5 at the back slice (the peak, delay 0) to 0.5 at the front one, the unit given with the first tick placed.
        function depthOf(d, delayUnit) {
            const n = d.length, last = d[n - 1] || 1, step = niceStep(last, 4), ticks = [];
            for (let t = 0; t <= last * (1 + 1e-9); t += step) ticks.push({z: -0.5 + t / last, text: fmt(t, step)});
            return {ticks, unit: delayUnit === "periods" ? "periods" : "ms"};
        }
        function draw() {
            const P = plot;
            if (!P.visible) return;
            P.m.l = 64; P.m.r = 86;
            P.begin();
            view.begin();
            if (!reply || reply.error || !reply.levels || !reply.levels.length || !reply.freq_hz.length) {
                P.message(!reply ? "" : reply.error || "No slices");
                P.frame("", "");
                view.end();
                showBand("");
                lastGeom = null;
                showMsg();
                return;
            }
            const r = reply, f = r.freq_hz, all = r.levels.length;
            const s = stepOf(all, Wf3d.geometry(P, {n: 2, i0: 0}, HEIGHT, ANGLE)), idx = [];
            for (let i = 0; i < all; i += s) idx.push(i);
            const n = idx.length;
            showBand(s > 1 ? `; ${n} of ${all} slices drawn` : "");
            const g = Wf3d.geometry(P, {n, i0: 0}, HEIGHT, ANGLE);
            const imp = impulse();
            const ax = freqAxisOf(true, imp ? imp.sample_rate : 2 * f[f.length - 1], 0, f[0], f[f.length - 1]);
            const C = logColumns(g.Mw, f, ax);
            const top = topOf(r), range = Math.max(10, Number($("range-db").value) || 60);
            const sc = {top, bottom: top - range, floor: null, off: 0, lin: false, rel: 0};
            const gen = `${r.revision}|${s}`, slices = slicesOf(r, idx, gen), d = idx.map(i => r.delays[i]);
            // by WebGL or in 2D (wf3dview.js): the floor, the slices and the labels, which fall in the margins and the
            // plot area alike (plan Section 153), in the perspective view at their projected places
            view.draw({g, C, sc, L: look(), slices, cap: slices.length, gen,
                       labels: c => {
                           Wf3d.drawLabels(c, P, g, ax, sc, "dB", 0);
                           delayLabels(c, P, g, d, r.delay_unit);
                       },
                       columnsFor: M => logColumns(M, f, ax), boxH: HEIGHT, levelUnit: "dB",
                       depth: () => depthOf(d, r.delay_unit)});
            P.frame("", "");
            view.end();
            // the cursor reads through the oblique view's geometry, so not in the perspective view
            lastGeom = view.perspectiveDrawn() ? null : {g, ax, P, idx};
            showMsg();
        }

        // ---- the cursor: the slice nearest the pointer's height, its level at the pointer's frequency ------------
        $("plot").addEventListener("pointermove", e => {
            const out = $("cursor");
            if (!lastGeom || !reply || reply.error) { out.textContent = ""; return; }
            const {g, ax, P, idx} = lastGeom, rect = $("plot").getBoundingClientRect();
            const x = (e.clientX - rect.left - P.m.l) * g.dpr, y = (e.clientY - rect.top - P.m.t) * g.dpr;
            const k = Math.max(0, Math.min(g.n - 1, Math.round((y - g.y0) / g.dy)));
            const cx = x - (g.n - 1 - k) * g.dx;
            if (cx < 0 || cx >= g.Mw) { out.textContent = ""; return; }
            const slice = idx[k], fr = ax.at(cx / g.Mw), f = reply.freq_hz, row = reply.levels[slice];
            let i = 0;
            for (let j = 1; j < f.length; j++) if (Math.abs(Math.log(f[j] / fr)) < Math.abs(Math.log(f[i] / fr))) i = j;
            const unit = reply.delay_unit === "periods" ? " periods" : " ms", v = row[i];
            out.textContent = `${hz(f[i])}, ${fmt(reply.delays[slice], 0.001)}${unit}: ` +
                (v === null ? "no level" : `${fmt(v, 0.01)} dB`);
            out.title = out.textContent;
        });
        $("plot").addEventListener("pointerleave", () => { $("cursor").textContent = ""; });

        // ---- Save CSV, in REW's text conventions -------------------------------------------------------------
        $("csv").addEventListener("click", () => {
            const r = reply;
            if (!r || r.error || !r.levels) { say("Nothing to save yet.", true); return; }
            const s = r.settings || {}, unit = r.delay_unit === "periods" ? "periods" : "ms";
            // when it is written, as ISO 8601 and as Unix seconds, after the title (interfaces.md, Section 37)
            const head = [`* Decay view of the FRA page's measurement ${fileStem(r.run)} (run ${r.run})`,
                          ...CsvTime.header(CsvTime.now(), NaN, "* "),
                          `* View: ${VIEW_NAMES[r.view] || r.view}`,
                          `* Band: ${bandText}`];
            if (r.view === "burst")
                head.push(`* Band of the burst: 1/${s.bandwidth} octave, span ${s.periods} periods, ${s.slices} slices, ` +
                          `${s.ppo} points per octave`);
            else
                head.push(`* Rise time ${s.rise_ms} ms, window ${s.window_ms} ms, time range ${s.range_ms} ms, ` +
                          `${s.slices} slices, smoothing ${s.smoothing ? "1/" + s.smoothing + " octave" : "none"}, ` +
                          `${s.ppo} points per octave`);
            head.push(`* Reference: the impulse's peak, ${fmt(r.peak_ms, 0.001)} ms after the origin`,
                      "* Levels: dB of the response's gain; empty where there is none",
                      `* Freq(Hz), ` + r.delays.map(d => `${d} ${unit}`).join(", "));
            const cell = v => (v === null ? "" : v.toFixed(2));
            const rows = r.freq_hz.map((f, i) => [f.toFixed(4), ...r.levels.map(row => cell(row[i]))].join(", "));
            const blob = new Blob([head.concat(rows).join("\r\n") + "\r\n"], {type: "text/csv"});
            const a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = `${fileStem(r.run)}-decay-${r.view}.csv`;
            document.body.appendChild(a);
            a.click();
            a.remove();
            setTimeout(() => URL.revokeObjectURL(a.href), 1000);
        });

        // ---- the controls --------------------------------------------------------------------------------------
        $("view").addEventListener("change", () => { showFields(); request(); });
        $("case").addEventListener("change", () => { applyCase($("case").value); request(); });
        for (const name of ["rise", "window", "range", "smoothing", "bandwidth", "periods", "slices", "ppo"])
            $(name).addEventListener("change", requestSoon);
        $("range-db").addEventListener("change", () => { view.repaint(); draw(); });
        // a projection drawn anew: the cursor's last reading was of the other one
        $("projection").addEventListener("change", () => { $("cursor").textContent = ""; view.repaint(); draw(); });
        $("close").addEventListener("click", () => dialog.close());
        document.addEventListener("keydown", e => {
            if (e.key !== "Escape" || e.defaultPrevented) return;
            if (dialog.open) dialog.close();
        });
        // however it closes (Close, Escape, the title bar's close), the WebGL area goes with it
        dialog.addEventListener("close", () => view.setActive(false));

        function open() {
            if (!dialog.open) {
                dialog.show();
                const p = panel.getBoundingClientRect(), r = dialog.getBoundingClientRect();
                dialog.style.left = Math.round(Math.max(8, Math.min(p.left, window.innerWidth - r.width - 8))) + "px";
                const top = Math.min(p.top - r.height - 8, window.innerHeight - r.height - 8);
                dialog.style.top = Math.round(Math.max(8, top)) + "px";
            }
            view.setActive(true);  // the drawing Settings' 3D drawing chooses, now that the plot is laid out
            view.repaint();
            request();
        }
        if (button) button.addEventListener("click", open);
        applyCase("room");

        return {
            open,
            close: () => { if (dialog.open) dialog.close(); },
            onMessage,
            // a new impulse and its room bands come one after the other: one request for both
            onImpulse: () => { if (dialog.open) requestSoon(); },
            onBand: () => { if (dialog.open) requestSoon(); },
        };
    }

    return {mount, CASES};
})();
if (typeof module !== "undefined" && module.exports) module.exports = FraDecay;
