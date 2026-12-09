// The filter on a generator source and its editor (notes/framework/interfaces.md, Section 25.5; framework_plan.md,
// Section 31): one dialog, not modal, opened from the filter boxes of the Generator page's rows (its tones, sources and
// the FRA excitation, slot "fra"), and the text of those boxes (box). The page loads this script after plot.js and
// before its own script, gives it a send function (init), every state message (update) and every genfilter_view
// message (view), and opens the editor for a slot (open). The editor holds the slot's blocks being edited: a block of any kind is added, its fields set, bypassed,
// moved up or down and removed. Every change asks the gateway for a preview, at most ten times a second, and the
// response it answers, the magnitude, phase and group delay of the blocks being edited, is drawn with plot.js. Apply
// loads the blocks into the engine, Revert takes back the applied ones, Off removes the slot's filter, and Close or
// Escape shuts the dialog. The blocks being edited are kept per slot while the page stays open. The dialog is built
// here when the script loads, before header.js gives its information icons their behaviour (Section 9.3).
"use strict";

const GenFilter = (() => {
    const KINDS = ["highpass", "lowpass", "peaking", "notch", "lowshelf", "highshelf", "graphic", "response"];
    const KIND_NAMES = {highpass: "High-pass", lowpass: "Low-pass", peaking: "Peaking", notch: "Notch",
                        lowshelf: "Low shelf", highshelf: "High shelf", graphic: "Graphic equaliser",
                        response: "FIR from a response"};
    // The input filter's families (scm_client/input_filter.py, TYPES and SIDE_TYPES): the step-invariant Bessel and the
    // Gaussian FIR are low-pass only.
    const TYPES = {butterworth: "Butterworth", bessel: "Bessel (bilinear)", bessel_step: "Bessel (step-invariant)",
                   gaussian: "Gaussian FIR"};
    const SIDE_TYPES = {highpass: ["butterworth", "bessel"], lowpass: ["butterworth", "bessel", "bessel_step", "gaussian"]};
    const MAX_ORDER = 8;
    // The graphic equaliser's bands by their nominal centres (IEC 61260-1): 10 octave bands, 31 third-octave bands.
    const BANDS = {
        1: ["31.5", "63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"],
        3: ["20", "25", "31.5", "40", "50", "63", "80", "100", "125", "160", "200", "250", "315", "400", "500", "630",
            "800", "1k", "1.25k", "1.6k", "2k", "2.5k", "3.15k", "4k", "5k", "6.3k", "8k", "10k", "12.5k", "16k", "20k"],
    };
    // What a block starts with when it is added (the gateway fills a missing field with the same values).
    const DEFAULTS = {
        highpass: {type: "butterworth", order: 2, corner_hz: 20},
        lowpass: {type: "butterworth", order: 4, corner_hz: 10000},
        peaking: {freq_hz: 1000, q: 1, gain_db: 6},
        notch: {freq_hz: 1000, q: 10},
        lowshelf: {freq_hz: 100, q: 0.7071, gain_db: 6},
        highshelf: {freq_hz: 10000, q: 0.7071, gain_db: -6},
        graphic: {bands_per_octave: 1, gains_db: Array(10).fill(0)},
        response: {points: [[20, 0], [20000, 0]], taps: 255},
    };
    const RUNNING = ["aligning", "measuring", "analyzing"];
    const ABOUT = "A filter you set in software on this generator slot. The gateway designs it from the blocks, in " +
        "their order, at the output's sample rate, and the engine filters what plays in the slot: tones, waves, DC " +
        "and periodic tables exactly, so that they start in the filter's steady state, and noise and sweeps through " +
        "a streaming filter. Measurement runs in the slot play through it, and nothing divides it out. A level set " +
        "for a source is its level before the filter. Apply loads the blocks into the engine, Revert takes back the " +
        "applied ones, Off removes the filter; a bypassed block is kept but left out. The plots show the blocks " +
        "being edited.";
    const KINDS_ABOUT = "High-pass and low-pass: the Filters page's families, corner at -3 dB; the step-invariant " +
        "Bessel and the Gaussian FIR are low-pass only, and a filter holds one step-invariant Bessel. Peaking, " +
        "notch and the shelves: second-order sections of the Audio EQ Cookbook, with Q as there and the gain in dB " +
        "(the shelves' frequency is where they reach half their gain in dB). Graphic equaliser: a peaking section " +
        "per band at the base-10 centres of IEC 61260-1, 10 octave bands from 31.5 Hz or 31 third-octave bands from " +
        "20 Hz, Q = √r/(r − 1) for the ratio r between neighbouring centres, so that neighbours cross where each is " +
        "at half its gain in dB; gains within ±18 dB, a band at 0 dB adds nothing, and a band at or above 0.45 fs " +
        "is left out. FIR from a response: a linear-phase FIR (as SciPy's firwin2, Hann window) through the points " +
        "given as frequency in Hz and level in dB, separated by commas, the level linear in dB against log " +
        "frequency and held beyond the first and last point; an odd number of taps L from 15 to 4095 delays " +
        "everything by (L − 1)/(2 fs), and features narrower than about 2 fs/L are lost. A filter holds at most " +
        "48 sections and 4095 taps; noise and sweeps take at most 1023 taps.";
    const PHASE_ABOUT = "The FIR's constant delay, (L − 1)/(2 fs), is taken out of the phase, which would otherwise " +
        "turn by 360° every 1/delay hertz; the group delay includes it.";

    let sendFn = () => {}, state = null, slot = null, view_ = null, timer = 0, lastSent = 0, plots = null;
    let previews = 0, uid = 0;
    const edits = {}, base = {};  // per slot: the blocks being edited, and the applied blocks they were taken from

    const copy = x => JSON.parse(JSON.stringify(x));
    // Blocks compared by their fields, whatever their order and whether a number came back from the gateway as 20.0.
    const canon = list => JSON.stringify((list || []).map(b => Object.keys(b).sort().map(k => [k, b[k]])));

    function node(tag, props, parent) {
        const e = document.createElement(tag);
        for (const [k, v] of Object.entries(props || {})) e[k] = v;
        if (parent) parent.append(e);
        return e;
    }

    // An information icon and its bubble (Section 9.3), given their behaviour by header.js.
    function infoIcon(id, text, parent) {
        const b = node("button", {type: "button", className: "info", id: id + "-i", textContent: ""}, parent);
        b.dataset.info = id;
        b.setAttribute("aria-label", "Information");
        const p = node("span", {className: "info-pop", id, textContent: text}, parent);
        p.setAttribute("popover", "manual");
        return b;
    }

    // ---- the dialog ------------------------------------------------------------------------------------------------
    const dlg = node("dialog", {id: "gf-dialog", className: "floating gf-dialog"});
    dlg.setAttribute("aria-labelledby", "gf-title");
    const head = node("h2", {}, dlg);
    const titleEl = node("span", {id: "gf-title", textContent: "Filter"}, head);
    infoIcon("gf-about", ABOUT, head);
    const appliedEl = node("p", {id: "gf-applied", className: "small value"}, dlg);
    // The plots first, then the block list, which scrolls within the dialog, so that the response stays in view while
    // the blocks are edited.
    const plotsEl = node("div", {className: "gf-plots"}, dlg);
    const canvases = {};
    for (const [key, label, about] of [["mag", "Magnitude", ""], ["phase", "Phase", PHASE_ABOUT],
                                       ["gd", "Group delay", ""]]) {
        const box = node("div", {className: "gf-plot"}, plotsEl);
        const ph = node("div", {className: "plot-head"}, box);
        node("span", {className: "small", textContent: label}, ph);
        if (about) infoIcon(`gf-${key}-about`, about, ph);
        canvases[key] = node("canvas", {id: `gf-${key}`}, box);
    }
    const designEl = node("p", {id: "gf-design", className: "small value"}, dlg);
    const problemsEl = node("p", {id: "gf-problems", className: "small status-warning", hidden: true}, dlg);
    const blocksEl = node("div", {id: "gf-blocks", className: "gf-blocks"}, dlg);
    const addRow = node("div", {className: "buttons gf-add"}, dlg);
    // The list takes the focus when the dialog opens (autofocus): the first focusable element would otherwise be the
    // information icon by the title, whose bubble header.js shows on focus. The list's row stays in view.
    const kindSel = node("select", {id: "gf-kind", autofocus: true}, addRow);
    kindSel.setAttribute("aria-label", "Kind of block");
    for (const k of KINDS) kindSel.add(new Option(KIND_NAMES[k], k));
    const addBtn = node("button", {type: "button", id: "gf-add", textContent: "Add"}, addRow);
    infoIcon("gf-kinds", KINDS_ABOUT, addRow);
    const noteEl = node("p", {id: "gf-note", className: "small status-warning", hidden: true}, dlg);
    const msgEl = node("p", {id: "gf-msg", className: "small"}, dlg);
    const buttons = node("div", {className: "buttons dialog-buttons"}, dlg);
    const applyBtn = node("button", {type: "button", id: "gf-apply", textContent: "Apply"}, buttons);
    const revertBtn = node("button", {type: "button", id: "gf-revert", textContent: "Revert"}, buttons);
    const offBtn = node("button", {type: "button", id: "gf-off", textContent: "Off"}, buttons);
    const closeBtn = node("button", {type: "button", id: "gf-close", textContent: "Close"}, buttons);
    document.body.append(dlg);

    // ---- the gateway's view of the slots -----------------------------------------------------------------------------
    const filters = () => (state && state.generator && state.generator.filters) || {};
    const applied = s => filters()[s] || null;
    const reply = s => (state && state.generator && state.generator.filter_messages &&
                        state.generator.filter_messages[s]) || "";
    const blocks = () => (slot !== null && edits[slot]) || [];

    // The applied filter of a slot in one line, for the editor: its summary, or "none", and a warning when the engine
    // does not have it.
    function summary(s) {
        const a = applied(s);
        if (!a) return {text: "none", warn: false};
        if (!a.loaded) return {text: `${a.summary} (not loaded)`, warn: true};
        return {text: a.summary, warn: false};
    }

    // The active blocks in a few words each, for a row's filter box: "High-pass 20 Hz, peaking 1 kHz +6 dB".
    const hzText = f => !isFinite(f) ? "?" : f >= 1000 ? `${+(f / 1000).toPrecision(3)} kHz` : `${+f.toPrecision(3)} Hz`;
    const dbText = g => !isFinite(g) ? "?" : `${g > 0 ? "+" : g < 0 ? "−" : ""}${+Math.abs(g).toPrecision(3)} dB`;
    const SHORT = {
        highpass: b => `high-pass ${hzText(b.corner_hz)}`,
        lowpass: b => `low-pass ${hzText(b.corner_hz)}`,
        peaking: b => `peaking ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        notch: b => `notch ${hzText(b.freq_hz)}`,
        lowshelf: b => `low shelf ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        highshelf: b => `high shelf ${hzText(b.freq_hz)} ${dbText(b.gain_db)}`,
        graphic: b => `${Number(b.bands_per_octave) === 3 ? "third-octave" : "octave"} equaliser`,
        response: b => `FIR from ${(b.points || []).length} point${(b.points || []).length === 1 ? "" : "s"}`,
    };
    function short(list) {
        const text = (list || []).filter(b => !b.bypass && SHORT[b.kind]).map(b => SHORT[b.kind](b)).join(", ");
        return text ? text[0].toUpperCase() + text.slice(1) : "";
    }

    // A row's filter box: two lines, each {text, cls} with cls "none" (dimmed), "status-warning" or "", and the full
    // summary as the box's title. The second line gives the sections, the taps and the FIR's delay.
    function box(s) {
        const a = applied(s), eng = state && state.generator && state.generator.engine_slots;
        if (!a && Array.isArray(eng) && eng.includes(s))
            return {lines: [{text: "Filter of an earlier session", cls: "status-warning"},
                            {text: "Off or Apply replaces it", cls: ""}], title: ""};
        if (!a) return {lines: [{text: "No filter", cls: "none"}, {text: "", cls: ""}], title: ""};
        const n = a.blocks.length;
        if (!a.blocks.some(b => !b.bypass))
            return {lines: [{text: "All blocks bypassed", cls: "none"}, {text: `${n} block${n === 1 ? "" : "s"}`, cls: ""}],
                    title: a.summary};
        const parts = [];
        if (a.sections) parts.push(`${a.sections} section${a.sections === 1 ? "" : "s"}`);
        if (a.taps) parts.push(`${a.taps} taps`, `${+Number(a.delay_ms).toPrecision(3)} ms`);
        let second = parts.join(", "), cls = "";
        if (!a.loaded) {
            second = (second ? second + " " : "") + "(not loaded)";
            cls = "status-warning";
        }
        return {lines: [{text: short(a.blocks), cls: ""}, {text: second, cls}], title: a.summary};
    }

    // ---- the block list ----------------------------------------------------------------------------------------------
    function field(form, label, input) {
        input.id = `gf-f${uid++}`;
        node("label", {textContent: label, htmlFor: input.id}, form);
        form.append(input);
        return input;
    }

    function numField(form, b, key, label, attrs) {
        const inp = field(form, label, node("input", Object.assign({type: "number", step: "any", value: String(b[key])},
                                                                    attrs || {})));
        inp.addEventListener("input", () => { b[key] = parseFloat(inp.value); changed(); });
        return inp;
    }

    function selField(form, b, key, label, options, after) {
        const sel = field(form, label, node("select", {}));
        for (const [v, t] of options) sel.add(new Option(t, String(v)));
        sel.value = String(b[key]);
        sel.addEventListener("change", () => {
            b[key] = typeof b[key] === "number" ? Number(sel.value) : sel.value;
            if (after) after();
            changed();
        });
        return sel;
    }

    const pointsText = pts => pts.map(p => `${p[0]} ${p[1]}`).join(", ");
    // "20 0, 1000 -3, 20000 -6": pairs of frequency and level, separated by commas, semicolons or new lines. A pair that
    // is not two numbers goes as it is, and the gateway names the block it refuses.
    const parsePoints = text => text.split(/[,;\n]+/).map(s => s.trim()).filter(s => s)
        .map(s => s.split(/\s+/).map(Number));

    function blockRow(b, i, n) {
        const row = node("div", {className: "gf-block"});
        const bh = node("div", {className: "gf-block-head"}, row);
        node("span", {className: "block-name", textContent: `${i + 1}. ${KIND_NAMES[b.kind]}`}, bh);
        const lab = node("label", {className: "small"}, bh);
        const bp = node("input", {type: "checkbox", checked: !!b.bypass}, lab);
        lab.append(" Bypass");
        bp.addEventListener("change", () => { b.bypass = bp.checked; changed(); });
        const move = (to, text, aria) => {
            const btn = node("button", {type: "button", textContent: text, disabled: to < 0 || to >= n}, bh);
            btn.setAttribute("aria-label", `${aria} block ${i + 1}`);
            btn.addEventListener("click", () => {
                const list = blocks();
                [list[i], list[to]] = [list[to], list[i]];
                render();
                changed();
            });
        };
        move(i - 1, "Up", "Move up");
        move(i + 1, "Down", "Move down");
        const rm = node("button", {type: "button", textContent: "Remove"}, bh);
        rm.setAttribute("aria-label", `Remove block ${i + 1}`);
        rm.addEventListener("click", () => { blocks().splice(i, 1); render(); changed(); });
        const form = node("div", {className: "form gf-fields"}, row);
        if (b.kind === "highpass" || b.kind === "lowpass") {
            let order = null;
            const gaussian = () => { if (order) order.disabled = b.type === "gaussian"; };
            selField(form, b, "type", "Type", SIDE_TYPES[b.kind].map(t => [t, TYPES[t]]), gaussian);
            order = selField(form, b, "order", "Order", Array.from({length: MAX_ORDER}, (_, k) => [k + 1, String(k + 1)]));
            gaussian();
            numField(form, b, "corner_hz", "Corner, −3 dB (Hz)", {min: "0.1"});
        } else if (b.kind === "graphic") {
            selField(form, b, "bands_per_octave", "Bands", [[1, "Octave"], [3, "Third-octave"]], () => {
                b.gains_db = Array(BANDS[b.bands_per_octave].length).fill(0);
                render();
            });
            const grid = node("div", {className: "gf-bands"}, row);
            BANDS[b.bands_per_octave].forEach((name, k) => {
                const cell = node("label", {className: "small gf-band"}, grid);
                cell.append(name);
                const inp = node("input", {type: "number", min: "-18", max: "18", step: "0.5",
                                           value: String(b.gains_db[k] ?? 0)}, cell);
                inp.setAttribute("aria-label", `Gain at ${name} Hz (dB)`);
                inp.addEventListener("input", () => { b.gains_db[k] = parseFloat(inp.value); changed(); });
            });
        } else if (b.kind === "response") {
            const inp = field(form, "Points (Hz dB, …)", node("input", {type: "text", value: pointsText(b.points)}));
            inp.addEventListener("input", () => { b.points = parsePoints(inp.value); changed(); });
            numField(form, b, "taps", "Taps", {min: "15", max: "4095", step: "2"});
        } else {
            numField(form, b, "freq_hz", "Frequency (Hz)", {min: "0.1"});
            numField(form, b, "q", "Q", {min: "0.1", max: "100"});
            if (b.kind !== "notch") numField(form, b, "gain_db", "Gain (dB)");
        }
        return row;
    }

    function render() {
        blocksEl.replaceChildren();
        const list = blocks();
        if (!list.length) node("p", {className: "small", textContent: "No blocks."}, blocksEl);
        list.forEach((b, i) => blocksEl.append(blockRow(b, i, list.length)));
        keepInside();
    }

    // ---- previews and the slot's state ----------------------------------------------------------------------------------
    function message(m) {
        sendFn(Object.assign({type: "genfilter", slot, blocks: copy(blocks())}, m));
    }

    // A preview at once, then at most every 100 ms while the blocks change, and once more after the last change.
    function schedulePreview() {
        clearTimeout(timer);
        if (slot === null) return;
        const go = () => { lastSent = Date.now(); previews++; message({action: "preview"}); };
        const wait = 100 - (Date.now() - lastSent);
        if (wait <= 0) go();
        else timer = setTimeout(go, wait);
    }

    function changed() {
        showSlot();
        schedulePreview();
    }

    const running = () => slot === "fra" && !!state && RUNNING.includes(state.fra_phase);

    // The applied filter, the gateway's last reply, and what stands in the way of Apply (the dialog's lines).
    function showSlot() {
        if (slot === null) return;
        const a = applied(slot), t = summary(slot);
        setText(appliedEl, `Applied: ${t.text}`);
        appliedEl.className = "small value" + (t.warn ? " status-warning" : "");
        const r = reply(slot);
        setText(msgEl, r);
        msgEl.className = "small" + (/refused|not loaded|cannot|no engine/i.test(r) ? " status-error" : "");
        const notes = [];
        if (running()) notes.push("The measurement runs: its excitation's filter cannot change until it ends.");
        else if (canon(blocks()) !== canon(a ? a.blocks : [])) notes.push("Not applied.");
        setText(noteEl, notes.join(" "));
        noteEl.hidden = !notes.length;
        applyBtn.disabled = offBtn.disabled = running();
        revertBtn.disabled = canon(blocks()) === canon(a ? a.blocks : []);
    }

    // A state message: the slots' applied filters. Blocks the user has not changed since they were taken from the
    // applied filter follow it when another page applies a new one.
    function update(m) {
        state = m;
        if (slot === null) return;
        const a = applied(slot), now = JSON.stringify(a ? a.blocks : []), was = JSON.parse(base[slot] || "[]");
        if (edits[slot] && canon(was) !== canon(a ? a.blocks : []) && canon(edits[slot]) === canon(was)) {
            edits[slot] = JSON.parse(now);
            base[slot] = now;
            if (dlg.open) { render(); schedulePreview(); }
        }
        if (dlg.open) showSlot();
    }

    function view(m) {
        if (m.slot !== slot) return;
        view_ = m;
        const parts = [];
        if (m.ok && (m.sections || m.taps)) {
            parts.push(`${m.sections} section${m.sections === 1 ? "" : "s"}`);
            if (m.taps) parts.push(`${m.taps} taps, delay ${Number(m.delay_ms.toPrecision(4))} ms`);
        } else if (m.ok) parts.push("No filter");
        if (!m.output) parts.push(`designed at ${m.fs / 1000} kHz: no output stream`);
        setText(designEl, parts.join(", "));
        // the FRA streams its swept and periodic excitations through the filter (Section 25.3)
        const probs = (m.problems || []).concat(m.ok && !m.streaming_ok ? [m.slot === "fra" ?
            "More than 1023 taps: the FRA's swept and periodic runs refuse it." :
            "More than 1023 taps: noise and sweeps refuse it."] : []);
        setText(problemsEl, probs.join(" "));
        problemsEl.className = "small " + (m.ok ? "status-warning" : "status-error");
        problemsEl.hidden = !probs.length;
        draw();
    }

    // ---- plots ---------------------------------------------------------------------------------------------------------
    function ensurePlots() {
        if (!plots) plots = {mag: new Plot(canvases.mag, 12, draw), phase: new Plot(canvases.phase, 12, draw),
                             gd: new Plot(canvases.gd, 12, draw)};
    }

    function linTicks(r, n) {
        const st = niceStep(r.hi - r.lo, n), out = [];
        for (let v = Math.ceil(r.lo / st) * st; v <= r.hi + 1e-9 * st; v += st) out.push({v, label: fmt(v, st)});
        return out;
    }

    function trace(Pl, xs, ys, X, Y) {
        const c = Pl.ctx;
        c.strokeStyle = cssVar("--ch1");
        c.lineWidth = 1.5;
        c.beginPath();
        let pen = false;
        for (let i = 0; i < xs.length; i++) {
            if (ys[i] === null || !isFinite(ys[i])) { pen = false; continue; }
            const x = Pl.m.l + X(xs[i]), y = Pl.m.t + Y(ys[i]);
            if (pen) c.lineTo(x, y); else c.moveTo(x, y);
            pen = true;
        }
        c.stroke();
    }

    const RANGES = {
        mag_db: v => {
            const lo = v.length ? Math.min(...v, 0) : -20, hi = v.length ? Math.max(...v, 0) : 10;
            const top = 10 * Math.ceil((hi + 1) / 10), bottom = Math.max(-120, 10 * Math.floor((lo - 1) / 10));
            return {lo: Math.min(bottom, top - 20), hi: top};
        },
        phase_deg: v => v.length ? {lo: Math.floor(Math.min(...v) / 90) * 90 - 10, hi: Math.ceil(Math.max(...v) / 90) * 90 + 10}
            : {lo: -190, hi: 190},
        gd_ms: v => {
            const lo = v.length ? Math.min(0, ...v) : 0, hi = v.length ? Math.max(...v) : 1;
            return {lo: lo * 1.1, hi: Math.max(hi * 1.1, lo * 1.1 + 0.01)};
        },
    };

    function drawPlot(Pl, key, unit) {
        if (!Pl.visible) return;
        Pl.begin();
        const p = view_ && view_.ok && view_.f && view_.f.length ? view_ : null;
        const ax = freqAxisOf(true, 2 * 0.45 * (view_ ? view_.fs : 48000), 0, 10);
        const X = f => ax.frac(f) * Pl.pw;
        const r = RANGES[key](p ? p[key].filter(v => v !== null && isFinite(v)) : []);
        const Y = v => (1 - (v - r.lo) / (r.hi - r.lo)) * Pl.ph;
        for (const t of ax.ticks) Pl.gridX(X(t.f), t.label);
        for (const t of linTicks(r, key === "mag_db" ? 4 : 3)) Pl.gridY(Y(t.v), t.label);
        Pl.clip();
        if (p) trace(Pl, p.f, p[key], X, Y);
        Pl.unclip();
        Pl.frame("Hz", unit);
        if (!p) Pl.message(view_ && !view_.ok ? "refused" : "no filter");
    }

    function draw() {
        if (!plots || !dlg.open) return;
        drawPlot(plots.mag, "mag_db", "dB");
        drawPlot(plots.phase, "phase_deg", "degrees");
        drawPlot(plots.gd, "gd_ms", "ms");
    }

    // ---- opening and closing ---------------------------------------------------------------------------------------------
    // Beside the element it was opened from (the tone's or source's dialog, the FRA's setup), to its right where it
    // fits and otherwise to its left, kept inside the window.
    // The editor stays below the page's header, so that it never covers Stop output there, and no taller than the
    // window below it.
    function topLimit() {
        const hd = typeof document.querySelector === "function" ? document.querySelector("header") : null;
        return hd && hd.getBoundingClientRect ? Math.round(hd.getBoundingClientRect().bottom) + 8 : 8;
    }

    function place(anchor) {
        const W = window.innerWidth || 1280, H = window.innerHeight || 800, top0 = topLimit();
        dlg.style.maxHeight = Math.max(200, H - top0 - 8) + "px";
        const w = dlg.getBoundingClientRect().width, h = dlg.getBoundingClientRect().height;
        const r = anchor && anchor.getBoundingClientRect ? anchor.getBoundingClientRect() : null;
        let left = r ? r.right + 12 : (W - w) / 2;
        if (left + w > W - 8) left = r ? r.left - w - 12 : W - w - 8;
        dlg.style.left = Math.round(Math.max(8, Math.min(left, W - w - 8))) + "px";
        dlg.style.top = Math.round(Math.max(top0, Math.min(r ? r.top : top0, H - h - 8))) + "px";
    }

    // A dialog that has grown past the bottom of the window (blocks added) moves up, as far as the window's top.
    function keepInside() {
        if (!dlg.open) return;
        const r = dlg.getBoundingClientRect(), H = window.innerHeight || 800;
        if (r.bottom > H - 8) dlg.style.top = Math.round(Math.max(topLimit(), H - r.height - 8)) + "px";
    }

    // The editor for slot s ("tone0" to "tone3", "source0" to "source7", "fra"), titled with the page's name for it. A
    // slot opened for the first time starts from its applied blocks; one opened before keeps what was edited.
    function open(s, name, anchor) {
        if (slot !== s) {
            clearTimeout(timer);
            view_ = null;
            setText(designEl, "");
            problemsEl.hidden = true;
        }
        slot = s;
        if (!edits[s]) {
            const a = applied(s);
            base[s] = JSON.stringify(a ? a.blocks : []);
            edits[s] = JSON.parse(base[s]);
        }
        setText(titleEl, `Filter: ${name}`);
        render();
        if (!dlg.open) dlg.show();
        ensurePlots();
        place(anchor);
        showSlot();
        lastSent = 0;
        schedulePreview();
        draw();
    }

    function close() {
        if (dlg.open) dlg.close();
    }

    addBtn.addEventListener("click", () => {
        if (slot === null) return;
        blocks().push(Object.assign({kind: kindSel.value, bypass: false}, copy(DEFAULTS[kindSel.value])));
        render();
        changed();
    });
    applyBtn.addEventListener("click", () => {
        base[slot] = JSON.stringify(blocks());
        message({action: "apply"});
    });
    revertBtn.addEventListener("click", () => {
        const a = applied(slot);
        base[slot] = JSON.stringify(a ? a.blocks : []);
        edits[slot] = JSON.parse(base[slot]);
        render();
        changed();
    });
    offBtn.addEventListener("click", () => message({action: "off"}));
    closeBtn.addEventListener("click", close);
    dlg.addEventListener("close", () => clearTimeout(timer));
    // Escape shuts the editor, also when the focus has gone back to the page, but first an information bubble that is
    // open (header.js closes that). The page's own Escape, which shuts its dialogs, does not act on the same key press.
    document.addEventListener("keydown", e => {
        if (e.key !== "Escape" || e.defaultPrevented || !dlg.open) return;
        let bubble = false;
        try { bubble = !!document.querySelector(".info-pop:popover-open"); } catch (_) { bubble = false; }
        if (!bubble) close();
        e.preventDefault();
    });

    return {
        init(o) { if (o && o.send) sendFn = o.send; },
        update, view, open, close, summary, box, short,
        isOpen: () => dlg.open,
        dialog: dlg,
        // for the checks: the slot open, the blocks being edited and the previews asked for
        debug: () => ({slot, blocks: blocks(), previews, view: view_}),
    };
})();
