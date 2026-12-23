// The histogram of the samples on the Meters page (interfaces.md, Section 29; framework plan, Section 42): the panel
// under the trend plot asks for the view `histogram` while it is open, reads the gateway's messages of kind 8 (the
// counts and each channel's statistics, in full scale), and draws the counts, the probability density or the
// cumulative distribution (plan, Eq. 136) with the normal curve of the same mean and deviation (Eq. 140), and the
// statistics in a table laid out as Section 9.4 says. Under physical units the axis, the statistics and the density
// take each channel's factor where every channel shown has one in the same unit (units.js). meters.js passes the
// binary messages, the state and the units' changes here, and asks wanted() for the views.
"use strict";
(() => {
    const KIND = 8;
    const SPANS = [1, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001, 5e-4, 2e-4, 1e-4, 5e-5, 2e-5, 1e-5];
    const STATS = [  // the table's rows: key, label, kind (lin: a value in the channel's unit; n: a count; r: a ratio)
        ["n", "Samples", "n"], ["mean", "Mean", "lin"], ["sd", "Deviation", "lin"], ["rms", "RMS", "lin"],
        ["min", "Smallest", "lin"], ["max", "Largest", "lin"], ["skew", "Skewness", "r"],
        ["exkurt", "Excess kurtosis", "r"], ["below", "Below range", "n"], ["above", "Above range", "n"],
        ["fs", "At full scale", "n"],
    ];
    const box = $("mt-hist-box");
    let seq = 0, frame = null, plot = null, channels = 0, yAuto = null;
    let zoom = null, xAxisKey = null, yAxisKey = null;  // the zoom (interfaces.md, Section 9.8) and what its axes showed

    const wanted = () => box.open;

    // ---- settings ---------------------------------------------------------------------------------------------------
    function fillSpans() {
        const s = $("mt-hist-span");
        if (s.options.length) return;
        for (const v of SPANS) s.add(new Option(v === 1 ? "Full scale, ±1 FS" : `±${v} FS`, String(v)));
        s.value = "1";
    }

    function settings() {
        const span = parseFloat($("mt-hist-span").value) || 1;
        return {type: "histogram", bins: parseInt($("mt-hist-bins").value, 10) || 256, lo: -span, hi: span,
                window_s: parseFloat($("mt-hist-window").value) || 0, hold: $("mt-hist-hold").checked};
    }

    // seq is the highest settings number known, sent by this page or seen in the state or a message from another page;
    // a new setting takes the next one, so that the numbers of all pages grow together.
    function sendSettings() {
        seq += 1;
        frame = null;  // the next message of these settings replaces what is drawn
        send(Object.assign(settings(), {seq}));
        schedule();
    }

    // The lists set to settings another page made (from the state or from a message: range, bins, time, hold).
    function follow(lo, hi, bins, window, hold) {
        const span = String(+(Math.max(Math.abs(lo), Math.abs(hi))).toPrecision(6));
        if ([...$("mt-hist-span").options].some(o => o.value === span)) $("mt-hist-span").value = span;
        if ([...$("mt-hist-bins").options].some(o => o.value === String(bins))) $("mt-hist-bins").value = String(bins);
        if ([...$("mt-hist-window").options].some(o => o.value === String(window))) $("mt-hist-window").value = String(window);
        $("mt-hist-hold").checked = !!hold;
    }

    // A new connection: the connection's first state decides (fromState). A gateway that holds settings a page sent
    // (seq above 0) keeps them and the lists follow; one started again knows no number (seq 0), and this page's
    // settings go out, so that a page opened later, or a preset's, no longer overrides it (plan Section 86.14).
    let awaitingState = false;
    function connected() {
        seq = 0;
        frame = null;
        awaitingState = true;
    }

    // The lists' values as header.js keeps them for the page (data-persist), so that the browser's copy follows.
    function remember() {
        for (const id of ["mt-hist-span", "mt-hist-bins", "mt-hist-window"]) {
            try { localStorage.setItem("scm-ui:/meters:" + id, $(id).value); } catch (e) { /* not kept */ }
        }
    }

    // The gateway's settings, from the state (another page may have set them): the lists follow them, and the
    // messages of that number are the ones drawn.
    function fromState(h) {
        if (!h) return;
        if (awaitingState) {
            awaitingState = false;
            if (!(typeof h.seq === "number" && h.seq > 0)) {
                sendSettings();
                return;
            }
        }
        if (typeof h.seq === "number" && h.seq > seq) {
            seq = h.seq;
            follow(h.lo, h.hi, h.bins, h.window_s, h.hold);
            remember();
        }
        const msg = h.message || "", el = $("mt-hist-msg");
        if (el.textContent !== msg) el.textContent = msg;
        if (el.title !== msg) el.title = msg;
    }

    // the active channels (framework_plan.md, Section 145.12), from 0; "all" stands for them
    const activeOf = n => (globalThis.ScmSettings?.activeInputs ? ScmSettings.activeInputs(n)
                                                               : Array.from({length: n}, (_, c) => c + 1)).map(c => c - 1);
    let builtKey = "";
    function fillChannels(n) {
        const act = activeOf(n), key = `${n}|${act.join(",")}`;
        if (key === builtKey) return;
        builtKey = key;
        channels = n;
        const s = $("mt-hist-ch"), keep = s.value;
        s.innerHTML = "";
        s.add(new Option("All channels", "all"));
        for (const c of act) s.add(new Option(`Channel ${c + 1}`, String(c)));
        s.value = [...s.options].some(o => o.value === keep) ? keep : "all";
    }

    // ---- the message ------------------------------------------------------------------------------------------------
    function parse(buf) {
        const dv = new DataView(buf);
        if (buf.byteLength < 80 || dv.getUint32(0, true) !== KIND) return null;
        const C = dv.getUint32(4, true), B = dv.getUint32(8, true);
        const f = {channels: C, bins: B, held: (dv.getUint32(12, true) & 1) !== 0, lo: dv.getFloat64(16, true),
                   dx: dv.getFloat64(24, true), seq: dv.getFloat64(32, true), seconds: dv.getFloat64(40, true),
                   rate: dv.getFloat64(48, true), window: dv.getFloat64(56, true), missed: dv.getFloat64(64, true),
                   stats: [], counts: []};
        if (buf.byteLength < 80 + C * 96 + C * B * 8) return null;
        for (let c = 0; c < C; c++) {
            const o = 80 + c * 96, g = k => dv.getFloat64(o + 8 * k, true);
            f.stats.push({n: g(0), mean: g(1), sd: g(2), rms: g(3), min: g(4), max: g(5), skew: g(6), exkurt: g(7),
                          below: g(8), above: g(9), fs: g(10)});
        }
        // the counts as views on the message itself, not copies: they start at 80 + 96 C bytes (Section 29: the 32-byte
        // header, six 64-bit floats, then twelve per channel), a multiple of 8 as a Float64Array needs, and each message
        // comes in an ArrayBuffer of its own, which nothing else writes
        const at = 80 + C * 96;
        for (let c = 0; c < C; c++) f.counts.push(new Float64Array(buf, at + c * B * 8, B));
        f.hi = f.lo + f.dx * B;
        return f;
    }

    function onFrame(buf) {
        const f = parse(buf);
        if (!f || f.seq < seq) return;  // a message of earlier settings
        if (f.seq > seq) {  // another page's newer settings
            seq = f.seq;
            follow(f.lo, f.hi, f.bins, f.window, f.held);
        }
        frame = f;
        fillChannels(f.channels);
        schedule();
    }

    // ---- what is shown ----------------------------------------------------------------------------------------------
    const shownChannels = () => {
        if (!frame) return [];
        const v = $("mt-hist-ch").value;
        return v === "all" ? activeOf(frame.channels) : [parseInt(v, 10)].filter(c => c < frame.channels);
    };

    // The axis's unit and each channel's factor: the channels' unit where every channel shown converts to the same
    // one, full scale otherwise (units.js).
    function axisUnits(chans) {
        const unit = CalUnits.common(CalUnits.linearUnit, chans), ks = chans.map(c => CalUnits.factor(c, "input"));
        if (CalUnits.system() !== "fs" && unit && unit !== "FS" && ks.every(k => k !== null))
            return {unit, k: new Map(chans.map((c, i) => [c, ks[i]]))};
        return {unit: "FS", k: new Map(chans.map(c => [c, 1]))};
    }

    // Values per bin: counts, density per unit of the axis, or the cumulative share at the bin's upper edge (Eq. 136).
    // The counts are the message's own; the others go into `out`, an array the caller reuses, or a new one.
    function values(f, c, show, k, out) {
        const counts = f.counts[c], st = f.stats[c], n = st.n || 0;
        if (show !== "density" && show !== "cdf") return counts;
        if (!out || out.length !== f.bins) out = new Float64Array(f.bins);
        if (show === "density") {
            for (let i = 0; i < f.bins; i++) out[i] = n > 0 ? counts[i] / (n * f.dx * k) : 0;
        } else {
            let acc = st.below;
            for (let i = 0; i < f.bins; i++) { acc += counts[i]; out[i] = n > 0 ? acc / n : 0; }
        }
        return out;
    }
    const drawn = [];  // the arrays of values drawn per channel shown, reused from drawing to drawing

    // The normal curve's value at x (in the axis's unit) for channel statistics in full scale and factor k (Eq. 140).
    function normalAt(x, st, k, show, dx) {
        const mu = st.mean * k, s = st.sd * k;
        if (!(s > 0)) return NaN;
        const z = (x - mu) / s;
        if (show === "cdf") return 0.5 * (1 + erf(z / Math.SQRT2));
        const phi = Math.exp(-0.5 * z * z) / (s * Math.sqrt(2 * Math.PI));
        return show === "density" ? phi : st.n * dx * k * phi;
    }

    // "10" with the exponent in superscript digits, for the logarithmic axis's ticks
    const SUP = {"-": "\u207B", 0: "\u2070", 1: "\u00B9", 2: "\u00B2", 3: "\u00B3", 4: "\u2074", 5: "\u2075",
                 6: "\u2076", 7: "\u2077", 8: "\u2078", 9: "\u2079"};
    const pow10 = e => (e === 0 ? "1" : e === 1 ? "10" : "10" + [...String(e)].map(ch => SUP[ch]).join(""));

    // erf by Abramowitz and Stegun 7.1.26 (error below 1.5e-7, enough for a drawn curve)
    function erf(x) {
        const t = 1 / (1 + 0.3275911 * Math.abs(x));
        const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) *
            t * Math.exp(-x * x);
        return x >= 0 ? y : -y;
    }

    function schedule() { requestDraw("histogram"); }

    function paint() {
        if (!wanted()) return;
        draw();
        showStats();
        showInfo();
    }

    function draw() {
        if (!plot) {
            plot = new Plot($("mt-hist-plot"), 16, () => requestDraw.now("histogram"));
            zoom = zoomButtons("mt-hist-plot", new Zoom(plot, {onChange: schedule}));
        }
        const P = plot;
        if (!P.visible) return;
        const chans = shownChannels(), show = $("mt-hist-show").value, log = $("mt-hist-scale").value === "log";
        const f = frame;
        const ax = axisUnits(chans);
        // the horizontal axis: the range in the axis's unit, the widest of the channels' (their factors may differ)
        let xlo = -1, xhi = 1;
        if (f) {
            xlo = Infinity; xhi = -Infinity;
            for (const c of chans) { const k = ax.k.get(c); xlo = Math.min(xlo, f.lo * k); xhi = Math.max(xhi, f.hi * k); }
            if (!(xhi > xlo)) { xlo = f.lo; xhi = f.hi; }
        }
        const vals = f ? chans.map((c, i) => {
            // Counts are a read-only view of the message. Never reuse them for density or CDF.
            if (show === "density" || show === "cdf")
                return drawn[i] = values(f, c, show, ax.k.get(c), drawn[i]);
            return f.counts[c];
        }) : [];
        // the vertical axis: from 0 (linear) or from the smallest value above 0 (logarithmic), to the largest
        let vmax = 0, vminPos = Infinity;
        for (const v of vals) for (const x of v) { if (x > vmax) vmax = x; if (x > 0 && x < vminPos) vminPos = x; }
        if (show === "cdf") { vmax = 1; vminPos = Math.min(vminPos, 1e-3); }
        // another unit or range on the value axis drops its view, another kind or scale of the vertical axis its own
        const xKey = ax.unit + "|" + $("mt-hist-span").value, yKey = show + "|" + (log ? "log" : "lin");
        if (xAxisKey !== null && xAxisKey !== xKey) zoom.reset("x");
        if (yAxisKey !== null && yAxisKey !== yKey) zoom.reset("y");
        xAxisKey = xKey;
        yAxisKey = yKey;
        const xView = zoom.group.x;
        if (xView) [xlo, xhi] = xView;
        let Y, yticks = [], ylabel, yHome;
        const pre = CalUnits.prefix(Math.max(Math.abs(xlo), Math.abs(xhi)), ax.unit);
        const densUnit = show === "density" ? `1/${pre.unit}` : show === "cdf" ? "" : "samples";
        if (log) {
            const top = Math.ceil(Math.log10(vmax > 0 ? vmax : 1));
            const bottom = Math.min(top - 1, Math.floor(Math.log10(vminPos < Infinity ? vminPos : 0.1)));
            Y = v => P.ph - (Math.log10(Math.max(v, 10 ** bottom)) - bottom) / (top - bottom) * P.ph;
            for (let e = bottom; e <= top; e++) yticks.push([10 ** e, pow10(e)]);
            ylabel = densUnit;
            yHome = [10 ** bottom, 10 ** top];
        } else {
            // from 0 to 1 for the cumulative distribution; otherwise to a round value 5 % or more above the largest,
            // kept while the largest stays between 1/1.6 of it and it, so that the axis does not move with each message
            // (the top a whole number of steps, so that it is labelled)
            let top = 1, step = 0.2;
            if (show !== "cdf") {
                const need = (vmax > 0 ? vmax : 1) * 1.05;
                if (yAuto && yAuto.ymax >= need && yAuto.ymax <= 1.6 * need) { top = yAuto.ymax; step = yAuto.step; }
                else { step = niceStep(need, 5); top = Math.ceil(need / step - 1e-9) * step; }
            }
            yAuto = {ymin: 0, ymax: top, step};
            Y = v => P.ph - v / top * P.ph;
            for (let v = 0; v <= top + step * 1e-6; v += step) yticks.push([v, fmt(v, step)]);
            ylabel = densUnit;
            yHome = [0, top];
        }
        // the view (Section 9.8): the value range and the vertical range above unless zoomed; a zoomed vertical axis
        // has a 1-2-5 step (linear) or the lines of logTicks, its decades labelled and the 2 and 5 only where a decade
        // is at least 54 px tall (Plot.roomY keeps labels 16 px apart)
        const view = zoom.view({x: [xlo, xhi], y: yHome, ylog: log});
        if (view.yZoomed) {
            const [a, b] = view.y;
            yticks = [];
            if (log) {
                const la = Math.log10(a), lb = Math.log10(b), roomy = P.ph / (lb - la) >= 54;
                Y = v => P.ph - (Math.log10(Math.max(v, a * 1e-3)) - la) / (lb - la) * P.ph;
                for (const v of logTicks(a, b)) {
                    const e = Math.floor(Math.log10(v) + 1e-10), lead = Math.round(v / 10 ** e);
                    yticks.push([v, lead === 1 ? pow10(e) : roomy || lb - la < 1 ? String(Number(v.toPrecision(3))) : null]);
                }
            } else {
                const t = linearTicks(a, b, 5);
                Y = v => P.ph - (v - a) / (b - a) * P.ph;
                for (const v of t.values) yticks.push([v, fmt(v, t.step)]);
            }
        }
        // kept while the vertical axis shows the same (Section 9.9): the counts' labels widen as they grow
        P.m.l = labelMargin(P, yticks.map(t => t[1]).filter(t => t !== null), 60,
            `${yKey}|${densUnit}|${view.yZoomed ? "zoom" : "home"}`);
        P.begin();
        const X = x => (x - xlo) / (xhi - xlo) * P.pw;
        const xstep = niceStep((xhi - xlo) / pre.scale, 8) * pre.scale;
        for (let x = Math.ceil(xlo / xstep - 1e-9) * xstep; x <= xhi + xstep * 1e-6; x += xstep)
            P.gridX(X(x), fmt(x / pre.scale, xstep / pre.scale));
        for (const [v, t] of yticks) P.gridY(Y(v), t);
        P.frame(pre.unit, ylabel);
        if (!f) {
            P.message(box.open ? "Waiting for samples" : "");
            return;
        }
        const c2 = P.ctx;
        P.clip();
        chans.forEach((c, i) => {
            const k = ax.k.get(c), v = vals[i], color = cssVar(TRACES[c % TRACES.length]);
            const xs = b => P.m.l + X((f.lo + b * f.dx) * k), ys = y => P.m.t + Y(y);
            c2.beginPath();
            c2.moveTo(xs(0), ys(show === "cdf" ? (f.stats[c].n > 0 ? f.stats[c].below / f.stats[c].n : 0) : 0));
            for (let b = 0; b < f.bins; b++) { c2.lineTo(xs(b), ys(v[b])); c2.lineTo(xs(b + 1), ys(v[b])); }
            if (show !== "cdf") c2.lineTo(xs(f.bins), ys(0));
            c2.strokeStyle = color;
            c2.lineWidth = 1.5;
            c2.setLineDash([]);
            c2.stroke();
            if ($("mt-hist-normal").checked && f.stats[c].sd > 0) {
                c2.beginPath();
                const px = Math.max(2, P.pw / 400);
                let first = true;
                for (let sx = 0; sx <= P.pw; sx += px) {
                    const x = xlo + sx / P.pw * (xhi - xlo), y = normalAt(x, f.stats[c], k, show, f.dx);
                    if (!Number.isFinite(y)) continue;
                    if (first) { c2.moveTo(P.m.l + sx, ys(y)); first = false; } else c2.lineTo(P.m.l + sx, ys(y));
                }
                c2.setLineDash([5, 3]);
                c2.lineWidth = 1;
                c2.stroke();
                c2.setLineDash([]);
            }
        });
        P.unclip();
        if (f.held) P.held();
    }

    // ---- the statistics table (Section 9.4: fixed widths in characters, a unit slot per value) -------------------------
    function showStats() {
        const t = $("mt-hist-stats"), f = frame, chans = shownChannels();
        if (!f || !chans.length) { t.innerHTML = ""; return; }
        const ax = axisUnits(chans);
        // one prefix per row of values in the channels' unit: that of the row's largest magnitude
        const rowPrefix = key => CalUnits.prefix(Math.max(...chans.map(c => Math.abs(f.stats[c][key] * ax.k.get(c)) || 0)), ax.unit);
        const slot = ax.unit === "FS" ? 2 : ax.unit.length + 1;  // the unit with an SI prefix, "mV" or "µPa"
        let html = `<colgroup><col style="width:15ch">${chans.map(() => `<col style="width:${10 + 1 + slot + 1}ch">`).join("")}</colgroup>`;
        html += `<thead><tr><th></th>${chans.map(c => `<th>Channel ${c + 1}</th>`).join("")}</tr></thead><tbody>`;
        for (const [key, label, kind] of STATS) {
            const p = kind === "lin" ? rowPrefix(key) : {scale: 1, unit: ""};
            html += `<tr><th>${label}</th>`;
            for (const c of chans) {
                const raw = f.stats[c][key], v = kind === "lin" ? raw * ax.k.get(c) / p.scale : raw;
                const dec = kind === "n" ? 0 : kind === "r" ? 3 : 4;
                const text = fitText(v, dec, 10), unit = kind === "lin" ? p.unit : "";
                const tip = Number.isFinite(v) ? `${+v.toPrecision(10)}${unit ? " " + unit : ""}` : "";
                html += `<td title="${tip}"><span class="fw" style="width:10ch">${text}</span> ` +
                        `<span class="unit-slot" style="width:${slot}ch">${unit}</span></td>`;
            }
            html += "</tr>";
        }
        showIn(t, html + "</tbody>");
    }

    function showInfo() {
        const f = frame, el = $("mt-hist-info");
        if (!f) { el.textContent = ""; return; }
        // within the 34 characters kept for it: the time and the bins are in their lists
        el.textContent = `${f.seconds.toFixed(1)} s counted, ` +
                         (f.missed > 0 ? `${f.missed} frames missed` : `bins of ${+(f.dx).toPrecision(3)} FS`);
        el.title = el.textContent;
    }

    // ---- Fit and Save CSV -------------------------------------------------------------------------------------------
    // The smallest span that holds |mean| + 6 deviations of every channel shown, in full scale.
    function fitSpan() {
        const f = frame;
        if (!f) return null;
        const need = Math.max(...shownChannels().map(c => Math.abs(f.stats[c].mean) + 6 * f.stats[c].sd).filter(Number.isFinite));
        if (!(need > 0)) return null;
        const fits = SPANS.filter(s => s >= need);
        return fits.length ? fits[fits.length - 1] : 1;
    }

    function csv() {
        const f = frame, chans = shownChannels(), ax = axisUnits(chans), physical = ax.unit !== "FS";
        // the time the file is written first (interfaces.md, Section 37)
        const rows = [...CsvTime.header(CsvTime.now()), `setting,value`, `bins,${f.bins}`, `range_fs,${f.lo},${f.hi}`,
                      `time,${f.window > 0 ? "last " + f.window + " s" : "until cleared"}`,
                      `seconds_counted,${f.seconds}`, `sample_rate,${f.rate}`, `frames_missed,${f.missed}`,
                      `units,"${CalUnits.describe().replace(/"/g, '""')}"`, ``,
                      `statistic,${chans.map(c => `channel_${c + 1}`).join(",")},unit`];
        for (const [key, label, kind] of STATS) {
            const unit = kind === "lin" ? ax.unit : "";
            rows.push(`"${label}",${chans.map(c => {
                const v = f.stats[c][key] * (kind === "lin" ? ax.k.get(c) : 1);
                return Number.isFinite(v) ? v : "";
            }).join(",")},${unit}`);
        }
        rows.push("");
        const head = ["bin", "lower_fs", "upper_fs", "centre_fs"];
        for (const c of chans) {
            if (physical) head.push(`centre_${ax.unit}_channel_${c + 1}`);
            head.push(`count_channel_${c + 1}`, `density_channel_${c + 1}_per_${physical ? ax.unit : "FS"}`,
                      `cumulative_channel_${c + 1}`);
        }
        rows.push(head.join(","));
        const dens = chans.map(c => values(f, c, "density", ax.k.get(c))), cdf = chans.map(c => values(f, c, "cdf", 1));
        for (let b = 0; b < f.bins; b++) {
            const lo = f.lo + b * f.dx, hi = lo + f.dx, mid = lo + f.dx / 2, r = [b, lo, hi, mid];
            chans.forEach((c, i) => {
                if (physical) r.push(mid * ax.k.get(c));
                r.push(f.counts[c][b], dens[i][b], cdf[i][b]);
            });
            rows.push(r.join(","));
        }
        return rows.join("\r\n") + "\r\n";
    }

    function saveCsv() {
        if (!frame) return;
        const d = new Date(), p2 = n => String(n).padStart(2, "0");
        const a = document.createElement("a");
        a.href = URL.createObjectURL(new Blob([csv()], {type: "text/csv"}));
        a.download = `meters-histogram-${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}-` +
                     `${p2(d.getHours())}${p2(d.getMinutes())}${p2(d.getSeconds())}.csv`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    }

    // ---- the controls -------------------------------------------------------------------------------------------------
    fillSpans();
    for (const id of ["mt-hist-span", "mt-hist-bins", "mt-hist-window", "mt-hist-hold"])
        $(id).addEventListener("change", sendSettings);
    for (const id of ["mt-hist-ch", "mt-hist-show", "mt-hist-scale", "mt-hist-normal"])
        $(id).addEventListener("change", () => { yAuto = null; schedule(); });
    $("mt-hist-clear").addEventListener("click", () => { send({type: "histogram", action: "clear"}); });
    $("mt-hist-fit").addEventListener("click", () => {
        const s = fitSpan();
        if (s === null) return;
        $("mt-hist-span").value = String(s);
        sendSettings();
    });
    $("mt-hist-csv").addEventListener("click", saveCsv);
    box.addEventListener("toggle", () => {
        if (typeof sendViews === "function") sendViews();
        if (box.open) schedule();
    });

    globalThis.ScmHistogram = {
        wanted, connected, frame: onFrame, state: fromState, channels: fillChannels, redraw: schedule, paint, fitSpan,
        csv: () => (frame ? csv() : ""), get current() { return frame; }, get seq() { return seq; },
        get plot() { return plot; },  // the plot, once drawn (zoom_render_check.py reads its zoom)
    };
})();
